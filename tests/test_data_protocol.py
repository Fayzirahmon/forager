"""Unit tests for data loading (FR1), the user split (FR2) and the
first-session protocol (FR3-FR5), with the leakage rules (NFR1) and
reproducibility (NFR2) checked explicitly.
"""
import numpy as np
import pandas as pd
import pytest

from grocery_rec import build_queries, load_instacart, split_users
from grocery_rec.data import Dataset
from grocery_rec.protocol import simulate_onboarding


# ------------------------------------------------------------------ FR1 data loading
def _write_csvs(d):
    pd.DataFrame({"order_id": [1, 2, 3, 4], "user_id": [7, 7, 7, 8], "eval_set": ["prior", "prior", "train", "test"],
                  "order_number": [1, 2, 3, 1], "order_dow": [0, 1, 2, 3], "order_hour_of_day": [8, 9, 10, 11],
                  "days_since_prior_order": [np.nan, 3, 4, np.nan]}).to_csv(d / "orders.csv", index=False)
    pd.DataFrame({"order_id": [1, 1, 2], "product_id": [101, 102, 101], "add_to_cart_order": [2, 1, 1],
                  "reordered": [0, 0, 1]}).to_csv(d / "order_products__prior.csv", index=False)
    pd.DataFrame({"order_id": [3], "product_id": [103], "add_to_cart_order": [1],
                  "reordered": [0]}).to_csv(d / "order_products__train.csv", index=False)
    pd.DataFrame({"product_id": [101, 102, 103], "product_name": ["Milk", "Eggs", "Bread"],
                  "aisle_id": [1, 1, 2], "department_id": [1, 1, 2]}).to_csv(d / "products.csv", index=False)
    pd.DataFrame({"aisle_id": [1, 2], "aisle": ["dairy", "bakery"]}).to_csv(d / "aisles.csv", index=False)
    pd.DataFrame({"department_id": [1, 2], "department": ["dairy eggs", "bakery"]}).to_csv(
        d / "departments.csv", index=False)


@pytest.mark.req("FR1")
def test_loader_merges_prior_and_train_and_drops_empty_orders(tmp_path):
    _write_csvs(tmp_path)
    ds = load_instacart(tmp_path)
    assert set(ds.orders["order_id"]) == {1, 2, 3}           # order 4 (Kaggle "test") has no products
    assert set(ds.baskets["order_id"]) == {1, 2, 3}           # prior + train merged
    assert ds.n_users == 1
    # baskets are sorted by user, order, add-to-cart position
    o1 = ds.baskets[ds.baskets["order_id"] == 1]["product_id"].tolist()
    assert o1 == [102, 101]
    # products carry aisle and department names
    assert {"aisle", "department"} <= set(ds.products.columns)


@pytest.mark.req("FR1")
def test_loader_reports_missing_files(tmp_path):
    with pytest.raises(FileNotFoundError, match="orders.csv"):
        load_instacart(tmp_path)


@pytest.mark.req("FR1")
def test_loader_on_synthetic_dataset(synth):
    # every basket row belongs to a known order and a known product
    assert synth.baskets["order_id"].isin(synth.orders["order_id"]).all()
    assert synth.baskets["product_id"].isin(synth.products["product_id"]).all()
    assert not synth.baskets.duplicated(["order_id", "product_id"]).any()


# ------------------------------------------------------------------ FR2 user split
@pytest.mark.req("FR2", "NFR1")
def test_split_is_a_partition_of_all_users(synth, synth_split):
    users = set(synth.orders["user_id"].unique())
    parts = [set(v) for v in synth_split.values()]
    assert set().union(*parts) == users
    assert sum(len(p) for p in parts) == len(users)          # nobody in two parts


@pytest.mark.req("FR2")
def test_split_fractions_are_validated():
    with pytest.raises(ValueError):
        split_users(range(100), fractions=(0.5, 0.2, 0.2))


@pytest.mark.req("FR2", "NFR2")
def test_split_depends_only_on_seed():
    a = split_users(range(5000), seed=42)
    assert all(np.array_equal(a[k], split_users(list(range(5000))[::-1], seed=42)[k]) for k in a)  # input order irrelevant
    b = split_users(range(5000), seed=43)
    assert not np.array_equal(a["test"], b["test"])


# ------------------------------------------------------------------ FR3 / FR4 stage queries and labels
@pytest.fixture(scope="module", params=["first_order", "masked_last"])
def queries(request, synth, synth_split):
    return request.param, build_queries(synth, synth_split["test"], protocol=request.param, seed=42)


@pytest.mark.req("FR3")
def test_queries_cover_stages_0_to_3_for_both_protocols(queries):
    _, qs = queries
    assert {q.stage for q in qs} == {0, 1, 2, 3}
    for q in qs:
        assert len(q.prefix) == q.stage


@pytest.mark.req("FR3", "NFR1")
def test_prefix_and_truth_never_overlap(queries):
    _, qs = queries
    for q in qs:
        assert q.truth and not (set(q.prefix) & q.truth)


@pytest.mark.req("FR3")
def test_prefix_follows_add_to_cart_order(queries, synth):
    _, qs = queries
    b = synth.baskets.set_index("order_id")
    for q in qs[:200]:
        basket = b.loc[[q.order_id]].sort_values("add_to_cart_order")["product_id"].tolist()
        assert q.prefix == basket[:q.stage]
        assert q.truth == set(basket[q.stage:])


@pytest.mark.req("FR3")
def test_target_order_matches_protocol(queries, synth):
    protocol, qs = queries
    o = synth.orders.set_index("order_id")
    last = synth.orders.groupby("user_id")["order_number"].max()
    for q in qs[:300]:
        n = o.loc[q.order_id, "order_number"]
        assert n == (1 if protocol == "first_order" else last[q.user_id])


@pytest.mark.req("FR4")
def test_repeat_and_explore_partition_the_truth(queries):
    _, qs = queries
    for q in qs:
        assert q.truth_rep | q.truth_expl == q.truth
        assert not (q.truth_rep & q.truth_expl)


@pytest.mark.req("FR4", "NFR1")
def test_repeat_label_uses_the_right_history(queries, synth):
    """first_order: repeat = bought again LATER; masked_last: repeat = bought EARLIER."""
    protocol, qs = queries
    b = synth.baskets
    for q in qs[:300]:
        ub = b[b["user_id"] == q.user_id]
        target_n = ub.loc[ub["order_id"] == q.order_id, "order_number"].iloc[0]
        if protocol == "first_order":
            hist = set(ub.loc[ub["order_number"] > target_n, "product_id"])
        else:
            hist = set(ub.loc[ub["order_number"] < target_n, "product_id"])
        assert q.truth_rep == q.truth & hist


@pytest.mark.req("FR3")
def test_short_baskets_produce_no_query_for_impossible_stages():
    orders = pd.DataFrame({"order_id": [1, 2], "user_id": [1, 1], "eval_set": ["prior", "prior"],
                           "order_number": [1, 2], "order_dow": [0, 0], "order_hour_of_day": [9, 9],
                           "days_since_prior_order": [np.nan, 5.0]})
    baskets = pd.DataFrame({"order_id": [1, 1, 2], "user_id": [1, 1, 1], "order_number": [1, 1, 2],
                            "product_id": [10, 11, 12], "add_to_cart_order": [1, 2, 1], "reordered": [0, 0, 0]})
    products = pd.DataFrame({"product_id": [10, 11, 12], "aisle_id": [1, 1, 2], "department_id": [1, 1, 2]})
    qs = build_queries(Dataset(orders, baskets, products), [1], protocol="first_order")
    # a 2-item basket gives stage 0 (predict 2 items) and stage 1 (predict 1); stages 2-3 are impossible
    assert sorted(q.stage for q in qs) == [0, 1]


@pytest.mark.req("FR3")
def test_unknown_protocol_rejected(synth, synth_split):
    with pytest.raises(ValueError):
        build_queries(synth, synth_split["test"][:5], protocol="random_order")


@pytest.mark.req("FR3")
def test_queries_carry_time_context(queries, synth):
    _, qs = queries
    o = synth.orders.set_index("order_id")
    q = qs[0]
    assert q.context == {"order_dow": o.loc[q.order_id, "order_dow"],
                         "order_hour_of_day": o.loc[q.order_id, "order_hour_of_day"]}


# ------------------------------------------------------------------ FR5 simulated onboarding + NFR1 leakage
@pytest.mark.req("FR5", "NFR1")
def test_onboarding_never_reads_the_target_basket(queries, synth):
    """Recompute onboarding from the allowed history only and compare. If the target
    basket leaked into onboarding, the recomputed answers would differ."""
    protocol, qs = queries
    b = synth.baskets.merge(synth.products[["product_id", "aisle_id", "department_id"]], on="product_id")
    n_dept = int(synth.products["department_id"].max())
    seen = set()
    for q in qs:
        if q.user_id in seen:
            continue
        seen.add(q.user_id)
        ub = b[b["user_id"] == q.user_id]
        target_n = ub.loc[ub["order_id"] == q.order_id, "order_number"].iloc[0]
        allowed = ub[ub["order_id"] != q.order_id]
        if protocol == "masked_last":
            allowed = allowed[allowed["order_number"] < target_n]
        expected = simulate_onboarding(allowed, n_dept)
        assert q.onboarding == expected


@pytest.mark.req("FR5")
def test_onboarding_answer_sizes(queries):
    _, qs = queries
    for q in qs:
        assert len(q.onboarding["departments"]) <= 3
        assert len(q.onboarding["aisles"]) <= 5
        assert len(set(q.onboarding["departments"])) == len(q.onboarding["departments"])


@pytest.mark.req("FR5")
def test_onboarding_noise_replaces_departments():
    items = pd.DataFrame({"department_id": [1, 1, 1, 2, 2, 3], "aisle_id": [10, 10, 11, 20, 20, 30]})
    clean = simulate_onboarding(items, n_departments=21)
    assert clean["departments"] == [1, 2, 3]
    for seed in range(200):
        noisy = simulate_onboarding(items, n_departments=21, noise=1.0, rng=np.random.default_rng(seed))
        d = noisy["departments"]
        assert len(d) == 3 and len(set(d)) == 3                # still three distinct answers ...
        assert all(1 <= x <= 21 for x in d)                    # ... all valid department ids ...
        assert d != clean["departments"]                       # ... and the answer list has changed
        assert all(new != old for new, old in zip(d, clean["departments"]))   # every slot was replaced
        assert noisy["aisles"] == clean["aisles"]              # aisles are never corrupted (documented limitation)


@pytest.mark.req("FR5", "NFR2")
def test_noisy_onboarding_is_reproducible_and_noise_rate_is_respected(synth, synth_split):
    users = synth_split["test"]
    a = build_queries(synth, users, protocol="first_order", stages=(0,), onboarding_noise=0.5, seed=42)
    b = build_queries(synth, users, protocol="first_order", stages=(0,), onboarding_noise=0.5, seed=42)
    assert [q.onboarding for q in a] == [q.onboarding for q in b]
    clean = build_queries(synth, users, protocol="first_order", stages=(0,), seed=42)
    changed = total = 0
    for qa, qc in zip(a, clean):
        for da, dc in zip(qa.onboarding["departments"], qc.onboarding["departments"]):
            total += 1
            changed += da != dc
    assert 0.35 < changed / total < 0.65                         # about half replaced at noise = 0.5


@pytest.mark.req("FR3", "NFR2")
def test_build_queries_is_deterministic(synth, synth_split):
    a = build_queries(synth, synth_split["test"], protocol="masked_last", seed=42, max_users=30)
    b = build_queries(synth, synth_split["test"], protocol="masked_last", seed=42, max_users=30)
    key = lambda qs: [(q.user_id, q.stage, tuple(q.prefix), sorted(q.truth), q.onboarding) for q in qs]
    assert key(a) == key(b)
    assert len({q.user_id for q in a}) == 30


@pytest.mark.req("FR5")
# regression test for D-06 (fixed 6 Oct 2026)
def test_noise_one_removes_every_original_department():
    items = pd.DataFrame({"department_id": [1, 1, 1, 2, 2, 3], "aisle_id": [10, 10, 11, 20, 20, 30]})
    for seed in range(200):
        noisy = simulate_onboarding(items, n_departments=21, noise=1.0, rng=np.random.default_rng(seed))
        assert not set(noisy["departments"]) & {1, 2, 3}, f"seed {seed}: {noisy['departments']}"


@pytest.mark.req("FR5", "NFR2")
# regression test for D-01 (fixed 6 Oct 2026)
def test_onboarding_answers_do_not_depend_on_row_order():
    # departments 4 and 7 are tied (2 items each); the answer order should not depend on row order
    a = pd.DataFrame({"department_id": [4, 4, 7, 7, 9], "aisle_id": [1, 1, 2, 2, 3]})
    b = a.iloc[::-1]
    assert simulate_onboarding(a, 21) == simulate_onboarding(b, 21)
