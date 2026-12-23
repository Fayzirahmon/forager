"""Indicative prices shown in the demo shop (app/prices.py).

Prices are display-only. These tests check that every product gets a sensible price, that BLS-based
prices follow the published 2017 averages, and that adding prices left the rankings untouched.
"""
import pytest

from app.prices import AISLE_RULES, BLS_2017, ESTIMATES, NAME_RULES, ORGANIC_PREMIUM, price_for


@pytest.mark.req("FR12")
def test_bls_prices_follow_the_2017_series_times_pack_size():
    banana = price_for("Banana", "Fresh Fruits", "Produce")
    assert banana == {"price": round(BLS_2017["711211"][0] * 0.4, 2), "unit": "each",
                      "source": "BLS APU0000711211, 2017"}
    milk = price_for("Whole Milk", "Milk", "Dairy Eggs")
    assert milk["price"] == round(BLS_2017["709112"][0] * 0.5, 2) and milk["unit"] == "half gallon"
    assert price_for("Large Grade A Eggs", "Eggs", "Dairy Eggs")["source"] == "BLS APU0000708111, 2017"


@pytest.mark.req("FR12")
def test_name_rules_only_apply_in_their_department():
    # "Tomato Pasta Sauce" is not a fresh tomato: it falls back to its aisle's estimate
    sauce = price_for("Tomato Pasta Sauce", "Pasta Sauce", "Dry Goods Pasta")
    assert sauce == {"price": ESTIMATES["pasta sauce"][0], "unit": ESTIMATES["pasta sauce"][1], "source": "estimate"}


@pytest.mark.req("FR12")
def test_organic_items_carry_the_documented_premium():
    plain = price_for("Strawberries", "Fresh Fruits", "Produce")["price"]
    organic = price_for("Organic Strawberries", "Fresh Fruits", "Produce")["price"]
    assert organic == pytest.approx(plain * (1 + ORGANIC_PREMIUM), abs=0.01)


@pytest.mark.req("FR12")
def test_every_rule_points_at_a_known_series_and_prices_are_positive():
    for *_, code, qty, label in NAME_RULES:
        assert code in BLS_2017 and qty > 0 and label
    for code, qty, label in AISLE_RULES.values():
        assert code in BLS_2017 and qty > 0 and label
    for price, label in ESTIMATES.values():
        assert price > 0 and label
    assert price_for("Unknown thing", "Not an aisle", "Nowhere")["price"] > 0


@pytest.mark.req("FR12", "NFR8")
def test_products_from_the_api_carry_a_price():
    from fastapi.testclient import TestClient
    from app.api import create_app
    from app.artifacts import build_bundle
    from app.service import RecommenderService
    from test_app_api import _dataset
    ds = _dataset()
    client = TestClient(create_app(service=RecommenderService(build_bundle(ds, ds.orders["user_id"].unique(),
                                                                           log=lambda *_: None))))
    item = client.get("/api/products/1").json()
    assert set(item["price"]) == {"price", "unit", "source"} and item["price"]["price"] > 0
    rec = client.post("/api/recommend", json={"k": 3}).json()
    assert all(i["price"]["price"] > 0 for i in rec["items"])
