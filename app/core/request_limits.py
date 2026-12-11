"""Per-IP rate limits and a request body size limit for the public demo.

Only active with DEMO_MODE on. Counters live in memory: the demo runs one
process, and a restart (or Render putting the service to sleep) simply starts
them again. Behind Render's proxy the client address comes from
X-Forwarded-For (uvicorn --proxy-headers); a client can spoof that header, so
the per-account and global caps in the database are the real brake.
"""

import math
import time

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
LOGIN_PATH = "/auth/login"
WINDOW_SECONDS = 60


class RateLimiter:
    """Fixed one-minute windows per key."""

    def __init__(self) -> None:
        self._windows: dict[str, tuple[float, int]] = {}

    def hit(self, key: str, limit: int) -> int | None:
        """Count a request; return seconds to wait if over the limit."""
        now = time.monotonic()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= WINDOW_SECONDS:
            start, count = now, 0
        if count >= limit:
            return max(1, math.ceil(start + WINDOW_SECONDS - now))
        self._windows[key] = (start, count + 1)
        if len(self._windows) > 10_000:
            self._forget_old(now)
        return None

    def _forget_old(self, now: float) -> None:
        self._windows = {
            key: window
            for key, window in self._windows.items()
            if now - window[0] < WINDOW_SECONDS
        }

    def reset(self) -> None:
        self._windows.clear()


limiter = RateLimiter()


def _error(status: int, detail: str, code: str, headers=None) -> JSONResponse:
    return JSONResponse(
        {"detail": detail, "code": code}, status_code=status, headers=headers
    )


class DemoRequestLimitsMiddleware:
    """Rate limits sign-in and writes per client IP, and caps body size."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or not settings.DEMO_MODE
            or scope["method"] not in WRITE_METHODS
        ):
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        ip = client[0] if client else "unknown"
        if scope["path"] == LOGIN_PATH:
            key, limit = f"login:{ip}", settings.DEMO_LOGIN_RATE_PER_MINUTE
        else:
            key, limit = f"write:{ip}", settings.DEMO_WRITE_RATE_PER_MINUTE
        if wait := limiter.hit(key, limit):
            response = _error(
                429,
                f"Too many requests in the demo. Try again in {wait} seconds.",
                "rate_limited",
                {"Retry-After": str(wait)},
            )
            await response(scope, receive, send)
            return

        body = await self._read_body(scope, receive)
        if body is None:
            response = _error(
                413,
                f"Request body too large for the demo "
                f"(at most {settings.DEMO_MAX_BODY_BYTES} bytes).",
                "body_too_large",
            )
            await response(scope, receive, send)
            return

        sent = False

        async def replay() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def _read_body(scope: Scope, receive: Receive) -> bytes | None:
        """The whole body, or None if it is larger than the limit."""
        maximum = settings.DEMO_MAX_BODY_BYTES
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit():
                if int(value) > maximum:
                    return None
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                break
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > maximum:
                return None
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        return b"".join(chunks)
