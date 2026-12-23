"""Cross-version reproducibility check (defects D-01 and D-07).

Fits popularity, the onboarding prior and item co-occurrence on the real training users
with whatever pandas / NumPy this interpreter has, and compares them with the demo's
model file. Run it once in each environment to be compared:

    python docs/testing/cross_version_check.py            # prints one JSON line

The results of the 6 Oct 2026 check (pandas 2.3.3 / NumPy 2.2.6 and pandas 3.0.5 /
NumPy 2.5.3, both identical) are in test-results/cross_version_check.json.
Needs data/raw (the Instacart CSVs), results/split.csv and app_data/model_bundle.pkl,
and about 3.5 GB of memory.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from grocery_rec import GlobalPopularity, ItemCooccurrence, OnboardingPrior, load_instacart  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--split", default=str(ROOT / "results" / "split.csv"))
    ap.add_argument("--bundle", default=str(ROOT / "app_data" / "model_bundle.pkl"))
    a = ap.parse_args()

    ds = load_instacart(a.data_dir)
    split = pd.read_csv(a.split)
    train_users = set(split.loc[split["split"] == "train", "user_id"])
    train_b = ds.baskets[ds.baskets["user_id"].isin(train_users)]
    with open(a.bundle, "rb") as f:
        bundle = pickle.load(f)

    pop = GlobalPopularity("all").fit(train_b)
    onb = OnboardingPrior(ds.products).fit(train_b)
    co = ItemCooccurrence("count").fit(train_b)
    b_onb, b_co = bundle.components["onboarding"], bundle.components["basket"]
    out = {
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "popularity_identical": pop.ranking_ == bundle.popularity.ranking_,
        "onboarding_identical": onb.by_dept_ == b_onb.by_dept_ and onb.by_aisle_ == b_onb.by_aisle_,
        "cooc_items_identical": bool(np.array_equal(co.items_, b_co.items_)),
        "cooc_neighbours_identical": bool(np.array_equal(co.neigh_idx_, b_co.neigh_idx_)),
        "cooc_weights_identical": bool(np.array_equal(co.neigh_w_, b_co.neigh_w_)),
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
