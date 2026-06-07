from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.glossary import AiChatRequest, AiChatResponse, AssetEnrichmentResponse
from app.services.glossary_service import answer_governance_question, enrich_asset
from app.services.rag_service import answer_with_rag

router = APIRouter(prefix="/ai", tags=["AI Governance"])


@router.post("/enrich/asset/{asset_id}", response_model=AssetEnrichmentResponse)
def enrich_catalog_asset(asset_id: int, db: Session = Depends(get_db)) -> AssetEnrichmentResponse:
    asset, response, run_id = enrich_asset(db, asset_id)
    if asset is None or response is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    return AssetEnrichmentResponse(**response, run_id=run_id)


@router.post("/chat", response_model=AiChatResponse)
def chat_with_governance_agent(payload: AiChatRequest, db: Session = Depends(get_db)) -> AiChatResponse:
    # Sprint 7: /ai/chat now uses the RAG service when possible, while keeping
    # the same response contract as Sprint 4/Sprint 6 for frontend compatibility.
    try:
        answer, sources, run_id, _provider, _model_name, _used_fallback = answer_with_rag(
            db,
            question=payload.question,
            context_domain=payload.context_domain,
            context_asset_id=payload.context_asset_id,
        )
        return AiChatResponse(status="ok", answer=answer, sources=sources, run_id=run_id)
    except Exception:
        answer, sources, run_id = answer_governance_question(
            db,
            question=payload.question,
            context_asset_id=payload.context_asset_id,
            context_domain=payload.context_domain,
        )
        return AiChatResponse(status="ok", answer=answer, sources=sources, run_id=run_id)
