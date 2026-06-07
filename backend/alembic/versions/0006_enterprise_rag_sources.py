"""Sprint 7bis: enterprise RAG sources, metadata and ingestion runs

Revision ID: 0006_enterprise_rag_sources
Revises: 0005_rag_openai_pgvector
Create Date: 2026-05-21 01:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0006_enterprise_rag_sources"
down_revision = "0005_rag_openai_pgvector"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("rag_documents", sa.Column("owner", sa.String(length=120), nullable=True))
    op.add_column(
        "rag_documents",
        sa.Column("confidentiality_level", sa.String(length=40), nullable=False, server_default="interne"),
    )
    op.add_column(
        "rag_documents",
        sa.Column("version", sa.String(length=40), nullable=False, server_default="1.0"),
    )
    op.add_column("rag_documents", sa.Column("source_uri", sa.String(length=500), nullable=True))
    op.add_column("rag_documents", sa.Column("checksum", sa.String(length=80), nullable=True))
    op.add_column("rag_documents", sa.Column("effective_date", sa.String(length=40), nullable=True))
    op.add_column("rag_documents", sa.Column("expiration_date", sa.String(length=40), nullable=True))
    op.add_column("rag_documents", sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_rag_documents_source_type", "rag_documents", ["source_type"])
    op.create_index("ix_rag_documents_status", "rag_documents", ["status"])
    op.create_index("ix_rag_documents_checksum", "rag_documents", ["checksum"])

    op.create_table(
        "rag_ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("source_type", sa.String(length=80), nullable=False, index=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="success", index=True),
        sa.Column("documents_indexed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunks_indexed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("provider", sa.String(length=40), nullable=False, server_default="simulated"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("rag_ingestion_runs")
    op.drop_index("ix_rag_documents_checksum", table_name="rag_documents")
    op.drop_index("ix_rag_documents_status", table_name="rag_documents")
    op.drop_index("ix_rag_documents_source_type", table_name="rag_documents")
    op.drop_column("rag_documents", "indexed_at")
    op.drop_column("rag_documents", "expiration_date")
    op.drop_column("rag_documents", "effective_date")
    op.drop_column("rag_documents", "checksum")
    op.drop_column("rag_documents", "source_uri")
    op.drop_column("rag_documents", "version")
    op.drop_column("rag_documents", "confidentiality_level")
    op.drop_column("rag_documents", "owner")
