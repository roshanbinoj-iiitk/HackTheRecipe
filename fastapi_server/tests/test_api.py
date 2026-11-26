from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def test_products_endpoint_serves_catalogue():
    body = client.get("/api/products", params={"page_size": 5}).json()
    assert body["total"] > 27000
    assert len(body["items"]) == 5
    assert all(item["productName"].strip() for item in body["items"])


def test_server_side_cart_is_gone():
    # Carts live in each browser's localStorage now.
    assert client.get("/api/cart").status_code == 404
    assert client.post("/api/cart", json={"product_id": "1", "quantity": 1}).status_code == 404


def test_health_reports_redis_disabled_without_url(monkeypatch):
    monkeypatch.setattr(main, "redis_status", lambda: "disabled")
    assert client.get("/api/health").json() == {"status": "ok", "redis": "disabled"}


def test_redis_status_values(monkeypatch):
    import chat

    class Up:
        def ping(self):
            return True

    class Down:
        def ping(self):
            raise ConnectionError("refused")

    monkeypatch.setattr(chat, "get_redis_client", lambda: None)
    assert chat.redis_status() == "disabled"
    monkeypatch.setattr(chat, "get_redis_client", lambda: Up())
    assert chat.redis_status() == "ok"
    monkeypatch.setattr(chat, "get_redis_client", lambda: Down())
    assert chat.redis_status() == "unavailable"


def test_health_stays_up_when_redis_is_down(monkeypatch):
    monkeypatch.setattr(main, "redis_status", lambda: "unavailable")
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["redis"] == "unavailable"
