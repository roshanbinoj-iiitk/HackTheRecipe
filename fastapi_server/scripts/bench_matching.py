"""Time product matching per ingredient (Task J).

Runs chat.smart_ingredient_matching for a 20-ingredient recipe set plus the
50 ranking-benchmark queries, several runs each, after loading the catalogue
once (load time is excluded). Reports the median and p95 of the
per-ingredient median times, and the full results per ingredient.

Usage (from fastapi_server/):
    venv/bin/python scripts/bench_matching.py --label before --out ../docs/benchmarks/matching_before.txt
"""
import argparse
import json
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

# Ingredients Gemini returned for dal tadka and paneer butter masala, plus the
# staples (milk, rice) that were slowest in the original measurement.
RECIPE_20 = [
    "onion", "tomato", "garlic", "ginger", "green chili", "turmeric",
    "cumin seeds", "mustard seeds", "red chili powder", "garam masala",
    "salt", "cooking oil", "ghee", "cilantro", "paneer", "butter", "cream",
    "milk", "rice", "lentils",
]


def pct(values, p):
    ordered = sorted(values)
    k = (len(ordered) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def time_set(chat, products, ingredients, runs):
    per_ingredient = {}
    for ingredient in ingredients:
        samples = []
        for _ in range(runs):
            start = time.perf_counter()
            chat.smart_ingredient_matching(ingredient, products)
            samples.append((time.perf_counter() - start) * 1000)
        per_ingredient[ingredient] = statistics.median(samples)
    return per_ingredient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--label", default="run")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    import chat

    t0 = time.perf_counter()
    products = chat.get_all_products()
    load_ms = (time.perf_counter() - t0) * 1000
    bench = json.loads((SERVER_DIR / "tests" / "ranking_benchmark.json").read_text())
    benchmark_50 = [q["query"] for q in bench["queries"]]

    # Warm-up so first-call effects are not counted.
    for ingredient in RECIPE_20[:3]:
        chat.smart_ingredient_matching(ingredient, products)

    lines = [
        f"HackTheRecipe matching benchmark ({args.label})",
        f"date (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M}",
        f"python:     {platform.python_version()} on {platform.system()} ({platform.machine()})",
        f"catalogue:  {len(products)} products, loaded once in {load_ms:.0f} ms (not counted)",
        f"runs:       {args.runs} per ingredient; per-ingredient value = median of runs",
        "",
    ]
    for name, ingredients in (("20-ingredient recipe set", RECIPE_20), ("50 benchmark queries", benchmark_50)):
        res = time_set(chat, products, ingredients, args.runs)
        values = list(res.values())
        lines.append(f"{name}:")
        lines.append(f"  median per ingredient  {statistics.median(values):7.1f} ms")
        lines.append(f"  p95 per ingredient     {pct(values, 95):7.1f} ms")
        lines.append(f"  min / max              {min(values):7.1f} / {max(values):.1f} ms")
        lines.append(f"  total for the set      {sum(values):7.1f} ms")
        if name.startswith("20"):
            lines.append("  per ingredient (ms): " + ", ".join(f"{k} {v:.1f}" for k, v in res.items()))
        lines.append("")

    text = "\n".join(lines)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n")
        print(f"saved to {args.out}")


if __name__ == "__main__":
    main()
