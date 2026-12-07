# Part 2 session log

One entry per scene: scene number, time (UTC), connections used, what was run, and the outcome in one or two
sentences. Written by the agent during the session.

## Scene 0, 16:57 UTC

No connection used. `get_gdotv_environment`: gdotv Enterprise, web deployment, MCP App views offered, the
account may add connections. No WDQS connection existed before the session.

## Scene 1, 17:01 to 17:02 UTC

Created the four WDQS connections (Blazegraph connector for v1, QLever for v2), read-only, schema sampling
off. All four tests passed; gdotv's post-save metadata check timed out on v1 main only.

## Scene 2, 17:03 to 17:08 UTC

All four connections. Counts of lexemes, property entities and scholarly articles, v1 and v2 back to back
(`queries/02-count-*.rq`). The split is identical on v1 and v2; v2 was 10 to 20 times faster on the main
graph counts, v1 faster on the 46-million-article count (1.4 s against 2.5 s). One refusal by gdotv's parser
for an undeclared `wikibase:` prefix.

## Scene 3, 17:09 to 17:14 UTC

WDQS v2 main, then WDQS v1 main. Fifteen largest classes (`queries/03-top-classes.rq`): 3.7 s on v2, drawn
as a bar chart; on v1 the same text ended with "The operation timed out." (G1, single run).

## Scene 4, 17:16 to 17:18 UTC

All four connections (`queries/04-lag.rq`), then v1 main and v2 main (`queries/04-lag-expression.rq`). Lag:
v1 main 1,491 s, v2 main 16.6 s, v1 scholarly 2 s, v2 scholarly 27.1 s. `NOW() - ?modified` is an
`xsd:double` of days on v1 and an `xsd:dayTimeDuration` on v2. v2 main's `dateModified` moved back 4 s between
two requests. Three of the lag queries were sent in one batch (different endpoints), against the protocol.

## Scene 5, 17:20 to 17:41 UTC

WDQS v1 main and WDQS v2 main. Date-only literal (`queries/05-date-only.rq`): Einstein on v1, 0 rows on v2,
no warning anywhere. Full literal (`queries/05-full-literal.rq`): Einstein on both. The rewrite with label
OPTIONALs timed out on both. gdotv's sidebar showed v1 main as unreachable (red) at about 17:38.

## Scene 7, about 18:05 to 18:27 UTC

WDQS v2 main. A CONSTRUCT drew 23 vertices and 21 edges (queries/07-graph.rq). The WDQS item still
named Blazegraph. A variable-predicate SELECT hit QLever’s memory limit (72.6 GB requested, HTTP 500).

## Scene 9, 22:28 to 22:49 UTC

WDQS v1 main and WDQS v2 main. Draft report "Is this item current on this service?" on each
(`queries/09-report-item-current.rq`). Five items edited 22:25 to 22:33 (RecentChanges, read-only): v2 held the
current revision of all five, v1 of three. The first pair of report runs was sent in one batch.

## Scene 11, 22:56 to 23:17 UTC

Harness, all v1 and v2 main and scholarly endpoints as the probes require, 138 requests, seed 20261207
(`results/raw/2026-12-04-c1-feature-probes.jsonl`). Matrix in `results/c1-matrix-2026-12-04.md`: works 11,
proxy 1, ignored 1, loud error 8, silent difference 2. Named subqueries failed on v2 (expected: proxy).

## Scene 12, after 23:17 UTC

The saved results favored v2 on response time and main-graph freshness in this sample. Two probes changed
their results without a warning.
