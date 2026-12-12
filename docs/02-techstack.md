# Techstack und Betrieb

**Desktop-Plattform: Linux-X11 in Docker (Windows-/macOS-Hosts, Demo) oder nativ.**
Betriebsarten: [Architektur](01-architektur.md#betriebsarten-docker-und-nativ).
Der vorhandene [Cua-Starter](../starter/openai_first_run.py) ist die Grundlage.
Weitere Komponenten sind Zielplanung; siehe [Architektur](01-architektur.md).

| Ebene | Auswahl | Status / Zweck |
|---|---|---|
| Desktop-Laufzeit | Docker mit gepinntem `ghcr.io/trycua/linux` **oder** native Linux-X11-Sitzung | Docker für Windows-/macOS-Hosts und Demo; nativ ohne Container |
| Native Voraussetzungen | X11-Sitzung (kein Wayland), Python 3, libX11/libXi, `xdotool` | nur für die native Betriebsart |
| Host-Voraussetzungen | Docker Engine/Desktop, Python, Cua Spaces | Vorhandenen Starterpfad verwenden; Host-OS ist nicht die Aufnahmeplattform |
| Desktop/Viewer | Cua im Gast, interaktiver Cua-Viewer am Host | Mensch und Agent arbeiten auf demselben Linux-Desktop |
| Backend | Python, asynchrone I/O auf dem Host | CLI, Modellverbindungen, API, Freigaben, Speicher |
| Modell | OpenAI Responses API (`gpt-6.2-astra`, Standard) oder Gemini Standard-API (`gemini-3.8-flash`), jeweils mit Function Calling | Implementiert, umschaltbar über `COPILOT_MODEL_PROVIDER`; kein Live/Audio. Gemessen: OpenAI 2–9 s, Gemini 30–55 s pro Analyse |
| Desktop-Steuerung | Cua-Adapter über den vorhandenen Host→Gast-Pfad | Screenshots/Klicks bereits im Starter; weitere Operationen am gepinnten Image prüfen |
| Tool-Grenze | Optional FastMCP über stdio am Host | Kann die logischen Rework-Tools kapseln; keine Windows-Toolimplementierung übernehmen |
| Bildverarbeitung | Cua-Screenshots, Pillow zur Filterung | Keine Bildschirmaufnahme des Hosts |
| Ereignisaufnahme | Linux-Gast-Recorder plus Viewer-Eingangszuordnung | Fehlende Integration; Live-Ereignisquelle am gepinnten Image validieren |
| Fensterkontext | X11-Umgebung; vorhandenes `xdotool` als Ausgangspunkt | Starter nutzt es bereits für aktiven Fenstertitel; Recorder gesondert bauen |
| HTTP-Backend | FastAPI | Vorschlag für REST, Streaming und lokale Web-App |
| Frontend | React, TypeScript, Vite | Vorschlag für Komponenten und Frontend-Build |
| UI | Radix UI Primitives, CSS-Tokens | Radix bestätigt; eigene Gestaltung |
| Demo-Apps | Chromium und eigener Demo-Webserver im Gast | Beide Browser-Demos innerhalb des Linux-Desktops |
| Gedächtnis | SQLite plus Belegdateien auf dem Host | Überlebt das Entfernen/Neuanlegen des Desktop-Containers |
| Demo-Persistenz | begrenzter Bind-Mount `out/demo/` | Gast-Webserver besitzt die Demo-Datenbank |
| Observability | Langfuse Cloud (SDK 5.x) | Implementiert; ein Trace pro Modellaufruf mit Sitzungs-ID |
| Modellwechsel | nur per Konfiguration | Kein automatischer Fallback zwischen Anbietern; vorübergehende Überlast wird mit Backoff wiederholt |

## Abhängigkeiten und vorhandene Grundlage

Der Starter pinnt das Linux-Image auf:

`ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01`

Es startet dort ein X11-Display, Cua und Chromium. Der Host startet den Container,
ruft Gastoperationen auf und öffnet den Viewer. Das geplante abgeleitete Image
ergänzt Recorder, Demo-Webserver und bei Bedarf einen nativen Linux-Texteditor.
Welche Recorder-Schnittstelle das gepinnte Image tatsächlich anbietet, muss ein
früher Spike nachweisen; aktuelle Cua-Dokumentation ersetzt diesen Test nicht.

**Keine Zielabhängigkeiten:** `pywin32`, Win32-Hooks, Windows-Fenster-Handles und
Windows-Benachrichtigungsbibliotheken. Auch Host-`pynput` ist nicht der Recorder.
`Rework/requirements.txt` beschreibt den alten Windows-Prototyp und darf nicht
unverändert als Linux-Abhängigkeitsliste übernommen werden.

`openai-agents` wird im bestehenden Starter für dessen OpenAI-Demo verwendet.
Für die neue Gemini-/Cua-Orchestrierung ist es nicht zwingend; nur behalten, falls
bewusst dessen MCP-Transport wiederverwendet wird. Cua-Steuerung allein erfordert
keinen OpenAI-Modellaufruf. Neue Host-/Gastabhängigkeiten getrennt sperren.
Node-Buildwerkzeuge gehören zur Frontend-Entwicklung, nicht zwingend in den
fertigen Desktop-Gast; gebaute Demo-Assets werden dort ausgeliefert.

## Laufzeit, Netzwerk und Persistenz

1. CLI am Host lädt ausdrücklich die Root-`.env`, öffnet Host-Gedächtnis und startet
   den eigenen Linux-Desktop-Container.
2. Readiness für Display, Cua, Recorder und Demo-Server prüfen.
3. Interaktiven Viewer öffnen; für Demonstrationen kein Watch-only-Modus und
   kein Kiosk mit festen Koordinaten.
4. Dashboard am Host-Loopback bereitstellen. Gast-Webserver nur im Gast erreichbar;
   dessen Chromium arbeitet gegen Gast-Loopback.
5. Cua-Viewer-Zugang nach Startermuster mit sitzungsbezogenem Token und ausschließlich
   an Host-Loopback veröffentlichtem Port betreiben. Der Starter verwendet intern
   Port 3211; den tatsächlich zugewiesenen Host-Port ermitteln, nicht fest annehmen.
6. Screenshots/Ereignisse zum Host übertragen; Gemini/Langfuse vom Host ansprechen.
   Modellschlüssel weder ins Image backen noch an den Gast weiterreichen.
7. Agent stoppen, Streams schließen und Daten flushen, bevor der eigene Container
   beendet wird. Host-Gedächtnis und gemountete Demo-Daten bleiben erhalten.

Docker- und Host-Loopback sind unterschiedliche Netze. Es wird kein
hostabhängiger `host.docker.internal`-Pfad für die Demo vorausgesetzt.
Das temporäre Container-Dateisystem ist kein dauerhafter Speicher.
Gast benötigt weder Docker-Socket noch Zugriff auf das Copilot-Gedächtnis.

## Gemini: Analysefenster statt Live-Session

**Entscheidung 12.12.2026:** Kein Gemini Live. Der Rework-Prototyp brauchte dafür
die Antwortmodalität `AUDIO`, die wir nie abspielen. Stattdessen einzelne,
zustandslose Aufrufe der Standard-API (`client.aio.models.generate_content`)
mit den Meldewerkzeugen aus der [API](03-api-schnittstellen.md#gemini--backend)
als Function Calls.

- **Analysefenster:** Das Backend bündelt neue Ereignisse und geänderte Frames
  und ruft Gemini auf, wenn ein Grenzkandidat auftritt (z. B. Speichern,
  Rückkehr zur Queue, Appwechsel), spätestens nach einer festen Zeit oder
  Ereignismenge. Bei Leerlauf ohne neue Ereignisse keine Aufrufe.
- **Kontext pro Aufruf:** aktuelles Fenster, passende Workflow-Versionen und
  ausgewählte Belege, frühere Fenster als strukturierte Zusammenfassung
  (Episoden/Schritte mit Beleg-IDs). Das Modell hat kein Gedächtnis zwischen
  Aufrufen; Reconnect- und Session-Resumption-Probleme entfallen.
- **Bilder:** Bereits analysierte, unveränderte Frames nicht erneut senden.
  Wird ein früherer Frame als Beleg gebraucht, wird er gezielt mitgeschickt.
- **Fehler:** Timeout oder Fehler markieren das Fenster als nicht analysiert;
  erneuter Versuch mit demselben Fenster, keine alten Aktionen.
- Jeder Aufruf ist ein abgeschlossener Langfuse-Trace mit Ein-/Ausgabe und Nutzung.
- „Bild gesendet“ ist kein Beweis, dass das Modell es ausgewertet hat.

Modell-ID und Fenstergrößen konfigurierbar; Startwerte bei Umsetzung messen.

## SQLite und Webinterface

Ein zentraler Schreibpfad hält SQLite-Schreibkonkurrenz gering. WAL ist ein
Vorschlag für paralleles Lesen; die Datenbank bleibt lokal, nicht als gemeinsam
beschriebene Netzwerkdatei. Bilder separat speichern, Referenzen in SQLite.
Die Copilot-Datenbank wird ausschließlich vom Host-Backend geöffnet.
Die getrennte Demo-Datenbank unter `out/demo/` wird ausschließlich vom
Gast-Demo-Webserver geöffnet. Host-Prüfer lesen Ergebnisse über den Testpfad
oder einen konsistenten Export, nicht durch konkurrierendes Öffnen derselben
SQLite-Datei über Host-/Gast-Dateisystemgrenzen.

FastAPI bedient lokale Befehle und Abfragen; SSE transportiert Statusänderungen.
React/Radix bilden das Webinterface. Radix liefert Interaktionsbausteine,
keine fachliche Freigabelogik und kein fertiges Corporate Design.

## Langfuse Cloud

Jeder Gemini-Aufruf ist ein einzelner Request und lässt sich direkt als
Generation instrumentieren; Analysefenster werden über die Sitzungs-ID verbunden.

| Anwendung | Telemetrie |
|---|---|
| Beobachtungssitzung | gemeinsame Session-ID über mehrere begrenzte Traces |
| Analysefenster / Vorschlag | Trace mit Ereignis-, Workflow- und Promptversion |
| Modellinteraktion | öffentliche Eingabe/Ausgabe, Modell, Laufzeit, tatsächliche Nutzung |
| Freigegebener Lauf | Trace mit Proposal-, Approval- und Run-ID |
| Aktion / Verifikation | untergeordnete Beobachtung mit Ergebnis und Dauer |

Ausgewählte Bildschirm-/Eingabeinhalte sind erlaubt, Zugangsschlüssel niemals.
Keine redundante vollständige Desktop-Aufzeichnung in Langfuse.
Cloud-Retention separat konfigurieren: lokales Löschen löscht keine Cloud-Traces.
Langfuse ist keine Autorität für Workflow-Versionen oder Freigaben.

Export asynchron und begrenzt; Ausfall als Telemetriefehler anzeigen, ohne die
Freigabegrenze zu verändern. Fehlende Provider-Nutzung als unbekannt kennzeichnen,
nicht als null Euro. Schätzungen von gemessenen Kosten trennen.

## Konfiguration und Zugangsdaten

Die Root-`.env` bleibt die lokale Quelle (wie beim Starter). Keine echten Schlüssel in Docs,
Frontend, Beispielen, Git oder Logs.
`Rework/.env` des Windows-Prototyps wird vom neuen Startpfad nicht gelesen.

| Einstellung | Zweck |
|---|---|
| `GEMINI_API_KEY` | bestehender Name aus `Rework/config.py` |
| `GEMINI_MODEL` | Vorschlag; ersetzt `GEMINI_LIVE_MODEL` des Prototyps (Standard-API-Modell, kein Live-Modell) |
| `LANGFUSE_PUBLIC_KEY` | API-Public-Key aus dem Langfuse-Projekt, nicht nur Projekt-ID |
| `LANGFUSE_SECRET_KEY` | API-Secret-Key desselben Projekts |
| `LANGFUSE_BASE_URL` | passende Cloud-Region, hier vorgesehen `https://cloud.langfuse.com` |
| `OPENAI_API_KEY` | Standard-Beobachtermodell. Die `.env` hat Vorrang vor einer globalen Shell-Variable (z. B. `ollama`); Endpunkt fest `api.openai.com` |
| `OPENAI_MODEL`, `OPENAI_REASONING_EFFORT` | Standard `gpt-6.2-astra`, `low` |
| `COPILOT_MODEL_PROVIDER` | `openai` (Standard, wenn Schlüssel vorhanden) oder `gemini` |
| `COPILOT_DESKTOP` | `auto` (Standard, Linux nativ über X11, sonst Docker), `docker` oder `native` |
| geplante Puffer-/Speicher-/Kostenlimits | konkrete Werte noch offen |
| geplantes Desktop-Image, Display-Auflösung und Datenverzeichnis | reproduzierbare Linux-Gast-Konfiguration |
| Cua-Sessiontoken und zugewiesener Viewer-Port | pro Start erzeugen/ermitteln, nicht als Provider-Key behandeln |

Übermittelte Zugangsdaten sind noch kein Verbindungsnachweis. Langfuse-Schlüsselpaar
vor Integration prüfen. Die Dokumentationsarbeit liest oder testet keine Secrets.
Für die lokalen Browser-Demos werden keine CRM-/Support-/Mail-Schlüssel benötigt.

## Kostensteuerung

Identische Bildbytes nicht erneut senden; Ereignisse bündeln; nur passenden
Gedächtniskontext laden. Keine zweite Modellanalyse je Frame und kein pauschaler
OpenAI-Fallback. Bildanzahl, Nutzung, Speicher und Lücken im Dashboard anzeigen.
Bis Grenzen festgelegt sind, begrenzte Testsitzungen statt unbegrenzter Betrieb.
Bei Budgeterschöpfung Analyse pausieren, Daten lesbar halten und Status anzeigen.

## Dokumentationsquellen

Für die Planung wurden aktuelle Dokumentationen abgefragt; konkrete SDK-Aufrufe
bei Implementierung erneut versionsbezogen prüfen.

- [Gemini Python SDK](https://github.com/googleapis/python-genai)
- [Cua](https://github.com/trycua/cua)
- [Docker: Port-Veröffentlichung](https://docs.docker.com/engine/network/port-publishing/)
- [Docker: Bind-Mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Radix Primitives](https://www.radix-ui.com/primitives)
- [React mit TypeScript](https://react.dev/learn/typescript)
- [Vite](https://vite.dev/guide/)
- [SQLite WAL](https://www.sqlite.org/wal.html)
- [Langfuse Observability](https://langfuse.com/docs/observability)
- [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)

### Semantische Vervollständigung einrichten

Auf Linux x86-64 mit X11 werden Tesseract, englische Sprachdaten, xdotool,
AT-SPI und GTK 3 für den System-Python benötigt. Unter Ubuntu beispielsweise
python3-gi, gir1.2-atspi-2.0, gir1.2-gtk-3.0, at-spi2-core, xdotool,
tesseract-ocr und tesseract-ocr-eng installieren. SQLite muss ladbare
Erweiterungen unterstützen. Die Python-Abhängigkeiten liegen in uv.lock.

Einmalig im Projektverzeichnis ausführen.

```sh
uv sync --frozen
uv run --frozen python -m copilot.semantic
```

Das zweite Kommando lädt den Tokenizer und das quantisierte ONNX-Modell
sentence-transformers/all-MiniLM-L6-v2 von Hugging Face in
~/.cache/marble/minilm und prüft beide SHA-256-Prüfsummen.
Die spätere Suche läuft lokal. Für deutsche OCR tesseract-ocr-deu
installieren und MARBLE_OCR_LANG=eng+deu setzen. Das Modell ist vor allem
für englische Textähnlichkeit geeignet. Der native Adapter setzt zugängliche
Textfelder und eine funktionierende AT-SPI-Sitzung voraus. Bei Chromium
kann --force-renderer-accessibility erforderlich sein. Der Docker-Modus
nutzt auf dem Gast weiterhin die Testseiten-Erweiterung. Der native
Adapter greift dort nicht auf den Host zu.

### Separater Browser unter X11

Für eine isolierte Aufzeichnung mit zusätzlicher Vervollständigung auf dem
Browser-Display vor dem Wechsel des Displays die drei Variablen exportieren.

```sh
export MARBLE_BROWSER_DISPLAY="$DISPLAY"
export MARBLE_BROWSER_XAUTHORITY="${XAUTHORITY:-}"
export MARBLE_BROWSER_DBUS_SESSION_BUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS"
```

Den nativen Backendprozess anschließend mit dem isolierten DISPLAY,
XAUTHORITY und eigenem D-Bus starten. Der zusätzliche AT-SPI-Prozess gilt
nur für fokussierte Web-Textfelder auf dem ursprünglichen Display. Er
nutzt das vorhandene lokale Gedächtnis. Dort werden keine neuen
Bildschirmaufnahmen erstellt. Bei Chrome unter chrome://accessibility
Native accessibility API support, Web accessibility und Text metrics
aktivieren oder Chrome mit --force-renderer-accessibility starten.

## Nativer Betrieb unter Linux (X11)

Der Copilot läuft unter Linux standardmäßig nativ auf dem eigenen X11-Desktop,
ohne Docker. Details zu den Betriebsarten: [01-architektur.md](01-architektur.md#betriebsarten-docker-und-nativ).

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

### Bildschirmgedächtnis und Autocomplete: Ablauf und Wartezeiten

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

### Entwicklungs- und Referenzsystem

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

