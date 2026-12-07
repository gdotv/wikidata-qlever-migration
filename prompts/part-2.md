# Prompts from the 4 December 2026 session

Prompt excerpts from the WDQS comparison in Claude Code and gdotv Enterprise. Omissions are marked […].

## Scene 0: the environment

```text
We are about to run an experiment comparing the two generations of the Wikidata Query Service. Before we
start, […] use the gdotv-enterprise-local MCP
server to tell me which gdotv this is, how it is deployed, and what my role allows me to do.
```

## Scene 1: four connections, nothing but the URL

```text
Add four read-only SPARQL connections in gdotv, named exactly as CLAUDE.md lists them:

- WDQS v1 main (Blazegraph): https://query.wikidata.org/sparql
- WDQS v1 scholarly (Blazegraph): https://query-scholarly.wikidata.org/sparql
- WDQS v2 main (QLever): https://query-next.wikidata.org/sparql
- WDQS v2 scholarly (QLever): https://query-scholarly-next.wikidata.org/sparql

Use the Blazegraph connector for v1 and the QLever connector for v2. Test each one before saving it, leave
schema discovery switched off (these graphs hold billions of triples), and finish with a table of what you
created and how each test went.
```

## Scene 2: what each graph holds

```text
For each of the four connections, count three things: lexemes (a ontolex:LexicalEntry), property entities
(a wikibase:Property), and items that are instances of scholarly article (wdt:P31 wd:Q13442814). Run each
count on v1 and v2 back to back. Present one table with the counts, the time each took as seen through gdotv,
and any error. If v1 refuses or times out, record that rather than retrying more than once. Then explain in
two or three sentences what the table shows about the graph split.
```

## Scene 3: the largest classes, live (G1)

```text
Which classes have the most instances in Wikidata at this moment? On WDQS v2 main, count instances per class
(wdt:P31) and show the fifteen largest as a bar chart, with English labels. Then send exactly the same query
once to WDQS v1 main and report what happens, quoting any error verbatim. State which goal […]
this bears on, and why a single run cannot settle it.
```

## Scene 4: how far behind is each service? (G3)

```text
How far behind Wikidata is each of the four services right now? Use the schema:dateModified of
<http://www.wikidata.org> on every connection and report the lag in seconds, measured against the current
time in UTC. Then run SELECT (NOW() - ?modified AS ?lag) on v1 main and v2 main and explain any difference
in the type of value the two services return.
```

## Scene 5: the silent divergence (G4)

```text
Find the physicists (wdt:P106 wd:Q169470) born on 14 March 1879, using exactly this filter on the date of
birth (wdt:P569):

FILTER(?born = "1879-03-14"^^xsd:dateTime)

Run the query on WDQS v1 main and WDQS v2 main and open each result in a gdotv query tab. If the results
differ, explain why with reference to the SPARQL 1.1 and XML Schema specifications, and say whether either
service warned about it. Then rewrite the filter so that it returns the same rows on both services, and show
that it does.
```

## Scene 7: the query service, as Wikidata describes it

```text
Draw a graph of how Wikidata describes its own query service, using WDQS v2 main. Include the parts listed on
the Wikidata Query Service item (Q20950365, has part P527), the software it depends on (P1547), and, for both
Blazegraph (Q20127748) and QLever (Q111016295), their developers (P178) and programming language (P277). Use a
SELECT that returns source, edge and target with labels, write the edge labels as literals, and keep it to
about 20 edges. Then tell me what this graph says about the migration.
```

## Scene 9: is this item current? (G3, per item)

```text
Create a report called "Is this item current on this service?" on both WDQS v1 main and WDQS v2 main. It
takes one parameter, an item IRI (default wd:Q42), and returns the item's schema:version (the revision id) and
schema:dateModified. Then take five items edited in the last ten minutes from the Wikidata RecentChanges API
(read-only), run the report for each on both services, and compare the revision each service holds with the
current revision. Present the result as a table.
```

## Scene 11: the compatibility matrix, measured (G4)

```text
Run the C1 feature probes with the harness, three repeats each, with a recorded seed:

python -m wqm run --corpus corpora/c1-feature-probes --repeats 3 --seed 20261207 --summary

Run it in the background and tell me when it has finished. Then turn the summary into a compatibility matrix:
one row per feature, with v1's outcome, v2's outcome, the difference class, and a classification from
[…] (works, proxy, ignored, loud error, silent difference). Save the matrix as
results/c1-matrix-<date>.md.
```

## Scene 12: an early verdict

```text
Using only what we observed in this session and the harness results, write an early assessment against the
six goals […]. For each goal give the evidence, an early verdict (supported, not yet
supported, contradicted, or not testable yet) […].
Keep it to one table and one short paragraph.
```
