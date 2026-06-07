from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BusinessTermCreate(BaseModel):
    term: str = Field(min_length=2, max_length=120)
    domain: str | None = Field(default=None, max_length=80)
    definition: str = Field(min_length=5)
    business_rules: str | None = None
    risks: str | None = None
    examples: str | None = None
    owner: str | None = Field(default=None, max_length=120)
    status: str = Field(default="draft", max_length=40)
    ai_generated: str = Field(default="false", max_length=10)


class BusinessTermRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term: str
    domain: str | None = None
    definition: str
    business_rules: str | None = None
    risks: str | None = None
    examples: str | None = None
    owner: str | None = None
    status: str
    ai_generated: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class GlossaryImportResponse(BaseModel):
    status: str
    terms_upserted: int
    message: str


class TermSuggestionRead(BaseModel):
    term_id: int
    term: str
    domain: str | None = None
    asset_id: int
    field_id: int | None = None
    field_name: str | None = None
    confidence_score: int
    reason: str


class TermSuggestionResponse(BaseModel):
    status: str
    asset_id: int
    asset_name: str
    suggestions_created: int
    suggestions: list[TermSuggestionRead]


class AssetEnrichmentResponse(BaseModel):
    status: str
    asset_id: int
    asset_name: str
    domain: str | None = None
    description: str
    critical_fields: list[str]
    suggested_terms: list[str]
    recommended_quality_rules: list[str]
    business_risks: list[str]
    run_id: int | None = None


class AiChatRequest(BaseModel):
    question: str = Field(min_length=3)
    context_asset_id: int | None = None
    context_domain: str | None = None


class AiChatResponse(BaseModel):
    status: str
    answer: str
    sources: list[dict[str, Any]] = []
    run_id: int | None = None
