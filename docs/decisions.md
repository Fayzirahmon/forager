# Method decision log

Each method decision, the reason for it, and its date. Section numbers (D1-D9) are referred to
from the code and the result files.

---

## D1. First-session protocol (two definitions)

| Protocol | Target basket | Repeat label |
|---|---|---|
| **`first_order`** (main) | the user's real order #1 | item the user buys again in later orders |
| **`masked_last`** (robustness check) | the user's last order, with all earlier history hidden | item already bought before (standard next-basket definition, Li et al., 2023) |

`first_order` is a real first session; `masked_last` makes the results comparable with the
next-basket literature. Both are implemented (`--protocol`) and agree on every tuning result.

## D2. Simulated onboarding answers

- Top 3 departments and top 5 aisles from the user's **non-target** orders (`first_order`: later
  orders; `masked_last`: earlier orders). The target basket is never used, so nothing leaks.
- Sensitivity study (`scripts/run_onboarding_sensitivity.py`): each stated answer is replaced by a
  random wrong one with probability p ∈ {0, 0.25, 0.5}. The v2 run corrupts departments and aisles.
- Result (v2, 27 Oct 2026): at p = 0.25 the stage-0 gain over best-sellers is lost and the hybrid
  falls below the tuned baseline (see D9). Limitation: real users may answer differently from what
  their purchase data implies.

## D3. User split

72% train / 8% validation / 20% test users, random, seed 42, saved to `results/split.csv`.
Rules:
- Models are fitted on training users' baskets only.
- All tuning is done on validation users.
- Settings are frozen before the test set is scored, and the final test run is done once.

## D4. Stages

At stage s the first s items of the target basket (by `add_to_cart_order`) are known and the
remaining items are predicted, for s ∈ {0, 1, 2, 3}. Baskets with ≤ s items are skipped at stage s.

## D5. Weight schedule and the content component

- **Round 1 (onboarding + co-occurrence).** Eight schedules were compared on validation. The winner
  in both protocols, `tuned_2way`, is a switch: onboarding alone at stage 0, co-occurrence alone
  from the first item.
- **Round 2 (adds content similarity).** `ContentSimilarity` ranks items by product-name TF-IDF,
  aisle and department similarity. Every schedule that gave it a non-zero weight scored lower than
  `tuned_2way`, and content alone (test Recall@10 0.0227) is far below best-sellers (0.0652).
- **Reason.** Content similarity finds substitutes (other brands of the same product), while a
  basket is built from complements (pasta and sauce), which co-occurrence captures
  (Ariannezhad et al., 2023). Content similarity is kept as a tested and rejected component.
- Relative to co-occurrence, `tuned_2way` is better on repeat items and worse on explore items.

## D6. Metrics and significance

- Recall@K and NDCG@K (main), HR@K, Recall_rep@K, Recall_expl@K, Coverage@K, for K ∈ {10, 20},
  macro-averaged over queries and reported per stage. Recall_rep and Recall_expl average only over
  queries that have at least one item of that type.
- Significance is tested on paired per-query results (same user and stage). The 6 Oct run used the
  Wilcoxon signed-rank test; the v2 run uses a paired randomisation test (see D9).

## D7. Data cleaning

- Every Instacart user already has at least 3 orders with products, so no user filter is needed.
- Products with fewer than 5 purchases in training baskets are left out of co-occurrence (`min_count`).

## D8. Validity checks

The design includes four checks:
- two protocols (D1);
- the onboarding-noise study (D2);
- tuning on validation, then testing once (D3);
- significance tests (D6, D9).

## D9. Round 3: tuned components, a fair baseline, onboarding boost (27 Oct 2026)

**Why.** Three settings had been set by hand:
- raw co-occurrence counts, used by both the baseline and the hybrid;
- the onboarding department weight;
- no onboarding signal after stage 0.

An untuned baseline can make a new model look better than it is (Shehzad & Jannach, 2023).

**Changes** (the defaults still reproduce the 6 Oct run):
- `ItemCooccurrence(weighting="conditional")`: w(i, j) = C_ij / f_i, the share of baskets with
  item i that also contain j, P(j | i). Used by the baseline too, so both are tuned equally.
- `OnboardingPrior(dept_weight=...)` tuned; aisle weight fixed at 0.6.
- `OnboardingBoost`: score(j) = basket(j) × (1 + gamma × (dept_share × [dept(j) stated] +
  [aisle(j) stated])). The basket proposes the candidates; the answers only re-weight them
  (a cascade hybrid, Burke, 2002).
- Significance: paired randomisation test (10,000 sign flips) with a 95% bootstrap interval.
  Wilcoxon is reported beside it, but it is unreliable for differences in means with large
  samples (Urbano et al., 2019).

**Tuning rule** (`scripts/tune_components.py`, all validation users):
- The rule was fixed before the run.
- Each setting is chosen by the highest Recall@10 on `first_order`, scored on the stages where
  that setting acts.
- A tie keeps the earlier grid entry.

Chosen settings: conditional weighting, department weight 0.2, boost gamma 4 with dept_share 0.1
(`TUNED_COMPONENTS` in `hybrid.py`).

**Test set, scored once** (15,000 users, `first_order`, Recall@10 all stages): best-sellers 0.0652,
tuned co-occurrence 0.0801, 6 Oct hybrid 0.0806, **v2 hybrid 0.0878**.
- v2 beats the tuned baseline at every stage in both protocols (+0.0076, 95% CI +0.0068 to +0.0085,
  p < 0.001).
- The gain is on repeat items (Recall_rep@10 0.1266 vs 0.1101); explore items fall (0.0312 vs 0.0365).
- Full tables: `results/<protocol>/hybrid_test_v2.md` and `significance_test_v2.md`.

**Demo.** The app serves the v2 models (`scripts/build_app_artifacts.py`), and the co-occurrence
baseline in the app is the plain conditional model. Popularity bias remains: staples such as
bananas lead many lists.
