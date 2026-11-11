"""Ranking benchmark guard (Task I).

Fails if top-3 accuracy on the 50-query benchmark drops below the last
recorded value (min_top3_accuracy in ranking_benchmark.json), and checks
that the labels still follow from the written rules.
"""
import json
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR / "scripts"))

import eval_ranking  # noqa: E402
import label_ranking  # noqa: E402

BENCH = json.loads((SERVER_DIR / "tests" / "ranking_benchmark.json").read_text())


def test_benchmark_file_is_well_formed():
    queries = BENCH["queries"]
    assert len(queries) == 50
    assert len({q["query"] for q in queries}) == 50
    catalogue_ids = {p["ProductID"] for p in label_ranking.load_products()}
    for q in queries:
        assert q["notes"].strip()
        assert set(q["acceptable"]) <= catalogue_ids, q["query"]


def test_labels_are_reproducible_from_rules():
    regenerated = label_ranking.build(label_ranking.load_products())
    assert [(q["query"], q["acceptable"]) for q in regenerated] == [
        (q["query"], q["acceptable"]) for q in BENCH["queries"]
    ]


def test_ranking_accuracy():
    rows, _ = eval_ranking.evaluate(BENCH)
    overall, _ = eval_ranking.metrics(rows)
    misses = [r["query"] for r in rows if not (r["rank"] and r["rank"] <= 3)]
    assert overall["top3"] >= BENCH["min_top3_accuracy"] - 1e-9, (
        f"top-3 accuracy {overall['top3']:.1%} fell below the recorded "
        f"{BENCH['min_top3_accuracy']:.1%}; misses: {misses}"
    )
