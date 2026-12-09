"""Health and system capability schemas."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response model for backend health checks."""

    status: str
    app_name: str
    version: str
    environment: str
    database_connected: bool
    database_dialect: str
    broker_connected: bool
    ai_device: str
