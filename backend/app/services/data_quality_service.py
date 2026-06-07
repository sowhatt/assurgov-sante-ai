from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import DataAsset
from app.models.data_quality import QualityAnomaly, QualityResult, QualityRule, QualityRun
from app.schemas.data_quality import QualityRuleCreate


@dataclass(frozen=True)
class QualityRuleSeed:
    rule_code: str
    title: str
    domain: str
    severity: str
    target_asset_name: str
    description: str
    sql_expression: str
    business_impact: str
    owner: str = "Data Governance Office"
    checked_records: int = 1000
    anomaly_count: int = 0


QUALITY_RULE_SEEDS = [
    QualityRuleSeed(
        "DQ-001",
        "Prestation sans couverture active à la date de soin",
        "Couverture",
        "Haute",
        "F_PRESTATION_NOEMIE",
        "Vérifie que la date de soin est comprise dans une période de couverture active du bénéficiaire.",
        "Contrôler date_soin entre date_debut_couverture et date_fin_couverture dans BRIDGE_COUVERTURE_PERIODE.",
        "Risque de remboursement à tort ou de rejet injustifié si la temporalité de couverture est mal interprétée.",
        "MOA Prestations",
        12480,
        127,
    ),
    QualityRuleSeed(
        "DQ-002",
        "Affiliation sans contrat collectif valide",
        "Affiliation",
        "Haute",
        "DIM_AFFILIATION",
        "Vérifie qu'une affiliation active est rattachée à un contrat collectif valide.",
        "Vérifier id_contrat actif pour chaque affiliation et cohérence date_debut/date_fin.",
        "Risque d'ouverture de droits sur une police incorrecte ou inactive.",
        "Data Steward Santé",
        4320,
        42,
    ),
    QualityRuleSeed(
        "DQ-003",
        "Garantie inactive à la date de soin",
        "Garantie",
        "Haute",
        "REF_GARANTIE",
        "Vérifie que la garantie utilisée est active à la date de soin de la prestation.",
        "Comparer F_PRESTATION_NOEMIE.date_soin avec REF_GARANTIE.date_debut et date_fin.",
        "Risque de prise en charge sur une option ou un collège non applicable.",
        "MOA Contrats",
        12480,
        36,
    ),
    QualityRuleSeed(
        "DQ-004",
        "Portabilité supérieure à la durée autorisée",
        "Portabilité",
        "Haute",
        "BRIDGE_PORTABILITE_PERIODE",
        "Vérifie que la durée de portabilité respecte la durée autorisée et le plafond de 12 mois.",
        "Contrôler date_fin_portabilite, durée du dernier contrat et plafond de 12 mois.",
        "Risque de maintien de droits injustifié après fin de contrat de travail.",
        "MOA Contrats collectifs",
        780,
        31,
    ),
    QualityRuleSeed(
        "DQ-005",
        "Prestation remboursée hors période de portabilité",
        "Portabilité",
        "Haute",
        "F_PRESTATION_NOEMIE",
        "Vérifie qu'une prestation postérieure à la fin du contrat de travail est couverte par une portabilité valide.",
        "Comparer date_soin avec date_debut_portabilite et date_fin_portabilite.",
        "Risque de remboursement à tort pour un ancien salarié non couvert.",
        "MOA Prestations",
        12480,
        22,
    ),
    QualityRuleSeed(
        "DQ-006",
        "Acte dentaire ou optique incompatible avec la garantie",
        "Dentaire / Optique",
        "Moyenne",
        "REF_GARANTIE",
        "Vérifie la cohérence entre code acte, famille de soin et garantie active.",
        "Croiser code_acte avec famille_soin de REF_GARANTIE et règles de prise en charge.",
        "Erreur de niveau de remboursement et reporting métier faussé.",
        "MOA Prestations spécialisées",
        3820,
        19,
    ),
    QualityRuleSeed(
        "DQ-007",
        "Flux ROC sans engagement ou AMC reconnu",
        "ROC",
        "Haute",
        "ODS_ROC_ETABLISSEMENT",
        "Vérifie le numéro d'engagement, le code AMC et le rapprochement facture.",
        "Contrôler numero_engagement, code_amc et rapprochement facture / organisme complémentaire.",
        "Risque de rejet tiers payant ou de litige avec l'organisme complémentaire.",
        "Equipe Tiers Payant",
        920,
        38,
    ),
    QualityRuleSeed(
        "DQ-008",
        "DRE AMC non rapprochée avec une prestation ou facture",
        "DRE / SESAM-Vitale",
        "Moyenne",
        "F_DRE_AMC",
        "Vérifie le rapprochement entre DRE, facture, prestation, bénéficiaire, code acte et montant.",
        "Rapprocher DRE, facture, prestation, bénéficiaire, code acte et montant demandé.",
        "Risque de remboursement complémentaire non suivi ou de doublon de facturation.",
        "MOA Tiers Payant",
        1450,
        17,
    ),
]


STATUS_PASS = "success"
STATUS_WARNING = "warning"
STATUS_FAILED = "failed"


def _find_target_asset(db: Session, asset_name: str | None) -> DataAsset | None:
    if not asset_name:
        return None
    return db.scalar(
        select(DataAsset)
        .where(DataAsset.asset_name == asset_name)
        .order_by(DataAsset.id.desc())
    )


def seed_quality_rules(db: Session) -> dict[str, int]:
    upserted = 0
    for seed in QUALITY_RULE_SEEDS:
        target_asset = _find_target_asset(db, seed.target_asset_name)
        rule = db.scalar(select(QualityRule).where(QualityRule.rule_code == seed.rule_code))
        values = {
            "title": seed.title,
            "domain": seed.domain,
            "description": seed.description,
            "severity": seed.severity,
            "rule_type": "simulated",
            "target_asset_id": target_asset.id if target_asset else None,
            "target_asset_name": seed.target_asset_name,
            "sql_expression": seed.sql_expression,
            "business_impact": seed.business_impact,
            "owner": seed.owner,
            "status": "active",
        }
        if rule is None:
            rule = QualityRule(rule_code=seed.rule_code, **values)
            db.add(rule)
        else:
            for key, value in values.items():
                setattr(rule, key, value)
        upserted += 1
    db.commit()
    return {"rules_upserted": upserted}


def create_quality_rule(db: Session, payload: QualityRuleCreate) -> QualityRule:
    existing = db.scalar(select(QualityRule).where(QualityRule.rule_code == payload.rule_code))
    if existing is not None:
        raise ValueError("Quality rule already exists")
    rule = QualityRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def list_quality_rules(
    db: Session,
    q: str | None = None,
    domain: str | None = None,
    severity: str | None = None,
    status: str | None = None,
) -> list[QualityRule]:
    statement = select(QualityRule).order_by(QualityRule.rule_code)
    filters = []
    if q:
        like = f"%{q}%"
        filters.append(
            or_(
                QualityRule.rule_code.ilike(like),
                QualityRule.title.ilike(like),
                QualityRule.description.ilike(like),
                QualityRule.business_impact.ilike(like),
            )
        )
    if domain:
        filters.append(QualityRule.domain == domain)
    if severity:
        filters.append(QualityRule.severity == severity)
    if status:
        filters.append(QualityRule.status == status)
    if filters:
        statement = statement.where(and_(*filters))
    return list(db.scalars(statement).all())


def _seed_for_rule(rule: QualityRule) -> QualityRuleSeed | None:
    return next((seed for seed in QUALITY_RULE_SEEDS if seed.rule_code == rule.rule_code), None)


def _quality_score(checked_records: int, anomaly_count: int) -> int:
    if checked_records <= 0:
        return 100
    score = round(100 - (anomaly_count / checked_records) * 100)
    return max(0, min(100, score))


def _build_anomaly_samples(rule: QualityRule, anomaly_count: int) -> list[dict[str, Any]]:
    if anomaly_count <= 0:
        return []

    samples: list[dict[str, Any]] = []
    max_samples = min(5, anomaly_count)
    for index in range(1, max_samples + 1):
        samples.append(
            {
                "anomaly_key": f"{rule.rule_code}-SAMPLE-{index:03d}",
                "domain": rule.domain,
                "severity": rule.severity,
                "description": f"Exemple d'anomalie détectée pour {rule.rule_code} : {rule.title}.",
                "business_impact": rule.business_impact,
                "sample_payload": {
                    "rule_code": rule.rule_code,
                    "asset_name": rule.target_asset_name,
                    "beneficiaire_id": f"BEN-{1000 + index}",
                    "date_soin": "2026-03-15",
                    "montant": 125 + index,
                    "reason": rule.description,
                },
            }
        )
    return samples


def run_quality_rule(db: Session, rule_id: int) -> tuple[QualityRun | None, list[QualityResult], list[QualityAnomaly]]:
    rule = db.get(QualityRule, rule_id)
    if rule is None:
        return None, [], []

    seed = _seed_for_rule(rule)
    checked_records = seed.checked_records if seed else 1000
    anomaly_count = seed.anomaly_count if seed else 0
    score = _quality_score(checked_records, anomaly_count)
    result_status = STATUS_PASS if anomaly_count == 0 else STATUS_WARNING

    run = QualityRun(
        run_label=f"Run {rule.rule_code} - {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')}",
        status="success",
        rules_executed=1,
        anomalies_found=anomaly_count,
        critical_anomalies=anomaly_count if rule.severity == "Haute" else 0,
        message=f"Règle {rule.rule_code} exécutée en mode simulé.",
        finished_at=datetime.now(UTC),
    )
    db.add(run)
    db.flush()

    result = QualityResult(
        run_id=run.id,
        rule_id=rule.id,
        status=result_status,
        checked_records=checked_records,
        anomaly_count=anomaly_count,
        quality_score=score,
        message=f"{anomaly_count} anomalie(s) détectée(s) sur {checked_records} enregistrements contrôlés.",
    )
    db.add(result)

    anomalies: list[QualityAnomaly] = []
    for sample in _build_anomaly_samples(rule, anomaly_count):
        anomaly = QualityAnomaly(
            run_id=run.id,
            rule_id=rule.id,
            asset_id=rule.target_asset_id,
            anomaly_key=sample["anomaly_key"],
            domain=sample["domain"],
            severity=sample["severity"],
            description=sample["description"],
            business_impact=sample["business_impact"],
            sample_payload=sample["sample_payload"],
            status="open",
        )
        db.add(anomaly)
        anomalies.append(anomaly)

    db.commit()
    db.refresh(run)
    db.refresh(result)
    for anomaly in anomalies:
        db.refresh(anomaly)
    return run, [result], anomalies


def run_all_quality_rules(db: Session) -> tuple[QualityRun, list[QualityResult], list[QualityAnomaly]]:
    rules = list_quality_rules(db, status="active")
    run = QualityRun(
        run_label=f"Run complet Data Quality - {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')}",
        status="success",
        rules_executed=len(rules),
        anomalies_found=0,
        critical_anomalies=0,
        message="Exécution complète des règles Data Quality en mode simulé.",
        finished_at=datetime.now(UTC),
    )
    db.add(run)
    db.flush()

    results: list[QualityResult] = []
    anomalies: list[QualityAnomaly] = []
    for rule in rules:
        seed = _seed_for_rule(rule)
        checked_records = seed.checked_records if seed else 1000
        anomaly_count = seed.anomaly_count if seed else 0
        score = _quality_score(checked_records, anomaly_count)
        result = QualityResult(
            run_id=run.id,
            rule_id=rule.id,
            status=STATUS_PASS if anomaly_count == 0 else STATUS_WARNING,
            checked_records=checked_records,
            anomaly_count=anomaly_count,
            quality_score=score,
            message=f"{anomaly_count} anomalie(s) détectée(s) sur {checked_records} enregistrements contrôlés.",
        )
        db.add(result)
        results.append(result)
        run.anomalies_found += anomaly_count
        if rule.severity == "Haute":
            run.critical_anomalies += anomaly_count

        for sample in _build_anomaly_samples(rule, anomaly_count):
            anomaly = QualityAnomaly(
                run_id=run.id,
                rule_id=rule.id,
                asset_id=rule.target_asset_id,
                anomaly_key=sample["anomaly_key"],
                domain=sample["domain"],
                severity=sample["severity"],
                description=sample["description"],
                business_impact=sample["business_impact"],
                sample_payload=sample["sample_payload"],
                status="open",
            )
            db.add(anomaly)
            anomalies.append(anomaly)

    db.commit()
    db.refresh(run)
    for result in results:
        db.refresh(result)
    for anomaly in anomalies:
        db.refresh(anomaly)
    return run, results, anomalies


def list_quality_runs(db: Session, limit: int = 50) -> list[QualityRun]:
    statement = select(QualityRun).order_by(QualityRun.started_at.desc(), QualityRun.id.desc()).limit(limit)
    return list(db.scalars(statement).all())


def get_quality_run_detail(db: Session, run_id: int) -> tuple[QualityRun | None, list[QualityResult], list[QualityAnomaly]]:
    run = db.scalar(
        select(QualityRun)
        .where(QualityRun.id == run_id)
        .options(selectinload(QualityRun.results), selectinload(QualityRun.anomalies))
    )
    if run is None:
        return None, [], []
    return run, list(run.results), list(run.anomalies)


def list_anomalies(
    db: Session,
    domain: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[QualityAnomaly]:
    statement = select(QualityAnomaly).order_by(QualityAnomaly.created_at.desc(), QualityAnomaly.id.desc()).limit(limit)
    filters = []
    if domain:
        filters.append(QualityAnomaly.domain == domain)
    if severity:
        filters.append(QualityAnomaly.severity == severity)
    if status:
        filters.append(QualityAnomaly.status == status)
    if filters:
        statement = statement.where(and_(*filters))
    return list(db.scalars(statement).all())


def get_quality_summary(db: Session) -> dict[str, Any]:
    rules_count = db.scalar(select(func.count(QualityRule.id))) or 0
    active_rules_count = db.scalar(select(func.count(QualityRule.id)).where(QualityRule.status == "active")) or 0
    runs_count = db.scalar(select(func.count(QualityRun.id))) or 0
    anomalies_count = db.scalar(select(func.count(QualityAnomaly.id))) or 0
    critical_anomalies_count = (
        db.scalar(select(func.count(QualityAnomaly.id)).where(QualityAnomaly.severity == "Haute")) or 0
    )
    average_quality_score = db.scalar(select(func.avg(QualityResult.quality_score)))

    domain_rows = db.execute(
        select(
            QualityRule.domain,
            func.count(QualityRule.id),
        )
        .group_by(QualityRule.domain)
        .order_by(QualityRule.domain)
    ).all()

    domains = []
    for domain, domain_rules_count in domain_rows:
        domain_anomalies = db.scalar(
            select(func.count(QualityAnomaly.id)).where(QualityAnomaly.domain == domain)
        ) or 0
        domain_critical = db.scalar(
            select(func.count(QualityAnomaly.id)).where(
                QualityAnomaly.domain == domain,
                QualityAnomaly.severity == "Haute",
            )
        ) or 0
        domains.append(
            {
                "domain": domain,
                "rules_count": int(domain_rules_count),
                "anomalies_count": int(domain_anomalies),
                "critical_anomalies": int(domain_critical),
            }
        )

    return {
        "status": "ok",
        "rules_count": int(rules_count),
        "active_rules_count": int(active_rules_count),
        "runs_count": int(runs_count),
        "anomalies_count": int(anomalies_count),
        "critical_anomalies_count": int(critical_anomalies_count),
        "average_quality_score": round(float(average_quality_score or 100.0), 2),
        "domains": domains,
    }
