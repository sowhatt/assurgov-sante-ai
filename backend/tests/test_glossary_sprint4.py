from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_import_demo_glossary_contains_core_health_terms():
    response = client.post("/api/v1/glossary/import-demo")
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["terms_upserted"] >= 10

    terms_response = client.get("/api/v1/glossary/terms", params={"q": "Portabilité"})
    assert terms_response.status_code == 200
    terms = terms_response.json()
    assert any(term["term"] == "Portabilité" for term in terms)


def test_create_and_validate_custom_business_term():
    term_name = f"Terme Test {uuid4().hex[:8]}"
    create_response = client.post(
        "/api/v1/glossary/terms",
        json={
            "term": term_name,
            "domain": "Tests",
            "definition": "Définition de test pour valider le workflow glossary.",
            "business_rules": "Règle de test.",
            "risks": "Risque de test.",
            "owner": "QA",
            "status": "draft",
        },
    )
    assert create_response.status_code == 201
    term = create_response.json()
    assert term["status"] == "draft"

    validate_response = client.post(f"/api/v1/glossary/terms/{term['id']}/validate")
    assert validate_response.status_code == 200
    assert validate_response.json()["status"] == "validated"


def test_suggest_terms_for_noemie_asset():
    client.post("/api/v1/catalog/import-demo")
    client.post("/api/v1/glossary/import-demo")

    assets_response = client.get("/api/v1/catalog/assets", params={"q": "NOEMIE"})
    assert assets_response.status_code == 200
    asset = next(asset for asset in assets_response.json() if asset["asset_name"] == "F_PRESTATION_NOEMIE")

    response = client.post(f"/api/v1/glossary/suggest-for-asset/{asset['id']}")
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["asset_name"] == "F_PRESTATION_NOEMIE"
    assert payload["suggestions_created"] >= 1
    assert any(suggestion["term"] in {"NOEMIE", "Date de soin"} for suggestion in payload["suggestions"])


def test_suggest_terms_unknown_asset_returns_404():
    response = client.post("/api/v1/glossary/suggest-for-asset/999999")
    assert response.status_code == 404
