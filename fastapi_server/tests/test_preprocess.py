import math

from preprocess import get_token_frequency, token_rarity

PRODUCTS = [
    {"nameTokens": ["fresh", "onion", "onion"]},
    {"nameTokens": ["fresh", "tomato"]},
    {"nameTokens": ["fresh", "saffron"]},
    {"nameTokens": ["fresh", "tomato", "hybrid"]},
]


def test_document_frequency_counts_each_product_once():
    df, n_docs = get_token_frequency(PRODUCTS)
    assert n_docs == 4
    assert df["onion"] == 1  # repeated inside one product, counted once
    assert df["fresh"] == 4
    assert df["tomato"] == 2


def test_rare_tokens_outweigh_common_ones():
    df, n_docs = get_token_frequency(PRODUCTS)
    assert token_rarity("saffron", df, n_docs) > token_rarity("tomato", df, n_docs)
    assert token_rarity("tomato", df, n_docs) > token_rarity("fresh", df, n_docs)


def test_unknown_token_gets_the_highest_weight():
    df, n_docs = get_token_frequency(PRODUCTS)
    weights = {t: token_rarity(t, df, n_docs) for t in ["fresh", "tomato", "saffron"]}
    unseen = token_rarity("kokum", df, n_docs)
    assert unseen > max(weights.values())
    assert math.isclose(unseen, 1.0)


def test_weights_are_normalised_to_unit_range():
    df, n_docs = get_token_frequency(PRODUCTS)
    for token in ["fresh", "onion", "tomato", "saffron", "hybrid", "unseen"]:
        assert 0 < token_rarity(token, df, n_docs) <= 1


def test_matches_the_idf_formula():
    df, n_docs = get_token_frequency(PRODUCTS)
    expected = (math.log(5 / 3) + 1) / (math.log(5) + 1)
    assert math.isclose(token_rarity("tomato", df, n_docs), expected)


def test_empty_inputs_score_zero():
    assert token_rarity("x", {}, 0) == 0
