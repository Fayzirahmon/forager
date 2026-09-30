"""Generate a SMALL SYNTHETIC dataset with exactly the Instacart file schema.

Purpose: lets you run and test the whole pipeline before the real data is
downloaded. The numbers it produces mean nothing - never report them.

    python scripts/make_sample_data.py --out data/sample --users 3000
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/sample")
    ap.add_argument("--users", type=int, default=3000)
    ap.add_argument("--products", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    n_dept, n_aisle, n_prod = 21, 134, a.products
    departments = pd.DataFrame({"department_id": range(1, n_dept + 1),
                                "department": [f"dept_{i}" for i in range(1, n_dept + 1)]})
    aisle_dept = rng.integers(1, n_dept + 1, n_aisle)
    aisles = pd.DataFrame({"aisle_id": range(1, n_aisle + 1), "aisle": [f"aisle_{i}" for i in range(1, n_aisle + 1)]})
    prod_aisle = rng.integers(1, n_aisle + 1, n_prod)
    products = pd.DataFrame({"product_id": range(1, n_prod + 1),
                             "product_name": [f"Product {i}" for i in range(1, n_prod + 1)],
                             "aisle_id": prod_aisle, "department_id": aisle_dept[prod_aisle - 1]})
    prod_dept = products["department_id"].to_numpy()
    base_pop = 1.0 / np.arange(1, n_prod + 1) ** 0.9
    rng.shuffle(base_pop)
    partner = np.arange(n_prod) ^ 1  # complementary pairs (0,1), (2,3), ...

    orders, ops, oid = [], [], 1
    for u in range(1, a.users + 1):
        fav = rng.choice(np.arange(1, n_dept + 1), 3, replace=False)
        w = base_pop * np.where(np.isin(prod_dept, fav), 6.0, 1.0)
        w /= w.sum()
        staples = rng.choice(n_prod, 8, replace=False, p=w)
        n_orders = int(rng.integers(4, 31))
        bought = set()
        for n in range(1, n_orders + 1):
            size = int(rng.poisson(8)) + 1
            basket = []
            while len(basket) < size:
                p = int(rng.choice(staples)) if rng.random() < 0.5 else int(rng.choice(n_prod, p=w))
                if p not in basket:
                    basket.append(p)
                    if rng.random() < 0.35 and partner[p] < n_prod and partner[p] not in basket:
                        basket.append(int(partner[p]))
            last = n == n_orders
            eval_set = "prior" if not last else ("train" if rng.random() < 0.7 else "test")
            orders.append((oid, u, eval_set, n, int(rng.integers(0, 7)), int(rng.integers(7, 23)),
                           np.nan if n == 1 else float(rng.integers(1, 31))))
            if eval_set != "test":
                for pos, p in enumerate(basket, 1):
                    ops.append((oid, p + 1, pos, int(p in bought), eval_set))
                bought.update(basket)
            oid += 1

    orders = pd.DataFrame(orders, columns=["order_id", "user_id", "eval_set", "order_number", "order_dow",
                                           "order_hour_of_day", "days_since_prior_order"])
    ops = pd.DataFrame(ops, columns=["order_id", "product_id", "add_to_cart_order", "reordered", "eval_set"])
    orders.to_csv(out / "orders.csv", index=False)
    for s in ("prior", "train"):
        ops[ops.eval_set == s].drop(columns="eval_set").to_csv(out / f"order_products__{s}.csv", index=False)
    products.to_csv(out / "products.csv", index=False)
    aisles.to_csv(out / "aisles.csv", index=False)
    departments.to_csv(out / "departments.csv", index=False)
    print(f"Wrote synthetic sample to {out}: {len(orders):,} orders, {len(ops):,} order lines")


if __name__ == "__main__":
    main()
