# Rework: Gemini Live → FastMCP

Eigenständige Umsetzung von [plan.txt](plan.txt) für Windows und Python 3.10+.

## Start

Im Repository-Verzeichnis:

```powershell
python -m venv Rework/.venv
.\Rework\.venv\Scripts\python.exe -m pip install -r Rework/requirements.txt
.\Rework\.venv\Scripts\python.exe Rework/main.py --check
.\Rework\.venv\Scripts\python.exe Rework/main.py
```

`--check` prüft die echte Gemini-Live-Verbindung und FastMCP-Tool-Registrierung,
ohne Bildschirmaufnahme oder Desktop-Eingaben. `Ctrl+C` beendet den laufenden
Agenten; `--duration 30` begrenzt einen Lauf auf 30 Sekunden.

### Echtzeitausgabe im Terminal

```powershell
.\Rework\run.ps1
# Optional zeitlich begrenzt:
.\Rework\run.ps1 --duration 30
```

Der Launcher verwendet die lokale virtuelle Umgebung und aktiviert `--verbose`.
Alternativ: `.\Rework\.venv\Scripts\python.exe -u Rework/main.py --verbose`.
Alle Zeilen werden sofort ausgegeben:

- `CONNECTING` / `CONNECTED`: Verbindungsstatus.
- `FRAME`: gesendete Aufnahmen, Fensteranzahl, Tastaturereignisanzahl und Bildalter.
- `MODEL`: öffentliche Antworttexte bzw. Transkription der Modellantwort, sobald vorhanden.
- `TOOL` / `RESULT`: Aktion, Argumente, Ergebnis und Laufzeit.
- `TURN`, `CANCELLED`, `STOPPED`: Antwortende, Abbruch und Ende der Beobachtung.

`FRAME` ist ein lokaler Sendestatus, keine Modellantwort. Das Modell darf weiterhin
still bleiben; dann zeigen die Frame-Zeilen, dass der Agent weiter beobachtet.
Audio wird nicht abgespielt. API-Schlüssel werden in der Live-Ansicht maskiert;
einzelne beobachtete Tasteneingaben werden dort nicht ausgegeben.

Die Konfiguration wird ausschließlich aus **`Rework/.env`** gelesen, unabhängig
vom Arbeitsverzeichnis. Der vorhandene Schlüssel wird nicht verändert.

```dotenv
GEMINI_API_KEY=dein-schluessel
# Optional; diese Werte sind bereits die Standards:
GEMINI_LIVE_MODEL=gemini-4-live
SCREENSHOT_INTERVAL=0.5
```

## Datenfluss

1. Sichtbare, benannte Top-Level-Fenster über ihre HWNDs auflisten.
2. Jedes nicht minimierte Fenster einzeln aufnehmen und die Bilder zu einem
   JPEG-Raster zusammensetzen. Metadaten ordnen Bildbereiche den Fenster-IDs zu.
3. Alle 0,5 Sekunden eine Aufnahme anstreben; bei langsamer Übertragung nur das
   neueste Bild vorhalten. Viele/langsam reagierende Fenster können den Takt senken.
4. Bilder und Tastaturereignisse über eine dauerhafte Gemini-Live-Verbindung senden.
   Tastaturereignisse enthalten Zeit, Fenster-ID, virtuelle Taste, Scan-Code und
   Drücken/Loslassen. Der Puffer umfasst 256 Ereignisse; Verluste werden markiert.
5. Gemini-Tool-Aufrufe über `MCPServerStdio` an den lokalen FastMCP-Prozess leiten.
   Verfügbar: `focus_window`, `click`, `type_text`, `press_keys`, `scroll`.
6. Tool-Ergebnisse mit derselben Aufruf-ID an Gemini zurücksenden. Doppelte und
   noch nicht ausgeführte abgebrochene Aufrufe werden verworfen.

Gemini 4 Live verlangt die Antwortmodalität `AUDIO`. Audio wird nicht abgespielt.
Ohne `--verbose` wird auch Freitext nicht ausgegeben. stdout enthält ausschließlich
JSON-Control-Nachrichten; ohne Tool-Aufruf bleibt stdout leer. Die optionale
Live-Ansicht sowie Start/Fehler gehen an stderr.

Aufnahmen und Tastaturverlauf bleiben im Arbeitsspeicher und werden während
des Laufs an Gemini übertragen. Injizierte Tastaturereignisse werden nicht als
menschliche Eingaben aufgenommen; während MCP-Aktionen pausiert die Erfassung.

Minimierte oder nicht aufnehmbare Fenster werden mit fehlendem Bild markiert.
Windows kann den Fokuswechsel verweigern; dann wird keine Tastatur-/Mauseingabe
an ein anderes Fenster gesendet. Ein Tool-Ergebnis `input_sent` bestätigt nur
die Eingabe, nicht den fachlichen Erfolg oder eine Speicherung. Bereits gesendete
Eingaben lassen sich durch einen späteren Abbruch nicht zurücknehmen.
Bei Verbindungsende stoppt der Lauf; es gibt keinen automatischen Aktions-Replay.
Die tatsächliche Modelllatenz hängt vom Dienst ab und ist nicht garantiert.

## Prüfungen

```powershell
.\Rework\.venv\Scripts\python.exe -m unittest discover -s Rework/tests -v
# Öffnet und schließt zwei eigene Testfenster; ausschließlich synthetischer Text:
.\Rework\.venv\Scripts\python.exe -m Rework.tests.native_smoke
```

Verifiziert am 12.12.2026:

- 33 Unit-/Integrationstests bestanden, einschließlich echtem FastMCP-stdio-Prozess
  und Echtzeitausgabe (sofortiges Flush, Status auch ohne Modellantwort,
  Tool-Ergebnisse, maskierter Schlüssel und öffentliche Antworttexte).
- Native Fensteraufnahme, Bildraster, Klick, Texteingabe, Tastenkürzel und Ausschluss
  injizierter Tasten mit zwei eigenen Testfenstern bestanden.
- `--check` mit `Rework/.env` und `gemini-4-live` erfolgreich.
- `run.ps1 --check` sowie echte, stückweise ausgegebene Gemini-Antworttranskription
  mit einer synthetischen Testanfrage erfolgreich.
- Synthetisches JPEG + Kontext → echter Gemini-Tool-Aufruf → FastMCP →
  Tool-Antwort an Gemini erfolgreich. Verwendet wurde absichtlich Fenster-ID `0`,
  die FastMCP ohne Desktop-Änderung zurückweist.

Die Tests wurden vor der Implementierung angelegt (zunächst fehlendes
`Rework.config`). Ein zusätzlicher Fehlertest deckte blockierte Fehlerweitergabe
bei einer fehlgeschlagenen Tool-Antwort auf; nach Korrektur bestanden alle Tests.
Die gesamte unbeaufsichtigte Automatisierung einer echten Nutzeraufgabe wurde
nicht als End-to-End-Abnahme ausgeführt.
