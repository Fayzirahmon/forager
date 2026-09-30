"""Offline metrics. All per-query values are averaged over queries (macro)."""
from __future__ import annotations

import math


def recall_at_k(recs, truth: set, k: int) -> float | None:
    if not truth:
        return None
    return len(set(recs[:k]) & truth) / len(truth)


def ndcg_at_k(recs, truth: set, k: int) -> float | None:
    if not truth:
        return None
    dcg = sum(1.0 / math.log2(i + 2) for i, item in enumerate(recs[:k]) if item in truth)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(truth), k)))
    return dcg / idcg


def hit_rate_at_k(recs, truth: set, k: int) -> float | None:
    if not truth:
        return None
    return 1.0 if set(recs[:k]) & truth else 0.0


def catalog_coverage(all_recs, catalog_size: int, k: int) -> float:
    """Share of the catalogue that appears in at least one top-k list."""
    seen = set()
    for r in all_recs:
        seen.update(r[:k])
    return len(seen) / catalog_size if catalog_size else 0.0
