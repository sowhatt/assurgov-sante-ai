from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ai_enrich_asset_returns_quality_rules_and_risks():
    client.post("/api/v1/catalog/import-demo")
    client.post("/api/v1/glossary/import-demo")

    assets_response = client.get("/api/v1/catalog/assets", params={"q": "PORTABILITE"})
    assert assets_response.status_code == 200
    asset = next(asset for asset in assets_response.json() if asset["asset_name"] == "BRIDGE_PORTABILITE_PERIODE")

    response = client.post(f"/api/v1/ai/enrich/asset/{asset['id']}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["asset_name"] == "BRIDGE_PORTABILITE_PERIODE"
    assert payload["run_id"] is not None
    assert payload["recommended_quality_rules"]
    assert payload["business_risks"]


def test_ai_chat_answers_portability_question():
    response = client.post(
        "/api/v1/ai/chat",
        json={
            "question": "Pourquoi une prestation peut être remboursée après une résiliation avec portabilité ?",
            "context_domain": "Portabilité",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "portabilité" in payload["answer"].lower()
    assert payload["run_id"] is not None


def test_ai_enrich_unknown_asset_returns_404():
    response = client.post("/api/v1/ai/enrich/asset/999999")
    assert response.status_code == 404
