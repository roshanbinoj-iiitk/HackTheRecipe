"""Benchmark the ingredient cache (Task K).

For a fixed list of dishes it measures:
  * extraction miss: chain.invoke + validation + cache write
  * extraction hit:  GETEX + model_validate_json
  * full POST /api/chat requests (via TestClient), miss and hit
  * Gemini calls made on a first and a second pass over the dishes

Usage (from fastapi_server/):
    venv/bin/python scripts/bench_cache.py --out ../docs/benchmarks/cache.txt
    venv/bin/python scripts/bench_cache.py --redis fake --llm fake   # no network

--redis env   uses REDIS_URL from the environment / fastapi_server/.env
--redis fake  uses in-process fakeredis: a no-network lower bound, NOT Redis
--llm gemini  real Gemini calls (paced to stay under the free-tier 15 RPM)
--llm fake    canned answers, for smoke-testing the script

The output never includes the Redis host name.
"""
import argparse
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

DISHES = [
    "dal tadka", "paneer butter masala", "chicken biryani", "masala dosa",
    "chole bhature", "aloo gobi", "palak paneer", "rajma chawal",
    "jeera rice", "poha", "upma", "veg pulao", "egg curry", "fish curry",
    "lasagna", "pancakes", "guacamole", "tomato soup", "fried rice", "omelette",
]


def pct(values, p):
    ordered = sorted(values)
    k = (len(ordered) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def summary(name, values_ms):
    return (f"{name:<38} n={len(values_ms):>2}  median={statistics.median(values_ms):9.1f} ms"
            f"  p95={pct(values_ms, 95):9.1f} ms  min={min(values_ms):8.1f}  max={max(values_ms):8.1f}")


class CountingChain:
    def __init__(self, inner, pace_s):
        self.inner = inner
        self.pace_s = pace_s
        self.calls = 0
        self._last = 0.0

    def wait_for_slot(self):
        """Sleep outside the timed region so we stay under the RPM quota."""
        delay = self.pace_s - (time.monotonic() - self._last)
        if delay > 0:
            time.sleep(delay)

    def invoke(self, inputs):
        self.calls += 1
        self._last = time.monotonic()
        return self.inner.invoke(inputs)


class FakeLLM:
    def invoke(self, inputs):
        import chat
        time.sleep(0.001)
        return chat.IngredientResult(kind="food", ingredients=["onion", "tomato", "salt"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--redis", choices=["env", "fake"], default="env")
    parser.add_argument("--llm", choices=["gemini", "fake"], default="gemini")
    parser.add_argument("--pace", type=float, default=4.5, help="min seconds between Gemini calls")
    parser.add_argument("--dishes", type=int, default=len(DISHES))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv(SERVER_DIR / ".env")
    if args.redis == "fake":
        os.environ["REDIS_URL"] = ""
    os.environ.setdefault("DB_DIR", "/tmp/htr-bench-db")

    import chat
    import main as app_main
    from fastapi.testclient import TestClient

    if args.redis == "fake":
        import fakeredis
        chat._REDIS_CLIENT = fakeredis.FakeRedis(decode_responses=True)
    redis_client = chat.get_redis_client()
    if redis_client is None:
        sys.exit("REDIS_URL is not set; use --redis fake for a no-network run")

    lines = []
    def log(line=""):
        print(line, flush=True)
        lines.append(line)

    dishes = DISHES[: args.dishes]
    pace = args.pace if args.llm == "gemini" else 0.0
    inner = FakeLLM() if args.llm == "fake" else chat.get_ingredient_chain(os.environ["GEMINI_API_KEY"])
    chain = CountingChain(inner, pace)
    chat.get_ingredient_chain = lambda api_key: chain
    # Measure the cache, not the rate limiter's rejections (its INCR/EXPIRE
    # round trip is still part of every full request).
    chat._CHAT_RATE_LIMIT = 10**9

    log("HackTheRecipe ingredient-cache benchmark")
    log(f"date (UTC):  {datetime.now(timezone.utc):%Y-%m-%d %H:%M}")
    log(f"python:      {platform.python_version()} on {platform.system()}")
    log(f"redis:       {'remote Redis from REDIS_URL (host not recorded)' if args.redis == 'env' else 'in-process fakeredis (no network; lower bound only)'}")
    log(f"llm:         {'Gemini ' + os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite') if args.llm == 'gemini' else 'fake (canned answers)'}")
    log(f"cache TTL:   {chat._CACHE_TTL_SECONDS} s")
    log(f"dishes:      {len(dishes)}")
    log()

    t0 = time.perf_counter()
    warmed = chat.warm_up_redis()
    log(f"redis warm-up (connect + PING): {(time.perf_counter() - t0) * 1000:.0f} ms, ok={warmed}")
    pings = []
    for _ in range(20):
        t0 = time.perf_counter()
        redis_client.ping()
        pings.append((time.perf_counter() - t0) * 1000)
    log(summary("redis PING round trip", pings))
    t0 = time.perf_counter()
    chat.get_all_products()
    log(f"catalogue load (once per process, excluded below): {(time.perf_counter() - t0) * 1000:.0f} ms")
    log()

    def clear():
        # Setup only (not timed): retry so a transient Redis timeout on a
        # distant server does not abort the run.
        for dish in dishes:
            for attempt in range(3):
                try:
                    redis_client.delete(chat._cache_key(dish))
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(1)

    # 1. Extraction step only
    clear()
    miss, hit, failed = [], [], []
    for dish in dishes:
        chain.wait_for_slot()
        t0 = time.perf_counter()
        try:
            raw = chain.invoke({"message": dish})
            result = chat.clean_result(chat.IngredientResult.model_validate(raw))
        except Exception as exc:  # e.g. Gemini 504 DEADLINE_EXCEEDED
            failed.append(f"{dish} ({type(exc).__name__}: {str(exc)[:60]})")
            continue
        chat.set_cached_ingredients(dish, result)
        miss.append((time.perf_counter() - t0) * 1000)
    pass1_calls = chain.calls
    cached_dishes = [d for d in dishes if chat.get_cached_ingredients(d) is not None]
    for dish in cached_dishes:
        t0 = time.perf_counter()
        cached = chat.get_cached_ingredients(dish)
        hit.append((time.perf_counter() - t0) * 1000)
        if cached is None:
            chain.wait_for_slot()
            chain.invoke({"message": dish})
    pass2_calls = chain.calls - pass1_calls
    # The read path before Task K: GET, then EXPIRE to refresh the TTL.
    old_hit = []
    for dish in cached_dishes:
        key = chat._cache_key(dish)
        t0 = time.perf_counter()
        value = redis_client.get(key)
        redis_client.expire(key, chat._CACHE_TTL_SECONDS)
        chat.IngredientResult.model_validate_json(value)
        old_hit.append((time.perf_counter() - t0) * 1000)

    log("Ingredient extraction step")
    log(summary("miss (LLM + validate + SET)", miss))
    log(summary("hit (GETEX + validate)", hit))
    log(summary("hit, old path (GET + EXPIRE + validate)", old_hit))
    med_miss, med_hit = statistics.median(miss), statistics.median(hit)
    log(f"median reduction: {med_miss:.0f} ms -> {med_hit:.1f} ms ({(1 - med_hit / med_miss) * 100:.1f}% lower)")
    log(f"LLM calls: pass 1 = {pass1_calls}, pass 2 = {pass2_calls}")
    if failed:
        log(f"LLM failures on pass 1 (excluded from the timings above): {len(failed)}")
        for item in failed:
            log(f"  - {item}")
    log()

    # 2. Full requests through the app
    clear()
    client = TestClient(app_main.app)
    full_miss, full_hit, statuses = [], [], []
    calls_before = chain.calls
    for dish in dishes:
        chain.wait_for_slot()
        t0 = time.perf_counter()
        res = client.post("/api/chat", json={"message": dish})
        full_miss.append((time.perf_counter() - t0) * 1000)
        statuses.append(res.status_code)
    full_pass1 = chain.calls - calls_before
    n_ingredients = []
    for dish in dishes:
        t0 = time.perf_counter()
        res = client.post("/api/chat", json={"message": dish})
        full_hit.append((time.perf_counter() - t0) * 1000)
        statuses.append(res.status_code)
        if res.status_code == 200:
            n_ingredients.append(len(res.json()["ingredients"]))
    full_pass2 = chain.calls - calls_before - full_pass1

    log("Full POST /api/chat (rate-limit check + extraction + product matching)")
    log(summary("miss", full_miss))
    log(summary("hit", full_hit))
    log(f"LLM calls: pass 1 = {full_pass1}, pass 2 = {full_pass2}")
    log(f"status codes: {dict((s, statuses.count(s)) for s in sorted(set(statuses)))}")
    if n_ingredients:
        log(f"ingredients per dish: median {statistics.median(n_ingredients)}, range {min(n_ingredients)}-{max(n_ingredients)}")
    log("Note: product matching and the rate-limit check run on every request,")
    log("cached or not, so the cache shortens the extraction step only.")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(lines) + "\n")
        print(f"\nsaved to {args.out}")


if __name__ == "__main__":
    main()
