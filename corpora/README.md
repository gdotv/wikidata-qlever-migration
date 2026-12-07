# SPARQL queries

[C1](c1-feature-probes/) contains the 23 feature probes and controls from 4 December 2026.
The [results matrix](../results/c1-matrix-2026-12-04.md) reports the response to each.

The harness sends an `.rq` file to both services unless the query has `.v1.rq` and `.v2.rq` variants.
Header comments identify the target graph, feature, and expected behavior. The federation probe uses
variants to address the corresponding scholarly endpoint from each main endpoint.
