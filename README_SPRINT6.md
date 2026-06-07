# Sprint 6 — Frontend React connecté

Objectif : rendre AssurGov Santé AI démontrable avec un frontend React connecté au backend FastAPI.

## Installation

Depuis le dossier projet :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai"
Expand-Archive -Path "$env:USERPROFILE\Downloads\AssurGov_Sprint6_Frontend_React_Patch.zip" -DestinationPath "C:\Users\moi\projets\assurgov-sante-ai" -Force
```

## Backend

Laisser le backend tourner sur le port 8010 :

```powershell
docker compose up --build
```

## Frontend

Dans un deuxième terminal :

```powershell
cd "C:\Users\moi\projets\assurgov-sante-ai\frontend"
npm install
npm run dev
```

Ouvrir :

```text
http://127.0.0.1:5173
```

Le proxy Vite redirige `/api/v1` vers `http://127.0.0.1:8010/api/v1`.

## Tests frontend

```powershell
npm test
```

## Parcours de démo

1. Dashboard : vérifier KPI catalogue / règles / anomalies / score qualité.
2. Catalogue : filtrer `NOEMIE`, `Portabilité`, `ROC`.
3. Glossaire : importer le glossaire démo si besoin.
4. Data Quality : importer les règles DQ puis lancer toutes les règles.
5. Assistant IA : poser une question sur la portabilité.

## Résultat attendu

Le frontend fonctionne même si l’API n’est pas disponible grâce à des données fallback. Quand l’API répond, le badge affiche `API connectée`.
