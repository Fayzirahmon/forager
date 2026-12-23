"""End-to-end (integration) tests: every experiment script is run on a small
synthetic dataset with the real Instacart schema, exactly as the thesis runs
them on the real data (FR8, FR9, FR10, NFR1, NFR2).

The synthetic numbers mean nothing; these tests check that the pipeline runs,
writes the expected files, never lets validation/test users into training,
never tunes on test users, and gives identical numbers when run twice.
"""
import importlib.util
import runpy
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from conftest import ROOT

pytestmark = pytest.mark.slow
SCRIPTS = ROOT / "scripts"
FAST = ["--max-test-users", "60"]


def run(script, *args, cwd=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                       cwd=cwd)
    assert r.returncode == 0, f"{script} failed:\n{r.stdout[-2000:]}\n{r.stderr[-3000:]}"
    return r.stdout


@pytest.fixture(scope="module")
def results(synth_dir, tmp_path_factory):
    """Run the whole experimental pipeline once, in the order the README gives."""
    out = tmp_path_factory.mktemp("results")
    d = ["--data-dir", synth_dir, "--out-dir", out]
    for protocol in ("first_order", "masked_last"):
        p = ["--protocol", protocol]
        run("run_baselines.py", *d, *p, *FAST)
        run("tune_weights.py", *d, *p, "--max-val-users", "40")
        run("run_hybrid.py", *d, *p, *FAST)
        run("run_significance.py", *d, *p, *FAST)
        run("run_onboarding_sensitivity.py", *d, *p, *FAST)
    run("run_eda.py", "--data-dir", synth_dir, "--out-dir", out / "eda")
    run("build_app_artifacts.py", "--data-dir", synth_dir, "--split", out / "split.csv", "--out", out / "bundle.pkl")
    return out


@pytest.mark.req("FR9", "FR10")
def test_pipeline_writes_every_expected_output(results):
    for protocol in ("first_order", "masked_last"):
        for f in ("baselines_test.csv", "weight_tuning_val.csv", "hybrid_test.csv", "significance_test.md",
                  "onboarding_noise_sensitivity.csv"):
            assert (results / protocol / f).exists(), f"{protocol}/{f} missing"
    assert (results / "eda" / "eda_summary.md").exists()
    assert (results / "bundle.pkl").exists()


@pytest.mark.req("FR9")
def test_result_tables_have_per_stage_rows_and_both_cutoffs(results):
    res = pd.read_csv(results / "first_order" / "hybrid_test.csv")
    assert set(res["stage"].astype(str)) == {"0", "1", "2", "3", "all"}
    for col in ("Recall@10", "NDCG@10", "HR@10", "Recall_rep@10", "Recall_expl@10", "Coverage@10",
                "Recall@20", "NDCG@20", "HR@20", "Coverage@20"):
        assert col in res.columns
        assert res[col].between(0, 1).all(), col
    assert {"Hybrid[tuned-2way]", "ItemCooc[count]", "GlobalPop[all]"} <= set(res["model"])


@pytest.mark.req("FR10")
def test_significance_report_tests_both_metrics(results):
    text = (results / "first_order" / "significance_test.md").read_text()
    assert "Wilcoxon" in text and "## Recall@10" in text and "## NDCG@10" in text


@pytest.mark.req("FR10", "FR5")
def test_noise_study_covers_three_noise_levels_for_both_models(results):
    res = pd.read_csv(results / "first_order" / "onboarding_noise_sensitivity.csv")
    assert sorted(res["noise"].unique()) == [0.0, 0.25, 0.5]
    assert res["model"].nunique() == 2
    assert (res.loc[res["noise"] == 0, "Recall@10_pct_of_noise0"] == 100).all()


@pytest.mark.req("FR2", "NFR2")
def test_all_scripts_share_one_fixed_split(results, synth):
    sf = pd.read_csv(results / "split.csv")
    assert set(sf["user_id"]) == set(synth.orders["user_id"])
    assert sf["user_id"].is_unique
    shares = sf["split"].value_counts(normalize=True)
    assert shares["train"] == pytest.approx(0.72, abs=0.01) and shares["test"] == pytest.approx(0.20, abs=0.01)


@pytest.mark.req("NFR2")
def test_rerun_reproduces_identical_numbers(results, synth_dir, tmp_path):
    """Run the main experiment again into a fresh folder with the same split: every number must match."""
    (tmp_path / "split.csv").write_bytes((results / "split.csv").read_bytes())
    run("run_hybrid.py", "--data-dir", synth_dir, "--out-dir", tmp_path, "--protocol", "first_order", *FAST)
    a = pd.read_csv(results / "first_order" / "hybrid_test.csv")
    b = pd.read_csv(tmp_path / "first_order" / "hybrid_test.csv")
    pd.testing.assert_frame_equal(a, b)


# ------------------------------------------------------------------ leakage guards on the real scripts
def _run_in_process(monkeypatch, script, argv):
    """Run a script's main() in this process so its calls can be observed."""
    monkeypatch.setattr(sys, "argv", [script, *map(str, argv)])
    runpy.run_path(str(SCRIPTS / script), run_name="__main__")


@pytest.fixture
def spy(monkeypatch):
    """Record which users reach build_queries and which users' baskets reach any fit()."""
    import grocery_rec
    from grocery_rec import baselines

    seen = {"query_users": set(), "fit_users": set()}
    real_bq = grocery_rec.build_queries

    def build_queries(ds, users, *a, **kw):
        seen["query_users"] |= set(int(u) for u in users)
        return real_bq(ds, users, *a, **kw)

    real_fit = baselines.GlobalPopularity.fit   # every model fits a popularity fallback on its training data

    def fit(self, train_baskets):
        seen["fit_users"] |= set(train_baskets["user_id"].unique().tolist())
        return real_fit(self, train_baskets)

    monkeypatch.setattr(grocery_rec, "build_queries", build_queries)
    monkeypatch.setattr(baselines.GlobalPopularity, "fit", fit)
    return seen


@pytest.mark.req("FR8", "NFR1")
def test_tuning_sees_validation_users_only(spy, monkeypatch, results, synth_dir):
    _run_in_process(monkeypatch, "tune_weights.py", ["--data-dir", synth_dir, "--out-dir", results,
                                                    "--max-val-users", "30"])
    split = pd.read_csv(results / "split.csv").groupby("split")["user_id"].apply(set)
    assert spy["query_users"], "the spy saw no query users -- the check would be vacuous"
    assert spy["query_users"] <= split["val"]
    assert not spy["query_users"] & split["test"]
    assert spy["fit_users"] <= split["train"]


@pytest.mark.req("NFR1", "FR10")
@pytest.mark.parametrize("script", ["run_baselines.py", "run_hybrid.py", "run_significance.py",
                                    "run_onboarding_sensitivity.py"])
def test_reported_experiments_train_on_train_users_and_score_test_users(spy, monkeypatch, results, synth_dir, script):
    """Every script that produces a number for Chapter 4 fits on TRAIN users only and scores TEST users only."""
    _run_in_process(monkeypatch, script, ["--data-dir", synth_dir, "--out-dir", results, *FAST])
    split = pd.read_csv(results / "split.csv").groupby("split")["user_id"].apply(set)
    assert spy["query_users"], "the spy saw no query users -- the check would be vacuous"
    assert spy["query_users"] <= split["test"]
    assert spy["fit_users"] and spy["fit_users"] <= split["train"]


@pytest.mark.req("NFR1", "NFR5")
def test_demo_bundle_is_trained_on_train_users_only(spy, monkeypatch, results, synth_dir, tmp_path):
    _run_in_process(monkeypatch, "build_app_artifacts.py", ["--data-dir", synth_dir, "--split",
                                                           results / "split.csv", "--out", tmp_path / "b.pkl"])
    split = pd.read_csv(results / "split.csv").groupby("split")["user_id"].apply(set)
    assert spy["fit_users"] == split["train"]


@pytest.mark.req("NFR5")
def test_demo_serves_exactly_the_evaluated_hybrid(results, synth, synth_split):
    """The bundle the demo loads must rank exactly like the hybrid evaluated in run_hybrid.py (Hybrid[v2])."""
    from app.artifacts import load_bundle
    from app.service import RecommenderService
    from grocery_rec import TUNED_COMPONENTS, WEIGHT_SCHEDULES, StageAwareHybrid, build_queries

    svc = RecommenderService(load_bundle(results / "bundle.pkl"))
    train_b = synth.baskets[synth.baskets["user_id"].isin(synth_split["train"])]
    evaluated = StageAwareHybrid(synth.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"],
                                 **TUNED_COMPONENTS).fit(train_b)
    for q in build_queries(synth, synth_split["test"], protocol="first_order", max_users=40):
        served = [i["product_id"] for i in svc.recommend(q.onboarding, q.prefix, 10)["items"]]
        assert served == evaluated.recommend(q, 10)


# ------------------------------------------------------------------ the significance helper itself
def _significance_module():
    spec = importlib.util.spec_from_file_location("run_significance", SCRIPTS / "run_significance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.req("FR10")
def test_paired_wilcoxon_detects_a_real_difference_and_skips_ties():
    mod = _significance_module()
    rng = np.random.default_rng(0)
    n = 400
    base = pd.DataFrame({"user_id": range(n), "stage": 0, "Recall@10": rng.random(n)})
    better = base.assign(**{"Recall@10": base["Recall@10"] + 0.05 + rng.normal(0, 0.02, n)})
    res = mod.paired_wilcoxon(better, base, "Recall@10", "a", "b").set_index("stage")
    assert res.loc["all", "significant"] and res.loc["all", "mean_diff"] > 0
    same = mod.paired_wilcoxon(base, base, "Recall@10", "a", "b").set_index("stage")
    assert same.loc["all", "p_value"] is None or pd.isna(same.loc["all", "p_value"])   # all ties -> skipped
    # perfectly balanced differences (+d and -d of the same sizes): no effect, must not be significant
    d = np.repeat(rng.uniform(0.01, 0.1, n // 2), 2) * np.tile([1, -1], n // 2)
    balanced = base.assign(**{"Recall@10": base["Recall@10"] + d})
    res = mod.paired_wilcoxon(balanced, base, "Recall@10", "a", "b").set_index("stage")
    assert not res.loc["all", "significant"] and res.loc["all", "p_value"] > 0.9
