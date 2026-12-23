### 6.1 Defects (all fixed on 6 October 2026)

Each defect was first written as a strict expected-failure test. After the fix, that test passes and
stays in the suite as a regression test. All experiments were then re-run from the fixed code.

| ID | Severity | Requirement | Defect found | Fix | Regression test |
|---|---|---|---|---|---|
| D-01 | Medium | NFR2 | **Results not exactly reproducible across machines.** Items with equal counts were ordered by row order and library internals, which moved onboarding-based results by up to 0.0003 Recall@10 on a second machine. | Equal counts are ordered by id (`ranked_counts` in `baselines.py`; stable sort in `onboarding.py` and `protocol.py`). | `test_fixed_defects.py::test_popularity_ranking_does_not_depend_on_row_order`, `…onboarding_prior…`, `test_ranked_counts_breaks_ties_by_id`; `test_data_protocol.py::test_onboarding_answers_do_not_depend_on_row_order` |
| D-07 | Medium | NFR5 | **The demo's model file was not exactly the evaluated model.** Neighbours with equal weights followed NumPy's unspecified partition order; 19 % of stage-1 top-10 lists differed from a fresh fit. | `top_k_stable` (weight descending, then item index ascending); bundle rebuilt. | `test_top_k_selection_matches_a_full_stable_sort`, `test_tied_neighbours_are_listed_in_item_order`; `test_system_real_data.py::test_real_bundle_ranks_like_a_fresh_fit_of_the_evaluated_model` |
| D-02 | Medium | NFR2 | `results/masked_last/hybrid_test.csv` came from an older version of the code. | Every results table was regenerated from the fixed code. | (results regenerated) |
| D-03 | Low | FR11 | The API accepted repeated onboarding answers (e.g. `[1, 2, 1]`) and counted them twice. | `_validate` rejects duplicates with HTTP 422. | `test_fixed_defects.py::test_duplicate_onboarding_answers_are_rejected` |
| D-04 | Low | FR6 | `ItemCooccurrence.fit` crashed when no product reached `min_count`. | Returns an empty neighbour table; the popularity fallback takes over. | `test_fixed_defects.py::test_cooccurrence_with_no_frequent_items_falls_back_to_popularity` |
| D-05 | Low | FR13, NFR8 | After Skip, the page credited the onboarding answers although every item came from popularity. | `active_weights` credits only signals that score something for this shopper. | `test_service_extra.py::test_weight_bar_matches_the_reasons_when_onboarding_is_skipped`, `test_ui_browser.py::test_skipped_onboarding_is_described_honestly` |
| D-06 | Low | FR5 | In the noise simulation, a replaced department could be drawn again, so the real noise rate was slightly below *p*. | A replacement is never one of the user's true answers. | `test_data_protocol.py::test_noise_one_removes_every_original_department` |

**Effect on the results.** The fixes changed no conclusion: hybrid Recall@10 stayed at 0.0806
(`first_order`) and 0.0802 (`masked_last`), and validation tuning picked `tuned_2way` again.
A cross-version check (pandas 2.3.3 / NumPy 2.2.6 against pandas 3.0.5 / NumPy 2.5.3,
`docs/testing/cross_version_check.py`) found identical popularity lists, onboarding lists,
neighbours and weights.

### 6.2 Observations

- **Memory (NFR4).** A full experiment run peaks at about 3.4–3.9 GB; the demo needs about 250 MB.
  This fits an 8 GB laptop but not a 4 GB machine.
- **The tuned hybrid is a stage switch (FR7).** `test_tuned_hybrid_is_a_stage_switch` confirms that
  `tuned_2way` returns the onboarding prior's list at stage 0 and item co-occurrence's list from stage 1.
- **Results.** The 6 Oct results were superseded by the round-3 (v2) models on 27 Oct 2026; see
  `docs/decisions.md` D9 and `results/<protocol>/*_v2.md`.
