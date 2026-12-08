"""Request body size limits (docs/SECURITY.md §8): 1 MiB in general, 10 MiB for image uploads.

Checked twice: a declared `Content-Length` that is too large is refused before anything is
read, and the bytes actually received are counted, so a client that sends no length or a
false one is stopped too. Either way the answer is `413 file_too_large`.
"""

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import problem_response
from app.utils.images import MAX_IMAGE_BYTES

MAX_BODY_BYTES = 1024 * 1024
# An image plus room for the multipart boundaries and part headers.
MAX_UPLOAD_BODY_BYTES = MAX_IMAGE_BYTES + 64 * 1024
UPLOAD_PATHS = frozenset({"/api/v1/receipts"})


class _BodyTooLargeError(HTTPException):
    """An HTTPException on purpose: FastAPI turns any other error raised while it reads a
    body into a generic 400, but passes this through to the 413 problem response."""

    def __init__(self) -> None:
        super().__init__(status_code=413)


def body_limit(path: str) -> int:
    return MAX_UPLOAD_BODY_BYTES if path in UPLOAD_PATHS else MAX_BODY_BYTES


def _declared_length(scope: Scope) -> int | None:
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = body_limit(scope["path"])
        declared = _declared_length(scope)
        if declared is not None and declared > limit:
            await self._refuse(scope, receive, send, limit)
            return

        received = 0
        response_started = False

        async def counting_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLargeError
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except _BodyTooLargeError:
            if response_started:
                raise
            await self._refuse(scope, receive, send, limit)

    @staticmethod
    async def _refuse(scope: Scope, receive: Receive, send: Send, limit: int) -> None:
        response = problem_response(
            Request(scope),
            status=413,
            code="file_too_large",
            title="Payload too large",
            detail=f"The request body is larger than {limit // (1024 * 1024)} MB.",
        )
        await response(scope, receive, send)
