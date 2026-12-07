# Protocol for agent sessions in this repository

This repository compares the Wikidata Query Service on Blazegraph (v1) and on QLever (v2). The session used read-only connections.

## Tools

- For anything in gdotv, use the **`gdotv-enterprise-local`** MCP server only.
- The four connections are named exactly:
  `WDQS v1 main (Blazegraph)`, `WDQS v1 scholarly (Blazegraph)`, `WDQS v2 main (QLever)`,
  `WDQS v2 scholarly (QLever)`. All four are read-only. Any other connection in the gdotv instance is not
  part of the experiment: leave it alone and do not name it in answers or logs.
- The measurement harness is `python -m wqm` (see README). It needs `WQM_CONTACT` set in the environment;
  never invent a value for it, and ask if it is missing.

## Etiquette towards the public endpoints

- One query at a time. Never run queries in parallel, in loops or on a schedule against any endpoint.
- v1 is under strain: at most one request every 10 seconds to a v1 endpoint, at most one retry of a failed v1
  request, and on HTTP 429 stop querying v1 and report it.
- Outside the four endpoints, the only services to contact are the Wikidata API (read-only, for example
  RecentChanges) and documentation pages.

## Measurement discipline

- Timings seen through gdotv or MCP are **what a user sees**, not measurements. Say so whenever a timing is
  reported. Every number intended for publication comes from the harness.
- To compare the services, run the same query on v1 and v2 back to back and report, for each: rows returned,
  time as seen, and any error message quoted verbatim.
- Never describe a difference as a bug before considering the other explanations: live edits between the two
  requests, stricter standard behavior on v2, the v2 proxy (label service, named subqueries), or a
  result-format difference (`xsd:int` against `xsd:integer`; days against `xsd:dayTimeDuration`).

## Writing queries for these services

- Declare every prefix other than `wd:`, `wdt:`, `wikibase:`, `rdfs:`, `schema:` and `xsd:` explicitly.
- Labels: v2 items may carry both an `en` and a `mul` label, which duplicates rows when both are matched.
  Prefer `en` and fall back to `mul` (for example with two OPTIONALs and COALESCE).

## Recording

- After each scene of a prompt script, append one entry to `sessions/<part>/log.md`: the scene number, the
  time in UTC, the connections used, what was run, and the outcome in one or two sentences. Links into gdotv
  point at a private instance and stay out of the log.
- Save each query worth keeping as `sessions/<part>/queries/<scene>-<short-name>.rq`, with a header comment
  giving the date, the connection and the result (rows and time as seen).
- Do not write data, publish a dashboard or report, or delete anything in gdotv unless the prompt asks for it.
