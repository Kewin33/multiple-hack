# Architektur und Ordnerstruktur

**Status: Zielarchitektur.** Anforderungen: [Einstieg](README.md).
Verträge und Speicher: [API](03-api-schnittstellen.md), [Datenbank](04-datenbankstrukturen.md).

## Laufzeit und Komponenten

**Desktop-Plattform: Linux-X11, wahlweise in Docker (Cua) oder nativ.**
Die folgende Prozessaufteilung beschreibt die Docker-Betriebsart; die native
Variante steht unter [Betriebsarten](#betriebsarten-docker-und-nativ).

| Ort | Verantwortung |
|---|---|
| Host | Python-CLI, FastAPI, Gemini-Verbindung, Langfuse, Gedächtnis, Freigaben und Executor |
| Host-Browser | Copilot-Dashboard und interaktiver Cua-Viewer |
| Linux-Container | Cua-Desktop, Chromium, native Linux-Apps, Ereignisrecorder und separater Demo-Webserver |
| Host-Dateisystem | SQLite und ausgewählte Belege; dauerhaftes, eng begrenztes Demo-Datenverzeichnis |

Der Nutzer bedient Linux über den Viewer. Der Executor steuert **denselben**
Desktop über einen Cua-Adapter. Host-Maus/-Tastatur werden nicht global erfasst.
Ein lokaler FastMCP-Wrapper kann die bestehenden logischen Werkzeuge erhalten,
seine Implementierung wird aber auf Cua/Gastoperationen umgestellt.
Höchstens ein Desktop-Lauf ist aktiv.

```mermaid
flowchart LR
    subgraph HOST["Host"]
      VIEW["Interaktiver Cua-Viewer"]
      BUF["Bildfilter und begrenzter Puffer"]
      MCP["Freigegebener Cua-Adapter"]
    end
    subgraph GUEST["Docker: Linux-Desktop"]
      PC["Chromium-Demos und native Linux-Apps"]
      REC["Gast-Recorder und Cua"]
      PC --> REC
    end
    VIEW -->|menschliche Eingaben| PC
    REC -->|Ereignisstrom und Screenshots| BUF
    BUF --> G["Gemini: Beobachter"]
    MEM[("Gedächtnis")] --> G
    G --> VAL["Vertragsprüfung und Belegauswahl"]
    VAL --> MEM
    VAL --> UI["Webinterface / Benachrichtigung"]
    UI --> APPROVAL["Freigabedienst"]
    APPROVAL --> EX["Executor und Verifikation"]
    EX --> MCP
    MCP --> PC
    EX --> MEM
    VAL --> TEL["Telemetry-Adapter"]
    EX --> TEL
    TEL --> LF["Langfuse Cloud"]
```

Gemini erhält im Beobachtungsmodus nur strukturierte Meldewerkzeuge für Episoden,
Belege, Rückfragen und Vorschläge. Desktop-Tools sind dort nicht registriert.
Falls der Executor Gemini zur Auflösung semantischer Schritte benötigt, nutzt er
einen gesonderten, auf den freigegebenen Plan begrenzten Ausführungskontext.

### Betriebsarten: Docker und nativ

Recorder, Provenienz, Analyse, Gedächtnis, Freigabe und Dashboard sind in beiden
Betriebsarten gleich. Austauschbar ist nur das **Desktop-Backend** hinter
`copilot/desktop/` (Konfiguration `COPILOT_DESKTOP=auto|docker|native`).

Beim Start mit `uv run python -m copilot` wählt `auto` unter Linux den nativen
X11-Desktop, auf anderen Systemen Docker. Die native Aufnahme startet direkt
mit dem Prozess. Nur eine für Testdaten vorgesehene X11-Sitzung verwenden.
Unter Wayland oder ohne DISPLAY explizit `COPILOT_DESKTOP=docker` setzen.
Ist der lokale Port 8080 belegt, erhält der native Demo-Server einen freien
Loopback-Port. Die Docker-spezifischen E2E-Skripte bleiben auf Docker festgelegt.

| Aspekt | Docker (Windows/macOS-Host, Demo) | Nativ (Linux-X11) |
|---|---|---|
| Desktop | Cua-Linux-Container, Wegwerf-Zustand | eigene X11-Sitzung des Nutzers |
| Bedienung durch Mensch | interaktiver Cua-Viewer im Host-Browser | direkt mit Tastatur/Maus |
| Recorder | `xi2_recorder.py` im Gast über `docker exec` | `xi2_recorder.py` als lokaler Prozess, `DISPLAY` der Sitzung |
| Executor-Eingaben | `cua do` im Gast über `dispatch.py` | `xdotool` (oder host-seitiges `cua-spacesd`) über denselben Dispatch-Pfad |
| Herkunft Mensch/Agent | Viewer und Agent beide XTEST: Dispatch-Marker entscheiden | physische Geräte = Mensch, XTEST = Agent; Marker ordnen das Token zu |
| Desktop-Epoche | neuer Container | neue X11-Sitzung, Neuanmeldung oder Auflösungswechsel |
| Datenschutz | nur Gast-Desktop, synthetische Daten | echter Desktop: Aufnahme nur nach ausdrücklichem Start, sichtbarer Status, Pause, App-Ausschlussliste |
| Demo-Apps | im Gast-Chromium | im lokalen Browser |

**Grenzen nativ:** Nur X11-Sitzungen. Unter Wayland liefert XInput2 keine globalen
Eingaben; dafür wären evdev/libinput (Rechte auf `/dev/input`) und das
RemoteDesktop-Portal nötig. Das ist nicht geplant. Synthetische Daten bleiben
für Entwicklung und Demo Pflicht; im nativen Modus liegt das beim Nutzer.

### Container, Verbindungen und Lebenszyklus (Docker)

- Basisimage und Digest aus `starter/openai_first_run.py` übernehmen. Keine
  stillschweigende Umstellung auf ein neues Cua-Image oder einen anderen Display-Stack.
- Das vorhandene Image wird im Starter mit X11 geprüft. Gast-Recorder für diesen
  Stack planen; konkrete Recording-Schnittstelle im gepinnten Image zuerst testen.
- Host startet nur den zu dieser Sitzung gehörenden Container. Readiness umfasst
  Display, Cua, Recorder und Demo-Webserver; kein Agentenstart vor Bereitschaft.
- Cua-Viewer-Port nur an Host-Loopback veröffentlichen; Token wie im Starter.
  Backend und Dashboard bleiben Host-local. Gemini/Langfuse-Zugänge bleiben am Host.
- Demo-Server läuft im Gast auf Gast-Loopback; Chromium öffnet seine lokalen URLs.
  Kein Zugriff des Gasts auf das Host-Approval-API nötig. `localhost` im Gast ist
  nicht `localhost` des Hosts.
- Host liest Gast-Ereignisse über einen langlebigen, strukturierten Prozesskanal
  und nutzt Cua für Bilder/Eingaben. Keine neue frei erreichbare Recorder-API nötig.
- Nur Demo-Daten werden gezielt in den Gast eingebunden. Gedächtnis, `.env` und
  Provider-Schlüssel werden nicht in den Desktop-Container gemountet.
- Beim Stop zuerst Agentenaktionen sperren, Recorder beenden und Daten flushen,
  dann den eigenen Container entfernen. Host-Gedächtnis bleibt erhalten.
- Containerwechsel erzeugt eine neue Desktop-Epoche. Alte Fenster-IDs, Bildkoordinaten
  und Freigaben werden ungültig; Workflow-Wissen bleibt wiederverwendbar.

### Menschliche Aktionen tatsächlich erfassen

Ein Screenshot-/Klick-API ist noch kein Recorder menschlicher Nutzung.
Zuerst prüfen, ob die Cua-Viewer-Aufzeichnung des gepinnten Images einen live
lesbaren Ereignisstrom mit Herkunft liefert. Aktuelle Cua-Dokumentation beschreibt
Viewer-Aufzeichnung; das beweist keine passende Live-Schnittstelle im gepinnten Image.

Falls nicht, muss der Viewer-Eingang instrumentiert und mit einem Gast-Recorder
für Fokus-/Fensterwechsel verbunden werden. Gast-Eingaben können beide vom Viewer
oder Agenten synthetisch injiziert sein: Ein „injected“-Flag allein trennt sie nicht.
Agenten-Dispatches explizit markieren; menschliche Eingriffe am Viewer unabhängig
erfassen. Unklare Ereignisse bleiben `unknown`. Diese Integration ist ein frühes
Abnahmetor, keine als fertig angenommene Cua-Funktion.

**Implementiert (M0, 12.12.2026):** Cua liefert keinen Live-Strom mit Herkunft;
Viewer und `cua do` erscheinen im Gast auf demselben XTEST-Gerät. Ein
XInput2-Gast-Recorder liest alle Eingaben; der Executor setzt Dispatch-Marker in
denselben Strom, und nur exakt erwartete Eingaben im offenen Dispatch-Fenster
gelten als `agent`. Details und Grenzen: [M0-Nachweis](07-meilensteine.md#m0--linux-eingabepfad-beweisen).

## Aufnahme und Bildfilter

- Ereignisse: Tasten, Klicks, Scrollen, App-/Fensterwechsel, Bildänderungen.
  Mausbewegungen bündeln; kein unbegrenztes Pixelpfadprotokoll.
- UTC-Zeit und monotone Zeit je Sitzung; fortlaufende Sequenznummern.
- Herkunft `human`, `agent` oder `unknown`; eigene Copilot-Bedienung zusätzlich
  als Steuerung markieren und aus fachlichen Wiederholungen ausschließen.
- Aufnahmeintervall zunächst 0,5 Sekunden als Ziel, nicht als Echtzeitgarantie.
- Cua-Desktop-Screenshot als erste zuverlässige Bildquelle verwenden und normalisierte
  Pixel hashen. Fenster-Metadaten aus dem Gast ergänzen. Fensterzuschnitte nur bei
  belegbarer Geometrie, keine Windows-Per-Window-Aufnahme voraussetzen.
  Identische Bilder referenzieren, nicht erneut senden; Ereignisse unabhängig weitergeben.
- Geänderte Bilder zunächst konservativ senden. Aggressive Ähnlichkeitsfilter
  dürfen kleine Zahlen-, Checkbox- oder Statusänderungen nicht verschlucken.
- Fenster-ID, Bildbereich und Zeit verbinden Bild und Ereignisse. Gemini-Aufrufe
  sind zustandslos: benötigten Bildkontext je Aufruf mitsenden.
- Geschützte, minimierte oder nicht aufnehmbare Fenster als fehlende Sicht markieren.
  „Gesamter Desktop“ meint den Linux-Gast; verdeckte Inhalte sind nicht automatisch lesbar.
- Bei Überlast alte ungesendete Frames ersetzen; Lücken ausdrücklich melden.
  Eingaben nicht stillschweigend verwerfen oder durch Vermutungen auffüllen.

## Wiederholung und Gedächtnis

Die [Recherche zur Workflow-Erkennung](06-recherche-workflow-erkennung.md)
schlägt vor, Gemini durch einen lokalen Sequenzvergleich zu ergänzen. Ob das die
Erkennung im Linux-Gast verbessert, soll ein Vergleich auf denselben
ungeschnittenen Sitzungen zeigen.

Eine **Episode** ist ein vermuteter Aufgabendurchlauf; ein **Workflow** beschreibt
die wiederkehrende Struktur mehrerer Episoden. Vergleich: Aktionsreihenfolge,
App-Rollen, Ausgangs-/Endzustände, Zeitabstände und wechselnde Parameter.
Rückkehr zur Queue oder Beginn des nächsten Datensatzes stützt eine Grenze.
Eine Pause oder ein Speicherkürzel allein beweist keinen Abschluss.

Unterbrechungen, verschachtelte Abläufe und tagesübergreifende Wiederholungen
berücksichtigen. Startheuristik als Vorschlag: zwei (konfigurierbar) ähnliche abgeschlossene
menschliche Episoden vor einem belastbaren Wiederholungsvorschlag.
Das ist kein statistischer Beweis; Kandidat und Rückfrage sind früher möglich.

Ereignisse und geänderte Bilder zunächst lokal puffern. Gemini wählt IDs relevanter
Belege aus; Backend prüft Verfügbarkeit und speichert sie zusammen mit Episode bzw.
Workflow. Nicht ausgewählte Inhalte verfallen nach Zeit-/Größenlimit.
Zehn Minuten sind ein Startvorschlag, noch kein festgelegtes Limit.

Dauerhaft referenzierte Belege nicht automatisch entfernen. Bei Modell-Ausfall
Puffer begrenzen, Datenlücken anzeigen und betroffene Analyse pausieren.
Retrieval zunächst über Apps, Aktionssignatur, Absicht und Aktualität.
Gemini erhält passende Workflow-Versionen und ausgewählte Belege statt der gesamten
Historie. Eine Vektordatenbank ist zunächst nicht erforderlich.

## Melde-Gate

Zwischen Vorschlagserzeugung und Benachrichtigung liegt ein deterministisches
**Melde-Gate** im Backend. Es entscheidet anhand der Recorder-Ereignisse
(letzte menschliche Eingabe, Fokus, offene Episode) und der Sperren aus
„Später“/„Ablehnen“, ob ein Vorschlag angezeigt oder zurückgehalten wird.
Gemini liefert nur Grenzhypothesen; es löst keinen Hinweis direkt aus.
Regel und Abnahme: [Wann der Copilot sich meldet](README.md#wann-der-copilot-sich-meldet--und-wann-er-still-bleibt), AC-14.
Jede Gate-Entscheidung wird mit Grund gespeichert und im Dashboard angezeigt.

## UML: Beobachtung bis Ausführung

```mermaid
sequenceDiagram
    actor U as Nutzer
    participant R as Linux-Gast-Recorder
    participant G as Gemini
    participant B as Backend/Gedächtnis
    participant W as Webinterface
    participant E as Executor
    participant D as Cua-Linux-Desktop
    U->>D: Wiederholte Arbeit über interaktiven Viewer
    D->>R: Eingaben und Fensterzustand
    R->>G: Geänderte Bilder und Ereignisse
    G->>B: Episoden, Belege und Workflow-Hypothese
    B->>B: Validieren und versioniert speichern
    opt Absicht unklar
        B-->>W: Gezielte Rückfrage
        U->>W: Regel erklären
        W->>B: Antwort mit Herkunft speichern
        B->>G: Bestätigte Regel
        G->>B: Neue Workflow-Version
    end
    G->>B: Passenden nächsten Fall melden
    B-->>W: Konkrete Vorschau
    U->>W: Diesen Durchlauf freigeben
    W->>B: Version und Vorschau-Hash
    B->>B: Freigabe konsumieren, Lauf anlegen
    B->>E: Gebundener Plan
    E->>D: Einzelne validierte UI-Aktion
    D-->>E: Eingabe gesendet oder Fehler
    E->>R: Frischen Zustand prüfen
    E->>B: Fachliches Ergebnis / Teilzustand
    B-->>W: Geprüfter Status
```

### UML: Laufzustände

```mermaid
stateDiagram-v2
    [*] --> queued: konkrete Freigabe
    queued --> running: Kontext weiterhin gültig
    queued --> paused: Kontext geändert
    running --> verifying: Schritte beendet
    running --> paused: menschlicher Eingriff
    running --> failed: bestätigter Fehler
    running --> unverified: Ergebnis unbekannt
    running --> cancelled: Abbruch
    verifying --> succeeded: Nachbedingung erfüllt
    verifying --> failed: Nachbedingung verletzt
    verifying --> unverified: Nachweis fehlt
    succeeded --> [*]
```

Pausierte oder unbestätigte Läufe werden nicht blind fortgesetzt. Neuer Zustand,
neue Vorschau und neue Freigabe erzeugen einen verknüpften Folgelauf.

## Freigabe und Ausführung

Freigabe bindet Workflow-Version, Eingaben, Quelle/Ziel, geplante Änderungen und
Ausgangszustand, Desktop-ID und Epoche. Linux-Fenster-IDs allein sind keine
dauerhafte Dokumentidentität.
Unmittelbar vor jeder Mutation Zielkontext prüfen.

Menschlicher Eingriff pausiert vor der nächsten Eingabe; bereits gesendete Klicks
sind nicht rückholbar. Separate Eingriffsüberwachung bleibt aktiv, auch wenn
Agentenereignisse nicht als Lernbelege zählen. Nach Timeout erst den Nachzustand
prüfen, insbesondere bei Speichern und Einfügen keine blinde Wiederholung.
Nach Crash laufende Schritte als unbestätigt behandeln.

## Geplante Ordnerstruktur

Neuer Code liegt auf oberster Ebene, getrennt vom Windows-Prototyp `Rework/`
(Vorschlag 12.12.2026, mit M0 begonnen). Konfiguration in der Root-`.env`
wie beim Starter; `Rework/` bleibt Referenz für Modell-/Vertragslogik.
Bereits angelegt: `copilot/desktop/`, `guest/recorder/`, `scripts/`, `tests/`.

```text
Rework/                  bestehender Windows-Prototyp, nur Referenz
.env                     lokale Konfiguration, nicht versionieren
copilot/                 Host-Backend (Python-Paket)
  cli.py               Prozessstart und Lebenszyklus
  api/                 HTTP, lokaler Zugang, SSE
  capture/             Host-Empfänger, Zeitabgleich, Bildfilter
  analysis/            Gemini, Episoden, Wiederholung, Confidence
  memory/              Retention, Retrieval, Workflow-/Intent-Versionen
  approvals/           Vorschau, Freigabe, Ablauf und Invalidierung
  execution/           Desktop-Worker, Planbindung, Verifikation
  desktop/             Cua-/Docker-Adapter und optionaler MCP-Wrapper
  notifications/       Dashboard-Hinweise und Linux-Gast-Benachrichtigungsbrücke
  storage/             Datenbankzugriff, Migrationen, Artefakte
  telemetry/           Langfuse, Nutzung, Laufzeiten, Fehler
  contracts/           versionierte Datenverträge
guest/
  recorder/            Linux-/Viewer-Ereignisbrücke, Fokus und Fensterkontext
  demo_server/         Gastlokale UI-Datenendpunkte, ohne Agentenwerkzeuge
docker/
  Dockerfile           gepinntes Cua-Image plus Mousepad (COPILOT_IMAGE)
  entrypoint/          Gast-Recorder und Demo-Server starten
web/src/
  app/                 Navigation und Anwendungshülle
  components/          gemeinsame Radix-basierte Bausteine
  features/            Live, Workflows, Fragen, Vorschläge, Läufe
  demos/               Anfrageeingang/CRM und Support Desk
  design/              Tokens, Typografie, Zustände
demo_data/             synthetische Beispieldaten
tests/                 Unit-, Host/Gast-, Viewer- und Linux-Desktop-Tests
out/                     lokale Laufzeitdaten (git-ignoriert)
  copilot.sqlite
  demo/                  einziges in den Gast eingebundenes Datenverzeichnis
    demo.sqlite
  pending/
  artifacts/
docs/                    diese Planung
```

Vorhandene ältere Oberflächen in `app/` bleiben Ausgangsmaterial, sind aber nicht
automatisch die neuen Demos. Der Executor importiert keine Demo-Datenzugriffe.

## Umsetzung

Der [Fahrplan](07-meilensteine.md) legt Abhängigkeiten und Abnahmen fest.
Das erste Tor ist der Linux-Eingabepfad: Viewer-Eingaben müssen am gepinnten
Cua-Image zuverlässig erfasst und von Agenteneingaben unterschieden werden.

### Manuelle Aufgaben

Das Electron-Fenster für Spotlight nutzt dieselbe authentifizierte Loopback-Sitzung
wie die Konsole. Der Dienst in copilot/tasks.py plant ohne Bildschirmkontext.
Er akzeptiert die Befehle aus COMMANDS, mkdir mit einfachem Namen, den Rechner
und HTTPS-Aufrufe ohne Abfrageparameter. Andere Anfragen gehen zur Planung
an den konfigurierten Modellclient. Das Ergebnis durchläuft dieselbe Prüfung.
Spotlight-Modellaufrufe sind vom Langfuse-Export ausgenommen.
Der Dienst startet Programme mit Argumentlisten ohne Shell. Nativ gilt
das DISPLAY des Backends, im Docker-Betrieb der Gastbenutzer cua.
Ein Programmstart bestätigt keine späteren Aktionen innerhalb der Anwendung.

Der Beobachter prüft alle 250 ms auf neue Aktionen. Nach einer Modellantwort
wartet er mindestens zwei Sekunden. Bei Fokuswechseln, Links und Schaltflächen
genügen 750 ms Ruhe, sonst drei Sekunden. Die konfigurierbare Wartezeit für
die Anzeige eines Vorschlags gilt weiterhin. Mehr Modellaufrufe sind möglich.
Die native X11-Texteingabe nutzt 15 ms Verzögerung pro Zeichen.

### Lokales Bildschirmgedächtnis

ScreenMemory wertet geänderte Bildschirmaufnahmen nach der Erfassung in
einem Hintergrundthread aus. Auch noch vorhandene Aufnahmen früherer
Sitzungen desselben Displays können einfließen. Tesseract extrahiert Text
aus Fenstern und Bildern. MiniLM erzeugt Vektoren für erkannte Textzeilen.
Die Abfrage vergleicht den Eingabekontext per Kosinusdistanz und priorisiert
passende Wortfolgen sowie semantisch passende beschriftete Werte.
Das Verfahren übernimmt vorhandene Textteile. Es erzeugt keine neuen Fakten.

Der lokale X11-Prozess caret.py nutzt AT-SPI und eine GTK-Vorschau.
Er prüft Fokus, Fenster und Text vor der Übernahme. Bei fehlender direkter
Einfügefunktion verwendet er xdotool. Passwortfelder und einige bekannte
Geheimnisformate sind ausgefiltert. OCR kann sensible Inhalte dennoch erfassen.
Der normale Beobachter kann unabhängig davon Aufnahmen an das konfigurierte
Modell senden. Nur synthetische Daten für die Demo verwenden.

Bei konfiguriertem separatem Browser-Display läuft ein zweiter Hilfsprozess.
Er prüft Browseranwendung und Webdokument, überspringt Kennwortfelder
und sendet nach der Wartezeit maximal 240 Zeichen vor dem Feldende über
eine Pipe an die lokale Suche. Diese Suchanfragen werden nicht gespeichert.
Pause und Autocomplete-Schalter gelten für beide Hilfsprozesse.
