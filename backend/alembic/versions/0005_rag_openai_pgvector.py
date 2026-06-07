"""Sprint 7: RAG tables with pgvector

Revision ID: 0005_rag_openai_pgvector
Revises: 0004_data_quality_engine
Create Date: 2026-05-21 00:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_rag_openai_pgvector"
down_revision = "0004_data_quality_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "rag_documents",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("title", sa.String(length=240), nullable=False, index=True),
        sa.Column("source_type", sa.String(length=80), nullable=False, server_default="demo"),
        sa.Column("domain", sa.String(length=80), nullable=True, index=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="indexed"),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("title", "source_type", name="uq_rag_document_title_source"),
    )

    op.create_table(
        "rag_chunks",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("rag_documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=80), nullable=False, index=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_rag_chunk_document_index"),
    )
    op.execute("ALTER TABLE rag_chunks ADD COLUMN embedding vector(1536)")
    op.create_index("ix_rag_chunks_embedding_hnsw", "rag_chunks", ["embedding"], postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"})

    op.create_table(
        "rag_query_logs",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("context_domain", sa.String(length=80), nullable=True),
        sa.Column("retrieved_chunks", sa.JSON(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False, server_default="simulated"),
        sa.Column("used_fallback", sa.String(length=10), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("rag_query_logs")
    op.drop_index("ix_rag_chunks_embedding_hnsw", table_name="rag_chunks")
    op.drop_table("rag_chunks")
    op.drop_table("rag_documents")
