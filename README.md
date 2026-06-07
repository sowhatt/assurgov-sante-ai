# AssurGov Santé AI — Sprint 1

Socle technique du MVP **Coverage Governance**.

## Objectif Sprint 1

- Créer le backend FastAPI.
- Ajouter PostgreSQL + pgvector via Docker Compose.
- Ajouter SQLAlchemy + Alembic.
- Créer `/api/v1/health`.
- Préparer les modèles de base du catalogue pour le Sprint 2.
- Ajouter les premiers tests Pytest.

## Démarrage rapide avec Docker

```bash
cd assurgov-sante-ai
docker compose up --build
```

Ouvrir :

- API : http://127.0.0.1:8000
- Swagger : http://127.0.0.1:8000/docs
- Health : http://127.0.0.1:8000/api/v1/health
- Health DB : http://127.0.0.1:8000/api/v1/health/db

## Appliquer la migration Alembic

Dans un autre terminal :

```bash
docker compose exec backend alembic upgrade head
```

## Démarrage local sans Docker pour le backend

PostgreSQL doit être déjà disponible.

```bash
cd assurgov-sante-ai/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Sur Mac/Linux, remplacer l’activation par :

```bash
source .venv/bin/activate
```

## Tests

```bash
cd assurgov-sante-ai/backend
pytest
```

## Endpoints Sprint 1

- `GET /`
- `GET /api/v1/health`
- `GET /api/v1/health/db`
- `GET /api/v1/catalog/data-sources`
- `POST /api/v1/catalog/data-sources`
- `GET /api/v1/catalog/assets`
- `GET /api/v1/catalog/assets/{asset_id}/fields`

## Critères d’acceptation

- Docker Compose démarre PostgreSQL et FastAPI.
- Swagger est accessible.
- `/api/v1/health` répond `ok`.
- Alembic crée les tables `data_sources`, `data_assets`, `data_fields`.
- Les tests passent.
