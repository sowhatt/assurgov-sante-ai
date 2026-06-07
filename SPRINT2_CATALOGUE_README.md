# Sprint 2 — Catalogue métier santé

Ce patch ajoute le catalogue métier du MVP AssurGov Santé AI.

## Endpoints ajoutés

- `POST /api/v1/catalog/import-demo`
- `GET /api/v1/catalog/data-sources`
- `POST /api/v1/catalog/data-sources`
- `GET /api/v1/catalog/assets`
- `GET /api/v1/catalog/assets?domain=Portabilité`
- `GET /api/v1/catalog/assets?q=NOEMIE`
- `GET /api/v1/catalog/assets/{asset_id}`
- `GET /api/v1/catalog/assets/{asset_id}/fields`
- `GET /api/v1/catalog/domains`

## Contenu métier importé

- REF_CONTRAT
- REF_GARANTIE
- DIM_AFFILIATION
- BRIDGE_COUVERTURE_PERIODE
- BRIDGE_PORTABILITE_PERIODE
- F_PRESTATION_NOEMIE
- ODS_DSN_ADHESION
- ODS_ROC_ETABLISSEMENT
- ODS_ADRI_DROITS
- F_DRE_AMC

## Commandes

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
docker compose exec backend alembic upgrade head
docker compose exec backend pytest
```

Puis dans Swagger :

```text
http://127.0.0.1:8010/docs
```

Exécuter d'abord `POST /api/v1/catalog/import-demo`.
