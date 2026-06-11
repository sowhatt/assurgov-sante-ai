from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.catalog import DataAsset, DataField, DataSource, DataSourceScan
from app.schemas.catalog import FileDescriptor, mask_sensitive_metadata
from app.services.demo_catalog import DEMO_ASSETS


SUPPORTED_SOURCE_TYPES = {
    "SQL_SERVER",
    "SNOWFLAKE",
    "POSTGRESQL",
    "CSV",
    "EXCEL",
    "TXT",
    "DEMO_FILES",
    "FILES",
}

DOMAIN_BY_NAME = {
    "NOEMIE": "NOEMIE",
    "NOÉMIE": "NOEMIE",
    "DSN": "DSN",
    "PRDG": "PRDG",
    "ROC": "ROC",
    "ADRI": "ADRi",
    "DRE": "DRE / SESAM-Vitale",
    "SESAM": "DRE / SESAM-Vitale",
    "PORTABILITE": "Portabilité",
    "PORTABILITÉ": "Portabilité",
    "COUVERTURE": "Couverture",
    "AFFILIATION": "Affiliation",
    "GARANTIE": "Garantie",
    "CONTRAT": "Contrat",
    "DENTAIRE": "Dentaire",
    "OPTIQUE": "Optique",
}


def normalize_source_type(source_type: str) -> str:
    return (source_type or "").strip().upper().replace(" ", "_").replace("-", "_")


def infer_domain_from_name(name: str | None) -> str:
    normalized = (name or "").upper()

    for token, domain in DOMAIN_BY_NAME.items():
        if token in normalized:
            return domain

    return "Gouvernance"


def _safe_get(value, key: str, default=None):
    """
    Lit une valeur depuis :
    - un dict : value["key"] / value.get("key")
    - un objet Pydantic/dataclass : value.key

    Cela évite l'erreur :
    'AssetSeed' object is not subscriptable
    """
    if isinstance(value, dict):
        return value.get(key, default)

    aliases = {
        "asset_name": ["asset_name", "name"],
        "field_name": ["field_name", "name"],
        "data_type": ["data_type", "type"],
        "source_type": ["source_type"],
        "schema_name": ["schema_name"],
        "asset_type": ["asset_type"],
        "domain": ["domain"],
        "owner": ["owner"],
        "criticality": ["criticality"],
        "description": ["description"],
        "fields": ["fields"],
        "is_nullable": ["is_nullable"],
        "is_sensitive": ["is_sensitive"],
        "business_term": ["business_term"],
        "ordinal_position": ["ordinal_position"],
        "filename": ["filename", "name"],
        "content_type": ["content_type", "mime_type"],
        "size_bytes": ["size_bytes", "size"],
    }

    for attr in aliases.get(key, [key]):
        if hasattr(value, attr):
            return getattr(value, attr)

    return default


def _asset_seed_to_payload(asset_seed) -> dict:
    asset_name = _safe_get(asset_seed, "asset_name")
    schema_name = _safe_get(asset_seed, "schema_name", "DWH")
    domain = _safe_get(asset_seed, "domain") or infer_domain_from_name(asset_name)

    return {
        "schema_name": schema_name or "DWH",
        "asset_name": asset_name,
        "asset_type": _safe_get(asset_seed, "asset_type", "Table"),
        "domain": domain,
        "owner": _safe_get(asset_seed, "owner"),
        "criticality": _safe_get(asset_seed, "criticality"),
        "description": _safe_get(asset_seed, "description"),
    }


def _field_seed_to_payload(field_seed, position: int) -> dict:
    return {
        "field_name": _safe_get(field_seed, "field_name"),
        "data_type": _safe_get(field_seed, "data_type", "UNKNOWN"),
        "ordinal_position": _safe_get(field_seed, "ordinal_position", position),
        "is_nullable": _safe_get(field_seed, "is_nullable", True),
        "is_sensitive": _safe_get(field_seed, "is_sensitive", False),
        "business_term": _safe_get(field_seed, "business_term"),
        "description": _safe_get(field_seed, "description"),
    }


def _source_snapshot(data_source: DataSource) -> dict:
    return {
        "source_type": data_source.source_type,
        "environment": data_source.environment,
        "connection_metadata": mask_sensitive_metadata(data_source.connection_metadata or {}),
    }


def test_data_source_connection(db: Session, data_source: DataSource) -> dict:
    """
    Test de connexion MVP.

    En mode MVP, les connecteurs sont simulés mais sécurisés :
    - les sources supportées retournent ok ;
    - les sources inconnues retournent unsupported ;
    - aucun secret n'est lu ou stocké ici.
    """
    normalized_source_type = normalize_source_type(data_source.source_type)

    if normalized_source_type not in SUPPORTED_SOURCE_TYPES:
        data_source.connection_status = "unsupported"
        db.commit()
        db.refresh(data_source)

        return {
            "status": "unsupported",
            "message": f"Aucun connecteur disponible pour le type {data_source.source_type}.",
            "data_source_id": data_source.id,
            "source_type": data_source.source_type,
        }

    data_source.connection_status = "ok"
    db.commit()
    db.refresh(data_source)

    return {
        "status": "ok",
        "message": "Connexion validée en mode MVP. La source est en lecture seule.",
        "data_source_id": data_source.id,
        "source_type": data_source.source_type,
    }


def _upsert_asset_and_fields(
    db: Session,
    data_source: DataSource,
    asset_payload,
    fields_payload,
) -> tuple[DataAsset, int]:
    """
    Upsert d'un asset + remplacement complet de ses champs.

    Clé logique :
    - data_source_id
    - schema_name
    - asset_name

    Corrige l'erreur :
    'AssetSeed' object is not subscriptable

    et évite les doublons quand on relance plusieurs fois le même scan.
    """
    asset_values = _asset_seed_to_payload(asset_payload)

    if not asset_values["asset_name"]:
        raise ValueError("asset_name est obligatoire pour scanner un asset.")

    asset = db.scalar(
        select(DataAsset).where(
            DataAsset.data_source_id == data_source.id,
            DataAsset.schema_name == asset_values["schema_name"],
            DataAsset.asset_name == asset_values["asset_name"],
        )
    )

    if asset is None:
        asset = DataAsset(data_source_id=data_source.id, **asset_values)
        db.add(asset)
    else:
        for key, value in asset_values.items():
            setattr(asset, key, value)

    db.flush()

    # Supprime les liens glossaire/champs avant de supprimer les champs.
    db.execute(
        text(
            """
            DELETE FROM term_asset_links
            WHERE field_id IN (
                SELECT id
                FROM data_fields
                WHERE asset_id = :asset_id
            )
            """
        ),
        {"asset_id": asset.id},
    )

    db.query(DataField).filter(DataField.asset_id == asset.id).delete(
        synchronize_session=False
    )

    db.flush()

    fields_count = 0

    for position, field_seed in enumerate(fields_payload or [], start=1):
        field_payload = _field_seed_to_payload(field_seed, position)

        if not field_payload["field_name"]:
            continue

        db.add(DataField(asset_id=asset.id, **field_payload))
        fields_count += 1

    db.flush()

    return asset, fields_count


def build_scan_assets_for_source(source_type: str) -> list:
    """
    Renvoie les assets détectés par le scanner MVP.

    Pour SQL Server, Snowflake, PostgreSQL et fichiers, on réutilise le catalogue santé démo
    afin de tester le pipeline complet :
    source -> scan -> catalogue -> RAG.
    """
    normalized = normalize_source_type(source_type)

    if normalized in {
        "SQL_SERVER",
        "SNOWFLAKE",
        "POSTGRESQL",
        "DEMO_FILES",
        "FILES",
        "CSV",
        "EXCEL",
        "TXT",
    }:
        return list(DEMO_ASSETS)

    return []


def scan_data_source(db: Session, data_source: DataSource) -> DataSourceScan:
    """
    Exécute un scan metadata MVP.

    Le scan :
    - crée un historique dans data_source_scans ;
    - crée ou met à jour les assets dans data_assets ;
    - remplace les champs dans data_fields ;
    - marque la source ok/error/unsupported.
    """
    scan = DataSourceScan(
        data_source_id=data_source.id,
        scan_type="metadata",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Scan metadata en cours.",
        source_snapshot=_source_snapshot(data_source),
        started_at=datetime.now(UTC),
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        normalized_source_type = normalize_source_type(data_source.source_type)
        assets = build_scan_assets_for_source(normalized_source_type)

        if not assets:
            scan.status = "unsupported"
            scan.message = f"Aucun scanner disponible pour le type {data_source.source_type}."
            data_source.connection_status = "unsupported"
        else:
            for asset_seed in assets:
                fields = _safe_get(asset_seed, "fields", [])
                _, created_fields = _upsert_asset_and_fields(
                    db=db,
                    data_source=data_source,
                    asset_payload=asset_seed,
                    fields_payload=fields,
                )

                assets_count += 1
                fields_count += created_fields

            scan.status = "success"
            scan.message = (
                "Scan metadata exécuté avec succès. "
                "Mode MVP : scanner simulé aligné sur les flux assurance santé."
            )
            data_source.connection_status = "ok"

    except Exception as exc:
        scan.status = "error"
        scan.message = f"Erreur pendant le scan : {exc}"
        data_source.connection_status = "error"

    scan.assets_found = assets_count
    scan.fields_found = fields_count
    scan.finished_at = datetime.now(UTC)
    data_source.last_scan_at = scan.finished_at

    db.commit()
    db.refresh(scan)

    return scan


def _file_descriptor_to_asset_seed(file: FileDescriptor) -> tuple[dict, list[dict]]:
    filename = _safe_get(file, "filename", "fichier_inconnu.csv")
    content_type = _safe_get(file, "content_type", "application/octet-stream")
    size_bytes = _safe_get(file, "size_bytes", 0)

    asset_name = Path(filename).stem.upper().replace("-", "_").replace(" ", "_")
    domain = infer_domain_from_name(asset_name)

    asset_payload = {
        "schema_name": "IMPORT",
        "asset_name": asset_name,
        "asset_type": "Fichier",
        "domain": domain,
        "owner": "Equipe Flux",
        "criticality": "Critique",
        "description": f"Asset créé à partir du fichier {filename}.",
    }

    fields_payload = [
        {
            "field_name": "filename",
            "data_type": "TEXT",
            "ordinal_position": 1,
            "is_nullable": False,
            "is_sensitive": False,
            "business_term": "Nom du fichier",
            "description": "Nom du fichier importé.",
        },
        {
            "field_name": "content_type",
            "data_type": "TEXT",
            "ordinal_position": 2,
            "is_nullable": True,
            "is_sensitive": False,
            "business_term": "Type MIME",
            "description": "Type MIME ou type de contenu du fichier.",
        },
        {
            "field_name": "size_bytes",
            "data_type": "INTEGER",
            "ordinal_position": 3,
            "is_nullable": True,
            "is_sensitive": False,
            "business_term": "Taille fichier",
            "description": "Taille du fichier en octets.",
        },
        {
            "field_name": "imported_at",
            "data_type": "TIMESTAMP",
            "ordinal_position": 4,
            "is_nullable": False,
            "is_sensitive": False,
            "business_term": "Date import",
            "description": "Date technique d'import du fichier.",
        },
    ]

    _ = content_type, size_bytes

    return asset_payload, fields_payload


def import_file_descriptors(db: Session, files: list[FileDescriptor]) -> DataSourceScan:
    """
    Importe une liste de descripteurs fichiers dans le catalogue.

    Route utilisée par Sprint 3.
    """
    suffix = uuid4().hex[:8]

    data_source = DataSource(
        name=f"Import fichiers santé-{suffix}",
        source_type="FILES",
        description="Source créée depuis l'import fichiers Sprint 3.",
        is_read_only=True,
        environment="dev",
        connection_status="ok",
        last_scan_at=datetime.now(UTC),
    )

    db.add(data_source)
    db.flush()

    scan = DataSourceScan(
        data_source_id=data_source.id,
        scan_type="file-import",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Import fichiers en cours.",
        source_snapshot=_source_snapshot(data_source),
        started_at=datetime.now(UTC),
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        for file in files or []:
            asset_payload, field_payloads = _file_descriptor_to_asset_seed(file)

            _, created_fields = _upsert_asset_and_fields(
                db=db,
                data_source=data_source,
                asset_payload=asset_payload,
                fields_payload=field_payloads,
            )

            assets_count += 1
            fields_count += created_fields

        scan.status = "success"
        scan.message = "Import fichiers exécuté avec succès."
        data_source.connection_status = "ok"

    except Exception as exc:
        scan.status = "error"
        scan.message = f"Erreur pendant l'import fichiers : {exc}"
        data_source.connection_status = "error"

    scan.assets_found = assets_count
    scan.fields_found = fields_count
    scan.finished_at = datetime.now(UTC)
    data_source.last_scan_at = scan.finished_at

    db.commit()
    db.refresh(scan)

    return scan

# ---------------------------------------------------------------------
# AssurGov compatibility patch
# Correct signatures expected by routes_data_sources.py and routes_imports.py
# ---------------------------------------------------------------------

from datetime import UTC as _AG_UTC, datetime as _AG_DATETIME
from pathlib import Path as _AG_PATH

from sqlalchemy import select as _ag_select, text as _ag_text

from app.models.catalog import (
    DataAsset as _AG_DataAsset,
    DataField as _AG_DataField,
    DataSource as _AG_DataSource,
    DataSourceScan as _AG_DataSourceScan,
)
from app.services.demo_catalog import DEMO_ASSETS as _AG_DEMO_ASSETS


_AG_SUPPORTED_SOURCE_TYPES = {
    "SQL_SERVER",
    "SNOWFLAKE",
    "POSTGRESQL",
    "CSV",
    "EXCEL",
    "TXT",
    "DEMO_FILES",
    "FILES",
}


def _ag_normalize_source_type(source_type):
    return (source_type or "").strip().upper().replace(" ", "_").replace("-", "_")


def _ag_seed_value(seed, key, default=None):
    if isinstance(seed, dict):
        return seed.get(key, default)

    aliases = {
        "asset_name": ["asset_name", "name"],
        "field_name": ["field_name", "name"],
        "schema_name": ["schema_name"],
        "asset_type": ["asset_type"],
        "domain": ["domain"],
        "owner": ["owner"],
        "criticality": ["criticality"],
        "description": ["description"],
        "fields": ["fields"],
        "data_type": ["data_type", "type"],
        "is_nullable": ["is_nullable"],
        "is_sensitive": ["is_sensitive"],
        "business_term": ["business_term"],
        "ordinal_position": ["ordinal_position"],
    }

    for attr in aliases.get(key, [key]):
        if hasattr(seed, attr):
            return getattr(seed, attr)

    return default


def _ag_infer_domain(*values):
    text = " ".join(value or "" for value in values).upper()

    mapping = {
        "NOEMIE": "NOEMIE",
        "DSN": "DSN",
        "ROC": "ROC",
        "ADRI": "ADRi",
        "DRE": "DRE / SESAM-Vitale",
        "PORTABILITE": "Portabilité",
        "PORTABILITÉ": "Portabilité",
        "COUVERTURE": "Couverture",
        "AFFILIATION": "Affiliation",
        "GARANTIE": "Garantie",
        "CONTRAT": "Contrat",
        "DENTAIRE": "Dentaire",
        "OPTIQUE": "Optique",
    }

    for keyword, domain in mapping.items():
        if keyword in text:
            return domain

    return None


def _ag_is_sensitive_field(field_name):
    value = (field_name or "").upper()
    keywords = [
        "NIR",
        "SECU",
        "NUM_SECU",
        "ASSURE",
        "ASSURÉ",
        "BENEFICIAIRE",
        "BÉNÉFICIAIRE",
        "MATRICULE",
        "ADRESSE",
        "NAISSANCE",
        "IBAN",
    ]
    return any(keyword in value for keyword in keywords)


def _ag_source_snapshot(data_source):
    return {
        "source_type": data_source.source_type,
        "environment": data_source.environment,
        "connection_metadata": mask_sensitive_metadata(data_source.connection_metadata or {}),
    }


def _ag_asset_payload(asset_seed):
    asset_name = _ag_seed_value(asset_seed, "asset_name")
    schema_name = _ag_seed_value(asset_seed, "schema_name", "DWH")
    description = _ag_seed_value(asset_seed, "description")
    domain = _ag_seed_value(asset_seed, "domain") or _ag_infer_domain(asset_name, description)

    return {
        "schema_name": schema_name,
        "asset_name": asset_name,
        "asset_type": _ag_seed_value(asset_seed, "asset_type", "Table"),
        "domain": domain,
        "owner": _ag_seed_value(asset_seed, "owner"),
        "criticality": _ag_seed_value(asset_seed, "criticality"),
        "description": description,
    }


def _ag_field_payload(field_seed, position):
    field_name = _ag_seed_value(field_seed, "field_name")

    if not field_name:
        return None

    return {
        "field_name": field_name,
        "data_type": _ag_seed_value(field_seed, "data_type", "TEXT") or "TEXT",
        "ordinal_position": _ag_seed_value(field_seed, "ordinal_position", position),
        "is_nullable": _ag_seed_value(field_seed, "is_nullable", True),
        "is_sensitive": _ag_seed_value(
            field_seed,
            "is_sensitive",
            _ag_is_sensitive_field(field_name),
        ),
        "business_term": _ag_seed_value(field_seed, "business_term"),
        "description": _ag_seed_value(field_seed, "description"),
    }


def _ag_upsert_asset_and_fields(db, data_source, asset_seed, fields):
    values = _ag_asset_payload(asset_seed)

    if not values["asset_name"]:
        raise ValueError("asset_name est obligatoire.")

    asset = db.scalar(
        _ag_select(_AG_DataAsset).where(
            _AG_DataAsset.data_source_id == data_source.id,
            _AG_DataAsset.schema_name == values["schema_name"],
            _AG_DataAsset.asset_name == values["asset_name"],
        )
    )

    if asset is None:
        asset = _AG_DataAsset(data_source_id=data_source.id, **values)
        db.add(asset)
    else:
        for key, value in values.items():
            setattr(asset, key, value)

    db.flush()

    db.execute(
        _ag_text(
            """
            DELETE FROM term_asset_links
            WHERE field_id IN (
                SELECT id
                FROM data_fields
                WHERE asset_id = :asset_id
            )
            """
        ),
        {"asset_id": asset.id},
    )

    db.query(_AG_DataField).filter(_AG_DataField.asset_id == asset.id).delete(
        synchronize_session=False
    )

    fields_count = 0

    for position, field_seed in enumerate(fields or [], start=1):
        payload = _ag_field_payload(field_seed, position)
        if not payload:
            continue

        db.add(_AG_DataField(asset_id=asset.id, **payload))
        fields_count += 1

    db.flush()
    return asset, fields_count


def test_data_source_connection(data_source):
    source_type = _ag_normalize_source_type(data_source.source_type)

    if source_type not in _AG_SUPPORTED_SOURCE_TYPES:
        return {
            "status": "unsupported",
            "message": f"Type de source non supporté : {data_source.source_type}.",
            "source_type": data_source.source_type,
            "supported": False,
        }

    return {
        "status": "ok",
        "message": "Connexion simulée OK en mode MVP.",
        "source_type": data_source.source_type,
        "supported": True,
    }


def build_scan_assets_for_source(source_type):
    normalized = _ag_normalize_source_type(source_type)

    if normalized in {"SQL_SERVER", "SNOWFLAKE", "POSTGRESQL", "DEMO_FILES"}:
        return list(_AG_DEMO_ASSETS)

    return []


def scan_data_source(db, data_source):
    started_at = _AG_DATETIME.now(_AG_UTC)

    scan = _AG_DataSourceScan(
        data_source_id=data_source.id,
        scan_type="metadata",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Scan metadata démarré.",
        source_snapshot=_ag_source_snapshot(data_source),
        started_at=started_at,
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        source_type = _ag_normalize_source_type(data_source.source_type)

        if source_type not in _AG_SUPPORTED_SOURCE_TYPES:
            scan.status = "error"
            scan.message = f"Aucun scanner disponible pour le type {data_source.source_type}."
            scan.finished_at = _AG_DATETIME.now(_AG_UTC)
            data_source.connection_status = "unsupported"
            db.commit()
            db.refresh(scan)
            return scan

        assets = build_scan_assets_for_source(source_type)

        for asset_seed in assets:
            fields = _ag_seed_value(asset_seed, "fields", [])
            _asset, created_fields = _ag_upsert_asset_and_fields(
                db,
                data_source,
                asset_seed,
                fields,
            )
            assets_count += 1
            fields_count += created_fields

        scan.status = "success"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.message = "Scan metadata exécuté avec succès. Mode MVP : scanner simulé."
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.last_scan_at = scan.finished_at
        data_source.connection_status = "ok"

        db.commit()
        db.refresh(scan)
        return scan

    except Exception as exc:
        db.rollback()

        scan = db.get(_AG_DataSourceScan, scan.id)
        if scan is None:
            scan = _AG_DataSourceScan(
                data_source_id=data_source.id,
                scan_type="metadata",
                status="error",
                assets_found=assets_count,
                fields_found=fields_count,
                source_snapshot=_ag_source_snapshot(data_source),
                started_at=started_at,
            )
            db.add(scan)

        scan.status = "error"
        scan.message = f"Erreur pendant le scan : {exc}"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.connection_status = "error"
        data_source.last_scan_at = scan.finished_at

        db.commit()
        db.refresh(scan)
        return scan


def _ag_file_descriptor_to_asset(file_descriptor):
    filename = file_descriptor.filename
    asset_name = _AG_PATH(filename).stem.upper().replace("-", "_").replace(" ", "_")
    schema_name = file_descriptor.schema_name or "IMPORT"
    domain = file_descriptor.domain or _ag_infer_domain(asset_name, filename)

    asset_payload = {
        "schema_name": schema_name,
        "asset_name": asset_name,
        "asset_type": file_descriptor.asset_type or "Fichier",
        "domain": domain,
        "owner": "Equipe Flux",
        "criticality": "Critique",
        "description": f"Asset créé à partir du fichier {filename}.",
    }

    fields = []
    for position, column in enumerate(file_descriptor.columns or [], start=1):
        fields.append(
            {
                "field_name": column,
                "data_type": "TEXT",
                "ordinal_position": position,
                "is_nullable": True,
                "is_sensitive": _ag_is_sensitive_field(column),
                "business_term": None,
                "description": f"Colonne {column} importée depuis {filename}.",
            }
        )

    return asset_payload, fields


def import_file_descriptors(db, data_source_name, files):
    data_source = db.scalar(
        _ag_select(_AG_DataSource).where(_AG_DataSource.name == data_source_name)
    )

    if data_source is None:
        data_source = _AG_DataSource(
            name=data_source_name,
            source_type="FILES",
            description="Source créée depuis l'import fichiers Sprint 3.",
            is_read_only=True,
            environment="dev",
            connection_metadata=None,
            connection_status="ok",
        )
        db.add(data_source)
        db.flush()

    scan = _AG_DataSourceScan(
        data_source_id=data_source.id,
        scan_type="file-import",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Import fichiers démarré.",
        source_snapshot=_ag_source_snapshot(data_source),
        started_at=_AG_DATETIME.now(_AG_UTC),
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        for file_descriptor in files:
            asset_payload, field_payloads = _ag_file_descriptor_to_asset(file_descriptor)

            _asset, created_fields = _ag_upsert_asset_and_fields(
                db,
                data_source,
                asset_payload,
                field_payloads,
            )

            assets_count += 1
            fields_count += created_fields

        scan.status = "success"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.message = "Import fichiers exécuté avec succès."
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.last_scan_at = scan.finished_at
        data_source.connection_status = "ok"

        db.commit()
        db.refresh(scan)

        return {
            "status": "success",
            "message": scan.message,
            "data_source_id": data_source.id,
            "data_source_name": data_source.name,
            "assets_imported": assets_count,
            "fields_imported": fields_count,
            "scan_id": scan.id,
        }

    except Exception as exc:
        db.rollback()

        return {
            "status": "error",
            "message": f"Erreur pendant l'import fichiers : {exc}",
            "data_source_id": data_source.id if data_source.id else None,
            "data_source_name": data_source.name,
            "assets_imported": assets_count,
            "fields_imported": fields_count,
            "scan_id": None,
        }

# ---------------------------------------------------------------------
# End AssurGov compatibility patch
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# AssurGov contract patch v2
# Align responses with DataSourceConnectionTestResponse and FileImportResponse
# ---------------------------------------------------------------------

def test_data_source_connection(data_source):
    source_type = _ag_normalize_source_type(data_source.source_type)

    if source_type not in _AG_SUPPORTED_SOURCE_TYPES:
        return {
            "data_source_id": data_source.id,
            "status": "unsupported",
            "mode": "simulated",
            "message": f"Type de source non supporté : {data_source.source_type}.",
        }

    return {
        "data_source_id": data_source.id,
        "status": "ok",
        "mode": "simulated",
        "message": "Connexion simulée OK en mode MVP.",
    }


def import_file_descriptors(db, data_source_name, files):
    data_source = db.scalar(
        _ag_select(_AG_DataSource).where(_AG_DataSource.name == data_source_name)
    )

    if data_source is None:
        data_source = _AG_DataSource(
            name=data_source_name,
            source_type="FILES",
            description="Source créée depuis l'import fichiers Sprint 3.",
            is_read_only=True,
            environment="dev",
            connection_metadata=None,
            connection_status="ok",
        )
        db.add(data_source)
        db.flush()

    scan = _AG_DataSourceScan(
        data_source_id=data_source.id,
        scan_type="file-import",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Import fichiers démarré.",
        source_snapshot=_ag_source_snapshot(data_source),
        started_at=_AG_DATETIME.now(_AG_UTC),
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        for file_descriptor in files:
            asset_payload, field_payloads = _ag_file_descriptor_to_asset(file_descriptor)

            _asset, created_fields = _ag_upsert_asset_and_fields(
                db,
                data_source,
                asset_payload,
                field_payloads,
            )

            assets_count += 1
            fields_count += created_fields

        scan.status = "success"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.message = "Import fichiers exécuté avec succès."
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.last_scan_at = scan.finished_at
        data_source.connection_status = "ok"

        db.commit()
        db.refresh(scan)
        db.refresh(data_source)

        return {
            "data_source": data_source.name,
            "files_imported": len(files or []),
            "assets_upserted": assets_count,
            "fields_upserted": fields_count,
        }

    except Exception as exc:
        db.rollback()

        return {
            "data_source": data_source_name,
            "files_imported": len(files or []),
            "assets_upserted": assets_count,
            "fields_upserted": fields_count,
            "error": str(exc),
        }

# ---------------------------------------------------------------------
# End AssurGov contract patch v2
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# AssurGov contract patch v3
# Add missing source_type field for DataSourceConnectionTestResponse
# ---------------------------------------------------------------------

def test_data_source_connection(data_source):
    source_type = _ag_normalize_source_type(data_source.source_type)

    if source_type not in _AG_SUPPORTED_SOURCE_TYPES:
        return {
            "data_source_id": data_source.id,
            "source_type": data_source.source_type,
            "status": "unsupported",
            "mode": "simulated",
            "message": f"Type de source non supporté : {data_source.source_type}.",
        }

    return {
        "data_source_id": data_source.id,
        "source_type": data_source.source_type,
        "status": "ok",
        "mode": "simulated",
        "message": "Connexion simulée OK en mode MVP.",
    }

# ---------------------------------------------------------------------
# End AssurGov contract patch v3
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# AssurGov contract patch v4
# Unsupported source types must return status="error" for Sprint 3 tests
# ---------------------------------------------------------------------

def test_data_source_connection(data_source):
    source_type = _ag_normalize_source_type(data_source.source_type)

    if source_type not in _AG_SUPPORTED_SOURCE_TYPES:
        return {
            "data_source_id": data_source.id,
            "source_type": data_source.source_type,
            "status": "error",
            "mode": "simulated",
            "message": f"Type de source non supporté : {data_source.source_type}.",
        }

    return {
        "data_source_id": data_source.id,
        "source_type": data_source.source_type,
        "status": "ok",
        "mode": "simulated",
        "message": "Connexion simulée OK en mode MVP.",
    }

# ---------------------------------------------------------------------
# End AssurGov contract patch v4
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# Sprint 8C - Live connector integration
# LIVE_SCAN_ENABLED=false -> simulated scan
# LIVE_SCAN_ENABLED=true  -> SQL Server / Snowflake live scan
# ---------------------------------------------------------------------

import os as _AG_OS

from app.connectors.factory import (
    get_connector as _ag_get_live_connector,
    is_live_connector_supported as _ag_is_live_connector_supported,
)

_AG_SIMULATED_TEST_CONNECTION = test_data_source_connection
_AG_SIMULATED_SCAN_DATA_SOURCE = scan_data_source


def _ag_live_scan_enabled() -> bool:
    return (_AG_OS.getenv("LIVE_SCAN_ENABLED", "false") or "").lower() in {
        "1",
        "true",
        "yes",
        "y",
    }



def _ag_has_live_credentials(data_source) -> bool:
    """
    Le live s'active automatiquement si la source contient les identifiants
    nécessaires dans connection_metadata.

    SQL_SERVER attend :
    host, database, user, password

    SNOWFLAKE attend :
    account, database, user, password
    """

    source_type = (getattr(data_source, "source_type", "") or "")
    source_type = source_type.strip().upper().replace(" ", "_").replace("-", "_")

    metadata = getattr(data_source, "connection_metadata", None) or {}

    def has_required_keys(*keys: str) -> bool:
        return all(metadata.get(key) not in (None, "") for key in keys)

    if source_type == "SQL_SERVER":
        return has_required_keys("host", "database", "user", "password")

    if source_type == "SNOWFLAKE":
        return has_required_keys("account", "database", "user", "password")

    return False


def _ag_should_use_live_connector(data_source) -> bool:
    """
    Règle Sprint 8E :

    - SQL_SERVER / SNOWFLAKE + identifiants complets dans connection_metadata
      => connecteur live

    - SQL_SERVER / SNOWFLAKE sans identifiants complets
      => fallback scan simulé

    On ne force plus le live uniquement avec LIVE_SCAN_ENABLED,
    pour éviter de casser les tests et les anciennes sources simulées.
    """

    if not _ag_is_live_connector_supported(getattr(data_source, "source_type", None)):
        return False

    return _ag_has_live_credentials(data_source)


def _ag_asset_metadata_to_seed(asset_metadata):
    return {
        "schema_name": asset_metadata.schema_name,
        "asset_name": asset_metadata.asset_name,
        "asset_type": asset_metadata.asset_type,
        "domain": asset_metadata.domain,
        "owner": asset_metadata.owner,
        "criticality": asset_metadata.criticality,
        "description": asset_metadata.description,
        "fields": [
            {
                "field_name": field.field_name,
                "data_type": field.data_type,
                "ordinal_position": field.ordinal_position,
                "is_nullable": field.is_nullable,
                "is_sensitive": field.is_sensitive,
                "business_term": field.business_term,
                "description": field.description,
            }
            for field in asset_metadata.fields
        ],
    }


def test_data_source_connection(data_source):
    if not _ag_should_use_live_connector(data_source):
        return _AG_SIMULATED_TEST_CONNECTION(data_source)

    if not _ag_is_live_connector_supported(data_source.source_type):
        return {
            "data_source_id": data_source.id,
            "source_type": data_source.source_type,
            "status": "error",
            "mode": "live",
            "message": f"Aucun connecteur live disponible pour le type : {data_source.source_type}.",
        }

    connector = _ag_get_live_connector(data_source)
    result = connector.test_connection()

    return {
        "data_source_id": data_source.id,
        "source_type": result.source_type,
        "status": result.status,
        "mode": result.mode,
        "message": result.message,
    }


def scan_data_source(db, data_source):
    if not _ag_should_use_live_connector(data_source):
        return _AG_SIMULATED_SCAN_DATA_SOURCE(db, data_source)

    if not _ag_is_live_connector_supported(data_source.source_type):
        scan = _AG_DataSourceScan(
            data_source_id=data_source.id,
            scan_type="metadata",
            status="error",
            assets_found=0,
            fields_found=0,
            message=f"Aucun connecteur live disponible pour le type : {data_source.source_type}.",
            source_snapshot=_ag_source_snapshot(data_source),
            started_at=_AG_DATETIME.now(_AG_UTC),
            finished_at=_AG_DATETIME.now(_AG_UTC),
        )
        db.add(scan)
        data_source.connection_status = "error"
        data_source.last_scan_at = scan.finished_at
        db.commit()
        db.refresh(scan)
        return scan

    started_at = _AG_DATETIME.now(_AG_UTC)

    scan = _AG_DataSourceScan(
        data_source_id=data_source.id,
        scan_type="metadata-live",
        status="running",
        assets_found=0,
        fields_found=0,
        message="Scan live démarré.",
        source_snapshot=_ag_source_snapshot(data_source),
        started_at=started_at,
    )

    db.add(scan)
    db.flush()

    assets_count = 0
    fields_count = 0

    try:
        connector = _ag_get_live_connector(data_source)
        live_assets = connector.scan_metadata()

        for asset_metadata in live_assets:
            asset_seed = _ag_asset_metadata_to_seed(asset_metadata)
            fields = asset_seed.get("fields", [])

            _asset, created_fields = _ag_upsert_asset_and_fields(
                db,
                data_source,
                asset_seed,
                fields,
            )

            assets_count += 1
            fields_count += created_fields

        scan.status = "success"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.message = (
            f"Scan live exécuté avec succès : "
            f"{assets_count} assets et {fields_count} champs scannés."
        )
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.connection_status = "ok"
        data_source.last_scan_at = scan.finished_at

        db.commit()
        db.refresh(scan)
        return scan

    except Exception as exc:
        db.rollback()

        scan = db.get(_AG_DataSourceScan, scan.id)
        if scan is None:
            scan = _AG_DataSourceScan(
                data_source_id=data_source.id,
                scan_type="metadata-live",
                status="error",
                assets_found=assets_count,
                fields_found=fields_count,
                source_snapshot=_ag_source_snapshot(data_source),
                started_at=started_at,
            )
            db.add(scan)

        scan.status = "error"
        scan.message = f"Erreur pendant le scan live : {exc}"
        scan.assets_found = assets_count
        scan.fields_found = fields_count
        scan.finished_at = _AG_DATETIME.now(_AG_UTC)

        data_source.connection_status = "error"
        data_source.last_scan_at = scan.finished_at

        db.commit()
        db.refresh(scan)
        return scan

# ---------------------------------------------------------------------
# End Sprint 8C
# ---------------------------------------------------------------------
