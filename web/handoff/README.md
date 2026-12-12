# Übergabe an das Backend-Team · Marble Console

Stand 12.12.2026 gegen `origin/feat/backend-mvp` bei `2f236af`. **Vorschlag zur Abstimmung**, keine implementierten Routen. Die [TypeScript-Typen](console-v1.proposed.ts) sind die zugehörige Entwurfsvorlage. Alle Pfade unten sind relativ zu `/api/v1`.

## Was beim Merge wichtig ist

1. Backend-Team arbeitet auf `feat/backend-mvp` außerhalb von `web/`. Dashboard-Team behält `web/`. Beide PRs gehen nach `main`. Keine fremden Dateien überschreiben. Konflikte an die jeweilige Seite melden.
2. Backend-Team ergänzt die Typen in `contracts/api-v1.ts`, Beispiele in `contracts/examples/`, Implementierung, Migrationen, Tests und die zugehörigen Dokumente. Bestehende v1-Felder und Routen erhalten. Für neue Dokumente die Verlinkung gemäß AGENTS.md beachten.
3. Neue GET-Routen in `copilot/api/server.py` **vor** dem SPA-Fallback registrieren. Unbekannte API-Pfade müssen JSON mit 404 liefern. Der aktuelle Fallback liefert sonst HTML mit 200. Neben `/assets/` auch `/marble.png`, `/Satoshi-400.woff2` und `/hero.webp` gezielt aus `web/dist/` ausliefern. Kein Zugriff auf das übrige Repository.
4. Nach Freigabe des Vertrags Dashboard-Team informieren. Dieses übernimmt die Typen per Import, ersetzt die Sammelabfragen in `web/src/History.tsx`, lädt Seiten und Details bei Bedarf und bindet SSE ein. Merge allein aktiviert keine Live-Daten.
5. Für die gemeinsame Probe im integrierten Checkout zuerst in `web/` mit Node 22 und npm `npm ci && npm run build` ausführen, dann Backend aus dem Repo-Root starten. Die statischen Routen werden beim Start eingerichtet. Den Bootstrap-Link der CLI im Browser öffnen. Keine Codes ins Git oder in Logs übernehmen.

## Ist-Zustand und Lücken

Die Desktop-App lädt lokal über file:// und zeigt Beispiele. Im authentifizierten Browser lädt „Load API history“ einen manuellen Snapshot über GET /status, /sessions/{sid}/events?limit=500, /analysis, /runs und pro Lauf /runs/{id}. Grenzen sind 500 normalisierte Aktionen und 50 Lücken der aktuellen Sitzung, 30 Analysen, 50 Läufe. Verknüpfte Frames erben im UI derzeit den Aktionszeitpunkt. Fehlerstufen werden geschätzt. Die drei Demo-Fehler sind synthetisch.

Für Electron muss das Dashboard-Team später den einmaligen Bootstrap im selben Electron-Sitzungskontext über die vertrauenswürdige Loopback-Origin öffnen und die Navigation dafür gezielt zulassen. Das aktuelle Preload-Modul und die Menüaktionen bleiben lokal. Keine CORS-Freigabe für null oder file://, keine dauerhaften Tokens im Renderer. Bestehende Cookie-, Host- und CSRF-Prüfungen beibehalten.

## Vorgeschlagene Lese-API

| Methode und Pfad | Antwort | Zweck |
| --- | --- | --- |
| GET /console/timeline?lane=data&limit=100 | ConsolePage | Pro Spur separat, standardmäßig über alle aufbewahrten Sitzungen |
| GET /console/timeline/{id} | ConsoleDetail | Klick auf ein Symbol, nur freigegebene Felder und Verweise |
| GET /console/diagnostics?since=2026-12-12T00:00:00Z | ConsoleDiagnostics | Systemzustand jetzt und Fehlerzahlen seit dem angegebenen Zeitpunkt, ohne since letzte 24 h |
| GET /artifacts/{id} | image/png | Bestehende Route weiterverwenden, 410 bei abgelaufenem Bild |
| GET /events | SSE | Bestehenden Stream um console.changed mit ConsoleChange ergänzen |

**Parameter.** Genau eine Spur pro Anfrage. Optional session_id, from inklusive, until exklusiv, severity nur für errors. Zeitangaben in UTC ISO 8601. limit standardmäßig 100, zulässig 1 bis 500. Ungültige Filter oder fremder Cursor ergeben 422. Ausschließlich lesende Zugriffe, keine Ausführung oder Freigabe beim Öffnen. Fehlende Sitzungscookies ergeben 401, unbekannte IDs 404. Bestehendes ApiError-Format und Cache-Control no-store verwenden.

**Reihenfolge.** Neueste Seite zuerst, absteigend nach (occurred_at oder ersatzweise recorded_at, id). UI dreht für die Darstellung um. Zeit des tatsächlichen Ereignisses und Zeitpunkt der Speicherung getrennt halten. Undatierte Altdaten kennzeichnen. Stabile, global eindeutige IDs pro Ereignis. next_cursor ist undurchsichtig, an Filter, Snapshot und letzten Sortierschlüssel gebunden. null markiert das Ende. Beim Blättern einen festen oberen Einfügestand verwenden. Bei ungültig gewordenem Snapshot 410 cursor_expired liefern und neu laden lassen.

**Abdeckung.** history_from gibt den frühesten verfügbaren Zeitpunkt an. Leere Listen sind gültig. Bei fehlenden Altbeständen, nicht gespeicherten Kategorien oder Lücken coverage auf partial setzen und limitations konkret füllen. Ein leerer Fehlerspeicher nach einer Migration beweist keinen fehlerfreien Betrieb.

## Datenquellen und Diagnose

| Spur | Aufzunehmende Ereignisse | Detailansicht |
| --- | --- | --- |
| data | Aufbewahrte Rohereignisse, normalisierte Eingaben, Fokuswechsel, Frames, Modellaufrufe und Antworten, Episoden, Workflow-Versionen, Fragen, Vorschläge und Entscheidungen | Typ, Quelle, Fenster, Ziel, zulässige Werte, Herkunft und verknüpfte IDs. Frames einmal pro ID mit eigener Aufnahmezeit |
| actions | Tatsächlich gestartete Aufgaben, versendete Eingaben, Verifikation, Abbruch und Abschluss | Lauf, Schritt, Ziel, Status, Ergebnis, Beginn und Ende. auto_complete ausschließlich bei bestätigtem Erfolg. Keine geplanten oder übersprungenen Schritte als ausgeführt darstellen |
| errors | Recorder-Lücken, Desktop-, Modell-, API-, Speicher-, Executor- und Telemetriefehler | Stabiler Code, Schweregrad, betroffene Komponente, Auswirkung, Wiederholungsversuch, Ergebnis und optionaler Lauf- oder Trace-Verweis |

Alle fachlich gespeicherten Ereignisse inventarisieren. Interne Hilfstabellen, Geheimnisse und redundante Kopien gehören nicht in die Timeline. Agenteneingaben über related_ids mit dem Ausführungsschritt verknüpfen. Fehler nicht mehrfach aus Schritt, Lauf und Trace zählen. Quelle und Fehler-ID bei Weitergabe erhalten.

Backend vergibt warning bei behebbarer Einschränkung, error bei fehlgeschlagener Operation und critical bei blockiertem Betrieb oder gefährdeter Datenintegrität. Schweregrad direkt speichern. Diagnose zählt eindeutige Fehler im Intervall [since, as_of). Status je Komponente aus aktuellen Signalen ableiten. Fehlende Messwerte ergeben unknown. GET /status bleibt für Tokenverbrauch, Modell, Recorder und Telemetrie bestehen. Langfuse ist optional für die Anzeige. Trace-ID genügt, keine Cloud-Schlüssel im Client.

## Speicherung und Live-Abgleich

- Bestehende persistente Quellen zuerst auf Abdeckung prüfen. Fehlende Diagnosen dauerhaft speichern. Gemeinsamen Ereignisindex oder eine gleichwertige Projektion mit Herkunftsschlüssel aufbauen. Backfill idempotent machen, Quelltyp, Quell-ID und Ereignisphase eindeutig halten. Indizes für Spur, Sitzung, Zeit und ID vorsehen. Keine Kopien von Bilddaten anlegen.
- Änderungen und dauerhafte Stream-Ereignisse konsistent schreiben. Retention und Löschungen auch auf Index und Details anwenden. Bei abgelaufenem Bild bleibt der zulässige Metadatensatz sichtbar, solange dessen eigene Aufbewahrung gilt.
- UI öffnet /events zuerst und puffert Änderungen bis zur ersten Seite. snapshot_event_id ist der höchste im selben Lesestand berücksichtigte persistente SSE-Zähler als Dezimalstring. Neuere Änderungen per ID zusammenführen, betroffene Spuren und Diagnosen aktualisieren. Bei remove auch offene Details schließen.
- Last-Event-ID unterstützen. Bei zu altem Cursor oder mehr als 500 verpassten Ereignissen vollständig nachladen oder resync_required senden. Keine still abgeschnittenen Wiederholungen. Stream enthält nur IDs, keine Nutzinhalte.
- Felder pro Typ explizit zulassen. Keine Passwörter, API-Schlüssel, Cookies, Bootstrap-Codes, vollständigen Stacktraces oder ungefilterten Texteingaben in Antworten und Logs. Keine beliebigen Tabellen oder Dateipfade über die API zugänglich machen.

## Abnahme vor dem gemeinsamen Merge

- [ ] Beispiele für alle drei Spuren, Details, leere und unvollständige Historie, Diagnosen und SSE in contracts/examples/ bereitstellen.
- [ ] Zwei Sitzungen, gleiche Zeitstempel und mehr als 500 Einträge testen. Parallel neue Einträge schreiben. Beim Blättern fehlen keine bestehenden IDs und es gibt keine Duplikate.
- [ ] Neustart und wiederholte Migration erhalten IDs. Abgelaufene Bilder, Löschung, ungültige Cursor, fehlende Anmeldung und maskierte Felder prüfen.
- [ ] Fehler jeder Stufe injizieren. Zahlen mit gespeicherten Fehler-IDs abgleichen. Ausfall von Langfuse darf die lokale Historie nicht blockieren.
- [ ] SSE-Unterbrechung, Replay und vollständige Neusynchronisation prüfen. Bei Auswahl eines Symbols entstehen ausschließlich GET-Anfragen.
- [ ] Im Browser MIME-Typen der Assets und Anmeldung prüfen. In Electron separat den Wechsel von Beispielen zu authentifizierten Daten prüfen. Keine simulierten Fehler mit Live-Daten mischen.

## Tastatur und Pause · Änderung zum Bedienvertrag

- Zweimal Tab innerhalb von 350 ms bestätigt ausschließlich einen sichtbaren, aktuellen, vollständigen Vorschlag. Im Desktop-Demo wird ein Lauf simuliert. Vor Live-Freigabe zuerst vollständige Vorschau, neue Nutzerentscheidung, Versionsprüfung, preview_hash und idempotency_key sicherstellen. Tastaturwiederholungen ausschließen. Keine Freigabe im Hintergrund aus veralteten Hinweisen.
- Ctrl+Alt+Space fordert eine neue Auswertung an. Für Live-Betrieb bitte POST /sessions/{id}/suggest als Vorschlag prüfen. Keine Freigabe, keine Umgehung der Pausen- und Melde-Regeln. Linksklick zeigt nur den letzten ausgeblendeten Hinweis erneut.
- Esc fordert bei laufender Aktion POST /runs/{id}/cancel an. Abbruch erst nach Statusbestätigung als abgeschlossen darstellen. Sonst Hinweise und Dialoge schließen.
- POST /sessions/{id}/pause und /resume müssen Aufnahme und Vorschläge gemeinsam anhalten bzw. fortsetzen. Status über GET /status und SSE abgleichen. Keine aufgestauten Vorschläge beim Fortsetzen ungeprüft ausliefern. Tray und Desktop benötigen hierfür noch die authentifizierte Verbindung.
