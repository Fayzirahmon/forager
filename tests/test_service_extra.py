"""Extra tests for the demo service and HTTP API (FR11-FR14, NFR1, NFR5, NFR8, NFR9).

Uses the same tiny hand-made dataset as test_app_api.py.
"""
import pickle
import re

import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.artifacts import build_bundle, load_bundle, save_bundle
from app.service import MAX_AISLES, MAX_DEPARTMENTS, MAX_K, RecommenderService
from grocery_rec import Query
from test_app_api import PRODUCTS, _dataset


@pytest.fixture(scope="module")
def ds():
    return _dataset()


@pytest.fixture(scope="module")
def bundle(ds):
    return build_bundle(ds, ds.orders["user_id"].unique(), log=lambda *_: None)


@pytest.fixture(scope="module")
def service(bundle):
    return RecommenderService(bundle)


@pytest.fixture(scope="module")
def client(service):
    return TestClient(create_app(service=service))


def post(client, **body):
    r = client.post("/api/recommend", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def ids(resp):
    return [i["product_id"] for i in resp["items"]]


# ------------------------------------------------------------------ FR11 onboarding limits
@pytest.fixture(scope="module")
def big_client(synth, synth_split):
    """A bundle with the real number of departments (21) and many aisles, for boundary tests."""
    b = build_bundle(synth, synth_split["train"], log=lambda *_: None)
    return (TestClient(create_app(service=RecommenderService(b))),
            b.departments["department_id"].tolist(), b.aisles["aisle_id"].tolist())


@pytest.mark.req("FR11")
@pytest.mark.parametrize("n_depts,n_aisles,status", [
    (3, 0, 200), (4, 0, 422),          # departments: 3 allowed, 4 rejected
    (0, 5, 200), (0, 6, 422),          # aisles: 5 allowed, 6 rejected
    (3, 5, 200), (0, 0, 200),          # both at the limit; skipped onboarding
])
def test_onboarding_limits_are_enforced_at_the_boundary(big_client, n_depts, n_aisles, status):
    client, depts, aisles = big_client
    assert (MAX_DEPARTMENTS, MAX_AISLES) == (3, 5)
    body = {"onboarding": {"departments": depts[:n_depts], "aisles": aisles[:n_aisles]}}
    assert big_client[0].post("/api/recommend", json=body).status_code == status


@pytest.mark.req("FR11")
def test_onboarding_is_optional(client):
    assert post(client)["stage"] == 0                  # empty body = skipped onboarding, empty cart


@pytest.mark.req("FR11")
@pytest.mark.parametrize("body", [
    {"cart": ["bananas"]},                               # wrong type
    {"k": MAX_K + 1},                                    # above the limit
    {"k": -3},
    {"onboarding": {"departments": "dairy"}},            # not a list
])
def test_malformed_requests_rejected(client, body):
    assert client.post("/api/recommend", json=body).status_code == 422


# ------------------------------------------------------------------ FR12 search and basket
@pytest.mark.req("FR12")
def test_search_is_case_insensitive_and_limited(client):
    lower = client.get("/api/products/search", params={"q": "milk"}).json()["items"]
    upper = client.get("/api/products/search", params={"q": "MILK"}).json()["items"]
    assert lower == upper and lower
    assert len(client.get("/api/products/search", params={"limit": 3}).json()["items"]) == 3
    for bad in (0, 101):
        assert client.get("/api/products/search", params={"limit": bad}).status_code == 422


@pytest.mark.req("FR12")
def test_empty_search_lists_best_sellers_first(client, bundle):
    items = client.get("/api/products/search").json()["items"]
    n = bundle.catalog.set_index("product_id")["n_purchases"]
    counts = [n[i["product_id"]] for i in items]
    assert counts == sorted(counts, reverse=True)


@pytest.mark.req("FR12")
def test_search_aisle_filter_and_no_match(client):
    items = client.get("/api/products/search", params={"aisle_id": 4}).json()["items"]
    assert {i["product_id"] for i in items} == {6, 7}
    assert client.get("/api/products/search", params={"q": "caviar"}).json()["items"] == []


@pytest.mark.req("FR12", "FR13")
def test_adding_and_removing_items_updates_recommendations(client):
    one = post(client, cart=[6], k=5)
    two = post(client, cart=[6, 7], k=5)                # add tomato sauce
    back = post(client, cart=[6], k=5)                  # remove it again
    assert (one["stage"], two["stage"], back["stage"]) == (1, 2, 1)
    assert 7 in ids(one) and 7 not in ids(two)          # the added item leaves the list
    assert ids(back) == ids(one)                        # removal fully restores the earlier state


# ------------------------------------------------------------------ FR13 response content
@pytest.mark.req("FR13")
@pytest.mark.parametrize("model", ["hybrid", "cooccurrence", "onboarding", "popularity"])
def test_active_weights_sum_to_one(service, model):
    for stage in range(0, 11):
        w = service.active_weights(model, stage)
        assert w and sum(w.values()) == pytest.approx(1.0, abs=1e-3)
        assert all(v > 0 for v in w.values())


@pytest.mark.req("FR13")
def test_displayed_weights_name_the_signal_really_in_use(service):
    assert service.active_weights("hybrid", 0) == {"onboarding": 1.0}
    assert all(service.active_weights("hybrid", s) == {"basket": 1.0} for s in range(1, 8))
    assert service.active_weights("cooccurrence", 0) == {"popularity": 1.0}    # empty basket -> fallback
    assert service.active_weights("cooccurrence", 2) == {"basket": 1.0}
    assert service.active_weights("onboarding", 3) == {"onboarding": 1.0}
    assert service.active_weights("popularity", 0) == {"popularity": 1.0}


@pytest.mark.req("FR13")
@pytest.mark.parametrize("cart", [[], [6], [1, 4], [1, 2, 3, 6]])
def test_response_schema(client, cart):
    r = post(client, onboarding={"departments": [1], "aisles": [3]}, cart=cart, k=4)
    assert r["model"] == "hybrid" and r["stage"] == len(cart)
    assert [i["rank"] for i in r["items"]] == list(range(1, len(r["items"]) + 1))
    assert r["elapsed_ms"] >= 0
    for item in r["items"]:
        assert {"product_id", "product_name", "aisle", "department", "rank", "reason"} <= set(item)
        # the reason names a signal that is actually switched on at this stage
        assert item["reason"]["signal"] in set(r["weights"]) | {"popularity"}


@pytest.mark.req("FR13")
def test_k_larger_than_catalogue_is_handled(client):
    r = post(client, cart=[1], k=MAX_K)
    assert len(ids(r)) == len(set(ids(r))) == len(PRODUCTS) - 1   # everything except the cart item


@pytest.mark.req("FR13", "NFR8")
def test_aisle_reason(client):
    r = post(client, onboarding={"aisles": [3]}, k=2)
    assert r["items"][0]["reason"] == {"signal": "onboarding", "text": "Popular in Fresh Fruits, an aisle you picked"}


@pytest.mark.req("NFR8")
def test_reasons_are_plain_language(client):
    texts = set()
    for cart in ([], [1], [6], [4, 5]):
        for depts in ([], [1], [2, 3]):
            for model in ("hybrid", "cooccurrence", "onboarding", "popularity"):
                r = post(client, onboarding={"departments": depts}, cart=cart, k=6, model=model)
                texts |= {i["reason"]["text"] for i in r["items"]}
    for t in texts:
        assert t[0].isupper() and len(t) <= 90, t
        assert not re.search(r"_|\bnan\b|\bNone\b|\{|\}|\d{3,}", t), f"technical text leaked: {t!r}"


# ------------------------------------------------------------------ FR14 model switching
@pytest.mark.req("FR14")
def test_each_model_id_serves_its_own_model(client, bundle):
    q = Query(user_id=0, order_id=0, stage=1, prefix=[6], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [2], "aisles": []})
    expected = {"cooccurrence": bundle.components["basket"].basket.recommend(q, 4),   # plain, not boosted
                "onboarding": bundle.components["onboarding"].recommend(q, 4),
                "popularity": bundle.popularity.recommend(q, 4)}
    for model, exp in expected.items():
        assert ids(post(client, onboarding={"departments": [2]}, cart=[6], k=4, model=model)) == exp
    assert len({tuple(v) for v in expected.values()}) > 1     # switching really changes the list


# ------------------------------------------------------------------ NFR9 stateless, no personal data
@pytest.mark.req("NFR9")
def test_api_is_stateless(client):
    body = {"onboarding": {"departments": [1]}, "cart": [4], "k": 5}
    first = ids(post(client, **body))
    post(client, onboarding={"departments": [3]}, cart=[6, 7], k=5, model="onboarding")   # another "user"
    assert ids(post(client, **body)) == first


@pytest.mark.req("NFR9")
def test_no_user_identifiers_in_bundle_or_responses(client, bundle):
    assert "user_id" not in bundle.catalog.columns
    blob = pickle.dumps(bundle.components) + pickle.dumps(bundle.popularity)
    assert b"user_id" not in blob                       # fitted models keep no per-user data
    r = post(client, cart=[1], k=3)
    assert "user" not in str(r).lower()


# ------------------------------------------------------------------ NFR1 / NFR5 bundle
@pytest.mark.req("NFR1", "NFR5")
def test_bundle_learns_from_training_users_only(ds):
    train_users = set(ds.orders["user_id"].iloc[::2])           # every other user
    b = build_bundle(ds, train_users, log=lambda *_: None)
    train_b = ds.baskets[ds.baskets["user_id"].isin(train_users)]
    expected = train_b["product_id"].value_counts()
    got = b.catalog.set_index("product_id")["n_purchases"]
    for pid in PRODUCTS:
        assert got[pid] == expected.get(pid, 0)
    assert b.meta["n_train_users"] == len(train_users)
    # the fitted models themselves match models fitted on the training users' baskets only
    from grocery_rec import GlobalPopularity, ItemCooccurrence, OnboardingPrior
    import numpy as np
    assert b.popularity.ranking_ == GlobalPopularity("all").fit(train_b).ranking_
    from grocery_rec import TUNED_COMPONENTS
    ob = OnboardingPrior(ds.products, **TUNED_COMPONENTS["onboarding_kwargs"]).fit(train_b)
    assert b.components["onboarding"].by_dept_ == ob.by_dept_ and b.components["onboarding"].by_aisle_ == ob.by_aisle_
    co = ItemCooccurrence(**TUNED_COMPONENTS["cooc_kwargs"]).fit(train_b)
    served = b.components["basket"].basket                # v2: OnboardingBoost around the co-occurrence model
    assert np.array_equal(served.items_, co.items_)
    assert np.array_equal(served.neigh_idx_, co.neigh_idx_)
    assert np.array_equal(served.neigh_w_, co.neigh_w_)


@pytest.mark.req("NFR5")
def test_outdated_bundle_is_refused(bundle, tmp_path):
    path = save_bundle(bundle, tmp_path / "b.pkl")
    old = load_bundle(path)
    old.version = 0
    save_bundle(old, path)
    with pytest.raises(RuntimeError, match="rebuild"):
        load_bundle(path)


@pytest.mark.req("NFR5")
def test_service_uses_the_schedule_named_in_the_bundle(bundle):
    from grocery_rec import WEIGHT_SCHEDULES
    svc = RecommenderService(bundle)
    assert bundle.meta["schedule"] == "tuned_2way"
    assert svc.schedule is WEIGHT_SCHEDULES["tuned_2way"]


@pytest.mark.req("FR13", "NFR8")
# regression test for D-05 (fixed 6 Oct 2026)
def test_weight_bar_matches_the_reasons_when_onboarding_is_skipped(client):
    r = post(client, k=5)                               # no onboarding, empty basket
    signals = {i["reason"]["signal"] for i in r["items"]}
    assert signals == {"popularity"}
    assert r["weights"] == {"popularity": 1.0}


# ------------------------------------------------------------------ v2 demo (27 Oct 2026, D9)
@pytest.mark.req("NFR5", "FR14")
def test_v2_bundle_serves_the_tuned_models_and_their_scores(bundle):
    from grocery_rec import TUNED_COMPONENTS, ItemCooccurrence, OnboardingBoost
    from app.service import OFFLINE_RECALL10
    svc = RecommenderService(bundle)
    t = TUNED_COMPONENTS
    assert bundle.meta["suite"] == "v2" and svc.suite == "v2"
    assert isinstance(bundle.components["basket"], OnboardingBoost)
    assert (svc.boost.gamma, svc.boost.dept_share) == (t["boost_kwargs"]["gamma"], t["boost_kwargs"]["dept_share"])
    assert isinstance(svc.models["cooccurrence"], ItemCooccurrence)          # the baseline is NOT boosted
    assert svc.models["cooccurrence"].weighting == t["cooc_kwargs"]["weighting"]
    assert bundle.components["onboarding"].dept_weight == t["onboarding_kwargs"]["dept_weight"]
    meta = svc.meta()
    assert {m["id"]: m["offline_recall10"] for m in meta["models"]} == OFFLINE_RECALL10["v2"]
    assert meta["bundle"]["suite"] == "v2"


@pytest.mark.req("NFR5")
def test_oct6_bundle_still_serves_the_6_oct_models(ds):
    from grocery_rec import ItemCooccurrence
    from app.service import OFFLINE_RECALL10
    b = build_bundle(ds, ds.orders["user_id"].unique(), suite="oct6", log=lambda *_: None)
    svc = RecommenderService(b)
    assert svc.suite == "oct6" and svc.boost is None
    assert isinstance(b.components["basket"], ItemCooccurrence) and b.components["basket"].weighting == "count"
    assert b.components["onboarding"].dept_weight == 1.0
    assert {m["id"]: m["offline_recall10"] for m in svc.meta()["models"]} == OFFLINE_RECALL10["oct6"]
    with pytest.raises(ValueError):
        build_bundle(ds, ds.orders["user_id"].unique(), suite="v3", log=lambda *_: None)


@pytest.mark.req("FR13", "NFR8")
def test_basket_reason_share_is_the_conditional_weight(bundle, client):
    """v2 weights already are P(item | cart item); the reason must show that share, not divide again."""
    r = post(client, cart=[1], k=5, model="cooccurrence")
    cooc = bundle.components["basket"].basket
    i = cooc.index_[1]
    w = {int(cooc.items_[j]): float(x) for j, x in zip(cooc.neigh_idx_[i], cooc.neigh_w_[i]) if x > 0}
    basket_items = [it for it in r["items"] if it["reason"]["signal"] == "basket"]
    assert basket_items
    for it in basket_items:
        assert it["reason"]["share"] == pytest.approx(min(1.0, w[it["product_id"]]), abs=5e-4)


@pytest.mark.req("FR7", "NFR8")
def test_boost_is_flagged_only_for_the_hybrid_with_answers(client):
    with_aisle = post(client, onboarding={"aisles": [3]}, cart=[1], k=8)
    assert with_aisle["boosted"] is True
    for it in with_aisle["items"]:
        picked = it["reason"].get("picked")
        assert picked in (None, "aisle")
        if picked:
            assert it["reason"]["signal"] == "basket" and it["aisle_id"] == 3
    assert post(client, cart=[1], k=8)["boosted"] is False                                   # no answers
    assert post(client, onboarding={"aisles": [3]}, k=8)["boosted"] is False                 # empty basket
    base = post(client, onboarding={"aisles": [3]}, cart=[1], k=8, model="cooccurrence")
    assert base["boosted"] is False and all("picked" not in it["reason"] for it in base["items"])
