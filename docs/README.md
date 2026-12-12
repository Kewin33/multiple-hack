# Projektplanung

**Stand: 12. Dezember 2026.** Produktrichtung vom Nutzer vorgegeben; technische
Ausgestaltung ist ein Planungsentwurf, noch keine implementierte Funktion.

## Dokumente

1. [Problem und Ziel](01-problem-und-ziel.md) — Repetitive Arbeit erkennen und passend übernehmen.
2. [Lösungsideen](02-loesungsideen.md) — Gewählte Produkterfahrung und Notepad-Beispiel.
3. [Designentscheidungen](03-designentscheidungen.md) — Vorgaben, Empfehlungen und offene Fragen.
4. [MVP und Demo](04-mvp-und-demo.md) — Umsetzungsschritte und überprüfbare Abnahme.
5. [Action Chain und Analyse](05-action-chain-und-analyse.md) — Datenfluss und technische Verträge.

Alle Dokumente sind über [AGENTS.md](../AGENTS.md) in den Agentenkontext eingebunden.
Neue Dokumente müssen in beiden Verzeichnissen registriert werden.

## Gewählte Richtung

> **Du machst deine Arbeit. Der Agent erkennt wiederkehrende Abläufe und bietet an,
> sie für dich zu übernehmen.**

`Beobachten → Action Chain speichern → Muster durch LLM analysieren →
Automatisierung vorschlagen → übernehmen → Ergebnis prüfen`

Leitbeispiel: Text aus einem Notepad in ein anderes kopieren, ein `a` hinzufügen
und speichern. Das System soll die wiederkehrende Struktur erkennen, während
Textinhalte und Dokumente variieren können.

Die frühere Empfehlung „Task Copilot für Einkaufs-Routing“ ist damit abgelöst.
Einkaufs- und Rechnungsbeispiele im Repository bleiben technische Ausgangspunkte.

## Noch zu entscheiden

- Echte native Texteditoren auf welchem Desktop oder zwei kontrollierte Demo-Editoren?
- Was wird kopiert: Auswahl, Zeile oder gesamtes Dokument?
- Wo kommt `a` hin, und wird der Zieltext ergänzt oder ersetzt?
- Welche Zieldatei wird gespeichert, und wie behandeln wir vorhandenen Inhalt?
- Welcher Recorder liefert menschliche Eingaben und zugehörigen Bildschirmkontext?

Diese Fragen blockieren die Dokumentation nicht. Vor Ausführung müssen Text- und
Speichersemantik eindeutig feststehen.

## Pflege

Nutzervorgaben, technische Vorschläge und verifizierten Ist-Zustand getrennt halten.
Beschlüsse mit Datum und Begründung im Entscheidungsregister festhalten.
Die Dokumentation beschreibt das Ziel; sie behauptet keine bereits fertige Mustererkennung.
