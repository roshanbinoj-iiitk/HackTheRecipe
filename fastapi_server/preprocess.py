import math
import re
from collections import Counter
from difflib import get_close_matches


_TOKENIZER_RE = re.compile(r"[^\w\s]")


def simple_tokenize(text):
    text = _TOKENIZER_RE.sub(' ', text.lower())
    return [word for word in text.split() if len(word) > 2]


def normalize_text(text):
    return " ".join(simple_tokenize(text))


def build_synonym_lookup(synonyms):
    variant_to_key = {}
    for key, variants in synonyms.items():
        variant_to_key[key] = key
        for variant in variants:
            variant_to_key[variant.strip().lower()] = key
    return variant_to_key


def resolve_ingredient_key(norm_ingredient, synonyms, cutoff=0.84):
    variant_to_key = build_synonym_lookup(synonyms)
    return resolve_ingredient_key_from_lookup(
        norm_ingredient,
        variant_to_key,
        list(synonyms.keys()),
        cutoff=cutoff,
    )


def resolve_ingredient_key_from_lookup(norm_ingredient, variant_to_key, synonym_keys, cutoff=0.84):
    if norm_ingredient in variant_to_key:
        return variant_to_key[norm_ingredient]
    close = get_close_matches(norm_ingredient, synonym_keys, n=1, cutoff=cutoff)
    if close:
        return close[0]
    return norm_ingredient


def get_token_frequency(products, token_key="nameTokens"):
    """Document frequency of each token (how many products contain it)
    and the number of products N."""
    df = Counter()
    for product in products:
        df.update(set(product.get(token_key, [])))
    return df, len(products)


def token_rarity(token, df, n_docs):
    """Smoothed IDF, log((N+1)/(df+1)) + 1, divided by its maximum
    (log(N+1) + 1) so it stays in (0, 1] and the existing score weights
    still apply. Rare tokens score higher; a token never seen in the
    catalogue gets the highest weight."""
    if not df or not n_docs:
        return 0
    idf = math.log((n_docs + 1) / (df.get(token, 0) + 1)) + 1
    return idf / (math.log(n_docs + 1) + 1)
