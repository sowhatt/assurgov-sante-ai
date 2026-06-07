from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def seed_enterprise_sources():
    client.post("/api/v1/catalog/import-demo")
    client.post("/api/v1/glossary/import-demo")
    client.post("/api/v1/data-quality/import-demo-rules")


def test_index_catalog_glossary_and_quality_rules_into_rag():
    seed_enterprise_sources()

    catalog = client.post("/api/v1/rag/index-catalog")
    glossary = client.post("/api/v1/rag/index-glossary")
    rules = client.post("/api/v1/rag/index-quality-rules")

    assert catalog.status_code == 200
    assert glossary.status_code == 200
    assert rules.status_code == 200
    assert catalog.json()["documents_indexed"] >= 5
    assert glossary.json()["documents_indexed"] >= 5
    assert rules.json()["documents_indexed"] >= 5

    docs = client.get("/api/v1/rag/documents", params={"source_type": "catalog"})
    assert docs.status_code == 200
    assert any("F_PRESTATION_NOEMIE" in item["title"] for item in docs.json())


def test_reindex_enterprise_sources_returns_summary():
    seed_enterprise_sources()
    response = client.post("/api/v1/rag/reindex")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["documents_indexed"] >= 15
    assert {source["source_type"] for source in payload["sources"]} == {"catalog", "glossary", "quality-rules"}


def test_rag_search_can_find_quality_rule_after_reindex():
    seed_enterprise_sources()
    client.post("/api/v1/rag/reindex")
    response = client.post(
        "/api/v1/rag/search",
        json={
            "query": "prestation remboursée hors période de portabilité DQ-005",
            "context_domain": "Portabilité",
            "top_k": 5,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["results"]
    assert any("DQ-005" in result["content"] or "portabilité" in result["content"].lower() for result in payload["results"])


def test_uploaded_document_requires_validation_before_default_search():
    response = client.post(
        "/api/v1/rag/upload-document",
        json={
            "title": "Procédure test portabilité entreprise",
            "domain": "Portabilité",
            "source_type": "uploaded-test",
            "owner": "QA Data Steward",
            "confidentiality_level": "interne",
            "content": "Procédure interne de test. Le mot unique RAGVALIDATIONTEST confirme que la source uploadée passe par une validation data steward avant usage.",
        },
    )
    assert response.status_code == 200
    uploaded = response.json()
    assert uploaded["document_status"] == "to_review"

    hidden = client.post(
        "/api/v1/rag/search",
        json={"query": "RAGVALIDATIONTEST", "top_k": 5},
    )
    assert hidden.status_code == 200
    assert all("RAGVALIDATIONTEST" not in item["content"] for item in hidden.json()["results"])

    validate = client.post(f"/api/v1/rag/documents/{uploaded['document_id']}/validate")
    assert validate.status_code == 200
    assert validate.json()["document_status"] == "validated"

    visible = client.post(
        "/api/v1/rag/search",
        json={"query": "RAGVALIDATIONTEST", "top_k": 5},
    )
    assert visible.status_code == 200
    assert any("RAGVALIDATIONTEST" in item["content"] for item in visible.json()["results"])


def test_ingestion_runs_are_auditable():
    seed_enterprise_sources()
    client.post("/api/v1/rag/reindex")
    response = client.get("/api/v1/rag/ingestion-runs", params={"limit": 10})
    assert response.status_code == 200
    payload = response.json()
    assert payload
    assert all("source_type" in item and "documents_indexed" in item for item in payload)
