# Sprint 3 — Connecteurs et scan metadata

## Objectif

Le Sprint 3 transforme le catalogue AssurGov en outil alimentable par des sources déclarées : SQL Server, PostgreSQL, CSV, Excel, TXT et fichiers de démonstration.

Le MVP ne stocke aucun mot de passe. Le scan SQL Server est simulé au niveau metadata pour figer le contrat API avant l'ajout d'un vrai driver ODBC/pyodbc dans un sprint ultérieur.

## Nouveaux endpoints

```text
POST /api/v1/data-sources
GET  /api/v1/data-sources
GET  /api/v1/data-sources/{id}
POST /api/v1/data-sources/{id}/test-connection
POST /api/v1/data-sources/{id}/scan
GET  /api/v1/data-sources/{id}/scan-history
POST /api/v1/import/files
```

## Installation du patch

Depuis PowerShell :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
Expand-Archive -Path "$env:USERPROFILE\Downloads\AssurGov_Sprint3_Connecteurs_Patch.zip" -DestinationPath "C:\Users\moi\projets\assurgov-sante-ai" -Force
```

Puis :

```powershell
docker compose down
docker compose up --build
```

Dans un deuxième PowerShell :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
docker compose exec backend alembic upgrade head
docker compose exec backend sh -c "PYTHONPATH=/app pytest"
```

## Exemple : déclarer une source SQL Server

```powershell
$body = @{
  name = "SQL Server Assurance Santé"
  source_type = "SQL_SERVER"
  description = "Base SQL Server lecture seule pour scanner le catalogue santé."
  is_read_only = $true
  environment = "dev"
  connection_metadata = @{
    host = "localhost"
    database = "ASSUR_SANTE_DWH"
    schema = "DWH"
  }
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/data-sources" -Body $body -ContentType "application/json"
```

## Tester la connexion

Remplace `{id}` par l'id retourné par la commande précédente :

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/data-sources/{id}/test-connection"
```

## Scanner la source

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/data-sources/{id}/scan"
```

## Voir l'historique de scan

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8010/api/v1/data-sources/{id}/scan-history" | ConvertTo-Json -Depth 5
```

## Import fichiers par description metadata

```powershell
$files = @{
  data_source_name = "Import fichiers Sprint 3"
  files = @(
    @{
      filename = "prestations_noemie_2026.csv"
      schema_name = "IMPORT"
      domain = "NOEMIE"
      columns = @("id_prestation", "id_beneficiaire", "date_soin", "montant_rembourse")
    },
    @{
      filename = "portabilite_periode.xlsx"
      schema_name = "IMPORT"
      columns = @("id_assure", "date_debut_portabilite", "date_fin_portabilite")
    }
  )
} | ConvertTo-Json -Depth 6

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8010/api/v1/import/files" -Body $files -ContentType "application/json"
```

## Résultat attendu des tests

```text
14 passed
```

Le Sprint 3 est validé si :

- les migrations Alembic passent ;
- les tests passent ;
- une data source peut être créée ;
- la connexion peut être testée ;
- le scan crée des assets et des champs ;
- l'historique de scan est consultable ;
- l'import fichiers crée des assets depuis des descriptions de fichiers.
