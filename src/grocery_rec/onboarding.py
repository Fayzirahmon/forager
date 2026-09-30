"""Onboarding-prior recommender: ranks items by how popular they are within
the departments/aisles the (simulated) new user picked at sign-up.

This is Component 1 of the three feature spaces in the proposal (Step 4/5).
It never looks at the basket prefix, only `query.onboarding`, so it is the
component that should dominate at stage 0 (empty basket) and fade out as
`prefix` grows -- exactly the behaviour Figure 2 describes.
"""
from __future__ import annotations

import pandas as pd

from .baselines import GlobalPopularity, Recommender


class OnboardingPrior(Recommender):
    """score(item) = sum over stated departments/aisles of
       weight(source) / rank_of_source * 1 / within_group_popularity_rank(item)

    Earlier-stated preferences and more-popular items count more; both decays
    are simple reciprocal-rank so the two signals combine on a similar scale.
    """

    def __init__(self, products: pd.DataFrame, dept_weight: float = 1.0, aisle_weight: float = 0.6,
                pool: int = 50, fallback: Recommender | None = None):
        self.products = products.set_index("product_id")[["aisle_id", "department_id"]]
        self.dept_weight = dept_weight
        self.aisle_weight = aisle_weight
        self.pool = pool
        self.fallback = fallback or GlobalPopularity("all")
        self.name = "OnboardingPrior"

    def fit(self, train_baskets: pd.DataFrame) -> "OnboardingPrior":
        self.fallback.fit(train_baskets)
        vc = train_baskets["product_id"].value_counts()
        vc.index.name = "product_id"
        counts = vc.rename("n").reset_index()
        merged = counts.merge(self.products, on="product_id")

        self.by_dept_ = {
            d: g.sort_values("n", ascending=False)["product_id"].head(self.pool).tolist()
            for d, g in merged.groupby("department_id")
        }
        self.by_aisle_ = {
            a: g.sort_values("n", ascending=False)["product_id"].head(self.pool).tolist()
            for a, g in merged.groupby("aisle_id")
        }
        return self

    def scores(self, query) -> dict[int, float]:
        """Uniform component interface: see ItemCooccurrence.scores docstring."""
        onboarding = query.onboarding
        s: dict[int, float] = {}
        for pos, d in enumerate(onboarding.get("departments", [])):
            w = self.dept_weight / (pos + 1)
            for rank, p in enumerate(self.by_dept_.get(d, [])):
                s[p] = s.get(p, 0.0) + w / (rank + 1)
        for pos, a in enumerate(onboarding.get("aisles", [])):
            w = self.aisle_weight / (pos + 1)
            for rank, p in enumerate(self.by_aisle_.get(a, [])):
                s[p] = s.get(p, 0.0) + w / (rank + 1)
        return s

    def recommend(self, query, k):
        exclude = set(query.prefix)
        s = self.scores(query)
        ranked = [p for p, _ in sorted(s.items(), key=lambda x: -x[1]) if p not in exclude][:k]
        if len(ranked) < k:
            seen = exclude | set(ranked)
            ranked += [p for p in self.fallback.recommend(query, k + len(seen)) if p not in seen][: k - len(ranked)]
        return ranked
