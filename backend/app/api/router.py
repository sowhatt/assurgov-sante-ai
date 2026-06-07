from fastapi import APIRouter

from app.api.routes_ai import router as ai_router
from app.api.routes_catalog import router as catalog_router
from app.api.routes_data_quality import router as data_quality_router
from app.api.routes_data_sources import router as data_sources_router
from app.api.routes_glossary import router as glossary_router
from app.api.routes_health import router as health_router
from app.api.routes_imports import router as imports_router
from app.api.routes_rag import router as rag_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(catalog_router)
api_router.include_router(data_sources_router)
api_router.include_router(imports_router)
api_router.include_router(glossary_router)
api_router.include_router(ai_router)
api_router.include_router(data_quality_router)
api_router.include_router(rag_router)
