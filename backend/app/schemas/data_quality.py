from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class QualityRuleCreate(BaseModel):
    rule_code: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=5, max_length=220)
    domain: str = Field(min_length=2, max_length=80)
    description: str | None = None
    severity: str = Field(default="Moyenne", max_length=40)
    rule_type: str = Field(default="simulated", max_length=40)
    target_asset_id: int | None = None
    target_asset_name: str | None = Field(default=None, max_length=160)
    sql_expression: str | None = None
    business_impact: str | None = None
    owner: str | None = Field(default=None, max_length=120)
    status: str = Field(default="active", max_length=40)


class QualityRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    title: str
    domain: str
    description: str | None = None
    severity: str
    rule_type: str
    target_asset_id: int | None = None
    target_asset_name: str | None = None
    sql_expression: str | None = None
    business_impact: str | None = None
    owner: str | None = None
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class QualityRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_label: str
    status: str
    rules_executed: int
    anomalies_found: int
    critical_anomalies: int
    message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class QualityResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    rule_id: int
    status: str
    checked_records: int
    anomaly_count: int
    quality_score: int
    message: str | None = None
    created_at: datetime | None = None


class QualityAnomalyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    rule_id: int
    asset_id: int | None = None
    field_id: int | None = None
    anomaly_key: str
    domain: str
    severity: str
    description: str
    business_impact: str | None = None
    sample_payload: dict[str, Any] | None = None
    status: str
    created_at: datetime | None = None


class QualityRuleImportResponse(BaseModel):
    status: str
    rules_upserted: int
    message: str


class QualityRunResponse(BaseModel):
    status: str
    run: QualityRunRead
    results: list[QualityResultRead]
    anomalies_sample: list[QualityAnomalyRead]
    message: str


class QualityRunDetailResponse(BaseModel):
    run: QualityRunRead
    results: list[QualityResultRead]
    anomalies: list[QualityAnomalyRead]


class QualitySummaryDomain(BaseModel):
    domain: str
    rules_count: int
    anomalies_count: int
    critical_anomalies: int


class QualitySummaryResponse(BaseModel):
    status: str
    rules_count: int
    active_rules_count: int
    runs_count: int
    anomalies_count: int
    critical_anomalies_count: int
    average_quality_score: float
    domains: list[QualitySummaryDomain]
