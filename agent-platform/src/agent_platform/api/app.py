"""HTTP API entry point for the first vertical slice."""

from fastapi import FastAPI
from pydantic import BaseModel

from agent_platform import __version__
from agent_platform.core.config import get_settings

settings = get_settings()
app = FastAPI(
    title=settings.name,
    version=__version__,
    docs_url="/docs" if settings.env != "production" else None,
    redoc_url=None,
)


class HealthResponse(BaseModel):
    status: str
    version: str
    privacy_mode: str


@app.get("/health", response_model=HealthResponse, tags=["operations"])
def health() -> HealthResponse:
    """Report process health without contacting external services."""

    return HealthResponse(
        status="ok",
        version=__version__,
        privacy_mode=settings.privacy_mode,
    )
