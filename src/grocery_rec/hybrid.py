"""Stage-aware hybrid: combines all three feature spaces from the proposal
(Step 4-7) -- onboarding prior, basket co-occurrence, content similarity --
with weights that can shift as the basket grows.

Every component exposes a uniform `scores(query) -> {product_id: raw_score}`
(see OnboardingPrior, ItemCooccurrence, ContentSimilarity), on incompatible
raw scales, so each is first converted to a reciprocal-rank score over its
own top-`pool` candidates before the weighted sum. `weight_schedule(stage)`
returns a dict, e.g. `{"onboarding": 1.0, "basket": 0.3, "content": 0.7}`;
a missing key means weight 0 for that component.
"""
from __future__ import annotations

from .baselines import GlobalPopularity, ItemCooccurrence, Recommender
from .content import ContentSimilarity
from .onboarding import OnboardingPrior

COMPONENT_NAMES = ("onboarding", "basket", "content")


def _rank_scores(raw: dict[int, float], pool: int) -> dict[int, float]:
    """Convert raw scores to reciprocal-rank scores (1st = 1.0, 2nd = 0.5, ...)."""
    top = sorted(raw.items(), key=lambda x: -x[1])[:pool]
    return {p: 1.0 / (i + 1) for i, (p, _) in enumerate(top)}


def default_weight_schedule(stage: int) -> dict[str, float]:
    """Original hand-picked MVP schedule (onboarding + basket only, no content).
    Kept for comparison; superseded by the tuned schedules in WEIGHT_SCHEDULES.
    """
    return {"onboarding": max(0.2, 1.0 - 0.3 * stage), "basket": min(1.0, 0.2 + 0.35 * stage)}


def _stage0_onboarding_then(basket: float, content: float, onboarding_after: float = 0.0):
    """Stage 0 (empty basket) always uses onboarding alone -- confirmed optimal in
    the 2-component tuning (docs/decisions.md D5): co-occurrence and content both
    return nothing with an empty prefix, so mixing them in at stage 0 only dilutes
    the one signal that actually exists there. `basket`/`content`/`onboarding_after`
    fix the mix for every stage >= 1."""
    def sched(stage):
        if stage == 0:
            return {"onboarding": 1.0}
        return {"onboarding": onboarding_after, "basket": basket, "content": content}
    return sched


def _graded(basket_by_stage: dict[int, float], content_by_stage: dict[int, float], onboarding_after: float = 0.0):
    def sched(stage):
        if stage == 0:
            return {"onboarding": 1.0}
        return {"onboarding": onboarding_after, "basket": basket_by_stage.get(stage, basket_by_stage[max(basket_by_stage)]),
               "content": content_by_stage.get(stage, content_by_stage[max(content_by_stage)])}
    return sched


# Named candidate schedules for validation-set tuning (docs/decisions.md D5).
# "tuned_2way" is the winner from the onboarding+basket-only grid search
# (content weight 0 everywhere) -- the baseline this round has to beat.
WEIGHT_SCHEDULES: dict[str, "callable"] = {
    "default_2way": default_weight_schedule,
    "tuned_2way": _stage0_onboarding_then(basket=1.0, content=0.0),
    "content_only": _stage0_onboarding_then(basket=0.0, content=1.0),
    "equal_basket_content": _stage0_onboarding_then(basket=0.5, content=0.5),
    "basket_dominant": _stage0_onboarding_then(basket=0.8, content=0.2),
    "content_dominant": _stage0_onboarding_then(basket=0.2, content=0.8),
    "basket_content_plus_onboarding": _stage0_onboarding_then(basket=0.6, content=0.3, onboarding_after=0.1),
    "all_equal": _stage0_onboarding_then(basket=0.34, content=0.33, onboarding_after=0.33),
    "content_grows_with_stage": _graded({1: 0.8, 2: 0.6, 3: 0.4}, {1: 0.2, 2: 0.4, 3: 0.6}),
    "content_shrinks_with_stage": _graded({1: 0.4, 2: 0.6, 3: 0.8}, {1: 0.6, 2: 0.4, 3: 0.2}),
}


class StageAwareHybrid(Recommender):
    """weight_schedule(stage) -> {"onboarding": w, "basket": w, "content": w}
    (any key may be omitted, meaning weight 0 for that component).

    Pass `components={"onboarding": ..., "basket": ..., "content": ...}` with
    already-fitted instances to reuse them across many weight_schedule
    candidates without refitting -- this is what tune_weights.py does.
    """

    def __init__(self, products=None, weight_schedule=default_weight_schedule, pool: int = 200,
                onboarding_kwargs: dict | None = None, cooc_kwargs: dict | None = None,
                content_kwargs: dict | None = None, fallback: Recommender | None = None,
                name: str = "StageAwareHybrid", components: dict[str, Recommender] | None = None):
        if components is not None:
            self.components = dict(components)
            self._prefitted = True
        else:
            if products is None:
                raise ValueError("pass either `products` (to build+fit fresh components) or `components`")
            self.components = {
                "onboarding": OnboardingPrior(products, **(onboarding_kwargs or {})),
                "basket": ItemCooccurrence(**(cooc_kwargs or {})),
                "content": ContentSimilarity(products, **(content_kwargs or {})),
            }
            self._prefitted = False
        self.weight_schedule = weight_schedule
        self.pool = pool
        self.fallback = fallback or GlobalPopularity("all")
        self.name = name

    def fit(self, train_baskets):
        if not self._prefitted:
            for c in self.components.values():
                c.fit(train_baskets)
        self.fallback.fit(train_baskets)  # cheap; always (re)fit even when components are reused
        return self

    def recommend(self, query, k):
        exclude = set(query.prefix)
        weights = self.weight_schedule(query.stage)

        combined: dict[int, float] = {}
        for comp_name, w in weights.items():
            if w <= 0:
                continue
            comp = self.components.get(comp_name)
            if comp is None:
                continue
            raw = comp.scores(query)
            if not raw:
                continue
            for p, s in _rank_scores(raw, self.pool).items():
                combined[p] = combined.get(p, 0.0) + w * s

        ranked = [p for p, _ in sorted(combined.items(), key=lambda x: -x[1]) if p not in exclude][:k]
        if len(ranked) < k:
            seen = exclude | set(ranked)
            ranked += [p for p in self.fallback.recommend(query, k + len(seen)) if p not in seen][: k - len(ranked)]
        return ranked
