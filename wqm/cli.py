"""Command line: wqm run | compare | lag | sentinel.

    wqm run --corpus corpora/c1-feature-probes --repeats 3
    wqm compare results/raw/2026-12-07-c1-feature-probes.jsonl
    wqm lag
    wqm sentinel --interval 600 --hours 672

Every request goes through PoliteClient (see client.py). Run `wqm --help` for the options.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .client import EtiquetteError, PoliteClient, excerpt, now_iso
from .compare import summarize
from .corpus import Query, load
from .endpoints import ENDPOINTS, Endpoint, pair
from .normalize import normalize_result

FRESHNESS_QUERY = "PREFIX schema: <http://schema.org/>\nSELECT ?modified WHERE { <http://www.wikidata.org> schema:dateModified ?modified }"


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _record(query: Query, endpoint: Endpoint, repeat: int, response) -> dict:
    rec = {
        "query_id": query.id,
        "corpus": query.corpus,
        "feature": query.meta.get("feature", ""),
        "expect": query.meta.get("expect", ""),
        "graph": endpoint.graph,
        "service": endpoint.service,
        "endpoint": endpoint.key,
        "repeat": repeat,
        "run_id": response.run_id,
        "started_at": response.started_at,
        "wall_ms": response.wall_ms,
        "status": response.status,
        "attempts": response.attempts,
        "server_ms": response.server_ms(),
        "first_solution_ms": response.first_solution_ms(),
        "content_type": response.content_type,
        "bytes": len(response.body),
        "error_class": response.error_class,
        "error_excerpt": response.error_excerpt(),
    }
    if response.ok and query.result_kind == "graph":
        rec.update({"kind": "graph"})
    elif response.ok:
        doc = response.json()
        if doc is None:
            rec.update({"error_class": "unparseable", "error_excerpt": excerpt(response.body)})
        else:
            rec.update(normalize_result(doc, ordered=query.ordered(endpoint.service)))
    return rec


def lag_seconds(client: PoliteClient, endpoint: Endpoint) -> dict:
    """Update lag measured client side: request time minus the dataset's schema:dateModified.

    The services cannot be asked directly in one format: NOW() minus a date gives a number of days on v1
    and an xsd:dayTimeDuration on v2. Measuring on the client sidesteps that (clock kept by NTP).
    """
    response = client.query(endpoint.url, FRESHNESS_QUERY)
    out = {"endpoint": endpoint.key, "started_at": response.started_at, "wall_ms": response.wall_ms,
           "status": response.status, "error_class": response.error_class, "lag_s": None, "modified": None}
    doc = response.json() if response.ok else None
    try:
        modified = doc["results"]["bindings"][0]["modified"]["value"]
        started = datetime.fromisoformat(response.started_at.replace("Z", "+00:00"))
        out["modified"] = modified
        out["lag_s"] = round((started - datetime.fromisoformat(modified.replace("Z", "+00:00"))).total_seconds(), 1)
    except (TypeError, KeyError, IndexError, ValueError):
        pass
    return out


def cmd_run(args) -> int:
    queries = load(args.corpus)
    if args.only:
        wanted = set(args.only.split(","))
        queries = [q for q in queries if q.id in wanted]
    rng = random.Random(args.seed)
    out = Path(args.out or f"results/raw/{_today()}-{Path(args.corpus).name}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    client = PoliteClient(min_interval_s=args.interval, budget=args.budget)
    order = [(q, r) for r in range(args.repeats) for q in queries]
    rng.shuffle(order)
    print(f"wqm {__version__}: {len(queries)} queries x {args.repeats} repeats on v1 and v2 -> {out}", file=sys.stderr)
    with out.open("a", encoding="utf-8") as f:
        for i, (query, repeat) in enumerate(order, 1):
            endpoints = list(pair(query.graph))
            rng.shuffle(endpoints)  # randomized order within each back-to-back pair
            for endpoint in endpoints:
                response = client.query(endpoint.url, query.text[endpoint.service],
                                        accept="text/turtle" if query.result_kind == "graph" else "application/sparql-results+json")
                rec = _record(query, endpoint, repeat, response)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                print(f"[{i}/{len(order)}] {query.id} {endpoint.key} r{repeat}: "
                      f"{rec['status']} {rec['wall_ms']:.0f} ms {rec.get('rows', '')} {rec['error_class'] or ''}", file=sys.stderr)
            if args.lag_every and i % args.lag_every == 0:
                for endpoint in pair(query.graph):
                    f.write(json.dumps({"lag": lag_seconds(client, endpoint)}) + "\n")
    print(summarize(out) if args.summary else f"done: {out}")
    return 0


def cmd_compare(args) -> int:
    print(summarize(args.results, csv_out=args.csv))
    return 0


def cmd_lag(args) -> int:
    client = PoliteClient(min_interval_s=args.interval)
    for key in args.endpoints.split(","):
        print(json.dumps(lag_seconds(client, ENDPOINTS[key])))
    return 0


def cmd_sentinel(args) -> int:
    """Every `interval` seconds: the sentinel corpus and the lag probe on every endpoint, for `hours` hours."""
    queries = load(args.corpus)
    client = PoliteClient(min_interval_s=args.min_gap, budget=10**9)
    out = Path(args.out or f"results/sentinels/{_today()}-sentinels.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + args.hours * 3600
    while time.time() < deadline:
        cycle_start = time.time()
        with out.open("a", encoding="utf-8") as f:
            for key in args.endpoints.split(","):
                endpoint = ENDPOINTS[key]
                f.write(json.dumps({"lag": lag_seconds(client, endpoint)}) + "\n")
                for q in (q for q in queries if q.graph == endpoint.graph):
                    response = client.query(endpoint.url, q.text[endpoint.service])
                    f.write(json.dumps(_record(q, endpoint, 0, response), ensure_ascii=False) + "\n")
        time.sleep(max(0, args.interval - (time.time() - cycle_start)))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="wqm", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run a corpus on v1 and v2, back to back, and write JSONL")
    r.add_argument("--corpus", required=True, help="a corpus directory or a single .rq file")
    r.add_argument("--repeats", type=int, default=3)
    r.add_argument("--only", help="comma-separated query ids")
    r.add_argument("--out", help="JSONL file (appended); default results/raw/<date>-<corpus>.jsonl")
    r.add_argument("--interval", type=float, default=10.0, help="minimum seconds between requests to one host")
    r.add_argument("--budget", type=int, default=2000, help="maximum requests in this run")
    r.add_argument("--lag-every", type=int, default=20, help="measure update lag every N queries (0 = never)")
    r.add_argument("--seed", type=int, default=None, help="seed for the randomized order (recorded in the notes)")
    r.add_argument("--summary", action="store_true", help="print the comparison table at the end")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("compare", help="classify v1/v2 pairs in a results file")
    c.add_argument("results")
    c.add_argument("--csv", help="also write a per-query CSV")
    c.set_defaults(func=cmd_compare)

    l = sub.add_parser("lag", help="measure update lag once")
    l.add_argument("--endpoints", default="v1-main,v2-main,v1-scholarly,v2-scholarly")
    l.add_argument("--interval", type=float, default=10.0)
    l.set_defaults(func=cmd_lag)

    s = sub.add_parser("sentinel", help="the availability and freshness loop (G2, G3)")
    s.add_argument("--corpus", default="corpora/c6-sentinels")
    s.add_argument("--endpoints", default="v1-main,v2-main,v1-scholarly,v2-scholarly")
    s.add_argument("--interval", type=float, default=600.0, help="seconds between cycles")
    s.add_argument("--min-gap", type=float, default=10.0, help="minimum seconds between requests to one host")
    s.add_argument("--hours", type=float, default=24.0)
    s.add_argument("--out")
    s.set_defaults(func=cmd_sentinel)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except EtiquetteError as e:
        print(f"wqm: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
