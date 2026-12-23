"""The two frequency-based baselines from the proposal.

Every recommender follows the same tiny interface so every model,
including the hybrid, runs through the same evaluation code:

    model.fit(train_baskets)          # DataFrame: order_id, user_id, order_number, product_id, ...
    model.recommend(query, k) -> list[int]   # product_ids, best first; never items in query.prefix
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse


def top_k_stable(scores: np.ndarray, k: int) -> np.ndarray:
    """Column indices of the k largest values in every row, best first.

    Ties are broken by the LOWER column index, so the result is the same on
    every machine and every NumPy version (np.argpartition / np.argsort's
    default quicksort leave the order of equal values unspecified; see
    docs/testing/findings.md, D-01 and D-07).
    """
    n_rows, n_cols = scores.shape
    k = min(k, n_cols)
    if k <= 0:
        return np.zeros((n_rows, 0), dtype=np.int64)
    if k == n_cols:
        return np.argsort(-scores, axis=1, kind="stable")
    part = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    kth = np.take_along_axis(scores, part, axis=1).min(axis=1)   # the k-th largest value per row
    out = np.empty((n_rows, k), dtype=np.int64)
    for r in range(n_rows):
        row = scores[r]
        above = np.flatnonzero(row > kth[r])
        tied = np.flatnonzero(row == kth[r])[: k - len(above)]
        sel = np.concatenate([above, tied])
        out[r] = sel[np.lexsort((sel, -row[sel]))]              # weight descending, then index ascending
    return out


def ranked_counts(values: pd.Series) -> pd.Index:
    """Distinct values ordered by frequency (descending), ties by value (ascending): a fixed rule (D-01)."""
    vc = values.value_counts()
    order = np.lexsort((vc.index.to_numpy(), -vc.to_numpy()))
    return vc.index[order]


class Recommender:
    name = "base"

    def fit(self, train_baskets: pd.DataFrame) -> "Recommender":
        raise NotImplementedError

    def recommend(self, query, k: int) -> list[int]:
        raise NotImplementedError


class GlobalPopularity(Recommender):
    """G-TopFreq: most frequently purchased items among training users.

    source="all"         counts items over all training baskets
    source="first_order" counts items only in training users' FIRST orders
                         (a fairer baseline for the first_order protocol)
    """

    def __init__(self, source: str = "all", pool: int = 500):
        if source not in ("all", "first_order"):
            raise ValueError("source must be 'all' or 'first_order'")
        self.source = source
        self.pool = pool
        self.name = f"GlobalPop[{source}]"

    def fit(self, train_baskets):
        b = train_baskets if self.source == "all" else train_baskets[train_baskets["order_number"] == 1]
        self.ranking_ = ranked_counts(b["product_id"])[: self.pool].astype(int).tolist()
        return self

    def recommend(self, query, k):
        exclude = set(query.prefix)
        return [i for i in self.ranking_ if i not in exclude][:k]


class ItemCooccurrence(Recommender):
    """"Frequently bought together": score(j) = sum over basket items i of w(i, j).

    w = raw count ("count"), cosine ("cosine"), or "conditional" P(j | i) = count / f_i (D9);
    `pop_damping` b > 0 also divides by f_j ** b. Stage 0 falls back to popularity.
    Neighbour lists keep the top `n_neighbors` per item."""

    def __init__(self, weighting: str = "count", n_neighbors: int = 200, min_count: int = 5,
                 chunk: int = 1000, fallback: Recommender | None = None, pop_damping: float = 0.0):
        if weighting not in ("count", "cosine", "conditional"):
            raise ValueError("weighting must be 'count', 'cosine' or 'conditional'")
        if pop_damping and weighting != "conditional":
            raise ValueError("pop_damping only applies to weighting='conditional'")
        self.weighting = weighting
        self.pop_damping = pop_damping
        self.n_neighbors = n_neighbors
        self.min_count = min_count
        self.chunk = chunk
        self.fallback = fallback or GlobalPopularity("all")
        self.name = f"ItemCooc[{weighting}]" if not pop_damping else f"ItemCooc[{weighting},b={pop_damping:g}]"

    def fit(self, train_baskets):
        self.fallback.fit(train_baskets)
        b = train_baskets[["order_id", "product_id"]].drop_duplicates()
        counts = b["product_id"].value_counts()
        keep = counts[counts >= self.min_count].index.astype(int).to_numpy()
        b = b[b["product_id"].isin(keep)]
        if b.empty:                      # no item is frequent enough: every query falls back to popularity (D-04)
            self.items_ = np.zeros(0, dtype=int)
            self.index_ = {}
            self.neigh_idx_ = np.zeros((0, self.n_neighbors), dtype=np.int32)
            self.neigh_w_ = np.zeros((0, self.n_neighbors), dtype=np.float32)
            return self

        item_codes, items = pd.factorize(b["product_id"], sort=True)
        order_codes, _ = pd.factorize(b["order_id"])
        n_items = len(items)
        B = sparse.csr_matrix((np.ones(len(b), dtype=np.float32), (order_codes, item_codes)),
                              shape=(order_codes.max() + 1, n_items))
        Bc = B.tocsc()
        item_freq = np.asarray(B.sum(axis=0)).ravel()

        self.items_ = items.astype(int).to_numpy()
        self.index_ = {int(p): i for i, p in enumerate(self.items_)}
        self.neigh_idx_ = np.zeros((n_items, self.n_neighbors), dtype=np.int32)
        self.neigh_w_ = np.zeros((n_items, self.n_neighbors), dtype=np.float32)
        nn = min(self.n_neighbors, n_items - 1)

        for start in range(0, n_items, self.chunk):
            cols = np.arange(start, min(start + self.chunk, n_items))
            C = (Bc[:, cols].T @ B).toarray()           # (chunk, n_items) co-occurrence counts
            C[np.arange(len(cols)), cols] = 0            # no self-recommendation
            if self.weighting == "cosine":
                C = C / np.sqrt(np.outer(item_freq[cols], item_freq) + 1e-9)
            elif self.weighting == "conditional":
                C = C / (item_freq[cols, None].astype(np.float64) * item_freq.astype(np.float64) ** self.pop_damping)
            top = top_k_stable(C, nn)                      # deterministic tie-break (D-07)
            self.neigh_idx_[cols, :nn] = top
            self.neigh_w_[cols, :nn] = np.take_along_axis(C, top, axis=1)
        return self

    def scores(self, query) -> dict[int, float]:
        """Unnormalised co-occurrence scores for all neighbours of query.prefix.

        Uniform component interface: every component in the hybrid exposes
        `scores(query) -> {product_id: raw_score}` so StageAwareHybrid can
        combine any of them the same way (see hybrid.py).
        """
        s: dict[int, float] = {}
        for p in query.prefix:
            i = self.index_.get(int(p))
            if i is None:
                continue
            for j, w in zip(self.neigh_idx_[i], self.neigh_w_[i]):
                if w > 0:
                    pid = int(self.items_[j])
                    s[pid] = s.get(pid, 0.0) + float(w)
        return s

    def recommend(self, query, k):
        exclude = set(query.prefix)
        s = self.scores(query)
        ranked = [p for p, _ in sorted(s.items(), key=lambda x: -x[1]) if p not in exclude][:k]
        if len(ranked) < k:  # pad with popularity (also covers stage 0)
            seen = exclude | set(ranked)
            ranked += [p for p in self.fallback.recommend(query, k + len(seen)) if p not in seen][: k - len(ranked)]
        return ranked
