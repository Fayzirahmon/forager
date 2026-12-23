"""Unit tests for the demo app: data layer (bundle), service and HTTP API.

Uses a tiny hand-made dataset so the tests run in about a second and never
need the real Instacart files.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from app.api import create_app  # noqa: E402
from app.artifacts import build_bundle, load_bundle, save_bundle  # noqa: E402
from app.service import RecommenderService  # noqa: E402
from grocery_rec import Query, StageAwareHybrid, WEIGHT_SCHEDULES  # noqa: E402
from grocery_rec.data import Dataset  # noqa: E402

# products: id -> (name, aisle, department)
PRODUCTS = {
    1: ("Whole Milk", 1, 1), 2: ("Butter", 2, 1), 3: ("Cheddar Cheese", 2, 1),
    4: ("Bananas", 3, 2), 5: ("Apples", 3, 2),
    6: ("Pasta", 4, 3), 7: ("Tomato Sauce", 4, 3), 8: ("Organic Oat Milk", 1, 1),
}
# basket templates; each is repeated so every item passes min_count=5
TEMPLATES = [([6, 7], 8), ([1, 2], 6), ([4, 5], 5), ([1, 4], 4), ([3], 2), ([8], 1)]


def _dataset() -> Dataset:
    rows, orders, oid = [], [], 0
    for items, reps in TEMPLATES:
        for _ in range(reps):
            oid += 1
            orders.append({"order_id": oid, "user_id": oid, "order_number": 1, "eval_set": "prior",
                           "order_dow": 0, "order_hour_of_day": 10, "days_since_prior_order": None})
            for pos, p in enumerate(items, 1):
                rows.append({"order_id": oid, "product_id": p, "add_to_cart_order": pos, "reordered": 0,
                             "user_id": oid, "order_number": 1})
    products = pd.DataFrame([{"product_id": p, "product_name": n, "aisle_id": a, "department_id": d}
                             for p, (n, a, d) in PRODUCTS.items()])
    aisles = pd.DataFrame({"aisle_id": [1, 2, 3, 4], "aisle": ["milk", "butter cheese", "fresh fruits", "pasta"]})
    depts = pd.DataFrame({"department_id": [1, 2, 3], "department": ["dairy eggs", "produce", "dry goods pasta"]})
    products = products.merge(aisles, on="aisle_id").merge(depts, on="department_id")
    return Dataset(orders=pd.DataFrame(orders), baskets=pd.DataFrame(rows), products=products)


@pytest.fixture(scope="module")
def bundle():
    ds = _dataset()
    return build_bundle(ds, ds.orders["user_id"].unique(), log=lambda *_: None)


@pytest.fixture(scope="module")
def client(bundle):
    return TestClient(create_app(service=RecommenderService(bundle)))


def _rec(client, **body):
    r = client.post("/api/recommend", json=body)
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ data layer
def test_bundle_roundtrip(bundle, tmp_path):
    path = save_bundle(bundle, tmp_path / "b.pkl")
    loaded = load_bundle(path)
    assert loaded.meta["n_products"] == len(PRODUCTS)
    assert set(loaded.components) == {"onboarding", "basket"}
    assert loaded.catalog["n_purchases"].iloc[0] == loaded.catalog["n_purchases"].max()  # sorted by popularity


def test_missing_bundle_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="build_app_artifacts"):
        load_bundle(tmp_path / "nope.pkl")


# ------------------------------------------------------------------ catalogue endpoints
def test_health_and_meta(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert {d["department"] for d in meta["departments"]} == {"Dairy Eggs", "Produce", "Dry Goods Pasta"}
    assert {m["id"] for m in meta["models"]} == {"hybrid", "cooccurrence", "onboarding", "popularity"}
    assert meta["limits"]["max_departments"] == 3


def test_search_matches_all_words_and_ranks_by_popularity(client):
    names = [p["product_name"] for p in client.get("/api/products/search", params={"q": "milk"}).json()["items"]]
    assert names == ["Whole Milk", "Organic Oat Milk"]  # Whole Milk is bought far more often
    names = [p["product_name"] for p in client.get("/api/products/search", params={"q": "oat milk"}).json()["items"]]
    assert names == ["Organic Oat Milk"]


def test_search_department_filter(client):
    items = client.get("/api/products/search", params={"department_id": 2}).json()["items"]
    assert {p["product_id"] for p in items} == {4, 5}


def test_product_lookup(client):
    assert client.get("/api/products/7").json()["product_name"] == "Tomato Sauce"
    assert client.get("/api/products/999").status_code == 404


# ------------------------------------------------------------------ recommendations
def test_stage0_hybrid_follows_onboarding(client):
    r = _rec(client, onboarding={"departments": [3]}, cart=[], k=3)
    assert r["stage"] == 0
    assert r["weights"] == {"onboarding": 1.0}
    assert {i["product_id"] for i in r["items"][:2]} == {6, 7}      # the dry-goods-pasta items
    assert r["items"][0]["reason"]["signal"] == "onboarding"
    assert "Dry Goods Pasta" in r["items"][0]["reason"]["text"]


def test_stage1_hybrid_switches_to_basket(client):
    r = _rec(client, onboarding={"departments": [2]}, cart=[6], k=3)
    assert r["stage"] == 1
    assert r["weights"] == {"basket": 1.0}
    top = r["items"][0]
    assert top["product_id"] == 7                                  # pasta -> tomato sauce
    assert top["reason"]["signal"] == "basket" and top["reason"]["source"] == "Pasta"
    assert 0 < top["reason"]["share"] <= 1
    assert top["reason"]["text"] == "In almost every order that includes Pasta"   # Pasta only ever sits with Sauce here


def test_cart_items_never_recommended_and_duplicates_ignored(client):
    r = _rec(client, cart=[1, 1, 2], k=8)
    ids = [i["product_id"] for i in r["items"]]
    assert r["stage"] == 2
    assert not {1, 2} & set(ids)
    assert len(ids) == len(set(ids))


def test_skipped_onboarding_falls_back_to_popularity(client):
    r = _rec(client, k=2)
    assert [i["product_id"] for i in r["items"]] == [1, 4]         # the two best-sellers
    assert all(i["reason"]["signal"] == "popularity" for i in r["items"])


def test_api_ranking_is_exactly_the_evaluated_model(bundle, client):
    """The demo must serve the same ranking the thesis evaluates."""
    model = StageAwareHybrid(components=bundle.components, fallback=bundle.popularity,
                             weight_schedule=WEIGHT_SCHEDULES["tuned_2way"])
    for cart, depts in [([], [1]), ([4], [1]), ([1, 6], [2, 3])]:
        q = Query(user_id=0, order_id=0, stage=len(cart), prefix=cart, truth=set(), truth_rep=set(),
                  truth_expl=set(), onboarding={"departments": depts, "aisles": []})
        expected = model.recommend(q, 5)
        got = [i["product_id"] for i in _rec(client, onboarding={"departments": depts}, cart=cart, k=5)["items"]]
        assert got == expected


@pytest.mark.parametrize("model", ["cooccurrence", "onboarding", "popularity"])
def test_baseline_models_selectable(client, model):
    r = _rec(client, onboarding={"departments": [1]}, cart=[6], k=3, model=model)
    assert r["model"] == model and len(r["items"]) == 3


@pytest.mark.parametrize("body", [
    {"cart": [999]},                                       # unknown product
    {"onboarding": {"departments": [1, 2, 3, 1]}},         # too many departments
    {"onboarding": {"departments": [42]}},                 # unknown department
    {"onboarding": {"aisles": [99]}},                      # unknown aisle
    {"model": "deep-learning"},                            # unknown model
    {"k": 0},                                              # k out of range
])
def test_invalid_requests_rejected(client, body):
    assert client.post("/api/recommend", json=body).status_code == 422


# ------------------------------------------------------------------ frontend
def test_frontend_is_served(client):
    page = client.get("/")
    assert page.status_code == 200 and "Forager" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
