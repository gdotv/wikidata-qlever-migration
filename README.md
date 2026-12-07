# Wikidata Query Service v1 and v2

On 4 December 2026, we compared Wikimedia's public Blazegraph and QLever services. The 23 feature probes
ran three times on each main endpoint. One probe federated to the scholarly graph. v2 was faster on 10 of
the 13 probes both services answered, and its main graph was fresher at the times we checked. Two probes
returned different results without a warning.

- [Compatibility matrix](results/c1-matrix-2026-12-04.md) and [saved request log](results/raw/2026-12-04-c1-feature-probes.jsonl)
- [SPARQL files for the 23 probes](corpora/c1-feature-probes/)
- [Interactive session excerpts](sessions/part-2/transcript-2026-12-04.md) and [prompt excerpts](prompts/part-2.md)
- [Pilot and spot checks](results/README.md)

## How we measured

The `wqm` harness sent each pair back to back in random order and measured client wall time. It kept
raw and normalized result hashes for tabular responses and response status for RDF queries. Timings
describe the public services, including their hardware, caching, rate limits, and the v2 proxy. We used
Claude Code through gdotv Enterprise's MCP server for the interactive examples. Those timings include
gdotv processing.

Requests used a descriptive User-Agent with a contact address and ran sequentially, at least ten seconds
apart per host. The harness appends a unique query comment to reduce reuse of cached results.

## Inspect the saved run

With Python 3.10 or later, the following command summarizes the recorded requests locally.

```bash
python -m wqm compare results/raw/2026-12-04-c1-feature-probes.jsonl
```

The harness uses only the Python standard library. License: [MIT](LICENSE).
