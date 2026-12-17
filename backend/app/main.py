from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.memory.hindsight import get_memory_store
from app.models import Customer
from app.routers import admin, cases, changes, chat, customers, health, memory, policies

logger = logging.getLogger(__name__)


class UnhandledExceptionMiddleware(BaseHTTPMiddleware):
    """Render generic 500 responses before they leave the CORS middleware."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            return await call_next(request)
        except Exception as exc:
            return await unhandled_exception_handler(request, exc)


async def _maybe_seed_demo() -> None:
    """Explicitly opt-in, idempotent demo initialization when DB is empty; never resets existing data."""
    if not get_settings().auto_seed_demo:
        return
    from scripts.seed import seed_all

    db = SessionLocal()
    try:
        if db.query(Customer.id).first() is not None:
            return
        await seed_all(db, get_memory_store())
        logger.info("AUTO_SEED_DEMO initialized empty database with synthetic demo dataset.")
    except Exception as exc:
        logger.warning("AUTO_SEED_DEMO skipped/failed on startup: %s", exc)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().validate_production_keys()
    init_db()
    await _maybe_seed_demo()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Retract API", version="1.0.0", lifespan=lifespan)

    # Starlette wraps middleware in reverse registration order. Register the
    # catcher first so CORS wraps it and can decorate its 500 responses.
    app.add_middleware(UnhandledExceptionMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.include_router(health.router, prefix="/api")
    app.include_router(customers.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(policies.router, prefix="/api")
    app.include_router(changes.router, prefix="/api")
    app.include_router(cases.router, prefix="/api")
    app.include_router(memory.router, prefix="/api")
    app.include_router(admin.admin_router, prefix="/api")
    app.include_router(admin.eval_router, prefix="/api")

    return app


app = create_app()
