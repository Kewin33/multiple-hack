# API-Schnittstellen

**Status: geplante Verträge, keine bereits verfügbaren neuen Endpunkte.**
Siehe [Architektur](01-architektur.md) und [Datenmodell](04-datenbankstrukturen.md).

## Grundregeln

Lokales HTTP-API unter `/api/v1`, JSON, opake IDs und UTC-Zeitpunkte.
Gespeicherte/modellseitige Verträge erhalten `schema_version`, veränderliche
Ressourcen `revision`. Workflow-Versionen sind unveränderlich.

Backend bindet nur an Loopback. Vorgeschlagener lokaler Zugang: einmaliger
Bootstrap-Code aus dem Startablauf wird gegen HttpOnly-Sitzungscookie getauscht;
Mutationen benötigen CSRF-Schutz und Host-/Origin-Prüfung. Keine offene
CORS-Freigabe. Provider-Schlüssel und Bootstrap-Codes nicht protokollieren.
Demo-Seiten dürfen keine Copilot-Freigaben auslösen.

## Host-/Gast-Grenze und Desktop-Sitzung

Copilot-HTTP/SSE liegt am Host; die Demo-Web-API liegt separat auf Gast-Loopback.
Der Cua-Viewer transportiert menschliche Eingaben in den Linux-Container.
Agentenaktionen laufen ausschließlich über den freigegebenen Cua-Adapter.
Es gibt keine Win32-Eingaben. In der Docker-Betriebsart keine Aufnahme des Host-Desktops;
in der nativen Betriebsart ist der eigene X11-Desktop der „Gast“ (`desktop_kind=native`).

Interner Vertrag `DesktopSession`:
`desktop_id`, `desktop_kind` (`docker | native`), `epoch`, `container_id` (nur Docker), `image_digest`, `display_id`,
`width`, `height`, `coordinate_space`, `viewer_status`, `recorder_status`.
Token nicht in öffentlichen Statusantworten ausgeben.
Ein Neustart von Container/Display erhöht die Epoche und invalidiert Kontextbindungen.

Der Host startet den Gast-Recorder über einen langlebigen Prozesskanal.
Vorschlag: versionierte JSONL-Metadaten auf stdout, Diagnose auf stderr,
Bildbytes separat mit ID/Länge/Hash übertragen. Beendigung, Backpressure,
Sequenzlücken und Wiederanlauf explizit behandeln. Kein ungeprüfter Modelltext
wird als Gast-Shellkommando ausgeführt.

Vorhandene Cua-Viewer-Aufzeichnung am gepinnten Image auf Live-Ausgabe prüfen;
falls nötig Viewer-Eingang instrumentieren. Herkunft muss am Eingabepfad
feststehen, nicht aus einem generischen Linux-„synthetic input“-Flag geraten werden.

Fehlerformat: `error.code`, `error.message`, `error.details`, `request_id`.
Keine Roh-Stacks oder Secrets im Browser. Typische Statuscodes: `401/403` Zugang,
`404` unbekannt, `409` Konflikt, `410` verfallen, `422` ungültig, `503` nicht verfügbar.

## Recorder → Analyse

`ObservationBatch`:

| Feld | Inhalt |
|---|---|
| `schema_version`, `session_id`, `batch_id` | Identität und Vertrag |
| `desktop_id`, `epoch`, `recorder_instance_id` | Linux-Gast und konkrete Display-/Recorder-Laufzeit |
| `sequence_start/end` | geordneter Bereich zur Deduplizierung |
| `captured_at`, `monotonic_ms` | Uhrzeit und sitzungsbezogene Dauer |
| `received_at`, `clock_offset_ms`, `clock_uncertainty_ms` | Host-Empfang und geschätzter Gast-/Host-Zeitversatz |
| `events[]` | ID, Sequenz, Zeit, Typ, Herkunft, App-/Fensterreferenz, Payload |
| `frames[]` | Frame-/Artefakt-ID, Hash, Aufnahmezeit, Fenster-/Bildbereichsabbildung |
| `gaps[]` | verlorene Ereignisse, ersetzte Bilder oder fehlende Sicht |

Herkunft `human | agent | unknown`, Kontext `work | control_ui`.
Zusätzlich `input_source = viewer | executor | guest_other | unknown` und bei
Agenteneingaben Dispatch-Token. Monotone Uhren verschiedener Prozesse nicht direkt
vergleichen. Epoche und Recorder-ID begrenzen die Gültigkeit von Sequenzen.
Frames tragen Breite/Höhe und `coordinate_space=guest_desktop_pixels`.
Bekannte unveränderte Bilder referenzieren statt erneut hochladen.
Gemini-Aufrufe sind zustandslos: Ein Bild, das ein Aufruf auswerten soll, muss
in diesem Aufruf enthalten sein; frühere Fenster gehen als Zusammenfassung ein.
Text und Bild nicht als atomar angekommen voraussetzen; IDs und Zeitbereiche
verbinden sie. Unklare Zuordnung verhindert einen ausführbaren Vorschlag.

## Gemini → Backend

Im Beobachtungsmodus sind nur diese Meldewerkzeuge vorgesehen:

| Werkzeug | Pflichtinhalt | Wirkung |
|---|---|---|
| `retain_evidence` | Entscheidung-ID, Sitzung, Event-/Artefakt-IDs, Kurzbegründung | vorhandene Belege dauerhaft auswählen |
| `record_episode` | Entscheidung-ID, Grenzen, Belege, semantische Schritte, vollständig/unvollständig | Episode mit benötigten Belegen speichern |
| `propose_workflow` | Entscheidung-ID, Episoden, Absicht, Parameter, Schritte, Bedingungen, Confidence, Unklarheiten | neue Workflow-Version |
| `ask_intent` | Entscheidung-ID, Workflow-Version, konkrete Frage, Belege | deduplizierte Rückfrage |
| `suggest_execution` | Entscheidung-ID, Workflow-Version, aktueller Kontext, Parameter | Backend erstellt Vorschau, keine Ausführung |

Rückgabe `accepted`, `duplicate` oder Fehler wie `unknown_evidence`,
`evidence_expired`, `invalid_schema`, `unsupported_step`.
Idempotenz über Sitzung + Analyseaufruf-ID + Entscheidung-ID für **alle** Meldungen.
Provider-Tool-Call-ID und fachliche Entscheidung-ID getrennt halten.
Keine beliebigen Dateipfade, SQL-, Shell- oder Desktopbefehle akzeptieren.

### Workflow-Version

- `intent`: Beschreibung, `inferred | confirmed`, Herkunft einer Bestätigung.
- `parameters`: typisierte Variablen und Quellen ihrer Bindung.
- `steps[]`: Reihenfolge, semantische Operation, Zielrolle, Argumentvorlagen,
  Beleg-IDs, Vorbedingung und erwarteter Nachzustand.
- `preconditions`, `expected_result`, `ambiguities`, `exceptions`.
- `confidence`: getrennt für Wiederholung, Absicht, Ausführbarkeit; jeweils
  `low | medium | high`, Belege und öffentliche Kurzbegründung.
- Modell-, Prompt- und Bewertungsmethodenversion.
- `executor_supported`: Backend-Prüfung, keine Modellgarantie.

Erster Operationskatalog: `focus`, `read_visible`, `click`, `type_text`,
`key_chord`, `scroll`, `verify`. „Ticket erledigen“ ist noch kein ausführbarer
Schritt. Neue Inhalte werden aktuell gebunden, nicht aus alten Beispielen replayt.

Pro Unklarheit/Version höchstens eine aktive Frage. Antwort mit Frage-ID und
Revision speichern; bestätigte Regel erzeugt neue Version. „Weiß ich nicht“
ist keine Bestätigung. Alte Freigaben gelten nicht für die neue Version.

## Webinterface → Backend

Alle Pfade relativ zu `/api/v1`. Listen mit Cursor und begrenztem `limit`.

| Methode / Pfad | Vertrag |
|---|---|
| `GET /status` | Host-Backend, Container/Display, Viewer, Recorder, Modell, Executor, Speicher, Telemetrie |
| `POST /sessions` | Beobachtung starten; aktive Sitzung führt zu `409` |
| `POST /sessions/{id}/pause` | Aufnahme/Versand pausieren; Lauf vor nächster Aktion pausieren |
| `POST /sessions/{id}/resume` | nur Beobachtung fortsetzen, keine Ausführung freigeben |
| `POST /sessions/{id}/stop` | Sitzung beenden; Teilzustand dokumentieren |
| `GET /sessions/{id}/events` | vorhandene Ereignisse und Lücken |
| `GET /artifacts/{id}` | berechtigter Zugriff; `410` bei verfallenem Inhalt |
| `GET /memory?q=&limit=` | Nur lesend: Bildschirmgedächtnis (`screen_vectors`) mit Suche, Status und letzten 30 Screenshots samt Indexstatus; Konsolenseite „Memory“ |
| `GET /workflows` | Kandidaten und bestätigte Workflows |
| `GET /workflows/{id}/versions/{version}` | Schritte, Absicht, Confidence, Belege |
| `POST /workflows/{id}/versions` | Korrektur mit Ausgangsversion; neue Version |
| `GET /questions` | offene Rückfragen |
| `POST /questions/{id}/answer` | Antwort und `expected_revision`; Neubewertung auslösen |
| `GET /proposals` | offene konkrete Vorschläge |
| `GET /proposals/{id}` | Parameter, Änderungen, Hash, Ablauf und Status |
| `POST /proposals/{id}/approve` | genau diesen Plan freigeben und einen Lauf anlegen |
| `POST /proposals/{id}/dismiss` | `later | reject`, optionale Begründung |
| `GET /runs/{id}` | Schritte, Verifikation, Teilzustand |
| `POST /runs/{id}/cancel` | Abbruch anfordern; vor nächster Aktion stoppen |
| `GET /events` | SSE-Statusstrom |

`later` unterdrückt dieselbe Vorschlagsversion in dieser Sitzung; `reject` wird
Feedback, nicht automatisch globale Löschung. Nutzerkorrekturen invalidieren
betroffene Vorschläge. Backend bleibt einzige Zustandsautorität.

## Freigabe und Idempotenz

Approval enthält `expected_revision`, `workflow_version`, `preview_hash`,
`idempotency_key`. Quelle, Ziel, Eingaben, Plan und `context_fingerprint` stammen
aus der gespeicherten Vorschau, nicht aus frei ersetzbaren Approval-Feldern.
Auch `desktop_id` und `epoch` sind gebunden. Ein neu angelegter Container darf
keinen alten freigegebenen Durchlauf übernehmen.

1. Vorschlag offen, Version aktuell, Frist gültig, Plan unterstützt.
2. Gegenwart passt zum gebundenen fachlichen Kontext; Cursoränderung allein
   ist kein neuer Datensatz.
3. Freigabe, Konsumierung des Vorschlags und Laufanlage atomar speichern.
4. `202` liefert `approval_id`, `run_id`, `status=queued`.
5. Gleicher Idempotenzschlüssel und gleiche Nutzlast liefern dieselben IDs.
   Andere Nutzlast oder neue Freigabe eines konsumierten Vorschlags: `409`.
6. Worker prüft Kontext nochmals vor Mutation. Zwischenzeitlicher Wechsel
   führt zu `paused`, nicht zu Ausführung auf dem neuen Ziel.

Ein Klick auf die Desktop-Benachrichtigung öffnet nur die Vorschau.

## Echtzeit / SSE

Ereignis: `id`, `event`, `data` mit Zeit, optionaler Sitzung,
Ressourcen-ID, Revision und Payload.

Typen: `capture.status`, `frame.sent`, `analysis.status`, `workflow.created`,
`question.created`, `proposal.created`, `proposal.held`, `proposal.notified`,
`proposal.stale`, `run.updated`, `step.updated`, `budget.updated`, `service.error`.

`proposal.held` trägt den Grund des Melde-Gates (`user_active`, `mid_episode`,
`uncertain_boundary`, `snoozed`, `rejected`, `run_active`, `other_hint_visible`);
`proposal.notified` markiert den einen angezeigten Hinweis. Regel:
[Wann der Copilot sich meldet](README.md#wann-der-copilot-sich-meldet--und-wann-er-still-bleibt).

Persistente Zustandsänderungen erhalten einen wiederaufnehmbaren Cursor.
Frame-Zähler/Heartbeats sind flüchtig und zusammengefasst, kein vollständiges Audit-Log.
Reconnect über `Last-Event-ID`; bei verfallenem Cursor `resync_required` und
Ressourcen neu abfragen. Doppelte Events anhand ID/Revision verwerfen.

UI unterscheidet gesendet, vorgeschlagen, freigegeben, Eingabe gesendet und
Ergebnis geprüft. Nur öffentliche Antworten/Begründungen, keine internen Gedanken.

## Executor → Cua-/Linux-Desktop-Adapter

Logische Operationen: Fokus setzen, klicken, Text eingeben, Tastenkombination,
scrollen und Screenshot prüfen. Ein optionaler FastMCP-Wrapper kann diese
Operationen anbieten, verwendet aber **Cua im Linux-Gast**, nicht den bestehenden
Win32-Server. Starter belegt Screenshot und Klick; weitere Cua-Operationen
am gepinnten Image vor Verwendung prüfen.

Aktionsvertrag: `desktop_id`, `epoch`, `run_id`, `step_id`, `dispatch_token`,
`frame_id`, Zielkontext, Operation und typisierte Argumente.
Klickkoordinaten beziehen sich auf Pixel des angegebenen Gast-Screenshots.
Viewer-Zoom, Host-DPI und Host-Fensterposition sind keine Aktionskoordinaten.
Bei Bildzuschnitten oder normierten Plan-Koordinaten muss der Adapter explizit
auf aktuelle Gast-Pixel abbilden. Auflösungs-/Geometriewechsel erzwingt neue Prüfung.
Linux-Fensterreferenzen werden zusammen mit Epoche und App-Kontext validiert.

Zielvertrag ergänzt `run_id`, `step_id` und eine kurzlebige Berechtigung, die
an aktiven Lauf, Schritt, Ziel und erlaubte Aktion gebunden ist. Nur der
Freigabedienst stellt sie aus; der Beobachter erhält sie nicht.
Ein dauerhaftes globales `approved=true` reicht nicht.

Jeder Dispatch hat ein eindeutiges Token. Bestätigte Eingaben nicht erneut
senden; unbekanntes Resultat erst verifizieren. OS-Eingabe und DB-Commit sind
nicht atomar: nach Crash beweist eine ID allein keine Exactly-once-Ausführung.
Tool-Erfolg bedeutet Eingabe gesendet, noch nicht fachliches Ziel erreicht.
Container-/Viewer-Abbruch führt zu Pause oder unbestätigtem Ergebnis.
Unabhängige menschliche Viewer-Eingaben stoppen neue Agenten-Dispatches.

## Demo- und Telemetriegrenzen

Demo-Anwendungen im Gast besitzen eigene Datenendpunkte für ihre UI. Sie sind keine
Agentenwerkzeuge. Seed, Reset und Ergebnisprüfungen gehören zum Testharness.
Der Agent bekommt weder Fixture-Erwartungen noch direkten DB-/DOM-Zugriff.
Langfuse wird ausschließlich serverseitig angebunden; Exportfehler verändern
keine Freigabe und werden separat angezeigt.
Native Linux-Hinweise dürfen nur eine Proposal-ID als Meldung ausgeben; sie erhalten
keine Approval-Berechtigung. Verbindliche Freigabe erfolgt im Host-Dashboard.
Der Hinweisweg und die Rückkehr zum Dashboard müssen im Viewer getestet werden;
ein Dashboard-Banner bleibt bei fehlender Gast-Benachrichtigungsintegration verfügbar.

## Implementiert · Getrennte Vorschlagszeiten

`GET /api/v1/status` liefert unter `suggestions` die Einstellungen.
`POST /api/v1/settings/suggestions` übernimmt mit Sitzung und CSRF-Header eine
nichtleere Teilmenge dieser Felder und liefert die vollständigen Einstellungen.

| Feld | Standard | Wirkung |
|---|---|---|
| `workflow_idle_s` | 1,5 | Mindestpause seit der letzten menschlichen Eingabe vor einem Workflow-Hinweis |
| `autocomplete_idle_s` | 1,5 | Wartezeit nach Texteingabe vor einem Inline-Vorschlag |
| `autocomplete_enabled` | true | Inline-Vorschläge unabhängig von der Workflow-Erkennung aktivieren |

Zeiten in Sekunden von 0,1 bis 3600 in Zehntelschritten. Ungültige Eingaben
ergeben HTTP 422. Die Werte bleiben in SQLite unter `meta.suggestions` erhalten.
`suggestions.changed` signalisiert Änderungen per SSE. Die globale Pause
unterdrückt beide Hinweisarten, ohne die Einstellungen zu überschreiben.
Der bisherige lokale Electron-Timer entfällt. Bestehende lokale Zeitwerte
werden nicht automatisch in den gemeinsamen Backend-Wert übernommen.

### Spotlight

GET /api/v1/tasks liefert die letzten 100 Aufgaben in absteigender Reihenfolge.
POST /api/v1/tasks nutzt Sitzung und CSRF-Schutz. Mit action=plan und prompt
entsteht eine neue ID. Eine Änderung ersetzt die bisherige Freigabe.
Nur action=run mit aktueller ID startet geprüfte Schritte. Ausnahme ist der
einzelne Taschenrechnerstart. action=cancel stoppt weitere Schritte.
Ein erneutes run nach einem Fehler setzt beim fehlgeschlagenen Schritt an.
Zustände sind thinking, review, running, done, error und cancelled.
In SQLite bleiben Eingaben, Schritte, Ergebnisse und Fehler lokal erhalten.
Keine vertraulichen Daten eingeben. Freitext wird vom konfigurierten Modell
verarbeitet. Der Filter erkennt nur gängige Geheimnisformate.

POST /api/v1/autocomplete/request erhöht bei aktiver Vervollständigung den
Auslösezähler für das fokussierte Testfeld. Die optionale Einstellung shortcuts
enthält spotlight, preview, accept, undo und stop. Die Testseiten lesen
Tastenkürzel und Zähler über /autocomplete/settings.

GET /api/v1/status enthält bei aktivem Bildschirmgedächtnis semantic mit
lines (Zahl der gespeicherten Passagen), state (Indexzustand) und adapter
(Desktop-Anbindung). Die Suche erfolgt lokal zwischen Hilfsprozess und
Backend über anonyme Pipes. Die HTTP-API liefert keine OCR-Passagen aus.
