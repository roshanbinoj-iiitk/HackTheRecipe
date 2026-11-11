"""POST /api/chat: structured LLM output and the validated Redis cache.

Gemini is replaced by a fake chain and Redis by fakeredis, so these tests
never touch the network.
"""
import fakeredis
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import chat
import main

client = TestClient(main.app)


class FakeChain:
    """Stands in for `prompt | llm.with_structured_output(IngredientResult)`."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def invoke(self, inputs):
        self.calls.append(inputs)
        response = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(response, BaseException):
            raise response
        return response


def food(*ingredients):
    return chat.IngredientResult(kind="food", ingredients=list(ingredients))


NON_FOOD = chat.IngredientResult(kind="non_food", ingredients=[])


@pytest.fixture
def redis_client(monkeypatch):
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(chat, "_REDIS_CLIENT", fake)
    return fake


@pytest.fixture
def use_chain(monkeypatch):
    def install(chain):
        monkeypatch.setattr(chat, "get_ingredient_chain", lambda api_key: chain)
        return chain
    return install


def post(message):
    return client.post("/api/chat", json={"message": message})


def test_food_ingredients_are_cleaned(redis_client, use_chain):
    use_chain(FakeChain(food(" Onion ", "salt", "onion", "water", "")))
    res = post("onion salad")
    assert res.status_code == 200
    body = res.json()
    assert [i["ingredient"] for i in body["ingredients"]] == ["onion", "salt"]
    assert all(i["matches"] for i in body["ingredients"])
    assert {"id", "productName", "discountPrice"} <= set(body["ingredients"][0]["matches"][0])


def test_non_food_is_rejected_and_cached(redis_client, use_chain):
    chain = use_chain(FakeChain(NON_FOOD))
    first = post("a laptop")
    assert first.status_code == 400
    assert first.json()["detail"] == "Not a food item"
    cached = redis_client.get("ingredients:v2:a laptop")
    assert chat.IngredientResult.model_validate_json(cached).kind == "non_food"

    second = post("  A Laptop ")
    assert second.status_code == 400
    assert len(chain.calls) == 1  # served from cache


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(Exception("boom"), id="exception"),
        pytest.param(None, id="validation-error"),
    ],
)
def test_chain_failure_returns_502_without_details(redis_client, use_chain, error):
    if error is None:
        try:
            chat.IngredientResult.model_validate({"kind": "dessert"})
        except ValidationError as exc:
            error = exc
    use_chain(FakeChain(error))
    res = post("pasta")
    assert res.status_code == 502
    assert "boom" not in res.text
    assert "validation" not in res.text.lower()
    assert res.json()["detail"] == "The ingredient service is unavailable. Please try again."
    assert redis_client.keys("ingredients:*") == []


def test_malformed_chain_output_returns_502(redis_client, use_chain):
    # e.g. with_structured_output returning nothing, or a bare value
    use_chain(FakeChain(None))
    assert post("pasta").status_code == 502
    use_chain(FakeChain(42))
    assert post("pasta").status_code == 502
    assert redis_client.keys("ingredients:*") == []


def test_food_with_no_ingredients_is_non_food(redis_client, use_chain):
    use_chain(FakeChain(food()))
    assert post("air").status_code == 400
    use_chain(FakeChain(food("water", "  ")))
    assert post("ice").status_code == 400


def test_junk_cache_entry_is_treated_as_a_miss(redis_client, use_chain):
    redis_client.set("ingredients:v2:dal", "42")
    chain = use_chain(FakeChain(food("toor dal", "salt")))
    res = post("dal")
    assert res.status_code == 200
    assert len(chain.calls) == 1
    stored = chat.IngredientResult.model_validate_json(redis_client.get("ingredients:v2:dal"))
    assert stored.ingredients == ["toor dal", "salt"]


def test_repeat_food_query_uses_cache(redis_client, use_chain):
    chain = use_chain(FakeChain(food("paneer", "butter", "tomato")))
    assert post("Paneer Butter Masala").status_code == 200
    assert post("paneer butter masala").status_code == 200
    assert len(chain.calls) == 1


def test_every_cached_value_parses_and_has_ttl(redis_client, use_chain):
    use_chain(FakeChain(food("rice"), NON_FOOD))
    post("jeera rice")
    post("a chair")
    keys = redis_client.keys("ingredients:v2:*")
    assert len(keys) == 2
    for key in keys:
        chat.IngredientResult.model_validate_json(redis_client.get(key))
        ttl = redis_client.ttl(key)
        assert 0 < ttl <= chat._DEFAULT_CACHE_TTL


def test_works_without_redis(monkeypatch, use_chain):
    monkeypatch.setattr(chat, "_REDIS_CLIENT", None)
    monkeypatch.setattr(chat, "_REDIS_URL", "")
    chain = use_chain(FakeChain(food("rice")))
    assert post("plain rice").status_code == 200
    assert post("plain rice").status_code == 200
    assert len(chain.calls) == 2


@pytest.mark.parametrize(
    "value, expected",
    [("", 604800), ("0", 604800), ("-5", 604800), ("abc", 604800),
     ("2147483647", 604800), ("3600", 3600), ("2592000", 2592000)],
)
def test_cache_ttl_defaults(monkeypatch, value, expected):
    monkeypatch.setenv("INGREDIENT_CACHE_TTL", value)
    assert chat._get_cache_ttl_seconds() == expected


def test_cache_read_is_one_round_trip_and_refreshes_ttl(redis_client, monkeypatch):
    key = "ingredients:v2:khichdi"
    redis_client.set(key, food("rice", "moong dal").model_dump_json(), ex=100)
    commands = []
    real_execute = redis_client.execute_command

    def counting_execute(*args, **kwargs):
        commands.append(args[0])
        return real_execute(*args, **kwargs)

    monkeypatch.setattr(redis_client, "execute_command", counting_execute)
    result = chat.get_cached_ingredients("khichdi")
    assert result.ingredients == ["rice", "moong dal"]
    assert commands == ["GETEX"]
    assert redis_client.ttl(key) > 100


def test_redis_is_warmed_up_at_startup(monkeypatch):
    fake = fakeredis.FakeRedis(decode_responses=True)
    pings = []
    monkeypatch.setattr(fake, "ping", lambda: pings.append(1) or True)
    monkeypatch.setattr(chat, "_REDIS_CLIENT", fake)
    with TestClient(main.app):  # runs the lifespan hook
        pass
    assert pings == [1]


def test_warm_up_tolerates_redis_outage(monkeypatch):
    monkeypatch.setattr(chat, "_REDIS_CLIENT", chat.make_redis_client("redis://127.0.0.1:1"))
    assert chat.warm_up_redis() is False
