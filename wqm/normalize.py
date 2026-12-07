"""Normalize SPARQL JSON results so that v1 and v2 answers can be compared.

The two services return the same data in slightly different forms. Without normalization, almost every
comparison would report a difference that no user would care about. The rules:

- Numeric literals compare by value: v1 types a COUNT as xsd:integer, v2 as xsd:int.
- Date-time literals compare with "Z" and "+00:00" treated alike.
- xsd:string typed literals compare equal to plain literals; language tags compare case-insensitively.
- Blank nodes are relabeled in order of appearance (an approximation of graph isomorphism, sufficient for
  SELECT results, where blank nodes are rare).
- Rows compare as a multiset unless the query orders them (ORDER BY), in which case order matters.
- Variable order is ignored.

The raw hash (no normalization) is kept as well, so "same" and "same after normalization" stay distinct.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation

XSD = "http://www.w3.org/2001/XMLSchema#"
INTEGER_TYPES = {
    XSD + t
    for t in (
        "integer", "int", "long", "short", "byte", "nonNegativeInteger", "positiveInteger",
        "nonPositiveInteger", "negativeInteger", "unsignedLong", "unsignedInt", "unsignedShort", "unsignedByte",
    )
}
DECIMAL_TYPES = {XSD + "decimal", XSD + "double", XSD + "float"}
STRING_TYPE = XSD + "string"
DATETIME_TYPES = {XSD + "dateTime", XSD + "date", XSD + "dateTimeStamp"}


def _number(value: str) -> str | None:
    try:
        d = Decimal(value.strip())
    except (InvalidOperation, AttributeError):
        return None
    if not d.is_finite():
        return str(d)
    # 9 significant decimals: enough to equate "1.0E1" with "10" without hiding real differences.
    return format(round(d, 9).normalize(), "f")


def normalize_term(term: dict | None, bnodes: dict[str, str]) -> list:
    if term is None:
        return ["unbound"]
    kind = term.get("type")
    value = term.get("value", "")
    if kind == "uri":
        return ["uri", value]
    if kind == "bnode":
        return ["bnode", bnodes.setdefault(value, f"b{len(bnodes)}")]
    datatype = term.get("datatype")
    lang = term.get("xml:lang")
    if lang:
        return ["lit", value, "@" + lang.lower()]
    if datatype in INTEGER_TYPES or datatype in DECIMAL_TYPES:
        number = _number(value)
        if number is not None:
            return ["num", number]
    if datatype in DATETIME_TYPES:
        return ["lit", value.replace("+00:00", "Z"), datatype]
    if datatype is None or datatype == STRING_TYPE:
        return ["lit", value]
    return ["lit", value, datatype]


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]


def normalize_result(doc: dict, ordered: bool) -> dict:
    """Summarize a SPARQL JSON result: variables, row count, raw hash and normalized hash."""
    if "boolean" in doc:  # ASK
        value = bool(doc["boolean"])
        return {"kind": "ask", "vars": [], "rows": 1, "raw_hash": _digest(value), "norm_hash": _digest(value)}
    variables = sorted(doc.get("head", {}).get("vars", []))
    bindings = doc.get("results", {}).get("bindings", [])
    raw_rows = [[[v, b.get(v)] for v in variables] for b in bindings]
    bnodes: dict[str, str] = {}
    rows = [[normalize_term(b.get(v), bnodes) for v in variables] for b in bindings]
    if not ordered:
        raw_rows = sorted(raw_rows, key=lambda r: json.dumps(r, sort_keys=True))
        rows = sorted(rows, key=lambda r: json.dumps(r))
    return {
        "kind": "select",
        "vars": variables,
        "rows": len(rows),
        "raw_hash": _digest(raw_rows),
        "norm_hash": _digest(rows),
    }
