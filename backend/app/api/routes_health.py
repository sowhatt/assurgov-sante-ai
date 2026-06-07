from fastapi import APIRouter

from app.core.config import settings
from app.core.database import check_database_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/db", response_model=DatabaseHealthResponse)
def database_health_check() -> DatabaseHealthResponse:
    is_connected = check_database_connection()
    return DatabaseHealthResponse(
        status="ok" if is_connected else "error",
        database="connected" if is_connected else "unavailable",
    )
