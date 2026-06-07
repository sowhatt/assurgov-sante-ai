from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class QualityRule(Base):
    __tablename__ = "quality_rules"
    __table_args__ = (
        UniqueConstraint("rule_code", name="uq_quality_rule_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rule_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(40), nullable=False, default="Moyenne", index=True)
    rule_type: Mapped[str] = mapped_column(String(40), nullable=False, default="simulated")
    target_asset_id: Mapped[int | None] = mapped_column(ForeignKey("data_assets.id"), nullable=True)
    target_asset_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    sql_expression: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    target_asset: Mapped["DataAsset | None"] = relationship("DataAsset")
    results: Mapped[list["QualityResult"]] = relationship(back_populates="rule")
    anomalies: Mapped[list["QualityAnomaly"]] = relationship(back_populates="rule")


class QualityRun(Base):
    __tablename__ = "quality_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_label: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="success", index=True)
    rules_executed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    anomalies_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    critical_anomalies: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list["QualityResult"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )
    anomalies: Mapped[list["QualityAnomaly"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )


class QualityResult(Base):
    __tablename__ = "quality_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("quality_runs.id"), nullable=False, index=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("quality_rules.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="success")
    checked_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    anomaly_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_score: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped[QualityRun] = relationship(back_populates="results")
    rule: Mapped[QualityRule] = relationship(back_populates="results")


class QualityAnomaly(Base):
    __tablename__ = "quality_anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("quality_runs.id"), nullable=False, index=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("quality_rules.id"), nullable=False, index=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("data_assets.id"), nullable=True, index=True)
    field_id: Mapped[int | None] = mapped_column(ForeignKey("data_fields.id"), nullable=True)
    anomaly_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    business_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped[QualityRun] = relationship(back_populates="anomalies")
    rule: Mapped[QualityRule] = relationship(back_populates="anomalies")
    asset: Mapped["DataAsset | None"] = relationship("DataAsset")
    field: Mapped["DataField | None"] = relationship("DataField")
