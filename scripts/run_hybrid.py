"""Evaluate onboarding-alone, co-occurrence-alone, and the stage-aware hybrid
(plus its fixed-equal-weight ablation) against the frequency baselines.

Uses the SAME fixed user split as run_baselines.py (results/split.csv) so all
numbers are directly comparable.

    python scripts/run_hybrid.py --data-dir data/raw --protocol first_order --max-test-users 15000

`--suite v2` runs the round-3 models instead (docs/decisions.md D9): the 6 Oct
rows next to the tuned co-occurrence baseline, the tuned onboarding prior and
the v2 hybrid, written to hybrid_<split>_v2.csv/.md so the 6 Oct files stay as
they are.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (TUNED_COMPONENTS, WEIGHT_SCHEDULES, ContentSimilarity, GlobalPopularity,  # noqa: E402
                         ItemCooccurrence, OnboardingBoost, OnboardingPrior, StageAwareHybrid, build_queries,
                         evaluate, load_instacart, split_users)
from grocery_rec.protocol import split_to_frame  # noqa: E402


def v2_models(products):
    """6 Oct rows plus the round-3 rows. The hybrids reuse the single models'
    components (same objects), which the evaluation loop fits first."""
    t = TUNED_COMPONENTS
    pop = GlobalPopularity("all")
    cooc_old, cooc_new = ItemCooccurrence("count"), ItemCooccurrence(**t["cooc_kwargs"])
    onb_old, onb_new = OnboardingPrior(products), OnboardingPrior(products, **t["onboarding_kwargs"])
    content = ContentSimilarity(products)
    switch = WEIGHT_SCHEDULES["tuned_2way"]
    boosted = OnboardingBoost(cooc_new, products, **t["boost_kwargs"])
    return [
        pop, cooc_old, cooc_new, onb_old, onb_new, content,
        StageAwareHybrid(components={"onboarding": onb_old, "basket": cooc_old, "content": content},
                         weight_schedule=switch, name="Hybrid[tuned-2way]"),
        StageAwareHybrid(components={"onboarding": onb_new, "basket": cooc_new, "content": content},
                         weight_schedule=switch, name="Hybrid[v2-no-boost]"),
        StageAwareHybrid(components={"onboarding": onb_new, "basket": boosted, "content": content},
                         weight_schedule=switch, name="Hybrid[v2]"),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--eval-split", default="test", choices=["val", "test"])
    ap.add_argument("--max-test-users", type=int, default=None)
    ap.add_argument("--stages", default="0,1,2,3")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--suite", default="oct6", choices=["oct6", "v2"],
                    help="oct6 = the models of the 6 Oct run; v2 = round-3 tuned models (D9)")
    a = ap.parse_args()

    out = Path(a.out_dir)
    (out / a.protocol).mkdir(parents=True, exist_ok=True)
    print("Loading data ...")
    ds = load_instacart(a.data_dir)

    split_path = out / "split.csv"
    if split_path.exists():
        sf = pd.read_csv(split_path)
        split = {k: g["user_id"].to_numpy() for k, g in sf.groupby("split")}
        print(f"Re-using fixed user split from {split_path}")
    else:
        split = split_users(ds.orders["user_id"].unique(), seed=a.seed)
        split_to_frame(split).to_csv(split_path, index=False)
        print(f"Saved new user split to {split_path}")

    train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]
    stages = tuple(int(s) for s in a.stages.split(","))
    queries = build_queries(ds, split[a.eval_split], protocol=a.protocol, stages=stages,
                            seed=a.seed, max_users=a.max_test_users)
    print(f"{len(queries):,} queries from {len({q.user_id for q in queries}):,} {a.eval_split} users")

    models = v2_models(ds.products) if a.suite == "v2" else [
        GlobalPopularity("all"),
        ItemCooccurrence("count"),
        OnboardingPrior(ds.products),
        ContentSimilarity(ds.products),
        StageAwareHybrid(ds.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"], name="Hybrid[tuned-2way]"),
        StageAwareHybrid(ds.products, weight_schedule=WEIGHT_SCHEDULES["all_equal"], name="Hybrid[3way-equal]"),
    ]
    summaries = []
    for m in models:
        print(f"Fitting {m.name} ...")
        m.fit(train_b)
        _, s = evaluate(m, queries, catalog_size=ds.products.shape[0])
        print(f"  done in {s.attrs['seconds']}s")
        summaries.append(s)
    res = pd.concat(summaries, ignore_index=True)
    res.insert(0, "protocol", a.protocol)
    suffix = "_v2" if a.suite == "v2" else ""
    res.to_csv(out / a.protocol / f"hybrid_{a.eval_split}{suffix}.csv", index=False)
    cols = ["model", "stage", "n_queries", "Recall@10", "NDCG@10", "Recall_rep@10", "Recall_expl@10", "Recall@20"]
    if a.suite == "v2":
        cols += ["HR@10", "Coverage@10"]
    md = res[cols].to_markdown(index=False, floatfmt=".4f")
    (out / a.protocol / f"hybrid_{a.eval_split}{suffix}.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
