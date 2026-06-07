"""add glossary and ai enrichment tables

Revision ID: 0003_glossary_ai
Revises: 0002_data_source_scans
Create Date: 2026-05-20
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_glossary_ai"
down_revision = "0002_data_source_scans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "business_terms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("term", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=80), nullable=True),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("business_rules", sa.Text(), nullable=True),
        sa.Column("risks", sa.Text(), nullable=True),
        sa.Column("examples", sa.Text(), nullable=True),
        sa.Column("owner", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="draft"),
        sa.Column("ai_generated", sa.String(length=10), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("term", "domain", name="uq_business_term_domain"),
    )
    op.create_index(op.f("ix_business_terms_id"), "business_terms", ["id"], unique=False)
    op.create_index(op.f("ix_business_terms_term"), "business_terms", ["term"], unique=False)
    op.create_index(op.f("ix_business_terms_domain"), "business_terms", ["domain"], unique=False)

    op.create_table(
        "term_asset_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("term_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("field_id", sa.Integer(), nullable=True),
        sa.Column("confidence_score", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("suggested_by", sa.String(length=40), nullable=False, server_default="rule_based_ai"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["asset_id"], ["data_assets.id"]),
        sa.ForeignKeyConstraint(["field_id"], ["data_fields.id"]),
        sa.ForeignKeyConstraint(["term_id"], ["business_terms.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("term_id", "asset_id", "field_id", name="uq_term_asset_field_link"),
    )
    op.create_index(op.f("ix_term_asset_links_id"), "term_asset_links", ["id"], unique=False)

    op.create_table(
        "ai_enrichment_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("response", sa.JSON(), nullable=True),
        sa.Column("model_name", sa.String(length=80), nullable=False, server_default="simulated-governance-agent"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="success"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_enrichment_runs_id"), "ai_enrichment_runs", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_enrichment_runs_id"), table_name="ai_enrichment_runs")
    op.drop_table("ai_enrichment_runs")
    op.drop_index(op.f("ix_term_asset_links_id"), table_name="term_asset_links")
    op.drop_table("term_asset_links")
    op.drop_index(op.f("ix_business_terms_domain"), table_name="business_terms")
    op.drop_index(op.f("ix_business_terms_term"), table_name="business_terms")
    op.drop_index(op.f("ix_business_terms_id"), table_name="business_terms")
    op.drop_table("business_terms")
