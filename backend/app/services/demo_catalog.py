from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.catalog import DataAsset, DataField, DataSource


@dataclass(frozen=True)
class FieldSeed:
    name: str
    data_type: str
    business_term: str | None = None
    description: str | None = None
    is_sensitive: bool = False


@dataclass(frozen=True)
class AssetSeed:
    schema_name: str
    asset_name: str
    asset_type: str
    domain: str
    owner: str
    criticality: str
    description: str
    fields: list[FieldSeed]


DEMO_SOURCE_NAME = "AssurGov Sprint0 Demo"


DEMO_ASSETS: list[AssetSeed] = [
    AssetSeed(
        schema_name="DWH",
        asset_name="REF_CONTRAT",
        asset_type="Référentiel",
        domain="Contrat",
        owner="MOA Contrats",
        criticality="Critique",
        description="Référentiel des contrats collectifs santé et prévoyance.",
        fields=[
            FieldSeed("id_contrat", "BIGINT", "Contrat", "Identifiant technique du contrat."),
            FieldSeed("numero_contrat", "VARCHAR(50)", "Contrat", "Numéro fonctionnel du contrat."),
            FieldSeed("siret_entreprise", "VARCHAR(14)", "Entreprise", "SIRET de l'entreprise souscriptrice.", True),
            FieldSeed("date_effet", "DATE", "Date effet contrat", "Date d'effet du contrat collectif."),
            FieldSeed("date_resiliation", "DATE", "Date résiliation", "Date de résiliation administrative du contrat."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="REF_GARANTIE",
        asset_type="Référentiel",
        domain="Garantie",
        owner="MOA Contrats",
        criticality="Critique",
        description="Référentiel des garanties, options, collèges et familles de soins.",
        fields=[
            FieldSeed("id_garantie", "BIGINT", "Garantie", "Identifiant technique de la garantie."),
            FieldSeed("code_option", "VARCHAR(30)", "Option", "Code option / formule."),
            FieldSeed("code_college", "VARCHAR(30)", "Collège", "Collège assuré : cadre, non cadre, famille..."),
            FieldSeed("famille_soin", "VARCHAR(80)", "Famille de soins", "Famille de soins couverte."),
            FieldSeed("date_debut", "DATE", "Date début garantie", "Date de début de validité de la garantie."),
            FieldSeed("date_fin", "DATE", "Date fin garantie", "Date de fin de validité de la garantie."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="DIM_AFFILIATION",
        asset_type="Dimension",
        domain="Affiliation",
        owner="Data Steward Santé",
        criticality="Critique",
        description="Périodes d'affiliation des assurés et bénéficiaires.",
        fields=[
            FieldSeed("id_affiliation", "BIGINT", "Affiliation", "Identifiant de l'affiliation."),
            FieldSeed("id_assure", "BIGINT", "Assuré", "Identifiant de l'assuré.", True),
            FieldSeed("id_beneficiaire", "BIGINT", "Bénéficiaire", "Identifiant du bénéficiaire.", True),
            FieldSeed("date_debut_affiliation", "DATE", "Date début affiliation", "Début de l'affiliation."),
            FieldSeed("date_fin_affiliation", "DATE", "Date fin affiliation", "Fin de l'affiliation."),
            FieldSeed("statut_affiliation", "VARCHAR(40)", "Statut affiliation", "Statut de l'affiliation."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="BRIDGE_COUVERTURE_PERIODE",
        asset_type="Vue métier",
        domain="Couverture",
        owner="Responsable Prestations",
        criticality="Très critique",
        description="Vue de référence pour vérifier si un bénéficiaire est couvert à la date de soin.",
        fields=[
            FieldSeed("id_beneficiaire", "BIGINT", "Bénéficiaire", "Bénéficiaire contrôlé.", True),
            FieldSeed("id_garantie", "BIGINT", "Garantie", "Garantie applicable."),
            FieldSeed("date_debut_couverture", "DATE", "Date début couverture", "Début de période de couverture."),
            FieldSeed("date_fin_couverture", "DATE", "Date fin couverture", "Fin de période de couverture."),
            FieldSeed("statut_couverture", "VARCHAR(40)", "Statut couverture", "Statut de la couverture."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="BRIDGE_PORTABILITE_PERIODE",
        asset_type="Vue métier",
        domain="Portabilité",
        owner="MOA Contrats collectifs",
        criticality="Critique",
        description="Périodes de maintien temporaire des garanties santé/prévoyance après la fin du contrat de travail.",
        fields=[
            FieldSeed("id_assure", "BIGINT", "Assuré", "Ancien salarié bénéficiant potentiellement de la portabilité.", True),
            FieldSeed("date_debut_portabilite", "DATE", "Date début portabilité", "Début du maintien temporaire des garanties."),
            FieldSeed("date_fin_portabilite", "DATE", "Date fin portabilité", "Fin du maintien temporaire des garanties."),
            FieldSeed("statut_portabilite", "VARCHAR(40)", "Statut portabilité", "Statut d'éligibilité ou de validation de la portabilité."),
            FieldSeed("motif_fin_contrat", "VARCHAR(80)", "Motif fin contrat", "Motif de rupture du contrat de travail."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="F_PRESTATION_NOEMIE",
        asset_type="Table de faits",
        domain="NOEMIE",
        owner="MOA Prestations",
        criticality="Très critique",
        description="Prestations santé issues des flux NOEMIE, utilisées pour remboursements et contrôles.",
        fields=[
            FieldSeed("id_prestation", "BIGINT", "Prestation", "Identifiant de la prestation."),
            FieldSeed("id_beneficiaire", "BIGINT", "Bénéficiaire", "Bénéficiaire remboursé.", True),
            FieldSeed("date_soin", "DATE", "Date de soin", "Date réelle du soin, utilisée pour contrôler les droits."),
            FieldSeed("date_remboursement", "DATE", "Date remboursement", "Date de remboursement ou liquidation."),
            FieldSeed("montant_rembourse", "NUMERIC(12,2)", "Montant remboursé", "Montant remboursé par la complémentaire."),
            FieldSeed("code_acte", "VARCHAR(20)", "Code acte", "Code acte ou prestation."),
        ],
    ),
    AssetSeed(
        schema_name="ODS",
        asset_name="ODS_DSN_ADHESION",
        asset_type="Flux / Table ODS",
        domain="DSN",
        owner="Equipe Flux",
        criticality="Critique",
        description="Mouvements DSN alimentant ouvertures, changements et fermetures de droits.",
        fields=[
            FieldSeed("id_mouvement_dsn", "BIGINT", "Mouvement DSN", "Identifiant du mouvement DSN."),
            FieldSeed("nir", "VARCHAR(20)", "NIR", "NIR ou identifiant social, à protéger.", True),
            FieldSeed("siret", "VARCHAR(14)", "SIRET", "SIRET employeur."),
            FieldSeed("date_effet_mouvement", "DATE", "Date effet mouvement", "Date d'effet du mouvement DSN."),
            FieldSeed("type_mouvement", "VARCHAR(50)", "Type mouvement", "Adhésion, changement, radiation..."),
        ],
    ),
    AssetSeed(
        schema_name="ODS",
        asset_name="ODS_ROC_ETABLISSEMENT",
        asset_type="Flux / Table ODS",
        domain="ROC",
        owner="Equipe Tiers Payant",
        criticality="Très critique",
        description="Données ROC pour sécuriser les échanges de tiers payant complémentaire entre établissements et organismes complémentaires.",
        fields=[
            FieldSeed("id_flux_roc", "BIGINT", "Flux ROC", "Identifiant du flux ROC."),
            FieldSeed("code_amc", "VARCHAR(30)", "Code AMC", "Code organisme complémentaire."),
            FieldSeed("id_etablissement", "VARCHAR(40)", "Etablissement", "Identifiant établissement."),
            FieldSeed("montant_engage", "NUMERIC(12,2)", "Montant engagé", "Montant engagé en tiers payant."),
            FieldSeed("statut_engagement", "VARCHAR(40)", "Statut engagement", "Statut de l'engagement ROC."),
        ],
    ),
    AssetSeed(
        schema_name="ODS",
        asset_name="ODS_ADRI_DROITS",
        asset_type="Flux / Table ODS",
        domain="ADRi",
        owner="Equipe Droits Santé",
        criticality="Critique",
        description="Droits récupérés au moment de la facturation pour fiabiliser la situation du bénéficiaire.",
        fields=[
            FieldSeed("id_appel_adri", "BIGINT", "Appel ADRi", "Identifiant d'appel ADRi."),
            FieldSeed("id_beneficiaire", "BIGINT", "Bénéficiaire", "Bénéficiaire interrogé.", True),
            FieldSeed("date_interrogation", "TIMESTAMP", "Date interrogation", "Date d'interrogation des droits."),
            FieldSeed("statut_droit", "VARCHAR(40)", "Statut droit", "Statut de droit retourné."),
            FieldSeed("code_retour", "VARCHAR(20)", "Code retour", "Code retour ADRi."),
        ],
    ),
    AssetSeed(
        schema_name="DWH",
        asset_name="F_DRE_AMC",
        asset_type="Flux / Table de faits",
        domain="DRE / SESAM-Vitale",
        owner="MOA Tiers Payant",
        criticality="Critique",
        description="Demandes de remboursement électroniques adressées aux organismes complémentaires dans le cadre SESAM-Vitale.",
        fields=[
            FieldSeed("id_dre", "BIGINT", "DRE", "Identifiant de la DRE."),
            FieldSeed("id_beneficiaire", "BIGINT", "Bénéficiaire", "Bénéficiaire concerné.", True),
            FieldSeed("date_emission", "DATE", "Date émission", "Date d'émission de la DRE."),
            FieldSeed("montant_demande", "NUMERIC(12,2)", "Montant demandé", "Montant demandé à l'AMC."),
            FieldSeed("statut_dre", "VARCHAR(40)", "Statut DRE", "Statut de traitement de la DRE."),
        ],
    ),
]


def _get_or_create_demo_source(db: Session) -> DataSource:
    data_source = db.execute(
        select(DataSource).where(DataSource.name == DEMO_SOURCE_NAME)
    ).scalar_one_or_none()

    if data_source:
        data_source.source_type = "DEMO_FILES"
        data_source.description = "Jeu de données de démonstration pour le MVP AssurGov Santé AI."
        data_source.is_read_only = True
        data_source.environment = "dev"
        return data_source

    data_source = DataSource(
        name=DEMO_SOURCE_NAME,
        source_type="DEMO_FILES",
        description="Jeu de données de démonstration pour le MVP AssurGov Santé AI.",
        is_read_only=True,
        environment="dev",
    )
    db.add(data_source)
    db.flush()
    return data_source


def _upsert_demo_asset(db: Session, data_source: DataSource, asset_def: AssetSeed) -> DataAsset:
    """
    Upsert volontairement prudent.

    1. On cherche d'abord l'asset dans la source démo.
    2. Si absent, on cherche un asset global identique déjà conservé après nettoyage.
       Cela évite de recréer des doublons si le nettoyage a gardé l'asset d'une autre source.
    3. Sinon on crée l'asset dans la source démo.
    """

    asset = db.execute(
        select(DataAsset).where(
            DataAsset.data_source_id == data_source.id,
            func.lower(DataAsset.schema_name) == asset_def.schema_name.lower(),
            func.lower(DataAsset.asset_name) == asset_def.asset_name.lower(),
        )
    ).scalar_one_or_none()

    if asset is None:
        asset = db.execute(
            select(DataAsset)
            .where(
                func.lower(DataAsset.schema_name) == asset_def.schema_name.lower(),
                func.lower(DataAsset.asset_name) == asset_def.asset_name.lower(),
                func.lower(func.coalesce(DataAsset.domain, "")) == asset_def.domain.lower(),
            )
            .order_by(DataAsset.id.desc())
        ).scalars().first()

    if asset is None:
        asset = DataAsset(
            data_source_id=data_source.id,
            schema_name=asset_def.schema_name,
            asset_name=asset_def.asset_name,
            asset_type=asset_def.asset_type,
            domain=asset_def.domain,
            owner=asset_def.owner,
            criticality=asset_def.criticality,
            description=asset_def.description,
        )
        db.add(asset)
    else:
        asset.schema_name = asset_def.schema_name
        asset.asset_name = asset_def.asset_name
        asset.asset_type = asset_def.asset_type
        asset.domain = asset_def.domain
        asset.owner = asset_def.owner
        asset.criticality = asset_def.criticality
        asset.description = asset_def.description

    db.flush()
    return asset


def _replace_asset_fields(db: Session, asset: DataAsset, fields: list[FieldSeed]) -> int:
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

    created = 0
    for position, field in enumerate(fields, start=1):
        db.add(
            DataField(
                asset_id=asset.id,
                field_name=field.name,
                data_type=field.data_type,
                ordinal_position=position,
                is_nullable=True,
                is_sensitive=field.is_sensitive,
                business_term=field.business_term,
                description=field.description,
            )
        )
        created += 1

    db.flush()
    return created


def seed_demo_catalog(db: Session) -> dict[str, Any]:
    data_source = _get_or_create_demo_source(db)

    assets_count = 0
    fields_count = 0

    for asset_def in DEMO_ASSETS:
        asset = _upsert_demo_asset(db, data_source, asset_def)
        fields_count += _replace_asset_fields(db, asset, asset_def.fields)
        assets_count += 1

    db.commit()

    return {
        "data_source": data_source.name,
        "assets_upserted": assets_count,
        "fields_upserted": fields_count,
    }
