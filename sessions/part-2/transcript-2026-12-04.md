# Part 2 session transcript, 4 December 2026

Selected excerpts from a Claude Code session (Claude Opus 5.5) in VS Code using gdotv Enterprise's MCP server.
The prompts are quoted with omissions marked […]. Interactive timings include gdotv processing.
The paired request measurements are in [results](../../results/README.md).

## Scene 0: the environment

**Prompt**

> We are about to run an experiment comparing the two generations of the Wikidata Query Service. Before we
> start, […] use the gdotv-enterprise-local MCP
> server to tell me which gdotv this is, how it is deployed, and what my role allows me to do.

**Tool call:** `get_gdotv_environment`.

**Answer**

This is **gdotv Enterprise**, in the web deployment mode: a shared gdotv server that this client reaches over
HTTP. Connection attempts start from that server, not from the client's computer, so `localhost` names the
server itself and is refused, and file paths are read from the server's filesystem. Credentials for cloud
databases come from static keys, assumed roles or the server's own service identity; there are no CLI logins
on a server. None of this matters for WDQS, whose endpoints are public HTTPS URLs with no authentication.

**What the role allows.** The account is an admin on the one connection that exists today, which is not part
of this experiment, and it may add connections. An admin can browse dashboards, reports and schemas, run its
own queries, create, edit and publish dashboards and reports, and write data where a connection allows writes
through MCP. The four WDQS connections will be read-only, so the last right does not apply here.

**In-chat views.** The server offers MCP App views (`mcpApps: true`): graph previews, charts and dashboard
panels drawn in the chat. Whether this client draws them will show at the first chart (scene 3); each view
also comes with an "Open in gdotv" link, and the screenshots of this session are taken in gdotv itself.

The session used read-only WDQS connections and a one-request-at-a-time protocol.

## Scene 1: four connections, nothing but the URL

**Prompt**

> Add four read-only SPARQL connections in gdotv, named exactly as CLAUDE.md lists them:
>
> - WDQS v1 main (Blazegraph): https://query.wikidata.org/sparql
> - WDQS v1 scholarly (Blazegraph): https://query-scholarly.wikidata.org/sparql
> - WDQS v2 main (QLever): https://query-next.wikidata.org/sparql
> - WDQS v2 scholarly (QLever): https://query-scholarly-next.wikidata.org/sparql
>
> Use the Blazegraph connector for v1 and the QLever connector for v2. Test each one before saving it, leave
> schema discovery switched off (these graphs hold billions of triples), and finish with a table of what you
> created and how each test went.

**Tool calls:** `list_database_types`; then, for v1 main, v2 main, v1 scholarly and v2 scholarly in that
order, `test_connection_settings` and `create_connection` with a draft of the form
`{variant: "Blazegraph" | "QLever", url, name, description, enforceReadOnly: true, proactiveDataDrivenDiscovery: false}`.

**Answer**

| Connection | Connector | Endpoint | Test | Saved as |
|---|---|---|---|---|
| WDQS v1 main (Blazegraph) | Blazegraph | `https://query.wikidata.org/sparql` | Passed | Read-only, no schema sampling |
| WDQS v2 main (QLever) | QLever | `https://query-next.wikidata.org/sparql` | Passed | Read-only, no schema sampling |
| WDQS v1 scholarly (Blazegraph) | Blazegraph | `https://query-scholarly.wikidata.org/sparql` | Passed | Read-only, no schema sampling |
| WDQS v2 scholarly (QLever) | QLever | `https://query-scholarly-next.wikidata.org/sparql` | Passed | Read-only, no schema sampling |

Each draft held nothing but the endpoint URL, a name, the read-only flag (`enforceReadOnly`) and schema
sampling switched off. gdotv derived the host, port 443, TLS and the `/sparql` path from the URL itself. All
four auto-detection tests passed with no failures or warnings, and no credential or further setting was
needed. One detail: the metadata check gdotv runs after saving reported "request timed out" on WDQS v1 main
and completed on the other three. The connection test itself had passed, so this is not a failure, but it is
the first sign of v1's slower responses. The tests were run one at a time, alternating v1 and v2, so the two
v1 endpoints were never contacted back to back.

Screenshot: `screenshots/01-connections-gdotv.png`.

## Scene 2: what each graph holds

**Prompt**

> For each of the four connections, count three things: lexemes (a ontolex:LexicalEntry), property entities
> (a wikibase:Property), and items that are instances of scholarly article (wdt:P31 wd:Q13442814). Run each
> count on v1 and v2 back to back. Present one table with the counts, the time each took as seen through gdotv,
> and any error. If v1 refuses or times out, record that rather than retrying more than once. Then explain in
> two or three sentences what the table shows about the graph split.

**Tool calls:** twelve `execute_query` calls, one at a time, in the order v1 main, v2 main, v1 scholarly,
v2 scholarly for each count (queries in `queries/02-count-*.rq`). The first property count, without a
`PREFIX wikibase:` line, was refused; it was re-run with the prefix declared.

**Answer**

Times are as seen through gdotv (`executionTimeMs`), single runs: what a user sees, not measurements.

| Connection | Lexemes | Property entities | Scholarly articles (P31 Q13442814) |
|---|---|---|---|
| WDQS v1 main (Blazegraph) | 1,776,900 (11.5 s) | 14,108 (13.1 s) | 0 (5.7 s) |
| WDQS v2 main (QLever) | 1,776,923 (1.1 s) | 14,108 (0.7 s) | 0 (2.5 s) |
| WDQS v1 scholarly (Blazegraph) | 0 (0.6 s) | 0 (0.6 s) | 46,016,260 (1.4 s) |
| WDQS v2 scholarly (QLever) | 0 (1.0 s) | 0 (1.0 s) | 46,016,271 (2.5 s) |

No count failed or timed out on either service. One request was refused before it reached a service: the
first property count, written without a `PREFIX wikibase:` declaration, came back at once with "Line 1,
column 54: Unresolved prefixed name: wikibase:Property". The line and column point to gdotv's own parser,
which does not assume WDQS's predefined prefixes, rather than to Blazegraph. With the prefix declared, the
same count ran on all four connections.

**What the table shows about the split.** The split is clean, and identical on both generations. The main
graphs hold every lexeme and every property entity and not one item typed as a scholarly article; the
scholarly graphs hold the 46 million articles and no lexemes or property entities at all, so even the label of
a property used on an article lives on the other side of the split. The small differences between v1 and v2
(23 lexemes and 11 articles more on v2) are consistent with live edits and v1's update lag, which scene 4
measures directly.

The timings do not point one way. v2 was ten to twenty times faster on the two counts over the main graph,
but v1 counted 46 million articles on the scholarly graph in 1.4 seconds against v2's 2.5: a count over a
single triple pattern is one that Blazegraph can answer from its index statistics. This bears on G1: v2 is
not faster on every query, which is why G1 is decided over medians of paired runs on whole corpora, not on
any one count.

## Scene 3: the largest classes, live (G1)

**Prompt**

> Which classes have the most instances in Wikidata at this moment? On WDQS v2 main, count instances per class
> (wdt:P31) and show the fifteen largest as a bar chart, with English labels. Then send exactly the same query
> once to WDQS v1 main and report what happens, quoting any error verbatim. State which goal […]
> this bears on, and why a single run cannot settle it.

**Tool calls:** `execute_query` on WDQS v2 main (`queries/03-top-classes.rq`), `get_query_result` for rows 11
to 15, `show_mcp_query_result_chart` (Bar) from the cached result; `execute_query` with the same text on WDQS
v1 main.

**Answer**

**v2 main** returned the fifteen largest classes in **3.7 s** as seen through gdotv:

| Class | Instances |
|---|---|
| human | 13,822,499 |
| Wikimedia category | 5,892,269 |
| taxon | 3,855,156 |
| star | 3,281,332 |
| galaxy | 2,094,447 |
| Wikimedia disambiguation page | 1,540,981 |
| type of chemical entity | 1,280,381 |
| gene | 1,225,236 |
| painting | 1,089,244 |
| protein | 1,021,464 |
| version, edition or translation | 873,065 |
| Wikimedia template | 830,304 |
| street | 729,801 |
| family name | 706,076 |
| encyclopedia article | 695,741 |

Humans numbered 13,821,347 in the spot check of 3 December, 1,152 fewer than today. The bar chart was drawn
from the same result. Scholarly articles do not appear: they live in the other graph.

**v1 main**, the same query sent once: **no result**. The error, verbatim: "The operation timed out." It does
not say whether WDQS's own 60-second limit or gdotv's client timeout ended the request, and it was not
retried.

The class aggregate was an interactive comparison. Its timeout is separate from the harness results.

Screenshot: `screenshots/03-top-classes-chart.png`.

## Scene 4: how far behind is each service? (G3)

**Prompt**

> How far behind Wikidata is each of the four services right now? Use the schema:dateModified of
> <http://www.wikidata.org> on every connection and report the lag in seconds, measured against the current
> time in UTC. Then run SELECT (NOW() - ?modified AS ?lag) on v1 main and v2 main and explain any difference
> in the type of value the two services return.

**Tool calls:** `execute_query` with `queries/04-lag.rq` on v1 main, then on v2 main, v1 scholarly and v2
scholarly (these three sent in one batch, not one at a time: the servers' `NOW()` values show they ran two
to three seconds apart, each on a different endpoint); `execute_query` with `queries/04-lag-expression.rq` on
v1 main, then v2 main.

**Answer**

Lag is each service's `schema:dateModified` subtracted from the same server's `NOW()`, in the same row, so the
clock is the server's own.

| Service | `schema:dateModified` | Server `NOW()` (UTC) | Lag |
|---|---|---|---|
| WDQS v1 main | 16:51:30 | 17:16:21 | **1,491 s** (24 min 51 s) |
| WDQS v2 main | 17:16:09 | 17:16:25.561 | **16.6 s** |
| WDQS v1 scholarly | 17:16:26 | 17:16:28 | **2 s** |
| WDQS v2 scholarly | 17:16:03 | 17:16:30.100 | **27.1 s** |

**The expression `NOW() - ?modified`**, about a minute later:

| Service | `?modified` | `?lag` as returned | Datatype | In seconds |
|---|---|---|---|---|
| v1 main | 17:00:40 | `0.011134259259259259` | `xsd:double` | 962 |
| v2 main | 17:16:05 | `PT42.552S` | `xsd:dayTimeDuration` | 42.6 |

**Why the types differ.** SPARQL 1.1 defines `-` only for numeric operands; subtracting one `xsd:dateTime`
from another is an extension in both engines. QLever follows XPath and XQuery Functions and Operators
(`op:subtract-dateTimes`), which returns an `xsd:dayTimeDuration`; Blazegraph returns a number of days as an
`xsd:double`. Neither service warned. For a migrating user this is a result-format difference that can turn
into a silent one: a v1 query that filters on the difference as a number, for example
`FILTER(NOW() - ?date < 1)`, compares a duration with a number on v2, which is a type error, so the filter
would drop every row without an error. That is an expectation, not an observation; the C1 probe
`14-date-arithmetic` tests it in scene 11.

**Two further observations, both single samples.** Within about a minute, v1 main's `dateModified` jumped
forward by more than nine minutes (16:51:30 to 17:00:40): consistent with updates applied in batches, or with
two requests answered by different servers. v2 main's moved *back* by four seconds between two requests a
minute apart (17:16:09, then 17:16:05), which can only happen if the two requests were answered by copies at
different positions in the update stream, consistent with several servers behind a load balancer. Lag is
therefore a property of whichever server answers, which is why G3 uses sentinels every 10 minutes over 28 days
rather than any single reading. `dateModified` also advances only when an edit to that graph is applied, so
on a graph with few edits a large reading can mean an idle graph rather than a stale one; on the main graph,
with edits every second, it is close to the true staleness.

**Bearing on G3 (freshness):** in this snapshot v2 main was 16.6 to 42.6 seconds behind and v1 main 16 to 25
minutes, the direction G3 predicts, but it is a snapshot, not the 28-day median the hypothesis is tested on.

Screenshots: `screenshots/04-lag-v1.png`, `screenshots/04-lag-v2.png`.

## Scene 5: the silent divergence (G4)

**Prompt**

> Find the physicists (wdt:P106 wd:Q169470) born on 14 March 1879, using exactly this filter on the date of
> birth (wdt:P569):
>
> FILTER(?born = "1879-03-14"^^xsd:dateTime)
>
> Run the query on WDQS v1 main and WDQS v2 main and open each result in a gdotv query tab. If the results
> differ, explain why with reference to the SPARQL 1.1 and XML Schema specifications, and say whether either
> service warned about it. Then rewrite the filter so that it returns the same rows on both services, and show
> that it does.

The agent ran the date-only query on both services. The full-date rewrite with label lookups timed out
on both. The [rewrite without the label lookups](queries/05-full-literal.rq) completed on both.

**Answer**

**The filter as given**, `FILTER(?born = "1879-03-14"^^xsd:dateTime)`:

| Service | Rows | Time as seen | Error or warning |
|---|---|---|---|
| WDQS v1 main | 1: Albert Einstein (Q937), born `1879-03-14T00:00:00Z` | 15.3 s | none |
| WDQS v2 main | 0 | 2.5 s | none; QLever's response carries `"warnings": [ ]` |

**Why they differ.** XML Schema 1.1 Part 2 defines the lexical space of `xsd:dateTime` as a date *and* a time
(`yyyy-mm-ddThh:mm:ss`, with an optional fraction and time zone). `"1879-03-14"` is a valid `xsd:date` but not
a valid `xsd:dateTime`, so `"1879-03-14"^^xsd:dateTime` is an *ill-typed literal* in the sense of RDF 1.1
Concepts: it has no value. In SPARQL 1.1, `=` on two literals that cannot be compared by value and are not the
same RDF term raises a type error (RDFterm-equal, section 17.4.1.7), and a FILTER whose expression raises an
error eliminates the solution (section 17.2). Zero rows is therefore what the standard prescribes. Blazegraph
is lenient: it reads the date-only form as midnight and compares by value. RDF 1.1 allows, but does not
require, a warning for an ill-typed literal, and none was given: not by Blazegraph, not by QLever, and not by
gdotv's own lint.

**The rewrite**, `FILTER(?born = "1879-03-14T00:00:00Z"^^xsd:dateTime)` with the full lexical form, returns
**the same row on both**: Q937, born `1879-03-14T00:00:00Z`, in 1.9 s on v2 and 56.0 s on v1 (as seen).

The pilot had already shown the silent difference. The harness recorded it in all three pairs.

Screenshots: `screenshots/05-v1-einstein.png`, `screenshots/05-v2-empty.png`, `screenshots/05-v2-json.png`.

## Scene 7: the query service, as Wikidata describes it

**Prompt**

> Draw a graph of how Wikidata describes its own query service, using WDQS v2 main. Include the parts listed on
> the Wikidata Query Service item (Q20950365, has part P527), the software it depends on (P1547), and, for both
> Blazegraph (Q20127748) and QLever (Q111016295), their developers (P178) and programming language (P277). Use a
> SELECT that returns source, edge and target with labels, write the edge labels as literals, and keep it to
> about 20 edges. Then tell me what this graph says about the migration.

The agent used [a CONSTRUCT query](queries/07-graph.rq) to draw 23 vertices and 21 edges. A separate
variable-predicate SELECT returned HTTP 500 from v2: "Tried to allocate 72.6 GB, but only 62.4 GB were
available". The WDQS item (Q20950365) listed version 2.0.0 and still named Blazegraph in its sole
P1547 statement. QLever was a separate component in this view.

Screenshot: [WDQS graph](screenshots/07-graph.png).

## Scene 9: is this item current? (G3, per item)

**Prompt**

> Create a report called "Is this item current on this service?" on both WDQS v1 main and WDQS v2 main. It
> takes one parameter, an item IRI (default wd:Q42), and returns the item's schema:version (the revision id) and
> schema:dateModified. Then take five items edited in the last ten minutes from the Wikidata RecentChanges API
> (read-only), run the report for each on both services, and compare the revision each service holds with the
> current revision. Present the result as a table.

**Tool calls:** `create_report` on v2 main and on v1 main (`queries/09-report-item-current.rq`); `run_report`
with the default on v2. RecentChanges (read-only, descriptive User-Agent): one page of 500 edits covered only
76 seconds, so the newest edit nearest to 0, 2.5, 5, 7.5 and 10 minutes back was taken instead. `run_report`
for each item on v2 then v1 (the first pair sent in one batch, to different hosts; the other eight singly).
The current revisions and the items' types from the API (`prop=revisions`, `wbgetentities`).

**Answer**

Created **"Is this item current on this service?"** as a private draft report on **WDQS v1 main** and on
**WDQS v2 main**: one parameter, `item` (an IRI, default `wd:Q42`), returning `schema:version` (the revision
id) and `schema:dateModified`. With the default on v2 it returned Q42's revision 2575435918 of 27 November.

**Five items from RecentChanges.** Wikidata was taking about 6.6 item edits a second at that moment; the
newest edit nearest to 0, 2.5, 5, 7.5 and 10 minutes before 22:33:09 UTC was taken.

| Item | Current revision on wikidata.org | WDQS v2 main | WDQS v1 main |
|---|---|---|---|
| Q91783932 | 2577892508, 22:33:09 | **current** | 2330101059 (25 March 2025): **behind** |
| Q72699435, Library of Marcigny | 2577891424, 22:30:39 | **current** | 2171730771 (3 June 2024): **behind** |
| Q64160224, archives municipales de Riedisheim | 2577890475, 22:28:09 | **current** | **current** |
| Q142384687, ARXIBALD | 2577890001, 22:26:56 | **current** | **current** |
| Q64160058, archives municipales de Saint-Pierre | 2577889482, 22:25:39 | **current** | **current** |

The reports ran in pairs, v2 then v1, between about 22:34 and 22:44 UTC; the current revisions were read from
the API at 22:45:36. Item 5 had been edited again after the RecentChanges sample, and both services held that
later revision.

v2 returned current revisions for all five items. v1 was current for three and returned older revisions
for the other two.

Screenshot: `screenshots/09-report.png`.

## Scene 11: the compatibility matrix, measured (G4)

**Prompt**

> Run the C1 feature probes with the harness, three repeats each, with a recorded seed:
>
> python -m wqm run --corpus corpora/c1-feature-probes --repeats 3 --seed 20261207 --summary
>
> Run it in the background and tell me when it has finished. Then turn the summary into a compatibility matrix:
> one row per feature, with v1's outcome, v2's outcome, the difference class, and a classification from
> […] (works, proxy, ignored, loud error, silent difference). Save the matrix as
> results/c1-matrix-<date>.md.

**Tool calls:** the harness in the background, from the terminal, with `WQM_CONTACT` set (no gdotv queries
while it ran); the raw records read for error messages and per-repeat outcomes; the matrix written to
`results/c1-matrix-2026-12-04.md`.

**Answer**

The run finished in 21 minutes (22:56:38 to 23:17:48 UTC): 23 probes, 3 repeats, 138 requests, seed
20261207, raw records in `results/raw/2026-12-04-c1-feature-probes.jsonl`. The matrix is in
`results/c1-matrix-2026-12-04.md`; in summary:

| Classification (v2) | Features |
|---|---|
| **Works** (11) | `rdfs:label` control, plain subquery, full `xsd:dateTime` literal, `geof:distance`, `DESCRIBE`, `CONSTRUCT`, lexemes, federation across the split, `wdt:P279*`, `FILTER EXISTS`, `mul` labels |
| **Proxy** (1) | label service with `[AUTO_LANGUAGE],mul,en` fallback: 239 rows on both |
| **Ignored** (1) | query hint `hint:optimizer "None"`: identical result |
| **Loud error** (8) | MWAPI, `wikibase:around`, `wikibase:box`, `bd:sample`, GAS: HTTP 400 "Endpoint … is not allowed for query federation."; `wikibase:decodeUri`, `wikibase:isSomeValue`: "Function … is currently not supported by QLever."; **named subqueries** (`WITH … AS %name`): HTTP 400 parse error, "Encountered "WITH" at line 50" |
| **Silent difference** (2) | date-only `xsd:dateTime` literal (1 row on v1, 0 on v2, no warning); `NOW()` minus a date (days as `xsd:double` against `xsd:dayTimeDuration`) |

The named-subquery probe failed at WITH in all three v2 requests. The plain subquery ran in 0.68 s on
v2 and timed out in all three v1 requests. Seven tabular comparisons agreed, including the federation
pair. The two RDF probes returned successful responses on both services.

The median client time for successful requests was 1,225 ms on v1 and 568 ms on v2. During the three
main-graph lag probes, v1 ranged from 106 to 958 s and v2 from 15.5 to 22.7 s.

## Scene 12: an early verdict

**Prompt**

> Using only what we observed in this session and the harness results, write an early assessment against the
> six goals […]. For each goal give the evidence, an early verdict (supported, not yet
> supported, contradicted, or not testable yet) […].
> Keep it to one table and one short paragraph.

The saved harness results show that v2 was faster on 10 of the 13 probes both services answered.
The median v2/v1 time ratio was 0.69. Three of 69 v1 requests timed out, compared with zero of 69 on v2.
The two silent differences concerned the date-only filter and the result type of date subtraction.
