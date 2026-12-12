# Projektanweisungen

## Projekt und Ziel

Dieses Repository ist die Grundlage für den Make It Hackathon, Marble Computer-Use Track.
Die gewählte Produktrichtung ist ein Agent für repetitive Desktop-Arbeit:
Er speichert beobachtete Action Chains, lässt ein LLM Automatisierungsmöglichkeiten
analysieren und bietet die Übernahme wiederkehrender Abläufe an.
Leitbeispiel: Text von einem Notepad in ein anderes kopieren, ein `a` hinzufügen
und speichern. Technische Architektur und genaue Text-/Speichersemantik sind noch offen.

## Verbindlicher Planungskontext

Vor Produkt-, Architektur- oder Implementierungsarbeit die folgenden Dokumente lesen.
Alle Planungsdokumente in `docs/` gehören zum Projektkontext dieser `AGENTS.md`:

| Dokument | Inhalt |
|---|---|
| [docs/README.md](docs/README.md) | Einstieg, Status, Lesereihenfolge und Pflege |
| [docs/01-problem-und-ziel.md](docs/01-problem-und-ziel.md) | Briefing, vorhandene Grundlage, Problem und Erfolgskriterien |
| [docs/02-loesungsideen.md](docs/02-loesungsideen.md) | Gewählte Produkterfahrung, Notepad-Beispiel und Scope |
| [docs/03-designentscheidungen.md](docs/03-designentscheidungen.md) | Offene Entscheidungen, Vorschläge und Konsequenzen |
| [docs/04-mvp-und-demo.md](docs/04-mvp-und-demo.md) | Umsetzungsschritte, Demoablauf und Abnahmeszenarien |
| [docs/05-action-chain-und-analyse.md](docs/05-action-chain-und-analyse.md) | Aufzeichnung, Speicherung, Musteranalyse, LLM-Ausgabe und Ausführung |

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
- Die früher vorgeschlagene Einkaufs-Demo ist durch die Action-Chain-Richtung abgelöst.
- Rohereignisse, normalisierte Action Chains, erkannte Muster und ausführbare Pläne trennen.
- LLM-Vorschläge sind Hypothesen mit Belegen; keine erfundenen Beobachtungen oder allgemeine
  Automatisierbarkeit aus einer einzigen Demonstration behaupten.
- Aufzeichnungen von Menschen und Agenten unterscheiden; eigene Agentenaktionen nicht als
  neue menschliche Wiederholungen zählen.
- Behauptungen über Fertigstellung durch passende Prüfungen belegen; offene Punkte offen lassen.

