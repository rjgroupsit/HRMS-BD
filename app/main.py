"""Main FastAPI application initialization and core endpoints."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import register_middlewares
from app.modules.auth.router import router as auth_router
from app.modules.users.router import router as users_router

setup_logging()


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    if settings.BACKEND_CORS_ORIGINS:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.BACKEND_CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_middlewares(application)
    register_exception_handlers(application)

    application.include_router(
        auth_router,
        prefix=f"{settings.API_V1_PREFIX}/auth",
        tags=["Authentication"],
    )
    application.include_router(
        users_router,
        prefix=f"{settings.API_V1_PREFIX}/users",
        tags=["Users"],
    )

    @application.get("/", tags=["Root"])
    def read_root() -> dict[str, str]:
        """Root service information endpoint."""
        return {
            "app": settings.APP_NAME,
            "environment": settings.APP_ENV,
            "status": "running",
        }

    @application.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        """Lightweight liveness health-check endpoint."""
        return {"status": "healthy"}

    return application


app = create_application()
