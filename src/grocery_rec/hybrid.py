"""Stage-aware hybrid of the onboarding prior, basket co-occurrence and content similarity.

Each component's raw scores become reciprocal-rank scores over its top `pool` candidates,
then are summed with weights from `weight_schedule(stage)`, e.g.
`{"onboarding": 1.0, "basket": 0.3}` (a missing key means weight 0)."""
from __future__ import annotations

import pandas as pd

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


# Component settings chosen on validation users in round 3 (docs/decisions.md D9,
# scripts/tune_components.py -> results/<protocol>/component_tuning_val.md), on the
# main first_order protocol. masked_last chose the same basket weighting and
# department weight; its best boost (gamma 2, dept_share 1) is within 0.0004 Recall@10.
# Used by the "v2" suite of the scripts; the 6 Oct models keep the defaults above.
TUNED_COMPONENTS: dict[str, dict] = {
    "onboarding_kwargs": {"dept_weight": 0.2, "aisle_weight": 0.6},
    "cooc_kwargs": {"weighting": "conditional", "pop_damping": 0.0},
    "boost_kwargs": {"gamma": 4.0, "dept_share": 0.1},
}


class OnboardingBoost(Recommender):
    """Basket scores re-weighted by the onboarding answers: a cascade hybrid in
    Burke's (2002) sense. The basket component proposes and scores the
    candidates; the onboarding answers only re-weight them and never add items:

        score(j) = basket(j) * (1 + gamma * (dept_share * [dept(j) stated] + [aisle(j) stated]))

    The reciprocal-rank blend in StageAwareHybrid always tuned the onboarding
    weight to zero after stage 0 (D5); this keeps the onboarding answers useful
    once the basket has items (docs/decisions.md D9). gamma = 0 returns the
    basket scores unchanged. Pass an already-fitted `basket` and skip fit() to
    reuse it across many settings, as tune_components.py does.
    """

    def __init__(self, basket: Recommender, products: pd.DataFrame, gamma: float = 1.0,
                 dept_share: float = 1.0, fallback: Recommender | None = None):
        self.basket = basket
        p = products.set_index("product_id")
        self.dept_ = p["department_id"].to_dict()
        self.aisle_ = p["aisle_id"].to_dict()
        self.gamma = gamma
        self.dept_share = dept_share
        self.fallback = fallback or GlobalPopularity("all")
        self.name = f"OnboardingBoost[g={gamma:g},dept={dept_share:g}]"

    def fit(self, train_baskets):
        self.basket.fit(train_baskets)
        self.fallback.fit(train_baskets)
        return self

    def scores(self, query) -> dict[int, float]:
        """Uniform component interface: see ItemCooccurrence.scores docstring."""
        s = self.basket.scores(query)
        if self.gamma == 0:
            return s
        depts = set(query.onboarding.get("departments", []))
        aisles = set(query.onboarding.get("aisles", []))
        return {p: v * (1 + self.gamma * (self.dept_share * (self.dept_.get(p) in depts)
                                          + (self.aisle_.get(p) in aisles)))
                for p, v in s.items()}

    def recommend(self, query, k):
        exclude = set(query.prefix)
        s = self.scores(query)
        ranked = [p for p, _ in sorted(s.items(), key=lambda x: -x[1]) if p not in exclude][:k]
        if len(ranked) < k:
            seen = exclude | set(ranked)
            ranked += [p for p in self.fallback.recommend(query, k + len(seen)) if p not in seen][: k - len(ranked)]
        return ranked


class StageAwareHybrid(Recommender):
    """weight_schedule(stage) -> {"onboarding": w, "basket": w, "content": w}
    (any key may be omitted, meaning weight 0 for that component).

    Pass `components={"onboarding": ..., "basket": ..., "content": ...}` with
    already-fitted instances to reuse them across many weight_schedule
    candidates without refitting -- this is what tune_weights.py does.
    `boost_kwargs` (e.g. {"gamma": 1.0, "dept_share": 1.0}) wraps the basket
    component in an OnboardingBoost; None keeps the plain co-occurrence.
    """

    def __init__(self, products=None, weight_schedule=default_weight_schedule, pool: int = 200,
                onboarding_kwargs: dict | None = None, cooc_kwargs: dict | None = None,
                content_kwargs: dict | None = None, fallback: Recommender | None = None,
                name: str = "StageAwareHybrid", components: dict[str, Recommender] | None = None,
                boost_kwargs: dict | None = None):
        if components is not None:
            self.components = dict(components)
            self._prefitted = True
        else:
            if products is None:
                raise ValueError("pass either `products` (to build+fit fresh components) or `components`")
            basket = ItemCooccurrence(**(cooc_kwargs or {}))
            if boost_kwargs is not None:
                basket = OnboardingBoost(basket, products, **boost_kwargs)
            self.components = {
                "onboarding": OnboardingPrior(products, **(onboarding_kwargs or {})),
                "basket": basket,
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
