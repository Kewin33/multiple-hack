# Make It Hackathon

**Marble’s computer-use track, Munich**

![Task Autocomplete for knowledge work](media/task-autocomplete.gif)

Computer-use models are getting better at working in the same software we use every day. At Marble, we think that will fundamentally change what it feels like to do knowledge work. A great coworker notices when there’s something they can take off your plate. You don’t have to stop, open a chat, and explain the job from scratch. What would it take for an agent to earn that same trust?

**Your challenge:** Build your own computer-use agent and explore what it feels like to work alongside it. It should live where people already work: on the desktop or in the browser. Use the sample traces as inspiration and design an experience that fits into someone’s day. The same nudge can be helpful before a task and distracting halfway through it. Show us how your agent knows when to help and when to stay quiet.

## What we use at Marble

At Marble, we build our desktop app with [Electron](https://www.electronjs.org/docs/latest) and use [Cua](https://cua.ai/docs) to let an agent work in the apps people already have open. The hackathon brief is more open: choose the interface that fits the person and the task. That might be a shortcut inside a browser tab, a voice cue while someone’s hands are busy, or something we haven’t thought of.

**Two examples to get you going:**
- **On the desktop:** [Our Cua + OpenAI Agents SDK starter](starter/openai_first_run.py) gives an agent three tools: see the screen, click, and ask the person for input. [Try the CLI](#try-the-cli) on a disposable desktop with fictional data.
- **In the browser:** [OpenAI’s computer-use example](https://github.com/openai/openai-agents-python/blob/main/examples/tools/computer_use.py) shows how to connect an agent to a browser using Playwright. Borrow the parts that help; the interface you build is up to you.

## Try the CLI

Two ways to run it. Install [uv](https://docs.astral.sh/uv/) first, then:

```sh
git clone https://github.com/marble-company/make-it-hackathon.git
cd make-it-hackathon
```

**1. The invoice desk in your browser** (needs Chrome):

```sh
uv run starter/first_run.py
```

It opens [the desk](app/index.html), reads a reply, and pauses before making a change. Press Enter to close. What happens next is yours to design.

**2. An agent on a disposable desktop** ([Cua + OpenAI Agents SDK starter](starter/openai_first_run.py)). You play the employee: the agent checks a synthetic purchase request on screen and asks you which queue to use and why.

1. Start Docker and pull the desktop image (**4.7 GB**, do it before the event):

   ```sh
   docker pull ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01
   ```

2. To watch the desktop live, install [Cua Spaces](https://cua.ai/download) once (no sign-in needed):

   ```sh
   curl -fsSL https://cua.ai/install.sh | sh -s -- --only spaces --no-onboarding
   ```

3. Unter Windows vor den folgenden `uv run`-Befehlen in PowerShell
   `$env:PYTHONIOENCODING='utf-8'` setzen, damit die Ausgabe des Beleg-Pfeils
   (`→`) nicht an der Konsolenkodierung scheitert.
   Projektkonfiguration: Falls noch keine `.env` existiert, kopiere `.env.example`
   nach `.env` (PowerShell: `Copy-Item .env.example .env`; Bash: `cp .env.example .env`).
   Trage deinen OpenAI-Key nur lokal in `.env` ein. Die Datei ist git-ignoriert.
   Für Replay und manuellen Desktop bleibt `OPENAI_API_KEY` leer.

   ```sh
   uv run --env-file .env starter/openai_first_run.py --live --watch
   ```

4. A browser tab opens with the desktop (watch-only). Once you see the purchase desk, press **Enter** in the terminal.
5. Answer the agent's question in the terminal, with a reason, or press Enter to stop. Watch it click in the tab. It prints the receipt, for example `P-104 → Budget review`, and keeps the desktop open until you press **Enter** again.

Skip `--watch` (and step 2) to run without a viewer: the desktop then has no network at all. With `--watch` it gets a port on your machine only (127.0.0.1). Live mode sends the practice desktop’s screenshots and your answers to OpenAI, so use only fictional information.

### Manueller Linux-Desktop (ohne API-Key)

Docker und Cua Spaces wie oben installieren; unter Windows den
[Windows-Installer](https://cua.ai/download) verwenden. Der Starter sucht `cua`
zuerst im PATH, dann unter `%LOCALAPPDATA%\Programs\cua\bin\cua.exe`.

```sh
uv run --env-file .env starter/openai_first_run.py --desktop
```

Der Browser zeigt einen bedienbaren Linux-Desktop mit normalem Chromium
(kein Kiosk). Maus und Tastatur funktionieren im Viewer; Dateiübertragung ist
deaktiviert. Es laufen **weder Agent noch Replay**. Enter im Terminal beendet
die Sitzung und entfernt den temporären Container; Änderungen darin gehen verloren.
`--desktop` aktiviert den Viewer automatisch und ist nicht mit `--live` kombinierbar.
Die KI-Demo bleibt mit `--live --watch` absichtlich im Kiosk und nur zuschaubar:
Ihre Klickschutzregeln setzen feste Bildschirmkoordinaten voraus.

Keyloses Replay ohne Viewer:

```sh
uv run --env-file .env starter/openai_first_run.py
```

Vorhandene Shell-Variablen haben Vorrang vor `.env`. Bei einem veralteten Key
die Variable nur in der aktuellen Shell entfernen:
PowerShell `Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue`,
Bash `unset OPENAI_API_KEY`; danach erneut starten.
Nur synthetische Daten verwenden, insbesondere im Live-Modus.

### Workflow Copilot nativ unter Linux (X11)

Der Copilot läuft unter Linux standardmäßig nativ auf dem eigenen X11-Desktop,
ohne Docker. Details zu den Betriebsarten: [docs/01-architektur.md](docs/01-architektur.md#betriebsarten-docker-und-nativ).

Voraussetzungen:

- X11-Sitzung (kein Wayland), `DISPLAY` gesetzt (`echo $XDG_SESSION_TYPE` → `x11`)
- [uv](https://docs.astral.sh/uv/) und Python ≥ 3.10
- Systempakete: `xdotool` (Pflicht, sonst bricht der Start ab), `tesseract-ocr` (Bildschirmgedächtnis), ImageMagick
  (`import` für Screenshots), `x11-utils` (`xdpyinfo`), `libxi6`

  ```sh
  sudo apt install -y xdotool imagemagick x11-utils libxi6 tesseract-ocr tesseract-ocr-eng python3-gi gir1.2-atspi-2.0 gir1.2-gtk-3.0 at-spi2-core
  ```

- Chromium oder Google Chrome (gesucht in dieser Reihenfolge: `chromium`,
  `chromium-browser`, `google-chrome`)
- Optional: `cua` CLI für den Accessibility-Baum; ohne `cua` fehlen nur Feld- und Knopfnamen
- `.env` im Projektwurzelverzeichnis mit `OPENAI_API_KEY` oder
  `GEMINI_API_KEY` plus `COPILOT_MODEL_PROVIDER=gemini`
- Dashboard: das Backend liefert `web/dist/` aus; fehlt der Ordner, vorher
  `cd web && npm install && npm run build` (Node.js ≥ 20)

Starten (Backend **und** Electron-Oberfläche mit Punkt, Tray-Symbol, Spotlight und Konsole):

```sh
scripts/start-native.sh
```

Der Copilot besteht aus zwei Prozessen. `python -m copilot` startet nur das
Backend; Punkt unten rechts, Tray-Symbol, Spotlight und die „Marble Console“
kommen aus der Electron-Shell `web/desktop.cjs`, die mit der Anmelde-URL des
Backends (`MARBLE_AUTH_URL`) gestartet werden muss. Das Skript erledigt beides,
lädt bei Bedarf das lokale MiniLM-Modell und nutzt das Electron-Binary aus
`web/node_modules` direkt, Node.js ist dafür nicht nötig. Beenden über „Quit“
im Tray-Menü oder Strg+C; dann stoppt auch das Backend. Logs: `out/backend.log`,
`out/electron.log`.

Manuell (zwei Terminals):

```sh
COPILOT_DESKTOP=native uv run python -m copilot --no-open --background
# die ausgegebene URL http://127.0.0.1:8790/api/v1/auth?code=... einsetzen:
MARBLE_AUTH_URL='<auth-URL>' web/node_modules/electron/dist/electron web/desktop.cjs
```

Dashboard: <http://127.0.0.1:8790/>. Der Demo-Server läuft auf `127.0.0.1:8080`
(bei belegtem Port ein freier Loopback-Port). Optionen von `python -m copilot`:
`--no-open`, `--scenario a|b`, `--background` (Stopp über die Datei `out/STOP`).

#### Bildschirmgedächtnis und Autocomplete: Ablauf und Wartezeiten

1. Nach jeder Eingabe (Klick, Taste, Scrollen, Fokuswechsel) wartet der Recorder
   0,7 s und nimmt einen Screenshot auf. Ohne Eingabe entsteht kein neuer Screenshot.
2. Der Indexer nimmt immer den neuesten noch nicht indexierten Screenshot, liest
   den Text per Tesseract-OCR (auf der Referenzmaschine ca. 2–4 s pro Bild) und
   speichert jede Zeile mit MiniLM-Vektor in `out/copilot.sqlite` (Tabelle
   `screen_vectors`, höchstens 5000 Zeilen je Display).
3. Ab dann ist der Text im gesamten Display verfügbar: in LibreOffice, anderen
   Browser-Tabs und weiteren AT-SPI-Textfeldern. Nach mindestens drei Zeichen und
   1,5 s Tipp-Pause erscheint eine graue Ergänzung. Tab zweimal übernimmt, Esc verwirft.

Faustregel: **ca. 3–6 s nach der letzten Eingabe auf der Seite** ist ihr sichtbarer
Text abfragbar. Hinweise:

- Indexiert wird nur sichtbarer Text. Nach dem Laden einer Seite einmal klicken
  oder scrollen, damit der fertig gerenderte Zustand aufgenommen wird; für
  längere Seiten weiterscrollen.
- Vorschläge setzen voraus, dass das Getippte wörtlich in einer gespeicherten
  Zeile vorkommt (oder dass eine Zeile der Form „Label: Wert“ zur Eingabe passt).
- Zeilen mit Passwörtern, Tokens, langen Kennungen, langen Ziffernfolgen oder
  URLs mit Parametern werden verworfen. Pausierte Aufnahme oder laufender
  Executor stoppen Indexierung und Vorschläge.
- LibreOffice Writer funktioniert über AT-SPI (Paket `libreoffice-gtk3`).
- Textfelder in Chrome oder Chromium liefern AT-SPI nur mit Barrierefreiheit:
  Chrome mit `--force-renderer-accessibility` starten oder unter
  `chrome://accessibility` „Native accessibility API support“ und „Web
  accessibility“ aktivieren. Für das reine Lesen einer Seite (OCR) ist das nicht nötig.
- In der Marble Console unter **Memory** stehen die gespeicherten Zeilen (mit Suche) und die letzten Screenshots mit Status „Indexed“/„Waiting“ samt Vorschau. API: `/api/v1/memory?q=…`, Kurzstatus unter `/api/v1/status` (Feld `semantic`).

#### Entwicklungs- und Referenzsystem

Entwickelt und getestet auf (nur zur Orientierung, keine Mindestanforderung):

| | |
|---|---|
| Betriebssystem | Ubuntu 24.04.5 LTS, Kernel 6.8.0, XFCE auf X11 |
| Umgebung | KVM-VM, Zugriff per xrdp (Remote-Desktop) |
| CPU | 4 vCPUs, Intel Xeon (Skylake) |
| RAM | 7,7 GiB |
| Speicher | 232 GB virtuelle Disk (ca. 24 GB belegt) |
| Bildschirm | 1512 × 950 Pixel |
| Software | Python 3.12.3, uv 0.13, Electron 39.8, Google Chrome 159, Tesseract 5.3.4, LibreOffice 24.2 |

Bei 4 vCPUs und weniger als 8 GB RAM laufen OCR, Electron und Chrome spürbar
parallel; die OCR-Zeiten oben stammen von diesem System unter Last.

**Datenschutz:** Nativ zeichnet der Copilot echte Maus- und Tastatureingaben sowie
Screenshots des eigenen Bildschirms auf und sendet Screenshots an das konfigurierte
Modell (OpenAI oder Gemini). Die Aufnahme läuft nur, solange der Prozess läuft, und
ist im Dashboard pausier- und stoppbar. Vorher private Fenster schließen und nur
synthetische Daten verwenden. Für einen abgeschotteten Wegwerf-Desktop stattdessen
`COPILOT_DESKTOP=docker` nutzen (der Nutzer muss dazu in der Gruppe `docker` sein).

## One example to get started: invoice follow-up

Two overdue invoices, two recorded decisions. For one, the employee drafts a reminder; for the other, she schedules a follow-up. If that sounds worth exploring, here’s a starting point. **You’re just as welcome to bring a different workflow.**

- Open [the invoice desk](app/index.html) locally in your browser. It works offline and never sends an email.
- Compare [the recordings and click traces](data/invoice-follow-up/) with [the workflow map](data/invoice-follow-up/workflow.json). Can you spot where the next click stops being obvious?
- With Chrome and uv installed, run `uv run starter/first_run.py`. It opens the desk, reads a reply, and pauses before making a change. What happens next is yours to design.

## Public datasets

| Dataset | Surface | What you'll find |
|---|---|---|
| [WONDERBREAD](https://huggingface.co/datasets/tkukurin/wonderbread) | SOP + browser use | Human demos with a written SOP, clicks, typing, screenshots and video |
| [GUIOpsBench](https://arxiv.org/abs/2611.38462) | SOP + browser use | Cloud-console SOPs paired with step-by-step screen runs |
| [SOP-Bench](https://huggingface.co/datasets/amazon/sop-bench) | SOP | Industrial SOP documents with tasks and expected outputs |
| [PSAI](https://huggingface.co/datasets/anaisleila/computer-use-data-psai) | Browser use + computer use | Human screen recordings with mouse and keyboard events |
| [A11y-CUA](https://huggingface.co/datasets/berkeley-hci/A11y-CUA) | Computer use + browser use | The same tasks done by people and by agents, with mouse and keyboard events |
