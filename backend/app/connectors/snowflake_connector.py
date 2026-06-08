from __future__ import annotations

import os
from collections import defaultdict

import snowflake.connector

from app.connectors.base import (
    AssetMetadata,
    BaseConnector,
    ConnectorTestResult,
    FieldMetadata,
    infer_domain,
    is_sensitive_field,
)


class SnowflakeConnector(BaseConnector):
    source_type = "SNOWFLAKE"

    def _get(self, key: str, env_name: str | None = None, default=None):
        metadata = self.connection_metadata

        if key in metadata and metadata[key] not in (None, ""):
            return metadata[key]

        if env_name:
            return os.getenv(env_name, default)

        return default

    def _connect(self):
        account = self._get("account", "SNOWFLAKE_ACCOUNT")
        user = self._get("user", "SNOWFLAKE_USER")
        password = self._get("password", "SNOWFLAKE_PASSWORD")
        role = self._get("role", "SNOWFLAKE_ROLE")
        warehouse = self._get("warehouse", "SNOWFLAKE_WAREHOUSE")
        database = self._get("database", "SNOWFLAKE_DATABASE")
        schema = self._get("schema", "SNOWFLAKE_SCHEMA")

        if not account or not user or not password or not database:
            raise ValueError(
                "Configuration Snowflake incomplète. "
                "Vérifier SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, "
                "SNOWFLAKE_PASSWORD, SNOWFLAKE_DATABASE."
            )

        kwargs = {
            "account": account,
            "user": user,
            "password": password,
            "database": database,
        }

        if role:
            kwargs["role"] = role
        if warehouse:
            kwargs["warehouse"] = warehouse
        if schema:
            kwargs["schema"] = schema

        return snowflake.connector.connect(**kwargs)

    def test_connection(self) -> ConnectorTestResult:
        try:
            with self._connect() as connection:
                cursor = connection.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                cursor.close()

            return ConnectorTestResult(
                status="ok",
                source_type=self.source_type,
                mode="live",
                message="Connexion Snowflake réussie.",
            )

        except Exception as exc:
            return ConnectorTestResult(
                status="error",
                source_type=self.source_type,
                mode="live",
                message=f"Connexion Snowflake impossible : {exc}",
            )

    def scan_metadata(self) -> list[AssetMetadata]:
        schema_filter = self._get("schema", "SNOWFLAKE_SCHEMA")
        database = self._get("database", "SNOWFLAKE_DATABASE")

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
        WHERE c.TABLE_SCHEMA NOT IN ('INFORMATION_SCHEMA')
        """

        params = []

        if schema_filter:
            query += " AND c.TABLE_SCHEMA = %s"
            params.append(schema_filter.upper())

        query += " ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION"

        grouped: dict[tuple[str, str, str], list[FieldMetadata]] = defaultdict(list)

        with self._connect() as connection:
            cursor = connection.cursor()
            cursor.execute(query, params)

            for row in cursor.fetchall():
                schema_name = row[0]
                table_name = row[1]
                table_type = "View" if row[2] == "VIEW" else "Table"
                field_name = row[3]

                grouped[(schema_name, table_name, table_type)].append(
                    FieldMetadata(
                        field_name=field_name,
                        data_type=str(row[4]),
                        ordinal_position=int(row[5]),
                        is_nullable=str(row[6]).upper() == "YES",
                        is_sensitive=is_sensitive_field(field_name),
                    )
                )

            cursor.close()

        assets = []

        for (schema_name, table_name, table_type), fields in grouped.items():
            domain = infer_domain(schema_name, table_name)

            assets.append(
                AssetMetadata(
                    schema_name=schema_name,
                    asset_name=table_name,
                    asset_type=table_type,
                    domain=domain,
                    owner="Snowflake",
                    criticality="À qualifier",
                    description=f"Asset scanné depuis Snowflake : {database}.{schema_name}.{table_name}",
                    fields=fields,
                )
            )

        return assets