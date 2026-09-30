"""Loading the Instacart Market Basket Analysis dataset.

Expected files in `data_dir` (as downloaded from Kaggle):
    orders.csv, order_products__prior.csv, order_products__train.csv,
    products.csv, aisles.csv, departments.csv

Orders with eval_set == "test" have no products in the public data, so they
are dropped. Prior and train baskets are merged into one table: in this
project the Kaggle prior/train split is NOT used; we make our own user split.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ORDER_DTYPES = {
    "order_id": "int32",
    "user_id": "int32",
    "eval_set": "category",
    "order_number": "int16",
    "order_dow": "int8",
    "order_hour_of_day": "int8",
    "days_since_prior_order": "float32",
}
OP_DTYPES = {
    "order_id": "int32",
    "product_id": "int32",
    "add_to_cart_order": "int16",
    "reordered": "int8",
}


@dataclass
class Dataset:
    orders: pd.DataFrame    # one row per order that has products
    baskets: pd.DataFrame   # order_id, user_id, order_number, product_id, add_to_cart_order, reordered
    products: pd.DataFrame  # product_id, product_name, aisle_id, department_id, aisle, department

    @property
    def n_users(self) -> int:
        return self.orders["user_id"].nunique()


def load_instacart(data_dir: str | Path) -> Dataset:
    data_dir = Path(data_dir)
    missing = [f for f in ("orders.csv", "order_products__prior.csv", "order_products__train.csv",
                           "products.csv", "aisles.csv", "departments.csv")
               if not (data_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing {missing} in {data_dir}. Download the Instacart dataset from Kaggle "
            "(see README) or run scripts/make_sample_data.py for a synthetic sample.")

    orders = pd.read_csv(data_dir / "orders.csv", dtype=ORDER_DTYPES)
    ops = pd.concat(
        [pd.read_csv(data_dir / "order_products__prior.csv", dtype=OP_DTYPES),
         pd.read_csv(data_dir / "order_products__train.csv", dtype=OP_DTYPES)],
        ignore_index=True,
    )
    orders = orders[orders["order_id"].isin(ops["order_id"].unique())].reset_index(drop=True)

    baskets = ops.merge(orders[["order_id", "user_id", "order_number"]], on="order_id", how="inner")
    baskets = baskets.sort_values(["user_id", "order_number", "add_to_cart_order"]).reset_index(drop=True)

    products = pd.read_csv(data_dir / "products.csv")
    aisles = pd.read_csv(data_dir / "aisles.csv")
    departments = pd.read_csv(data_dir / "departments.csv")
    products = products.merge(aisles, on="aisle_id").merge(departments, on="department_id")

    return Dataset(orders=orders, baskets=baskets, products=products)
