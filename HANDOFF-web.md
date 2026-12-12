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

```sh
cd web
npm install
npm run dev
```

Vite proxied `/api` auf `http://127.0.0.1:8790` (siehe `vite.config.ts`).

**Mock-Modus (ohne Backend):** einen kleinen Mock-Layer in `web/` bauen, der die
Dateien aus `contracts/examples/` ausliefert. Beispiele: eine Vite-Middleware oder
`VITE_MOCK=1` mit statischen Imports. Mock-Daten im UI sichtbar als Beispieldaten
kennzeichnen (docs/07, M2).

### Arbeitsumgebung: nativ auf Linux, ohne Docker

Das Dashboard wird **nativ auf Linux** entwickelt. Für `web/` braucht es nur
Node.js (≥ 20) und npm, **kein Docker** und keinen Cua-Container. Ohne Backend
läuft alles im **Mock-Modus** gegen `contracts/examples/`.

**Echtes Backend nativ** (`COPILOT_DESKTOP=native`, siehe
[docs/01-architektur.md](docs/01-architektur.md#betriebsarten-docker-und-nativ)):
Implementiert auf `feat/backend-mvp` (`copilot/desktop/native.py`). Getestet ist sie
bisher nur in einem Linux-X11-Container, noch nicht auf einem echten Linux-Rechner.
Rückmeldungen dazu bitte an die Backend-Session.

Voraussetzungen auf dem Linux-Rechner:

- X11-Sitzung (kein Wayland), `DISPLAY` gesetzt
- Python 3 mit `uv`; Systempakete `xdotool`, `x11-utils` (`xdpyinfo`), ImageMagick (`import`), `libxi6`, Chromium
- `cua` CLI mit einem Ziel auf diesem Rechner (für den Accessibility-Baum); ohne
  `cua` läuft die Aufnahme weiter, nur Feld- und Knopfnamen fehlen
- In der Root-`.env`: `OPENAI_API_KEY` (Standardmodell `gpt-6.2-astra`) oder
  `GEMINI_API_KEY` mit `COPILOT_MODEL_PROVIDER=gemini`

```sh
uv sync
COPILOT_DESKTOP=native uv run python -m copilot
```

Nativ startet der Demo-Server lokal auf `127.0.0.1:8080`, und die Demo-Fenster
öffnen sich auf dem eigenen Bildschirm. Ein Viewer entfällt. Physische Maus und
Tastatur zählen als Mensch, XTEST-Eingaben des Executors als Agent, andere XTEST-
Eingaben als `unknown`. Die Aufnahme läuft nur, solange die CLI läuft, und ist
über Pause/Stopp jederzeit anzuhalten (AC-13). Nur synthetische Daten verwenden.

Die Docker-Variante (`uv run python -m copilot`, mit Docker und Cua Spaces) bleibt
für Windows-Hosts und die Demo. In beiden Fällen liefert das Backend gebaute
Dateien aus `web/dist/` unter `http://127.0.0.1:8790/` selbst aus.

## Git-Ablauf (so entstehen keine Merge-Konflikte)

Beide Branches starten vom selben Commit. Git meldet nur dann einen Konflikt, wenn
beide Seiten dieselbe Datei ändern. Deshalb gilt:

1. **Branch:** Die Dashboard-Person arbeitet auf `feat/dashboard`, die Backend-Session
   auf `feat/backend-mvp`. Jede Seite pusht nur auf ihren eigenen Branch, kein Force-Push.
2. **Nur `web/` ändern.** Auch keine Root-Dateien: `.gitignore`, `README.md`,
   `AGENTS.md`, `pyproject.toml`, `uv.lock`, `HANDOFF-web.md` bleiben unberührt.
   Eigene Ignore-Regeln gehören in `web/.gitignore`. `node_modules/` und `web/dist/`
   sind bereits ignoriert; `web/dist/` nicht committen.
3. **Keine Operationen über das ganze Repo:** kein Formatter oder Linter über alle
   Dateien, keine neue `.gitattributes`, keine Zeilenend-Umstellung, kein Verschieben
   oder Umbenennen außerhalb von `web/`.
4. **Vertrag:** `contracts/` gehört der Backend-Session. Typen nach `web/` kopieren
   oder importieren, aber nicht in `contracts/` ändern. Wünsche als Issue oder im
   PR-Text beschreiben. Der Vertrag wird in v1 nur ergänzt, nicht umbenannt;
   Änderungen werden angekündigt.
5. **Neuen Vertragsstand holen:** `git fetch` und dann `git merge origin/feat/backend-mvp`
   (oder `origin/main`) in `feat/dashboard`. Das ist konfliktfrei, solange Regel 2 gilt.
6. **Integration:** Beide Seiten öffnen je einen PR nach `main`. Die Reihenfolge ist egal.
   Die Backend-Session ändert umgekehrt nichts in `web/`, auch nicht `vite.config.ts`
   oder `package.json`; einen geänderten Backend-Port meldet sie stattdessen.
7. **Falls doch ein Konflikt auftaucht:** nicht selbst in fremden Dateien auflösen,
   sondern melden. Er bedeutet, dass eine Seite die Grenze verlassen hat.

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
