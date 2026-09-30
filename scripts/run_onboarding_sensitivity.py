"""Onboarding-noise sensitivity study (decisions.md D2).

The onboarding answers used everywhere else in this project are simulated
noise-free (top departments/aisles read straight off the user's own history).
That is generous: a real new user might mis-state or only partially remember
their preferences at sign-up. This script re-evaluates OnboardingPrior alone
and the tuned stage-aware hybrid at onboarding_noise in {0, 0.25, 0.5}
(`build_queries(..., onboarding_noise=...)` already implements the corruption,
see protocol.py:simulate_onboarding) to show how much of the reported gain
survives imperfect onboarding answers.

    python scripts/run_onboarding_sensitivity.py --data-dir data/raw --protocol first_order --max-test-users 15000
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (WEIGHT_SCHEDULES, OnboardingPrior, StageAwareHybrid,  # noqa: E402
                         build_queries, evaluate, load_instacart)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--protocol", default="first_order", choices=["first_order", "masked_last"])
    ap.add_argument("--eval-split", default="test", choices=["val", "test"])
    ap.add_argument("--max-test-users", type=int, default=None)
    ap.add_argument("--stages", default="0,1,2,3")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--noise-levels", default="0,0.25,0.5")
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

    onboarding = OnboardingPrior(ds.products)
    hybrid = StageAwareHybrid(ds.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"], name="hybrid[tuned_2way]")
    print("Fitting models ...")
    onboarding.fit(train_b)
    hybrid.fit(train_b)

    noise_levels = [float(x) for x in a.noise_levels.split(",")]
    rows = []
    for noise in noise_levels:
        # Same seed every time -> only the onboarding corruption changes between runs,
        # not which users/stages are sampled (max_users, when set, uses this seed too).
        queries = build_queries(ds, split[a.eval_split], protocol=a.protocol, stages=stages,
                                onboarding_noise=noise, seed=a.seed, max_users=a.max_test_users)
        print(f"noise={noise}: {len(queries):,} queries")
        for model in (onboarding, hybrid):
            _, summary = evaluate(model, queries)
            all_row = summary[summary["stage"] == "all"].iloc[0]
            rows.append({
                "noise": noise, "model": all_row["model"], "n_queries": all_row["n_queries"],
                "Recall@10": all_row["Recall@10"], "NDCG@10": all_row["NDCG@10"],
                "Recall_rep@10": all_row["Recall_rep@10"], "Recall_expl@10": all_row["Recall_expl@10"],
            })

    res = pd.DataFrame(rows)
    # % change relative to each model's own noise=0 row, so the sensitivity is easy to read off.
    base = res[res["noise"] == 0.0].set_index("model")["Recall@10"]
    res["Recall@10_pct_of_noise0"] = res.apply(
        lambda r: 100.0 * r["Recall@10"] / base[r["model"]] if r["model"] in base.index else None, axis=1)

    res.to_csv(out_dir / "onboarding_noise_sensitivity.csv", index=False)
    md = res.to_markdown(index=False, floatfmt=".4f")
    (out_dir / "onboarding_noise_sensitivity.md").write_text(md)
    print("\n" + md)
    print(f"\nSaved report to {out_dir / 'onboarding_noise_sensitivity.md'}")


if __name__ == "__main__":
    main()
