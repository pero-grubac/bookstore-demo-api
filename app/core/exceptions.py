from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Domain error raised by services and turned into an HTTP response."""

    status_code = 400
    # Machine-readable reason for clients (e.g. the frontend), if any.
    code: str | None = None

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class DemoDeniedError(AppError):
    """An action a demo account (or the demo deployment) does not allow."""

    status_code = 403
    code = "demo_denied"

    def __init__(self, reason: str) -> None:
        super().__init__(f"Not available in the demo: {reason}.")


class DemoLimitError(AppError):
    """A demo limit or cap was reached; it resets with the demo data."""

    status_code = 403
    code = "demo_limit"

    def __init__(self, what: str) -> None:
        super().__init__(
            f"Demo limit reached: {what}. The demo resets every few hours."
        )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    content = {"detail": exc.detail}
    if exc.code:
        content["code"] = exc.code
    return JSONResponse(status_code=exc.status_code, content=content)
