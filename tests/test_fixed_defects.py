"""Regression tests for the defects found during testing and fixed on 6 Oct 2026
(see docs/testing/findings.md, D-01 to D-07).

Until the fixes they were strict expected failures; each one now passes and
keeps the defect from coming back.
"""
import pytest

from grocery_rec import ItemCooccurrence
from test_app_api import _dataset


@pytest.mark.req("FR11")
# regression test for D-03
def test_duplicate_onboarding_answers_are_rejected():
    from fastapi.testclient import TestClient
    from app.api import create_app
    from app.artifacts import build_bundle
    from app.service import RecommenderService
    ds = _dataset()
    client = TestClient(create_app(service=RecommenderService(build_bundle(ds, ds.orders["user_id"].unique(),
                                                                           log=lambda *_: None))))
    assert client.post("/api/recommend", json={"onboarding": {"departments": [1, 2, 1]}}).status_code == 422


@pytest.mark.req("FR6")
# regression test for D-04
def test_cooccurrence_with_no_frequent_items_falls_back_to_popularity():
    ds = _dataset()
    model = ItemCooccurrence(min_count=10**6).fit(ds.baskets)      # raised ValueError before the fix
    assert model.items_.size == 0
    from grocery_rec import Query
    q = Query(user_id=0, order_id=0, stage=1, prefix=[1], truth=set(), truth_rep=set(), truth_expl=set())
    assert model.recommend(q, 3) == model.fallback.recommend(q, 3)


# ------------------------------------------------------------------ D-01: tie-breaking (NFR2)
@pytest.fixture(scope="module")
def shuffled(synth_train):
    return synth_train.sample(frac=1, random_state=1)        # same baskets, different row order


@pytest.mark.req("NFR2")
# regression test for D-01
def test_popularity_ranking_does_not_depend_on_row_order(synth_train, shuffled):
    from grocery_rec import GlobalPopularity
    assert GlobalPopularity().fit(synth_train).ranking_ == GlobalPopularity().fit(shuffled).ranking_


@pytest.mark.req("NFR2")
# regression test for D-01
def test_onboarding_prior_does_not_depend_on_row_order(synth, synth_train, shuffled):
    from grocery_rec import OnboardingPrior
    a = OnboardingPrior(synth.products).fit(synth_train)
    b = OnboardingPrior(synth.products).fit(shuffled)
    assert a.by_dept_ == b.by_dept_ and a.by_aisle_ == b.by_aisle_


@pytest.mark.req("NFR2")
def test_cooccurrence_does_not_depend_on_row_order(synth_train, shuffled):
    """Co-occurrence does not depend on row order (items are indexed in sorted order)."""
    import numpy as np
    a = ItemCooccurrence().fit(synth_train)
    b = ItemCooccurrence().fit(shuffled)
    assert np.array_equal(a.neigh_idx_, b.neigh_idx_)


# ------------------------------------------------------------------ D-07: neighbour selection is version-independent
@pytest.mark.req("NFR2", "NFR5")
def test_top_k_selection_matches_a_full_stable_sort():
    """The fast top-k must equal the obvious slow rule (sort by score, ties by lower index) exactly."""
    import numpy as np
    from grocery_rec.baselines import top_k_stable
    rng = np.random.default_rng(0)
    for _ in range(50):
        m = rng.integers(0, 4, size=(20, 60)).astype(np.float32)          # very many ties
        for k in (1, 5, 17, 59, 60):
            expected = np.argsort(-m, axis=1, kind="stable")[:, :k]
            assert np.array_equal(top_k_stable(m, k), expected)


@pytest.mark.req("NFR2", "NFR5")
@pytest.mark.parametrize("name", ["cooc", "content"])
def test_tied_neighbours_are_listed_in_item_order(synth, synth_train, name):
    import numpy as np
    from grocery_rec import ContentSimilarity
    m = (ItemCooccurrence(min_count=1).fit(synth_train) if name == "cooc"
         else ContentSimilarity(synth.products).fit(synth_train))
    for i in range(len(m.items_)):
        w, idx = m.neigh_w_[i], m.neigh_idx_[i]
        assert np.all(np.diff(w) <= 0)                                     # best first
        same = np.diff(w) == 0
        assert np.all(np.diff(idx)[same] > 0)                              # ties: lower index first


@pytest.mark.req("NFR2")
def test_ranked_counts_breaks_ties_by_id():
    import pandas as pd
    from grocery_rec.baselines import ranked_counts
    assert ranked_counts(pd.Series([7, 3, 3, 7, 9, 1, 1, 1])).tolist() == [1, 3, 7, 9]
