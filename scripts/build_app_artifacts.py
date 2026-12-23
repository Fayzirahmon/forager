"""Train the demo app's models ONCE and save them as app_data/model_bundle.pkl.

Uses the fixed user split (results/split.csv) and fits on TRAIN users only,
so the app serves exactly the model evaluated in the thesis: the v2 hybrid
(docs/decisions.md D9) by default, or the 6 Oct one with --suite oct6.

    python scripts/build_app_artifacts.py --data-dir data/raw
    python scripts/build_app_artifacts.py --data-dir data/raw --suite oct6 --out app_data/oct6_bundle.pkl
    python scripts/build_app_artifacts.py --data-dir data/sample --out app_data/sample_bundle.pkl   # quick test

Full data: expect a few minutes and 4-6 GB of RAM (same as run_hybrid.py).
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from app.artifacts import DEFAULT_BUNDLE_PATH, build_bundle, save_bundle  # noqa: E402
from grocery_rec import load_instacart, split_users  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--split", default="results/split.csv",
                    help="fixed user split; if missing, the same seed-42 split is recomputed")
    ap.add_argument("--out", default=str(DEFAULT_BUNDLE_PATH))
    ap.add_argument("--with-content", action="store_true",
                    help="also fit ContentSimilarity (explored-but-rejected component, D5)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--suite", default="v2", choices=["v2", "oct6"],
                    help="v2 = round-3 tuned models (D9); oct6 = the models of the 6 Oct run")
    a = ap.parse_args()

    t0 = time.time()
    print(f"Loading data from {a.data_dir} ...")
    ds = load_instacart(a.data_dir)

    split_path = Path(a.split)
    if split_path.exists():
        sf = pd.read_csv(split_path)
        train_users = sf.loc[sf["split"] == "train", "user_id"].to_numpy()
        known = set(ds.orders["user_id"].unique())
        if not set(train_users) <= known:
            raise SystemExit(f"{split_path} does not match {a.data_dir} (different dataset?). "
                             "Pass --split with a split for this data, or a non-existent path to recompute.")
        print(f"Using fixed split {split_path}")
    else:
        train_users = split_users(ds.orders["user_id"].unique(), seed=a.seed)["train"]
        print(f"{split_path} not found; recomputed the seed-{a.seed} split")

    bundle = build_bundle(ds, train_users, with_content=a.with_content, suite=a.suite)
    bundle.meta["data_dir"] = str(a.data_dir)
    out = save_bundle(bundle, a.out)
    size_mb = out.stat().st_size / 1e6
    print(f"Saved {out} ({size_mb:.1f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
