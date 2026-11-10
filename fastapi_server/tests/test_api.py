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
