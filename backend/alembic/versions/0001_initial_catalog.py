"""initial catalog tables

Revision ID: 0001_initial_catalog
Revises:
Create Date: 2026-05-19
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_catalog"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_read_only", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_data_sources_id"), "data_sources", ["id"], unique=False)

    op.create_table(
        "data_assets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data_source_id", sa.Integer(), nullable=False),
        sa.Column("schema_name", sa.String(length=120), nullable=False),
        sa.Column("asset_name", sa.String(length=160), nullable=False),
        sa.Column("asset_type", sa.String(length=50), nullable=False),
        sa.Column("domain", sa.String(length=80), nullable=True),
        sa.Column("owner", sa.String(length=120), nullable=True),
        sa.Column("criticality", sa.String(length=40), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("data_source_id", "schema_name", "asset_name", name="uq_asset_per_source"),
    )
    op.create_index(op.f("ix_data_assets_id"), "data_assets", ["id"], unique=False)

    op.create_table(
        "data_fields",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("field_name", sa.String(length=160), nullable=False),
        sa.Column("data_type", sa.String(length=80), nullable=False),
        sa.Column("ordinal_position", sa.Integer(), nullable=True),
        sa.Column("is_nullable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("business_term", sa.String(length=120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["asset_id"], ["data_assets.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("asset_id", "field_name", name="uq_field_per_asset"),
    )
    op.create_index(op.f("ix_data_fields_id"), "data_fields", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_data_fields_id"), table_name="data_fields")
    op.drop_table("data_fields")
    op.drop_index(op.f("ix_data_assets_id"), table_name="data_assets")
    op.drop_table("data_assets")
    op.drop_index(op.f("ix_data_sources_id"), table_name="data_sources")
    op.drop_table("data_sources")
