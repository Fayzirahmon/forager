"""Recommendation service used by the API.

Wraps the evaluated classes in src/grocery_rec, so the demo serves the same rankings:
  hybrid        StageAwareHybrid (tuned_2way, D5), with OnboardingBoost in v2 (D9)
  cooccurrence  Item Co-occurrence baseline
  onboarding    onboarding prior alone
  popularity    Global Popularity baseline

Each item also gets a short reason ("In 23% of orders that include Bananas"). Reasons are
computed separately and never change the order."""
from __future__ import annotations

import sys
import re
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import WEIGHT_SCHEDULES, OnboardingBoost, Query, StageAwareHybrid  # noqa: E402

from .artifacts import ModelBundle  # noqa: E402
from .prices import price_for  # noqa: E402

MAX_DEPARTMENTS = 3
MAX_AISLES = 5
MAX_K = 50

# Offline Recall@10 per basket size on the 15,000 first_order test users, per bundle suite.
# v2: results/first_order/hybrid_test_v2.md (run 2026-10-27; Hybrid[v2], ItemCooc[conditional],
# OnboardingPrior[dept=0.2,aisle=0.6], GlobalPop). oct6: results/first_order/hybrid_test.md
# (run 2026-10-06). Shown in the demo's "Compare models" view so each list on screen sits next
# to the score that model got in the evaluation.
OFFLINE_RECALL10 = {
    "v2": {
        "hybrid":       {"0": 0.0845, "1": 0.0957, "2": 0.0900, "3": 0.0801, "all": 0.0878},
        "cooccurrence": {"0": 0.0702, "1": 0.0887, "2": 0.0859, "3": 0.0762, "all": 0.0801},
        "onboarding":   {"0": 0.0845, "1": 0.0752, "2": 0.0663, "3": 0.0589, "all": 0.0719},
        "popularity":   {"0": 0.0702, "1": 0.0668, "2": 0.0636, "3": 0.0592, "all": 0.0652},
    },
    "oct6": {
        "hybrid":       {"0": 0.0781, "1": 0.0887, "2": 0.0825, "3": 0.0723, "all": 0.0806},
        "cooccurrence": {"0": 0.0702, "1": 0.0887, "2": 0.0825, "3": 0.0723, "all": 0.0784},
        "onboarding":   {"0": 0.0781, "1": 0.0698, "2": 0.0620, "3": 0.0554, "all": 0.0670},
        "popularity":   {"0": 0.0702, "1": 0.0668, "2": 0.0636, "3": 0.0592, "all": 0.0652},
    },
}

MODEL_INFO = {
    "v2": {
        "hybrid": {"label": "Stage-aware hybrid (proposed)",
                   "description": "Onboarding answers at stage 0 (empty basket); from the first item on, "
                                  "basket co-occurrence with items from your chosen aisles and departments "
                                  "moved up (tuned_2way + onboarding boost, D9)."},
        "cooccurrence": {"label": "Item co-occurrence (baseline)",
                         "description": "Frequently-bought-together, scored by the share of orders with each "
                                        "basket item that also contain it; falls back to global popularity "
                                        "when the basket is empty."},
        "onboarding": {"label": "Onboarding prior only",
                       "description": "Most popular items in your chosen aisles and departments (aisles count "
                                      "more); ignores the basket."},
        "popularity": {"label": "Global popularity (baseline)",
                       "description": "The same best-sellers for everyone."},
    },
    "oct6": {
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
    },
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
        self.suite = bundle.meta.get("suite", "oct6")
        self.schedule = WEIGHT_SCHEDULES[bundle.meta.get("schedule", "tuned_2way")]
        # v2: the hybrid's basket signal is the boosted co-occurrence; the baseline is the plain one
        self.boost = c["basket"] if isinstance(c["basket"], OnboardingBoost) else None
        self.cooc = self.boost.basket if self.boost else c["basket"]
        self.models = {
            "hybrid": StageAwareHybrid(components=c, fallback=bundle.popularity, weight_schedule=self.schedule,
                                       name="Hybrid[v2]" if self.boost else "Hybrid[tuned-2way]"),
            "cooccurrence": self.cooc,
            "onboarding": c["onboarding"],
            "popularity": bundle.popularity,
        }

    # ------------------------------------------------------------------ catalogue
    def product(self, pid: int) -> dict:
        if pid not in self._by_id.index:
            raise KeyError(pid)
        r = self._by_id.loc[pid]
        aisle, dept = self._aisle_names[int(r["aisle_id"])], self._dept_names[int(r["department_id"])]
        # indicative price for display only (app/prices.py); never used for ranking
        return {"product_id": int(pid), "product_name": r["product_name"],
                "aisle_id": int(r["aisle_id"]), "aisle": aisle,
                "department_id": int(r["department_id"]), "department": dept,
                "price": price_for(r["product_name"], aisle, dept)}

    def search(self, q: str = "", department_id: int | None = None, aisle_id: int | None = None,
               limit: int = 20) -> list[dict]:
        """Case-insensitive word-prefix search, best-sellers first."""
        df = self.catalog
        if department_id is not None:
            df = df[df["department_id"] == department_id]
        if aisle_id is not None:
            df = df[df["aisle_id"] == aisle_id]
        q = (q or "").strip().lower()
        if q:
            for word in q.split():  # every word must appear, in any order
                df = df[df["name_lower"].str.contains(r"\b" + re.escape(word), regex=True)]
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
            "models": [{"id": k, **v, "offline_recall10": OFFLINE_RECALL10[self.suite][k]}
                       for k, v in MODEL_INFO[self.suite].items()],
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
        if len(set(depts)) != len(depts) or len(set(aisles)) != len(aisles):
            raise ValidationError("each department and aisle can be chosen only once")      # D-03
        bad = [d for d in depts if d not in self._dept_names]
        if bad:
            raise ValidationError(f"unknown department ids {bad}")
        bad = [a for a in aisles if a not in self._aisle_names]
        if bad:
            raise ValidationError(f"unknown aisle ids {bad}")
        bad = [p for p in cart if p not in self._by_id.index]
        if bad:
            raise ValidationError(f"unknown product ids in cart {bad}")

    def active_weights(self, model: str, stage: int, query: Query | None = None) -> dict[str, float]:
        """Share of each signal actually driving the ranking at this stage (sums to 1).

        With `query`, a signal that has nothing to say for this shopper (no onboarding
        answers, or basket items co-occurrence has never seen) is not credited; the
        popularity fallback is shown instead (D-05).
        """
        c = self.bundle.components
        if model == "hybrid":
            w = {k: v for k, v in self.schedule(stage).items() if v > 0 and k in c}
        elif model == "cooccurrence":
            w = {"basket": 1.0} if stage > 0 else {"popularity": 1.0}
        elif model == "onboarding":
            w = {"onboarding": 1.0}
        else:
            w = {"popularity": 1.0}
        if query is not None:
            comp = {**c, "basket": self.cooc} if model == "cooccurrence" else c
            w = {k: v for k, v in w.items() if k == "popularity" or comp[k].scores(query)}
        w = w or {"popularity": 1.0}
        total = sum(w.values()) or 1.0
        return {k: round(v / total, 3) for k, v in w.items()}

    def boosted(self, model: str, query: Query) -> bool:
        """True when the onboarding answers re-weight this model's basket list (v2 hybrid, stage 1+)."""
        ob = query.onboarding
        return (model == "hybrid" and self.boost is not None and self.boost.gamma > 0 and query.stage > 0
                and bool(ob.get("departments") or ob.get("aisles")))

    def _reasons(self, recs: list[int], query: Query, weights: dict, boosted: bool = False) -> dict[int, dict]:
        """One reason per item, from whichever active signal scored it.

        With `boosted`, a basket item from an aisle the shopper picked is marked
        (picked="aisle"): the boost moved it up, so the reason says so.
        """
        c = self.bundle.components
        ob_depts = set(query.onboarding.get("departments", []))
        ob_aisles = set(query.onboarding.get("aisles", []))

        # best cart item per candidate, for "In N% of orders that include X" / "Similar to X"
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

        basket_src = best_source(self.cooc) if "basket" in weights and query.prefix else {}
        conditional = self.cooc.weighting == "conditional" and not self.cooc.pop_damping
        content_src = best_source(c["content"]) if "content" in weights and "content" in c and query.prefix else {}
        ob_scores = c["onboarding"].scores(query) if "onboarding" in weights else {}

        out = {}
        for pid in recs:
            info = self._by_id.loc[pid]
            if pid in basket_src:
                w, src = basket_src[pid]
                # share of the orders containing the cart item that also contain this one
                # (co-purchase count / purchases of the cart item); "conditional" weights already are
                # that share. It explains the pick, never ranks it
                share = min(1.0, w if conditional else w / max(float(self._by_id.loc[src, "n_purchases"]), 1.0))
                name = self._by_id.loc[src, "product_name"]
                out[pid] = {"signal": "basket", "source": name, "share": round(share, 3),
                            "text": (f"In almost every order that includes {name}" if share >= 0.995
                                     else f"In {round(share * 100)}% of orders that include {name}" if share >= 0.01
                                     else f"Sometimes bought with {name}")}
                if boosted and int(info["aisle_id"]) in ob_aisles:
                    out[pid]["picked"] = "aisle"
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
        weights = self.active_weights(model, stage, query)
        boosted = self.boosted(model, query) and "basket" in weights
        reasons = self._reasons(recs, query, weights, boosted)
        items = [{**self.product(p), "rank": i + 1, "reason": reasons[p]} for i, p in enumerate(recs)]
        return {"model": model, "stage": stage, "weights": weights, "boosted": boosted, "items": items,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
