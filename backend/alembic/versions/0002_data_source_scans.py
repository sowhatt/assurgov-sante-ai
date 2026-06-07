"""add data source scan history

Revision ID: 0002_data_source_scans
Revises: 0001_initial_catalog
Create Date: 2026-05-20
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_data_source_scans"
down_revision = "0001_initial_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("data_sources", sa.Column("environment", sa.String(length=40), nullable=True))
    op.add_column("data_sources", sa.Column("connection_metadata", sa.JSON(), nullable=True))
    op.add_column("data_sources", sa.Column("connection_status", sa.String(length=40), nullable=True))
    op.add_column("data_sources", sa.Column("last_scan_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "data_source_scans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data_source_id", sa.Integer(), nullable=False),
        sa.Column("scan_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("assets_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fields_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("source_snapshot", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_data_source_scans_id"), "data_source_scans", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_data_source_scans_id"), table_name="data_source_scans")
    op.drop_table("data_source_scans")
    op.drop_column("data_sources", "last_scan_at")
    op.drop_column("data_sources", "connection_status")
    op.drop_column("data_sources", "connection_metadata")
    op.drop_column("data_sources", "environment")
