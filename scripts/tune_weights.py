"""Grid-search the stage weight schedule on VALIDATION users only (never test).

Fits OnboardingPrior, ItemCooccurrence and ContentSimilarity once, then
evaluates every named schedule in WEIGHT_SCHEDULES by reusing those fitted
components (cheap: no refitting per candidate). Writes
results/<protocol>/weight_tuning_val.csv/.md and prints the winner by
Recall@10 -- but ALSO prints the Recall_rep/Recall_expl breakdown for every
schedule, because earlier tuning showed a repeat vs. explore trade-off that a
single "best Recall@10" number can hide (see docs/decisions.md D5).

    python scripts/tune_weights.py --data-dir data/raw --protocol first_order
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (WEIGHT_SCHEDULES, ContentSimilarity, GlobalPopularity, ItemCooccurrence,  # noqa: E402
                         OnboardingPrior, StageAwareHybrid, build_queries, evaluate, load_instacart)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--max-val-users", type=int, default=None)
    ap.add_argument("--stages", default="0,1,2,3")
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

    stages = tuple(int(s) for s in a.stages.split(","))
    val_queries = build_queries(ds, split["val"], protocol=a.protocol, stages=stages,
                                seed=a.seed, max_users=a.max_val_users)
    print(f"{len(val_queries):,} queries from {len({q.user_id for q in val_queries}):,} validation users")

    print("Fitting shared components (onboarding, co-occurrence, content, popularity fallback) once ...")
    onboarding = OnboardingPrior(ds.products).fit(train_b)
    cooc = ItemCooccurrence("count").fit(train_b)
    content = ContentSimilarity(ds.products).fit(train_b)
    fallback = GlobalPopularity("all").fit(train_b)
    components = {"onboarding": onboarding, "basket": cooc, "content": content}

    rows = []
    for name, schedule in WEIGHT_SCHEDULES.items():
        model = StageAwareHybrid(components=components, fallback=fallback, weight_schedule=schedule, name=name)
        model.fit(train_b)  # no-op refit (components already fitted); just refits the shared fallback
        _, s = evaluate(model, val_queries, catalog_size=ds.products.shape[0])
        row = s[s.stage == "all"].iloc[0].to_dict()
        row["schedule"] = name
        print(f"  {name:<22} Recall@10={row['Recall@10']:.4f}  NDCG@10={row['NDCG@10']:.4f}  "
             f"Recall_rep@10={row['Recall_rep@10']:.4f}  Recall_expl@10={row['Recall_expl@10']:.4f}  "
             f"({s.attrs['seconds']}s)")
        rows.append(row)

    res = pd.DataFrame(rows).sort_values("Recall@10", ascending=False)
    cols = ["schedule", "n_queries", "Recall@10", "NDCG@10", "Recall_rep@10", "Recall_expl@10", "Recall@20"]
    res[cols].to_csv(out / a.protocol / "weight_tuning_val.csv", index=False)
    (out / a.protocol / "weight_tuning_val.md").write_text(res[cols].to_markdown(index=False, floatfmt=".4f"))

    best = res.iloc[0]
    print(f"\nBest by Recall@10 on validation: '{best['schedule']}' "
         f"(Recall@10={best['Recall@10']:.4f}, Recall_expl@10={best['Recall_expl@10']:.4f})")
    best_expl = res.sort_values("Recall_expl@10", ascending=False).iloc[0]
    if best_expl["schedule"] != best["schedule"]:
        print(f"Best by Recall_expl@10 instead: '{best_expl['schedule']}' "
             f"(Recall@10={best_expl['Recall@10']:.4f}, Recall_expl@10={best_expl['Recall_expl@10']:.4f}) "
             "-- confirms the repeat/explore trade-off; report both in Chapter 4.")


if __name__ == "__main__":
    main()
