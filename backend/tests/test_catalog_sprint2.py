from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_import_demo_catalog_returns_expected_counts():
    response = client.post("/api/v1/catalog/import-demo")
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["assets_upserted"] >= 9
    assert payload["fields_upserted"] >= 50


def test_catalog_assets_include_health_insurance_tables():
    client.post("/api/v1/catalog/import-demo")
    response = client.get("/api/v1/catalog/assets")
    assert response.status_code == 200
    asset_names = {asset["asset_name"] for asset in response.json()}
    assert "F_PRESTATION_NOEMIE" in asset_names
    assert "BRIDGE_PORTABILITE_PERIODE" in asset_names
    assert "ODS_ROC_ETABLISSEMENT" in asset_names
    assert "ODS_ADRI_DROITS" in asset_names
    assert "F_DRE_AMC" in asset_names


def test_catalog_can_filter_assets_by_domain():
    client.post("/api/v1/catalog/import-demo")
    response = client.get("/api/v1/catalog/assets", params={"domain": "Portabilité"})
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 1
    assert all(asset["domain"] == "Portabilité" for asset in payload)


def test_asset_detail_returns_fields():
    client.post("/api/v1/catalog/import-demo")
    assets_response = client.get("/api/v1/catalog/assets", params={"q": "NOEMIE"})
    assert assets_response.status_code == 200
    noemie_asset = next(
        asset for asset in assets_response.json() if asset["asset_name"] == "F_PRESTATION_NOEMIE"
    )

    detail_response = client.get(f"/api/v1/catalog/assets/{noemie_asset['id']}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    field_names = {field["field_name"] for field in detail["fields"]}
    assert "date_soin" in field_names
    assert "montant_rembourse" in field_names


def test_unknown_asset_returns_404():
    response = client.get("/api/v1/catalog/assets/999999")
    assert response.status_code == 404
