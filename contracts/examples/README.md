# Beispieldaten

Synthetische Beispieldaten fuer den Mock-Modus des Dashboards (Form entspricht contracts/api-v1.ts). Alle Inhalte sind erfunden.

| Datei | Endpunkt |
|---|---|
| status.json | GET /api/v1/status |
| workflows.json | GET /api/v1/workflows |
| workflow-version.json | GET /api/v1/workflows/{id}/versions/{v} |
| episodes.json | GET /api/v1/episodes |
| questions.json | GET /api/v1/questions |
| proposals.json | GET /api/v1/proposals (ein Vorschlag `notified`, einer `held` mit fehlender Firma) |
| proposal-detail.json | GET /api/v1/proposals/{id} |
| approve-response.json | POST /api/v1/proposals/{id}/approve (202) |
| runs.json, run.json | GET /api/v1/runs, GET /api/v1/runs/{id} |
| session-events.json | GET /api/v1/sessions/{id}/events |
| analysis.json | GET /api/v1/analysis |
| sse-events.txt | GET /api/v1/events |
