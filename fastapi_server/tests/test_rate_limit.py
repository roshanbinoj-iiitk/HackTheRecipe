"""Per-IP rate limiting and input limits on POST /api/chat."""
import logging
import time

import fakeredis
import pytest
from fastapi.testclient import TestClient

import chat
import main

client = TestClient(main.app)


class CountingChain:
    def __init__(self):
        self.calls = 0

    def invoke(self, inputs):
        self.calls += 1
        return chat.IngredientResult(kind="food", ingredients=["rice"])


@pytest.fixture
def chain(monkeypatch):
    fake_chain = CountingChain()
    monkeypatch.setattr(chat, "get_ingredient_chain", lambda api_key: fake_chain)
    return fake_chain


@pytest.fixture
def limited(monkeypatch):
    """Limit of 3 per minute, fakeredis, and a controllable clock."""
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(chat, "_REDIS_CLIENT", fake)
    monkeypatch.setattr(chat, "_CHAT_RATE_LIMIT", 3)
    clock = {"now": 1_800_000_000.0 + 15}  # 15 s into a minute
    monkeypatch.setattr(chat, "_now", lambda: clock["now"])
    return clock


def post(message="jeera rice", **headers):
    return client.post("/api/chat", json={"message": message}, headers=headers)


def test_requests_over_the_limit_get_429(limited, chain):
    assert [post().status_code for _ in range(3)] == [200, 200, 200]
    res = post()
    assert res.status_code == 429
    assert res.headers["Retry-After"] == "45"
    assert "Too many requests" in res.json()["detail"]
    assert chain.calls == 1  # the other two hits were served by the cache


def test_other_ips_are_not_affected(limited, chain, monkeypatch):
    monkeypatch.setattr(chat, "_TRUST_PROXY", True)
    for _ in range(3):
        assert post(**{"X-Forwarded-For": "203.0.113.1"}).status_code == 200
    assert post(**{"X-Forwarded-For": "203.0.113.1"}).status_code == 429
    assert post(**{"X-Forwarded-For": "203.0.113.2, 10.0.0.1"}).status_code == 200


def test_forwarded_for_is_ignored_unless_trusted(limited, chain, monkeypatch):
    monkeypatch.setattr(chat, "_TRUST_PROXY", False)
    for i in range(3):
        assert post(**{"X-Forwarded-For": f"198.51.100.{i}"}).status_code == 200
    # Spoofed header does not buy a fresh bucket.
    assert post(**{"X-Forwarded-For": "198.51.100.99"}).status_code == 429


def test_next_window_is_allowed_again(limited, chain):
    for _ in range(3):
        post()
    assert post().status_code == 429
    limited["now"] += 60
    assert post().status_code == 200


def test_rate_limit_key_expires(limited, chain):
    post()
    fake = chat._REDIS_CLIENT
    keys = fake.keys("rl:chat:*")
    assert len(keys) == 1
    assert 0 < fake.ttl(keys[0]) <= 60


@pytest.mark.parametrize("message", ["", "   ", "x" * 201, " " + "y" * 201 + " "])
def test_blank_or_long_messages_are_rejected(limited, chain, message):
    res = post(message)
    assert res.status_code == 422
    assert chain.calls == 0


def test_message_is_stripped_before_the_length_check(limited, chain):
    assert post("  " + "a" * 200 + "  ").status_code == 200


def test_fails_open_when_redis_is_down(monkeypatch, chain, caplog):
    # Same client settings as production, pointed at a closed port.
    monkeypatch.setattr(chat, "_REDIS_CLIENT", chat.make_redis_client("redis://127.0.0.1:1"))
    monkeypatch.setattr(chat, "_CHAT_RATE_LIMIT", 1)
    start = time.perf_counter()
    with caplog.at_level(logging.WARNING, logger="chat"):
        assert [post().status_code for _ in range(3)] == [200, 200, 200]
    assert "Rate limiter unavailable" in caplog.text
    # No retry backoff: an outage must not stall requests for seconds.
    assert time.perf_counter() - start < 5
