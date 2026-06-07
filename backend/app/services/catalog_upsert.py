from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models.catalog import DataAsset, DataField


def upsert_data_asset(
    db: Session,
    *,
    data_source_id: int,
    schema_name: str,
    asset_name: str,
    asset_type: str,
    domain: str | None = None,
    owner: str | None = None,
    criticality: str | None = None,
    description: str | None = None,
) -> DataAsset:
    """
    Crée ou met à jour un asset catalogue.

    Clé logique :
    - data_source_id
    - schema_name
    - asset_name

    Objectif :
    éviter les doublons lorsque l'utilisateur relance un import démo ou un scan.
    """

    normalized_schema = schema_name or ""
    normalized_asset = asset_name or ""

    asset = (
        db.query(DataAsset)
        .filter(DataAsset.data_source_id == data_source_id)
        .filter(func.lower(DataAsset.schema_name) == normalized_schema.lower())
        .filter(func.lower(DataAsset.asset_name) == normalized_asset.lower())
        .one_or_none()
    )

    if asset:
        asset.asset_type = asset_type
        asset.domain = domain
        asset.owner = owner
        asset.criticality = criticality
        asset.description = description
    else:
        asset = DataAsset(
            data_source_id=data_source_id,
            schema_name=schema_name,
            asset_name=asset_name,
            asset_type=asset_type,
            domain=domain,
            owner=owner,
            criticality=criticality,
            description=description,
        )
        db.add(asset)

    db.flush()
    return asset


def replace_asset_fields(
    db: Session,
    *,
    asset_id: int,
    fields: list[dict],
) -> int:
    """
    Remplace les champs d'un asset après un scan.

    On supprime les anciens champs + liens glossaire/champs,
    puis on recrée les champs issus du dernier scan.
    """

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
        {"asset_id": asset_id},
    )

    db.query(DataField).filter(DataField.asset_id == asset_id).delete(
        synchronize_session=False
    )

    created = 0

    for index, field in enumerate(fields or []):
        field_name = field.get("field_name") or field.get("name")
        if not field_name:
            continue

        db.add(
            DataField(
                asset_id=asset_id,
                field_name=field_name,
                data_type=field.get("data_type") or field.get("type") or "UNKNOWN",
                is_nullable=field.get("is_nullable", True),
                description=field.get("description"),
                ordinal_position=field.get("ordinal_position", index + 1),
            )
        )
        created += 1

    db.flush()
    return created