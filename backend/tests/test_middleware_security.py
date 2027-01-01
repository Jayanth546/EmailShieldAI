import asyncio

from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.main import app
from app.middleware.security import (
    MAX_REQUEST_SIZE,
    RATE_LIMIT_WINDOW,
    RateLimitMiddleware,
    RequestSizeLimitMiddleware,
)

client = TestClient(app)


def test_allowed_host_is_accepted():
    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200


def test_untrusted_host_is_rejected():
    response = client.get(
        "/health",
        headers={"Host": "attacker.example"},
    )

    assert response.status_code == 400


def test_allowed_cors_origin_preflight():
    response = client.options(
        "/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type"
            ),
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "http://localhost:5173"
    )


def test_untrusted_cors_origin_preflight_is_rejected():
    response = client.options(
        "/analyze",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400


def test_untrusted_origin_receives_no_cors_permission():
    response = client.get(
        "/health",
        headers={
            "Origin": "https://attacker.example",
        },
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_security_headers_are_present():
    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_request_body_over_limit_is_rejected():
    response = client.post(
        "/health",
        content=b"x" * (MAX_REQUEST_SIZE + 1),
    )

    assert response.status_code == 413
    assert response.json()["detail"] == "Request body is too large."

    # Rejected responses must retain security headers.
    assert response.headers["x-content-type-options"] == "nosniff"


def run_streamed_asgi_request(chunks, headers=None):
    """Exercise the middleware with manually streamed ASGI body chunks."""

    async def execute():
        incoming_messages = [
            {
                "type": "http.request",
                "body": chunk,
                "more_body": index < len(chunks) - 1,
            }
            for index, chunk in enumerate(chunks)
        ]

        async def receive():
            if incoming_messages:
                return incoming_messages.pop(0)

            return {"type": "http.disconnect"}

        sent_messages = []

        async def send(message):
            sent_messages.append(message)

        async def downstream_app(scope, receive, send):
            message = await receive()

            response = JSONResponse(
                status_code=200,
                content={
                    "body_size": len(message.get("body", b""))
                },
            )

            await response(scope, receive, send)

        scope = {
            "type": "http",
            "asgi": {
                "version": "3.0",
                "spec_version": "2.3",
            },
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/test",
            "raw_path": b"/test",
            "query_string": b"",
            "headers": headers or [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }

        middleware = RequestSizeLimitMiddleware(
            downstream_app,
            max_request_size=8,
        )

        await middleware(scope, receive, send)

        return sent_messages

    return asyncio.run(execute())


def response_status(messages):
    return next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )


def test_streamed_body_without_content_length_is_counted():
    messages = run_streamed_asgi_request(
        chunks=[b"12345678", b"9"],
    )

    assert response_status(messages) == 413


def test_streamed_body_within_limit_reaches_application():
    messages = run_streamed_asgi_request(
        chunks=[b"1234", b"5678"],
    )

    assert response_status(messages) == 200

    body_message = next(
        message
        for message in messages
        if message["type"] == "http.response.body"
    )

    assert b'"body_size":8' in body_message["body"]


def test_duplicate_content_length_headers_are_rejected():
    messages = run_streamed_asgi_request(
        chunks=[],
        headers=[
            (b"content-length", b"1"),
            (b"content-length", b"1"),
        ],
    )

    assert response_status(messages) == 400


def test_content_length_and_transfer_encoding_conflict_is_rejected():
    messages = run_streamed_asgi_request(
        chunks=[],
        headers=[
            (b"content-length", b"1"),
            (b"transfer-encoding", b"chunked"),
        ],
    )

    assert response_status(messages) == 400


def run_rate_limit_request(middleware, client_ip):
    """Send a request through the rate limiter."""

    async def execute():
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/health",
            "raw_path": b"/health",
            "query_string": b"",
            "headers": [],
            "client": (client_ip, 12345),
            "server": ("testserver", 80),
        }

        request = Request(scope)

        async def call_next(_request):
            return Response(status_code=200)

        return await middleware.dispatch(
            request,
            call_next,
        )

    return asyncio.run(execute())


def test_rate_limiter_bounds_tracked_clients():
    middleware = RateLimitMiddleware(
        app,
        max_tracked_clients=2,
    )

    first = run_rate_limit_request(
        middleware,
        "192.0.2.1",
    )

    second = run_rate_limit_request(
        middleware,
        "192.0.2.2",
    )

    third = run_rate_limit_request(
        middleware,
        "192.0.2.3",
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429

    assert len(middleware.requests) == 2


def test_rate_limiter_removes_expired_client_entries(
    monkeypatch,
):
    import app.middleware.security as security_module

    clock = [100.0]

    monkeypatch.setattr(
        security_module.time,
        "monotonic",
        lambda: clock[0],
    )

    middleware = RateLimitMiddleware(
        app,
        max_tracked_clients=2,
    )

    run_rate_limit_request(
        middleware,
        "192.0.2.10",
    )

    run_rate_limit_request(
        middleware,
        "192.0.2.11",
    )

    assert len(middleware.requests) == 2

    # Advance beyond the rate-limit window.
    clock[0] += RATE_LIMIT_WINDOW + 1

    response = run_rate_limit_request(
        middleware,
        "192.0.2.12",
    )

    assert response.status_code == 200
    assert len(middleware.requests) == 1

    assert "192.0.2.12" in middleware.requests

def test_gmail_responses_are_not_cached():
    response = client.get(
        "/gmail/messages",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"


def test_hsts_is_added_in_production_behind_reverse_proxy(
    monkeypatch,
):
    import app.middleware.security as security_module

    monkeypatch.setattr(
        security_module,
        "APP_ENV",
        "production",
    )

    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200
    assert response.headers["strict-transport-security"] == (
        "max-age=31536000; includeSubDomains"
    )


def test_hsts_is_not_added_to_development_http_responses(
    monkeypatch,
):
    import app.middleware.security as security_module

    monkeypatch.setattr(
        security_module,
        "APP_ENV",
        "development",
    )

    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200
    assert "strict-transport-security" not in response.headers
