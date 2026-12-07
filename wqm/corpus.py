"""Load a query corpus from a directory of .rq files.

A query is either one file, `<id>.rq`, sent unchanged to both services, or a pair of variants,
`<id>.v1.rq` and `<id>.v2.rq`, for features whose syntax differs between the services (a rewrite, or a
federation clause). Metadata sits in header comments of the form `#+ key: value`:

    #+ graph: main            main (default) or scholarly
    #+ feature: label service the feature under test (C1) or the query's origin (other corpora)
    #+ expect: works          the expected behavior on v2: works, proxy, ignored, loud_error,
                              silent_difference, unknown
    #+ result: table          table (default) or graph, for CONSTRUCT and DESCRIBE (compared by status only)
    #+ ordered: true          overrides the ORDER BY detection
    #+ source: <url>          where the query came from
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

HEADER = re.compile(r"^#\+\s*([\w-]+)\s*:\s*(.*?)\s*$")
ORDER_BY = re.compile(r"\border\s+by\b", re.IGNORECASE)


@dataclass
class Query:
    id: str
    corpus: str
    text: dict[str, str]  # service ("v1", "v2") -> query text
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def graph(self) -> str:
        return self.meta.get("graph", "main")

    @property
    def result_kind(self) -> str:
        return self.meta.get("result", "table")

    def ordered(self, service: str) -> bool:
        if "ordered" in self.meta:
            return self.meta["ordered"].lower() == "true"
        body = "\n".join(line for line in self.text[service].splitlines() if not line.lstrip().startswith("#"))
        return bool(ORDER_BY.search(body))


def _headers(text: str) -> dict[str, str]:
    meta = {}
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            meta[m.group(1).lower()] = m.group(2)
    return meta


def load(path: str | Path) -> list[Query]:
    root = Path(path)
    files = sorted(root.glob("*.rq")) if root.is_dir() else [root]
    queries: dict[str, Query] = {}
    for f in files:
        name = f.name[: -len(".rq")]
        service = None
        if name.endswith(".v1") or name.endswith(".v2"):
            name, service = name[:-3], name[-2:]
        text = f.read_text(encoding="utf-8")
        q = queries.setdefault(name, Query(id=name, corpus=root.name if root.is_dir() else root.parent.name, text={}))
        q.meta.update(_headers(text))
        if service:
            q.text[service] = text
        else:
            q.text.setdefault("v1", text)
            q.text.setdefault("v2", text)
    incomplete = [q.id for q in queries.values() if set(q.text) != {"v1", "v2"}]
    if incomplete:
        raise ValueError(f"queries with only one variant in {root}: {', '.join(incomplete)}")
    return list(queries.values())
