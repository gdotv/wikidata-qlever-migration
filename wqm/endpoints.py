"""The four public WDQS endpoints under comparison.

v1 runs on Blazegraph and v2 on QLever. Both are split into a main graph and a scholarly graph
(split live since 9 May 2025). v1 may degrade from February 2027 and is switched off on 30 June 2027.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Endpoint:
    key: str        # short id used in results and on the command line
    service: str    # "v1" or "v2"
    graph: str      # "main" or "scholarly"
    engine: str
    url: str


ENDPOINTS: dict[str, Endpoint] = {
    e.key: e
    for e in (
        Endpoint("v1-main", "v1", "main", "Blazegraph", "https://query.wikidata.org/sparql"),
        Endpoint("v1-scholarly", "v1", "scholarly", "Blazegraph", "https://query-scholarly.wikidata.org/sparql"),
        Endpoint("v2-main", "v2", "main", "QLever", "https://query-next.wikidata.org/sparql"),
        Endpoint("v2-scholarly", "v2", "scholarly", "QLever", "https://query-scholarly-next.wikidata.org/sparql"),
    )
}


def pair(graph: str) -> tuple[Endpoint, Endpoint]:
    """The v1 and v2 endpoints serving the same graph."""
    return ENDPOINTS[f"v1-{graph}"], ENDPOINTS[f"v2-{graph}"]
