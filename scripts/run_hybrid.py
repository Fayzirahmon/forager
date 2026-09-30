"""Evaluate onboarding-alone, co-occurrence-alone, and the stage-aware hybrid
(plus its fixed-equal-weight ablation) against the frequency baselines.

Uses the SAME fixed user split as run_baselines.py (results/split.csv) so all
numbers are directly comparable.

    python scripts/run_hybrid.py --data-dir data/raw --protocol first_order --max-test-users 15000
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (WEIGHT_SCHEDULES, ContentSimilarity, GlobalPopularity, ItemCooccurrence,  # noqa: E402
                         OnboardingPrior, StageAwareHybrid, build_queries, evaluate, load_instacart,
                         split_users)
from grocery_rec.protocol import split_to_frame  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--eval-split", default="test", choices=["val", "test"])
    ap.add_argument("--max-test-users", type=int, default=None)
    ap.add_argument("--stages", default="0,1,2,3")
    ap.add_argument("--seed", type=int, default=42)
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

    models = [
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
    res.to_csv(out / a.protocol / f"hybrid_{a.eval_split}.csv", index=False)
    cols = ["model", "stage", "n_queries", "Recall@10", "NDCG@10", "Recall_rep@10", "Recall_expl@10", "Recall@20"]
    md = res[cols].to_markdown(index=False, floatfmt=".4f")
    (out / a.protocol / f"hybrid_{a.eval_split}.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
