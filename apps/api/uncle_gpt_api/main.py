import json
import time
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from .auth import (
    create_invite,
    redeem_invite,
    request_magic_link,
    require_guardian_from_headers,
    verify_otp,
)
from .errors import ApiError, http_error
from .store import Store, create_store
from .tutor import (
    get_guardian_progress,
    get_guardian_transcript,
    get_session_state,
    request_hint,
    start_learning_session,
    submit_step,
)
from .utils import hash_object

DEFAULT_PORT = 8787
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX = 120
MAX_BODY_BYTES = 1024 * 1024


def create_app(
    store: Store | None = None,
    router: Any | None = None,
    router_options: dict[str, Any] | None = None,
) -> FastAPI:
    app = FastAPI(title="Uncle GPT API")
    app.state.store = store or create_store()
    app.state.router = router
    app.state.router_options = router_options or {}

    @app.middleware("http")
    async def api_middleware(request: Request, call_next: Any) -> Response:
        try:
            enforce_rate_limit(request.app.state.store, request)
            body = await cache_json_body(request)
            idempotency_key = request.headers.get("idempotency-key")
            cache_key = (
                build_idempotency_cache_key(request, idempotency_key, body)
                if idempotency_key
                else None
            )

            if cache_key and cache_key in request.app.state.store.idempotency:
                cached = request.app.state.store.idempotency[cache_key]
                return api_json_response(cached["body"], status_code=cached["status"])

            response = await call_next(request)

            if cache_key and request.method == "POST" and 200 <= response.status_code < 400:
                response_body = b""
                async for chunk in response.body_iterator:
                    response_body += chunk

                try:
                    cached_body = json.loads(response_body.decode("utf-8"))
                    request.app.state.store.idempotency[cache_key] = {
                        "status": response.status_code,
                        "body": cached_body,
                    }
                except json.JSONDecodeError:
                    pass

                headers = dict(response.headers)
                headers["Cache-Control"] = "no-store"
                return Response(
                    content=response_body,
                    status_code=response.status_code,
                    headers=headers,
                    media_type=response.media_type,
                )

            response.headers["Cache-Control"] = "no-store"
            return response
        except ApiError as error:
            return api_error_response(error)
        except Exception as error:
            return api_error_response(
                http_error(
                    500,
                    "INTERNAL_ERROR",
                    str(error) or "Unexpected server error.",
                )
            )

    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, error: ApiError) -> JSONResponse:
        return api_error_response(error)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
        if error.status_code == 404:
            return api_error_response(http_error(404, "NOT_FOUND", "Route was not found."))
        if error.status_code == 405:
            return api_error_response(
                http_error(405, "METHOD_NOT_ALLOWED", "Method is not allowed for this route.")
            )

        return api_error_response(
            http_error(error.status_code, "HTTP_ERROR", str(error.detail))
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, error: Exception) -> JSONResponse:
        return api_error_response(
            http_error(500, "INTERNAL_ERROR", str(error) or "Unexpected server error.")
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/auth/request-link", status_code=status.HTTP_201_CREATED)
    async def auth_request_link(request: Request) -> dict[str, Any]:
        return request_magic_link(request.app.state.store, request.state.json_body)

    @app.post("/v1/auth/verify-otp")
    async def auth_verify_otp(request: Request) -> dict[str, Any]:
        return verify_otp(request.app.state.store, request.state.json_body)

    @app.post("/v1/invites/create", status_code=status.HTTP_201_CREATED)
    async def invites_create(request: Request) -> dict[str, Any]:
        return create_invite(request.app.state.store, request.state.json_body, request.headers)

    @app.post("/v1/invites/redeem", status_code=status.HTTP_201_CREATED)
    async def invites_redeem(request: Request) -> dict[str, Any]:
        return redeem_invite(request.app.state.store, request.state.json_body)

    @app.post("/v1/sessions/start", status_code=status.HTTP_201_CREATED)
    async def sessions_start(request: Request) -> dict[str, Any]:
        return await start_learning_session(
            request.app.state.store,
            request.state.json_body,
            {
                "router": request.app.state.router,
                "router_options": request.app.state.router_options,
            },
        )

    @app.post("/v1/sessions/{session_id}/submit-step")
    async def sessions_submit_step(request: Request, session_id: str) -> dict[str, Any]:
        return submit_step(request.app.state.store, session_id, request.state.json_body)

    @app.post("/v1/sessions/{session_id}/request-hint")
    async def sessions_request_hint(request: Request, session_id: str) -> dict[str, Any]:
        return request_hint(request.app.state.store, session_id)

    @app.get("/v1/sessions/{session_id}/state")
    async def sessions_state(request: Request, session_id: str) -> dict[str, Any]:
        return get_session_state(request.app.state.store, session_id)

    @app.get("/v1/guardian/students/{student_id}/progress")
    async def guardian_student_progress(request: Request, student_id: str) -> dict[str, Any]:
        guardian = require_guardian_from_headers(request.app.state.store, request.headers)
        return get_guardian_progress(request.app.state.store, student_id, guardian)

    @app.get("/v1/guardian/sessions/{session_id}/transcript")
    async def guardian_session_transcript(request: Request, session_id: str) -> dict[str, Any]:
        guardian = require_guardian_from_headers(request.app.state.store, request.headers)
        return get_guardian_transcript(request.app.state.store, session_id, guardian)

    return app


async def cache_json_body(request: Request) -> dict[str, Any] | None:
    if request.method in ["GET", "HEAD"]:
        request.state.json_body = None
        return None

    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise http_error(413, "REQUEST_TOO_LARGE", "Request body is too large.")

    if len(raw.strip()) == 0:
        request.state.json_body = {}
        return request.state.json_body

    try:
        request.state.json_body = json.loads(raw.decode("utf-8"))
        return request.state.json_body
    except json.JSONDecodeError as error:
        raise http_error(400, "INVALID_JSON", "Request body must be valid JSON.") from error


def enforce_rate_limit(store: Store, request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = store.rate_limits.get(client, {"windowStartedAt": now, "count": 0})

    if now - bucket["windowStartedAt"] > RATE_LIMIT_WINDOW_SECONDS:
        bucket["windowStartedAt"] = now
        bucket["count"] = 0

    bucket["count"] += 1
    store.rate_limits[client] = bucket

    if bucket["count"] > RATE_LIMIT_MAX:
        raise http_error(429, "RATE_LIMITED", "Too many requests. Try again shortly.")


def build_idempotency_cache_key(
    request: Request, idempotency_key: str, body: dict[str, Any] | None
) -> str:
    target = request.url.path
    if request.url.query:
        target = f"{target}?{request.url.query}"
    return ":".join([request.method, target, idempotency_key, hash_object(body)])


def api_json_response(body: Any, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        content=body,
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


def api_error_response(error: ApiError) -> JSONResponse:
    return api_json_response(
        {
            "error": {
                "code": error.code,
                "message": error.message,
                "details": error.details,
            }
        },
        status_code=error.status,
    )


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("uncle_gpt_api.main:app", host="127.0.0.1", port=DEFAULT_PORT, reload=True)
