# Results

Raw results are JSON Lines, one record per request, as written by `wqm` (fields documented in the README).
Interleaved `{"lag": …}` lines carry the update-lag probes. Triage notes and derived tables sit beside the raw files, dated.

```
raw/                         wqm run output, <date>-<corpus>.jsonl
sentinels/                   wqm sentinel output, <date>-sentinels.jsonl
pilot-2026-11-30/            the pilot: hand-run probes and their raw responses (curl, generic User-Agent)
spot-checks-2026-12-03/      feasibility checks for the Part 2 prompts, and the first harness run
```

## Pilot, 30 November 2026

Single runs with curl, before the harness existed. Not benchmark data. v1 answered one query (`q1_label`,
cats count) and then returned HTTP 429 to every request, with `Retry-After: 1000` and the body
"rate-limiting to 1 req / min - this rule was created during active wdqs outage". v2 returned an HTTP response for each probe:

| Probe | v2 outcome |
|---|---|
| `q1_label` label service with fallback | works through the proxy, 0.77 s (v1: works, 16.5 s) |
| `q2_date` date-only `xsd:dateTime` literal | 0 rows, no error, no warning |
| `q3_hint` query hint | runs, hint ignored |
| `q4_mwapi` MWAPI EntitySearch | HTTP 400 `parse_error`: "Unresolved prefixed name: mwapi:search" |
| `q5_around` `wikibase:around` | HTTP 400 `federation_error`: "Endpoint http://wikiba.se/ontology#around is not allowed for query federation." |
| `q6_humans` count of humans | 13,819,000 in 25 ms server time |
| `q7_fresh` update lag | about 20 seconds |

## Spot checks, 3 December 2026

These were single requests made with a script equivalent to the harness client. The queries are in
`spot-checks-2026-12-03/queries/`. v1 answered requests again on this date.

| Query | Endpoint | Outcome (single run, client time) |
|---|---|---|
| `cats.rq` | v1 main | 239, 12.4 s |
| `fresh.rq` | v2 main | lag 25 s; `NOW() - ?modified` returns `PT25.328S` (`xsd:dayTimeDuration`) |
| `fresh_v1.rq` | v1 main | lag about 17 minutes; the same expression returns `0.0118` (days, as a decimal) |
| `topclasses.rq` | v2 main | 15 rows, 0.97 s (server 401 ms); humans 13,821,347 |
| `self.rq`, `engines.rq` | v2 main | WDQS (Q20950365) lists version 2.0.0 and both endpoints, and still records Blazegraph as the software it depends on (P1547) |
| `selfgraph.rq` | v2 main | 21 edges in 33 s: the edge labels were joined through `wikibase:directClaim`, a planner trap (CLAUDE.md) |
| `curie.rq` | v2 main | 9 edges, 0.59 s |
| `peryear.rq` | v2 scholarly | 32 years over 46 million articles, 3.85 s (server 3.26 s) |
| `bast_local.rq` | v2 scholarly | co-authors returned as bare identifiers: people's labels live in the main graph |
| `bast_fed.rq` | v2 scholarly | names fetched from v2 main via SERVICE, 0.61 s; duplicates where an item has both `en` and `mul` labels |
| `recent.rq` | v2 main | 20 items modified in the last 10 minutes, 0.95 s |
| `lexlang.rq` | v2 main | lexemes by language, 0.70 s (German 241,998, English 125,476) |
| `venues.rq` | v2 scholarly | top venues, 1.24 s (names require the main graph) |
| `qlever.rq` | v2 main | HTTP 504 after 60.5 s: an exact-string FILTER over all labels |

`c1-date-probes.jsonl` is the first harness run (seed 20261203): the date-only literal returned **1 row on v1
and 0 rows on v2** (class `different_count`), confirming the silent divergence from both sides; v1 returned a
transient HTTP 502 on the control query.
