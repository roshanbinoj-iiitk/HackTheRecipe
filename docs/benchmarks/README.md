# Benchmarks and evidence

Every number below comes from a file in this directory or in
`fastapi_server/tests/`. All runs were on one local Linux machine
(Python 3.12.15) on 2026-11-12, against the real 27,554-product catalogue.

| File | What it measures |
|---|---|
| `ranking.txt` | Final ranking benchmark run (50 labelled queries) |
| `../../fastapi_server/tests/ranking_results_*.txt` | Ranking at each stage: `baseline`, `idf_unscaled` (rejected), `idf`, `index` |
| `matching_before.txt`, `matching_after.txt`, `matching_final.txt` | Per-ingredient match time before the inverted index, right after it, and at the final check |
| `cache.txt`, `cache_final.txt` | Ingredient-cache benchmark (real Gemini, current remote Redis) after Task K and at the final check |
| `prompt_comparison.txt` | Old free-text prompt vs. structured-output prompt on 10 dishes |
| `mobile_layout.txt` | Layout measurements at 375 / 390 / 768 / 1024 / 1280 px |
| `e2e.txt` | End-to-end browser check (desktop and 390 px phone) |
| `loadtest.txt` | k6 load test of cached `/api/chat` through the Docker stack, 1/2/4 workers (2026-11-26) |

## Results

### Ranking (50-query benchmark)

| Stage | top-1 | top-3 | MRR@8 |
|---|---|---|---|
| Baseline (linear rarity weight, full scan) | 82.0% | 92.0% | 0.863 |
| IDF with the original x15/x10 multipliers (rejected) | 78.0% | 88.0% | 0.826 |
| IDF, multipliers rescaled to the same average weight | 82.0% | 92.0% | 0.863 |
| IDF + inverted token index (final) | 82.0% | 92.0% | 0.863 |

IDF and the index kept accuracy at the baseline; they did not raise it.
The four top-3 misses are cilantro, bread roll, lentils, and star anise
(no correct product exists in the catalogue).

### Match time per ingredient (20-ingredient recipe set, 5 runs each)

| | median | p95 | whole set |
|---|---|---|---|
| Before the index (`matching_before.txt`) | 89.3 ms | 148.7 ms | 1,751 ms |
| After the index (`matching_after.txt`) | 4.2 ms | 19.6 ms | 124 ms |
| Final check (`matching_final.txt`) | 4.3 ms | 20.3 ms | 128 ms |

### Ingredient cache (current remote Redis, about 300 ms per command)

| | Task K (`cache.txt`) | Final (`cache_final.txt`) |
|---|---|---|
| Extraction, miss (Gemini + validate + SET), median | 2,518 ms | 1,591 ms |
| Extraction, hit (GETEX + validate), median | 374 ms | 273 ms |
| Reduction | 85.1% | 82.8% |
| Old read path (GET + EXPIRE), median | 733 ms | 631 ms |
| Gemini calls, pass 1 / pass 2 | 20 / 0 | 20 / 0 |
| Full `/api/chat` hit, median | 1,855 ms | 738 ms |

Redis has **not** been moved next to the backend yet, so these hit
timings are mostly network round trips. Re-run `scripts/bench_cache.py`
after creating Redis in the backend's region. Nothing measured here
supports an "under 15 ms" claim.

## Resume bullets, filled from the measurements

- Built a LangChain and Gemini pipeline that turns dish queries into ingredient lists, enforcing a Pydantic output schema to reject non-food and malformed responses before they reach users or the cache.
- Added a Redis cache with validated entries and TTL expiry, cutting ingredient-extraction latency on repeat queries from **1.6 s to 273 ms (83%)** and eliminating redundant LLM API calls, protected by per-IP rate limiting and request timeouts.
  - Measured against the current remote Redis. After moving Redis next to the backend, re-run the benchmark and replace both numbers: from **[miss median]** to **[hit median]** (**[%]**).
- Engineered a product-ranking engine over a 27,000+ SKU catalog using synonym expansion, IDF scoring, and fuzzy fallbacks, reaching **92%** top-3 accuracy on a 50-query benchmark and cutting median match time from **89 ms to 4 ms** with an inverted token index.
- Delivered a full-stack shopping app with FastAPI, React 18, and TypeScript, featuring per-browser persistent carts, a mobile-responsive UI, and CI-checked builds, letting users build a full recipe's cart in one chat conversation.
  - "CI-checked builds" becomes true once the workflow has run green on GitHub; it has only been run locally so far.

**Tech:** Python, FastAPI, Google Gemini API, LangChain, Redis, React, TypeScript, Tailwind CSS, SQLAlchemy, SQLite, pytest, mypy, GitHub Actions

### Load test (k6, cached `/api/chat`, local Docker stack, 2026-11-26)

| uvicorn workers | users | req/s | median | p95 | errors |
|---|---|---|---|---|---|
| 1 | 10 | 8.1 | 984 ms | 1.76 s | 0 / 865 |
| 2 | 10 | 14.0 | 548 ms | 1.05 s | 0 / 1,488 |
| 4 | 10 | 26.3 | 284 ms | 552 ms | 0 / 2,795 |
| 4 | 50 | 25.3 | 1.64 s | 2.64 s | 0 / 2,686 |

Through Caddy HTTPS, Redis cache hits only, no think time, k6 on the same
16-thread laptop. Throughput is capped by CPU-bound product matching, so it
scales with worker processes; one user sees about 110 ms median, 144 ms p95
at any worker count. Full table, method and raw k6 output in `loadtest.txt`.

