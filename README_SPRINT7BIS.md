# Sprint 7bis — RAG entreprise réaliste

Ce patch transforme le RAG démo du Sprint 7 en module d'ingestion entreprise pour AssurGov Santé AI.

## Ce qui est ajouté

- Indexation du catalogue data dans le RAG : `/api/v1/rag/index-catalog`
- Indexation du glossaire métier : `/api/v1/rag/index-glossary`
- Indexation des règles Data Quality : `/api/v1/rag/index-quality-rules`
- Réindexation complète : `/api/v1/rag/reindex`
- Upload JSON d'un document métier : `/api/v1/rag/upload-document`
- Validation steward : `/api/v1/rag/documents/{id}/validate`
- Audit des ingestions : `/api/v1/rag/ingestion-runs`
- Métadonnées entreprise : owner, niveau de confidentialité, version, source_uri, checksum, période de validité, statut.

## Statuts des documents RAG

- `indexed` : corpus démo ou source technique disponible
- `to_review` : document chargé mais non validé
- `validated` : source forte utilisable par l'agent IA
- `deprecated` : source obsolète à ne plus privilégier

Par défaut, la recherche RAG utilise uniquement les documents `indexed` et `validated`.

## Installation

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"

$zip = Get-ChildItem "$env:USERPROFILE\Downloads" -Filter "AssurGov_Sprint7bis*.zip" |
  Sort-Object LastWriteTime -Descending |
  Select-Object -First 1

Expand-Archive -LiteralPath $zip.FullName -DestinationPath "C:\Users\moi\projets\assurgov-sante-ai" -Force

docker compose down
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend sh -c "PYTHONPATH=/app pytest"
```

## Démo rapide

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/rag/reindex" | ConvertTo-Json -Depth 8
```

Puis :

```powershell
$body = @{
  question = "Quelle règle contrôle une prestation hors période de portabilité ?"
  context_domain = "Portabilité"
  top_k = 5
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8010/api/v1/rag/ask" `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
  -ContentType "application/json" | ConvertTo-Json -Depth 8
```
