"""The FastAPI application: ``uvicorn --factory yada.api.app:create_app``.

Settings are read and services made when the application starts, not when it is created, so the OpenAPI schema
can be generated without a configured YADA (``python -m yada.api.openapi``).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from yada.api import errors
from yada.api.dependencies import create_services
from yada.api.routers import collections, documents, models, sessions
from yada.settings import Settings


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.services = create_services(Settings())
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="YADA", version="0.2.0", lifespan=_lifespan)
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(collections.router, prefix="/api/v1")
    app.include_router(sessions.router, prefix="/api/v1")
    app.include_router(models.router, prefix="/api/v1")
    errors.install(app)
    return app
