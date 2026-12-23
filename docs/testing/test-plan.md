# Forager — Test Plan

Project: *Evaluating Hybrid Recommendation Strategies for First-Session Users in Online Grocery Shopping: A Stage-wise Comparison* (FYP2)
Author: Rahmonov Fayzirahmon (SWE2309439) · Supervisor: Subashini Raghavan

This plan says what is tested, how, and what counts as a pass. The results are in
`test-report.md`, which `make_report.py` generates from an actual test run.

## 1. Scope

| In scope | Out of scope |
|---|---|
| Recommendation core (`src/grocery_rec`): data loading, user split, first-session protocol, metrics, evaluation loop, four components, stage-aware hybrid | Usability testing with real shoppers |
| Experiment scripts (`scripts/`): the scripts behind the main results and the model-file builder, end to end on synthetic data, with leakage guards | Real shoppers' behaviour (no user study; the project uses offline evaluation) |
| Demo backend (`app/`): service logic, REST API, model bundle | Load and concurrency testing beyond a single user |
| Demo web page (`app/static/`): driven in a real Chromium browser | Browsers other than Chromium; mobile layouts |
| Real-data checks on the full Instacart dataset and the real model bundle | `content_config_sweep.py` and `make_switch_figure.py` (not covered by automated tests) |

## 2. Requirements under test

**Functional**

| ID | Requirement |
|---|---|
| FR1 | Load the six Instacart files, merge prior + train baskets, drop orders with no products |
| FR2 | Split users 72 / 8 / 20 into train / validation / test with a fixed seed |
| FR3 | Build stage queries (basket prefix of 0–3 items) under both protocols, `first_order` and `masked_last` |
| FR4 | Label every remaining item repeat or explore |
| FR5 | Simulate onboarding answers (top 3 departments, top 5 aisles) from non-target orders, with optional noise |
| FR6 | Four components (popularity, onboarding prior, item co-occurrence, content similarity) that never recommend basket items |
| FR7 | Stage-aware hybrid that combines components by basket stage, with a popularity fallback |
| FR8 | Tune the weight schedule on validation users only |
| FR9 | Report Recall, NDCG, HR, repeat/explore recall and coverage per stage at K = 10 and 20 |
| FR10 | Significance test (hybrid vs best baseline) and onboarding-noise sensitivity study |
| FR11 | Demo onboarding: up to 3 departments and 5 aisles, or skip |
| FR12 | Product search and basket add/remove |
| FR13 | Recommendations refresh after every change and show stage, active weights and a reason per item |
| FR14 | Switch between the hybrid and the baselines |

**Non-functional**

| ID | Requirement | Pass criterion |
|---|---|---|
| NFR1 | No leakage between train, validation and test users, or from the target basket | Leakage tests pass on synthetic **and** real data |
| NFR2 | Reproducible: same inputs and seed give identical results | Re-runs give identical numbers |
| NFR3 | Responsive demo | 95th-percentile response time < 200 ms on the real bundle |
| NFR4 | Runs on an 8 GB RAM laptop | Peak memory of full-data loading < 6 GB; serving < 2 GB |
| NFR5 | The demo serves exactly the evaluated model | Demo rankings identical to the evaluated hybrid |
| NFR6 | Shared component interface (extensible) | Every model passes the same contract test |
| NFR7 | Automated tests with high coverage | ≥ 80 % line coverage; all tests pass |
| NFR8 | Plain-language explanations | Every reason is a readable sentence, no ids or code terms |
| NFR9 | Anonymised data only; stateless API | No user identifiers stored or returned; identical requests give identical answers |

## 3. Test levels

| Level | What | Where |
|---|---|---|
| Unit | Functions and classes in isolation, with hand-computed expected values | `test_core.py`, `test_hybrid.py`, `test_metrics_eval.py`, `test_data_protocol.py`, `test_models_contract.py` |
| Integration | Service + API + bundle together; the main experiment scripts and the model-file builder end to end on synthetic data with the Instacart schema | `test_app_api.py`, `test_service_extra.py`, `test_scripts_e2e.py` |
| UI (end to end) | A real browser clicks through onboarding, search, basket, model switching against the live server (Playwright + Chromium); one run on the real bundle saves screenshots | `test_ui_browser.py` (marker `ui`) |
| System | Full Instacart data (33.8 M order lines) and the real model bundle: split reproducibility, leakage, bundle provenance, response time, memory | `test_system_real_data.py` (marker `system`) |
| Test-suite quality | Mutation check: deliberate bugs planted one at a time (core, scripts, API, web page, and removal of each defect fix); each must make at least one test fail | `docs/testing/mutation_check.py` |

Every test carries a `@pytest.mark.req(...)` marker naming the requirement(s) it verifies,
so the traceability matrix in the report comes from the test run itself, not from hand-kept notes.

## 4. Techniques

- **Hand-computed oracles** for metrics, co-occurrence counts and onboarding scores.
- **Property checks** across every model and weight schedule: exactly *k* distinct items, never a basket item, only known products, deterministic output.
- **Independent recomputation** for leakage: onboarding answers and repeat labels are recomputed from the allowed history only and must match what the protocol produced.
- **Spies** on the real experiment scripts: record which users reach query building and model fitting.
- **Boundary values** for API limits (3 vs 4 departments, 5 vs 6 aisles, k = 0, 1, 50, 51).
- **Differential testing** for NFR5: the demo's ranking is compared with the evaluated model's ranking for the same queries.
- **Mutation analysis** to show the tests catch realistic bugs.
- **Browser automation** of the real page against the live server, including an HTML-injection check on product names and a simulated API outage.

## 5. Environment

- Final run: macOS laptop, Python 3.12. Earlier runs: Linux with Python 3.10 and 3.13.
- Browser tests: Playwright with Chromium (skipped automatically where Playwright is not installed).
- Synthetic data: `scripts/make_sample_data.py` (400 users, 300 products), generated fresh for each test session.
- Real data: Kaggle Instacart Market Basket Analysis, `data/raw/`; model bundle `app_data/model_bundle.pkl`.

## 6. Entry and exit criteria

**Entry:** the final code version; real data and bundle available for system tests.

**Exit (all must hold):**
1. Every test passes (unit, integration, system).
2. Line coverage of `src/grocery_rec` and `app` ≥ 80 % (NFR7).
3. Every requirement FR1–FR14 and NFR1–NFR9 has at least one passing test.
4. Every planted mutant is caught, or the survivor is explained.
5. Any defect found is fixed or recorded in the report with its impact on the results.

## 7. How to run

```bash
python -m pytest -m "not system" tests                       # unit + integration + browser (~50 s)
python -m pytest -m system tests                             # real data (~3 min, needs data/raw and app_data)
TRACE_OUT=test-results/traceability.csv python -m pytest tests   # everything, with traceability log
python docs/testing/mutation_check.py                        # mutation check (~12 min)
python docs/testing/make_report.py                           # writes docs/testing/test-report.md
```
