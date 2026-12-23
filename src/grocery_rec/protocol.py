"""Cold-start evaluation protocol.

Three things live here:
  1. split_users      - disjoint train / validation / test USERS (72/8/20).
  2. build_queries    - turns each held-out user's target basket into
                        stage-wise queries (basket prefix of 0,1,2,3 items).
  3. simulate_onboarding - the explicit preferences a new user "would have
                        given" at sign-up, simulated from data that is NOT
                        the target basket (avoids leakage).

Two protocols (decision D1 in docs/decisions.md):

  "first_order"  Target = the user's real first Instacart order (order_number 1).
                 A true first session. "repeat" label = item the user goes on
                 to buy again in later orders (a habitual/staple item);
                 "explore" = item never bought again.
  "masked_last"  Target = the user's last order; all of the user's history is
                 hidden from the model. "repeat" label = item already in the
                 user's earlier orders; "explore" = new to this user.

In both cases the models only ever see the TRAIN users' baskets plus the
query itself (prefix + onboarding). The held-out user's other orders are used
only to (a) label items repeat/explore and (b) simulate onboarding answers.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .baselines import ranked_counts
from .data import Dataset

PROTOCOLS = ("first_order", "masked_last")


# --------------------------------------------------------------------------- split
def split_users(user_ids, seed: int = 42, fractions=(0.72, 0.08, 0.20)) -> dict[str, np.ndarray]:
    """Random user-level split. Returns {'train':..., 'val':..., 'test':...}."""
    if not np.isclose(sum(fractions), 1.0):
        raise ValueError("fractions must sum to 1")
    users = np.array(sorted(set(int(u) for u in user_ids)))
    rng = np.random.default_rng(seed)
    rng.shuffle(users)
    n = len(users)
    n_train = int(round(fractions[0] * n))
    n_val = int(round(fractions[1] * n))
    return {
        "train": np.sort(users[:n_train]),
        "val": np.sort(users[n_train:n_train + n_val]),
        "test": np.sort(users[n_train + n_val:]),
    }


def split_to_frame(split: dict[str, np.ndarray]) -> pd.DataFrame:
    return pd.concat([pd.DataFrame({"user_id": v, "split": k}) for k, v in split.items()],
                     ignore_index=True)


# --------------------------------------------------------------------------- queries
@dataclass
class Query:
    user_id: int
    order_id: int
    stage: int                      # number of items already in the basket
    prefix: list[int]               # items already added (in cart order)
    truth: set[int]                 # remaining items of the target basket
    truth_rep: set[int]             # subset labelled "repeat"
    truth_expl: set[int]            # subset labelled "explore"
    onboarding: dict = field(default_factory=dict)
    context: dict = field(default_factory=dict)  # order_dow, order_hour_of_day


def _target_orders(orders: pd.DataFrame, protocol: str) -> pd.DataFrame:
    if protocol == "first_order":
        return orders[orders["order_number"] == 1]
    if protocol == "masked_last":
        idx = orders.groupby("user_id")["order_number"].idxmax()
        return orders.loc[idx]
    raise ValueError(f"protocol must be one of {PROTOCOLS}")


def simulate_onboarding(other_items: pd.DataFrame, n_departments: int, k_departments: int = 3,
                        k_aisles: int = 5, noise: float = 0.0,
                        rng: np.random.Generator | None = None,
                        noise_targets=("departments",), n_aisles: int | None = None) -> dict:
    """Top-k departments/aisles from the user's NON-target orders.

    `noise` = probability that each stated answer is replaced by a random one,
    to test robustness to imperfect onboarding answers (sensitivity analysis).
    `noise_targets` says which answers are corrupted: departments only (the
    6 Oct study) or ("departments", "aisles"), which needs `n_aisles` (D9).
    """
    rng = rng or np.random.default_rng(0)
    # most frequent first; equal counts ordered by id, so the answers never depend on row order (D-01)
    depts = ranked_counts(other_items["department_id"])[:k_departments].tolist()
    aisles = ranked_counts(other_items["aisle_id"])[:k_aisles].tolist()
    if noise > 0 and "departments" in noise_targets:
        original = set(depts)
        for i in range(len(depts)):
            if rng.random() < noise:
                # a replacement is never one of the user's true answers (D-06)
                choices = [d for d in range(1, n_departments + 1) if d not in depts and d not in original]
                if choices:
                    depts[i] = int(rng.choice(choices))
    if noise > 0 and "aisles" in noise_targets:
        if n_aisles is None:
            raise ValueError("n_aisles is needed to corrupt aisle answers")
        original = set(aisles)
        for i in range(len(aisles)):
            if rng.random() < noise:
                choices = [a for a in range(1, n_aisles + 1) if a not in aisles and a not in original]
                if choices:
                    aisles[i] = int(rng.choice(choices))
    return {"departments": [int(d) for d in depts], "aisles": [int(a) for a in aisles]}


def build_queries(ds: Dataset, users, protocol: str = "first_order", stages=(0, 1, 2, 3),
                  onboarding_k: int = 3, onboarding_noise: float = 0.0, seed: int = 42,
                  max_users: int | None = None, onboarding_noise_targets=("departments",)) -> list[Query]:
    """Build stage-wise queries for the given (held-out) users."""
    rng = np.random.default_rng(seed)
    users = np.asarray(users)
    if max_users is not None and len(users) > max_users:
        users = np.sort(rng.choice(users, size=max_users, replace=False))

    user_set = set(int(u) for u in users)
    orders = ds.orders[ds.orders["user_id"].isin(user_set)]
    targets = _target_orders(orders, protocol)
    target_ids = set(targets["order_id"].tolist())
    target_num = targets.set_index("user_id")["order_number"]

    b = ds.baskets[ds.baskets["user_id"].isin(user_set)]
    b = b.merge(ds.products[["product_id", "aisle_id", "department_id"]], on="product_id", how="left")
    is_target = b["order_id"].isin(target_ids)
    tgt = b[is_target]
    other = b[~is_target]
    if protocol == "masked_last":
        # only the orders BEFORE the target count as history
        other = other[other["order_number"] < other["user_id"].map(target_num)]

    n_depts = int(ds.products["department_id"].max())
    n_aisles = int(ds.products["aisle_id"].max())
    other_by_user = dict(tuple(other.groupby("user_id", sort=False)))
    ctx = targets.set_index("order_id")[["order_dow", "order_hour_of_day"]].to_dict("index")

    queries: list[Query] = []
    for (uid, oid), g in tgt.groupby(["user_id", "order_id"], sort=True):
        basket = g.sort_values("add_to_cart_order")["product_id"].astype(int).tolist()
        hist = other_by_user.get(uid)
        hist_items = set(hist["product_id"].astype(int)) if hist is not None else set()
        onboarding = (simulate_onboarding(hist, n_depts, onboarding_k, noise=onboarding_noise, rng=rng,
                                          noise_targets=onboarding_noise_targets, n_aisles=n_aisles)
                      if hist is not None else {"departments": [], "aisles": []})
        for s in stages:
            if len(basket) <= s:
                continue
            truth = set(basket[s:]) - set(basket[:s])
            if not truth:
                continue
            rep = truth & hist_items
            queries.append(Query(
                user_id=int(uid), order_id=int(oid), stage=int(s), prefix=basket[:s],
                truth=truth, truth_rep=rep, truth_expl=truth - rep,
                onboarding=onboarding, context=ctx.get(oid, {}),
            ))
    return queries
