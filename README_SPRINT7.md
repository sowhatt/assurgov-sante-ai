# Sprint 7 — OpenAI + RAG avec PostgreSQL/pgvector

Objectif : remplacer progressivement l'IA simulée par un agent RAG auditable.

## Ce que le patch ajoute

- Tables `rag_documents`, `rag_chunks`, `rag_query_logs`
- Extension PostgreSQL `vector` via Alembic
- Index HNSW sur `rag_chunks.embedding`
- Service RAG avec :
  - embeddings OpenAI si `AI_PROVIDER=openai` + `OPENAI_API_KEY`
  - embeddings locaux déterministes si OpenAI n'est pas activé
- Endpoints :
  - `POST /api/v1/rag/index-demo`
  - `GET /api/v1/rag/documents`
  - `GET /api/v1/rag/chunks`
  - `POST /api/v1/rag/search`
  - `POST /api/v1/rag/ask`
- `/api/v1/ai/chat` utilise maintenant le RAG tout en gardant le contrat du frontend Sprint 6.

## Mode recommandé pour démarrer

Laisser `AI_PROVIDER=simulated` au début. Cela permet de tester le pipeline RAG complet sans clé API et sans coût.

Pour activer OpenAI ensuite dans `backend/.env` :

```env
AI_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-5.5
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

Ne jamais exposer `OPENAI_API_KEY` côté frontend.
