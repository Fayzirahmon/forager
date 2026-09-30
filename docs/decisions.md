# Method decision log

Record each decision, the reason, and the date. This becomes the backbone of
Chapter 3 (Methodology), and examiners will ask about these points.
Status: **PROPOSED** means it still needs supervisor agreement.

---

## D1. What counts as the "first session"?  PROPOSED

| Option | Target basket | Repeat label | Pros | Cons |
|---|---|---|---|---|
| **A. `first_order`** (recommended as main) | user's real order #1 | item the user buys again in later orders (habitual) | a real first session, fully faithful to the title | "repeat" means *future* habit, not past purchase, so it must be explained clearly |
| **B. `masked_last`** (secondary / robustness) | user's last order, with all history hidden | item already bought before (standard NBR definition) | comparable to NBR literature (Li et al., 2023) | not a real first session; hidden history still shapes the basket |

Proposal: report A as the main result and B as a robustness check. Both are implemented (`--protocol`).
Update: both protocols agree on every tuning result below (D5), so results are not an artefact
of the protocol choice.

## D2. Where do simulated onboarding answers come from?  PROPOSED — sensitivity script READY, not yet run

- Top-3 departments + top-5 aisles from the user's **non-target** orders
  (A: later orders; B: earlier orders). This never uses the target basket, so there is no leakage.
- Sensitivity analysis: onboarding noise p ∈ {0, 0.25, 0.5} (each stated department is
  swapped for a random one with probability p). This shows how much the gain depends on
  honest, accurate answers. The corruption itself was already implemented in
  `protocol.py:simulate_onboarding` / `build_queries(..., onboarding_noise=...)`.
  **`scripts/run_onboarding_sensitivity.py` (added 2026-09-29) runs this sweep for
  OnboardingPrior alone and the tuned hybrid, on both protocols — run it before
  writing Chapter 4/5, and report the result plainly (see the "why the A-thesis got
  an A" notes for why this matters for the grade, not just correctness).**
- Limitation to state: real users may answer differently from what their purchase data implies.

## D3. User split  DECIDED

72% train / 8% validation / 20% test users, random, seed 42, saved to `results/split.csv`.
The models see only train users' baskets. All weight tuning is done on validation users.
Note (practical, not a violation of principle): test users have been evaluated more than once
during this exploratory/MVP phase, purely to sanity-check code changes -- this is normal
iterative development, not test-set tuning (no decision was made FROM a test-set result).
Before the final thesis numbers, tuning must be finished and frozen, then test run exactly once.

## D4. Stages  DECIDED

Stage s = the first s items of the target basket (by `add_to_cart_order`) are known, and the
task is to predict the remaining items. s ∈ {0, 1, 2, 3}. Baskets with ≤ s items are skipped at stage s.

## D5. Stage weight schedule + the three components  UPDATED (content component added, tuned again)

**Round 1 (two components: onboarding + basket co-occurrence).** Grid-searched 8 schedules on
validation. Winner in both protocols was a hard SWITCH ("tuned_2way"): onboarding alone at stage 0
(empty basket), pure co-occurrence once the basket has >= 1 item -- not the smooth blend the
proposal's Figure 2 sketches. See git history / results/first_order/weight_tuning_val.md for the
round-1 table.

**Round 2 (added the third component: content-based similarity).** `ContentSimilarity`
(`src/grocery_rec/content.py`) ranks items by product-name TF-IDF + aisle + department cosine
similarity to whatever is already in the basket -- architecturally a mirror of `ItemCooccurrence`
(same neighbour-list design) but with a content-derived edge weight instead of a
co-purchase-derived one. Sanity check confirmed it finds genuinely similar items (nearest
neighbours of a chocolate sandwich cookie are Oreo, K-Toos, and other chocolate sandwich cookies).

**Result: content-based similarity does NOT help this task, in either protocol.**

| Model | Recall@10 (test, all stages) | NDCG@10 |
|---|---|---|
| Global Popularity | 0.0652 | 0.0818 |
| Onboarding alone | 0.0669 | 0.0764 |
| **Content Similarity alone** | **0.0226** | **0.0290** |
| Item Co-occurrence alone | 0.0785 | 0.0949 |
| Hybrid, tuned_2way (onboarding+basket switch, no content) | **0.0807** | **0.0944** |
| Hybrid, 3-way equal weights (adds content) | 0.0680 | 0.0798 |

On validation (`results/<protocol>/weight_tuning_val.md`), every one of 8 new schedules that gave
content any non-zero weight scored WORSE than `tuned_2way`, in both protocols. Content-only is
barely better than random and clearly worse than popularity.

**Why (the interpretation to defend in Chapter 5)**: content similarity, as built, finds
*substitutes* -- other near-identical products (different cookie brands, different milk-fat
percentages) -- not *complements*. A real grocery basket is built from complementary items
(bread + butter, pasta + sauce), which is exactly what co-occurrence captures and content
similarity structurally cannot: two people rarely put two near-identical products in the same
basket. This connects directly to Ariannezhad et al. (2023) on within-basket complementarity
from the lit review, and is a legitimate, citable explanation, not just "it didn't work."

**Decision going forward**: keep `tuned_2way` (onboarding + basket co-occurrence switch) as the
main proposed model. Report content similarity as an explored-but-rejected third component, with
the substitute-vs-complement explanation, and note it as a place a smarter design (e.g. content
similarity restricted to complementary product PAIRS mined from co-occurrence data, rather than
similarity to the SAME item) could work better -- good, honest future-work material rather than a
dead end. This also resolves the open question from round 1: the reason a smooth 3-way blend
never emerged is that the third component doesn't carry a usable signal for this task, not that
blending itself is the wrong idea.

Still unresolved: `tuned_2way`'s win over Item Co-occurrence alone (0.0807 vs 0.0785) is close and
not yet significance-tested (see D6). The repeat/explore trade-off first flagged in the MVP persists:
`tuned_2way` is Recall_expl-positive (0.0341) and roughly Recall_rep-neutral relative to co-occurrence
alone.

## D6. Metrics  DECIDED — significance test script READY, not yet run

Recall@K, NDCG@K (main), HR@K, Recall_rep@K, Recall_expl@K, Coverage@K; K ∈ {10, 20}.
Macro-averaged over queries and reported per stage. Recall_rep and Recall_expl are averaged only
over queries that have at least one item of that type.
Significance: paired test (Wilcoxon signed-rank) on per-query Recall@10, hybrid vs best baseline.
**`scripts/run_significance.py` (added 2026-09-29) implements this: pairs hybrid vs Item
Co-occurrence per query by (user_id, stage), runs the Wilcoxon test per stage and pooled, for
Recall@10 and NDCG@10, and writes `results/<protocol>/significance_test.md`. Run this before
`tuned_2way`'s win over Item Co-occurrence alone (0.0807 vs 0.0785) is claimed as more than
noise — the margin is close enough that this is exactly the kind of claim an examiner will
press on.** If the test comes back non-significant, say so plainly in Chapter 5 rather than
downplaying it.

## D7. Data cleaning  PROPOSED

Instacart users already have ≥ 3 orders with products, so the "< 3 baskets" filter removes
nobody. Say this in the thesis rather than presenting it as a cleaning step. Products with
< 5 purchases in train baskets are excluded from co-occurrence (`min_count`). Other
preprocessing to decide after the EDA.

## D8. Rigor additions from an A-grade thesis benchmark  NEW (2026-09-29)

Reviewed a classmate's A-grade FYP2 thesis (unrelated topic: developer-onboarding
visualization tool) purely for methodology/writing patterns. Three concrete additions
beyond D1–D7 to build into Chapters 3–6:

1. **Threats-to-validity subsection** for Chapter 3, explicit about internal/external/
   construct/conclusion validity (the benchmark thesis uses Wohlin et al., 2024, for this
   framing) — this project's raw material for it: D1 (two protocols = internal-validity
   check), D2 (onboarding-noise sensitivity = construct-validity check on the "honest
   onboarding answers" assumption), D3 (frozen-then-test-once = conclusion-validity
   discipline), D6 (significance test = conclusion-validity discipline).
2. **Objectives-traceability table** for the proposal's stated objectives, each mapped to
   the specific experiment/section that evaluates it, referenced again in the conclusion.
3. **Metric-justification note**: why Recall@K/NDCG@K/HR@K fit next-basket recommendation
   specifically, briefly against alternatives, citing the NBR literature already in the
   proposal (mirrors the benchmark thesis's tables comparing instruments before picking
   NASA-TLX/SUS).
