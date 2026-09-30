# Forager

**A stage-aware hybrid recommender for first-session online grocery shoppers** (FYP2, XMUM).
A new shopper has no purchase history, so, like a forager in unfamiliar ground, the system
starts from what it can gather: onboarding answers first, then the growing basket.

Code for *A Hybrid Recommendation Framework for First-Session Users in Online
Grocery Shopping*. Rahmonov Fayzirahmon, XMUM, supervised by Dr. Subashini Raghavan.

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
| Significance test (D6), onboarding-noise sensitivity (D2) | scripts ready, not yet run |

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate           # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q tests        # should print "32 passed"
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
use the same users. Drop `--max-test-users` for the final thesis numbers. The full data
needs about 4-6 GB of RAM.

## Demo app (onboarding + real-time recommendations)

The proposal's "onboarding questions answered by the user and a real-time
recommendation module". Three layers:

| Layer | Files | What it does |
|---|---|---|
| Data | `scripts/build_app_artifacts.py`, `app/artifacts.py` | Fits the models once on TRAIN users (fixed split) and saves `app_data/model_bundle.pkl` |
| Backend | `app/service.py`, `app/api.py` | FastAPI service wrapping `grocery_rec`; adds a reason per recommendation |
| Frontend | `app/static/` | Onboarding screen, then a shop with search, basket and live recommendations |

```bash
# 1. data: train once (full data: a few minutes, 4-6 GB RAM)
python scripts/build_app_artifacts.py --data-dir data/raw

# 2. backend + frontend
uvicorn app.api:create_app --factory --reload
# open http://127.0.0.1:8000        API docs: http://127.0.0.1:8000/docs
```

What to show in the demo: pick departments/aisles, and at **stage 0** the
recommendations come from your onboarding answers. Add one item and the stage
badge and weight bar switch to basket co-occurrence (`tuned_2way`, D5). The
Model menu swaps in the baselines (co-occurrence, onboarding only, popularity)
for a side-by-side comparison. The API ranking is tested to be identical to
the `StageAwareHybrid` evaluated in the thesis (`tests/test_app_api.py`).

API: `GET /api/meta`, `GET /api/products/search?q=&department_id=`,
`GET /api/products/{id}`, `POST /api/recommend`
`{"onboarding": {"departments": [16, 4], "aisles": [84]}, "cart": [24852], "k": 10, "model": "hybrid"}`.

## Layout

```
src/grocery_rec/
  data.py        load + merge Instacart files
  protocol.py    user split, stage-wise queries, repeat/explore labels, onboarding simulation
  metrics.py     Recall / NDCG / HR / coverage
  baselines.py   GlobalPopularity, ItemCooccurrence  (+ the Recommender interface)
  evaluate.py    runs any Recommender over queries, summarises per stage
  onboarding.py, content.py, hybrid.py   the three components + stage-aware hybrid
app/             demo app: artifacts.py (data), service.py + api.py (backend), static/ (frontend)
scripts/         data, experiments (run_*.py, tune_weights.py) and build_app_artifacts.py
tests/           unit tests (pytest), incl. test_app_api.py for the app
docs/            decisions.md (method decision log), plan.md (semester plan)
```

## Adding the hybrid model later

Any class with `fit(train_baskets)` and `recommend(query, k)` works with `evaluate()`.
A `query` provides `prefix` (items in the cart so far), `stage`, `onboarding`
(`{"departments": [...], "aisles": [...]}`) and `context` (day/hour). It never
contains the user's history.
