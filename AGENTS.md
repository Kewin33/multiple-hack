# Projektanweisungen

## Projekt und Ziel

Dieses Repository ist die Grundlage für den Make It Hackathon, Marble Computer-Use Track.
Die gewählte Produktrichtung ist ein appübergreifender Agent für repetitive PC-Arbeit.
Gemini beobachtet zeitgestempelte Aktionen und geänderte Screenshots, erkennt
Workflows, klärt Absichten und wählt relevante Belege zur Speicherung aus.
Konkrete Ausführungen benötigen Nutzerfreigabe. CLI und Webinterface begleiten
den Ablauf; zwei Browser-Demos zeigen den Nutzen, begrenzen aber nicht den Scope.
Zielplattform ist ein Linux-X11-Desktop in zwei Betriebsarten: **Docker** mit Cua
wie im vorhandenen Starter (für Windows-/macOS-Hosts und die Demo; Nutzer arbeitet
über den Viewer, der Host-Desktop wird nicht aufgenommen) und **nativ** auf einem
Linux-X11-Desktop (nur nach ausdrücklichem Start; siehe docs/01-architektur.md). Der Windows-Rework-Prototyp ist keine Zielplattform.

## Verbindlicher Planungskontext

Vor Produkt-, Architektur- oder Implementierungsarbeit die folgenden Dokumente lesen.
Alle Planungsdokumente in `docs/` gehören zum Projektkontext dieser `AGENTS.md`:

| Dokument | Inhalt |
|---|---|
| [docs/README.md](docs/README.md) | Pitch, Lösungsansatz, Entscheidungen, Demos und Abnahme |
| [docs/01-architektur.md](docs/01-architektur.md) | Komponenten, UML, Datenfluss, Ordnerstruktur und Umsetzung |
| [docs/02-techstack.md](docs/02-techstack.md) | Technologien, Gemini, Langfuse Cloud, Konfiguration und Kosten |
| [docs/03-api-schnittstellen.md](docs/03-api-schnittstellen.md) | Recorder-/Modellverträge, HTTP/SSE, Freigaben und MCP |
| [docs/04-datenbankstrukturen.md](docs/04-datenbankstrukturen.md) | Gedächtnis, Tabellen, Beziehungen und Retention |
| [docs/05-corporate-design.md](docs/05-corporate-design.md) | Design-Tokens, Radix UI, Dashboard, Demos und Approval-UX |
| [docs/06-recherche-workflow-erkennung.md](docs/06-recherche-workflow-erkennung.md) | Papers, bestehende Lösungen, Eignung für den MVP und Vergleichstest |
| [docs/07-meilensteine.md](docs/07-meilensteine.md) | Fahrplan, Abhängigkeiten, Blocker und Nachweise pro Meilenstein |

### Dokumentation aktuell halten

- Jede neue Datei in `docs/` hier und in `docs/README.md` mit Zweck verlinken.
- Bei Umbenennung oder Löschung beide Verzeichnisse aktualisieren.
- Fachliche Inhalte bleiben in `docs/`; diese Datei bindet sie ein, statt sie zu duplizieren.
- Vorschläge, bestätigte Entscheidungen und implementiertes Verhalten klar trennen.
- Beschlossene Entscheidungen in `docs/README.md` mit Datum, Status und Begründung festhalten.
- Bei Änderungen an Scope, Verhalten oder Architektur die betroffenen Dokumente im selben Schritt aktualisieren.
- Planung auf Deutsch; vorhandene Codebezeichner und Dateikonventionen beibehalten.

## Arbeit im Repository

- `README.md` ist die englische Anleitung zum Ausprobieren der App für die Jury.
- `docs/hackathon-brief.md` enthält das Hackathon-Briefing und die Startanweisungen der Starter.
- `starter/first_run.py` ist der Browser-Checkpoint; `starter/openai_first_run.py` der Desktop-Starter.
- `starter/openai_first_run.py` ist die maßgebliche Docker-/Cua-Linux-Grundlage.
  Manueller interaktiver Viewer, Watch-only-Replay und Agentenmodus sind verschieden.
- `app/` enthält die Übungsoberflächen, `data/` Workflows und Beispielabläufe.
- `Rework/` enthält den bestehenden Windows-/Gemini-Live-/FastMCP-Prototyp.
- Für das Zielsystem nur geeignete Modell-/Vertragslogik wiederverwenden; keine
  Win32-Aufnahme/-Steuerung als Linux-Abhängigkeit übernehmen.
- Host/Gast-Grenzen, Viewer-Eingabeherkunft, Koordinatenräume und Container-Epochen
  ausdrücklich modellieren. Dauerhaftes Gedächtnis überlebt Container-Neuanlage.
- Bestehende lokale Änderungen respektieren; keine fremden Änderungen überschreiben.
- `.env` bleibt lokal. Keine Schlüssel oder echten Kundendaten in Dokumentation oder Beispielen.
- Demo und Entwicklung verwenden synthetische Daten.
- Replay, manuellen Desktop und tatsächliche Agentenausführung ausdrücklich unterscheiden.
- Ältere Einkaufs-/Notepad-Beispiele sind keine verbindlichen Verträge der neuen Browser-Demos.
- Rohereignisse, normalisierte Action Chains, erkannte Muster und ausführbare Pläne trennen.
- LLM-Vorschläge sind Hypothesen mit Belegen; keine erfundenen Beobachtungen oder allgemeine
  Automatisierbarkeit aus einer einzigen Demonstration behaupten.
- Aufzeichnungen von Menschen und Agenten unterscheiden; eigene Agentenaktionen nicht als
  neue menschliche Wiederholungen zählen.
- Hohe Confidence ersetzt keine Nutzerfreigabe; Beobachter und Desktop-Executor trennen.
- Demo-Executor darf keine direkten Demo-API-/Datenbank-Abkürzungen oder versteckten Testlösungen nutzen.
- Behauptungen über Fertigstellung durch passende Prüfungen belegen; offene Punkte offen lassen.

