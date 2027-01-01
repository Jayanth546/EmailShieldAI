from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.analysis_routes import router as analysis_router
from app.api.auth_routes import router as auth_router
from app.api.gmail_routes import router as gmail_router
from app.api.report_routes import router as report_router
from app.api.routes import router as main_router
from app.config import (
    ALLOWED_HOSTS,
    APP_ENV,
    CORS_ALLOWED_ORIGINS,
    validate_settings,
)
from app.database.database import init_db
from app.middleware.security import (
    RateLimitMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_settings()
    init_db()
    yield


def create_app(app_env: str = APP_ENV) -> FastAPI:
    """Create the application with environment-specific documentation."""

    documentation_enabled = app_env != "production"

    application = FastAPI(
        title="EmailShield AI",
        version="1.0",
        lifespan=lifespan,
        docs_url="/docs" if documentation_enabled else None,
        redoc_url="/redoc" if documentation_enabled else None,
        openapi_url="/openapi.json" if documentation_enabled else None,
    )

    # ========================================================
    # SECURITY MIDDLEWARE
    # ========================================================

    # Starlette applies the last-registered middleware first.
    # Keep security headers outside request-size rejection responses.

    application.add_middleware(RequestSizeLimitMiddleware)
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RateLimitMiddleware)

    # ========================================================
    # CORS AND HOST HEADER PROTECTION
    # ========================================================

    application.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ALLOWED_ORIGINS,
        allow_credentials=False,
        allow_methods=[
            "GET",
            "POST",
            "DELETE",
        ],
        allow_headers=[
            "Authorization",
            "Content-Type",
        ],
        expose_headers=[
            "Content-Disposition",
        ],
    )

    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=ALLOWED_HOSTS,
    )

    # ========================================================
    # API ROUTERS
    # ========================================================

    application.include_router(main_router)
    application.include_router(auth_router)
    application.include_router(analysis_router)
    application.include_router(report_router)

    application.include_router(
        gmail_router,
        prefix="/gmail",
        tags=["Gmail"],
    )

    return application


app = create_app()
