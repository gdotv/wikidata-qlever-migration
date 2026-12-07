"""Pair v1 and v2 records and assign each pair a difference class.

Classes, in the order they are tested:

    timeout_both, error_both          neither service answered
    timeout_v1, timeout_v2            one service hit the 60-second limit
    error_v1, error_v2                one service refused or failed (rate limiting counts here, and is
                                      reported separately so it is never mistaken for an incompatibility)
    same                              identical raw results
    same_after_normalization          identical once types and formats are normalized (see normalize.py)
    different_count                   different number of rows
    different_content                 same number of rows, different values
    graph_both_ok                     CONSTRUCT or DESCRIBE answered on both (content not compared)

A difference is not yet a finding: live edits between the two requests (data drift), stricter standard
behavior, the v2 proxy and genuine bugs all produce one. Triage is manual and recorded in the results.
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def classify(v1: dict, v2: dict) -> str:
    e1, e2 = v1.get("error_class"), v2.get("error_class")
    if e1 == "timeout" and e2 == "timeout":
        return "timeout_both"
    if e1 and e2:
        return "error_both"
    if e1 == "timeout":
        return "timeout_v1"
    if e2 == "timeout":
        return "timeout_v2"
    if e1:
        return "rate_limited_v1" if e1 == "rate_limited" else "error_v1"
    if e2:
        return "rate_limited_v2" if e2 == "rate_limited" else "error_v2"
    if v1.get("kind") == "graph" or v2.get("kind") == "graph":
        return "graph_both_ok"
    if v1.get("raw_hash") == v2.get("raw_hash"):
        return "same"
    if v1.get("norm_hash") == v2.get("norm_hash"):
        return "same_after_normalization"
    if v1.get("rows") != v2.get("rows"):
        return "different_count"
    return "different_content"


def read(path: str | Path) -> list[dict]:
    """Query records only; the interleaved {"lag": ...} lines are read by the lag analysis instead."""
    with open(path, encoding="utf-8") as f:
        return [r for r in (json.loads(line) for line in f if line.strip()) if "query_id" in r]


def pairs(records: list[dict]) -> list[tuple[dict, dict]]:
    by_key: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in records:
        by_key[(r["query_id"], r["graph"], r["repeat"])][r["service"]] = r
    return [(d["v1"], d["v2"]) for d in by_key.values() if "v1" in d and "v2" in d]


def _p90(values: list[float]) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=10, method="inclusive")[-1]


def summarize(path: str | Path, csv_out: str | Path | None = None) -> str:
    """Per-query majority class and timing summary, as a Markdown table (and optionally a CSV)."""
    records = read(path)
    per_query: dict[str, list[tuple[dict, dict, str]]] = defaultdict(list)
    for v1, v2 in pairs(records):
        per_query[v1["query_id"]].append((v1, v2, classify(v1, v2)))

    rows = []
    for qid, items in sorted(per_query.items()):
        classes = Counter(c for _, _, c in items)
        majority, _ = classes.most_common(1)[0]
        t1 = [a["wall_ms"] for a, _, _ in items if not a.get("error_class")]
        t2 = [b["wall_ms"] for _, b, _ in items if not b.get("error_class")]
        rows.append({
            "query_id": qid,
            "feature": items[0][0].get("feature", ""),
            "expect_v2": items[0][0].get("expect", ""),
            "class": majority,
            "classes": dict(classes),
            "v1_median_ms": round(statistics.median(t1)) if t1 else None,
            "v2_median_ms": round(statistics.median(t2)) if t2 else None,
            "v1_rows": items[0][0].get("rows"),
            "v2_rows": items[0][1].get("rows"),
            "v2_error": next((b.get("error_excerpt") for _, b, _ in items if b.get("error_excerpt")), None),
        })

    if csv_out:
        with open(csv_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["query_id"])
            writer.writeheader()
            for r in rows:
                writer.writerow({**r, "classes": json.dumps(r["classes"])})

    all_v1 = [r["wall_ms"] for r in records if r["service"] == "v1" and not r.get("error_class")]
    all_v2 = [r["wall_ms"] for r in records if r["service"] == "v2" and not r.get("error_class")]
    lines = [
        f"Records: {len(records)}; pairs: {sum(len(v) for v in per_query.values())}; queries: {len(per_query)}",
        f"Client wall time, successful requests only: v1 median {statistics.median(all_v1):.0f} ms, p90 {_p90(all_v1):.0f} ms; "
        if all_v1 else "v1: no successful requests; ",
        f"v2 median {statistics.median(all_v2):.0f} ms, p90 {_p90(all_v2):.0f} ms" if all_v2 else "v2: no successful requests",
        "",
        "| query | feature | expected (v2) | class | v1 ms | v2 ms | v1 rows | v2 rows |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['query_id']} | {r['feature']} | {r['expect_v2']} | {r['class']} | "
            f"{r['v1_median_ms'] if r['v1_median_ms'] is not None else ''} | "
            f"{r['v2_median_ms'] if r['v2_median_ms'] is not None else ''} | "
            f"{r['v1_rows'] if r['v1_rows'] is not None else ''} | {r['v2_rows'] if r['v2_rows'] is not None else ''} |"
        )
    totals = Counter(r["class"] for r in rows)
    lines += ["", "Classes (per query, majority over repeats): " + ", ".join(f"{k} {v}" for k, v in totals.most_common())]
    return "\n".join(lines)
