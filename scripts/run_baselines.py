"""Evaluate the baselines under the cold-start protocol.

    python scripts/run_baselines.py --data-dir data/raw --protocol first_order
    python scripts/run_baselines.py --data-dir data/raw --protocol masked_last --max-test-users 5000

Writes results/<protocol>/baselines_summary.csv (+ .md) and the user split
results/split.csv, which you must keep fixed for every later experiment.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (GlobalPopularity, ItemCooccurrence, build_queries, evaluate,  # noqa: E402
                         load_instacart, split_users)
from grocery_rec.protocol import split_to_frame  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--eval-split", default="test", choices=["val", "test"])
    ap.add_argument("--max-test-users", type=int, default=None, help="subsample for speed")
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
    print({k: len(v) for k, v in split.items()})

    train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]
    stages = tuple(int(s) for s in a.stages.split(","))
    queries = build_queries(ds, split[a.eval_split], protocol=a.protocol, stages=stages,
                            seed=a.seed, max_users=a.max_test_users)
    print(f"{len(queries):,} queries from {len({q.user_id for q in queries}):,} {a.eval_split} users")

    models = [GlobalPopularity("all"), GlobalPopularity("first_order"),
              ItemCooccurrence("count"), ItemCooccurrence("cosine")]
    summaries = []
    for m in models:
        print(f"Fitting {m.name} ...")
        m.fit(train_b)
        _, s = evaluate(m, queries, catalog_size=ds.products.shape[0])
        print(f"  done in {s.attrs['seconds']}s")
        summaries.append(s)
    res = pd.concat(summaries, ignore_index=True)
    res.insert(0, "protocol", a.protocol)
    res.to_csv(out / a.protocol / f"baselines_{a.eval_split}.csv", index=False)
    cols = ["model", "stage", "n_queries", "Recall@10", "NDCG@10", "Recall_rep@10", "Recall_expl@10", "Recall@20"]
    md = res[cols].to_markdown(index=False, floatfmt=".4f")
    (out / a.protocol / f"baselines_{a.eval_split}.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
