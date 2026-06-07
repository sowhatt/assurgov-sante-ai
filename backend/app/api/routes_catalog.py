from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.catalog import DataAsset, DataField, DataSource
from app.schemas.catalog import (
    CatalogImportResponse,
    DataAssetDetailRead,
    DataAssetRead,
    DataFieldRead,
    DataSourceCreate,
    DataSourceRead,
)
from app.services.demo_catalog import seed_demo_catalog

router = APIRouter(prefix="/catalog", tags=["Catalog"])


@router.get("/data-sources", response_model=list[DataSourceRead])
def list_data_sources(db: Session = Depends(get_db)) -> list[DataSource]:
    return list(db.scalars(select(DataSource).order_by(DataSource.name)).all())


@router.post("/data-sources", response_model=DataSourceRead, status_code=201)
def create_data_source(payload: DataSourceCreate, db: Session = Depends(get_db)) -> DataSource:
    existing = db.scalar(select(DataSource).where(DataSource.name == payload.name))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Data source already exists")

    data_source = DataSource(**payload.model_dump())
    db.add(data_source)
    db.commit()
    db.refresh(data_source)
    return data_source


@router.post("/import-demo", response_model=CatalogImportResponse, status_code=201)
def import_demo_catalog(db: Session = Depends(get_db)) -> CatalogImportResponse:
    result = seed_demo_catalog(db)
    return CatalogImportResponse(
        status="ok",
        data_source=str(result["data_source"]),
        assets_upserted=int(result["assets_upserted"]),
        fields_upserted=int(result["fields_upserted"]),
        message="Catalogue métier santé importé avec succès.",
    )


@router.get("/domains", response_model=list[str])
def list_domains(db: Session = Depends(get_db)) -> list[str]:
    rows = db.execute(
        select(DataAsset.domain)
        .where(DataAsset.domain.is_not(None))
        .distinct()
        .order_by(DataAsset.domain)
    ).all()
    return [row[0] for row in rows if row[0]]


@router.get("/assets", response_model=list[DataAssetRead])
def list_assets(
    domain: str | None = Query(default=None, description="Filtrer par domaine métier"),
    q: str | None = Query(default=None, description="Recherche libre sur nom, domaine ou description"),
    db: Session = Depends(get_db),
) -> list[DataAsset]:
    statement = select(DataAsset).order_by(DataAsset.asset_name)

    if domain:
        statement = statement.where(DataAsset.domain == domain)

    if q:
        pattern = f"%{q}%"
        statement = statement.where(
            or_(
                DataAsset.asset_name.ilike(pattern),
                DataAsset.domain.ilike(pattern),
                DataAsset.description.ilike(pattern),
            )
        )

    return list(db.scalars(statement).all())


@router.get("/assets/{asset_id}", response_model=DataAssetDetailRead)
def get_asset(asset_id: int, db: Session = Depends(get_db)) -> DataAsset:
    statement = (
        select(DataAsset)
        .where(DataAsset.id == asset_id)
        .options(selectinload(DataAsset.fields))
    )
    asset = db.scalar(statement)

    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    asset.fields.sort(key=lambda field: field.ordinal_position or 999999)
    return asset


@router.get("/assets/{asset_id}/fields", response_model=list[DataFieldRead])
def list_asset_fields(asset_id: int, db: Session = Depends(get_db)) -> list[DataField]:
    asset_exists = db.scalar(select(DataAsset.id).where(DataAsset.id == asset_id))
    if asset_exists is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    query = (
        select(DataField)
        .where(DataField.asset_id == asset_id)
        .order_by(DataField.ordinal_position)
    )
    return list(db.scalars(query).all())
