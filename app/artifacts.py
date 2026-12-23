"""Data layer for the demo app.

Fitting the models on the full data takes minutes, so scripts/build_app_artifacts.py fits
them once on TRAIN users only (results/split.csv) and saves app_data/model_bundle.pkl,
which the API loads in seconds. `suite`: "v2" (default, docs/decisions.md D9) or "oct6"."""
from __future__ import annotations

import pickle
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (TUNED_COMPONENTS, ContentSimilarity, GlobalPopularity, ItemCooccurrence,  # noqa: E402
                         OnboardingBoost, OnboardingPrior)
from grocery_rec.data import Dataset  # noqa: E402

BUNDLE_VERSION = 2
SUITES = ("v2", "oct6")
DEFAULT_BUNDLE_PATH = Path(__file__).resolve().parents[1] / "app_data" / "model_bundle.pkl"


@dataclass
class ModelBundle:
    """Everything the API needs at runtime, fitted and ready to serve."""
    catalog: pd.DataFrame        # product_id, product_name, aisle_id, aisle, department_id, department, n_purchases
    departments: pd.DataFrame    # department_id, department, n_products
    aisles: pd.DataFrame         # aisle_id, aisle, department_id, n_products
    components: dict             # "onboarding", "basket" and optionally "content" -> fitted recommenders
                                 # (in v2 "basket" is an OnboardingBoost around the co-occurrence model)
    popularity: GlobalPopularity
    meta: dict = field(default_factory=dict)
    version: int = BUNDLE_VERSION


def _catalog(ds: Dataset, train_baskets: pd.DataFrame) -> pd.DataFrame:
    counts = train_baskets["product_id"].value_counts().rename("n_purchases")
    counts.index.name = "product_id"
    cat = ds.products[["product_id", "product_name", "aisle_id", "aisle", "department_id", "department"]].copy()
    cat = cat.merge(counts.reset_index(), on="product_id", how="left")
    cat["n_purchases"] = cat["n_purchases"].fillna(0).astype(int)
    cat["name_lower"] = cat["product_name"].fillna("").str.lower()
    return cat.sort_values("n_purchases", ascending=False).reset_index(drop=True)


def build_bundle(ds: Dataset, train_users, with_content: bool = False, suite: str = "v2",
                 log=print) -> ModelBundle:
    """Fit all components on TRAIN users' baskets and package them."""
    if suite not in SUITES:
        raise ValueError(f"suite must be one of {SUITES}")
    train_users = set(int(u) for u in train_users)
    train_b = ds.baskets[ds.baskets["user_id"].isin(train_users)]
    log(f"Training on {len(train_users):,} train users, {train_b['order_id'].nunique():,} orders")

    log("Fitting popularity fallback ...")
    popularity = GlobalPopularity("all").fit(train_b)
    t = TUNED_COMPONENTS if suite == "v2" else {"onboarding_kwargs": {}, "cooc_kwargs": {"weighting": "count"}}
    log("Fitting onboarding prior ...")
    onboarding = OnboardingPrior(ds.products, fallback=popularity, **t["onboarding_kwargs"]).fit(train_b)
    log("Fitting item co-occurrence (basket component) ...")
    basket = ItemCooccurrence(fallback=popularity, **t["cooc_kwargs"]).fit(train_b)
    if suite == "v2":
        basket = OnboardingBoost(basket, ds.products, fallback=popularity, **t["boost_kwargs"])
    components = {"onboarding": onboarding, "basket": basket}
    if with_content:
        log("Fitting content similarity (optional, rejected in D5) ...")
        components["content"] = ContentSimilarity(ds.products, fallback=popularity).fit(train_b)

    catalog = _catalog(ds, train_b)
    departments = (catalog.groupby(["department_id", "department"]).size().rename("n_products")
                   .reset_index().sort_values("department"))
    # an aisle belongs to the department most of its products are in
    aisles = (catalog.groupby(["aisle_id", "aisle"])["department_id"]
              .agg(lambda s: int(s.mode().iloc[0])).reset_index())
    aisles["n_products"] = aisles["aisle_id"].map(catalog["aisle_id"].value_counts()).fillna(0).astype(int)
    aisles = aisles.sort_values("aisle")

    meta = {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_train_users": len(train_users),
        "n_train_orders": int(train_b["order_id"].nunique()),
        "n_products": int(len(catalog)),
        "schedule": "tuned_2way",
        "suite": suite,
        "with_content": with_content,
    }
    return ModelBundle(catalog=catalog, departments=departments.reset_index(drop=True),
                       aisles=aisles.reset_index(drop=True), components=components,
                       popularity=popularity, meta=meta)


def save_bundle(bundle: ModelBundle, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)
    return path


def load_bundle(path: str | Path = DEFAULT_BUNDLE_PATH) -> ModelBundle:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Model bundle not found at {path}. Build it first:\n"
            "    python scripts/build_app_artifacts.py --data-dir data/raw")
    with open(path, "rb") as f:
        bundle = pickle.load(f)
    if getattr(bundle, "version", None) != BUNDLE_VERSION:
        raise RuntimeError(f"{path} was built by an older version of the app -- rebuild it.")
    return bundle
