from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_read_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    environment: Mapped[str | None] = mapped_column(String(40), nullable=True, default="dev")
    connection_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    connection_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_scan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assets: Mapped[list["DataAsset"]] = relationship(
        back_populates="data_source",
        cascade="all, delete-orphan",
    )
    scans: Mapped[list["DataSourceScan"]] = relationship(
        back_populates="data_source",
        cascade="all, delete-orphan",
    )


class DataAsset(Base):
    __tablename__ = "data_assets"
    __table_args__ = (
        UniqueConstraint("data_source_id", "schema_name", "asset_name", name="uq_asset_per_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    schema_name: Mapped[str] = mapped_column(String(120), nullable=False, default="dbo")
    asset_name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(80), nullable=True)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    criticality: Mapped[str | None] = mapped_column(String(40), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    data_source: Mapped[DataSource] = relationship(back_populates="assets")
    fields: Mapped[list["DataField"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
    )


class DataField(Base):
    __tablename__ = "data_fields"
    __table_args__ = (
        UniqueConstraint("asset_id", "field_name", name="uq_field_per_asset"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("data_assets.id"), nullable=False)
    field_name: Mapped[str] = mapped_column(String(160), nullable=False)
    data_type: Mapped[str] = mapped_column(String(80), nullable=False)
    ordinal_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_nullable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    business_term: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    asset: Mapped[DataAsset] = relationship(back_populates="fields")


class DataSourceScan(Base):
    __tablename__ = "data_source_scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    scan_type: Mapped[str] = mapped_column(String(50), nullable=False, default="metadata")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="success")
    assets_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fields_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    data_source: Mapped[DataSource] = relationship(back_populates="scans")
