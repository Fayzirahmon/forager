"""Paired significance test: Stage-Aware Hybrid vs Item Co-occurrence, per stage and overall.

Both models score the same queries, so per-query Recall@10 / NDCG@10 pair up by
(user_id, stage). Default: Wilcoxon signed-rank (6 Oct run). `--suite v2` (D9) tests the
v2 hybrid against the tuned baseline and the 6 Oct hybrid with a paired randomisation
test and a 95% bootstrap interval, with Wilcoxon beside them (Wilcoxon is unreliable for
mean differences with large samples, Urbano et al., 2019).

    python scripts/run_significance.py --data-dir data/raw --protocol first_order --max-test-users 15000"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (TUNED_COMPONENTS, WEIGHT_SCHEDULES, ItemCooccurrence, StageAwareHybrid,  # noqa: E402
                         build_queries, evaluate, load_instacart)

METRICS = ("Recall@10", "NDCG@10")
N_PERMUTATIONS = 10_000
N_BOOTSTRAP = 2_000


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


def randomisation_p(diff: np.ndarray, rng: np.random.Generator, n_perm: int = N_PERMUTATIONS,
                    batch: int = 500) -> float:
    """Two-sided paired randomisation test on the mean difference: under the null
    hypothesis each pair's sign is arbitrary, so flip signs at random n_perm
    times and count how often |mean| reaches the observed one."""
    obs = abs(diff.mean())
    hits = 0
    for start in range(0, n_perm, batch):
        n = min(batch, n_perm - start)
        signs = rng.integers(0, 2, size=(n, len(diff)), dtype=np.int8) * 2 - 1
        hits += int((np.abs(signs @ diff) / len(diff) >= obs - 1e-12).sum())
    return (hits + 1) / (n_perm + 1)


def paired_tests(per_q_a: pd.DataFrame, per_q_b: pd.DataFrame, metric: str,
                 label_a: str, label_b: str, rng: np.random.Generator) -> pd.DataFrame:
    """Randomisation test, bootstrap interval and Wilcoxon on `metric`, per stage and pooled ('all')."""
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
               f"mean_{label_a}": a.mean(), f"mean_{label_b}": b.mean(), "mean_diff": diff.mean()}
        if n_nonzero == 0:
            row.update(ci95_low=0.0, ci95_high=0.0, p_randomisation=1.0, p_wilcoxon=None, significant=False)
        else:
            boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(N_BOOTSTRAP)])
            p_rand = randomisation_p(diff, rng)
            p_wil = wilcoxon(a, b, zero_method="wilcox").pvalue if n_nonzero >= 10 else None
            row.update(ci95_low=np.percentile(boots, 2.5), ci95_high=np.percentile(boots, 97.5),
                       p_randomisation=p_rand, p_wilcoxon=p_wil, significant=bool(p_rand < 0.05))
        rows.append(row)
    return pd.DataFrame(rows)


def per_user_test(per_q_a: pd.DataFrame, per_q_b: pd.DataFrame, metric: str,
                  rng: np.random.Generator) -> dict:
    """Pooled comparison with the USER as the unit: each user's differences are averaged
    over their stages first, so the four queries of one shopper count as one pair. The
    per-stage rows need no such step (one query per user per stage)."""
    merged = per_q_a[["user_id", "stage", metric]].merge(
        per_q_b[["user_id", "stage", metric]], on=["user_id", "stage"], suffixes=("_a", "_b"))
    diff = (merged[f"{metric}_a"] - merged[f"{metric}_b"]).groupby(merged["user_id"]).mean().to_numpy()
    boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(N_BOOTSTRAP)])
    return {"metric": metric, "n_users": len(diff), "n_nonzero": int((diff != 0).sum()), "mean_diff": diff.mean(),
            "ci95_low": np.percentile(boots, 2.5), "ci95_high": np.percentile(boots, 97.5),
            "p_randomisation": randomisation_p(diff, rng)}


def main_v2(a, ds, train_b, queries, out_dir):
    t = TUNED_COMPONENTS
    switch = WEIGHT_SCHEDULES["tuned_2way"]
    hybrid = StageAwareHybrid(ds.products, weight_schedule=switch, onboarding_kwargs=t["onboarding_kwargs"],
                              cooc_kwargs=t["cooc_kwargs"], boost_kwargs=t["boost_kwargs"], name="Hybrid[v2]")
    baseline = ItemCooccurrence(**t["cooc_kwargs"])
    old = StageAwareHybrid(ds.products, weight_schedule=switch, name="Hybrid[tuned-2way]")
    per_q = {}
    for label, m in (("v2", hybrid), ("cooc", baseline), ("oct6", old)):
        print(f"Fitting and scoring {m.name} ...")
        m.fit(train_b)
        per_q[label], _ = evaluate(m, queries)

    rng = np.random.default_rng(a.seed)
    n_users = len({q.user_id for q in queries})
    lines = ["# Significance test (round 3): Hybrid[v2] vs the tuned baseline and the 6 Oct hybrid",
             f"Protocol: `{a.protocol}` | Split: `{a.eval_split}` | Users: {n_users:,} | Queries: {len(queries):,}",
             "",
             f"Paired by query (user_id + stage), the same unit as the result tables. `p_randomisation`: "
             f"two-sided paired randomisation (sign-flip) test on the mean difference, {N_PERMUTATIONS:,} "
             f"random sign flips, seed {a.seed}; this is the main test. `ci95`: bootstrap interval of the mean "
             f"difference ({N_BOOTSTRAP:,} resamples). `p_wilcoxon`: signed-rank test, shown for comparison "
             "with the 6 Oct report. Positive `mean_diff` favours the first model. `significant` = "
             "p_randomisation < 0.05, uncorrected for the stages and metrics tested.",
             ""]
    comparisons = ((f"Hybrid[v2] vs {baseline.name} (tuned co-occurrence baseline)", "v2", "cooc"),
                   ("Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)", "v2", "oct6"))
    for title, la, lb in comparisons:
        lines += [f"## {title}", ""]
        for metric in METRICS:
            df = paired_tests(per_q[la], per_q[lb], metric, la, lb, rng)
            print(f"\n=== {title}: {metric} ===")
            print(df.to_string(index=False))
            lines += [f"### {metric}", "", df.to_markdown(index=False, floatfmt=".4f"), ""]
    # Robustness check added 27 Oct 2026: the pooled 'all' rows above pair queries, so one user's
    # stages count as separate pairs. Repeat the pooled test with the user as the unit. It has its
    # own random generator, so every number above is unchanged by it.
    rng_user = np.random.default_rng([a.seed, 1])
    rows = [dict(comparison=title, **per_user_test(per_q[la], per_q[lb], metric, rng_user))
            for title, la, lb in comparisons for metric in METRICS]
    lines += ["## Pooled over all stages, with the user as the unit", "",
              "Each user's differences are averaged over their stages before testing, so every user is one "
              f"pair. Same randomisation test ({N_PERMUTATIONS:,} sign flips) and bootstrap ({N_BOOTSTRAP:,} "
              "resamples of users).", "",
              pd.DataFrame(rows).to_markdown(index=False, floatfmt=".4f"), ""]
    print(pd.DataFrame(rows).to_string(index=False))
    # Why the per-user mean is larger than the per-query one: users with small first baskets
    # contribute only the early stages, where the gain is largest. Descriptive, no randomness.
    m = per_q["v2"][["user_id", "stage", "Recall@10"]].merge(
        per_q["cooc"][["user_id", "stage", "Recall@10"]], on=["user_id", "stage"], suffixes=("_v2", "_cooc"))
    m["diff"] = m["Recall@10_v2"] - m["Recall@10_cooc"]
    m["first basket"] = m.groupby("user_id")["stage"].transform("size").map(
        {1: "1 item", 2: "2 items", 3: "3 items", 4: "4 or more items"})
    by_size = m.pivot_table(index="first basket", columns="stage", values="diff", aggfunc="mean")
    by_size.insert(0, "users", m.groupby("first basket")["user_id"].nunique())
    lines += ["## Recall@10 difference (v2 minus tuned co-occurrence) by size of the target basket", "",
              "Rows: users grouped by how many stages their target basket allows (a basket of n items gives "
              "stages 0 to n-1, at most 3). Cells: mean per-query difference.", "",
              by_size.reset_index().to_markdown(index=False, floatfmt=".4f"), ""]
    report_path = out_dir / "significance_test_v2.md"
    report_path.write_text("\n".join(lines))
    print(f"\nSaved report to {report_path}")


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
                    help="oct6 = the 6 Oct Wilcoxon report; v2 = round-3 models with the randomisation test (D9)")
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
    if a.suite == "v2":
        main_v2(a, ds, train_b, queries, out_dir)
        return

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
             "for the two metrics tested.",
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
