from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class BusinessTerm(Base):
    __tablename__ = "business_terms"
    __table_args__ = (
        UniqueConstraint("term", "domain", name="uq_business_term_domain"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    term: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    domain: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    business_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    risks: Mapped[str | None] = mapped_column(Text, nullable=True)
    examples: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    ai_generated: Mapped[str] = mapped_column(String(10), nullable=False, default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    links: Mapped[list["TermAssetLink"]] = relationship(
        back_populates="term_ref",
        cascade="all, delete-orphan",
    )


class TermAssetLink(Base):
    __tablename__ = "term_asset_links"
    __table_args__ = (
        UniqueConstraint("term_id", "asset_id", "field_id", name="uq_term_asset_field_link"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    term_id: Mapped[int] = mapped_column(ForeignKey("business_terms.id"), nullable=False)
    asset_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id"), nullable=False)
    field_id: Mapped[int | None] = mapped_column(ForeignKey("data_fields.id"), nullable=True)
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    suggested_by: Mapped[str] = mapped_column(String(40), nullable=False, default="rule_based_ai")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    term_ref: Mapped[BusinessTerm] = relationship(back_populates="links")
    asset: Mapped["DataAsset"] = relationship("DataAsset")
    field: Mapped["DataField | None"] = relationship("DataField")


class AiEnrichmentRun(Base):
    __tablename__ = "ai_enrichment_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False, default="simulated-governance-agent")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="success")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
