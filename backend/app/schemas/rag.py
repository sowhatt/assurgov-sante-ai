from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class RagIndexResponse(BaseModel):
    status: str
    documents_indexed: int
    chunks_indexed: int
    provider: str
    message: str


class RagDocumentRead(BaseModel):
    id: int
    title: str
    source_type: str
    domain: str | None = None
    status: str
    metadata_json: dict[str, Any] | None = None
    owner: str | None = None
    confidentiality_level: str | None = "interne"
    version: str | None = "1.0"
    source_uri: str | None = None
    checksum: str | None = None
    effective_date: str | None = None
    expiration_date: str | None = None
    indexed_at: datetime | None = None
    created_at: datetime | None = None


class RagChunkRead(BaseModel):
    id: int
    document_id: int
    title: str
    domain: str | None = None
    source_type: str | None = None
    document_status: str | None = None
    confidentiality_level: str | None = None
    chunk_index: int
    content: str
    score: float | None = None
    metadata_json: dict[str, Any] | None = None


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=3)
    context_domain: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)
    include_to_review: bool = False


class RagSearchResponse(BaseModel):
    status: str
    query: str
    provider: str
    results: list[RagChunkRead]


class RagAskRequest(BaseModel):
    question: str = Field(min_length=3)
    context_domain: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)
    include_to_review: bool = False


class RagAskResponse(BaseModel):
    status: str
    answer: str
    sources: list[dict[str, Any]]
    provider: str
    model_name: str
    used_fallback: bool
    run_id: int | None = None


class RagUploadDocumentRequest(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    content: str = Field(min_length=20)
    domain: str | None = None
    source_type: str = Field(default="uploaded-document", max_length=80)
    owner: str | None = None
    confidentiality_level: Literal["public_interne", "interne", "confidentiel", "sensible", "restreint"] = "interne"
    version: str = "1.0"
    source_uri: str | None = None
    effective_date: str | None = None
    expiration_date: str | None = None
    metadata_json: dict[str, Any] | None = None


class RagDocumentActionResponse(BaseModel):
    status: str
    document_id: int
    document_status: str
    chunks_indexed: int | None = None
    message: str


class RagReindexResponse(BaseModel):
    status: str
    sources: list[dict[str, Any]]
    documents_indexed: int
    chunks_indexed: int
    provider: str
    message: str


class RagIngestionRunRead(BaseModel):
    id: int
    source_type: str
    status: str
    documents_indexed: int
    chunks_indexed: int
    provider: str
    message: str | None = None
    details_json: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
