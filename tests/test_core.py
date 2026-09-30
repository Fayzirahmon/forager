import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import GlobalPopularity, ItemCooccurrence, Query, build_queries, split_users  # noqa: E402
from grocery_rec.data import Dataset  # noqa: E402
from grocery_rec.metrics import ndcg_at_k, recall_at_k  # noqa: E402


# ---------------------------------------------------------------- metrics
def test_recall_and_ndcg():
    recs = [1, 2, 3, 4]
    assert recall_at_k(recs, {1, 9}, 2) == 0.5
    assert recall_at_k(recs, set(), 2) is None
    assert ndcg_at_k([1, 2], {1, 2}, 2) == pytest.approx(1.0)
    assert ndcg_at_k([9, 1], {1}, 2) == pytest.approx(1 / np.log2(3))


# ---------------------------------------------------------------- split
def test_split_disjoint_and_sizes():
    s = split_users(range(1000), seed=1)
    assert len(s["train"]) == 720 and len(s["val"]) == 80 and len(s["test"]) == 200
    assert not (set(s["train"]) & set(s["test"])) and not (set(s["val"]) & set(s["test"]))
    assert np.array_equal(split_users(range(1000), seed=1)["test"], s["test"])  # reproducible


# ---------------------------------------------------------------- protocol
@pytest.fixture
def tiny():
    # user 1: order1 = [10, 11, 12], order2 = [10, 13]
    orders = pd.DataFrame({"order_id": [1, 2], "user_id": [1, 1], "eval_set": ["prior", "train"],
                           "order_number": [1, 2], "order_dow": [0, 1], "order_hour_of_day": [9, 10],
                           "days_since_prior_order": [np.nan, 7.0]})
    baskets = pd.DataFrame({"order_id": [1, 1, 1, 2, 2], "user_id": [1] * 5, "order_number": [1, 1, 1, 2, 2],
                            "product_id": [10, 11, 12, 10, 13], "add_to_cart_order": [1, 2, 3, 1, 2],
                            "reordered": [0, 0, 0, 1, 0]})
    products = pd.DataFrame({"product_id": [10, 11, 12, 13], "product_name": list("abcd"),
                             "aisle_id": [1, 1, 2, 3], "department_id": [1, 1, 2, 3],
                             "aisle": list("xxyz"), "department": list("ppqr")})
    return Dataset(orders, baskets, products)


def test_first_order_labels(tiny):
    qs = build_queries(tiny, [1], protocol="first_order", stages=(0, 1))
    q0 = [q for q in qs if q.stage == 0][0]
    assert q0.truth == {10, 11, 12}
    assert q0.truth_rep == {10}            # 10 is bought again in order 2
    assert q0.truth_expl == {11, 12}
    # onboarding comes from order 2 only (never from the target basket)
    assert set(q0.onboarding["departments"]) == {1, 3}
    q1 = [q for q in qs if q.stage == 1][0]
    assert q1.prefix == [10] and q1.truth == {11, 12}


def test_masked_last_labels(tiny):
    qs = build_queries(tiny, [1], protocol="masked_last", stages=(0,))
    assert qs[0].truth == {10, 13} and qs[0].truth_rep == {10} and qs[0].truth_expl == {13}


# ---------------------------------------------------------------- baselines
def test_baselines_exclude_prefix(tiny):
    q = Query(user_id=1, order_id=1, stage=1, prefix=[10], truth={11}, truth_rep=set(), truth_expl={11})
    pop = GlobalPopularity().fit(tiny.baskets)
    assert pop.recommend(q, 3)[0] != 10
    co = ItemCooccurrence(min_count=1, n_neighbors=3).fit(tiny.baskets)
    recs = co.recommend(q, 3)
    assert 10 not in recs and len(recs) == 3
    assert set(recs[:3]) == {11, 12, 13}   # all co-occur with 10
