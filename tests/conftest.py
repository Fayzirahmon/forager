"""Shared test configuration.

Requirement traceability
------------------------
Every test is linked to the requirement(s) it verifies (FR1-FR14, NFR1-NFR9,
see docs/testing/test-plan.md) with the marker

    @pytest.mark.req("FR3", "NFR1")

Tests written before the marker existed are mapped in LEGACY_REQS below
(by test-function name) so the original test files stay untouched.

Run with  TRACE_OUT=test-results/traceability.csv  to write one row per
(test, requirement, outcome); docs/testing/make_report.py turns that file
into the traceability matrix used in the thesis.
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

# ------------------------------------------------------------------ legacy mapping (original 32 tests)
LEGACY_REQS = {
    # tests/test_core.py
    "test_recall_and_ndcg": ["FR9"],
    "test_split_disjoint_and_sizes": ["FR2", "NFR1", "NFR2"],
    "test_first_order_labels": ["FR3", "FR4", "FR5", "NFR1"],
    "test_masked_last_labels": ["FR3", "FR4"],
    "test_baselines_exclude_prefix": ["FR6"],
    # tests/test_hybrid.py
    "test_onboarding_prior_ranks_by_stated_department": ["FR6"],
    "test_content_similarity_ranks_by_text_and_aisle": ["FR6"],
    "test_weight_schedule_shape": ["FR7"],
    "test_hybrid_runs_and_excludes_prefix": ["FR6", "FR7"],
    "test_hybrid_stage0_uses_onboarding_only_schedule": ["FR7"],
    "test_hybrid_reuses_prefitted_components": ["FR7", "NFR6"],
    # tests/test_app_api.py
    "test_bundle_roundtrip": ["NFR5"],
    "test_missing_bundle_gives_helpful_error": ["NFR5"],
    "test_health_and_meta": ["FR11", "FR14"],
    "test_search_matches_all_words_and_ranks_by_popularity": ["FR12"],
    "test_search_department_filter": ["FR12"],
    "test_product_lookup": ["FR12"],
    "test_stage0_hybrid_follows_onboarding": ["FR11", "FR13", "NFR8"],
    "test_stage1_hybrid_switches_to_basket": ["FR13", "NFR8"],
    "test_cart_items_never_recommended_and_duplicates_ignored": ["FR6", "FR12"],
    "test_skipped_onboarding_falls_back_to_popularity": ["FR7", "FR11"],
    "test_api_ranking_is_exactly_the_evaluated_model": ["NFR5"],
    "test_baseline_models_selectable": ["FR14"],
    "test_invalid_requests_rejected": ["FR11"],
    "test_frontend_is_served": ["FR11"],
}


def pytest_configure(config):
    config.addinivalue_line("markers", "req(*ids): requirement ids (FR1-FR14, NFR1-NFR9) this test verifies")
    config.addinivalue_line("markers", "system: needs the real Instacart data and/or the real model bundle")
    config.addinivalue_line("markers", "slow: runs the experiment scripts end to end (about a minute)")
    config.addinivalue_line("markers", "ui: drives the web page in a real browser (needs Playwright + Chromium)")


def _reqs(item) -> list[str]:
    ids = [i for m in item.iter_markers("req") for i in m.args]
    return ids or LEGACY_REQS.get(item.originalname, [])


_ROWS: list[dict] = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    # record the call phase, or setup when it was skipped/failed there
    if rep.when == "call" or (rep.when == "setup" and rep.outcome != "passed"):
        base = item.fspath.basename
        level = ("system" if item.get_closest_marker("system") else
                 "ui" if item.get_closest_marker("ui") else
                 "integration" if item.get_closest_marker("slow") or "api" in base or "service" in base
                 else "unit")
        outcome = "xfail (known defect)" if hasattr(rep, "wasxfail") else rep.outcome
        for r in _reqs(item) or ["(none)"]:
            _ROWS.append({"test": item.nodeid, "file": item.fspath.basename, "requirement": r,
                          "level": level, "outcome": outcome, "seconds": round(rep.duration, 3),
                          "note": getattr(rep, "wasxfail", "")})


def pytest_sessionfinish(session, exitstatus):
    out = os.environ.get("TRACE_OUT")
    if out:
        import platform
        from importlib.metadata import version
        env = {"python": platform.python_version(), "os": platform.system()}
        for pkg in ("pandas", "numpy", "scipy", "scikit-learn", "fastapi", "pytest"):
            try:
                env[pkg] = version(pkg)
            except Exception:
                pass
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        (Path(out).parent / "environment.json").write_text(__import__("json").dumps(env, indent=2))
    if out and _ROWS:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(_ROWS[0]))
            w.writeheader()
            w.writerows(_ROWS)


# ------------------------------------------------------------------ shared synthetic data
def make_synthetic(out: Path, users: int = 400, products: int = 300, seed: int = 7) -> Path:
    """Write a small synthetic dataset with the exact Instacart schema (via scripts/make_sample_data.py)."""
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample_data.py"), "--out", str(out),
                    "--users", str(users), "--products", str(products), "--seed", str(seed)],
                   check=True, capture_output=True)
    return out


@pytest.fixture(scope="session")
def synth_dir(tmp_path_factory) -> Path:
    return make_synthetic(tmp_path_factory.mktemp("synthetic"))


@pytest.fixture(scope="session")
def synth(synth_dir):
    from grocery_rec import load_instacart
    return load_instacart(synth_dir)


@pytest.fixture(scope="session")
def synth_split(synth):
    from grocery_rec import split_users
    return split_users(synth.orders["user_id"].unique(), seed=42)


@pytest.fixture(scope="session")
def synth_train(synth, synth_split):
    return synth.baskets[synth.baskets["user_id"].isin(set(synth_split["train"]))]
