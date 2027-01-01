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


app = FastAPI(
    title="EmailShield AI",
    version="1.0",
    lifespan=lifespan,
)


# ============================================================
# Security Middleware
# ============================================================

# Starlette applies the last-registered middleware first.
# Keep security headers outside request-size rejection responses.

app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

# ============================================================
# CORS AND HOST HEADER PROTECTION
# ============================================================

app.add_middleware(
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

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=ALLOWED_HOSTS,
)

# ============================================================
# API Routers
# ============================================================

app.include_router(main_router)
app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(report_router)

# Gmail integration
app.include_router(
    gmail_router,
    prefix="/gmail",
    tags=["Gmail"],
)
