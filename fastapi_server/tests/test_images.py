import pytest
from fastapi.testclient import TestClient

import images
import main
import storage

client = TestClient(main.app, follow_redirects=False)

OLD = "https://www.bigbasket.com/media/uploads/p/mm/1207190_5-harpic-liquid.jpg"


def test_candidates_move_host_and_try_newer_versions_first():
    urls = list(images.candidate_urls(OLD))
    assert urls[0] == "https://www.bbassets.com/media/uploads/p/l/1207190_5-harpic-liquid.jpg"
    assert urls[1].endswith("/1207190_6-harpic-liquid.jpg")
    assert urls[-1].endswith("/1207190_1-harpic-liquid.jpg")


def test_find_working_url_picks_first_existing():
    live = "https://www.bbassets.com/media/uploads/p/l/1207190_8-harpic-liquid.jpg"
    assert images.find_working_url(OLD, lambda u: u == live) == live
    assert images.find_working_url(OLD, lambda u: False) is None


def _fresh_resolver(exists):
    with storage.SessionLocal() as session:
        session.query(images.ImageCacheDB).delete()
        session.commit()
    return images.ImageResolver(storage.SessionLocal, exists)


def test_image_endpoint_redirects_and_caches(monkeypatch):
    calls = []

    def exists(url):
        calls.append(url)
        return "_" in url and len(calls) == 2  # second candidate is live

    resolver = _fresh_resolver(exists)
    monkeypatch.setattr(main, "image_resolver", resolver)
    product = storage.storage.get_products_page(page=1, page_size=1)[0][0]

    res = client.get(f"/api/products/{product.id}/image")
    assert res.status_code == 302
    assert res.headers["location"].startswith("https://www.bbassets.com/")
    probes = len(calls)

    # Cached in SQLite: a new resolver (another worker) does not probe again.
    other = images.ImageResolver(storage.SessionLocal, lambda u: pytest.fail("probed again"))
    monkeypatch.setattr(main, "image_resolver", other)
    assert client.get(f"/api/products/{product.id}/image").headers["location"] == res.headers["location"]
    assert len(calls) == probes


def test_image_endpoint_404s_when_nothing_exists_or_unknown_product(monkeypatch):
    monkeypatch.setattr(main, "image_resolver", _fresh_resolver(lambda u: False))
    product = storage.storage.get_products_page(page=1, page_size=1)[0][0]
    assert client.get(f"/api/products/{product.id}/image").status_code == 404
    assert client.get("/api/products/does-not-exist/image").status_code == 404


def test_network_errors_are_not_cached(monkeypatch):
    def down(url):
        raise images.ProbeError("offline")

    resolver = _fresh_resolver(down)
    monkeypatch.setattr(main, "image_resolver", resolver)
    product = storage.storage.get_products_page(page=1, page_size=1)[0][0]
    assert client.get(f"/api/products/{product.id}/image").status_code == 404

    resolver.exists = lambda u: True
    assert client.get(f"/api/products/{product.id}/image").status_code == 302
