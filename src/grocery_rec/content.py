"""Content-based similarity recommender (component 3): product metadata instead of purchases.

Each product is a weighted, L2-normalised vector of name TF-IDF, aisle and department, so a
dot product is cosine similarity. Like ItemCooccurrence it needs a basket item and falls back
to popularity at stage 0, but its neighbours need not have been bought together."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .baselines import GlobalPopularity, Recommender, top_k_stable


class ContentSimilarity(Recommender):
    def __init__(self, products: pd.DataFrame, text_weight: float = 1.0, aisle_weight: float = 0.5,
                department_weight: float = 0.2, n_neighbors: int = 200, max_features: int = 4000,
                chunk: int = 1000, fallback: Recommender | None = None):
        self.products = products
        self.text_weight = text_weight
        self.aisle_weight = aisle_weight
        self.department_weight = department_weight
        self.n_neighbors = n_neighbors
        self.max_features = max_features
        self.chunk = chunk
        self.fallback = fallback or GlobalPopularity("all")
        self.name = "ContentSimilarity"

    def _features(self) -> sparse.csr_matrix:
        p = self.products
        names = p["product_name"].fillna("").str.replace("-", " ", regex=False)
        tfidf = TfidfVectorizer(max_features=self.max_features, stop_words="english", token_pattern=r"(?u)\b\w\w+\b")
        text = tfidf.fit_transform(names) * self.text_weight

        aisle_codes = p["aisle_id"].astype("category").cat.codes.to_numpy()
        aisle_oh = sparse.csr_matrix((np.full(len(p), self.aisle_weight), (np.arange(len(p)), aisle_codes)),
                                     shape=(len(p), aisle_codes.max() + 1))
        dept_codes = p["department_id"].astype("category").cat.codes.to_numpy()
        dept_oh = sparse.csr_matrix((np.full(len(p), self.department_weight), (np.arange(len(p)), dept_codes)),
                                    shape=(len(p), dept_codes.max() + 1))

        feats = sparse.hstack([text, aisle_oh, dept_oh]).tocsr().astype(np.float32)
        return normalize(feats)  # row-normalise so dot product = cosine similarity

    def fit(self, train_baskets: pd.DataFrame) -> "ContentSimilarity":
        self.fallback.fit(train_baskets)
        feats = self._features()
        n_items = feats.shape[0]
        self.items_ = self.products["product_id"].astype(int).to_numpy()
        self.index_ = {int(p): i for i, p in enumerate(self.items_)}

        nn = min(self.n_neighbors, n_items - 1)
        self.neigh_idx_ = np.zeros((n_items, nn), dtype=np.int32)
        self.neigh_w_ = np.zeros((n_items, nn), dtype=np.float32)
        for start in range(0, n_items, self.chunk):
            cols = np.arange(start, min(start + self.chunk, n_items))
            sim = (feats[cols] @ feats.T).toarray()          # (chunk, n_items) cosine similarities
            sim[np.arange(len(cols)), cols] = 0                # no self-recommendation
            top = top_k_stable(sim, nn)                    # deterministic tie-break (D-07)
            self.neigh_idx_[cols] = top
            self.neigh_w_[cols] = np.take_along_axis(sim, top, axis=1)
        return self

    def scores(self, query) -> dict[int, float]:
        """Uniform component interface: see ItemCooccurrence.scores docstring."""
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
