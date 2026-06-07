from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.glossary import BusinessTerm
from app.schemas.glossary import (
    BusinessTermCreate,
    BusinessTermRead,
    GlossaryImportResponse,
    TermSuggestionResponse,
)
from app.services.glossary_service import (
    create_term,
    list_terms,
    seed_glossary,
    suggest_terms_for_asset,
    validate_term,
)

router = APIRouter(prefix="/glossary", tags=["Glossary"])


@router.post("/import-demo", response_model=GlossaryImportResponse, status_code=201)
def import_demo_glossary(db: Session = Depends(get_db)) -> GlossaryImportResponse:
    result = seed_glossary(db)
    return GlossaryImportResponse(
        status="ok",
        terms_upserted=int(result["terms_upserted"]),
        message="Glossaire métier santé/prévoyance importé avec succès.",
    )


@router.get("/terms", response_model=list[BusinessTermRead])
def get_terms(
    q: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[BusinessTerm]:
    return list_terms(db, q=q, domain=domain, status=status)


@router.post("/terms", response_model=BusinessTermRead, status_code=201)
def post_term(payload: BusinessTermCreate, db: Session = Depends(get_db)) -> BusinessTerm:
    try:
        return create_term(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/terms/{term_id}", response_model=BusinessTermRead)
def get_term(term_id: int, db: Session = Depends(get_db)) -> BusinessTerm:
    term = db.get(BusinessTerm, term_id)
    if term is None:
        raise HTTPException(status_code=404, detail="Business term not found")
    return term


@router.post("/terms/{term_id}/validate", response_model=BusinessTermRead)
def validate_business_term(term_id: int, db: Session = Depends(get_db)) -> BusinessTerm:
    term = validate_term(db, term_id)
    if term is None:
        raise HTTPException(status_code=404, detail="Business term not found")
    return term


@router.post("/suggest-for-asset/{asset_id}", response_model=TermSuggestionResponse, status_code=201)
def suggest_for_asset(asset_id: int, db: Session = Depends(get_db)) -> TermSuggestionResponse:
    asset, suggestions = suggest_terms_for_asset(db, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    return TermSuggestionResponse(
        status="ok",
        asset_id=asset.id,
        asset_name=asset.asset_name,
        suggestions_created=len(suggestions),
        suggestions=suggestions,
    )
