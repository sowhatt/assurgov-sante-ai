from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def unique_name(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}"


def test_create_data_source_and_test_connection():
    name = unique_name("SQL Server Assurance Santé")
    response = client.post(
        "/api/v1/data-sources",
        json={
            "name": name,
            "source_type": "SQL_SERVER",
            "description": "Base SQL Server lecture seule pour scanner le catalogue santé.",
            "is_read_only": True,
            "environment": "dev",
            "connection_metadata": {
                "host": "localhost",
                "database": "ASSUR_SANTE_DWH",
                "schema": "DWH",
            },
        },
    )
    assert response.status_code == 201
    data_source = response.json()
    assert data_source["name"] == name
    assert data_source["is_read_only"] is True

    test_response = client.post(f"/api/v1/data-sources/{data_source['id']}/test-connection")
    assert test_response.status_code == 200
    payload = test_response.json()
    assert payload["status"] == "ok"
    assert payload["mode"] == "simulated"


def test_scan_data_source_creates_assets_and_scan_history():
    name = unique_name("Scan SQL Server MVP")
    create_response = client.post(
        "/api/v1/data-sources",
        json={
            "name": name,
            "source_type": "SQL_SERVER",
            "description": "Source simulée pour scanner les assets santé.",
            "is_read_only": True,
            "connection_metadata": {"database": "ASSUR_SANTE_DWH"},
        },
    )
    assert create_response.status_code == 201
    data_source = create_response.json()

    scan_response = client.post(f"/api/v1/data-sources/{data_source['id']}/scan")
    assert scan_response.status_code == 201
    scan_payload = scan_response.json()
    assert scan_payload["status"] == "success"
    assert scan_payload["scan"]["assets_found"] >= 9
    assert scan_payload["scan"]["fields_found"] >= 50

    history_response = client.get(f"/api/v1/data-sources/{data_source['id']}/scan-history")
    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) >= 1
    assert history[0]["status"] == "success"


def test_scan_makes_assets_queryable_in_catalog():
    name = unique_name("Catalogue Scanné")
    create_response = client.post(
        "/api/v1/data-sources",
        json={"name": name, "source_type": "SQL_SERVER", "is_read_only": True},
    )
    assert create_response.status_code == 201
    data_source = create_response.json()
    client.post(f"/api/v1/data-sources/{data_source['id']}/scan")

    assets_response = client.get("/api/v1/catalog/assets", params={"q": "NOEMIE"})
    assert assets_response.status_code == 200
    asset_names = {asset["asset_name"] for asset in assets_response.json()}
    assert "F_PRESTATION_NOEMIE" in asset_names


def test_file_import_creates_assets_from_file_descriptors():
    source_name = unique_name("Import fichiers santé")
    response = client.post(
        "/api/v1/import/files",
        json={
            "data_source_name": source_name,
            "files": [
                {
                    "filename": "prestations_noemie_2026.csv",
                    "schema_name": "IMPORT",
                    "domain": "NOEMIE",
                    "columns": [
                        "id_prestation",
                        "id_beneficiaire",
                        "date_soin",
                        "montant_rembourse",
                    ],
                },
                {
                    "filename": "portabilite_periode.xlsx",
                    "schema_name": "IMPORT",
                    "columns": [
                        "id_assure",
                        "date_debut_portabilite",
                        "date_fin_portabilite",
                    ],
                },
            ],
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["files_imported"] == 2
    assert payload["assets_upserted"] == 2
    assert payload["fields_upserted"] >= 7


def test_unsupported_source_type_returns_error_contract():
    name = unique_name("Source Inconnue")
    create_response = client.post(
        "/api/v1/data-sources",
        json={"name": name, "source_type": "MAINFRAME_X", "is_read_only": True},
    )
    assert create_response.status_code == 201
    data_source = create_response.json()

    test_response = client.post(f"/api/v1/data-sources/{data_source['id']}/test-connection")
    assert test_response.status_code == 200
    payload = test_response.json()
    assert payload["status"] == "error"
    assert "non supporté" in payload["message"]
