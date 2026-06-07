from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.catalog import FileImportRequest, FileImportResponse
from app.services.source_scanner import import_file_descriptors

router = APIRouter(prefix="/import", tags=["Imports"])


@router.post("/files", response_model=FileImportResponse, status_code=201)
def import_files(payload: FileImportRequest, db: Session = Depends(get_db)) -> FileImportResponse:
    result = import_file_descriptors(db, payload.data_source_name, payload.files)
    return FileImportResponse(
        status="ok",
        data_source=str(result["data_source"]),
        files_imported=int(result["files_imported"]),
        assets_upserted=int(result["assets_upserted"]),
        fields_upserted=int(result["fields_upserted"]),
        message="Import fichiers Sprint 3 terminé avec succès.",
    )
