"""The UnderCover backend: the app, with each area's routes under /api."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from backend import (
    claims,
    customers,
    db,
    documents,
    failures,
    handlers,
    instructions,
    policies,
    runs,
    steps,
)
from backend.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Seed the database on first start."""
    if not db.path().exists():
        seed()
    yield


api = APIRouter(prefix="/api")


@api.get("/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


for area in (
    claims,
    steps,
    failures,
    policies,
    customers,
    handlers,
    documents,
    instructions,
    runs,
):
    api.include_router(area.router)

app = FastAPI(title="UnderCover", lifespan=lifespan)
app.include_router(api)
