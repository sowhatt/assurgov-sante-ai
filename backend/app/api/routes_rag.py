from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.schemas.rag import (
    RagAskRequest,
    RagAskResponse,
    RagChunkRead,
    RagDocumentActionResponse,
    RagDocumentRead,
    RagIndexResponse,
    RagIngestionRunRead,
    RagReindexResponse,
    RagSearchRequest,
    RagSearchResponse,
    RagUploadDocumentRequest,
)
from app.services.rag_service import (
    answer_with_rag,
    index_catalog_documents,
    index_demo_documents,
    index_glossary_documents,
    index_quality_rule_documents,
    list_chunks,
    list_documents,
    list_ingestion_runs,
    reindex_enterprise_sources,
    search_chunks,
    upload_document as upload_rag_document,
    validate_document,
)

router = APIRouter(prefix="/rag", tags=["RAG"])


@router.post("/index-demo", response_model=RagIndexResponse)
def index_demo_corpus(db: Session = Depends(get_db)) -> RagIndexResponse:
    result = index_demo_documents(db)
    return RagIndexResponse(
        status="ok",
        documents_indexed=result["documents_indexed"],
        chunks_indexed=result["chunks_indexed"],
        provider=result["provider"],
        message="Corpus démo Sprint 7 indexé dans PostgreSQL + pgvector.",
    )


@router.post("/index-catalog", response_model=RagIndexResponse)
def index_catalog_corpus(db: Session = Depends(get_db)) -> RagIndexResponse:
    result = index_catalog_documents(db)
    return RagIndexResponse(
        status="ok",
        documents_indexed=result["documents_indexed"],
        chunks_indexed=result["chunks_indexed"],
        provider=result["provider"],
        message="Catalogue data indexé dans le RAG entreprise.",
    )


@router.post("/index-glossary", response_model=RagIndexResponse)
def index_glossary_corpus(db: Session = Depends(get_db)) -> RagIndexResponse:
    result = index_glossary_documents(db)
    return RagIndexResponse(
        status="ok",
        documents_indexed=result["documents_indexed"],
        chunks_indexed=result["chunks_indexed"],
        provider=result["provider"],
        message="Glossaire métier indexé dans le RAG entreprise.",
    )


@router.post("/index-quality-rules", response_model=RagIndexResponse)
def index_quality_rules_corpus(db: Session = Depends(get_db)) -> RagIndexResponse:
    result = index_quality_rule_documents(db)
    return RagIndexResponse(
        status="ok",
        documents_indexed=result["documents_indexed"],
        chunks_indexed=result["chunks_indexed"],
        provider=result["provider"],
        message="Règles Data Quality indexées dans le RAG entreprise.",
    )


@router.post("/reindex", response_model=RagReindexResponse)
def reindex_all_enterprise_sources(db: Session = Depends(get_db)) -> RagReindexResponse:
    result = reindex_enterprise_sources(db)
    return RagReindexResponse(
        status="ok",
        sources=result["sources"],
        documents_indexed=result["documents_indexed"],
        chunks_indexed=result["chunks_indexed"],
        provider=result["provider"],
        message="Sources entreprise réindexées : catalogue, glossaire et règles qualité.",
    )


@router.post("/upload-document", response_model=RagDocumentActionResponse)
def upload_document(payload: RagUploadDocumentRequest, db: Session = Depends(get_db)) -> RagDocumentActionResponse:
    document, chunks_indexed = upload_rag_document(
        db,
        title=payload.title,
        content=payload.content,
        domain=payload.domain,
        source_type=payload.source_type,
        owner=payload.owner,
        confidentiality_level=payload.confidentiality_level,
        version=payload.version,
        source_uri=payload.source_uri,
        effective_date=payload.effective_date,
        expiration_date=payload.expiration_date,
        metadata_json=payload.metadata_json,
    )
    return RagDocumentActionResponse(
        status="ok",
        document_id=document.id,
        document_status=document.status,
        chunks_indexed=chunks_indexed,
        message="Document chargé et découpé en chunks. Il reste en to_review tant qu'un data steward ne l'a pas validé.",
    )


@router.get("/documents", response_model=list[RagDocumentRead])
def get_rag_documents(
    source_type: str | None = None,
    domain: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[RagDocumentRead]:
    return [
        RagDocumentRead.model_validate(document, from_attributes=True)
        for document in list_documents(db, source_type=source_type, domain=domain, status=status)
    ]


@router.post("/documents/{document_id}/validate", response_model=RagDocumentActionResponse)
def validate_rag_document(document_id: int, db: Session = Depends(get_db)) -> RagDocumentActionResponse:
    document = validate_document(db, document_id, target_status="validated")
    if document is None:
        raise HTTPException(status_code=404, detail="RAG document not found")
    return RagDocumentActionResponse(
        status="ok",
        document_id=document.id,
        document_status=document.status,
        chunks_indexed=None,
        message="Document validé. Ses chunks sont désormais utilisables comme source forte par l'agent IA.",
    )


@router.get("/ingestion-runs", response_model=list[RagIngestionRunRead])
def get_ingestion_runs(limit: int = 20, db: Session = Depends(get_db)) -> list[RagIngestionRunRead]:
    return [RagIngestionRunRead.model_validate(run, from_attributes=True) for run in list_ingestion_runs(db, limit=limit)]


@router.get("/chunks", response_model=list[RagChunkRead])
def get_rag_chunks(limit: int = 50, db: Session = Depends(get_db)) -> list[RagChunkRead]:
    return [RagChunkRead(**chunk) for chunk in list_chunks(db, limit=limit)]


@router.post("/search", response_model=RagSearchResponse)
def semantic_search(payload: RagSearchRequest, db: Session = Depends(get_db)) -> RagSearchResponse:
    results = search_chunks(
        db,
        query=payload.query,
        context_domain=payload.context_domain,
        top_k=payload.top_k,
        include_to_review=payload.include_to_review,
    )
    return RagSearchResponse(
        status="ok",
        query=payload.query,
        provider="openai" if settings.use_openai else "simulated",
        results=[RagChunkRead(**result) for result in results],
    )


@router.post("/ask", response_model=RagAskResponse)
def ask_rag_agent(payload: RagAskRequest, db: Session = Depends(get_db)) -> RagAskResponse:
    answer, sources, run_id, provider, model_name, used_fallback = answer_with_rag(
        db,
        question=payload.question,
        context_domain=payload.context_domain,
        top_k=payload.top_k,
        include_to_review=payload.include_to_review,
    )
    return RagAskResponse(
        status="ok",
        answer=answer,
        sources=sources,
        provider=provider,
        model_name=model_name,
        used_fallback=used_fallback,
        run_id=run_id,
    )
