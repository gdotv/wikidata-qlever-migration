"""A SPARQL client that follows Wikimedia's etiquette.

- A descriptive User-Agent with a contact, as the Wikimedia User-Agent policy asks
  (https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy). The contact comes from
  the WQM_CONTACT environment variable and the client refuses to send anything without it.
- One request at a time, at least `min_interval_s` apart per host.
- HTTP 429 honored: the client waits for Retry-After (up to `max_retry_after_s`) and retries a bounded number
  of times, otherwise records the request as rate limited.
- A per-run request budget, and a stop after repeated server errors.
- POST requests with a unique comment appended, so neither service answers from its result cache.
"""

from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import __version__

DEFAULT_TIMEOUT_S = 65.0  # both services stop a query at 60 seconds
REPO_URL = "https://github.com/gdotv/wikidata-qlever-migration"


class EtiquetteError(RuntimeError):
    """Raised when a request would break the etiquette rules above."""


def user_agent() -> str:
    contact = os.environ.get("WQM_CONTACT", "").strip()
    if not contact:
        raise EtiquetteError(
            "Set WQM_CONTACT to an email address or URL where Wikimedia operators can reach you, "
            "for example: export WQM_CONTACT=you@example.org (see README, Etiquette)."
        )
    return f"wikidata-qlever-migration/{__version__} ({REPO_URL}; {contact}) python-urllib"


def excerpt(body: bytes, limit: int = 300) -> str:
    """The start and the end of a response body, `limit` bytes of each.

    Both are kept because the two engines put the useful part at opposite ends: QLever's JSON error starts with
    the message, while Blazegraph echoes the query first and puts the exception after it.
    """
    if len(body) <= 2 * limit:
        return body.decode("utf-8", errors="replace")
    head = body[:limit].decode("utf-8", errors="replace")
    tail = body[-limit:].decode("utf-8", errors="replace")
    return f"{head} [... {len(body) - 2 * limit} bytes ...] {tail}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass
class Response:
    endpoint_url: str
    run_id: str
    started_at: str
    wall_ms: float
    status: int | None
    content_type: str
    body: bytes
    headers: dict[str, str]
    error_class: str | None  # None, rate_limited, http_4xx, http_5xx, timeout, network
    attempts: int = 1

    @property
    def ok(self) -> bool:
        return self.error_class is None

    def json(self) -> dict | None:
        try:
            return json.loads(self.body)
        except (ValueError, UnicodeDecodeError):
            return None

    def server_ms(self) -> float | None:
        """Server-side query time where the service reports one (v2: meta.query-time-ms)."""
        doc = self.json()
        if isinstance(doc, dict):
            meta = doc.get("meta")
            if isinstance(meta, dict) and meta.get("query-time-ms") is not None:
                return float(meta["query-time-ms"])
        return None

    def first_solution_ms(self) -> float | None:
        """v1 reports the time to the first solution only, which is not comparable with v2's total time."""
        value = self.headers.get("x-first-solution-millis")
        return float(value) if value else None

    def error_excerpt(self, limit: int = 300) -> str | None:
        if self.ok:
            return None
        return excerpt(self.body, limit)


@dataclass
class PoliteClient:
    min_interval_s: float = 10.0
    timeout_s: float = DEFAULT_TIMEOUT_S
    max_retries_429: int = 2
    max_retry_after_s: float = 1800.0
    budget: int = 2000
    max_consecutive_5xx: int = 5
    _last: dict[str, float] = field(default_factory=dict)
    _sent: int = 0
    _consecutive_5xx: int = 0

    def _wait_turn(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            delay = self.min_interval_s - (time.monotonic() - last)
            if delay > 0:
                time.sleep(delay)

    def query(self, endpoint_url: str, query: str, accept: str = "application/sparql-results+json") -> Response:
        agent = user_agent()
        host = urllib.parse.urlparse(endpoint_url).netloc
        attempts = 0
        while True:
            if self._sent >= self.budget:
                raise EtiquetteError(f"request budget of {self.budget} reached; stopping")
            if self._consecutive_5xx >= self.max_consecutive_5xx:
                raise EtiquetteError(f"{self._consecutive_5xx} server errors in a row; stopping")
            self._wait_turn(host)
            attempts += 1
            response = self._send(endpoint_url, query, accept, agent)
            response.attempts = attempts
            self._sent += 1
            self._last[host] = time.monotonic()
            self._consecutive_5xx = self._consecutive_5xx + 1 if response.error_class == "http_5xx" else 0
            if response.error_class != "rate_limited" or attempts > self.max_retries_429:
                return response
            retry_after = _retry_after_s(response.headers.get("retry-after"))
            if retry_after is None or retry_after > self.max_retry_after_s:
                return response
            time.sleep(retry_after)

    def _send(self, endpoint_url: str, query: str, accept: str, agent: str) -> Response:
        run_id = str(uuid.uuid4())
        text = f"{query.rstrip()}\n# wqm run {run_id}\n"
        request = urllib.request.Request(
            endpoint_url,
            data=urllib.parse.urlencode({"query": text}).encode(),
            method="POST",
            headers={
                "User-Agent": agent,
                "Accept": accept,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        started_at = now_iso()
        t0 = time.monotonic()
        status: int | None = None
        body = b""
        headers: dict[str, str] = {}
        error_class: str | None = None
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as r:
                status, body = r.status, r.read()
                headers = {k.lower(): v for k, v in r.headers.items()}
        except urllib.error.HTTPError as e:
            status = e.code
            headers = {k.lower(): v for k, v in (e.headers or {}).items()}
            try:
                body = e.read()
            except Exception:  # noqa: BLE001 - a broken error body must not lose the status
                body = b""
        except (TimeoutError, socket.timeout):
            error_class = "timeout"
        except urllib.error.URLError as e:
            error_class = "timeout" if isinstance(e.reason, (TimeoutError, socket.timeout)) else "network"
        wall_ms = (time.monotonic() - t0) * 1000
        if error_class is None and status is not None and status >= 400:
            error_class = _classify_http_error(status, body, wall_ms)
        return Response(
            endpoint_url=endpoint_url,
            run_id=run_id,
            started_at=started_at,
            wall_ms=round(wall_ms, 1),
            status=status,
            content_type=headers.get("content-type", ""),
            body=body,
            headers=headers,
            error_class=error_class,
        )


def _classify_http_error(status: int, body: bytes, wall_ms: float) -> str:
    """A server-side timeout arrives as an HTTP error on both services (v1: a 500 carrying a Java
    TimeoutException; v2: a 504 from the gateway, or QLever's own timeout message), so it is told apart
    from other errors by status, body and elapsed time."""
    if status == 429:
        return "rate_limited"
    text = body[:4000].decode("utf-8", errors="replace").lower()
    if status == 504 or "timeoutexception" in text or "timed out" in text or ("timeout" in text and wall_ms > 55_000):
        return "timeout"
    return "http_5xx" if status >= 500 else "http_4xx"


def _retry_after_s(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None
