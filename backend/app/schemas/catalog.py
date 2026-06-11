from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer


SENSITIVE_METADATA_KEYS = {
    "password",
    "pwd",
    "secret",
    "client_secret",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "private_key",
}


def mask_sensitive_metadata(value):
    """
    Masque les secrets avant exposition API ou stockage snapshot.
    Le vrai secret reste disponible côté backend pour établir la connexion.
    """

    if value is None:
        return None

    if isinstance(value, list):
        return [mask_sensitive_metadata(item) for item in value]

    if isinstance(value, dict):
        masked = {}

        for key, item in value.items():
            normalized_key = str(key).lower().replace("-", "_")

            if normalized_key in SENSITIVE_METADATA_KEYS:
                masked[key] = "********"
            elif any(secret_key in normalized_key for secret_key in SENSITIVE_METADATA_KEYS):
                masked[key] = "********"
            else:
                masked[key] = mask_sensitive_metadata(item)

        return masked

    return value



class DataFieldRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    field_name: str
    data_type: str
    ordinal_position: int | None = None
    is_nullable: bool
    is_sensitive: bool
    business_term: str | None = None
    description: str | None = None


class DataAssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_source_id: int
    schema_name: str
    asset_name: str
    asset_type: str
    domain: str | None = None
    owner: str | None = None
    criticality: str | None = None
    description: str | None = None
    created_at: datetime | None = None


class DataAssetDetailRead(DataAssetRead):
    fields: list[DataFieldRead] = []


class DataSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    source_type: str = Field(
        min_length=2,
        max_length=50,
        description="Exemples : SQL_SERVER, POSTGRESQL, CSV, EXCEL, TXT, DEMO_FILES.",
    )
    description: str | None = None
    is_read_only: bool = True
    environment: str | None = Field(default="dev", max_length=40)
    connection_metadata: dict[str, Any] | None = Field(
        default=None,
        description="Métadonnées non sensibles : host, database, schema, dossier, pattern de fichiers. Ne jamais stocker de mot de passe ici.",
    )


class DataSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    description: str | None = None
    is_read_only: bool
    environment: str | None = None
    connection_metadata: dict[str, Any] | None = None
    connection_status: str | None = None
    last_scan_at: datetime | None = None
    created_at: datetime | None = None

    @field_serializer("connection_metadata")
    def serialize_connection_metadata(self, value):
        return mask_sensitive_metadata(value)


class CatalogImportResponse(BaseModel):
    status: str
    data_source: str
    assets_upserted: int
    fields_upserted: int
    message: str


class DataSourceConnectionTestResponse(BaseModel):
    status: str
    data_source_id: int
    source_type: str
    mode: str
    message: str


class DataSourceScanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_source_id: int
    scan_type: str
    status: str
    assets_found: int
    fields_found: int
    message: str | None = None
    source_snapshot: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    @field_serializer("source_snapshot")
    def serialize_source_snapshot(self, value):
        return mask_sensitive_metadata(value)


class DataSourceScanResponse(BaseModel):
    status: str
    scan: DataSourceScanRead
    message: str


class FileDescriptor(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    schema_name: str = Field(default="IMPORT", max_length=120)
    asset_type: str = Field(default="Fichier", max_length=50)
    domain: str | None = Field(default=None, max_length=80)
    delimiter: str | None = Field(default=None, max_length=10)
    columns: list[str] = Field(default_factory=list)


class FileImportRequest(BaseModel):
    data_source_name: str = Field(default="Import fichiers Sprint 3", max_length=120)
    files: list[FileDescriptor] = Field(min_length=1)


class FileImportResponse(BaseModel):
    status: str
    data_source: str
    files_imported: int
    assets_upserted: int
    fields_upserted: int
    message: str
