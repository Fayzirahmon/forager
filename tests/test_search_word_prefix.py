"""Search regressions specific to the independent frontend rebuild."""
from test_app_api import bundle
from app.service import RecommenderService


def test_oat_does_not_match_goat(bundle):
    service = RecommenderService(bundle)
    service.catalog = service.catalog.copy()
    service.catalog.loc[service.catalog.product_id == 1, "name_lower"] = "goat milk"
    ids = [p["product_id"] for p in service.search("oat milk")]
    assert ids == [8]


def test_word_prefix_and_literal_punctuation(bundle):
    service = RecommenderService(bundle)
    assert [p["product_id"] for p in service.search("but")] == [2]
    assert service.search("utter") == []
    assert service.search("[milk]") == []
