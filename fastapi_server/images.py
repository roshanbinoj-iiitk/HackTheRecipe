"""Resolve product image URLs that the catalogue CSV no longer gets right.

The CSV was scraped when BigBasket served images from
``www.bigbasket.com/media/uploads/p/<size>/<id>_<version>-<slug>.jpg``.
Those URLs now redirect to ``www.bbassets.com`` and, for many products, the
``<version>`` has since been bumped, so the old URL is a 404. This module finds
the first version that still exists and remembers it in SQLite, so each
product is probed at most once per database.
"""
from __future__ import annotations

import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator

from sqlalchemy import Column, String

from models import Base

CDN_BASE = "https://www.bbassets.com/media/uploads/p"
# How many newer versions to try past the one in the CSV. In a sample of 40
# products the largest bump was +3.
MAX_VERSION_BUMP = 12
PROBE_TIMEOUT_SECONDS = 5
# Most CSV URLs use the "mm" size folder, which the new CDN no longer serves;
# "l" (500x500) exists for every product checked.
IMAGE_SIZE = "l"

_URL_RE = re.compile(r"/media/uploads/p/(?P<size>\w+)/(?P<pid>\d+)_(?P<ver>\d+)-(?P<slug>[^/?#]+)$")


class ImageCacheDB(Base):
    __tablename__ = "image_cache"
    product_id = Column(String, primary_key=True)
    # Empty string means "probed, nothing exists": show the placeholder.
    resolved_url = Column(String, nullable=False)


class ProbeError(Exception):
    """The CDN could not be asked (network error, 5xx). Do not cache."""


def candidate_urls(image_url: str) -> Iterator[str]:
    """Yield CDN URLs to try for a CSV image URL, most likely first."""
    match = _URL_RE.search(image_url or "")
    if not match:
        if image_url:
            yield image_url
        return
    size, pid, slug = IMAGE_SIZE, match["pid"], match["slug"]
    version = int(match["ver"])
    for v in range(version, version + MAX_VERSION_BUMP + 1):
        yield f"{CDN_BASE}/{size}/{pid}_{v}-{slug}"
    for v in range(version - 1, 0, -1):
        yield f"{CDN_BASE}/{size}/{pid}_{v}-{slug}"


def url_exists(url: str) -> bool:
    """True if the CDN serves an image at ``url``; ProbeError if unsure."""
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=PROBE_TIMEOUT_SECONDS) as response:
            return response.status == 200 and response.headers.get("Content-Type", "").startswith("image/")
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404, 410):
            return False
        raise ProbeError(str(exc)) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProbeError(str(exc)) from exc


def find_working_url(image_url: str, exists: Callable[[str], bool] = url_exists) -> str | None:
    """First candidate that exists, None if none do. Raises ProbeError."""
    for url in candidate_urls(image_url):
        if exists(url):
            return url
    return None


class ImageResolver:
    def __init__(self, session_factory, exists: Callable[[str], bool] = url_exists):
        self._session_factory = session_factory
        self.exists = exists
        self._lock = threading.Lock()
        self._memory: dict[str, str] = {}

    def resolve(self, product_id: str, image_url: str) -> str | None:
        """Working image URL for a product, or None to show a placeholder."""
        cached = self._memory.get(product_id)
        if cached is None:
            with self._session_factory() as session:
                row = session.get(ImageCacheDB, product_id)
                cached = row.resolved_url if row else None
        if cached is not None:
            self._memory[product_id] = cached
            return cached or None

        try:
            found = find_working_url(image_url, self.exists)
        except ProbeError:
            # Transient: fall back to the old URL and try again next time.
            return None
        self._remember(product_id, found or "")
        return found

    def _remember(self, product_id: str, resolved: str) -> None:
        self._memory[product_id] = resolved
        with self._lock, self._session_factory() as session:
            session.merge(ImageCacheDB(product_id=product_id, resolved_url=resolved))
            try:
                session.commit()
            except Exception:
                # Read-only DB (e.g. baked into an image as another user):
                # the in-memory cache still saves repeat probes.
                session.rollback()
