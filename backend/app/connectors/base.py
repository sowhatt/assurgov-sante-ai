from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConnectorTestResult:
    status: str
    source_type: str
    mode: str
    message: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class FieldMetadata:
    field_name: str
    data_type: str
    ordinal_position: int
    is_nullable: bool = True
    is_sensitive: bool = False
    business_term: str | None = None
    description: str | None = None


@dataclass
class AssetMetadata:
    schema_name: str
    asset_name: str
    asset_type: str = "Table"
    domain: str | None = None
    owner: str | None = None
    criticality: str | None = None
    description: str | None = None
    fields: list[FieldMetadata] = field(default_factory=list)


class BaseConnector(ABC):
    """
    Classe de base commune à tous les connecteurs live.

    Pattern utilisé :
    - Adapter Pattern : chaque technologie adapte sa logique à ce contrat commun.
    - Template Method : chaque connecteur expose test_connection() et scan_metadata().
    """

    source_type: str = "UNKNOWN"

    def __init__(self, data_source=None):
        self.data_source = data_source

    @property
    def connection_metadata(self) -> dict[str, Any]:
        if self.data_source is None:
            return {}
        return self.data_source.connection_metadata or {}

    @abstractmethod
    def test_connection(self) -> ConnectorTestResult:
        raise NotImplementedError

    @abstractmethod
    def scan_metadata(self) -> list[AssetMetadata]:
        raise NotImplementedError


def infer_domain(*values: str | None) -> str | None:
    """
    Déduit un domaine métier probable à partir du nom du schéma,
    de la table, de la vue ou de la description.
    """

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


def is_sensitive_field(field_name: str | None) -> bool:
    """
    Détection simple des colonnes potentiellement sensibles.
    Pour le MVP, on reste volontairement prudent.
    """

    value = (field_name or "").upper()

    sensitive_keywords = [
        "NIR",
        "NUM_SECU",
        "SECU",
        "SSN",
        "ASSURE",
        "ASSURÉ",
        "BENEFICIAIRE",
        "BÉNÉFICIAIRE",
        "MATRICULE",
        "ADRESSE",
        "DATE_NAISSANCE",
        "NAISSANCE",
        "IBAN",
        "EMAIL",
        "MAIL",
        "TELEPHONE",
        "TÉLÉPHONE",
    ]

    return any(keyword in value for keyword in sensitive_keywords)