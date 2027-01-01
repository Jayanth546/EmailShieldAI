import time
from collections import deque
from threading import Lock
from typing import ClassVar

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import APP_ENV

# ============================================================
# Configuration
# ============================================================

MAX_REQUEST_SIZE = 1 * 1024 * 1024  # 1 MB

RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_REQUESTS = 120

MAX_TRACKED_CLIENTS = 10000
RATE_LIMIT_CLEANUP_INTERVAL = 5

LOGIN_FAILURE_WINDOW = 60  # seconds
LOGIN_FAILURE_LIMIT = 5


# ============================================================
# General API rate limiter
# ============================================================

class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    In-memory rate limiter with bounded client tracking.

    Limits requests by client IP and removes expired entries.

    Suitable for a single-process deployment.
    Multi-worker or multi-instance deployments require
    shared rate-limit storage such as Redis.
    """

    def __init__(
        self,
        app,
        max_tracked_clients: int = MAX_TRACKED_CLIENTS,
    ):
        super().__init__(app)

        if max_tracked_clients <= 0:
            raise ValueError(
                "max_tracked_clients must be greater than zero."
            )

        self.requests: dict[str, deque] = {}
        self.max_tracked_clients = max_tracked_clients
        self._last_global_cleanup = 0.0

    def _prune_client(
        self,
        client_ip: str,
        window_start: float,
    ):
        request_times = self.requests.get(client_ip)

        if request_times is None:
            return None

        while (
            request_times
            and request_times[0] < window_start
        ):
            request_times.popleft()

        if not request_times:
            self.requests.pop(client_ip, None)
            return None

        return request_times

    def _prune_expired_clients(
        self,
        window_start: float,
    ) -> None:
        for client_ip in list(self.requests):
            self._prune_client(
                client_ip,
                window_start,
            )

    async def dispatch(self, request: Request, call_next):
        client_ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        now = time.monotonic()
        window_start = now - RATE_LIMIT_WINDOW

        request_times = self._prune_client(
            client_ip,
            window_start,
        )

        if request_times is None:
            # When full, periodically remove expired IP entries.
            if len(self.requests) >= self.max_tracked_clients and (
                now - self._last_global_cleanup
                >= RATE_LIMIT_CLEANUP_INTERVAL
            ):
                self._prune_expired_clients(window_start)
                self._last_global_cleanup = now

            # Do not allocate memory beyond the configured limit.
            if len(self.requests) >= self.max_tracked_clients:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": (
                            "Rate limiter capacity reached. "
                            "Please retry later."
                        )
                    },
                    headers={
                        "Retry-After": str(RATE_LIMIT_WINDOW),
                    },
                )

            request_times = deque()
            self.requests[client_ip] = request_times

        if len(request_times) >= RATE_LIMIT_REQUESTS:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        "Too many requests. "
                        "Please try again later."
                    )
                },
                headers={
                    "Retry-After": str(RATE_LIMIT_WINDOW),
                },
            )

        request_times.append(now)

        return await call_next(request)

# ============================================================
# Request size protection
# ============================================================

class RequestSizeLimitMiddleware:
    """
    Enforce a maximum HTTP request-body size.

    Checks Content-Length when present and also counts incoming
    ASGI request-body chunks, including streamed requests.

    The body is buffered only after its size has been verified,
    and is then replayed to the downstream application.
    """

    def __init__(self, app, max_request_size: int = MAX_REQUEST_SIZE):
        self.app = app
        self.max_request_size = max_request_size

    async def _reject(
        self,
        scope,
        receive,
        send,
        status_code: int,
        detail: str,
    ):
        response = JSONResponse(
            status_code=status_code,
            content={"detail": detail},
        )

        await response(scope, receive, send)

    async def __call__(self, scope, receive, send):
        # Only process HTTP requests.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = scope.get("headers", [])

        content_lengths = [
            value
            for name, value in headers
            if name.lower() == b"content-length"
        ]

        has_transfer_encoding = any(
            name.lower() == b"transfer-encoding"
            for name, _ in headers
        )

        # Reject ambiguous HTTP request framing.
        if len(content_lengths) > 1 or (
            content_lengths and has_transfer_encoding
        ):
            await self._reject(
                scope,
                receive,
                send,
                400,
                "Invalid request framing headers.",
            )
            return

        # Validate declared request size.
        if content_lengths:
            try:
                raw_length = content_lengths[0].decode("ascii").strip()

                if not raw_length.isdecimal():
                    raise ValueError("Invalid Content-Length")

                declared_length = int(raw_length)

            except (UnicodeDecodeError, ValueError):
                await self._reject(
                    scope,
                    receive,
                    send,
                    400,
                    "Invalid Content-Length header.",
                )
                return

            if declared_length > self.max_request_size:
                await self._reject(
                    scope,
                    receive,
                    send,
                    413,
                    "Request body is too large.",
                )
                return

        # Read and count actual request-body chunks.
        body = bytearray()

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                continue

            chunk = message.get("body", b"")

            # Check before extending the buffer.
            if len(body) + len(chunk) > self.max_request_size:
                await self._reject(
                    scope,
                    receive,
                    send,
                    413,
                    "Request body is too large.",
                )
                return

            body.extend(chunk)

            if not message.get("more_body", False):
                break

        # Replay the verified body to the downstream application.
        buffered_body = bytes(body)
        body_replayed = False

        async def replay_receive():
            nonlocal body_replayed

            if not body_replayed:
                body_replayed = True

                return {
                    "type": "http.request",
                    "body": buffered_body,
                    "more_body": False,
                }

            return await receive()

        await self.app(
            scope,
            replay_receive,
            send,
        )

# ============================================================
# Security headers
# ============================================================

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adds security-related HTTP response headers.
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )

        # Prevent sensitive authentication and email data from
        # being stored in browser or intermediary caches.
        if request.url.path.startswith(
            ("/auth", "/analyze", "/reports", "/gmail")
        ):
            response.headers["Cache-Control"] = "no-store"

        # Production deployments may terminate TLS at a reverse
        # proxy, so the backend may receive an HTTP request even
        # when the original client connection used HTTPS.
        if request.url.scheme == "https" or APP_ENV == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response

# ============================================================
# Login brute-force protection
# ============================================================

class LoginBruteForceMiddleware(BaseHTTPMiddleware):
    """
    Track failed login attempts by client IP.

    Active failure records are never evicted just to make room
    for new clients. Expired records are cleaned when capacity
    is reached.
    """

    failed_attempts: ClassVar[dict] = {}
    _lock = Lock()
    MAX_TRACKED_IPS = 10000

    @classmethod
    def _cleanup(cls, client_ip: str) -> deque:
        """Remove expired failures for one client."""

        now = time.monotonic()
        window_start = now - LOGIN_FAILURE_WINDOW

        attempts = cls.failed_attempts.get(client_ip, deque())

        while attempts and attempts[0] < window_start:
            attempts.popleft()

        if attempts:
            cls.failed_attempts[client_ip] = attempts
        else:
            cls.failed_attempts.pop(client_ip, None)

        return attempts

    @classmethod
    def _prune_expired_clients(cls) -> None:
        """Remove all expired client records."""

        window_start = time.monotonic() - LOGIN_FAILURE_WINDOW

        for client_ip, attempts in list(cls.failed_attempts.items()):

            while attempts and attempts[0] < window_start:
                attempts.popleft()

            if not attempts:
                cls.failed_attempts.pop(client_ip, None)

    @classmethod
    def is_blocked(cls, client_ip: str) -> bool:
        """Check whether a client must be blocked."""

        with cls._lock:
            attempts = cls._cleanup(client_ip)

            if len(attempts) >= LOGIN_FAILURE_LIMIT:
                return True

            # Existing tracked clients retain their records.
            # New clients are rejected when tracking is full.
            if (
                client_ip not in cls.failed_attempts
                and len(cls.failed_attempts) >= cls.MAX_TRACKED_IPS
            ):
                cls._prune_expired_clients()

                return (
                    len(cls.failed_attempts) >= cls.MAX_TRACKED_IPS
                )

            return False

    @classmethod
    def record_failure(cls, client_ip: str) -> None:
        """Record a failed authentication attempt."""

        with cls._lock:
            attempts = cls._cleanup(client_ip)

            if (
                client_ip not in cls.failed_attempts
                and len(cls.failed_attempts) >= cls.MAX_TRACKED_IPS
            ):
                cls._prune_expired_clients()

                # Never evict an active client's failure record.
                if len(cls.failed_attempts) >= cls.MAX_TRACKED_IPS:
                    return

            attempts.append(time.monotonic())
            cls.failed_attempts[client_ip] = attempts

    @classmethod
    def clear_failures(cls, client_ip: str) -> None:
        """Clear failures after successful authentication."""

        with cls._lock:
            cls.failed_attempts.pop(client_ip, None)

    async def dispatch(self, request: Request, call_next):
        """Apply brute-force protection to the login endpoint."""

        if request.url.path != "/auth/login":
            return await call_next(request)

        client_ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        if self.is_blocked(client_ip):
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        "Too many failed login attempts. "
                        "Please try again later."
                    )
                },
                headers={
                    "Retry-After": str(LOGIN_FAILURE_WINDOW)
                },
            )

        return await call_next(request)
