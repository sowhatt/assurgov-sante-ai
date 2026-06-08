from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.snowflake_connector import SnowflakeConnector
from app.connectors.sql_server_connector import SQLServerConnector


def normalize_source_type(source_type: str | None) -> str:
    return (source_type or "").strip().upper().replace(" ", "_").replace("-", "_")


def get_connector(data_source) -> BaseConnector:
    """
    Strategy Pattern :
    choisit automatiquement le bon connecteur selon data_source.source_type.
    """

    source_type = normalize_source_type(data_source.source_type)

    if source_type == "SQL_SERVER":
        return SQLServerConnector(data_source)

    if source_type == "SNOWFLAKE":
        return SnowflakeConnector(data_source)

    raise ValueError(
        f"Aucun connecteur live disponible pour le type : {data_source.source_type}"
    )


def is_live_connector_supported(source_type: str | None) -> bool:
    return normalize_source_type(source_type) in {"SQL_SERVER", "SNOWFLAKE"}