# Sprint 5 — Data Quality Engine

Ce patch ajoute le moteur Data Quality simulé du MVP AssurGov Santé AI.

## Nouvelles tables

- `quality_rules`
- `quality_runs`
- `quality_results`
- `quality_anomalies`

## Endpoints

- `POST /api/v1/data-quality/import-demo-rules`
- `GET /api/v1/data-quality/rules`
- `POST /api/v1/data-quality/rules`
- `GET /api/v1/data-quality/rules/{rule_id}`
- `POST /api/v1/data-quality/rules/{rule_id}/run`
- `POST /api/v1/data-quality/run-all`
- `GET /api/v1/data-quality/runs`
- `GET /api/v1/data-quality/runs/{run_id}`
- `GET /api/v1/data-quality/anomalies`
- `GET /api/v1/data-quality/summary`

## Règles métier incluses

- DQ-001 : prestation sans couverture active à la date de soin
- DQ-002 : affiliation sans contrat collectif valide
- DQ-003 : garantie inactive à la date de soin
- DQ-004 : portabilité supérieure à la durée autorisée
- DQ-005 : prestation remboursée hors période de portabilité
- DQ-006 : acte dentaire ou optique incompatible avec la garantie
- DQ-007 : flux ROC sans engagement ou AMC reconnu
- DQ-008 : DRE AMC non rapprochée avec une prestation ou facture

## Installation

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
Expand-Archive -Path "$env:USERPROFILE\Downloads\AssurGov_Sprint5_Data_Quality_Patch.zip" -DestinationPath "C:\Users\moi\projets\assurgov-sante-ai" -Force

docker compose down
docker compose up --build
```

Dans un second terminal :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
docker compose exec backend alembic upgrade head
docker compose exec backend sh -c "PYTHONPATH=/app pytest"
```

Résultat attendu : `29 passed` environ.
