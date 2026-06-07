from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import DataAsset, DataField
from app.models.glossary import AiEnrichmentRun, BusinessTerm, TermAssetLink


@dataclass(frozen=True)
class TermSeed:
    term: str
    domain: str | None
    definition: str
    business_rules: str
    risks: str
    examples: str
    owner: str = "Data Governance Office"


GLOSSARY_SEEDS = [
    TermSeed(
        "Contrat",
        "Contrat",
        "Accord collectif ou individuel qui porte les garanties santé ou prévoyance et définit les droits applicables.",
        "Un contrat doit avoir une date d'effet, une date de fin éventuelle, une police et au moins une garantie active.",
        "Mauvais rattachement de prestations si la police ou la période contractuelle est incorrecte.",
        "REF_CONTRAT.numero_police, REF_CONTRAT.date_effet, REF_CONTRAT.date_fin.",
    ),
    TermSeed(
        "Affiliation",
        "Affiliation",
        "Lien entre une personne assurée ou bénéficiaire et un contrat, généralement limité par une période d'effet.",
        "Une affiliation active doit être rattachée à un contrat valide et à un bénéficiaire identifié.",
        "Ouverture ou fermeture de droits incorrecte si les dates d'affiliation sont mal gérées.",
        "DIM_AFFILIATION.date_debut, DIM_AFFILIATION.date_fin.",
    ),
    TermSeed(
        "Couverture",
        "Couverture",
        "Période pendant laquelle un bénéficiaire est éligible à une garantie santé ou prévoyance.",
        "La date de soin doit être comprise dans une période de couverture active pour la garantie concernée.",
        "Remboursement à tort ou rejet injustifié si la couverture est calculée sur la date de remboursement au lieu de la date de soin.",
        "BRIDGE_COUVERTURE_PERIODE.date_debut_couverture, date_fin_couverture.",
    ),
    TermSeed(
        "Portabilité",
        "Portabilité",
        "Maintien temporaire des garanties santé ou prévoyance d'un ancien salarié sous conditions après la fin du contrat de travail.",
        "La portabilité doit être bornée, justifiée par l'éligibilité et ne pas dépasser la durée autorisée.",
        "Anomalie de couverture si une prestation postérieure à la rupture de contrat est analysée sans tenir compte de la portabilité.",
        "BRIDGE_PORTABILITE_PERIODE.date_debut_portabilite, date_fin_portabilite.",
    ),
    TermSeed(
        "Garantie",
        "Garantie",
        "Engagement de prise en charge défini par le contrat pour une famille de soins, une option ou un collège.",
        "Une garantie doit être active à la date de soin et compatible avec le code acte.",
        "Erreur de remboursement si un acte est rattaché à une garantie non applicable.",
        "REF_GARANTIE.famille_soin, code_option, code_college.",
    ),
    TermSeed(
        "NOEMIE",
        "NOEMIE",
        "Flux d'échange utilisé pour transmettre des informations de remboursement santé entre acteurs de l'assurance maladie.",
        "La prestation doit être rapprochée du bénéficiaire, de la couverture et du code acte.",
        "Prestation non rapprochée ou interprétation erronée de la temporalité de soin.",
        "F_PRESTATION_NOEMIE.date_soin, date_remboursement, montant_rembourse.",
    ),
    TermSeed(
        "DSN",
        "DSN",
        "Déclaration Sociale Nominative utilisée pour transmettre des mouvements qui peuvent impacter affiliation et droits.",
        "Les mouvements DSN doivent être rapprochés des contrats, populations et périodes d'affiliation.",
        "Mauvaise ouverture ou fermeture des droits, notamment sur les salariés sortis.",
        "ODS_DSN_ADHESION.date_mouvement, code_population, statut_dsn.",
    ),
    TermSeed(
        "ROC",
        "ROC",
        "Dispositif permettant de sécuriser les échanges de tiers payant complémentaire entre établissements et organismes complémentaires.",
        "Un flux ROC doit disposer d'un engagement, d'un code AMC et d'un rapprochement facture.",
        "Rejet tiers payant, litige AMC ou écart de montant complémentaire.",
        "ODS_ROC_ETABLISSEMENT.numero_engagement, code_amc.",
    ),
    TermSeed(
        "ADRi",
        "ADRi",
        "Téléservice d'acquisition des droits utilisé au moment de la facturation pour fiabiliser la situation du bénéficiaire.",
        "Les droits récupérés doivent être cohérents avec l'affiliation interne et la période de couverture.",
        "Facturation erronée si les droits externes et internes divergent.",
        "ODS_ADRI_DROITS.droits_ouverts, organisme_rattachement.",
    ),
    TermSeed(
        "DRE",
        "DRE / SESAM-Vitale",
        "Demande de remboursement électronique transmise aux organismes complémentaires dans le cadre SESAM-Vitale.",
        "Une DRE doit être rapprochée d'une prestation, d'un bénéficiaire, d'un code acte et d'un montant demandé.",
        "DRE non suivie, doublon ou écart avec le remboursement complémentaire.",
        "F_DRE_AMC.id_dre, montant_demande.",
    ),
    TermSeed(
        "Date de soin",
        "Temporalité",
        "Date de réalisation de l'acte ou du soin, utilisée pour évaluer la couverture et la garantie applicable.",
        "Les règles de couverture doivent prioritairement utiliser la date de soin.",
        "Erreur de décision si l'analyse utilise la date de remboursement ou la date comptable.",
        "F_PRESTATION_NOEMIE.date_soin.",
    ),
]


def seed_glossary(db: Session) -> dict[str, int]:
    count = 0
    for seed in GLOSSARY_SEEDS:
        term = db.scalar(
            select(BusinessTerm).where(
                BusinessTerm.term == seed.term,
                BusinessTerm.domain == seed.domain,
            )
        )
        values = {
            "term": seed.term,
            "domain": seed.domain,
            "definition": seed.definition,
            "business_rules": seed.business_rules,
            "risks": seed.risks,
            "examples": seed.examples,
            "owner": seed.owner,
            "status": "validated",
            "ai_generated": "false",
        }
        if term is None:
            db.add(BusinessTerm(**values))
        else:
            for key, value in values.items():
                setattr(term, key, value)
        count += 1
    db.commit()
    return {"terms_upserted": count}


def list_terms(db: Session, q: str | None = None, domain: str | None = None, status: str | None = None) -> list[BusinessTerm]:
    statement = select(BusinessTerm).order_by(BusinessTerm.term)
    if domain:
        statement = statement.where(BusinessTerm.domain == domain)
    if status:
        statement = statement.where(BusinessTerm.status == status)
    if q:
        pattern = f"%{q}%"
        statement = statement.where(
            or_(
                BusinessTerm.term.ilike(pattern),
                BusinessTerm.domain.ilike(pattern),
                BusinessTerm.definition.ilike(pattern),
            )
        )
    return list(db.scalars(statement).all())


def create_term(db: Session, payload) -> BusinessTerm:
    term = BusinessTerm(**payload.model_dump())
    db.add(term)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Business term already exists for this domain") from exc
    db.refresh(term)
    return term


def validate_term(db: Session, term_id: int) -> BusinessTerm | None:
    term = db.get(BusinessTerm, term_id)
    if term is None:
        return None
    term.status = "validated"
    db.commit()
    db.refresh(term)
    return term


def _score_term_for_field(term: BusinessTerm, field: DataField, asset: DataAsset) -> tuple[int, str] | None:
    field_text = f"{field.field_name} {field.business_term or ''} {field.description or ''}".lower()
    term_text = f"{term.term} {term.domain or ''}".lower()
    asset_text = f"{asset.asset_name} {asset.domain or ''} {asset.description or ''}".lower()

    normalized_term = term.term.lower().replace("é", "e").replace("è", "e").replace("à", "a")
    normalized_field = field_text.replace("é", "e").replace("è", "e").replace("à", "a")
    normalized_asset = asset_text.replace("é", "e").replace("è", "e").replace("à", "a")

    if normalized_term in normalized_field:
        return 95, "Le nom ou business_term du champ correspond directement au terme."
    if term.domain and term.domain.lower() == (asset.domain or "").lower():
        return 86, "Le domaine de l'asset correspond au domaine du terme métier."
    if normalized_term in normalized_asset:
        return 82, "Le terme apparaît dans le nom ou la description de l'asset."
    if term.term in {field.business_term, asset.domain}:
        return 90, "Le business_term existant ou le domaine correspond au terme."
    return None


def suggest_terms_for_asset(db: Session, asset_id: int) -> tuple[DataAsset | None, list[dict]]:
    asset = db.scalar(
        select(DataAsset)
        .where(DataAsset.id == asset_id)
        .options(selectinload(DataAsset.fields))
    )
    if asset is None:
        return None, []

    if db.scalar(select(BusinessTerm.id).limit(1)) is None:
        seed_glossary(db)

    terms = list(db.scalars(select(BusinessTerm)).all())
    suggestions: list[dict] = []

    for term in terms:
        # Asset-level suggestion.
        if term.domain and asset.domain and term.domain.lower() == asset.domain.lower():
            suggestions.append(_upsert_link(db, term, asset, None, 88, "Le domaine de l'asset correspond au terme."))

        for field in asset.fields:
            scored = _score_term_for_field(term, field, asset)
            if scored is None:
                continue
            confidence, reason = scored
            suggestions.append(_upsert_link(db, term, asset, field, confidence, reason))

    db.commit()
    # Deduplicate returned payloads while preserving useful field-level results.
    seen = set()
    unique: list[dict] = []
    for item in suggestions:
        key = (item["term_id"], item["field_id"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return asset, unique[:25]


def _upsert_link(
    db: Session,
    term: BusinessTerm,
    asset: DataAsset,
    field: DataField | None,
    confidence: int,
    reason: str,
) -> dict:
    field_id = field.id if field is not None else None
    link = db.scalar(
        select(TermAssetLink).where(
            TermAssetLink.term_id == term.id,
            TermAssetLink.asset_id == asset.id,
            TermAssetLink.field_id == field_id,
        )
    )
    if link is None:
        link = TermAssetLink(
            term_id=term.id,
            asset_id=asset.id,
            field_id=field_id,
            confidence_score=confidence,
            suggested_by="rule_based_ai",
        )
        db.add(link)
    else:
        link.confidence_score = confidence
    return {
        "term_id": term.id,
        "term": term.term,
        "domain": term.domain,
        "asset_id": asset.id,
        "field_id": field_id,
        "field_name": field.field_name if field is not None else None,
        "confidence_score": confidence,
        "reason": reason,
    }


def enrich_asset(db: Session, asset_id: int) -> tuple[DataAsset | None, dict | None, int | None]:
    asset = db.scalar(
        select(DataAsset)
        .where(DataAsset.id == asset_id)
        .options(selectinload(DataAsset.fields))
    )
    if asset is None:
        return None, None, None

    _, suggestions = suggest_terms_for_asset(db, asset_id)
    field_names = [field.field_name for field in asset.fields]
    sensitive_fields = [field.field_name for field in asset.fields if field.is_sensitive]
    critical_fields = [
        field for field in field_names if any(token in field.lower() for token in ["date", "id_", "montant", "nir", "beneficiaire", "assure"])
    ][:8]

    recommended_rules = []
    risks = []
    domain = asset.domain or "Gouvernance"
    if domain == "Couverture":
        recommended_rules.append("Vérifier que date_soin est comprise entre date_debut_couverture et date_fin_couverture.")
        risks.append("Remboursement à tort si la couverture est absente ou mal bornée.")
    elif domain == "Portabilité":
        recommended_rules.append("Contrôler la durée de portabilité et l'éligibilité de l'ancien salarié.")
        risks.append("Maintien de droits injustifié après fin de contrat de travail.")
    elif domain == "NOEMIE":
        recommended_rules.append("Rapprocher prestation, bénéficiaire, date de soin, garantie et montant remboursé.")
        risks.append("Prestation non rapprochée ou payée hors droits.")
    elif domain == "ROC":
        recommended_rules.append("Vérifier numéro d'engagement, code AMC et rapprochement facture.")
        risks.append("Rejet tiers payant ou litige avec l'organisme complémentaire.")
    else:
        recommended_rules.append("Documenter owner, criticité, champs sensibles et règles de validité temporelle.")
        risks.append("Manque de traçabilité ou mauvaise interprétation métier.")

    if sensitive_fields:
        risks.append(f"Champs potentiellement sensibles à protéger : {', '.join(sensitive_fields[:5])}.")

    response = {
        "status": "ok",
        "asset_id": asset.id,
        "asset_name": asset.asset_name,
        "domain": asset.domain,
        "description": asset.description or f"Asset {asset.asset_name} du domaine {domain}.",
        "critical_fields": critical_fields,
        "suggested_terms": sorted({suggestion["term"] for suggestion in suggestions})[:10],
        "recommended_quality_rules": recommended_rules,
        "business_risks": risks,
    }

    run = AiEnrichmentRun(
        target_type="asset",
        target_id=asset.id,
        prompt=f"Enrichir l'asset {asset.asset_name} pour la gouvernance assurance santé.",
        response=response,
        model_name="simulated-governance-agent",
        status="success",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return asset, response, run.id


def answer_governance_question(db: Session, question: str, context_asset_id: int | None = None, context_domain: str | None = None) -> tuple[str, list[dict], int]:
    q = question.lower()
    sources: list[dict] = []

    if context_asset_id:
        asset = db.get(DataAsset, context_asset_id)
        if asset is not None:
            sources.append({"type": "asset", "id": asset.id, "name": asset.asset_name, "domain": asset.domain})

    if context_domain:
        terms = list_terms(db, domain=context_domain)[:5]
        sources.extend({"type": "term", "id": term.id, "name": term.term, "domain": term.domain} for term in terms)

    if "portabil" in q:
        answer = (
            "Une prestation après résiliation peut rester cohérente si la date de soin est comprise dans une période de portabilité valide. "
            "Il faut contrôler la fin du contrat de travail, l'éligibilité, la date de début et de fin de portabilité, puis la garantie maintenue."
        )
    elif "couverture" in q or "date de soin" in q:
        answer = (
            "Le contrôle doit partir de la date de soin. On compare cette date aux périodes de couverture et aux garanties actives. "
            "La date de remboursement sert au suivi opérationnel, mais elle ne prouve pas l'ouverture du droit au moment du soin."
        )
    elif "roc" in q:
        answer = "Pour ROC, les contrôles prioritaires sont l'engagement, le code AMC, le rapprochement facture et l'écart de montant complémentaire."
    elif "dsn" in q:
        answer = "Une anomalie DSN peut créer une erreur d'ouverture ou de fermeture de droits, donc impacter l'affiliation, la couverture et les prestations."
    else:
        answer = (
            "Analyse gouvernance : documenter le terme métier, rattacher les champs critiques, vérifier les temporalités et tracer les règles qualité. "
            "Pour le MVP, priorise couverture, portabilité, NOEMIE, DSN, ROC, ADRi et DRE."
        )

    run = AiEnrichmentRun(
        target_type="chat",
        target_id=context_asset_id,
        prompt=question,
        response={"answer": answer, "sources": sources},
        model_name="simulated-governance-agent",
        status="success",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return answer, sources, run.id
