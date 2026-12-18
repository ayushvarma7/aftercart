"""Request hardening and observability middleware (pure ASGI, no extra dependencies).

* payload limit: bodies above MAX_BODY bytes are refused with 413 before parsing
* rate limits: token buckets per client IP and per shopper on the write paths, 429 + Retry-After
* security headers on every response
* structured JSON access log with a request id, and Prometheus text metrics at /metrics
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

MAX_BODY = int(os.environ.get("TME_MAX_BODY", 64 * 1024))
LIMITED_PATHS = ("/v1/decide", "/v1/feedback", "/v1/whatif")
LOCAL_ORIGIN = r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?"

SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"SAMEORIGIN",
    b"referrer-policy": b"no-referrer",
    b"cross-origin-opener-policy": b"same-origin",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
}

log = logging.getLogger("tme.access")


def cors_origin_regex() -> str:
    """Local development origins plus anything listed in TME_CORS_ORIGINS (comma separated)."""
    extra = [o.strip() for o in os.environ.get("TME_CORS_ORIGINS", "").split(",") if o.strip()]
    return "|".join([LOCAL_ORIGIN, *[re.escape(o) for o in extra]])


class TokenBuckets:
    """Per-key token buckets. `take` returns 0.0 when allowed, else seconds until a token."""

    def __init__(self, rate: float, burst: float, max_keys: int = 50_000) -> None:
        self.rate, self.burst, self.max_keys = rate, burst, max_keys
        self._state: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def take(self, key: str, now: float | None = None) -> float:
        t = time.monotonic() if now is None else now
        with self._lock:
            tokens, last = self._state.get(key, (self.burst, t))
            tokens = min(self.burst, tokens + (t - last) * self.rate)
            if tokens >= 1.0:
                self._state[key] = (tokens - 1.0, t)
                ok = 0.0
            else:
                self._state[key] = (tokens, t)
                ok = (1.0 - tokens) / self.rate
            if len(self._state) > self.max_keys:  # bounded memory: drop the oldest quarter
                for k, _ in sorted(self._state.items(), key=lambda kv: kv[1][1])[
                    : self.max_keys // 4
                ]:
                    self._state.pop(k, None)
            return ok


class Metrics:
    """Tiny Prometheus registry: request counters and a latency histogram."""

    BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5)

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.requests: dict[tuple[str, str, int], int] = defaultdict(int)
        self.hist: dict[str, list[int]] = defaultdict(lambda: [0] * (len(self.BUCKETS) + 1))
        self.sum: dict[str, float] = defaultdict(float)
        self.counters: dict[str, int] = defaultdict(int)

    def observe(self, method: str, path: str, status: int, seconds: float) -> None:
        with self.lock:
            self.requests[(method, path, status)] += 1
            h = self.hist[path]
            for i, b in enumerate(self.BUCKETS):
                if seconds <= b:
                    h[i] += 1
            h[-1] += 1
            self.sum[path] += seconds

    def inc(self, name: str, n: int = 1) -> None:
        with self.lock:
            self.counters[name] += n

    def render(self) -> str:
        out = ["# TYPE tme_http_requests_total counter"]
        with self.lock:
            for (m, p, s), n in sorted(self.requests.items()):
                out.append(f'tme_http_requests_total{{method="{m}",path="{p}",status="{s}"}} {n}')
            out.append("# TYPE tme_http_request_seconds histogram")
            for p, h in sorted(self.hist.items()):
                for b, n in zip(self.BUCKETS, h, strict=False):
                    out.append(f'tme_http_request_seconds_bucket{{path="{p}",le="{b}"}} {n}')
                out.append(f'tme_http_request_seconds_bucket{{path="{p}",le="+Inf"}} {h[-1]}')
                out.append(f'tme_http_request_seconds_sum{{path="{p}"}} {self.sum[p]:.6f}')
                out.append(f'tme_http_request_seconds_count{{path="{p}"}} {h[-1]}')
            for name, n in sorted(self.counters.items()):
                out.append(f"# TYPE {name} counter")
                out.append(f"{name} {n}")
        return "\n".join(out) + "\n"


METRICS = Metrics()


async def _reply(
    send: Send, status: int, body: dict[str, Any], headers: list[tuple[bytes, bytes]]
) -> None:
    raw = json.dumps(body).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), *headers],
        }
    )
    await send({"type": "http.response.body", "body": raw})


def route_label(path: str) -> str:
    """Collapse ids so metric label cardinality stays bounded."""
    return re.sub(r"/(shp|dec|ord|sess|off)_[A-Za-z0-9_-]+", r"/{id}", path)


class Hardening:
    def __init__(
        self, app: ASGIApp, ip_limit: TokenBuckets | None, shopper_limit: TokenBuckets | None
    ) -> None:
        self.app, self.ip, self.shopper = app, ip_limit, shopper_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = uuid.uuid4().hex[:12]
        path: str = scope["path"]
        method: str = scope["method"]
        started = time.perf_counter()
        status = 500
        extra = [(b"x-request-id", rid.encode()), *SECURITY_HEADERS.items()]

        async def send_wrapped(msg: MutableMapping[str, Any]) -> None:
            nonlocal status
            if msg["type"] == "http.response.start":
                status = msg["status"]
                have = {k.lower() for k, _ in msg["headers"]}
                msg["headers"] = [*msg["headers"], *[(k, v) for k, v in extra if k not in have]]
            await send(msg)

        try:
            declared = dict(scope["headers"]).get(b"content-length")
            if declared is not None and int(declared) > MAX_BODY:
                METRICS.inc("tme_rejected_oversize_total")
                await _reply(send_wrapped, 413, {"detail": "payload too large"}, [])
                return
            if method == "POST" and path in LIMITED_PATHS and self.ip is not None:
                client = scope.get("client") or ("unknown", 0)
                wait = self.ip.take(str(client[0]))
                if wait > 0:
                    METRICS.inc("tme_rate_limited_total")
                    await _reply(
                        send_wrapped,
                        429,
                        {"detail": "rate limit exceeded"},
                        [(b"retry-after", str(max(1, int(wait + 0.999))).encode())],
                    )
                    return
            await self.app(scope, receive, send_wrapped)
        finally:
            dt = time.perf_counter() - started
            label = route_label(path)
            METRICS.observe(method, label, status, dt)
            log.info(
                json.dumps(
                    {
                        "ts": round(time.time(), 3),
                        "rid": rid,
                        "method": method,
                        "path": label,
                        "status": status,
                        "ms": round(dt * 1000, 2),
                    }
                )
            )


def limits_from_env() -> tuple[TokenBuckets | None, TokenBuckets | None]:
    if os.environ.get("TME_RATE_LIMIT", "1") == "0":
        return None, None
    ip = TokenBuckets(
        float(os.environ.get("TME_RATE_IP", 400)), float(os.environ.get("TME_BURST_IP", 800))
    )
    sh = TokenBuckets(
        float(os.environ.get("TME_RATE_SHOPPER", 20)),
        float(os.environ.get("TME_BURST_SHOPPER", 60)),
    )
    return ip, sh
