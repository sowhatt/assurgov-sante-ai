from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.catalog import DataSource, DataSourceScan
from app.schemas.catalog import (
    DataSourceConnectionTestResponse,
    DataSourceCreate,
    DataSourceRead,
    DataSourceScanRead,
    DataSourceScanResponse,
)
from app.services.source_scanner import scan_data_source, test_data_source_connection

router = APIRouter(prefix="/data-sources", tags=["Data Sources"])


@router.post("", response_model=DataSourceRead, status_code=201)
def create_data_source(payload: DataSourceCreate, db: Session = Depends(get_db)) -> DataSource:
    existing = db.scalar(select(DataSource).where(DataSource.name == payload.name))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Data source already exists")

    data_source = DataSource(**payload.model_dump())
    db.add(data_source)
    db.commit()
    db.refresh(data_source)
    return data_source


@router.get("", response_model=list[DataSourceRead])
def list_data_sources(db: Session = Depends(get_db)) -> list[DataSource]:
    return list(db.scalars(select(DataSource).order_by(DataSource.name)).all())


@router.get("/{data_source_id}", response_model=DataSourceRead)
def get_data_source(data_source_id: int, db: Session = Depends(get_db)) -> DataSource:
    data_source = db.get(DataSource, data_source_id)
    if data_source is None:
        raise HTTPException(status_code=404, detail="Data source not found")
    return data_source


@router.post("/{data_source_id}/test-connection", response_model=DataSourceConnectionTestResponse)
def test_connection(data_source_id: int, db: Session = Depends(get_db)) -> dict:
    data_source = db.get(DataSource, data_source_id)
    if data_source is None:
        raise HTTPException(status_code=404, detail="Data source not found")

    result = test_data_source_connection(data_source)
    db.commit()
    return result


@router.post("/{data_source_id}/scan", response_model=DataSourceScanResponse, status_code=201)
def run_scan(data_source_id: int, db: Session = Depends(get_db)) -> DataSourceScanResponse:
    data_source = db.get(DataSource, data_source_id)
    if data_source is None:
        raise HTTPException(status_code=404, detail="Data source not found")

    scan = scan_data_source(db, data_source)
    return DataSourceScanResponse(
        status=scan.status,
        scan=DataSourceScanRead.model_validate(scan),
        message=scan.message or "Scan terminé.",
    )


@router.get("/{data_source_id}/scan-history", response_model=list[DataSourceScanRead])
def get_scan_history(data_source_id: int, db: Session = Depends(get_db)) -> list[DataSourceScan]:
    data_source = db.get(DataSource, data_source_id)
    if data_source is None:
        raise HTTPException(status_code=404, detail="Data source not found")

    statement = (
        select(DataSourceScan)
        .where(DataSourceScan.data_source_id == data_source_id)
        .order_by(DataSourceScan.started_at.desc(), DataSourceScan.id.desc())
    )
    return list(db.scalars(statement).all())
