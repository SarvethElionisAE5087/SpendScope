"""FastAPI application factory."""

from fastapi import FastAPI

from app.api.v1 import api_router
from app.core.body_limit import BodySizeLimitMiddleware
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.legal import check_ai_consent_for_production
from app.core.logging import configure_logging, request_context_middleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    check_ai_consent_for_production(settings)

    # Interactive API docs are for development only (docs/SECURITY.md §8).
    docs_enabled = settings.environment != "production"
    app = FastAPI(
        title="SpendScope",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )
    # Added first, so it runs inside the request middleware: a refused body is logged as a
    # normal 413 with a request ID, not as an unhandled error.
    app.add_middleware(BodySizeLimitMiddleware)
    app.middleware("http")(request_context_middleware)
    register_exception_handlers(app)

    @app.get("/health")
    def health_check() -> dict[str, str]:
        """Liveness: the process is running. Does not touch the database."""
        return {"status": "healthy", "application": "SpendScope"}

    app.include_router(api_router)
    return app


app = create_app()
