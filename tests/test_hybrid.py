import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import (ContentSimilarity, ItemCooccurrence, OnboardingPrior, Query,  # noqa: E402
                         StageAwareHybrid, default_weight_schedule)


def _tiny():
    # department 1: items 10 (very popular), 11 (less popular); department 2: item 12
    baskets = pd.DataFrame({
        "order_id": [1, 1, 2, 2, 2, 3, 4, 5],
        "user_id": [1, 1, 2, 2, 2, 3, 4, 5],
        "order_number": [1, 1, 1, 1, 1, 1, 1, 1],
        "product_id": [10, 11, 12, 11, 12, 10, 10, 12],
        "add_to_cart_order": [1, 2, 1, 2, 3, 1, 1, 1],
        "reordered": [0] * 8,
    })
    products = pd.DataFrame({
        "product_id": [10, 11, 12],
        "product_name": ["Organic Whole Milk", "Organic Skim Milk", "Frozen Pizza"],
        "aisle_id": [1, 1, 2],
        "department_id": [1, 1, 2],
    })
    return baskets, products


def test_onboarding_prior_ranks_by_stated_department():
    baskets, products = _tiny()
    model = OnboardingPrior(products, pool=10).fit(baskets)
    q = Query(user_id=99, order_id=99, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [1], "aisles": []})
    recs = model.recommend(q, 3)
    assert recs[0] == 10          # most popular item in department 1
    assert 12 not in recs[:2]     # department 2 item should rank behind department-1 items


def test_content_similarity_ranks_by_text_and_aisle():
    _, products = _tiny()
    model = ContentSimilarity(products, n_neighbors=2).fit(pd.DataFrame({"product_id": [], "order_id": []}))
    q = Query(user_id=99, order_id=99, stage=1, prefix=[10], truth={11}, truth_rep=set(), truth_expl={11})
    recs = model.recommend(q, 2)
    assert recs[0] == 11   # "Organic ... Milk" + same aisle as item 10, much closer than "Frozen Pizza"


def test_weight_schedule_shape():
    w0 = default_weight_schedule(0)
    w3 = default_weight_schedule(3)
    assert w0["onboarding"] > w3["onboarding"]   # onboarding weight decreases with stage
    assert w0["basket"] < w3["basket"]           # basket weight increases with stage


def test_hybrid_runs_and_excludes_prefix():
    baskets, products = _tiny()
    model = StageAwareHybrid(products, pool=10, cooc_kwargs={"min_count": 1}).fit(baskets)
    q = Query(user_id=99, order_id=99, stage=1, prefix=[10], truth={11}, truth_rep=set(), truth_expl={11},
              onboarding={"departments": [1], "aisles": []})
    recs = model.recommend(q, 3)
    assert 10 not in recs
    assert set(recs) <= {11, 12}


def test_hybrid_stage0_uses_onboarding_only_schedule():
    baskets, products = _tiny()
    model = StageAwareHybrid(products, weight_schedule=lambda s: {"onboarding": 1.0, "basket": 1.0, "content": 1.0},
                             pool=10, name="AllEqual", cooc_kwargs={"min_count": 1}).fit(baskets)
    q = Query(user_id=99, order_id=99, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [1], "aisles": []})
    assert model.recommend(q, 3)[0] == 10


def test_hybrid_reuses_prefitted_components():
    baskets, products = _tiny()
    onboarding = OnboardingPrior(products).fit(baskets)
    cooc = ItemCooccurrence(min_count=1).fit(baskets)
    content = ContentSimilarity(products).fit(baskets)
    model = StageAwareHybrid(components={"onboarding": onboarding, "basket": cooc, "content": content},
                             weight_schedule=lambda s: {"onboarding": 1.0}, name="Prefit")
    model.fit(baskets)  # should be a no-op for the three components, only (re)fits the fallback
    assert model._prefitted is True
    q = Query(user_id=99, order_id=99, stage=0, prefix=[], truth=set(), truth_rep=set(), truth_expl=set(),
              onboarding={"departments": [1], "aisles": []})
    assert model.recommend(q, 1) == [10]
