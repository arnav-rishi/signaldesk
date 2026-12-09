"""Security middleware: 1 MB body cap, per-IP rate limiting, security headers, masked errors."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

log = logging.getLogger(__name__)
MAX_BODY = 1_000_000
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
}


class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, per_minute: int = 120) -> None:
        super().__init__(app)
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        q = self.hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute and request.url.path != "/health":
            return JSONResponse(
                {"detail": "Too many requests. Please slow down."},
                status_code=429,
                headers={"Retry-After": "30", **HEADERS},
            )
        q.append(now)
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            return JSONResponse({"detail": "Request body too large (limit 1 MB)."}, status_code=413, headers=HEADERS)
        try:
            resp = await call_next(request)
        except Exception:  # noqa: BLE001 - mask internals, log server-side only
            log.exception("unhandled error on %s", request.url.path)
            return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500, headers=HEADERS)
        for k, v in HEADERS.items():
            resp.headers.setdefault(k, v)
        return resp
