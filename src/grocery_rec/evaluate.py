"""Run a recommender over a list of queries and aggregate metrics per stage."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .metrics import catalog_coverage, hit_rate_at_k, ndcg_at_k, recall_at_k


def evaluate(model, queries, ks=(10, 20), catalog_size: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (per_query DataFrame, summary DataFrame grouped by stage + 'all')."""
    kmax = max(ks)
    rows, recs_by_stage = [], {}
    t0 = time.time()
    for q in queries:
        recs = model.recommend(q, kmax)
        recs_by_stage.setdefault(q.stage, []).append(recs)
        row = {"user_id": q.user_id, "stage": q.stage, "n_truth": len(q.truth),
               "n_rep": len(q.truth_rep), "n_expl": len(q.truth_expl)}
        for k in ks:
            row[f"Recall@{k}"] = recall_at_k(recs, q.truth, k)
            row[f"NDCG@{k}"] = ndcg_at_k(recs, q.truth, k)
            row[f"HR@{k}"] = hit_rate_at_k(recs, q.truth, k)
            row[f"Recall_rep@{k}"] = recall_at_k(recs, q.truth_rep, k)    # None if no repeat items
            row[f"Recall_expl@{k}"] = recall_at_k(recs, q.truth_expl, k)  # None if no explore items
        rows.append(row)
    per_q = pd.DataFrame(rows)
    metric_cols = [c for c in per_q.columns if "@" in c]
    per_q[metric_cols] = per_q[metric_cols].astype(float)  # None -> NaN, skipped by mean()

    summary = per_q.groupby("stage")[metric_cols].mean()
    summary.loc["all"] = per_q[metric_cols].mean()
    summary.insert(0, "n_queries", per_q.groupby("stage").size().reindex(summary.index[:-1]).tolist() + [len(per_q)])
    if catalog_size:
        for k in ks:
            cov = {s: catalog_coverage(r, catalog_size, k) for s, r in recs_by_stage.items()}
            cov["all"] = catalog_coverage([x for r in recs_by_stage.values() for x in r], catalog_size, k)
            summary[f"Coverage@{k}"] = pd.Series(cov)
    summary.insert(0, "model", getattr(model, "name", type(model).__name__))
    summary.attrs["seconds"] = round(time.time() - t0, 1)
    return per_q, summary.reset_index().rename(columns={"index": "stage"})
