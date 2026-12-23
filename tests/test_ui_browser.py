"""Browser (end-to-end UI) tests for the demo: a real Chromium clicks through the
web page served by the real FastAPI app (FR11-FR14, NFR3, NFR8).

A small hand-made catalogue keeps every expected result checkable by hand.
One extra test (marker `system`) repeats the main flow on the real model bundle
and saves screenshots for the thesis to test-results/ui/.

Needs Playwright with a Chromium build:  pip install playwright && playwright install chromium
The tests are skipped automatically when that is not available.
"""
from __future__ import annotations

import os
import socket
import threading
import time
from pathlib import Path

import pandas as pd
import pytest

from conftest import ROOT

sync_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.ui

SHOTS = ROOT / "test-results" / "ui"

# ------------------------------------------------------------------ a small, realistic catalogue
# id: (name, aisle, department)
PRODUCTS = {
    1: ("Spaghetti", 1, 1), 2: ("Penne", 1, 1), 3: ("Tomato Pasta Sauce", 2, 1), 4: ("Basil Pesto", 2, 1),
    5: ("Bananas", 3, 2), 6: ("Apples", 3, 2), 7: ("Baby Spinach", 4, 2),
    8: ("Whole Milk", 5, 3), 9: ("Cheddar Cheese", 6, 3),
    10: ("Sourdough Bread", 7, 4), 11: ("Sparkling Water", 8, 5), 12: ("<b>Bold</b> Beans", 1, 1),
    13: ("Mystery Item", 9, 6),   # Instacart's "missing" department: never bought, hidden in onboarding
}
AISLES = {1: "dry pasta", 2: "pasta sauce", 3: "fresh fruits", 4: "packaged vegetables fruits", 5: "milk",
          6: "packaged cheese", 7: "bread", 8: "water seltzer sparkling water", 9: "missing"}
DEPTS = {1: "dry goods pasta", 2: "produce", 3: "dairy eggs", 4: "bakery", 5: "beverages", 6: "missing"}
VISIBLE_AISLES = len(AISLES) - 1   # the "missing" aisle is hidden
# (items, repetitions): every item reaches co-occurrence's min_count of 5
TEMPLATES = [([1, 3], 9), ([2, 4], 6), ([5, 6], 12), ([5, 8], 7), ([8, 9], 6), ([10, 9], 5), ([7, 6], 5),
             ([11], 5), ([12, 1], 5)]


def _dataset():
    from grocery_rec.data import Dataset
    rows, orders, oid = [], [], 0
    for items, reps in TEMPLATES:
        for _ in range(reps):
            oid += 1
            orders.append({"order_id": oid, "user_id": oid, "order_number": 1, "eval_set": "prior",
                           "order_dow": 0, "order_hour_of_day": 10, "days_since_prior_order": None})
            rows += [{"order_id": oid, "product_id": p, "add_to_cart_order": i, "reordered": 0,
                      "user_id": oid, "order_number": 1} for i, p in enumerate(items, 1)]
    products = pd.DataFrame([{"product_id": p, "product_name": n, "aisle_id": a, "department_id": d}
                             for p, (n, a, d) in PRODUCTS.items()])
    products = (products.merge(pd.DataFrame({"aisle_id": list(AISLES), "aisle": list(AISLES.values())}), on="aisle_id")
                .merge(pd.DataFrame({"department_id": list(DEPTS), "department": list(DEPTS.values())}),
                       on="department_id"))
    return Dataset(orders=pd.DataFrame(orders), baskets=pd.DataFrame(rows), products=products)


# ------------------------------------------------------------------ live server + browser
def _serve(service):
    import uvicorn
    from app.api import create_app
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(service=service), host="127.0.0.1", port=port,
                                           log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return server, thread, f"http://127.0.0.1:{port}"


@pytest.fixture(scope="module")
def service():
    from app.artifacts import build_bundle
    from app.service import RecommenderService
    ds = _dataset()
    return RecommenderService(build_bundle(ds, ds.orders["user_id"].unique(), log=lambda *_: None))


@pytest.fixture(scope="module")
def base_url(service):
    server, thread, url = _serve(service)
    yield url
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:                       # browser binaries not installed
            pytest.skip(f"Chromium for Playwright not available: {e}")
        yield b
        b.close()


@pytest.fixture
def page(browser, base_url):
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base_url)
    pg.wait_for_selector("#products .product")
    yield pg
    assert not errors, f"JavaScript errors on the page: {errors}"
    ctx.close()


# ------------------------------------------------------------------ helpers
def names(page):
    page.wait_for_function("document.getElementById('products').getAttribute('aria-busy') === 'false'")
    return page.locator("#products .product h3").all_inner_texts()


def wait_count(page, n):
    page.wait_for_function(f"document.getElementById('header-count').textContent === '{n}'")
    page.wait_for_function("document.getElementById('products').getAttribute('aria-busy') === 'false'")


def open_prefs(page):
    page.click("button.primary[data-action=preferences]")
    page.wait_for_selector("#preferences-dialog[open]")


def choose(page, depts=(), aisles=()):
    open_prefs(page)
    for d in depts:
        page.locator("#department-choices button", has_text=d).first.click()
    if aisles:
        page.evaluate("document.getElementById('aisle-details').open = true")
    for a in aisles:
        page.locator("#aisle-choices button", has_text=a).first.click()
    page.click("[data-action=save-prefs]")
    page.wait_for_function("!document.getElementById('preferences-dialog').open")
    names(page)


def browse(page, query="", department=None):
    page.click("nav [data-view=browse], .nav[data-view=browse]")
    page.wait_for_selector("#search-form:not([hidden])")
    if department:
        page.select_option("#department", label=department)
    page.fill("#search", query)
    page.dispatch_event("#search-form", "submit")
    page.wait_for_function("document.getElementById('products').getAttribute('aria-busy') === 'false'")
    page.wait_for_function(f"[...document.querySelectorAll('#products .product h3')]"
                           f".every(e => e.textContent.toLowerCase().includes({query.lower()!r}))")


def add(page, name):
    page.locator("#products .product", has_text=name).locator("button.add").first.click()


# ------------------------------------------------------------------ FR11 preferences (optional onboarding)
@pytest.mark.req("FR11", "FR13")
def test_shopping_starts_without_preferences_on_crowd_favourites(page):
    assert page.inner_text("#section-title") == "Popular right now"
    assert page.inner_text("#header-count") == "0"
    assert page.locator("#products .product").count() == 10
    assert page.locator("#products .reason").first.inner_text().strip().endswith("Popular with all shoppers")


@pytest.mark.req("FR11")
def test_preferences_cap_departments_at_three_in_order(page):
    open_prefs(page)
    page.click("#all-depts")
    for d in ["Produce", "Dairy & eggs", "Bakery", "Beverages"]:
        page.locator("#department-choices button", has_text=d).first.click()
    assert page.locator("#department-choices button[aria-pressed=true]").count() == 3
    assert "up to 3 departments" in page.inner_text("#pref-feedback")
    order = {d: page.locator("#department-choices button", has_text=d).first.locator(".choice-order").inner_text()
             for d in ["Produce", "Dairy & eggs", "Bakery"]}
    assert order == {"Produce": "1", "Dairy & eggs": "2", "Bakery": "3"}


@pytest.mark.req("FR11")
def test_preferences_cap_aisles_at_five_and_hide_missing(page):
    open_prefs(page)
    page.evaluate("document.getElementById('aisle-details').open = true")
    aisles = page.locator("#aisle-choices button")
    assert aisles.count() == VISIBLE_AISLES
    assert "missing" not in " ".join(aisles.all_inner_texts()).lower()
    for i in range(6):
        aisles.nth(i).click()
    assert page.locator("#aisle-choices button[aria-pressed=true]").count() == 5
    assert "up to 5 aisles" in page.inner_text("#pref-feedback")


@pytest.mark.req("FR11", "FR13", "NFR8")
def test_chosen_department_leads_the_empty_basket_suggestions(page):
    choose(page, depts=["Dairy & eggs"])
    assert page.inner_text("#section-title") == "Picked for you"
    assert set(names(page)[:2]) == {"Whole Milk", "Cheddar Cheese"}
    assert page.inner_text("#preferences-label").startswith("Edit preferences")


@pytest.mark.req("FR11")
def test_clearing_preferences_returns_to_crowd_favourites(page):
    choose(page, depts=["Dairy & eggs"])
    open_prefs(page)
    page.click("[data-action=clear-prefs]")
    page.wait_for_function("document.getElementById('section-title').textContent === 'Popular right now'")


# ------------------------------------------------------------------ FR12 / FR13 basket and refresh
@pytest.mark.req("FR12", "FR13", "NFR8")
def test_adding_an_item_switches_to_bought_together_and_marks_new_items(page):
    add(page, "Bananas")
    wait_count(page, 1)
    assert page.inner_text("#section-title") == "Goes well with your basket"
    assert page.inner_text("#update-banner").startswith("Added Bananas.")
    top = names(page)
    assert "Bananas" not in top and top[0] in ("Apples", "Whole Milk")
    reason = page.locator("#products .product", has_text="Apples").locator(".reason").inner_text()
    assert "orders that include Bananas" in reason
    assert page.locator("#desktop-basket .basket-item").count() == 1


@pytest.mark.req("FR12", "FR13")
def test_removing_the_item_restores_the_fresh_start(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click("#desktop-basket [data-remove]")
    wait_count(page, 0)
    assert page.inner_text("#section-title") == "Popular right now"
    assert "Your basket is empty" in page.inner_text("#desktop-basket")


@pytest.mark.req("FR12")
def test_search_matches_word_starts_within_a_department(page):
    browse(page, "pa", department="Pasta & grains")
    found = names(page)
    assert "Tomato Pasta Sauce" in found and "Penne" not in found
    assert "matches" in page.inner_text("#result-note")


@pytest.mark.req("FR12")
def test_an_unmatched_search_offers_a_way_back(page):
    browse(page, "zzzz")
    assert "No products found" in page.inner_text("#products")
    page.click("[data-action=reset-search]")
    page.wait_for_function("document.querySelectorAll('#products .product').length > 0")


@pytest.mark.req("FR12", "FR13")
def test_adding_from_browse_marks_the_item_in_the_basket(page):
    browse(page, "spag")
    add(page, "Spaghetti")
    wait_count(page, 1)
    card = page.locator("#products .product", has_text="Spaghetti")
    assert card.locator(".qty-value").inner_text() == "1"
    assert card.locator("button.add").count() == 0


@pytest.mark.req("NFR8")
def test_product_names_are_shown_as_text_not_html(page):
    browse(page, "bold")
    assert page.locator("#products h3", has_text="<b>Bold</b> Beans").count() == 1
    assert page.locator("#products h3 b").count() == 0


@pytest.mark.req("FR12")
def test_search_suggestions_open_the_product_page(page):
    page.click("#search")
    page.keyboard.type("spag")
    page.wait_for_selector("#suggest:not([hidden]) .suggestion[data-open]")
    page.locator("#suggest .suggestion[data-open]", has_text="Spaghetti").click()
    page.wait_for_selector("#product-view:not([hidden]) .pd-info")
    assert "Spaghetti" in page.inner_text("#product-detail h1")
    page.wait_for_selector("#pd-together .product")
    together = page.locator("#pd-together h3").all_inner_texts()
    assert together[0] == "Tomato Pasta Sauce"                  # bought with spaghetti in every order
    page.click("#product-detail .add")
    wait_count(page, 1)


@pytest.mark.req("FR12")
def test_department_sidebar_and_filters_narrow_the_catalogue(page):
    page.click(".nav[data-view=browse]")
    page.wait_for_selector("#dept-nav:not([hidden]) .dept-link")
    page.locator("#dept-nav .dept-link", has_text="Produce").click()
    page.wait_for_function("document.getElementById('section-title').textContent === 'Produce'")
    page.locator("#dept-nav .aisle-link", has_text="Fresh Fruits").click()
    page.wait_for_function("document.getElementById('section-title').textContent === 'Fresh Fruits'")
    assert set(names(page)) == {"Bananas", "Apples"}
    page.select_option("#sort", "name")
    assert names(page) == ["Apples", "Bananas"]


@pytest.mark.req("FR12")
def test_shopping_list_mode_ticks_items_off(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click("#desktop-basket [data-action=finish]")
    page.wait_for_selector("#review-view:not([hidden]) .review-row")
    page.click("[data-action=shop-mode]")
    page.click("[data-tick]")
    page.wait_for_selector(".review-row.done")
    assert "1 of 1" in page.inner_text("#review-summary")


@pytest.mark.req("FR12", "FR13")
def test_a_saved_list_can_be_shopped_again(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click("#desktop-basket [data-action=finish]")
    page.wait_for_selector("#review-view:not([hidden]) .review-row")
    page.click("[data-action=save-list]")
    page.click("#review-summary [data-action=clear]")
    wait_count(page, 0)
    page.click(".fav-link")
    page.wait_for_selector("#saved-lists:not([hidden]) .saved-list")
    page.click("[data-load-list='0']")
    wait_count(page, 1)
    page.click(".nav[data-view=discover]")
    page.wait_for_function("document.getElementById('section-title').textContent === 'Goes well with your basket'")


@pytest.mark.req("FR12")
def test_recently_viewed_products_appear_on_the_home_page(page):
    page.locator("#products .product .name-link", has_text="Apples").click()
    page.wait_for_selector("#product-view:not([hidden]) .pd-info")
    page.click("[data-action=back]")
    page.wait_for_selector("#recent .product")
    assert page.locator("#recent h3").all_inner_texts() == ["Apples"]


# ------------------------------------------------------------------ FR14 research lab
@pytest.mark.req("FR14", "FR13")
def test_research_lab_compares_every_model_on_the_same_basket(page, service):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click(".nav[data-view=research]")
    page.wait_for_selector("#research-results article.model")
    cards = page.locator("#research-results article.model")
    assert cards.count() == len(service.models)
    assert "PROPOSED" in cards.first.inner_text()
    assert "Basket-led" in page.inner_text("#research-context")
    for i in range(cards.count()):
        assert cards.nth(i).locator("ol li").count() > 0
        assert "Server ranking time" in cards.nth(i).inner_text()


# ------------------------------------------------------------------ finishing and errors
@pytest.mark.req("FR12")
def test_review_basket_lists_items_with_total_and_suggestions(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click("#desktop-basket [data-action=finish]")
    page.wait_for_selector("#review-view:not([hidden]) .review-row")
    assert "Bananas" in page.inner_text("#review-list")
    assert "Estimated total" in page.inner_text("#review-summary")
    page.wait_for_selector("#forgotten .product")              # the recommender's picks for this basket
    assert "Bananas" not in page.locator("#forgotten h3").all_inner_texts()


# ------------------------------------------------------------------ shop features (display only)
@pytest.mark.req("FR12", "FR13")
def test_quantity_changes_the_total_but_not_the_suggestions(page):
    add(page, "Bananas")
    wait_count(page, 1)
    before = names(page)
    price = float(page.locator("#desktop-basket .line-total").first.inner_text().strip("$"))
    page.click("#desktop-basket [data-inc]")
    wait_count(page, 2)
    assert page.locator("#desktop-basket .qty-value").first.inner_text() == "2"
    assert page.inner_text("#desktop-basket .subtotal strong") == f"${2 * price:.2f}"
    assert names(page) == before                                 # the model still sees one Bananas


@pytest.mark.req("FR12")
def test_basket_and_favourites_survive_a_reload(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.locator("#products .product", has_text="Apples").locator("button.fav").click()
    page.wait_for_function("document.getElementById('fav-count').textContent === '1'")
    page.reload()
    page.wait_for_selector("#products .product")
    wait_count(page, 1)
    assert page.inner_text("#section-title") == "Goes well with your basket"
    page.click(".fav-link")
    page.wait_for_function("document.querySelectorAll('#products .product').length === 1")
    assert names(page) == ["Apples"]


@pytest.mark.req("FR12")
def test_clear_basket_returns_to_best_sellers(page):
    add(page, "Bananas")
    wait_count(page, 1)
    page.click("#desktop-basket [data-action=clear]")
    wait_count(page, 0)
    page.wait_for_function("document.getElementById('section-title').textContent === 'Popular right now'")


@pytest.mark.req("NFR8")
def test_clear_message_when_the_api_is_unreachable(browser, base_url):
    ctx = browser.new_context()
    pg = ctx.new_page()
    pg.route("**/api/**", lambda route: route.abort())
    pg.goto(base_url)
    pg.wait_for_selector("#retry-startup")
    assert "local server" in pg.inner_text("#startup")
    ctx.close()


# ------------------------------------------------------------------ the real bundle (system level)
@pytest.mark.system
@pytest.mark.req("FR11", "FR12", "FR13", "NFR3")
@pytest.mark.skipif(not (ROOT / "app_data" / "model_bundle.pkl").exists(), reason="model bundle not built")
def test_main_flow_on_the_real_bundle_with_screenshots(browser):
    from app.artifacts import load_bundle
    from app.service import RecommenderService
    server, thread, url = _serve(RecommenderService(load_bundle(ROOT / "app_data" / "model_bundle.pkl")))
    SHOTS.mkdir(parents=True, exist_ok=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    pg = ctx.new_page()
    try:
        pg.goto(url)
        pg.wait_for_selector("#products .product")
        pg.screenshot(path=str(SHOTS / "1_home.png"))
        choose(pg, depts=["Produce", "Dairy & eggs"])
        assert pg.inner_text("#section-title") == "Picked for you"
        pg.screenshot(path=str(SHOTS / "2_stage0.png"))
        browse(pg, "banana")
        add(pg, "Banana")
        wait_count(pg, 1)
        pg.click(".nav[data-view=discover]")
        pg.wait_for_function("document.getElementById('section-title').textContent === 'Goes well with your basket'")
        assert pg.locator("#products .reason").first.inner_text().strip().startswith(("↳In ", "In "))
        pg.screenshot(path=str(SHOTS / "3_stage1.png"))
        pg.click(".nav[data-view=research]")
        pg.wait_for_selector("#research-results article.model")
        ms = float(pg.locator("#research-results article.model").first.inner_text()
                   .split("Server ranking time:")[1].split("ms")[0])
        assert ms < 200
        pg.screenshot(path=str(SHOTS / "4_research.png"))
    finally:
        ctx.close()
        server.should_exit = True
        thread.join(timeout=5)
