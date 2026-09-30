"""Recommendation service used by the API.

It wraps the SAME classes the thesis evaluates (src/grocery_rec), so the demo
cannot drift from the reported model:

  hybrid        StageAwareHybrid with the tuned_2way schedule (proposed model, D5)
  cooccurrence  Item Co-occurrence baseline
  onboarding    Onboarding prior alone
  popularity    Global Popularity baseline

On top of the ranking it adds a short, human-readable reason for every
recommended item ("Often bought with Bananas", "Top seller in Dairy Eggs, which
you picked"). The ranking itself always comes from model.recommend(); the
reasons are computed separately and never change the order.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import WEIGHT_SCHEDULES, Query, StageAwareHybrid  # noqa: E402

from .artifacts import ModelBundle  # noqa: E402

MAX_DEPARTMENTS = 3
MAX_AISLES = 5
MAX_K = 50

MODEL_INFO = {
    "hybrid": {"label": "Stage-aware hybrid (proposed)",
               "description": "Onboarding answers at stage 0 (empty basket); switches to basket "
                              "co-occurrence as soon as one item is in the cart (tuned_2way, D5)."},
    "cooccurrence": {"label": "Item co-occurrence (baseline)",
                     "description": "Frequently-bought-together; falls back to global popularity "
                                    "when the basket is empty."},
    "onboarding": {"label": "Onboarding prior only",
                   "description": "Most popular items in your chosen departments and aisles; "
                                  "ignores the basket."},
    "popularity": {"label": "Global popularity (baseline)",
                   "description": "The same best-sellers for everyone."},
}


def pretty(name: str) -> str:
    """Instacart stores department/aisle names in lower case ("dairy eggs")."""
    return str(name).title()


class ValidationError(ValueError):
    """Raised for bad client input; the API turns it into HTTP 422."""


class RecommenderService:
    def __init__(self, bundle: ModelBundle):
        self.bundle = bundle
        self.catalog = bundle.catalog
        self._by_id = self.catalog.set_index("product_id")
        self._dept_names = {int(i): pretty(n) for i, n in zip(bundle.departments["department_id"],
                                                             bundle.departments["department"])}
        self._aisle_names = {int(i): pretty(n) for i, n in zip(bundle.aisles["aisle_id"], bundle.aisles["aisle"])}
        c = bundle.components
        self.schedule = WEIGHT_SCHEDULES[bundle.meta.get("schedule", "tuned_2way")]
        self.models = {
            "hybrid": StageAwareHybrid(components=c, fallback=bundle.popularity,
                                       weight_schedule=self.schedule, name="Hybrid[tuned-2way]"),
            "cooccurrence": c["basket"],
            "onboarding": c["onboarding"],
            "popularity": bundle.popularity,
        }

    # ------------------------------------------------------------------ catalogue
    def product(self, pid: int) -> dict:
        if pid not in self._by_id.index:
            raise KeyError(pid)
        r = self._by_id.loc[pid]
        return {"product_id": int(pid), "product_name": r["product_name"],
                "aisle_id": int(r["aisle_id"]), "aisle": self._aisle_names[int(r["aisle_id"])],
                "department_id": int(r["department_id"]),
                "department": self._dept_names[int(r["department_id"])]}

    def search(self, q: str = "", department_id: int | None = None, aisle_id: int | None = None,
               limit: int = 20) -> list[dict]:
        """Case-insensitive substring search, best-sellers first."""
        df = self.catalog
        if department_id is not None:
            df = df[df["department_id"] == department_id]
        if aisle_id is not None:
            df = df[df["aisle_id"] == aisle_id]
        q = (q or "").strip().lower()
        if q:
            for word in q.split():  # every word must appear, in any order
                df = df[df["name_lower"].str.contains(word, regex=False)]
        return [self.product(int(p)) for p in df["product_id"].head(limit)]

    def meta(self) -> dict:
        b = self.bundle
        depts = b.departments[["department_id", "department", "n_products"]].assign(
            department=lambda d: d["department"].map(pretty))
        aisles = b.aisles[["aisle_id", "aisle", "department_id", "n_products"]].assign(
            aisle=lambda d: d["aisle"].map(pretty))
        return {
            "departments": depts.to_dict("records"),
            "aisles": aisles.to_dict("records"),
            "models": [{"id": k, **v} for k, v in MODEL_INFO.items()],
            "limits": {"max_departments": MAX_DEPARTMENTS, "max_aisles": MAX_AISLES, "max_k": MAX_K},
            "bundle": b.meta,
        }

    # ------------------------------------------------------------------ recommend
    def _validate(self, onboarding: dict, cart: list[int], k: int, model: str):
        if model not in self.models:
            raise ValidationError(f"unknown model '{model}'; choose one of {sorted(self.models)}")
        if not 1 <= k <= MAX_K:
            raise ValidationError(f"k must be between 1 and {MAX_K}")
        depts = onboarding.get("departments", [])
        aisles = onboarding.get("aisles", [])
        if len(depts) > MAX_DEPARTMENTS:
            raise ValidationError(f"at most {MAX_DEPARTMENTS} departments")
        if len(aisles) > MAX_AISLES:
            raise ValidationError(f"at most {MAX_AISLES} aisles")
        bad = [d for d in depts if d not in self._dept_names]
        if bad:
            raise ValidationError(f"unknown department ids {bad}")
        bad = [a for a in aisles if a not in self._aisle_names]
        if bad:
            raise ValidationError(f"unknown aisle ids {bad}")
        bad = [p for p in cart if p not in self._by_id.index]
        if bad:
            raise ValidationError(f"unknown product ids in cart {bad}")

    def active_weights(self, model: str, stage: int) -> dict[str, float]:
        """Share of each signal actually driving the ranking at this stage (sums to 1)."""
        if model == "hybrid":
            w = {k: v for k, v in self.schedule(stage).items() if v > 0 and k in self.bundle.components}
        elif model == "cooccurrence":
            w = {"basket": 1.0} if stage > 0 else {"popularity": 1.0}
        elif model == "onboarding":
            w = {"onboarding": 1.0}
        else:
            w = {"popularity": 1.0}
        total = sum(w.values()) or 1.0
        return {k: round(v / total, 3) for k, v in w.items()}

    def _reasons(self, recs: list[int], query: Query, weights: dict) -> dict[int, dict]:
        """One reason per item, from whichever active signal scored it."""
        c = self.bundle.components
        ob_depts = set(query.onboarding.get("departments", []))
        ob_aisles = set(query.onboarding.get("aisles", []))

        # best cart item per candidate, for "Often bought with X" / "Similar to X"
        def best_source(comp):
            best: dict[int, tuple[float, int]] = {}
            for p in query.prefix:
                i = comp.index_.get(int(p))
                if i is None:
                    continue
                for j, w in zip(comp.neigh_idx_[i], comp.neigh_w_[i]):
                    if w <= 0:
                        continue
                    pid = int(comp.items_[j])
                    if pid not in best or w > best[pid][0]:
                        best[pid] = (float(w), int(p))
            return best

        basket_src = best_source(c["basket"]) if "basket" in weights and query.prefix else {}
        content_src = best_source(c["content"]) if "content" in weights and "content" in c and query.prefix else {}
        ob_scores = c["onboarding"].scores(query) if "onboarding" in weights else {}

        out = {}
        for pid in recs:
            info = self._by_id.loc[pid]
            if pid in basket_src:
                src = basket_src[pid][1]
                out[pid] = {"signal": "basket",
                            "text": f"Often bought with {self._by_id.loc[src, 'product_name']}"}
            elif pid in content_src:
                src = content_src[pid][1]
                out[pid] = {"signal": "content",
                            "text": f"Similar to {self._by_id.loc[src, 'product_name']}"}
            elif pid in ob_scores and int(info["aisle_id"]) in ob_aisles:
                out[pid] = {"signal": "onboarding",
                            "text": f"Popular in {self._aisle_names[int(info['aisle_id'])]}, an aisle you picked"}
            elif pid in ob_scores and int(info["department_id"]) in ob_depts:
                out[pid] = {"signal": "onboarding",
                            "text": f"Top seller in {self._dept_names[int(info['department_id'])]}, a department you picked"}
            else:
                out[pid] = {"signal": "popularity", "text": "Popular with all shoppers"}
        return out

    def recommend(self, onboarding: dict | None = None, cart: list[int] | None = None, k: int = 10,
                  model: str = "hybrid") -> dict:
        onboarding = {"departments": [int(d) for d in (onboarding or {}).get("departments", [])],
                      "aisles": [int(a) for a in (onboarding or {}).get("aisles", [])]}
        cart = [int(p) for p in (cart or [])]
        cart = list(dict.fromkeys(cart))  # drop duplicates, keep cart order
        self._validate(onboarding, cart, k, model)

        t0 = time.perf_counter()
        stage = len(cart)
        query = Query(user_id=0, order_id=0, stage=stage, prefix=cart, truth=set(), truth_rep=set(),
                      truth_expl=set(), onboarding=onboarding, context={})
        recs = self.models[model].recommend(query, k)
        weights = self.active_weights(model, stage)
        reasons = self._reasons(recs, query, weights)
        items = [{**self.product(p), "rank": i + 1, "reason": reasons[p]} for i, p in enumerate(recs)]
        return {"model": model, "stage": stage, "weights": weights, "items": items,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
