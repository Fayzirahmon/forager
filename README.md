# Forager

**A stage-aware hybrid recommender for first-session online grocery shoppers** (FYP2, XMUM).
A new shopper has no purchase history, so, like a forager in unfamiliar ground, the system
starts from what it can gather: onboarding answers first, then the growing basket.

Code for *Evaluating Hybrid Recommendation Strategies for First-Session Users in Online Grocery Shopping: A Stage-wise Comparison*. Rahmonov Fayzirahmon, XMUM, supervised by Dr. Subashini Raghavan.

## Quick start (demo, no dataset needed)

The trained model file `app_data/model_bundle.pkl` is included, so the demo runs without the Instacart data.
The GitHub repository leaves this file out because of its size. To run the demo from a clone, copy `app_data/model_bundle.pkl` from the submission zip, or rebuild it from the Instacart data with `python scripts/build_app_artifacts.py --data-dir data/raw`.
Needs Python 3.11 or newer. Open a terminal in this folder (the one containing this README) and paste
the block for your system.

**macOS / Linux (Terminal)**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q -m "not system" tests
python -m uvicorn app.api:create_app --factory
```

If `python3 --version` shows 3.10 or older, install Python 3.12 from python.org and use `python3.12`
in the first line.

**Windows (PowerShell)**

```powershell
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass -Force
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -q -m "not system" tests
python -m uvicorn app.api:create_app --factory
```

`py -0` lists the installed versions; any 3.11 or newer works in the first line.

Then open http://127.0.0.1:8000 (stop the app with Ctrl+C). The test run should end with
"190 passed": the browser tests (need Playwright) and the real-data tests (need the dataset) are skipped.
Re-running the experiments needs the dataset (see "Get the data").

## Status

| Part | Status |
|---|---|
| Data loader, fixed user split (72/8/20) | done |
| Cold-start protocol (stage 0-3 basket prefixes, repeat/explore labels, simulated onboarding) | done |
| Metrics: Recall@K, NDCG@K, HR@K, Recall_rep@K, Recall_expl@K, Coverage@K | done |
| Baselines: Global Popularity, Item Co-occurrence | done |
| EDA script + charts | done |
| Onboarding / content / basket components, stage-aware hybrid, weight tuning | done |
| Demo app: data bundle, FastAPI backend, web frontend, API tests | done |
| Significance test (D6), onboarding-noise sensitivity (D2) | run on 15,000 test users, both protocols (`results/<protocol>/`) |
| Defects found in testing (D-01 to D-07) | fixed on 6 Oct 2026; every result and the model bundle regenerated from the fixed code |
| Test suite: unit, integration, real-data system tests, mutation check | done: see `docs/testing/` |
| Round 3 (D9): tuned co-occurrence weighting, onboarding weights and onboarding boost | tuned on validation and run on the test set once, 27 Oct 2026 (`results/<protocol>/*_v2.*`); the demo serves the v2 models (rebuild the bundle once) |

## Setup

Needs Python 3.11 or newer (pandas 3 and the saved model bundle require it).

```bash
python -m venv .venv                 # Windows: py -3.11 -m venv .venv
.venv\Scripts\activate           # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q -m "not system" tests   # unit + integration, about 45 s, all should pass
```

## Get the data

1. Download **Instacart Market Basket Analysis** from Kaggle
   (kaggle.com/c/instacart-market-basket-analysis/data, or the mirror dataset
   `psparks/instacart-market-basket-analysis`).
2. Unzip these six CSVs into `data/raw/`: `orders.csv`, `order_products__prior.csv`,
   `order_products__train.csv`, `products.csv`, `aisles.csv`, `departments.csv`.

No data yet? Generate a synthetic sample with the same schema to test the pipeline
(its numbers are meaningless, so don't report them):

```bash
python scripts/make_sample_data.py --out data/sample
python scripts/run_baselines.py --data-dir data/sample --out-dir results_sample
```

## Run

```bash
python scripts/run_eda.py --data-dir data/raw                  # -> results/eda/
python scripts/run_baselines.py --data-dir data/raw --protocol first_order --max-test-users 5000
python scripts/run_baselines.py --data-dir data/raw --protocol masked_last --max-test-users 5000
```

The first run saves `results/split.csv`. **Keep this file.** Every later experiment must
use the same users. Without `--max-test-users` every test user is scored. The full data
needs about 4-6 GB of RAM.

### Round 3: tuned components (v2, docs/decisions.md D9)

The 6 Oct models used hand-set component settings. Round 3 tunes them on validation
users (co-occurrence weighting for the baseline AND the hybrid, onboarding department
weight, and an onboarding boost after stage 0), then runs the test set once. Every
`--suite v2` output gets a `_v2` suffix, so the 6 Oct files stay as they are; without
`--suite` the scripts still reproduce the 6 Oct run exactly.

```bash
# validation only: pick the settings, then check the switch still beats every blend
python scripts/tune_components.py --data-dir data/raw --protocol first_order
python scripts/tune_weights.py    --data-dir data/raw --protocol first_order --suite v2
# test set, once, with the settings in TUNED_COMPONENTS (src/grocery_rec/hybrid.py)
python scripts/run_hybrid.py                --data-dir data/raw --protocol first_order --max-test-users 15000 --suite v2
python scripts/run_significance.py          --data-dir data/raw --protocol first_order --max-test-users 15000 --suite v2
python scripts/run_onboarding_sensitivity.py --data-dir data/raw --protocol first_order --max-test-users 15000 --suite v2
```

Repeat with `--protocol masked_last`. The run of 27 Oct 2026 is logged in
`results/run_log_2026-10-27.txt`.

## Demo app (onboarding + real-time recommendations)

The proposal's "onboarding questions answered by the user and a real-time
recommendation module". Three layers:

| Layer | Files | What it does |
|---|---|---|
| Data | `scripts/build_app_artifacts.py`, `app/artifacts.py` | Fits the models once on TRAIN users (fixed split) and saves `app_data/model_bundle.pkl` |
| Backend | `app/service.py`, `app/api.py` | FastAPI service wrapping `grocery_rec`; adds a reason per recommendation |
| Frontend | `app/static/` | Shop with For you, Browse and Research lab views, header search with suggestions, a department and aisle sidebar with filters and sort, product pages, an optional preferences dialog, a basket with quantities and prices, favourites, saved lists and a basket review page with a shopping-list mode |

```bash
# 1. data: train once (full data: about 2 minutes, 4 GB RAM). Serves the v2 models (D9);
#    add --suite oct6 --out app_data/oct6_bundle.pkl for the 6 Oct demo
python scripts/build_app_artifacts.py --data-dir data/raw

# 2. backend + frontend
python -m uvicorn app.api:create_app --factory --reload
# open http://127.0.0.1:8000        API docs: http://127.0.0.1:8000/docs
```

Demo walkthrough: the shop opens on best-sellers. Open **Set your preferences**
to pick up to 3 departments and 5 aisles, and at **stage 0** the suggestions come
from those answers ("Picked for you"). Add one item and the suggestions switch
to basket co-occurrence (`tuned_2way`, D5), each with a reason such as "In 16% of
orders that include ...", and new items are marked. Items from the picked aisles and
departments are moved up (onboarding boost, D9). **Research lab** shows the hybrid
and the three baselines (co-occurrence, onboarding only, popularity) side by side for
the same basket, with each model's offline Recall@10 for the current basket size.
**Browse** searches the catalogue by word start (so "oat" does not match "goat"), with a
department and aisle sidebar, Organic / Gluten-free / Vegan filters (extra search words) and
sorting. A **product page** shows "Often bought with this" (item co-occurrence for that one
product) and more from the same aisle. **Review basket** groups the basket by department with an
estimated total and "You might have forgotten" (the hybrid's suggestions for that basket); it can
save the list, tick items off while shopping, download or print it.
The API ranking is tested to be identical to the `StageAwareHybrid` evaluated in the
thesis (`tests/test_app_api.py`).

### Prices (display only)

The Instacart data has no prices, so the shop shows **indicative prices** (`app/prices.py`).
They are never used by any model, ranking or evaluation; `tests/test_app_api.py` checks the
API ranking is still exactly the evaluated `StageAwareHybrid`.

- **BLS average prices.** Where the U.S. Bureau of Labor Statistics publishes an average retail
  price for the item type (CPI Average Price Data, U.S. city average, series `APU0000<code>`),
  the price is the **2017 annual mean** of that series times a typical pack size (for example
  bananas: $0.563/lb x 0.4 lb = $0.23 each; whole milk: $3.225/gal x 0.5 = $1.61 a half gallon).
  2017 matches the Instacart release. Values were taken from the BLS public API on 7 Dec 2026.
  This covers 20% of products and 36% of all purchases in the training orders.
- **Estimates.** Aisles with no BLS series (household, personal care, most snacks, ...) use a
  typical shelf price chosen by hand; the API marks these `"source": "estimate"`.
- **Organic premium.** Products named "organic" cost 20% more. USDA ERS (Carlson & Jaenicke 2016,
  ERR-209) found 2010 retail organic premiums above 20% for 16 of 17 foods (range 7% to 82%).

Quantities are a shop feature too: the recommender sees each basket item once, in the order it
was added, so changing a quantity changes the total but not the suggestions. The basket,
quantities, favourites and preferences are kept in the browser (localStorage) between visits.

API: `GET /api/meta`, `GET /api/products/search?q=&department_id=`,
`GET /api/products/{id}`, `POST /api/recommend`
`{"onboarding": {"departments": [16, 4], "aisles": [84]}, "cart": [24852], "k": 10, "model": "hybrid"}`.

## Layout

```
src/grocery_rec/
  data.py        load + merge Instacart files
  protocol.py    user split, stage-wise queries, repeat/explore labels, onboarding simulation
  metrics.py     Recall / NDCG / HR / coverage
  baselines.py   GlobalPopularity, ItemCooccurrence (count / cosine / conditional)  (+ the Recommender interface)
  evaluate.py    runs any Recommender over queries, summarises per stage
  onboarding.py, content.py, hybrid.py   the three components + stage-aware hybrid + OnboardingBoost
app/             demo app: artifacts.py (data), service.py + api.py (backend), static/ (frontend)
scripts/         data, experiments (run_*.py, tune_weights.py) and build_app_artifacts.py
tests/           unit, integration and system tests (pytest); conftest.py links tests to requirements
docs/            decisions.md (method decision log), testing/ (plan, report, tools)
```

## Testing

The test plan, the latest test report and the defect list are in `docs/testing/`.

```bash
python -m pytest -m "not system" tests      # unit, integration and browser tests (synthetic data, ~50 s)
python -m pytest -m system tests            # real-data system tests (needs data/raw and app_data, ~3 min)
python docs/testing/mutation_check.py       # plants deliberate bugs and checks that the tests catch each one
python scripts/measure_serving.py           # response time and memory of the demo on the real bundle
```

Every test is linked to the requirement it verifies (`@pytest.mark.req("FR3", "NFR1")`).
Run `TRACE_OUT=test-results/traceability.csv python -m pytest tests --cov=src/grocery_rec --cov=app
--cov-report=json:test-results/coverage.json`, then `python docs/testing/make_report.py`
to regenerate `docs/testing/test-report.md`. On Windows PowerShell, set the variable first:
`$env:TRACE_OUT="test-results/traceability.csv"`.

Browser tests need `pip install playwright` and `playwright install chromium`; without them they are skipped.

Known open defects are kept as strict expected failures in the tests (`xfail`), so the suite
turns red as soon as one is fixed without updating the list.

## Adding the hybrid model later

Any class with `fit(train_baskets)` and `recommend(query, k)` works with `evaluate()`.
A `query` provides `prefix` (items in the cart so far), `stage`, `onboarding`
(`{"departments": [...], "aisles": [...]}`) and `context` (day/hour). It never
contains the user's history.
