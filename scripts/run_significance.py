"""Paired Wilcoxon signed-rank significance test: Stage-Aware Hybrid vs the
best single baseline (Item Co-occurrence), per stage and overall.

This closes decisions.md D6, which the hybrid's headline win (Recall@10
0.0807 vs 0.0785 in mvp-results.md) has been resting on without: the margin
is close enough that it needs a real test before being reported as more than
noise in the thesis.

Both models are scored on the exact same query list (same protocol, split,
seed, stages), so per-query Recall@10 / NDCG@10 pairs line up 1:1 by
(user_id, stage) and the paired test is valid.

    python scripts/run_significance.py --data-dir data/raw --protocol first_order --max-test-users 15000
    python scripts/run_significance.py --data-dir data/raw --protocol masked_last --max-test-users 15000
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (WEIGHT_SCHEDULES, ItemCooccurrence, StageAwareHybrid,  # noqa: E402
                         build_queries, evaluate, load_instacart)

METRICS = ("Recall@10", "NDCG@10")


def paired_wilcoxon(per_q_a: pd.DataFrame, per_q_b: pd.DataFrame, metric: str,
                    label_a: str, label_b: str) -> pd.DataFrame:
    """Paired Wilcoxon signed-rank test on `metric`, per stage and pooled ('all')."""
    merged = per_q_a[["user_id", "stage", metric]].merge(
        per_q_b[["user_id", "stage", metric]], on=["user_id", "stage"],
        suffixes=(f"_{label_a}", f"_{label_b}"))
    groups = list(merged.groupby("stage")) + [("all", merged)]
    rows = []
    for stage, g in groups:
        a = g[f"{metric}_{label_a}"].to_numpy()
        b = g[f"{metric}_{label_b}"].to_numpy()
        diff = a - b
        n_nonzero = int((diff != 0).sum())
        row = {"stage": stage, "n_pairs": len(diff), "n_nonzero": n_nonzero,
               "mean_diff": diff.mean(), f"mean_{label_a}": a.mean(), f"mean_{label_b}": b.mean()}
        if n_nonzero < 10:
            row.update(statistic=None, p_value=None, significant=None,
                       note="fewer than 10 non-tied pairs; test skipped")
        else:
            stat, p = wilcoxon(a, b, zero_method="wilcox")
            row.update(statistic=stat, p_value=p, significant=bool(p < 0.05), note="")
        rows.append(row)
    return pd.DataFrame(rows)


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

    out_dir = Path(a.out_dir) / a.protocol
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Loading data ...")
    ds = load_instacart(a.data_dir)

    split_path = Path(a.out_dir) / "split.csv"
    if not split_path.exists():
        raise SystemExit(f"{split_path} not found -- run scripts/run_baselines.py first "
                          "to create the fixed user split.")
    sf = pd.read_csv(split_path)
    split = {k: g["user_id"].to_numpy() for k, g in sf.groupby("split")}
    train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]

    stages = tuple(int(s) for s in a.stages.split(","))
    queries = build_queries(ds, split[a.eval_split], protocol=a.protocol, stages=stages,
                            seed=a.seed, max_users=a.max_test_users)
    print(f"{len(queries):,} queries from {len({q.user_id for q in queries}):,} {a.eval_split} users")

    hybrid = StageAwareHybrid(ds.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"], name="hybrid")
    baseline = ItemCooccurrence("count")
    print("Fitting models ...")
    hybrid.fit(train_b)
    baseline.fit(train_b)

    print("Scoring hybrid ...")
    per_q_hybrid, _ = evaluate(hybrid, queries)
    print("Scoring baseline ...")
    per_q_baseline, _ = evaluate(baseline, queries)

    lines = [f"# Significance test: Stage-Aware Hybrid (tuned_2way) vs Item Co-occurrence",
             f"Protocol: `{a.protocol}` | Split: `{a.eval_split}` | Users: "
             f"{len({q.user_id for q in queries}):,} | Queries: {len(queries):,}",
             "",
             "Paired Wilcoxon signed-rank test on per-query metrics (paired by user_id + stage). "
             "Positive `mean_diff` favours the hybrid. `significant` uses alpha=0.05, uncorrected "
             "for the two metrics tested -- note that when reporting in the thesis.",
             ""]
    for metric in METRICS:
        df = paired_wilcoxon(per_q_hybrid, per_q_baseline, metric, "hybrid", "baseline")
        print(f"\n=== {metric} ===")
        print(df.to_string(index=False))
        lines.append(f"## {metric}\n")
        lines.append(df.to_markdown(index=False, floatfmt=".4f"))
        lines.append("")

    report_path = out_dir / "significance_test.md"
    report_path.write_text("\n".join(lines))
    print(f"\nSaved report to {report_path}")


if __name__ == "__main__":
    main()
