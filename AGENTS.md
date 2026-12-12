# Projektanweisungen

## Projekt und Ziel

Dieses Repository ist die Grundlage für den Make It Hackathon, Marble Computer-Use Track.
Wir planen einen Agenten, der im Arbeitskontext hilft, gezielt nachfragt und bei
unpassendem Timing still bleibt. Die Produkt- und Architekturwahl ist noch offen.

## Verbindlicher Planungskontext

Vor Produkt-, Architektur- oder Implementierungsarbeit die folgenden Dokumente lesen.
Alle Planungsdokumente in `docs/` gehören zum Projektkontext dieser `AGENTS.md`:

| Dokument | Inhalt |
|---|---|
| [docs/README.md](docs/README.md) | Einstieg, Status, Lesereihenfolge und Pflege |
| [docs/01-problem-und-ziel.md](docs/01-problem-und-ziel.md) | Briefing, vorhandene Grundlage, Problem und Erfolgskriterien |
| [docs/02-loesungsideen.md](docs/02-loesungsideen.md) | Produktideen, Abwägungen und empfohlene MVP-Richtung |
| [docs/03-designentscheidungen.md](docs/03-designentscheidungen.md) | Offene Entscheidungen, Vorschläge und Konsequenzen |
| [docs/04-mvp-und-demo.md](docs/04-mvp-und-demo.md) | Umsetzungsschritte, Demoablauf und Abnahmeszenarien |

### Dokumentation aktuell halten

- Jede neue Datei in `docs/` hier und in `docs/README.md` mit Zweck verlinken.
- Bei Umbenennung oder Löschung beide Verzeichnisse aktualisieren.
- Fachliche Inhalte bleiben in `docs/`; diese Datei bindet sie ein, statt sie zu duplizieren.
- Vorschläge, bestätigte Entscheidungen und implementiertes Verhalten klar trennen.
- Beschlossene Entscheidungen in `docs/03-designentscheidungen.md` mit Datum und Begründung festhalten.
- Bei Änderungen an Scope, Verhalten oder Architektur die betroffenen Dokumente im selben Schritt aktualisieren.
- Planung auf Deutsch; vorhandene Codebezeichner und Dateikonventionen beibehalten.

## Arbeit im Repository

- `README.md` enthält das Hackathon-Briefing und die bestehenden Startanweisungen.
- `starter/first_run.py` ist der Browser-Checkpoint; `starter/openai_first_run.py` der Desktop-Starter.
- `app/` enthält die Übungsoberflächen, `data/` Workflows und Beispielabläufe.
- Bestehende lokale Änderungen respektieren; keine fremden Änderungen überschreiben.
- `.env` bleibt lokal. Keine Schlüssel oder echten Kundendaten in Dokumentation oder Beispielen.
- Demo und Entwicklung verwenden synthetische Daten.
- Replay, manuellen Desktop und tatsächliche Agentenausführung ausdrücklich unterscheiden.
- Behauptungen über Fertigstellung durch passende Prüfungen belegen; offene Punkte offen lassen.

