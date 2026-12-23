"""Round-3 changes (docs/decisions.md D9): conditional co-occurrence weighting,
the onboarding boost after stage 0, tuned onboarding weights, and aisle noise
in the sensitivity study. The 6 Oct behaviour must stay the default.
"""
import numpy as np
import pandas as pd
import pytest

from grocery_rec import (TUNED_COMPONENTS, WEIGHT_SCHEDULES, ItemCooccurrence, OnboardingBoost, OnboardingPrior,
                         Query, StageAwareHybrid, build_queries)
from grocery_rec.protocol import simulate_onboarding


def _q(prefix, departments=(), aisles=(), stage=None):
    return Query(user_id=99, order_id=99, stage=len(prefix) if stage is None else stage, prefix=list(prefix),
                 truth=set(), truth_rep=set(), truth_expl=set(),
                 onboarding={"departments": list(departments), "aisles": list(aisles)})


def _baskets(orders):
    rows = [(o, o, p) for o, items in enumerate(orders, start=1) for p in items]
    df = pd.DataFrame(rows, columns=["order_id", "user_id", "product_id"])
    df["order_number"] = 1
    df["add_to_cart_order"] = df.groupby("order_id").cumcount() + 1
    df["reordered"] = 0
    return df


def _products(ids, aisle=None, dept=None):
    aisle = aisle or {}
    dept = dept or {}
    return pd.DataFrame({"product_id": ids, "product_name": [f"item {i}" for i in ids],
                         "aisle_id": [aisle.get(i, 1) for i in ids], "department_id": [dept.get(i, 1) for i in ids]})


# ------------------------------------------------------------------ conditional co-occurrence
@pytest.mark.req("FR6")
def test_conditional_weight_is_share_of_baskets_with_the_basket_item():
    # item 1 in 4 baskets, 3 of them with item 2; item 2 in 5 baskets
    b = _baskets([[1, 2], [1, 2], [1, 2], [1], [2], [2]])
    m = ItemCooccurrence("conditional", min_count=1).fit(b)
    assert m.scores(_q([1]))[2] == pytest.approx(3 / 4)     # P(2 | 1)
    assert m.scores(_q([2]))[1] == pytest.approx(3 / 5)     # P(1 | 2)
    count = ItemCooccurrence("count", min_count=1).fit(b)
    assert count.scores(_q([1]))[2] == 3


@pytest.mark.req("FR6")
def test_conditional_gives_every_basket_item_an_equal_say():
    # Item 1 is a staple (in 20 baskets) whose top partner is 10; item 2 is rare (4 baskets)
    # and always bought with 20. Raw counts let the staple decide; P(j|i) does not.
    orders = [[1, 10]] * 6 + [[1]] * 14 + [[2, 20]] * 4
    b = _baskets(orders)
    q = _q([1, 2])
    count = ItemCooccurrence("count", min_count=1).fit(b)
    cond = ItemCooccurrence("conditional", min_count=1).fit(b)
    assert count.recommend(q, 1) == [10]
    assert cond.recommend(q, 1) == [20]


@pytest.mark.req("FR6")
def test_pop_damping_pushes_popular_partners_down():
    # after item 1: partner 10 is bought with it 3 times but is everywhere; partner 11 twice and is rare
    orders = [[1, 10]] * 3 + [[1, 11]] * 2 + [[10]] * 30
    b = _baskets(orders)
    plain = ItemCooccurrence("conditional", min_count=1).fit(b)
    damped = ItemCooccurrence("conditional", pop_damping=0.5, min_count=1).fit(b)
    assert plain.recommend(_q([1]), 1) == [10]
    assert damped.recommend(_q([1]), 1) == [11]
    assert damped.name == "ItemCooc[conditional,b=0.5]"


@pytest.mark.req("FR6")
def test_weighting_options_are_validated():
    with pytest.raises(ValueError):
        ItemCooccurrence("lift")
    with pytest.raises(ValueError):
        ItemCooccurrence("count", pop_damping=0.25)     # damping only means something for conditional
    assert ItemCooccurrence().name == "ItemCooc[count]"  # the 6 Oct default is unchanged


# ------------------------------------------------------------------ onboarding boost
def _boost_setup(gamma=1.0, dept_share=1.0):
    # basket item 1; partners 2 (aisle 5, dept 2), 3 (aisle 6, dept 3), 4 (aisle 7, dept 2)
    b = _baskets([[1, 2], [1, 2], [1, 2], [1, 3], [1, 3], [1, 4]])
    products = _products([1, 2, 3, 4], aisle={2: 5, 3: 6, 4: 7}, dept={2: 2, 3: 3, 4: 2})
    cooc = ItemCooccurrence("conditional", min_count=1).fit(b)
    return cooc, OnboardingBoost(cooc, products, gamma=gamma, dept_share=dept_share), b, products


@pytest.mark.req("FR7")
def test_boost_reweights_matching_items_and_never_adds_new_ones():
    cooc, boost, *_ = _boost_setup(gamma=2.0, dept_share=0.25)
    q = _q([1], departments=[2], aisles=[6])
    base, boosted = cooc.scores(q), boost.scores(q)
    assert set(boosted) == set(base)                                     # candidates come from the basket only
    assert boosted[2] == pytest.approx(base[2] * (1 + 2.0 * 0.25))       # department match only
    assert boosted[3] == pytest.approx(base[3] * (1 + 2.0 * 1.0))        # aisle match only
    assert boosted[4] == pytest.approx(base[4] * (1 + 2.0 * 0.25))       # department match only
    assert boost.recommend(q, 1) == [3]                                  # the stated aisle now wins
    assert cooc.recommend(q, 1) == [2]


@pytest.mark.req("FR7")
def test_boost_with_gamma_zero_or_no_answers_changes_nothing():
    cooc, boost0, *_ = _boost_setup(gamma=0.0)
    q = _q([1], departments=[2], aisles=[6])
    assert boost0.scores(q) == cooc.scores(q)
    _, boost, *_ = _boost_setup(gamma=4.0)
    assert boost.recommend(_q([1]), 3) == cooc.recommend(_q([1]), 3)


@pytest.mark.req("FR7", "NFR6")
def test_hybrid_builds_the_boost_from_boost_kwargs():
    _, _, b, products = _boost_setup()
    plain = StageAwareHybrid(products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"],
                             cooc_kwargs={"weighting": "conditional", "min_count": 1}).fit(b)
    boosted = StageAwareHybrid(products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"],
                               cooc_kwargs={"weighting": "conditional", "min_count": 1},
                               boost_kwargs={"gamma": 2.0, "dept_share": 0.0}).fit(b)
    assert isinstance(boosted.components["basket"], OnboardingBoost)
    assert isinstance(plain.components["basket"], ItemCooccurrence)
    q = _q([1], aisles=[6])
    assert plain.recommend(q, 1) == [2]
    assert boosted.recommend(q, 1) == [3]
    q0 = _q([], aisles=[6])                       # stage 0 is still onboarding alone
    assert boosted.recommend(q0, 3) == plain.recommend(q0, 3)


# ------------------------------------------------------------------ tuned settings
@pytest.mark.req("FR8")
def test_tuned_settings_are_filled_in_and_build_working_models():
    for group, kwargs in TUNED_COMPONENTS.items():
        assert all(v is not None for v in kwargs.values()), group
    _, _, b, products = _boost_setup()
    t = TUNED_COMPONENTS
    m = StageAwareHybrid(products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"],
                         onboarding_kwargs=t["onboarding_kwargs"], cooc_kwargs=dict(t["cooc_kwargs"], min_count=1),
                         boost_kwargs=t["boost_kwargs"]).fit(b)
    assert len(m.recommend(_q([1], departments=[2], aisles=[6]), 3)) == 3


@pytest.mark.req("FR6")
def test_onboarding_prior_name_shows_non_default_weights():
    p = _products([1, 2])
    assert OnboardingPrior(p).name == "OnboardingPrior"
    assert OnboardingPrior(p, dept_weight=0.1).name == "OnboardingPrior[dept=0.1,aisle=0.6]"


# ------------------------------------------------------------------ aisle noise (FR5, FR10)
@pytest.mark.req("FR5", "FR10")
def test_aisle_noise_replaces_aisles_only_when_asked():
    items = pd.DataFrame({"department_id": [1, 1, 1, 2, 2, 3], "aisle_id": [10, 10, 11, 20, 20, 30]})
    clean = simulate_onboarding(items, n_departments=21)
    for seed in range(100):
        noisy = simulate_onboarding(items, n_departments=21, noise=1.0, rng=np.random.default_rng(seed),
                                    noise_targets=("departments", "aisles"), n_aisles=134)
        a = noisy["aisles"]
        assert len(a) == len(clean["aisles"]) and len(set(a)) == len(a)
        assert all(1 <= x <= 134 for x in a)
        assert not set(a) & set(clean["aisles"])           # a replacement is never a true answer
        assert all(new != old for new, old in zip(noisy["departments"], clean["departments"]))
        only_aisles = simulate_onboarding(items, n_departments=21, noise=1.0, rng=np.random.default_rng(seed),
                                          noise_targets=("aisles",), n_aisles=134)
        assert only_aisles["departments"] == clean["departments"]
    with pytest.raises(ValueError):
        simulate_onboarding(items, n_departments=21, noise=0.5, noise_targets=("aisles",))


@pytest.mark.req("FR5", "NFR2")
def test_departments_only_noise_is_unchanged_by_default(synth, synth_split):
    """The 6 Oct noise study must reproduce: the default still corrupts departments only."""
    users = synth_split["test"]
    old = build_queries(synth, users, stages=(0,), onboarding_noise=0.5, seed=42)
    explicit = build_queries(synth, users, stages=(0,), onboarding_noise=0.5, seed=42,
                             onboarding_noise_targets=("departments",))
    both = build_queries(synth, users, stages=(0,), onboarding_noise=0.5, seed=42,
                         onboarding_noise_targets=("departments", "aisles"))
    clean = build_queries(synth, users, stages=(0,), seed=42)
    assert [q.onboarding for q in old] == [q.onboarding for q in explicit]
    assert [q.onboarding["aisles"] for q in old] == [q.onboarding["aisles"] for q in clean]
    assert [q.onboarding["aisles"] for q in both] != [q.onboarding["aisles"] for q in clean]
