"""Evaluate product ranking against tests/ranking_benchmark.json (Task I).

For each of the 50 labelled ingredient queries it runs
chat.smart_ingredient_matching over the full catalogue and checks the
returned products against the hand-labelled acceptable IDs.

Metrics
  top-1 accuracy  share of queries whose first result is acceptable
  top-3 accuracy  share of queries with an acceptable product in the top 3
  MRR@8           mean reciprocal rank of the first acceptable result (0 if none in 8)
Each is reported over all 50 queries (the headline figure) and over the
queries that have at least one acceptable product in the catalogue.

Usage (from fastapi_server/):
    venv/bin/python scripts/eval_ranking.py                     # print
    venv/bin/python scripts/eval_ranking.py --label baseline    # also save tests/ranking_results_baseline.txt
    venv/bin/python scripts/eval_ranking.py --label idf --record  # save and make this the new regression floor
"""
import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))
BENCH_PATH = SERVER_DIR / "tests" / "ranking_benchmark.json"


def evaluate(bench=None):
    import chat

    bench = bench or json.loads(BENCH_PATH.read_text())
    products = chat.get_all_products()
    rows = []
    for item in bench["queries"]:
        acceptable = set(item["acceptable"])
        start = time.perf_counter()
        results = chat.smart_ingredient_matching(item["query"], products)
        elapsed_ms = (time.perf_counter() - start) * 1000
        ids = [p["id"] for p in results[:8]]
        rank = next((i + 1 for i, pid in enumerate(ids) if pid in acceptable), None)
        rows.append({
            "query": item["query"],
            "group": item["group"],
            "answerable": bool(acceptable),
            "rank": rank,
            "top3": [p["productName"] for p in results[:3]],
            "ids": ids,
            "ms": elapsed_ms,
        })
    return rows, len(products)


def metrics(rows):
    def block(subset):
        n = len(subset)
        if not n:
            return {"n": 0, "top1": 0.0, "top3": 0.0, "mrr8": 0.0}
        return {
            "n": n,
            "top1": sum(r["rank"] == 1 for r in subset) / n,
            "top3": sum(r["rank"] is not None and r["rank"] <= 3 for r in subset) / n,
            "mrr8": sum(1 / r["rank"] for r in subset if r["rank"]) / n,
        }
    return block(rows), block([r for r in rows if r["answerable"]])


def report(rows, n_products, label):
    all_m, ans_m = metrics(rows)
    times = [r["ms"] for r in rows]
    lines = [
        f"HackTheRecipe ranking benchmark ({label})",
        f"date (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M}",
        f"catalogue:  {n_products} products",
        f"queries:    {all_m['n']} ({ans_m['n']} with at least one acceptable product)",
        "",
        f"{'':22}{'top-1':>8}{'top-3':>8}{'MRR@8':>8}",
        f"{'all 50 queries':22}{all_m['top1']:8.1%}{all_m['top3']:8.1%}{all_m['mrr8']:8.3f}",
        f"{'answerable only':22}{ans_m['top1']:8.1%}{ans_m['top3']:8.1%}{ans_m['mrr8']:8.3f}",
        "",
        "By group (top-3):",
    ]
    for group in dict.fromkeys(r["group"] for r in rows):
        sub = [r for r in rows if r["group"] == group]
        hit = sum(r["rank"] is not None and r["rank"] <= 3 for r in sub)
        lines.append(f"  {group:<14} {hit}/{len(sub)}")
    lines += [
        "",
        f"match time per query: median {statistics.median(times):.1f} ms, "
        f"max {max(times):.1f} ms (single run, indicative only)",
        "",
        "Top-3 misses (query -> first three results):",
    ]
    for r in rows:
        if r["rank"] is None or r["rank"] > 3:
            where = f"first acceptable at rank {r['rank']}" if r["rank"] else (
                "no acceptable product in top 8" if r["answerable"] else "no acceptable product exists")
            lines.append(f"  {r['query']!r}: {where}")
            for name in r["top3"]:
                lines.append(f"      - {name}")
            if not r["top3"]:
                lines.append("      (no results)")
    return "\n".join(lines) + "\n", all_m


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", help="save output to tests/ranking_results_<label>.txt")
    parser.add_argument("--record", action="store_true",
                        help="store this run's top-3 accuracy as the regression floor in the benchmark file")
    args = parser.parse_args()

    bench = json.loads(BENCH_PATH.read_text())
    rows, n_products = evaluate(bench)
    text, all_m = report(rows, n_products, args.label or "unsaved run")
    print(text)
    if args.label:
        out = SERVER_DIR / "tests" / f"ranking_results_{args.label}.txt"
        out.write_text(text)
        print(f"saved {out.relative_to(SERVER_DIR)}")
    if args.record:
        if not args.label:
            sys.exit("--record needs --label")
        bench["min_top3_accuracy"] = round(all_m["top3"], 4)
        bench.setdefault("history", []).append({
            "label": args.label,
            "top1": round(all_m["top1"], 4),
            "top3": round(all_m["top3"], 4),
            "mrr8": round(all_m["mrr8"], 4),
        })
        BENCH_PATH.write_text(json.dumps(bench, indent=1, ensure_ascii=False) + "\n")
        print(f"recorded top-3 floor {bench['min_top3_accuracy']:.4f}")


if __name__ == "__main__":
    main()
