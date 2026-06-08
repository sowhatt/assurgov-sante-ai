from __future__ import annotations

import os
from collections import defaultdict

import pyodbc

from app.connectors.base import (
    AssetMetadata,
    BaseConnector,
    ConnectorTestResult,
    FieldMetadata,
    infer_domain,
    is_sensitive_field,
)


class SQLServerConnector(BaseConnector):
    source_type = "SQL_SERVER"

    def _get(self, key: str, env_name: str | None = None, default=None):
        metadata = self.connection_metadata

        if key in metadata and metadata[key] not in (None, ""):
            return metadata[key]

        if env_name:
            return os.getenv(env_name, default)

        return default

    def _connection_string(self) -> str:
        driver = os.getenv("SQLSERVER_DRIVER", "ODBC Driver 18 for SQL Server")
        host = self._get("host", "SQLSERVER_HOST")
        port = self._get("port", "SQLSERVER_PORT", "1433")
        database = self._get("database", "SQLSERVER_DATABASE")
        user = self._get("user", "SQLSERVER_USER")
        password = self._get("password", "SQLSERVER_PASSWORD")
        trust_certificate = os.getenv("SQLSERVER_TRUST_CERTIFICATE", "yes")

        if not host or not database or not user or not password:
            raise ValueError(
                "Configuration SQL Server incomplète. "
                "Vérifier SQLSERVER_HOST, SQLSERVER_DATABASE, "
                "SQLSERVER_USER, SQLSERVER_PASSWORD."
            )

        return (
            f"DRIVER={{{driver}}};"
            f"SERVER={host},{port};"
            f"DATABASE={database};"
            f"UID={user};"
            f"PWD={password};"
            f"Encrypt=yes;"
            f"TrustServerCertificate={trust_certificate};"
            f"Connection Timeout=5;"
        )

    def _connect(self):
        return pyodbc.connect(self._connection_string())

    def test_connection(self) -> ConnectorTestResult:
        try:
            with self._connect() as connection:
                cursor = connection.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()

            return ConnectorTestResult(
                status="ok",
                source_type=self.source_type,
                mode="live",
                message="Connexion SQL Server réussie.",
            )

        except Exception as exc:
            return ConnectorTestResult(
                status="error",
                source_type=self.source_type,
                mode="live",
                message=f"Connexion SQL Server impossible : {exc}",
            )

    def scan_metadata(self) -> list[AssetMetadata]:
        schema_filter = self._get("schema", None)

        query = """
        SELECT
            c.TABLE_SCHEMA,
            c.TABLE_NAME,
            t.TABLE_TYPE,
            c.COLUMN_NAME,
            c.DATA_TYPE,
            c.ORDINAL_POSITION,
            c.IS_NULLABLE
        FROM INFORMATION_SCHEMA.COLUMNS c
        JOIN INFORMATION_SCHEMA.TABLES t
            ON c.TABLE_SCHEMA = t.TABLE_SCHEMA
           AND c.TABLE_NAME = t.TABLE_NAME
        WHERE c.TABLE_SCHEMA NOT IN ('INFORMATION_SCHEMA', 'sys')
        """

        params = []

        if schema_filter:
            query += " AND c.TABLE_SCHEMA = ?"
            params.append(schema_filter)

        query += " ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION"

        grouped: dict[tuple[str, str, str], list[FieldMetadata]] = defaultdict(list)

        with self._connect() as connection:
            cursor = connection.cursor()
            cursor.execute(query, params)

            for row in cursor.fetchall():
                schema_name = row.TABLE_SCHEMA
                table_name = row.TABLE_NAME
                table_type = "View" if row.TABLE_TYPE == "VIEW" else "Table"
                field_name = row.COLUMN_NAME

                grouped[(schema_name, table_name, table_type)].append(
                    FieldMetadata(
                        field_name=field_name,
                        data_type=str(row.DATA_TYPE),
                        ordinal_position=int(row.ORDINAL_POSITION),
                        is_nullable=str(row.IS_NULLABLE).upper() == "YES",
                        is_sensitive=is_sensitive_field(field_name),
                    )
                )

        assets = []

        for (schema_name, table_name, table_type), fields in grouped.items():
            domain = infer_domain(schema_name, table_name)

            assets.append(
                AssetMetadata(
                    schema_name=schema_name,
                    asset_name=table_name,
                    asset_type=table_type,
                    domain=domain,
                    owner="SQL Server",
                    criticality="À qualifier",
                    description=f"Asset scanné depuis SQL Server : {schema_name}.{table_name}",
                    fields=fields,
                )
            )

        return assets