"""add data quality engine tables

Revision ID: 0004_data_quality_engine
Revises: 0003_glossary_ai
Create Date: 2026-05-20
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_data_quality_engine"
down_revision = "0003_glossary_ai"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quality_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("rule_code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("domain", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("severity", sa.String(length=40), nullable=False, server_default="Moyenne"),
        sa.Column("rule_type", sa.String(length=40), nullable=False, server_default="simulated"),
        sa.Column("target_asset_id", sa.Integer(), nullable=True),
        sa.Column("target_asset_name", sa.String(length=160), nullable=True),
        sa.Column("sql_expression", sa.Text(), nullable=True),
        sa.Column("business_impact", sa.Text(), nullable=True),
        sa.Column("owner", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["target_asset_id"], ["data_assets.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rule_code", name="uq_quality_rule_code"),
    )
    op.create_index(op.f("ix_quality_rules_id"), "quality_rules", ["id"], unique=False)
    op.create_index(op.f("ix_quality_rules_rule_code"), "quality_rules", ["rule_code"], unique=False)
    op.create_index(op.f("ix_quality_rules_domain"), "quality_rules", ["domain"], unique=False)
    op.create_index(op.f("ix_quality_rules_severity"), "quality_rules", ["severity"], unique=False)
    op.create_index(op.f("ix_quality_rules_status"), "quality_rules", ["status"], unique=False)

    op.create_table(
        "quality_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_label", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="success"),
        sa.Column("rules_executed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("anomalies_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("critical_anomalies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_quality_runs_id"), "quality_runs", ["id"], unique=False)
    op.create_index(op.f("ix_quality_runs_status"), "quality_runs", ["status"], unique=False)

    op.create_table(
        "quality_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="success"),
        sa.Column("checked_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("anomaly_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quality_score", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["rule_id"], ["quality_rules.id"]),
        sa.ForeignKeyConstraint(["run_id"], ["quality_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_quality_results_id"), "quality_results", ["id"], unique=False)
    op.create_index(op.f("ix_quality_results_run_id"), "quality_results", ["run_id"], unique=False)
    op.create_index(op.f("ix_quality_results_rule_id"), "quality_results", ["rule_id"], unique=False)

    op.create_table(
        "quality_anomalies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=True),
        sa.Column("field_id", sa.Integer(), nullable=True),
        sa.Column("anomaly_key", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("business_impact", sa.Text(), nullable=True),
        sa.Column("sample_payload", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["asset_id"], ["data_assets.id"]),
        sa.ForeignKeyConstraint(["field_id"], ["data_fields.id"]),
        sa.ForeignKeyConstraint(["rule_id"], ["quality_rules.id"]),
        sa.ForeignKeyConstraint(["run_id"], ["quality_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_quality_anomalies_id"), "quality_anomalies", ["id"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_run_id"), "quality_anomalies", ["run_id"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_rule_id"), "quality_anomalies", ["rule_id"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_asset_id"), "quality_anomalies", ["asset_id"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_anomaly_key"), "quality_anomalies", ["anomaly_key"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_domain"), "quality_anomalies", ["domain"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_severity"), "quality_anomalies", ["severity"], unique=False)
    op.create_index(op.f("ix_quality_anomalies_status"), "quality_anomalies", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_quality_anomalies_status"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_severity"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_domain"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_anomaly_key"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_asset_id"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_rule_id"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_run_id"), table_name="quality_anomalies")
    op.drop_index(op.f("ix_quality_anomalies_id"), table_name="quality_anomalies")
    op.drop_table("quality_anomalies")

    op.drop_index(op.f("ix_quality_results_rule_id"), table_name="quality_results")
    op.drop_index(op.f("ix_quality_results_run_id"), table_name="quality_results")
    op.drop_index(op.f("ix_quality_results_id"), table_name="quality_results")
    op.drop_table("quality_results")

    op.drop_index(op.f("ix_quality_runs_status"), table_name="quality_runs")
    op.drop_index(op.f("ix_quality_runs_id"), table_name="quality_runs")
    op.drop_table("quality_runs")

    op.drop_index(op.f("ix_quality_rules_status"), table_name="quality_rules")
    op.drop_index(op.f("ix_quality_rules_severity"), table_name="quality_rules")
    op.drop_index(op.f("ix_quality_rules_domain"), table_name="quality_rules")
    op.drop_index(op.f("ix_quality_rules_rule_code"), table_name="quality_rules")
    op.drop_index(op.f("ix_quality_rules_id"), table_name="quality_rules")
    op.drop_table("quality_rules")
