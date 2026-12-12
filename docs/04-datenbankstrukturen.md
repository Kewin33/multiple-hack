# Datenbankstrukturen und Gedächtnis

**Status: logisches Zielschema; keine Migration angelegt.**
Verträge: [API](03-api-schnittstellen.md).

## Speicheraufteilung

| Ort | Inhalt |
|---|---|
| Host-Arbeitsspeicher | aktuelle Frames, begrenzte Queues, kurzfristiger Modellkontext |
| Host-SQLite `out/copilot.sqlite` | Ereignisse, Episoden, Workflows, Fragen, Freigaben, Läufe |
| `out/pending/` | vorläufige geänderte Bilder |
| `out/artifacts/` | ausgewählte dauerhafte Belege |
| Langfuse Cloud | ausgewählte Diagnose-Traces, keine fachliche Zustandsautorität |
| Gast-temporär | Recorder-/Screenshot-Zwischenstände; keine dauerhafte Gedächtniskopie |
| Host-Verzeichnis `out/demo/`, in Gast gemountet | ausschließlich Demo-Daten; Gast-Webserver als einziger DB-Besitzer |

Container kann nach Sitzungsende entfernt werden; Gedächtnis und ausgewählte
Belege liegen außerhalb. Die Demo-Daten überleben über den expliziten Mount.
Keine gemeinsame beschreibbare Copilot-DB zwischen Host und Gast. Konsistente
Exports für unabhängige Prüfer statt parallelem SQLite-Zugriff über die Mount-Grenze.

Rohbeobachtung, Modellhypothese, bestätigte Nutzerregel und Agentenausführung
sind getrennte Daten. Keine Beobachtung nachträglich passend zur Hypothese umschreiben.

IDs als opake Zeichenketten; UTC-Zeitpunkte und monotone Zeiten je Sitzung.
JSON-Payloads validieren und versionieren. Fremdschlüssel bei Umsetzung explizit
aktivieren/testen. Workflow-Versionen unveränderlich; andere fachliche Ressourcen
mit `revision`. Dateipfade ausschließlich intern erzeugen.

## Tabellen

### Beobachtung

| Tabelle | Felder / Beziehungen |
|---|---|
| `desktop_instances` | `id` PK, Container-ID, Image-Digest, Epoche, Display-ID, Auflösung, Start/Ende, Status |
| `sessions` | `id` PK, Desktop-Instanz FK, Start/Ende, Status, Plattform `linux-container`, Modell, Aufnahme-Konfiguration, Revision |
| `events` | `id` PK, Sitzung FK, Recorder-ID, Sequenz, Gast-UTC/monotone Zeit, Host-Empfangszeit, Zeitversatz/Unsicherheit, Herkunft, Eingangsquelle, optional Dispatch-Token, Kontext, Typ, App-/Fensterreferenz, Payload, optional Artefakt FK, Retention, Ablauf |
| `artifacts` | `id` PK, eindeutiger Inhaltshash, Typ, Abmessungen, Bytes, relativer Pfad, Retention, Ablauf, Verfügbarkeit |
| `model_decisions` | `id` PK, Sitzung FK, Analyseaufruf-ID, Entscheidung-ID, Werkzeug, Nutzlasthash, Status, Ergebnis, Modell-/Promptversion |
| `retention_items` | Entscheidung FK, entweder Event FK oder Artefakt FK; genau eines gesetzt |

`retention = pending | retained | expired`,
`availability = present | missing | deleted`.
Identische Bildbytes teilen eine Artefakt-ID, können aber in mehreren zeitgestempelten
Events vorkommen. Fenster-ID allein ist kein sitzungsübergreifendes Dokument.
App-/Dokumentkontext dient als Suchmerkmal; Unsicherheit der Identität bleibt sichtbar.
Frame-Metadaten enthalten Desktop-Instanz, Display-Geometrie und Koordinatenraum.
Gleiche Bildbytes dürfen sich ein Artefakt teilen, während ihre Aufnahmeereignisse
unterschiedliche Epochen besitzen. Container-ID allein identifiziert keinen Workflow.

### Episoden, Workflows und Absichten

| Tabelle | Felder / Beziehungen |
|---|---|
| `episodes` | `id` PK, Sitzung FK, Start-/Endsequenz, Grenzbegründung, vollständig/unvollständig, Herkunft, Schritte, Ergebnis |
| `episode_events` | PK Episode + Event, beide FK |
| `workflows` | `id` PK, Titel, `candidate/active/archived`, aktuelle Version, Revision |
| `workflow_versions` | PK Workflow + Version, Schema, Absicht, Parameter, Schritte, Bedingungen, erwartetes Ergebnis, Confidence, Unklarheiten, App-Signatur, Modell-/Prompt-/Bewertungsmethodenversion |
| `workflow_evidence` | PK Workflow + Version + Episode; FK auf Version und Episode |
| `intent_questions` | `id` PK, Ausgangsversion FK, Frage, `open/answered/dismissed`, Antwort, Antwortzeit, optional resultierende Version FK, Revision |

Absicht enthält `inferred | confirmed` und Herkunft der Bestätigung. Eine
Nutzerantwort kann weiterhin widersprüchlich sein; beantwortet bedeutet nicht
automatisch ausführbar. Episoden können bei verschachtelten Abläufen überlappen,
dürfen aber nicht als unabhängige Wiederholungen derselben Aktionen doppelt zählen.
Agentenepisoden und unbekannte Herkunft zählen nicht als menschliche Evidenz.

### Vorschläge und Ausführung

| Tabelle | Felder / Beziehungen |
|---|---|
| `proposals` | `id` PK, Workflow-Version FK, Sitzung FK, Desktop-Instanz FK und Epoche, Parameter, Zielkontext, konkreter Plan, Kontext-Fingerprint, Vorschau-Hash, Ablauf, Status, Ablehnungsgrund, Revision |
| `approvals` | `id` PK, eindeutiges Proposal FK, Vorschau-Hash, Freigabezeit, eindeutiger Idempotenzschlüssel, Request-Hash, Konsumierungszeit |
| `runs` | `id` PK, eindeutiges Approval FK, Sitzung FK, eingefrorener Plan, Status, Start/Ende, Verifikation, Trace-ID, optional vorheriger Lauf FK |
| `run_steps` | PK Lauf + Reihenfolge, eindeutiges Dispatch-Token, Aktion/Argumente, Zielkontext, Status, Zeiten, Ergebnis, optionale Vor-/Nach-Artefakte FK |
| `ui_events` | monotone ID PK, Typ, Zeit, optionale Sitzung, Ressourcen-ID/Revision, kleine Payload |

Proposal: `pending | consumed | dismissed | stale`.
Zusätzlich Melde-Zustand `held | notified | snoozed | suppressed` mit letztem
Gate-Grund und Zeitpunkt; Sperren aus „Später“ (Version + Sitzung) und
„Ablehnen“ (Version + Datensatz) werden dort mitgeführt.
Run: `queued | running | verifying | succeeded | paused | failed | cancelled | unverified`.
Schritt: `pending | dispatched | input_sent | verified | failed | unverified | cancelled`.

Workflow ist Rezept, Proposal ist konkreter nächster Durchlauf, Run ist dessen
eingefrorene Ausführung. Spätere Änderungen am Rezept ändern keinen laufenden Auftrag.

## Beziehungen

```mermaid
erDiagram
    desktop_instances ||--o{ sessions : hosts
    sessions ||--o{ events : records
    artifacts o|--o{ events : illustrates
    sessions ||--o{ episodes : contains
    episodes ||--o{ episode_events : cites
    events ||--o{ episode_events : supports
    workflows ||--|{ workflow_versions : versions
    workflow_versions ||--o{ workflow_evidence : cites
    episodes ||--o{ workflow_evidence : supports
    workflow_versions ||--o{ intent_questions : clarifies
    workflow_versions ||--o{ proposals : instantiates
    proposals ||--o| approvals : authorizes
    approvals ||--o| runs : starts
    runs ||--o{ run_steps : contains
    sessions ||--o{ model_decisions : receives
    model_decisions ||--o{ retention_items : selects
```

Diagramm ist Übersicht; zusätzliche FKs und XOR-Bedingungen stehen in den Tabellen.

## Indizes und Invarianten

- `UNIQUE(session_id, recorder_instance_id, sequence)` bei Events.
- `UNIQUE(session_id, analysis_call_id, decision_id)` für alle Modellmeldungen;
  gleiche ID mit anderer Nutzlast als Konflikt behandeln.
- Indizes nach Sitzung/Zeit, Episodenbeginn, Workflow-App-Signatur und Aktualität.
- Eindeutige Proposal-Approval-Run-Verknüpfungen verhindern doppelte Laufanlage.
- Freigabe, Proposal-Konsumierung und Run-Anlage in einer Transaktion.
- Ein Desktop-Worker beansprucht Läufe atomar; keine parallelen Desktop-Mutationen.
- Fehlende/verfallene Belege verhindern eine ausführbare Version, löschen aber
  nicht automatisch die historische Existenz des Workflows.
- Belegauswahl, Referenzen und dauerhafte Retention gemeinsam schreiben.
- `ui_events` mit fachlicher Änderung committen; erst danach publizieren.

## Retention und Wiederanlauf

1. Bilddatei vollständig schreiben und atomar veröffentlichen, dann referenzieren.
2. Eingangsereignisse und Bilder mit vorläufiger Frist speichern.
3. Gemini-Auswahl auf bekannte verfügbare IDs prüfen; referenzierte Belege behalten.
4. Nicht ausgewählte unreferenzierte Inhalte nach Frist/Größenlimit löschen.
   Lückenmetadaten dürfen bleiben, abgelaufene persönliche Payloads nicht heimlich.
5. Dauerhafte referenzierte Belege nicht still löschen. Bei Speicherlimit pausieren
   oder explizite Bereinigung anbieten.
6. Nach Crash fehlende Dateien markieren und verwaiste temporäre Dateien bereinigen.
   Keine neuen Bilder rückdatieren, um fehlende Belege zu ersetzen.

Pufferdauer und Speicherlimits bleiben offen. „Dauerhaft“ bedeutet ausgewählt bis
zur expliziten Löschung, nicht sämtliche PC-Nutzung für immer.
GC und Belegauswahl gegen Rennen absichern. Lokales Löschen entfernt nicht automatisch
bereits exportierte Langfuse-Inhalte.

Nummerierte Migrationen mit Backup-/Restore-Pfad. Nach Neustart laufende/verifizierende
Runs und abgeschickte Schritte ohne Abschluss als unbestätigt markieren;
keine automatischen Wiederholungen.
Bei Container-Neuanlage neue Desktop-Instanz/Epoche und neue Beobachtungssitzung.
Offene Vorschläge der alten Epoche werden `stale`; unterbrochene Läufe
`unverified`. Keine alten Linux-Fenster-IDs wiederverwenden. Workflow-Versionen
bleiben verfügbar und werden mit aktuellen App-/Dokumentkontexten neu gebunden.

## Getrennte Demo-Daten

Vorschlag: `out/demo/demo.sqlite` mit `intake_messages`, `crm_drafts`,
`support_tickets`. Echte UI-Speicherung, synthetische Inhalte.
Erwartete Testresultate liegen in Prüfer-Fixtures, nicht im Modellkontext.
Demo-Reset und Gedächtnis-Reset sind getrennte, klar benannte Aktionen.

### Manuelle Aufgaben in spotlight

Die Tabelle spotlight hat die Spalten id (TEXT PRIMARY KEY) und data (TEXT,
JSON). Gespeichert werden Prompt, Ziel, Status, Zeit der letzten Änderung,
Schritte, gekürzte Ausgaben und Fehler. Beim Neustart werden unvollständige
Pläne abgebrochen. Die Anzeige umfasst die letzten 100 Aufgaben. Ältere
Einträge bleiben bis zur Löschung der lokalen Daten erhalten.

### Bildschirmgedächtnis

screen_vectors speichert pro Betriebsart und Display bis zu 5000 eindeutige
OCR-Zeilen im Klartext, Zeitstempel und 384-dimensionale Float32-Vektoren.
sqlite-vec berechnet die Kosinusdistanz. indexed_frames markiert verarbeitete
Bilder. Die Zeilen bleiben nach dem Ablauf der Screenshot-Aufbewahrungszeit
erhalten. reset-memory löscht sie und markiert bestehende Aufnahmen als
verarbeitet. Die Pause unterbricht die Erfassung und Abfrage. Der separate
Autocomplete-Schalter deaktiviert nur die Vorschläge. Eine Pause löscht
bereits gespeicherte Inhalte nicht.
