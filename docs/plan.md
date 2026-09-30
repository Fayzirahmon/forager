# FYP2 semester plan (28 Sep – 31 Dec 2026)

Revised after benchmarking against an A-grade FYP2 thesis (see decisions.md D8) —
additions marked **[rigor]** close the gaps that comparison surfaced. Two of them
(D6, D2) already have code written today: `scripts/run_significance.py` and
`scripts/run_onboarding_sensitivity.py`.

| Week | Dates | Code | Thesis writing |
|---|---|---|---|
| 1 | 28 Sep – 4 Oct | Install, download data, run EDA + baselines on a subsample | Ch1 Introduction (expand proposal) |
| 2 | 5 – 11 Oct | Supervisor sign-off on D1/D2/D5; full-data baseline run | Ch2 Literature review (expand + 3–5 new papers) |
| 3 | 12 – 18 Oct | Onboarding component (department/aisle priors) | Ch3 Methodology: data, split, protocol |
| 4 | 19 – 25 Oct | Content component (aisle/dept + product-name TF-IDF similarity) | Ch3: components |
| 5 | 26 Oct – 1 Nov | Basket component (reuse co-occurrence, add session context) | Ch3: components |
| 6 | 2 – 8 Nov | Stage-aware hybrid: score normalisation + per-stage weights | Ch3: hybrid design (Figure 2) |
| 7 | 9 – 15 Nov | Tune weights on validation users; fixed-weight ablation | – |
| **7.5** | **~16 Nov** | **[rigor] Run `run_significance.py` (D6) and `run_onboarding_sensitivity.py` (D2) on both protocols. Their output decides whether "the hybrid wins" is a claim or a hedge — do this before writing any results.** | **[rigor] Draft a metrics-justification note: why Recall@K/NDCG@K/HR@K fit next-basket recommendation, briefly compared to alternatives (MAP, F1@K), citing the NBR literature already in the proposal** |
| 8 | 16 – 22 Nov | Final test-set runs (frozen weights, single test pass per D3) | Ch4 Results (tables + charts) |
| 9 | 23 – 29 Nov | Minimal onboarding demo UI (e.g. Streamlit) + unit tests | Ch4 Results; **[rigor] Threats-to-Validity subsection** in Ch3 (internal: leakage in simulated onboarding, D2 result feeds here; external: single-retailer/Instacart-only data; construct: protocol A vs B as a robustness check for the "first session" construct, D1; conclusion: N and significance testing, D6 result feeds here) |
| 10 | 30 Nov – 6 Dec | Buffer / fixes | Ch5 Discussion, limitations; **[rigor] connect every result back to the proposal's theoretical framing (repeat/explore, cold-start), not just D5's content-similarity finding** |
| 11 | 7 – 13 Dec | Freeze code, README, reproducibility check | Ch6 Conclusion, abstract; **[rigor] objectives-traceability table** (proposal objective → experiment/section that evaluates it → result), and close the conclusion by revisiting each objective 1:1 |
| 12–13 | 14 – 27 Dec | – | Full draft to supervisor, revise |
| 14 | 28 – 31 Dec | – | Final submission |

Check these dates against the official FYP2 deadlines and adjust.

## Rigor checklist (from the A-thesis benchmark)

Tick these off before the final draft — each is a specific, cheap thing that
separated the A-grade thesis from an ordinary one, not extra scope:

- [ ] **One thread.** Every chapter visibly serves the same 2–3 named gaps/claims
  from the proposal. No chapter introduces new framing that wasn't set up in Ch1/2.
- [ ] **Named methodology.** Ch3 opens by explicitly framing the project's process
  (build → tune → evaluate → freeze → test-once) as a recognizable research
  methodology, not just "here's what I did."
- [ ] **Traceability table.** Proposal objective → which experiment/section
  evaluates it → result.
- [ ] **Metric justification.** A short paragraph/table on why Recall@K, NDCG@K,
  HR@K fit this task, referencing alternatives considered and rejected.
- [ ] **Threats to validity.** Explicit internal/external/construct/conclusion
  validity subsection with named threats and how the design mitigates each
  (raw material: D1's two protocols, D2's noise study, D3's frozen-split-then-
  test-once rule, D6's significance test).
- [ ] **D6 run and reported honestly** — state the hybrid's win as significant
  only if the test says so; if not, say so plainly rather than implying it anyway.
- [ ] **D2 run and reported** — state how much of the reported gain survives
  imperfect (noisy) onboarding answers.
- [ ] **Comparison table.** Position the stage-aware hybrid against prior NBR/
  cold-start approaches from the lit review on a small set of axes (uses onboarding
  info? complementarity-aware? evaluated on real e-commerce data? handles the
  empty-basket/stage-0 case?).
- [ ] **Theory-grounded discussion.** Every Chapter 5 result explicitly reconnected
  to the proposal's theoretical framing, not left as a bare number.
- [ ] **Honest limitations.** State plainly, without hedge-softening: only two
  protocols (not a true holdout of real future onboarding answers), Instacart-only
  (single retailer, US grocery), and whatever D6/D2 turn out to show.

## This week's checklist

- [ ] Email Dr. Subashini for a meeting; bring `docs/decisions.md` (D1, D2, D5)
- [ ] Create a GitHub repo (private) and push this folder
- [ ] `pip install -r requirements.txt`, then `python -m pytest -q tests`
- [ ] Download Instacart into `data/raw/`
- [ ] `python scripts/run_eda.py` and read `results/eda/eda_summary.md`
- [ ] `python scripts/run_baselines.py --protocol first_order --max-test-users 5000`
- [ ] Start Chapter 1 from the proposal introduction and problem statement
