from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models.catalog import DataAsset
from app.models.data_quality import QualityRule
from app.models.glossary import BusinessTerm
from app.models.rag import RagDocument, RagIngestionRun, RagQueryLog


@dataclass(frozen=True)
class DemoDoc:
    title: str
    domain: str
    content: str
    metadata: dict[str, Any]


DEMO_DOCUMENTS = [
    DemoDoc(
        title="Règle métier portabilité santé prévoyance",
        domain="Portabilité",
        content=(
            "La portabilité correspond au maintien temporaire des garanties santé et prévoyance après la fin du contrat de travail. "
            "Une prestation après résiliation peut être cohérente si la date de soin est comprise entre date_debut_portabilite et date_fin_portabilite, "
            "si l'ancien salarié est éligible et si la garantie concernée est maintenue. Le contrôle qualité doit aussi vérifier que la durée ne dépasse pas le plafond applicable, souvent 12 mois dans le MVP."
        ),
        metadata={"source": "Sprint 7 demo", "priority": "high"},
    ),
    DemoDoc(
        title="Contrôle couverture à la date de soin",
        domain="Couverture",
        content=(
            "Le contrôle de couverture doit se faire à la date de soin et non à la date de remboursement ou à la date comptable. "
            "La règle DQ-001 rapproche F_PRESTATION_NOEMIE avec BRIDGE_COUVERTURE_PERIODE pour vérifier que le bénéficiaire dispose d'une couverture active et d'une garantie compatible."
        ),
        metadata={"source": "Sprint 7 demo", "quality_rule": "DQ-001"},
    ),
    DemoDoc(
        title="Flux NOEMIE et temporalités de remboursement",
        domain="NOEMIE",
        content=(
            "Les prestations NOEMIE portent des temporalités différentes : date de soin, date de remboursement et parfois date comptable. "
            "Pour éviter les erreurs de décision, la date de soin pilote l'ouverture du droit et la garantie applicable, tandis que la date de remboursement sert au suivi opérationnel."
        ),
        metadata={"source": "Sprint 7 demo"},
    ),
    DemoDoc(
        title="ROC ADRi DRE et tiers payant complémentaire",
        domain="ROC",
        content=(
            "Les flux ROC, ADRi et DRE interviennent dans le tiers payant et les échanges SESAM-Vitale. "
            "ROC sécurise l'engagement de paiement avec l'organisme complémentaire, ADRi fiabilise les droits au moment de la facturation, et la DRE doit être rapprochée d'une prestation ou facture pour éviter les doublons et les rejets."
        ),
        metadata={"source": "Sprint 7 demo", "related_domains": ["ADRi", "DRE / SESAM-Vitale"]},
    ),
    DemoDoc(
        title="Agent IA gouvernance et garde-fous",
        domain="Gouvernance",
        content=(
            "L'agent IA AssurGov ne doit pas décider seul. Il propose une analyse, cite les sources RAG, indique les règles de qualité concernées et laisse la validation au data steward, à la MOA ou au responsable gouvernance. "
            "Les réponses doivent rester auditables et traçables dans les logs RAG."
        ),
        metadata={"source": "Sprint 7 demo", "governance": True},
    ),
]


SEARCHABLE_STATUSES = ("indexed", "validated")


def _provider_name() -> str:
    return "openai" if settings.use_openai else "simulated"


def _hash_embedding(text_value: str, dimension: int | None = None) -> list[float]:
    dimension = dimension or settings.rag_embedding_dimension
    vector = [0.0] * dimension
    tokens = [token.strip(".,;:!?()[]{}'\"").lower() for token in text_value.split()]
    tokens = [token for token in tokens if token]
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimension
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[bucket] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [round(value / norm, 6) for value in vector]


def _openai_embedding(text_value: str) -> list[float] | None:
    if not settings.use_openai:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        result = client.embeddings.create(model=settings.openai_embedding_model, input=text_value)
        return list(result.data[0].embedding)
    except Exception:
        return None


def embed_text(text_value: str) -> tuple[list[float], str, bool]:
    embedding = _openai_embedding(text_value)
    if embedding is not None:
        return embedding, settings.openai_embedding_model, False
    return _hash_embedding(text_value), "local-hash-embedding", True


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.6f}" for value in vector) + "]"


def _chunk_content(content: str, max_chars: int = 900) -> list[str]:
    paragraphs = [part.strip() for part in content.split("\n") if part.strip()]
    if not paragraphs:
        paragraphs = [content.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(current) + len(paragraph) + 1 <= max_chars:
            current = f"{current}\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current)
            current = paragraph
    if current:
        chunks.append(current)
    return chunks


def _checksum(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _delete_source_type(db: Session, source_type: str) -> None:
    db.execute(text("DELETE FROM rag_documents WHERE source_type = :source_type"), {"source_type": source_type})
    db.flush()


def _log_ingestion(
    db: Session,
    source_type: str,
    documents_indexed: int,
    chunks_indexed: int,
    message: str,
    details: dict[str, Any] | None = None,
    status: str = "success",
) -> RagIngestionRun:
    run = RagIngestionRun(
        source_type=source_type,
        status=status,
        documents_indexed=documents_indexed,
        chunks_indexed=chunks_indexed,
        provider=_provider_name(),
        message=message,
        details_json=details,
        finished_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()
    return run


def _upsert_document_with_chunks(
    db: Session,
    *,
    title: str,
    source_type: str,
    domain: str | None,
    content: str,
    metadata: dict[str, Any] | None = None,
    status: str = "indexed",
    owner: str | None = None,
    confidentiality_level: str = "interne",
    version: str = "1.0",
    source_uri: str | None = None,
    effective_date: str | None = None,
    expiration_date: str | None = None,
) -> tuple[RagDocument, int]:
    # The sprint 7 schema keeps a unique constraint on (title, source_type), so an
    # enterprise re-index is idempotent: latest approved source replaces previous chunks.
    existing = db.scalar(select(RagDocument).where(RagDocument.title == title, RagDocument.source_type == source_type))
    if existing is not None:
        db.delete(existing)
        db.flush()

    checksum = _checksum(content)
    document = RagDocument(
        title=title,
        source_type=source_type,
        domain=domain,
        status=status,
        metadata_json=metadata or {},
        owner=owner,
        confidentiality_level=confidentiality_level,
        version=version,
        source_uri=source_uri,
        checksum=checksum,
        effective_date=effective_date,
        expiration_date=expiration_date,
        indexed_at=datetime.now(timezone.utc),
    )
    db.add(document)
    db.flush()

    chunks_indexed = 0
    for index, chunk in enumerate(_chunk_content(content), start=1):
        embedding, model_name, used_fallback = embed_text(f"{title}\nDomaine: {domain}\n{chunk}")
        content_hash = _checksum(chunk)
        db.execute(
            text(
                """
                INSERT INTO rag_chunks
                    (document_id, chunk_index, content, content_hash, embedding, metadata_json)
                VALUES
                    (:document_id, :chunk_index, :content, :content_hash, CAST(:embedding AS vector), CAST(:metadata_json AS json))
                """
            ),
            {
                "document_id": document.id,
                "chunk_index": index,
                "content": chunk,
                "content_hash": content_hash,
                "embedding": _vector_literal(embedding),
                "metadata_json": json.dumps({"embedding_model": model_name, "used_fallback": used_fallback}),
            },
        )
        chunks_indexed += 1

    return document, chunks_indexed


def index_demo_documents(db: Session) -> dict[str, Any]:
    _delete_source_type(db, "sprint7-demo")
    documents_indexed = 0
    chunks_indexed = 0

    for demo in DEMO_DOCUMENTS:
        _, created_chunks = _upsert_document_with_chunks(
            db,
            title=demo.title,
            source_type="sprint7-demo",
            domain=demo.domain,
            content=demo.content,
            metadata=demo.metadata,
            status="indexed",
            owner="AssurGov MVP",
            confidentiality_level="interne",
            source_uri="embedded://sprint7/demo",
        )
        documents_indexed += 1
        chunks_indexed += created_chunks

    _log_ingestion(db, "sprint7-demo", documents_indexed, chunks_indexed, "Corpus démo Sprint 7 réindexé.")
    db.commit()
    return {"documents_indexed": documents_indexed, "chunks_indexed": chunks_indexed, "provider": _provider_name()}


def _asset_document_content(asset: DataAsset) -> str:
    fields = []
    for field in sorted(asset.fields, key=lambda item: item.ordinal_position or 9999):
        fields.append(
            "- "
            + field.field_name
            + f" ({field.data_type})"
            + (f" | terme métier: {field.business_term}" if field.business_term else "")
            + (f" | sensible: {field.is_sensitive}" if field.is_sensitive else "")
            + (f" | description: {field.description}" if field.description else "")
        )
    return "\n".join(
        [
            f"Asset: {asset.schema_name}.{asset.asset_name}",
            f"Type: {asset.asset_type}",
            f"Domaine: {asset.domain}",
            f"Owner: {asset.owner}",
            f"Criticité: {asset.criticality}",
            f"Description: {asset.description}",
            "Champs:",
            *fields,
        ]
    )


def index_catalog_documents(db: Session) -> dict[str, Any]:
    assets = list(
        db.scalars(
            select(DataAsset)
            .options(selectinload(DataAsset.fields))
            .order_by(DataAsset.domain, DataAsset.schema_name, DataAsset.asset_name)
        ).all()
    )
    _delete_source_type(db, "catalog")
    documents_indexed = 0
    chunks_indexed = 0
    for asset in assets:
        title = f"Catalogue {asset.schema_name}.{asset.asset_name}"
        content = _asset_document_content(asset)
        _, created_chunks = _upsert_document_with_chunks(
            db,
            title=title,
            source_type="catalog",
            domain=asset.domain,
            content=content,
            metadata={
                "asset_id": asset.id,
                "data_source_id": asset.data_source_id,
                "asset_name": asset.asset_name,
                "schema_name": asset.schema_name,
                "criticality": asset.criticality,
            },
            status="validated",
            owner=asset.owner or "Data Office",
            confidentiality_level="interne",
            source_uri=f"catalog://data_assets/{asset.id}",
        )
        documents_indexed += 1
        chunks_indexed += created_chunks
    _log_ingestion(db, "catalog", documents_indexed, chunks_indexed, "Catalogue data indexé dans le RAG.")
    db.commit()
    return {"documents_indexed": documents_indexed, "chunks_indexed": chunks_indexed, "provider": _provider_name()}


def _term_document_content(term: BusinessTerm) -> str:
    return "\n".join(
        [
            f"Terme: {term.term}",
            f"Domaine: {term.domain}",
            f"Statut: {term.status}",
            f"Définition: {term.definition}",
            f"Règles métier: {term.business_rules or 'N/A'}",
            f"Risques: {term.risks or 'N/A'}",
            f"Exemples: {term.examples or 'N/A'}",
        ]
    )


def index_glossary_documents(db: Session) -> dict[str, Any]:
    terms = list(db.scalars(select(BusinessTerm).order_by(BusinessTerm.domain, BusinessTerm.term)).all())
    _delete_source_type(db, "glossary")
    documents_indexed = 0
    chunks_indexed = 0
    for term in terms:
        _, created_chunks = _upsert_document_with_chunks(
            db,
            title=f"Glossaire {term.term}",
            source_type="glossary",
            domain=term.domain,
            content=_term_document_content(term),
            metadata={"term_id": term.id, "term_status": term.status, "ai_generated": term.ai_generated},
            status="validated" if term.status == "validated" else "to_review",
            owner=term.owner or "Data Steward",
            confidentiality_level="interne",
            source_uri=f"glossary://business_terms/{term.id}",
        )
        documents_indexed += 1
        chunks_indexed += created_chunks
    _log_ingestion(db, "glossary", documents_indexed, chunks_indexed, "Glossaire métier indexé dans le RAG.")
    db.commit()
    return {"documents_indexed": documents_indexed, "chunks_indexed": chunks_indexed, "provider": _provider_name()}


def _quality_rule_document_content(rule: QualityRule) -> str:
    return "\n".join(
        [
            f"Règle: {rule.rule_code} - {rule.title}",
            f"Domaine: {rule.domain}",
            f"Sévérité: {rule.severity}",
            f"Statut: {rule.status}",
            f"Description: {rule.description or 'N/A'}",
            f"Asset cible: {rule.target_asset_name or 'N/A'}",
            f"Expression SQL ou logique: {rule.sql_expression or 'N/A'}",
            f"Impact métier: {rule.business_impact or 'N/A'}",
        ]
    )


def index_quality_rule_documents(db: Session) -> dict[str, Any]:
    rules = list(db.scalars(select(QualityRule).order_by(QualityRule.domain, QualityRule.rule_code)).all())
    _delete_source_type(db, "quality-rules")
    documents_indexed = 0
    chunks_indexed = 0
    for rule in rules:
        _, created_chunks = _upsert_document_with_chunks(
            db,
            title=f"Règle qualité {rule.rule_code}",
            source_type="quality-rules",
            domain=rule.domain,
            content=_quality_rule_document_content(rule),
            metadata={"rule_id": rule.id, "rule_code": rule.rule_code, "severity": rule.severity},
            status="validated" if rule.status == "active" else "to_review",
            owner=rule.owner or "Data Quality Owner",
            confidentiality_level="interne",
            source_uri=f"quality-rules://quality_rules/{rule.id}",
        )
        documents_indexed += 1
        chunks_indexed += created_chunks
    _log_ingestion(db, "quality-rules", documents_indexed, chunks_indexed, "Règles qualité indexées dans le RAG.")
    db.commit()
    return {"documents_indexed": documents_indexed, "chunks_indexed": chunks_indexed, "provider": _provider_name()}


def upload_document(
    db: Session,
    *,
    title: str,
    content: str,
    domain: str | None,
    source_type: str,
    owner: str | None,
    confidentiality_level: str,
    version: str,
    source_uri: str | None,
    effective_date: str | None,
    expiration_date: str | None,
    metadata_json: dict[str, Any] | None,
) -> tuple[RagDocument, int]:
    document, chunks_indexed = _upsert_document_with_chunks(
        db,
        title=title,
        source_type=source_type,
        domain=domain,
        content=content,
        metadata=metadata_json or {"origin": "manual_upload"},
        status="to_review",
        owner=owner,
        confidentiality_level=confidentiality_level,
        version=version,
        source_uri=source_uri,
        effective_date=effective_date,
        expiration_date=expiration_date,
    )
    _log_ingestion(db, source_type, 1, chunks_indexed, f"Document '{title}' chargé en statut to_review.")
    db.commit()
    db.refresh(document)
    return document, chunks_indexed


def validate_document(db: Session, document_id: int, target_status: str = "validated") -> RagDocument | None:
    document = db.get(RagDocument, document_id)
    if document is None:
        return None
    document.status = target_status
    document.indexed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(document)
    return document


def reindex_enterprise_sources(db: Session) -> dict[str, Any]:
    sources = []
    totals = {"documents_indexed": 0, "chunks_indexed": 0}
    for name, fn in [
        ("catalog", index_catalog_documents),
        ("glossary", index_glossary_documents),
        ("quality-rules", index_quality_rule_documents),
    ]:
        result = fn(db)
        sources.append({"source_type": name, **result})
        totals["documents_indexed"] += result["documents_indexed"]
        totals["chunks_indexed"] += result["chunks_indexed"]
    return {"sources": sources, "provider": _provider_name(), **totals}


def list_documents(
    db: Session,
    source_type: str | None = None,
    domain: str | None = None,
    status: str | None = None,
) -> list[RagDocument]:
    stmt = select(RagDocument).order_by(RagDocument.source_type, RagDocument.domain, RagDocument.title)
    if source_type:
        stmt = stmt.where(RagDocument.source_type == source_type)
    if domain:
        stmt = stmt.where(RagDocument.domain == domain)
    if status:
        stmt = stmt.where(RagDocument.status == status)
    return list(db.scalars(stmt).all())


def list_ingestion_runs(db: Session, limit: int = 20) -> list[RagIngestionRun]:
    return list(db.scalars(select(RagIngestionRun).order_by(RagIngestionRun.id.desc()).limit(limit)).all())


def list_chunks(db: Session, limit: int = 50) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT c.id, c.document_id, d.title, d.domain, d.source_type,
                   d.status AS document_status, d.confidentiality_level,
                   c.chunk_index, c.content, c.metadata_json
            FROM rag_chunks c
            JOIN rag_documents d ON d.id = c.document_id
            ORDER BY d.source_type, d.domain, d.title, c.chunk_index
            LIMIT :limit
            """
        ),
        {"limit": limit},
    ).mappings().all()
    return [dict(row) for row in rows]


def has_indexed_chunks(db: Session) -> bool:
    count = db.execute(
        text("SELECT COUNT(*) FROM rag_chunks c JOIN rag_documents d ON d.id = c.document_id WHERE d.status IN ('indexed', 'validated')")
    ).scalar_one()
    return int(count) > 0


def search_chunks(
    db: Session,
    query: str,
    context_domain: str | None = None,
    top_k: int | None = None,
    include_to_review: bool = False,
) -> list[dict[str, Any]]:
    if not has_indexed_chunks(db):
        index_demo_documents(db)

    top_k = top_k or settings.rag_top_k_default
    embedding, model_name, used_fallback = embed_text(query)
    params: dict[str, Any] = {"embedding": _vector_literal(embedding), "top_k": top_k}
    conditions = [] if include_to_review else ["d.status IN ('indexed', 'validated')"]
    if context_domain:
        conditions.append("lower(d.domain) = lower(:context_domain)")
        params["context_domain"] = context_domain
    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    rows = db.execute(
        text(
            f"""
            SELECT
                c.id,
                c.document_id,
                d.title,
                d.domain,
                d.source_type,
                d.status AS document_status,
                d.confidentiality_level,
                c.chunk_index,
                c.content,
                c.metadata_json,
                1 - (c.embedding <=> CAST(:embedding AS vector)) AS score
            FROM rag_chunks c
            JOIN rag_documents d ON d.id = c.document_id
            {where_clause}
            ORDER BY c.embedding <=> CAST(:embedding AS vector)
            LIMIT :top_k
            """
        ),
        params,
    ).mappings().all()

    results = []
    for row in rows:
        item = dict(row)
        item["score"] = float(item.get("score") or 0.0)
        item["embedding_model"] = model_name
        item["used_fallback"] = used_fallback
        results.append(item)
    return results


def _build_simulated_answer(question: str, sources: list[dict[str, Any]]) -> str:
    q = question.lower()
    source_titles = ", ".join(sorted({source.get("title", "source") for source in sources})[:3])
    if "portabil" in q:
        return (
            "Selon le contexte RAG, une prestation après résiliation peut être cohérente si la date de soin tombe dans une période de portabilité valide, "
            "si l'éligibilité est justifiée et si la garantie concernée est maintenue. Les contrôles prioritaires sont DQ-004 sur la durée de portabilité "
            "et DQ-005 sur la prestation hors période de portabilité. Sources utilisées : " + source_titles + "."
        )
    if "catalog" in q or "champ" in q or "table" in q:
        return (
            "Selon le catalogue RAG, il faut identifier l'asset, ses champs, son domaine, son owner et sa criticité avant de proposer une règle ou un rapport. "
            "Sources utilisées : " + source_titles + "."
        )
    if "qualit" in q or "dq" in q:
        return (
            "Selon les règles qualité indexées, l'analyse doit rattacher chaque anomalie à une règle DQ, un domaine, une sévérité, un impact métier et un owner. "
            "Sources utilisées : " + source_titles + "."
        )
    if "roc" in q:
        return (
            "Pour ROC, le RAG recommande de contrôler l'engagement de paiement, le code AMC, le rapprochement facture et les écarts de montant complémentaire. "
            "Sources utilisées : " + source_titles + "."
        )
    if "dre" in q or "sesam" in q:
        return (
            "Une DRE doit être rapprochée d'une prestation ou facture, du bénéficiaire, du code acte et du montant demandé afin de limiter doublons et rejets. "
            "Sources utilisées : " + source_titles + "."
        )
    return (
        "Analyse RAG AssurGov : compare la date de soin aux périodes de couverture, vérifie la garantie active, puis rattache les anomalies aux règles DQ et au glossaire métier. "
        "Sources utilisées : " + source_titles + "."
    )


def _openai_answer(question: str, sources: list[dict[str, Any]]) -> tuple[str | None, str, bool]:
    if not settings.use_openai:
        return None, "simulated-rag-agent", True
    try:
        from openai import OpenAI

        context = "\n\n".join(
            f"Source {idx + 1} - {source.get('title')} ({source.get('domain')}, {source.get('source_type')}):\n{source.get('content')}"
            for idx, source in enumerate(sources)
        )
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.responses.create(
            model=settings.openai_model,
            instructions=(
                "Tu es l'agent AssurGov Santé AI. Réponds en français, de manière concise, auditable et orientée assurance santé/prévoyance. "
                "Utilise uniquement le contexte RAG fourni. Cite les sources utiles par leur titre. Indique les contrôles métier ou règles DQ pertinentes. "
                "Si le contexte ne suffit pas, dis-le clairement au lieu d'inventer."
            ),
            input=f"Contexte RAG:\n{context}\n\nQuestion utilisateur:\n{question}",
            store=False,
        )
        return response.output_text, settings.openai_model, False
    except Exception:
        return None, "simulated-rag-agent", True


def answer_with_rag(
    db: Session,
    question: str,
    context_domain: str | None = None,
    context_asset_id: int | None = None,
    top_k: int | None = None,
    include_to_review: bool = False,
) -> tuple[str, list[dict[str, Any]], int, str, str, bool]:
    results = search_chunks(db, question, context_domain=context_domain, top_k=top_k, include_to_review=include_to_review)
    sources = [
        {
            "type": "rag_chunk",
            "id": item["id"],
            "document_id": item["document_id"],
            "title": item["title"],
            "domain": item["domain"],
            "source_type": item.get("source_type"),
            "document_status": item.get("document_status"),
            "confidentiality_level": item.get("confidentiality_level"),
            "chunk_index": item["chunk_index"],
            "score": item["score"],
            "content": item["content"],
        }
        for item in results
    ]

    answer, model_name, used_fallback = _openai_answer(question, sources)
    provider = "openai" if answer is not None and not used_fallback else "simulated"
    if answer is None:
        answer = _build_simulated_answer(question, sources)
        model_name = "simulated-rag-agent"
        used_fallback = True

    log = RagQueryLog(
        question=question,
        context_domain=context_domain,
        retrieved_chunks=sources,
        answer=answer,
        model_name=model_name,
        provider=provider,
        used_fallback="true" if used_fallback else "false",
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return answer, sources, log.id, provider, model_name, used_fallback
