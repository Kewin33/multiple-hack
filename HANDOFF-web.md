# Übergabe: Copilot-Dashboard (`web/`)

Stand 12.12.2026. Das Dashboard wird parallel von einer zweiten Person gebaut.
Backend, Recorder und Demo-Apps bleiben in der bisherigen Session.

## Ziel

Ein lokales Host-Dashboard für den Workflow Copilot. Man sieht darin, was der
Copilot beobachtet, vermutet und vorschlägt, und gibt konkrete Durchläufe frei.
Fachlicher Rahmen: [docs/README.md](docs/README.md), insbesondere „Wann der
Copilot sich meldet“ und die Abnahme AC-01 bis AC-14. Gestaltung:
[docs/05-corporate-design.md](docs/05-corporate-design.md) (Radix UI Primitives,
dunkle Tokens, Fira Sans/Fira Code).

Das Dashboard ist **nur Bedienoberfläche**. Freigabe, Melde-Gate, Idempotenz und
Zustand liegen im Backend; das Dashboard entscheidet nichts davon selbst.

## Dateigrenzen

| Wer | Darf ändern | Fasst nicht an |
|---|---|---|
| Dashboard-Person | nur `web/` | `copilot/`, `guest/`, `contracts/`, `docs/`, `scripts/`, `tests/` |
| Backend-Session | alles außer `web/` | `web/` |

Änderungen am Vertrag (`contracts/`) oder an den Docs bitte als Vorschlag im PR
bzw. Issue beschreiben; die Backend-Session setzt sie um.

## Vertrag

- **Typen:** [contracts/api-v1.ts](contracts/api-v1.ts). Das ist der Ist-Stand von
  [copilot/api/server.py](copilot/api/server.py) (HTTP unter `/api/v1` und SSE unter
  `/api/v1/events`). Die Typen können nach `web/` kopiert oder per Pfad importiert werden.
- **Beispieldaten:** [contracts/examples/](contracts/examples/README.md), eine
  Datei pro Endpunkt, inklusive Vorschlag mit Melde-Zustand `held`/`notified`,
  fehlendem Wert, Lauf mit Schritten und SSE-Mitschnitt.
- **Stabilität:** Felder werden nur ergänzt, nicht umbenannt oder entfernt, solange
  v1 gilt. Breaking Changes kündigt die Backend-Session vorher an.
- **Zugang:** Die CLI druckt einen Bootstrap-Link `/api/v1/auth?code=…`. Er setzt
  `copilot_session` (HttpOnly) und `copilot_csrf`. Jeder POST braucht den Header
  `X-CSRF-Token` mit dem Wert aus `copilot_csrf` und dieselbe Origin.
  `web/src/api.ts` macht das bereits.

## Vorhandener Ausgangspunkt in `web/`

Angelegt, aber nicht fertig: Vite + React 19 + TypeScript, Radix-Pakete
(`dialog`, `tabs`, `tooltip`, `radio-group`), `src/api.ts` (fetch mit CSRF),
`src/styles.css` (Tokens aus dem Corporate Design) und `src/main.tsx`.
**`src/App.tsx` fehlt noch**, deshalb baut das Projekt im aktuellen Zustand nicht.
Alles darf umgebaut werden.

## Starten

```powershell
cd web
npm install
npm run dev
```

Vite proxied `/api` auf `http://127.0.0.1:8790` (siehe `vite.config.ts`).

**Mock-Modus (ohne Backend):** einen kleinen Mock-Layer in `web/` bauen, der die
Dateien aus `contracts/examples/` ausliefert. Beispiele: eine Vite-Middleware oder
`VITE_MOCK=1` mit statischen Imports. Mock-Daten im UI sichtbar als Beispieldaten
kennzeichnen (docs/07, M2).

**Mit echtem Backend** (Docker, Cua Spaces und `GEMINI_API_KEY` nötig):

```powershell
uv run python -m copilot
```

Der Befehl öffnet den Viewer und den Dashboard-Link. Gebaute Dateien aus
`web/dist/` liefert das Backend unter `http://127.0.0.1:8790/` selbst aus.

## Was das Dashboard können muss (aus docs/05 und M2)

1. **Statusleiste:** Container/Display, Viewer, Recorder, Gemini, aktiver Lauf,
   Budget/Speicher (`GET /status`). „Desktop getrennt“ und „Gemini getrennt“ sind
   verschiedene Zustände.
2. **Live:** Timeline der Aktionen mit Zeit, Fenster und Herkunft Mensch/Agent/System
   (`/sessions/{id}/events` plus SSE). Auto-Follow abschaltbar, Frames als Vorschau
   (`/artifacts/{id}`), „Bild gesendet“ und „Modellantwort erhalten“ getrennt.
3. **Workflows:** Absicht mit Herkunft (`inferred`/`confirmed`), Version, Schritte,
   Parameter, bestätigte Regeln, Belege (Episoden). Drei Confidence-Anzeigen als
   niedrig/mittel/hoch mit Begründung, keine Prozentwerte.
4. **Rückfragen:** Frage mit Optionen plus Freitext, keine vorausgewählte Antwort
   (`POST /questions/{id}/answer` mit `expected_revision`). Danach die neue Version zeigen.
5. **Vorschläge:** Banner nur bei `notification = "notified"`. Zurückgehaltene
   Vorschläge gedämpft mit Grund anzeigen (`held_reason`, z. B. „Zurückgehalten:
   Nutzer tippt“). Vorschau als Radix-Dialog: was passiert, Quelle/Ziel/Datensatz,
   Felder (fehlende Werte deutlich), Regel und Belege. Buttons: **Diesen Durchlauf
   ausführen**, **Korrigieren**, **Später**, **Ablehnen**. Freigabe schickt
   `expected_revision`, `workflow_version`, `preview_hash` und einen pro Klick erzeugten
   `idempotency_key`. Doppelklickschutz zusätzlich zur Backend-Idempotenz. Veraltete
   Vorschau (409/410) sichtbar sperren. Enter darf nicht versehentlich freigeben.
6. **Ausführungen:** Schrittstatus live, Button **Stoppen** (`/runs/{id}/cancel`),
   Ergebnis geprüft erfolgreich / fehlgeschlagen / pausiert / unbestätigt.
7. **Demos:** Szenario A/B öffnen, Demo-Daten zurücksetzen, Gedächtnis zurücksetzen
   (getrennte, klar benannte Aktionen; `POST /demo/...`).

**„Korrigieren“** hat im Backend noch keinen Endpunkt (`POST /workflows/{id}/versions`
ist geplant, aber nicht gebaut). Bis dahin den Button deaktivieren und mit Tooltip
erklären.

## Abnahme für `web/` (aus M2, docs/07)

- Die Vorschau zeigt Datensatz, erwartete Änderungen und Belege.
- Das Öffnen eines Hinweises führt keine Aktion aus.
- Demo-Reset und Gedächtnis-Reset sind getrennt.
- Tastaturbedienung mit sichtbarem Fokus, 100 % und 200 % Zoom, Kontraste nach docs/05.
- Leere, Lade-, Offline- und Fehlerzustände sind gestaltet.
- Im Mock-Modus sind alle Ansichten mit den Beispieldaten bedienbar.
