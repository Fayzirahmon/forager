"""System tests on the REAL Instacart data and the REAL model bundle
(FR2, NFR1-NFR5). Skipped automatically when the files are not present,
so the normal test run stays fast:

    python -m pytest -m system            # run only these (needs data/raw + app_data)

Measured numbers (latency, memory, load time) are written to
test-results/system_measurements.json for the test report.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from conftest import ROOT

DATA = Path(os.environ.get("FORAGER_DATA", ROOT / "data" / "raw"))
BUNDLE = Path(os.environ.get("GROCERY_BUNDLE", ROOT / "app_data" / "model_bundle.pkl"))
SPLIT = ROOT / "results" / "split.csv"
MEASURE = Path(os.environ.get("SYSTEM_MEASURE_OUT", ROOT / "test-results" / "system_measurements.json"))

pytestmark = [pytest.mark.system,
              pytest.mark.skipif(not (DATA / "orders.csv").exists(), reason="real Instacart data not present")]
needs_bundle = pytest.mark.skipif(not BUNDLE.exists(), reason="model bundle not built")


def record(**values):
    MEASURE.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(MEASURE.read_text()) if MEASURE.exists() else {}
    data.update(values)
    MEASURE.write_text(json.dumps(data, indent=2))


@pytest.fixture(scope="module")
def orders():
    return pd.read_csv(DATA / "orders.csv", usecols=["order_id", "user_id", "eval_set", "order_number"])


@pytest.fixture(scope="module")
def split():
    sf = pd.read_csv(SPLIT)
    return {k: set(g["user_id"]) for k, g in sf.groupby("split")}


@pytest.fixture(scope="module")
def ds():
    from grocery_rec import load_instacart
    t0 = time.perf_counter()
    d = load_instacart(DATA)
    record(full_data_load_seconds=round(time.perf_counter() - t0, 1),
           n_orders=int(len(d.orders)), n_order_lines=int(len(d.baskets)), n_users=int(d.n_users),
           n_products=int(len(d.products)))
    return d


# ------------------------------------------------------------------ split (FR2, NFR1, NFR2)
@pytest.mark.req("FR2", "NFR2")
def test_saved_split_is_reproducible_from_seed_42(orders):
    from grocery_rec import split_users
    saved = pd.read_csv(SPLIT)
    fresh = split_users(orders["user_id"].unique(), seed=42)
    for part, users in fresh.items():
        assert set(users) == set(saved.loc[saved["split"] == part, "user_id"]), part


@pytest.mark.req("FR2", "NFR1")
def test_real_split_is_a_disjoint_72_8_20_partition(orders, split):
    users = set(orders["user_id"])
    assert split["train"] | split["val"] | split["test"] == users
    assert not (split["train"] & split["val"] or split["train"] & split["test"] or split["val"] & split["test"])
    n = len(users)
    record(split_sizes={k: len(v) for k, v in split.items()})
    assert abs(len(split["train"]) / n - 0.72) < 0.001 and abs(len(split["test"]) / n - 0.20) < 0.001


# ------------------------------------------------------------------ protocol on real data (NFR1)
@pytest.mark.req("FR3", "FR4", "FR5", "NFR1")
@pytest.mark.parametrize("protocol", ["first_order", "masked_last"])
def test_real_queries_respect_the_leakage_rules(ds, split, protocol):
    from grocery_rec import build_queries
    from grocery_rec.protocol import simulate_onboarding
    qs = build_queries(ds, sorted(split["test"]), protocol=protocol, seed=42, max_users=300)
    b = ds.baskets.merge(ds.products[["product_id", "aisle_id", "department_id"]], on="product_id")
    b = b[b["user_id"].isin({q.user_id for q in qs})]
    n_dept = int(ds.products["department_id"].max())
    by_user = dict(tuple(b.groupby("user_id")))
    for q in qs:
        assert q.user_id in split["test"]
        ub = by_user[q.user_id]
        target = ub[ub["order_id"] == q.order_id]
        tn = target["order_number"].iloc[0]
        allowed = ub[ub["order_id"] != q.order_id]
        if protocol == "masked_last":
            allowed = allowed[allowed["order_number"] < tn]
        assert q.onboarding == simulate_onboarding(allowed, n_dept)          # onboarding from allowed history only
        later = set(ub.loc[ub["order_number"] > tn, "product_id"]) if protocol == "first_order" else \
            set(ub.loc[ub["order_number"] < tn, "product_id"])
        assert q.truth_rep == q.truth & later
        assert not set(q.prefix) & q.truth
    record(**{f"leakage_check_{protocol}_queries": len(qs)})


# ------------------------------------------------------------------ the real demo bundle (NFR1, NFR5)
@pytest.fixture(scope="module")
def bundle():
    from app.artifacts import load_bundle
    t0 = time.perf_counter()
    b = load_bundle(BUNDLE)
    record(bundle_load_seconds=round(time.perf_counter() - t0, 2), bundle_mb=round(BUNDLE.stat().st_size / 1e6, 1))
    return b


@needs_bundle
@pytest.mark.req("NFR1", "NFR5")
def test_bundle_was_built_from_the_saved_split(bundle, split):
    assert bundle.meta["n_train_users"] == len(split["train"])
    assert bundle.meta["schedule"] == "tuned_2way"
    assert bundle.meta["n_products"] == 49688


@needs_bundle
@pytest.mark.req("NFR1", "NFR5")
def test_bundle_purchase_counts_come_from_train_users_only(bundle, orders, split):
    lines = pd.concat([pd.read_csv(DATA / "order_products__prior.csv.gz" if not (DATA / "order_products__prior.csv").exists()
                                   else DATA / "order_products__prior.csv", usecols=["order_id", "product_id"],
                                   dtype="int32"),
                       pd.read_csv(DATA / "order_products__train.csv", usecols=["order_id", "product_id"],
                                   dtype="int32")])
    o2u = orders.set_index("order_id")["user_id"]
    lines["user_id"] = lines["order_id"].map(o2u)
    train_counts = lines.loc[lines["user_id"].isin(split["train"]), "product_id"].value_counts()
    all_counts = lines["product_id"].value_counts()
    cat = bundle.catalog.set_index("product_id")["n_purchases"]
    top = cat.sort_values(ascending=False).index[:500]
    assert (cat[top] == train_counts.reindex(top).fillna(0).astype(int)).all()
    assert not (cat[top] == all_counts.reindex(top)).all()         # would only hold if test users leaked in


@needs_bundle
@pytest.mark.req("NFR3", "NFR4")
def test_response_time_and_memory_on_the_real_bundle():
    """400 realistic requests through the full HTTP stack, measured in a separate process."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "measure_serving.py"), "--bundle", str(BUNDLE),
                        "--requests", "400"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    m = json.loads(r.stdout)
    record(serving=m)
    assert m["end_to_end_ms"]["p95"] < 200                      # NFR3
    if m["peak_rss_mb"] is not None:
        assert m["peak_rss_mb"] < 2048                           # NFR4: small next to an 8 GB laptop


@pytest.mark.req("NFR4")
def test_full_data_load_fits_in_memory():
    """Peak memory of loading all 33.8M order lines, measured in a separate process."""
    code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); from grocery_rec import load_instacart; "
            "from measure_serving import peak_memory_mb; load_instacart(%r); print(peak_memory_mb())"
            % (str(ROOT / "src"), str(ROOT / "scripts"), str(DATA)))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    peak = r.stdout.strip().splitlines()[-1]
    if peak == "None":
        pytest.skip("peak memory cannot be measured on this OS")
    peak = float(peak)
    record(peak_rss_mb_full_data_load=round(peak))
    assert peak < 6144                                           # leaves room on an 8 GB laptop


@needs_bundle
@pytest.mark.req("NFR5")
# regression test for D-07 (fixed 6 Oct 2026)
def test_real_bundle_ranks_like_a_fresh_fit_of_the_evaluated_model(ds, split, bundle):
    """Differential test on the real data: the demo's bundle (built earlier, possibly on another machine)
    against the evaluated hybrid fitted fresh here on the same training users."""
    from app.service import RecommenderService
    from grocery_rec import (TUNED_COMPONENTS, WEIGHT_SCHEDULES, GlobalPopularity, ItemCooccurrence, OnboardingBoost,
                             OnboardingPrior, StageAwareHybrid, build_queries)
    t = TUNED_COMPONENTS                                         # the bundle serves Hybrid[v2] (D9)
    train_b = ds.baskets[ds.baskets["user_id"].isin(split["train"])]
    pop = GlobalPopularity("all").fit(train_b)
    cooc = ItemCooccurrence(fallback=pop, **t["cooc_kwargs"]).fit(train_b)
    fresh = StageAwareHybrid(components={"onboarding": OnboardingPrior(ds.products, fallback=pop,
                                                                       **t["onboarding_kwargs"]).fit(train_b),
                                         "basket": OnboardingBoost(cooc, ds.products, fallback=pop, **t["boost_kwargs"])},
                             fallback=pop, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"])
    served = RecommenderService(bundle).models["hybrid"]
    qs = build_queries(ds, sorted(split["test"]), protocol="first_order", seed=42, max_users=1000)
    same = {}
    for q in qs:
        same.setdefault(q.stage, []).append(served.recommend(q, 10) == fresh.recommend(q, 10))
    rates = {str(s): round(sum(v) / len(v), 4) for s, v in sorted(same.items())}
    allq = [x for v in same.values() for x in v]
    record(nfr5_identical_top10_share_by_stage=rates, nfr5_queries=len(allq),
           nfr5_identical_top10_share=round(sum(allq) / len(allq), 4))
    assert sum(allq) / len(allq) >= 0.99      # exact identity is not guaranteed across machines (D-01)
