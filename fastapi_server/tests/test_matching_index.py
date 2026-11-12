"""Inverted token index for product matching (Task J)."""
import json
from pathlib import Path

import pytest

import chat

SNAPSHOT = json.loads(
    (Path(__file__).parent / "matching_snapshot_before_index.json").read_text()
)["top3"]

# Top-3 differences from the pre-index snapshot that were reviewed and
# accepted. Empty: the index changed none of the 10 snapshot queries.
APPROVED_DIFFERENCES: dict[str, list[str]] = {}


def row(pid, name, brand="Fresho", category="Fruits & Vegetables", sub="Fresh Vegetables"):
    return {
        "ProductID": pid, "ProductName": name, "Brand": brand, "Price": "10",
        "DiscountPrice": "10", "Image_Url": "", "Category": category,
        "SubCategory": sub, "Absolute_Url": "",
    }


@pytest.fixture
def mini_catalogue(monkeypatch):
    """Swap in a tiny indexed catalogue; restored after the test."""
    for name in ("_PRODUCTS_CACHE", "_TOKEN_FREQ", "_N_DOCS", "_NORMALIZED_NAMES",
                 "_NAME_INDEX", "_BRAND_INDEX", "_SORTED_NAME_TOKENS"):
        monkeypatch.setattr(chat, name, getattr(chat, name))
    rows = [
        row("1", "Strawberry Jam", brand="Kissan", category="Snacks & Branded Foods", sub="Spreads, Sauces, Ketchup"),
        row("2", "Strawberry - Fresh"),
        row("3", "Raw Mango"),
        row("4", "Rawa - Fine", brand="BB Royal", category="Foodgrains, Oil & Masala", sub="Atta, Flours & Sooji"),
        row("5", "Green Chillies"),
        row("6", "Tomato - Hybrid"),
    ]
    return chat.set_catalogue([chat.product_from_row(r) for r in rows])


def test_top3_matches_snapshot_from_before_the_index():
    products = chat.get_all_products()
    for query, before in SNAPSHOT.items():
        after = [p["id"] for p in chat.smart_ingredient_matching(query, products)[:3]]
        assert after == APPROVED_DIFFERENCES.get(query, before), query


def test_raw_does_not_match_strawberry(mini_catalogue):
    names = [p["productName"] for p in chat.smart_ingredient_matching("raw", mini_catalogue)]
    assert "Raw Mango" in names
    assert not any("Strawberry" in n for n in names)


def test_full_scan_would_have_matched_strawberry(mini_catalogue):
    # A list that is not the indexed catalogue takes the old full-scan path,
    # where 'raw' matched inside 'strawberry'. This is what the index removes.
    names = [p["productName"] for p in chat.smart_ingredient_matching("raw", list(mini_catalogue))]
    assert any("Strawberry" in n for n in names)


def test_candidates_share_a_token_or_prefix(mini_catalogue):
    entries = [("raw", ["raw"], "raw")]
    candidates = {mini_catalogue[i]["productName"] for i in chat.candidate_positions(entries)}
    assert candidates == {"Raw Mango", "Rawa - Fine"}  # 'rawa' starts with 'raw'


def test_prefix_lookup_finds_inflected_forms(mini_catalogue):
    assert "chillies" in chat._name_tokens_with_prefix("chilli")
    names = [p["productName"] for p in chat.smart_ingredient_matching("green chilli", mini_catalogue)]
    assert names[0] == "Green Chillies"


def test_brand_tokens_are_indexed(mini_catalogue):
    entries = [("kissan", ["kissan"], "kissan")]
    candidates = {mini_catalogue[i]["productName"] for i in chat.candidate_positions(entries)}
    assert candidates == {"Strawberry Jam"}


def test_index_agrees_with_product_tokens():
    products = chat.get_all_products()
    for token in ["onion", "salt", "masala", "organic"]:
        positions = chat._NAME_INDEX[token]
        assert positions == sorted(positions)
        assert all(token in products[i]["nameTokenSet"] for i in positions)
        assert len(positions) == sum(token in p["nameTokenSet"] for p in products)
