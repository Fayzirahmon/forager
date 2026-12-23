"""Unit tests for the offline metrics and the evaluation loop (FR9).

Every expected value is worked out by hand in the comment next to it, so a
reader can check the arithmetic without running anything.
"""
import math

import numpy as np
import pandas as pd
import pytest

from grocery_rec import Query, evaluate
from grocery_rec.metrics import catalog_coverage, hit_rate_at_k, ndcg_at_k, recall_at_k

pytestmark = pytest.mark.req("FR9")


# ------------------------------------------------------------------ recall / hit rate
def test_recall_counts_hits_in_top_k_only():
    recs = [10, 20, 30, 40]
    assert recall_at_k(recs, {20, 40, 99}, 2) == pytest.approx(1 / 3)   # only 20 is in the top 2
    assert recall_at_k(recs, {20, 40, 99}, 4) == pytest.approx(2 / 3)   # 20 and 40


def test_recall_with_fewer_recommendations_than_k():
    assert recall_at_k([1], {1, 2}, 10) == 0.5


def test_metrics_undefined_for_empty_truth():
    # a query with nothing left to predict must be skipped, not scored as 0
    assert recall_at_k([1, 2], set(), 10) is None
    assert ndcg_at_k([1, 2], set(), 10) is None
    assert hit_rate_at_k([1, 2], set(), 10) is None


def test_hit_rate_is_binary():
    assert hit_rate_at_k([5, 6, 7], {7}, 3) == 1.0
    assert hit_rate_at_k([5, 6, 7], {7}, 2) == 0.0
    assert hit_rate_at_k([5, 6, 7], {5, 6, 7}, 3) == 1.0    # several hits still count once


# ------------------------------------------------------------------ NDCG
def test_ndcg_perfect_and_worst_ranking():
    assert ndcg_at_k([1, 2, 3], {1, 2, 3}, 3) == pytest.approx(1.0)
    assert ndcg_at_k([7, 8, 9], {1, 2, 3}, 3) == 0.0


def test_ndcg_hand_computed_value():
    # hits at ranks 2 and 3: DCG = 1/log2(3) + 1/log2(4)
    # ideal with 2 relevant items: IDCG = 1/log2(2) + 1/log2(3)
    dcg = 1 / math.log2(3) + 1 / math.log2(4)
    idcg = 1 + 1 / math.log2(3)
    assert ndcg_at_k([9, 1, 2], {1, 2}, 3) == pytest.approx(dcg / idcg)


def test_ndcg_ideal_is_truncated_at_k():
    # 5 relevant items but k = 2: a perfect top-2 must still score 1.0
    assert ndcg_at_k([1, 2], {1, 2, 3, 4, 5}, 2) == pytest.approx(1.0)


def test_metrics_are_bounded():
    rng = np.random.default_rng(0)
    for _ in range(200):
        recs = rng.choice(50, size=20, replace=False).tolist()
        truth = set(rng.choice(50, size=int(rng.integers(1, 15)), replace=False).tolist())
        for k in (1, 5, 10, 20):
            for f in (recall_at_k, ndcg_at_k, hit_rate_at_k):
                assert 0.0 <= f(recs, truth, k) <= 1.0 + 1e-12


def test_recall_never_decreases_with_k():
    recs, truth = [3, 1, 4, 1, 5, 9, 2, 6], {9, 2, 7}
    values = [recall_at_k(recs, truth, k) for k in range(1, 9)]
    assert values == sorted(values)


# ------------------------------------------------------------------ coverage
def test_catalog_coverage():
    lists = [[1, 2, 3], [3, 4, 5]]
    assert catalog_coverage(lists, 10, 2) == pytest.approx(4 / 10)     # {1,2,3,4}
    assert catalog_coverage(lists, 10, 3) == pytest.approx(5 / 10)     # {1,2,3,4,5}
    assert catalog_coverage(lists, 0, 3) == 0.0                         # no division by zero


# ------------------------------------------------------------------ evaluation loop
class FixedModel:
    """Always returns the same ranking (minus prefix items) -- makes evaluate() checkable by hand."""
    name = "Fixed"

    def __init__(self, ranking):
        self.ranking = ranking

    def recommend(self, query, k):
        return [p for p in self.ranking if p not in query.prefix][:k]


def _q(uid, stage, prefix, truth, rep=frozenset()):
    truth = set(truth)
    return Query(user_id=uid, order_id=uid, stage=stage, prefix=list(prefix), truth=truth,
                 truth_rep=set(rep) & truth, truth_expl=truth - set(rep))


@pytest.fixture
def evaluated():
    queries = [
        _q(1, 0, [], {1, 2}, rep={1}),        # recs [1,2,3,..]: Recall@10 = 1.0
        _q(2, 0, [], {11, 12}),               # nothing relevant in the ranking: 0.0, no repeat items
        _q(1, 1, [1], {2, 30}, rep={30}),     # recs [2,3,..]: hits 2 only -> 0.5
    ]
    model = FixedModel(list(range(1, 25)))
    return evaluate(model, queries, ks=(10, 20), catalog_size=100)


def test_evaluate_per_query_rows(evaluated):
    per_q, _ = evaluated
    assert len(per_q) == 3
    assert per_q["Recall@10"].tolist() == pytest.approx([1.0, 0.0, 0.5])
    # repeat recall is undefined (NaN) when the query has no repeat items
    assert per_q["Recall_rep@10"].isna().tolist() == [False, True, False]


def test_evaluate_summary_by_stage_and_overall(evaluated):
    _, s = evaluated
    s = s.set_index("stage")
    assert s.loc[0, "Recall@10"] == pytest.approx(0.5)            # mean(1.0, 0.0)
    assert s.loc[1, "Recall@10"] == pytest.approx(0.5)
    assert s.loc["all", "Recall@10"] == pytest.approx(0.5)        # mean over all 3 queries
    assert s.loc[0, "n_queries"] == 2 and s.loc["all", "n_queries"] == 3
    # NaNs are skipped, not counted as zeros: repeat recall at stage 0 = mean(1.0) over the one valid query
    assert s.loc[0, "Recall_rep@10"] == pytest.approx(1.0)
    # repeat item 30 is not in the ranking: 0.0
    assert s.loc[1, "Recall_rep@10"] == pytest.approx(0.0)
    assert (s["model"] == "Fixed").all()


def test_evaluate_reports_both_cutoffs_and_coverage(evaluated):
    _, s = evaluated
    for k in (10, 20):
        for m in ("Recall", "NDCG", "HR", "Recall_rep", "Recall_expl", "Coverage"):
            assert f"{m}@{k}" in s.columns
    s = s.set_index("stage")
    assert s.loc[0, "Coverage@10"] == pytest.approx(10 / 100)     # same 10 items for both stage-0 queries
    assert s.loc["all", "Coverage@10"] == pytest.approx(11 / 100)  # stage 1 adds item 11


def test_hit_rate_equals_share_of_queries_with_a_hit(evaluated):
    _, s = evaluated
    assert s.set_index("stage").loc["all", "HR@10"] == pytest.approx(2 / 3)
