"""Domain exceptions and RFC 9457 problem+json responses (docs/API_DOCUMENTATION.md §1).

Error bodies never contain stack traces, SQL or the values the client sent; the request ID
lets support find the full details in the server logs.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_CONTENT_TYPE = "application/problem+json"
PROBLEM_TYPE_BASE = "https://spendscope.app/problems/"


class AppError(Exception):
    """An error with a defined HTTP status and stable `code`. Services raise subclasses.

    `errors` lists per-field problems (`{"field": ..., "message": ...}`), as for request
    validation errors. `headers` are added to the response.
    """

    status_code = 400
    code = "bad_request"
    title = "Bad request"
    headers: dict[str, str] | None = None

    def __init__(
        self,
        detail: str | None = None,
        *,
        code: str | None = None,
        title: str | None = None,
        errors: list[dict[str, str]] | None = None,
    ) -> None:
        if code is not None:
            self.code = code
        if title is not None:
            self.title = title
        self.detail = detail or self.title
        self.errors = errors
        super().__init__(self.detail)


class RateLimitedError(AppError):
    """429: too many attempts. `Retry-After` says how many seconds to wait."""

    status_code = 429
    code = "rate_limited"
    title = "Too many requests"

    def __init__(
        self, retry_after_seconds: int, detail: str | None = None, *, code: str | None = None
    ) -> None:
        super().__init__(
            detail or f"Too many attempts. Try again in {retry_after_seconds} seconds.", code=code
        )
        self.retry_after_seconds = retry_after_seconds
        self.headers = {"Retry-After": str(retry_after_seconds)}


class AuthenticationError(AppError):
    """401: missing, invalid or expired credentials. Tells clients to send a Bearer token."""

    status_code = 401
    code = "not_authenticated"
    title = "Not authenticated"
    headers = {"WWW-Authenticate": "Bearer"}  # noqa: RUF012  (read-only class constant)


class ForbiddenError(AppError):
    """403: signed in, but this action needs something the user has not given, such as
    consent to the AI assistant."""

    status_code = 403
    code = "forbidden"
    title = "Forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    title = "Not found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    title = "Conflict"


class ValidationFailedError(AppError):
    status_code = 422
    code = "validation_error"
    title = "Validation failed"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"
    title = "Payload too large"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"
    title = "Service unavailable"


# Framework-raised HTTP errors (unknown route, wrong method, ...): code, title, detail.
_HTTP_ERRORS: dict[int, tuple[str, str, str]] = {
    401: ("not_authenticated", "Not authenticated", "Authentication is required."),
    403: ("forbidden", "Forbidden", "You do not have access to this resource."),
    404: ("not_found", "Not found", "The requested resource was not found."),
    405: ("method_not_allowed", "Method not allowed", "This method is not allowed here."),
    413: ("file_too_large", "Payload too large", "The request body is too large."),
    415: ("unsupported_media_type", "Unsupported media type", "This content type is not accepted."),
    429: ("rate_limited", "Too many requests", "Too many requests. Try again later."),
}

# Location prefixes FastAPI adds to validation errors; the client only needs the field name.
_LOCATION_PREFIXES = {"body", "query", "path", "header", "cookie"}


def problem_response(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id: str | None = getattr(request.state, "request_id", None)
    body: dict[str, Any] = {
        "type": PROBLEM_TYPE_BASE + code.replace("_", "-"),
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": request_id,
    }
    if errors is not None:
        body["errors"] = errors
    response_headers = dict(headers or {})
    if request_id is not None:
        response_headers["X-Request-ID"] = request_id
    return JSONResponse(
        body, status_code=status, media_type=PROBLEM_CONTENT_TYPE, headers=response_headers
    )


async def _handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):  # pragma: no cover - registered for AppError only
        raise exc
    return problem_response(
        request,
        status=exc.status_code,
        code=exc.code,
        title=exc.title,
        detail=exc.detail,
        errors=exc.errors,
        headers=exc.headers,
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):  # pragma: no cover
        raise exc
    errors = []
    for error in exc.errors():
        location = [str(part) for part in error["loc"] if part not in _LOCATION_PREFIXES]
        # Only the field and message: pydantic's "input" would echo the submitted value.
        errors.append({"field": ".".join(location), "message": str(error["msg"])})
    return problem_response(
        request,
        status=422,
        code="validation_error",
        title="Validation failed",
        detail="One or more fields are invalid.",
        errors=errors,
    )


async def _handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):  # pragma: no cover
        raise exc
    code, title, detail = _HTTP_ERRORS.get(
        exc.status_code, ("http_error", "Request failed", "The request could not be completed.")
    )
    return problem_response(
        request,
        status=exc.status_code,
        code=code,
        title=title,
        detail=detail,
        headers=dict(exc.headers or {}),
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # The request middleware has already logged the exception with its traceback.
    return problem_response(
        request,
        status=500,
        code="internal_error",
        title="Internal server error",
        detail="An unexpected error occurred. Quote the request ID if you report it.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
