"""FastAPI application factory for PikSetu Stage 1."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.runs import router as runs_router
from app.config import settings
from app.db import init_db

# TODO Stage 2: wire the SIE SDK for extraction/matching/guards, record SIEUsage,
# and persist real trace events. Never fabricate SIE results or credit usage.


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # MVP convenience: create tables on startup. Migrations come in a later stage.
    init_db()
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="PikSetu", version=settings.app_version, lifespan=lifespan)
    application.include_router(health_router)
    application.include_router(runs_router)

    @application.get("/")
    def root() -> dict[str, str]:
        return {
            "name": "PikSetu",
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
        }

    return application


app = create_app()
