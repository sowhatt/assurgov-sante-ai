from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_rag_index_demo_creates_documents_and_chunks():
    response = client.post("/api/v1/rag/index-demo")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["documents_indexed"] >= 5
    assert payload["chunks_indexed"] >= 5

    documents = client.get("/api/v1/rag/documents")
    assert documents.status_code == 200
    assert any(doc["domain"] == "Portabilité" for doc in documents.json())


def test_rag_search_returns_portability_context():
    client.post("/api/v1/rag/index-demo")
    response = client.post(
        "/api/v1/rag/search",
        json={
            "query": "prestation après résiliation avec portabilité",
            "context_domain": "Portabilité",
            "top_k": 3,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert len(payload["results"]) >= 1
    assert payload["results"][0]["domain"] == "Portabilité"
    assert "portabilité" in payload["results"][0]["content"].lower()


def test_rag_ask_returns_answer_with_sources():
    client.post("/api/v1/rag/index-demo")
    response = client.post(
        "/api/v1/rag/ask",
        json={
            "question": "La portabilité peut-elle expliquer un remboursement après résiliation ?",
            "context_domain": "Portabilité",
            "top_k": 3,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "portabilité" in payload["answer"].lower()
    assert payload["sources"]
    assert payload["run_id"] is not None


def test_ai_chat_uses_rag_contract_without_breaking_frontend():
    client.post("/api/v1/rag/index-demo")
    response = client.post(
        "/api/v1/ai/chat",
        json={
            "question": "Pourquoi une prestation peut être remboursée après une résiliation avec portabilité ?",
            "context_domain": "Portabilité",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "portabilité" in payload["answer"].lower()
    assert payload["sources"]
    assert payload["run_id"] is not None
