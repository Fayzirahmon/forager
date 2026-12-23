"""Checks whether re-configuring the content component helps (VALIDATION users only).

Compared against tuned_2way: A. internal feature weights (text / aisle / department);
B. small content weights (0.02-0.1) in the hybrid; C. popularity-weighted and cross-aisle
variants (cross-aisle drops same-aisle substitutes, testing the D5 explanation).

    python scripts/content_config_sweep.py --protocol first_order --max-val-users 5000"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (ContentSimilarity, GlobalPopularity, ItemCooccurrence,  # noqa: E402
                         OnboardingPrior, StageAwareHybrid, build_queries, evaluate, load_instacart)
from grocery_rec.hybrid import _stage0_onboarding_then  # noqa: E402


class PopWeightedContent(ContentSimilarity):
    def fit(self, train_baskets):
        super().fit(train_baskets)
        cnt = train_baskets["product_id"].value_counts()
        self.pop_ = {int(p): float(np.log1p(c)) for p, c in cnt.items()}
        self.name = "Content x popularity"
        return self

    def scores(self, query):
        return {p: s * self.pop_.get(p, 0.0) for p, s in super().scores(query).items()}


class CrossAisleContent(ContentSimilarity):
    """Drop same-aisle neighbours (substitutes); optionally popularity-weighted."""
    def __init__(self, *a, pop_weight=False, **kw):
        super().__init__(*a, **kw)
        self.pop_weight = pop_weight

    def fit(self, train_baskets):
        super().fit(train_baskets)
        self.aisle_ = dict(zip(self.products["product_id"].astype(int), self.products["aisle_id"].astype(int)))
        cnt = train_baskets["product_id"].value_counts()
        self.pop_ = {int(p): float(np.log1p(c)) for p, c in cnt.items()}
        return self

    def scores(self, query):
        seed_aisles = {self.aisle_.get(int(p)) for p in query.prefix}
        out = {}
        for p, s in super().scores(query).items():
            if self.aisle_.get(p) in seed_aisles:
                continue
            out[p] = s * self.pop_.get(p, 0.0) if self.pop_weight else s
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--max-val-users", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    out = Path(a.out_dir) / a.protocol
    out.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    ds = load_instacart(a.data_dir)
    sf = pd.read_csv(Path(a.out_dir) / "split.csv")
    split = {k: g["user_id"].to_numpy() for k, g in sf.groupby("split")}
    train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]
    q = build_queries(ds, split["val"], protocol=a.protocol, stages=(0, 1, 2, 3),
                      seed=a.seed, max_users=a.max_val_users)
    print(f"{len(q):,} val queries, loaded in {time.time()-t0:.0f}s", flush=True)

    onboarding = OnboardingPrior(ds.products).fit(train_b)
    cooc = ItemCooccurrence("count").fit(train_b)
    fallback = GlobalPopularity("all").fit(train_b)
    catalog = ds.products.shape[0]
    rows = []

    def run(family, name, content, basket_w, content_w):
        comps = {"onboarding": onboarding, "basket": cooc}
        if content is not None:
            comps["content"] = content
        m = StageAwareHybrid(components=comps, fallback=fallback, name=name,
                             weight_schedule=_stage0_onboarding_then(basket=basket_w, content=content_w))
        m.fit(train_b)
        _, s = evaluate(m, q, catalog_size=catalog)
        r = s[s.stage == "all"].iloc[0].to_dict()
        r.update(family=family, config=name)
        rows.append(r)
        print(f"  [{family}] {name:<42} R@10={r['Recall@10']:.4f} NDCG@10={r['NDCG@10']:.4f} "
              f"rep={r['Recall_rep@10']:.4f} expl={r['Recall_expl@10']:.4f}", flush=True)
        pd.DataFrame(rows).to_csv(out / "content_config_sweep_val.csv", index=False)

    run("ref", "tuned_2way (no content)", None, 1.0, 0.0)

    # A. internal feature weights, content component alone at stages >= 1
    internal = {
        "default (text 1, aisle .5, dept .2)": dict(),
        "text only": dict(text_weight=1.0, aisle_weight=0.0, department_weight=0.0),
        "text heavy (1, .1, 0)": dict(text_weight=1.0, aisle_weight=0.1, department_weight=0.0),
        "category heavy (.3, 1, .5)": dict(text_weight=0.3, aisle_weight=1.0, department_weight=0.5),
        "dept heavy (.3, .3, 1)": dict(text_weight=0.3, aisle_weight=0.3, department_weight=1.0),
        "default, vocab 20k": dict(max_features=20000),
    }
    fitted = {}
    for name, kw in internal.items():
        t = time.time()
        c = ContentSimilarity(ds.products, **kw).fit(train_b)
        print(f"  fit {name} in {time.time()-t:.0f}s", flush=True)
        fitted[name] = c
        run("A internal", f"content alone: {name}", c, 0.0, 1.0)
    best_internal = max((r for r in rows if r["family"] == "A internal"), key=lambda r: r["Recall@10"])
    best_name = best_internal["config"].replace("content alone: ", "")
    best_c = fitted[best_name]
    print(f"best internal config: {best_name}", flush=True)

    # C. structural variants (content alone)
    popc = PopWeightedContent(ds.products, **internal[best_name]).fit(train_b)
    run("C structural", "content alone: x popularity", popc, 0.0, 1.0)
    xa = CrossAisleContent(ds.products, **internal[best_name]).fit(train_b)
    run("C structural", "content alone: cross-aisle only", xa, 0.0, 1.0)
    xap = CrossAisleContent(ds.products, pop_weight=True, **internal[best_name]).fit(train_b)
    run("C structural", "content alone: cross-aisle x popularity", xap, 0.0, 1.0)

    # B. tiny content weights in the hybrid, for the best plain and best structural variant
    struct = [r for r in rows if r["family"] == "C structural"]
    best_struct = max(struct, key=lambda r: r["Recall@10"])
    variants = {best_name: best_c, "x popularity": popc, "cross-aisle only": xa,
                "cross-aisle x popularity": xap}
    sname = best_struct["config"].replace("content alone: ", "")
    for label, c in [(best_name, best_c), (sname, variants[sname])]:
        for w in (0.02, 0.05, 0.1, 0.2):
            run("B small weight", f"basket 1.0 + {w} x [{label}]", c, 1.0, w)

    res = pd.DataFrame(rows)
    cols = ["family", "config", "n_queries", "Recall@10", "NDCG@10", "Recall_rep@10", "Recall_expl@10", "Recall@20"]
    res[cols].to_csv(out / "content_config_sweep_val.csv", index=False)
    (out / "content_config_sweep_val.md").write_text(res[cols].to_markdown(index=False, floatfmt=".4f"))
    print(f"done in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
