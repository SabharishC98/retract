import logging

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application error rendered as {error: {code, message}}."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppError):
    def __init__(self, message: str = "Invalid state transition", code: str = "CONFLICT") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_409_CONFLICT)


class ValidationAppError(AppError):
    def __init__(self, message: str = "Validation error", code: str = "VALIDATION_ERROR") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


class LLMError(AppError):
    def __init__(self, message: str = "LLM request failed", code: str = "LLM_ERROR") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_502_BAD_GATEWAY)


class MemoryUnavailable(AppError):
    def __init__(self, message: str = "Hindsight memory is unavailable", code: str = "MEMORY_UNAVAILABLE") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized", code: str = "UNAUTHORIZED") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_401_UNAUTHORIZED)


class RateLimitError(AppError):
    def __init__(self, message: str = "Rate limit exceeded. Please try again shortly.", code: str = "RATE_LIMITED") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_429_TOO_MANY_REQUESTS)


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": f"HTTP_{exc.status_code}", "message": detail}},
    )


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": {"code": "VALIDATION_ERROR", "message": str(exc.errors())}},
    )


async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled application exception", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": {"code": "INTERNAL_ERROR", "message": "Internal error"}},
    )
