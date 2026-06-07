# Sprint 4 — Glossaire métier + enrichissement IA

Objectif : ajouter un glossaire métier santé/prévoyance et un premier agent IA simulé pour enrichir le catalogue.

## Nouvelles tables

- `business_terms`
- `term_asset_links`
- `ai_enrichment_runs`

## Nouvelles routes

```text
POST /api/v1/glossary/import-demo
GET  /api/v1/glossary/terms
POST /api/v1/glossary/terms
GET  /api/v1/glossary/terms/{term_id}
POST /api/v1/glossary/terms/{term_id}/validate
POST /api/v1/glossary/suggest-for-asset/{asset_id}
POST /api/v1/ai/enrich/asset/{asset_id}
POST /api/v1/ai/chat
```

## Installation

Depuis PowerShell :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
Expand-Archive -Path "$env:USERPROFILE\Downloads\AssurGov_Sprint4_Glossaire_IA_Patch.zip" -DestinationPath "C:\Users\moi\projets\assurgov-sante-ai" -Force

docker compose down
docker compose up --build
```

Dans un deuxième PowerShell :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
docker compose exec backend alembic upgrade head
docker compose exec backend sh -c "PYTHONPATH=/app pytest"
```

## Tests fonctionnels rapides

Importer le glossaire :

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/glossary/import-demo" | ConvertTo-Json -Depth 5
```

Lister les termes :

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8010/api/v1/glossary/terms" | ConvertTo-Json -Depth 5
```

Enrichir un asset, par exemple l'asset `38` si c'est `F_PRESTATION_NOEMIE` chez toi :

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/ai/enrich/asset/38" | ConvertTo-Json -Depth 5
```

Tester le chat IA :

```powershell
$body = @{ question = "Pourquoi une prestation peut être remboursée après une résiliation avec portabilité ?"; context_domain = "Portabilité" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/ai/chat" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -ContentType "application/json" | ConvertTo-Json -Depth 5
```

## Note MVP

L'IA est simulée de manière déterministe dans ce sprint. L'objectif est de stabiliser le contrat API, les traces d'audit et le workflow métier avant de brancher OpenAI/RAG dans un sprint ultérieur.
