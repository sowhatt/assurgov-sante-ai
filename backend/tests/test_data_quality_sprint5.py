from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def ensure_quality_rules():
    client.post("/api/v1/catalog/import-demo")
    response = client.post("/api/v1/data-quality/import-demo-rules")
    assert response.status_code == 201
    return response.json()


def test_import_demo_quality_rules_contains_core_controls():
    payload = ensure_quality_rules()
    assert payload["status"] == "ok"
    assert payload["rules_upserted"] >= 8

    response = client.get("/api/v1/data-quality/rules")
    assert response.status_code == 200
    rules = response.json()
    codes = {rule["rule_code"] for rule in rules}
    assert "DQ-001" in codes
    assert "DQ-004" in codes
    assert "DQ-007" in codes


def test_filter_quality_rules_by_portability_domain():
    ensure_quality_rules()
    response = client.get("/api/v1/data-quality/rules", params={"domain": "Portabilité"})
    assert response.status_code == 200
    rules = response.json()
    assert len(rules) >= 2
    assert all(rule["domain"] == "Portabilité" for rule in rules)


def test_create_custom_quality_rule_contract():
    code = f"DQ-TST-{uuid4().hex[:6]}"
    response = client.post(
        "/api/v1/data-quality/rules",
        json={
            "rule_code": code,
            "title": "Règle de test sur un flux santé",
            "domain": "Tests",
            "description": "Contrôle de test pour valider le contrat API.",
            "severity": "Moyenne",
            "rule_type": "simulated",
            "sql_expression": "SELECT 1",
            "business_impact": "Aucun impact métier, règle de test.",
            "owner": "QA",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["rule_code"] == code
    assert payload["status"] == "active"


def test_run_quality_rule_creates_run_results_and_anomaly_samples():
    ensure_quality_rules()
    rules_response = client.get("/api/v1/data-quality/rules", params={"q": "DQ-001"})
    assert rules_response.status_code == 200
    rule = next(item for item in rules_response.json() if item["rule_code"] == "DQ-001")

    response = client.post(f"/api/v1/data-quality/rules/{rule['id']}/run")
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["run"]["rules_executed"] == 1
    assert payload["run"]["anomalies_found"] >= 1
    assert payload["results"][0]["anomaly_count"] >= 1
    assert payload["anomalies_sample"]


def test_quality_run_detail_is_readable():
    ensure_quality_rules()
    rules_response = client.get("/api/v1/data-quality/rules", params={"q": "DQ-004"})
    rule = next(item for item in rules_response.json() if item["rule_code"] == "DQ-004")
    run_response = client.post(f"/api/v1/data-quality/rules/{rule['id']}/run")
    run_id = run_response.json()["run"]["id"]

    response = client.get(f"/api/v1/data-quality/runs/{run_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["run"]["id"] == run_id
    assert payload["results"]
    assert payload["anomalies"]


def test_quality_summary_returns_domain_breakdown():
    ensure_quality_rules()
    client.post("/api/v1/data-quality/run-all")
    response = client.get("/api/v1/data-quality/summary")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["rules_count"] >= 8
    assert payload["runs_count"] >= 1
    assert payload["average_quality_score"] <= 100
    assert any(domain["domain"] == "Portabilité" for domain in payload["domains"])


def test_quality_anomalies_can_be_filtered_by_severity():
    ensure_quality_rules()
    client.post("/api/v1/data-quality/run-all")
    response = client.get("/api/v1/data-quality/anomalies", params={"severity": "Haute", "limit": 20})
    assert response.status_code == 200
    anomalies = response.json()
    assert anomalies
    assert all(anomaly["severity"] == "Haute" for anomaly in anomalies)


def test_unknown_quality_rule_returns_404():
    response = client.post("/api/v1/data-quality/rules/999999/run")
    assert response.status_code == 404
