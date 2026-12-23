"""Contract and behaviour tests for every recommender (FR6, FR7, NFR6).

The "contract" is the shared interface every model promises (NFR6):
fit(train_baskets) then recommend(query, k) returns exactly k distinct,
known product ids, best first, never one already in the basket. It is run
against every model and every weight schedule on a synthetic dataset with
the real Instacart schema.
"""
import pytest

from grocery_rec import (TUNED_COMPONENTS, WEIGHT_SCHEDULES, ContentSimilarity, GlobalPopularity,
                         ItemCooccurrence, OnboardingBoost, OnboardingPrior, Query, Recommender,
                         StageAwareHybrid, build_queries, default_weight_schedule)
from grocery_rec.hybrid import COMPONENT_NAMES, _rank_scores


@pytest.fixture(scope="module")
def fitted(synth, synth_train):
    p = synth.products
    onboarding = OnboardingPrior(p).fit(synth_train)
    cooc = ItemCooccurrence("count").fit(synth_train)
    content = ContentSimilarity(p).fit(synth_train)
    pop = GlobalPopularity("all").fit(synth_train)
    comps = {"onboarding": onboarding, "basket": cooc, "content": content}
    models = {
        "GlobalPop[all]": pop,
        "GlobalPop[first_order]": GlobalPopularity("first_order").fit(synth_train),
        "ItemCooc[count]": cooc,
        "ItemCooc[cosine]": ItemCooccurrence("cosine").fit(synth_train),
        "OnboardingPrior": onboarding,
        "ContentSimilarity": content,
    }
    for name, sched in WEIGHT_SCHEDULES.items():
        models[f"Hybrid[{name}]"] = StageAwareHybrid(components=comps, fallback=pop, weight_schedule=sched,
                                                     name=name).fit(synth_train)
    # round 3 (D9): tuned components and the onboarding boost
    t = TUNED_COMPONENTS
    models["ItemCooc[conditional]"] = ItemCooccurrence("conditional").fit(synth_train)
    models["ItemCooc[conditional,b=0.25]"] = ItemCooccurrence("conditional", pop_damping=0.25).fit(synth_train)
    models["OnboardingPrior[tuned]"] = OnboardingPrior(p, **t["onboarding_kwargs"]).fit(synth_train)
    boost = OnboardingBoost(ItemCooccurrence(**t["cooc_kwargs"]).fit(synth_train), p, fallback=pop,
                            **t["boost_kwargs"])
    models["OnboardingBoost"] = boost
    models["Hybrid[v2]"] = StageAwareHybrid(
        components=dict(comps, onboarding=models["OnboardingPrior[tuned]"], basket=boost), fallback=pop,
        weight_schedule=WEIGHT_SCHEDULES["tuned_2way"], name="v2").fit(synth_train)
    return models, comps, pop


@pytest.fixture(scope="module")
def test_queries(synth, synth_split):
    return build_queries(synth, synth_split["test"], protocol="first_order", seed=42, max_users=60)


# ------------------------------------------------------------------ the shared contract (NFR6)
@pytest.mark.req("FR6", "NFR6")
@pytest.mark.parametrize("k", [1, 10, 20])
def test_every_model_honours_the_interface(fitted, test_queries, synth, k):
    models, *_ = fitted
    catalogue = set(synth.products["product_id"])
    for name, m in models.items():
        assert isinstance(m, Recommender), name
        for q in test_queries:
            recs = m.recommend(q, k)
            assert len(recs) == k, f"{name}: {len(recs)} items for k={k}"
            assert len(set(recs)) == k, f"{name}: duplicate items"
            assert not set(recs) & set(q.prefix), f"{name}: recommended an item already in the basket"
            assert set(recs) <= catalogue, f"{name}: unknown product id"
            assert all(isinstance(p, int) for p in recs), name


@pytest.mark.req("NFR2")
def test_every_model_is_deterministic(fitted, test_queries):
    """Repeated calls in one process agree (cross-run reproducibility: test_rerun_reproduces_identical_numbers)."""
    models, *_ = fitted
    for name, m in models.items():
        for q in test_queries[:40]:
            assert m.recommend(q, 10) == m.recommend(q, 10), name


@pytest.mark.req("NFR2")
def test_refitting_gives_identical_models(synth, synth_train, test_queries):
    a = StageAwareHybrid(synth.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"]).fit(synth_train)
    b = StageAwareHybrid(synth.products, weight_schedule=WEIGHT_SCHEDULES["tuned_2way"]).fit(synth_train)
    assert [a.recommend(q, 20) for q in test_queries] == [b.recommend(q, 20) for q in test_queries]


# ------------------------------------------------------------------ baselines
@pytest.mark.req("FR6")
def test_popularity_ranks_by_purchase_count(synth_train):
    pop = GlobalPopularity("all").fit(synth_train)
    counts = synth_train["product_id"].value_counts()
    assert counts[pop.ranking_[0]] == counts.max()
    assert [counts[p] for p in pop.ranking_[:50]] == sorted((counts[p] for p in pop.ranking_[:50]), reverse=True)


@pytest.mark.req("FR6")
def test_first_order_popularity_uses_first_orders_only(synth_train):
    pop = GlobalPopularity("first_order").fit(synth_train)
    first = synth_train[synth_train["order_number"] == 1]["product_id"].value_counts()
    # the ranking follows first-order counts all the way down, and contains only first-order items
    counts = [first[p] for p in pop.ranking_]
    assert counts == sorted(counts, reverse=True)
    assert set(pop.ranking_) <= set(first.index)
    assert len(pop.ranking_) == min(pop.pool, len(first))
    # and it is genuinely different from all-order popularity on this data
    assert pop.ranking_ != GlobalPopularity("all").fit(synth_train).ranking_


@pytest.mark.req("FR6")
def test_invalid_options_rejected(synth):
    with pytest.raises(ValueError):
        GlobalPopularity("weekly")
    with pytest.raises(ValueError):
        ItemCooccurrence("jaccard")
    with pytest.raises(ValueError):
        StageAwareHybrid()            # neither products nor components


@pytest.mark.req("FR6")
def test_cooccurrence_scores_match_hand_count(synth_train):
    cooc = ItemCooccurrence("count", n_neighbors=10_000, min_count=1).fit(synth_train)
    b = synth_train[["order_id", "product_id"]].drop_duplicates()
    a = int(b["product_id"].value_counts().index[0])                 # most popular item
    orders_with_a = set(b.loc[b["product_id"] == a, "order_id"])
    expected = b[b["order_id"].isin(orders_with_a) & (b["product_id"] != a)]["product_id"].value_counts()
    q = Query(user_id=0, order_id=0, stage=1, prefix=[a], truth=set(), truth_rep=set(), truth_expl=set())
    got = cooc.scores(q)
    assert a not in got                                              # no self-recommendation
    for pid, n in expected.head(30).items():
        assert got[int(pid)] == pytest.approx(n)


@pytest.mark.req("FR6")
def test_cooccurrence_min_count_prunes_rare_items(synth_train):
    counts = synth_train[["order_id", "product_id"]].drop_duplicates()["product_id"].value_counts()
    threshold = int(counts.median())                    # a threshold that really removes about half the items
    cooc = ItemCooccurrence(min_count=threshold).fit(synth_train)
    assert set(cooc.items_) == set(counts[counts >= threshold].index)
    assert len(cooc.items_) < len(counts)


@pytest.mark.req("FR6")
@pytest.mark.parametrize("name", ["ItemCooc[count]", "ContentSimilarity"])
def test_no_item_is_its_own_neighbour(fitted, name):
    """Neighbour lists are for OTHER items; an item listing itself wastes one of its slots."""
    models, *_ = fitted
    m = models[name]
    rows = range(len(m.items_))
    for i in rows:
        live = m.neigh_w_[i] > 0
        assert i not in set(m.neigh_idx_[i][live].tolist())


@pytest.mark.req("FR6", "FR7")
def test_unknown_basket_item_falls_back_to_popularity(fitted):
    models, _, pop = fitted
    q = Query(user_id=0, order_id=0, stage=1, prefix=[-1], truth=set(), truth_rep=set(), truth_expl=set())
    assert models["ItemCooc[count]"].recommend(q, 10) == pop.recommend(q, 10)


@pytest.mark.req("FR6")
def test_content_nearest_neighbour_shares_the_aisle(fitted, synth):
    """Synthetic names are 'Product <n>'; from n >= 10 the number is a unique word, so the
    only shared signal left is the aisle (single-digit names are identical texts, skipped)."""
    models, *_ = fitted
    content = models["ContentSimilarity"]
    p = synth.products.set_index("product_id")
    sizes = p["aisle_id"].value_counts()
    checked = 0
    for item in p.index:
        if item < 10 or sizes[p.loc[item, "aisle_id"]] < 2:
            continue
        q = Query(user_id=0, order_id=0, stage=1, prefix=[int(item)], truth=set(), truth_rep=set(), truth_expl=set())
        best = max(content.scores(q).items(), key=lambda x: x[1])[0]
        assert p.loc[best, "aisle_id"] == p.loc[item, "aisle_id"]
        checked += 1
    assert checked > 50


@pytest.mark.req("FR6")
def test_onboarding_prior_without_answers_is_popularity(fitted):
    models, _, pop = fitted
    q = Query(user_id=0, order_id=0, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [], "aisles": []})
    assert models["OnboardingPrior"].recommend(q, 10) == pop.recommend(q, 10)


@pytest.mark.req("FR6")
def test_onboarding_scores_match_the_formula():
    """score = sum over stated departments/aisles of weight / position * 1 / popularity rank."""
    import pandas as pd
    products = pd.DataFrame({"product_id": [1, 2, 3, 4], "aisle_id": [10, 10, 20, 30],
                             "department_id": [1, 1, 2, 2]})
    # popularity: 1 > 2 (dept 1), 3 > 4 (dept 2)
    baskets = pd.DataFrame({"order_id": [1, 1, 2, 2, 3, 4, 5], "user_id": 1, "order_number": 1,
                            "product_id": [1, 3, 1, 3, 2, 4, 1]})
    m = OnboardingPrior(products, dept_weight=1.0, aisle_weight=0.6).fit(baskets)
    q = Query(user_id=0, order_id=0, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [2, 1], "aisles": [10]})
    s = m.scores(q)
    assert s[3] == pytest.approx(1.0 / 1 * 1 / 1)                   # dept 2 stated first, item 3 ranked 1st
    assert s[4] == pytest.approx(1.0 / 1 * 1 / 2)                   # dept 2, ranked 2nd
    assert s[1] == pytest.approx(1.0 / 2 * 1 / 1 + 0.6 * 1 / 1)     # dept 1 stated 2nd + aisle 10 first
    assert s[2] == pytest.approx(1.0 / 2 * 1 / 2 + 0.6 * 1 / 2)
    assert m.recommend(q, 4) == [1, 3, 2, 4]


@pytest.mark.req("FR6")
def test_onboarding_prior_prefers_first_stated_department(fitted, synth):
    """The 2nd-best item of the 1st department (score 1/2) must beat the best item of the
    3rd department (score 1/3). Without position weighting it would be 1/2 vs 1, the other way round."""
    models, *_ = fitted
    m = models["OnboardingPrior"]
    d1, d2, d3 = [int(d) for d in synth.products["department_id"].value_counts().index[:3]]
    q = Query(user_id=0, order_id=0, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [d1, d2, d3], "aisles": []})
    recs = m.recommend(q, 50)
    assert recs.index(m.by_dept_[d1][1]) < recs.index(m.by_dept_[d3][0])


# ------------------------------------------------------------------ hybrid (FR7)
@pytest.mark.req("FR7")
def test_rank_scores_are_reciprocal_ranks():
    assert _rank_scores({7: 0.1, 8: 5.0, 9: 2.0}, pool=2) == {8: 1.0, 9: 0.5}


@pytest.mark.req("FR7")
@pytest.mark.parametrize("name", list(WEIGHT_SCHEDULES))
def test_every_schedule_is_valid_for_any_stage(name):
    sched = WEIGHT_SCHEDULES[name]
    for stage in range(0, 12):                       # the demo allows baskets far beyond stage 3
        w = sched(stage)
        assert set(w) <= set(COMPONENT_NAMES)
        assert all(v >= 0 for v in w.values())
        assert sum(w.values()) > 0


@pytest.mark.req("FR7")
def test_stage0_always_uses_onboarding_only_in_tuned_schedules():
    for name, sched in WEIGHT_SCHEDULES.items():
        if name != "default_2way":
            assert sched(0) == {"onboarding": 1.0}, name


@pytest.mark.req("FR7")
def test_default_schedule_shifts_weight_from_onboarding_to_basket():
    ws = [default_weight_schedule(s) for s in range(6)]
    assert all(a["onboarding"] >= b["onboarding"] for a, b in zip(ws, ws[1:]))
    assert all(a["basket"] <= b["basket"] for a, b in zip(ws, ws[1:]))
    assert min(w["onboarding"] for w in ws) >= 0.2 and max(w["basket"] for w in ws) <= 1.0


@pytest.mark.req("FR7")
def test_tuned_hybrid_is_a_stage_switch(fitted, test_queries):
    """Documents the finding reported in the thesis: tuned_2way equals the onboarding
    prior at stage 0 and plain item co-occurrence from stage 1 onwards."""
    models, *_ = fitted
    hyb = models["Hybrid[tuned_2way]"]
    for q in test_queries:
        expected = models["OnboardingPrior" if q.stage == 0 else "ItemCooc[count]"].recommend(q, 10)
        assert hyb.recommend(q, 10) == expected


@pytest.mark.req("FR7")
def test_hybrid_with_all_weights_zero_falls_back_to_popularity(fitted, test_queries):
    models, comps, pop = fitted
    m = StageAwareHybrid(components=comps, fallback=pop, weight_schedule=lambda s: {"basket": 0.0})
    for q in test_queries[:20]:
        assert m.recommend(q, 10) == pop.recommend(q, 10)


@pytest.mark.req("FR7")
def test_hybrid_ignores_unknown_component_names(fitted, test_queries):
    models, comps, pop = fitted
    m = StageAwareHybrid(components=comps, fallback=pop, weight_schedule=lambda s: {"deep_net": 1.0})
    assert m.recommend(test_queries[0], 5) == pop.recommend(test_queries[0], 5)


@pytest.mark.req("FR7")
def test_hybrid_blend_contains_both_signals(fitted, synth):
    """With equal weights the top of the list mixes onboarding and basket candidates."""
    models, comps, pop = fitted
    m = StageAwareHybrid(components=comps, fallback=pop,
                         weight_schedule=lambda s: {"onboarding": 1.0, "basket": 1.0})
    dept = int(synth.products["department_id"].value_counts().index[-1])
    seed_item = int(comps["basket"].items_[0])
    q = Query(user_id=0, order_id=0, stage=1, prefix=[seed_item], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [dept], "aisles": []})
    top = m.recommend(q, 4)
    ob = comps["onboarding"].recommend(q, 4)
    bk = comps["basket"].recommend(q, 4)
    assert top[0] in (ob[0], bk[0]) and set(top) & set(ob) and set(top) & set(bk)
