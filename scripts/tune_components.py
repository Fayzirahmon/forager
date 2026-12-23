"""Round-3 tuning of the components themselves, on VALIDATION users only (never test).

The 6 Oct models used hand-set component settings: raw co-occurrence counts,
onboarding department weight 1.0 (aisle 0.6), and no onboarding signal after
stage 0. This script tunes the three settings in order (docs/decisions.md D9):

  1. basket weighting  - count / cosine / conditional (P(j|i)), with optional
                         popularity damping. Applies to the co-occurrence
                         BASELINE too, so the baseline is tuned as carefully as
                         the hybrid (Shehzad & Jannach, 2023).
  2. onboarding weights - department weight (aisle weight fixed at 0.6; only
                         the ratio changes the ranking), scored at stage 0.
  3. onboarding boost  - OnboardingBoost gamma and department share on top of
                         the chosen basket weighting, scored at stages 1-3.

Each step keeps the setting with the highest Recall@10 on its own stages; a
tie keeps the earlier grid entry, and every grid starts with the 6 Oct setting.
Writes results/<protocol>/component_tuning_val.csv/.md and prints the chosen
settings for TUNED_COMPONENTS in src/grocery_rec/hybrid.py.

    python scripts/tune_components.py --data-dir data/raw --protocol first_order
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (WEIGHT_SCHEDULES, GlobalPopularity, ItemCooccurrence, OnboardingBoost,  # noqa: E402
                         OnboardingPrior, StageAwareHybrid, build_queries, evaluate, load_instacart)

BASKET_GRID = [("count", 0.0), ("cosine", 0.0), ("conditional", 0.0), ("conditional", 0.25), ("conditional", 0.5)]
DEPT_WEIGHTS = [1.0, 0.6, 0.3, 0.2, 0.1, 0.05, 0.0]
AISLE_WEIGHT = 0.6
BOOST_GAMMAS = [0.0, 0.5, 1.0, 2.0, 4.0]
BOOST_DEPT_SHARES = [1.0, 0.1, 0.0]
METRICS = ["Recall@10", "NDCG@10", "HR@10", "Recall_rep@10", "Recall_expl@10", "Recall@20", "Coverage@10"]


def summarise(model, queries, catalog_size, scope):
    """Metrics over all given queries (one 'scope', e.g. stage 0 or stages 1-3)."""
    per_q, s = evaluate(model, queries, catalog_size=catalog_size)
    row = per_q[[m for m in METRICS if m in per_q.columns]].mean().to_dict()
    row["Coverage@10"] = s.loc[s.stage == "all", "Coverage@10"].iloc[0]
    row.update(scope=scope, n_queries=len(per_q), seconds=s.attrs["seconds"])
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--max-val-users", type=int, default=None)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    out = Path(a.out_dir)
    (out / a.protocol).mkdir(parents=True, exist_ok=True)
    split_path = out / "split.csv"
    if not split_path.exists():
        raise SystemExit(f"{split_path} not found -- run scripts/run_baselines.py once first "
                         "to create the fixed user split.")

    print("Loading data ...")
    ds = load_instacart(a.data_dir)
    sf = pd.read_csv(split_path)
    split = {k: g["user_id"].to_numpy() for k, g in sf.groupby("split")}
    train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]
    catalog = ds.products.shape[0]

    queries = build_queries(ds, split["val"], protocol=a.protocol, stages=(0, 1, 2, 3),
                            seed=a.seed, max_users=a.max_val_users)
    q0 = [q for q in queries if q.stage == 0]
    q123 = [q for q in queries if q.stage > 0]
    print(f"{len(queries):,} queries from {len({q.user_id for q in queries}):,} validation users "
          f"({len(q0):,} at stage 0, {len(q123):,} at stages 1-3)")
    fallback = GlobalPopularity("all").fit(train_b)
    rows = []

    def record(step, setting, row):
        row.update(step=step, setting=setting)
        print(f"  [{step}] {setting:<34} {row['scope']:<10} Recall@10={row['Recall@10']:.4f}  "
              f"NDCG@10={row['NDCG@10']:.4f}  Coverage@10={row['Coverage@10']:.4f}  ({row['seconds']}s)", flush=True)
        rows.append(row)

    print("\nStep 1: basket weighting (co-occurrence alone, stages 1-3) ...")
    baskets = {}
    for weighting, b in BASKET_GRID:
        m = ItemCooccurrence(weighting, pop_damping=b, fallback=fallback).fit(train_b)
        baskets[(weighting, b)] = m
        record("1 basket", m.name, summarise(m, q123, catalog, "stages 1-3"))
    step1 = [r for r in rows if r["step"] == "1 basket"]
    best1 = max(range(len(step1)), key=lambda i: (step1[i]["Recall@10"], -i))
    basket_key = BASKET_GRID[best1]
    # keep only the chosen basket model in memory
    baskets = {basket_key: baskets[basket_key]}

    print("\nStep 2: onboarding department weight (onboarding alone, stage 0) ...")
    record("2 onboarding", fallback.name + " (reference)", summarise(fallback, q0, catalog, "stage 0"))
    onboarding = {}
    for dw in DEPT_WEIGHTS:
        m = OnboardingPrior(ds.products, dept_weight=dw, aisle_weight=AISLE_WEIGHT, fallback=fallback).fit(train_b)
        onboarding[dw] = m
        record("2 onboarding", f"dept {dw:g} / aisle {AISLE_WEIGHT:g}", summarise(m, q0, catalog, "stage 0"))
    step2 = [r for r in rows if r["step"] == "2 onboarding"][1:]
    best2 = max(range(len(step2)), key=lambda i: (step2[i]["Recall@10"], -i))
    dept_weight = DEPT_WEIGHTS[best2]

    print("\nStep 3: onboarding boost on the chosen basket weighting (stages 1-3) ...")
    basket = baskets[basket_key]
    grid3 = [(0.0, 1.0)] + [(g, d) for g in BOOST_GAMMAS if g > 0 for d in BOOST_DEPT_SHARES]
    for g, d in grid3:
        m = OnboardingBoost(basket, ds.products, gamma=g, dept_share=d, fallback=fallback)
        record("3 boost", m.name if g > 0 else "no boost", summarise(m, q123, catalog, "stages 1-3"))
    step3 = [r for r in rows if r["step"] == "3 boost"]
    best3 = max(range(len(step3)), key=lambda i: (step3[i]["Recall@10"], -i))
    gamma, dept_share = grid3[best3]

    chosen = {
        "onboarding_kwargs": {"dept_weight": dept_weight, "aisle_weight": AISLE_WEIGHT},
        "cooc_kwargs": {"weighting": basket_key[0], "pop_damping": basket_key[1]},
        "boost_kwargs": {"gamma": gamma, "dept_share": dept_share} if gamma > 0 else None,
    }

    print("\nCheck: whole hybrids on all stages ...")
    onb_old = OnboardingPrior(ds.products, fallback=fallback).fit(train_b)
    cooc_old = ItemCooccurrence("count", fallback=fallback).fit(train_b)
    tuned_basket = (OnboardingBoost(basket, ds.products, gamma=gamma, dept_share=dept_share, fallback=fallback)
                    if gamma > 0 else basket)
    checks = [
        ("6 Oct hybrid (tuned_2way)", {"onboarding": onb_old, "basket": cooc_old}),
        ("tuned components, no boost", {"onboarding": onboarding[dept_weight], "basket": basket}),
        ("tuned components + boost", {"onboarding": onboarding[dept_weight], "basket": tuned_basket}),
    ]
    for label, comps in checks:
        m = StageAwareHybrid(components=comps, fallback=fallback, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"],
                             name=label)
        record("4 check", label, summarise(m, queries, catalog, "all stages"))
    record("4 check", "tuned co-occurrence baseline", summarise(basket, queries, catalog, "all stages"))

    res = pd.DataFrame(rows)
    res["chosen"] = ""
    for step, best in (("1 basket", best1), ("3 boost", best3)):
        idx = res.index[res.step == step][best]
        res.loc[idx, "chosen"] = "yes"
    res.loc[res.index[res.step == "2 onboarding"][1 + best2], "chosen"] = "yes"
    cols = ["step", "setting", "scope", "n_queries"] + METRICS + ["chosen"]
    res[cols].to_csv(out / a.protocol / "component_tuning_val.csv", index=False)
    md = [f"# Component tuning on validation users ({a.protocol})", "",
          f"{len({q.user_id for q in queries}):,} validation users, {len(queries):,} queries. "
          "Each step keeps the highest Recall@10 on its own stages (ties keep the earlier row; "
          "the first row of each step is the 6 Oct setting).", ""]
    for step, g in res.groupby("step", sort=True):
        md += [f"## Step {step}", "", g[cols[1:]].to_markdown(index=False, floatfmt=".4f"), ""]
    md += ["## Chosen settings", "", "```", repr(chosen), "```", ""]
    (out / a.protocol / "component_tuning_val.md").write_text("\n".join(md))
    print(f"\nChosen on {a.protocol} validation users:\n{chosen}")


if __name__ == "__main__":
    main()
