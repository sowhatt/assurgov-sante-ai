from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.data_quality import QualityRule
from app.schemas.data_quality import (
    QualityAnomalyRead,
    QualityRuleCreate,
    QualityRuleImportResponse,
    QualityRuleRead,
    QualityRunDetailResponse,
    QualityRunRead,
    QualityRunResponse,
    QualitySummaryResponse,
)
from app.services.data_quality_service import (
    create_quality_rule,
    get_quality_run_detail,
    get_quality_summary,
    list_anomalies,
    list_quality_rules,
    list_quality_runs,
    run_all_quality_rules,
    run_quality_rule,
    seed_quality_rules,
)

router = APIRouter(prefix="/data-quality", tags=["Data Quality"])


@router.post("/import-demo-rules", response_model=QualityRuleImportResponse, status_code=201)
def import_demo_quality_rules(db: Session = Depends(get_db)) -> QualityRuleImportResponse:
    result = seed_quality_rules(db)
    return QualityRuleImportResponse(
        status="ok",
        rules_upserted=int(result["rules_upserted"]),
        message="Règles Data Quality santé/prévoyance importées avec succès.",
    )


@router.get("/rules", response_model=list[QualityRuleRead])
def get_quality_rules(
    q: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[QualityRule]:
    return list_quality_rules(db, q=q, domain=domain, severity=severity, status=status)


@router.post("/rules", response_model=QualityRuleRead, status_code=201)
def post_quality_rule(payload: QualityRuleCreate, db: Session = Depends(get_db)) -> QualityRule:
    try:
        return create_quality_rule(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/rules/{rule_id}", response_model=QualityRuleRead)
def get_quality_rule(rule_id: int, db: Session = Depends(get_db)) -> QualityRule:
    rule = db.get(QualityRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Quality rule not found")
    return rule


@router.post("/rules/{rule_id}/run", response_model=QualityRunResponse, status_code=201)
def run_one_quality_rule(rule_id: int, db: Session = Depends(get_db)) -> QualityRunResponse:
    run, results, anomalies = run_quality_rule(db, rule_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Quality rule not found")
    return QualityRunResponse(
        status="ok",
        run=run,
        results=results,
        anomalies_sample=anomalies,
        message="Règle Data Quality exécutée en mode simulé.",
    )


@router.post("/run-all", response_model=QualityRunResponse, status_code=201)
def run_all_rules(db: Session = Depends(get_db)) -> QualityRunResponse:
    run, results, anomalies = run_all_quality_rules(db)
    return QualityRunResponse(
        status="ok",
        run=run,
        results=results,
        anomalies_sample=anomalies[:20],
        message="Toutes les règles Data Quality actives ont été exécutées en mode simulé.",
    )


@router.get("/runs", response_model=list[QualityRunRead])
def get_quality_runs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list:
    return list_quality_runs(db, limit=limit)


@router.get("/runs/{run_id}", response_model=QualityRunDetailResponse)
def get_quality_run(run_id: int, db: Session = Depends(get_db)) -> QualityRunDetailResponse:
    run, results, anomalies = get_quality_run_detail(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Quality run not found")
    return QualityRunDetailResponse(run=run, results=results, anomalies=anomalies)


@router.get("/anomalies", response_model=list[QualityAnomalyRead])
def get_anomalies(
    domain: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list:
    return list_anomalies(db, domain=domain, severity=severity, status=status, limit=limit)


@router.get("/summary", response_model=QualitySummaryResponse)
def get_summary(db: Session = Depends(get_db)) -> dict:
    return get_quality_summary(db)
