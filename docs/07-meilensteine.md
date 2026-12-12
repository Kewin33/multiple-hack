# Fahrplan und Meilensteine

**Status: in Umsetzung.** M0 erfüllt, Demo A und B laufen durchgängig (simuliert); Ist-Stand pro Kriterium unter
[Ist-Stand der Abnahme](#ist-stand-der-abnahme-12122026-branch-featbackend-mvp).

Ziel: Zwei Browser-Demos im **Cua-Linux-Desktop in Docker** funktionieren vom
menschlichen Vormachen im Viewer bis zum geprüften Ergebnis nach Nutzerfreigabe.
Die [Produktabnahme](README.md#gemeinsame-abnahme) definiert AC-01 bis AC-14.

## Reihenfolge

| Meilenstein | Ergebnis | Abhängigkeit | Abnahme |
|---|---|---|---|
| M0 · Linux-Eingabepfad | Viewer, Recorder und Cua-Steuerung am selben Gast nachgewiesen | Desktop-Starter | AC-12/13 vorprüfen |
| M1 · Beobachtung und Speicher | Geänderte Bilder und Ereignisse erreichen Gemini; ausgewählte Belege bleiben erhalten | M0 | AC-07/08 |
| M2 · Demo-Apps und Dashboard | Zwei manuell nutzbare Gast-Demos und ein Host-Dashboard mit Freigabeansicht | M0 für Abnahme; UI-Entwicklung kann vorher beginnen | manuelle UI-Abnahme |
| M3 · Erkennung und Absicht | Wiederholungen und Regeln werden anhand echter Durchläufe erkannt und gespeichert; Melde-Gate | M1, manuelle Demos aus M2 | AC-01/02/14 |
| M4 · Freigabe und Ausführung | Genau ein freigegebener Lauf mit Ergebnisprüfung | M2 und M3 | AC-03/05/12; AC-04 für Demo A |
| M5 · Gesamtprobe | Beide Demos, Linux-App-Wechsel, Wiederanlauf und Fehlerfälle geprüft | M4 | AC-04/06/09/10/11/13 plus Regression |

M1 und M2 können parallel laufen. In M2 zuerst die manuell bedienbaren Demo-Apps
fertigstellen, damit M3 echte Aufzeichnungen erhält. Das Dashboard kann bis zur
Integration mit klar markierten Beispieldaten entwickelt werden. M2 liefert die
Freigabeansicht; die wirksame serverseitige Freigabe und ihre Negativtests folgen
in M4.

## M0 · Linux-Eingabepfad beweisen

**Bauen:** Vom [Desktop-Starter](../starter/openai_first_run.py) und seinem gepinnten
Image ausgehen. Interaktiven Viewer, Chromium und Cua-Screenshots im selben Gast
starten. Prüfen, ob Viewer-Eingaben im vorhandenen Image live mit eindeutiger
Herkunft zugänglich sind. Falls nicht, eine Viewer-Eingangsbrücke mit Gast-Fokusdaten
erproben. Gast-Koordinaten bei verändertem Viewer-Zoom überprüfen.

**Fertig, wenn:** Ein synthetischer Test zeichnet Viewer-Tastatur, Klick, Scrollen
und Fensterwechsel auf. Ein kontrollierter Cua-Klick trifft das anhand eines
Gast-Screenshots gewählte Ziel und zählt dabei nicht als menschliche Eingabe.
Auch bei überlappenden Eingaben ist der menschliche Eingriff erkennbar;
unklare Herkunft bleibt `unknown`. Gast-Fokuswechsel, Texteingabe und
Tastenkombinationen sind am Image geprüft. Eingaben außerhalb des Viewers
erscheinen nicht im Recorder; Cua löst keine Eingaben auf dem Host aus.
Image-Digest, Display-Auflösung und Eingabepfad sind festgehalten.

**Teilnachweis 12.12.2026** (manuell, `starter/openai_first_run.py --desktop`,
gepinntes Image): Viewer zeigt den Gast-Desktop (1200×750). Ein Viewer-Klick
löst im Gast-Chromium die erwartete Aktion aus; `xdotool` bestätigt die
Mausposition. `cua do click` im Gast ist sofort im Viewer sichtbar;
`cua do screenshot` liefert 1200×750. Auffällig: `cua do screenshot --save /tmp/…`
scheitert mit „No such file or directory“, ohne `--save` landet das Bild unter
`/root/.cua/screenshots/`.

**Nachweis Aufzeichnung mit Herkunft 12.12.2026 — implementiert, M0 erfüllt**
(gepinntes Image, Cua 0.31.18 / cua-spacesd 0.19.0, 1200×750, Xvfb + xfwm4).

*Befund:* Viewer-Eingaben und `cua do` laufen beide über cua-spacesd und landen
im Gast auf demselben Gerät „Virtual core XTEST pointer/keyboard“. cua-spacesd
protokolliert keine Herkunft pro Eingabe. Die Geräte-ID trennt Mensch und Agent
also nicht.

*Lösung:* [`guest/recorder/xi2_recorder.py`](../guest/recorder/xi2_recorder.py)
liest alle XInput2-Rohereignisse des Gast-Displays (ctypes, keine Installation)
plus aktives Fenster/Titel und schreibt JSONL. Der Executor dispatcht nur über
[`guest/recorder/dispatch.py`](../guest/recorder/dispatch.py): Start-Marker →
`cua do` → Ende-Marker, auf der Gast-Uhr im selben Strom.
[`provenance.py`](../guest/recorder/provenance.py) ordnet ein Ereignis nur dann
dem Agenten zu, wenn es exakt der erwarteten Eingabe entspricht (nächste Taste
des Textes, Klick an Zielposition bis zur erwarteten Anzahl). Alles andere ist
`human` (Viewer), mehrere passende Fenster ergeben `unknown`. `cua do type`
kehrt zurück, bevor alle Tasten zugestellt sind; das Fenster bleibt deshalb
offen, solange erwartete Eingaben eintreffen. `CUA_SPACESD_CURSOR_PROBE=false`
verhindert, dass cua-spacesd den Zeiger selbst bewegt. Host-Steuerung:
[`copilot/desktop/session.py`](../copilot/desktop/session.py), Probe:
[`scripts/m0_probe.py`](../scripts/m0_probe.py).

*Geprüft:* Viewer-Klick, -Tippen, -Scrollen und Fensterwechsel (Chromium →
Desktop) erscheinen als `human` mit Gast-Pixeln, unabhängig von der
Viewer-Skalierung (Viewer 800 px breit, Gast 1200 px). Ein Cua-Klick trifft das
Ziel und ist `agent` mit Token. 300 bzw. 2000 Agenten-Tasten sind vollständig
dem Token zugeordnet, auch nach dem Ende-Marker. Ein menschliches `q` mitten im
Agenten-Tippstrom und ein Klick daneben sind `human`. Unit-Tests:
[`tests/test_provenance.py`](../tests/test_provenance.py) (8 Fälle, inkl. `unknown`).
Der Recorder liest nur das Gast-X-Display; Host-Eingaben erreichen ihn nicht.

*Grenzen:* Tippt ein Mensch während einer Agenten-Texteingabe genau die nächste
erwartete Taste, wird sie dem Agenten zugeschrieben. Der Überschneidungstest
mit dem Viewer selbst war zeitlich nicht treffbar (Agent tippt ~600 Zeichen/s);
er lief mit `xdotool` im Gast, also über denselben XTEST-Pfad.

**Blocker:** Ohne zuverlässig unterscheidbare Viewer-/Agenteneingaben keine
Live-Automatisierung. UI-Arbeit und Offline-Tests können weiterlaufen;
Replay oder simulierte Ereignisse ersetzen den Linux-Nachweis nicht.

## M1 · Beobachtung und Gedächtnis

**Bauen:** Gast-Ereignisse am Host empfangen, Zeitstempel und Desktop-Epoche binden,
geänderte Bilder filtern und beides in begrenzten Analysefenstern an die
Standard-Gemini-API senden. Begrenzten Puffer,
SQLite und Belegdateien anlegen. `retain_evidence` übernimmt nur vorhandene
Belege nach Prüfung ihrer Referenzen. Einen ersten Langfuse-Trace für eine
Analysesequenz anbinden. Verträge: [API](03-api-schnittstellen.md) und
[Datenmodell](04-datenbankstrukturen.md).

**Fertig, wenn:** Ein unverändertes Bild wird nicht erneut gesendet, eine
kleine Zahlenänderung bleibt sichtbar, Ereignisse kommen auch ohne Bildwechsel
an und Agenteneingaben zählen nicht als menschliche Belege. Ein von Gemini
ausgewählter Beleg bleibt nach Backend-Neustart verfügbar; ein nicht ausgewählter
Beleg verfällt. Aufnahmelücken sind sichtbar. Der Langfuse-Trace ist anhand
der lokalen Sitzungs-ID auffindbar.

## M2 · Beide Gast-Demos und das Dashboard bauen

**Bauen:** In Gast-Chromium Anfrageeingang samt CRM-Formular und einen Support Desk
mit Ticket-Queue bauen. Demo-Daten separat persistieren. Am Host das
Radix-Dashboard für Live-Verlauf, Workflows, Rückfragen, Vorschläge und Läufe bauen.
Statusänderungen über [HTTP/SSE](03-api-schnittstellen.md) anbinden;
Benachrichtigung öffnet die konkrete Vorschau oder verweist darauf.
Gestaltung nach [Corporate Design](05-corporate-design.md).

**Fertig, wenn:** Beide Szenarien lassen sich im interaktiven Viewer vollständig
manuell bearbeiten; Änderungen bleiben nach Neuladen sichtbar. Die Vorschau
zeigt Datensatz, erwartete Änderungen und Belege. Öffnen des Hinweises führt
keine Aktion aus. Demo-Reset verändert das Workflow-Gedächtnis nicht.

## M3 · Wiederholungen und Absicht erkennen

**Bauen:** Episoden mit Belegen speichern und ähnliche menschliche Aktionsfolgen
über App-Rollen, Zeitabstände und sichtbare Zustände vergleichen. Workflow-Versionen
mit variablen Eingaben und getrennten Bewertungen für Wiederholung, Absicht und
Ausführbarkeit speichern. Gezielte Rückfragen und Nutzerantworten anbinden.
Für einen neuen Fall passende Versionen abrufen und Vorschlagsparameter
aus aktuellen Beobachtungen binden.

**Vergleich:** Gemini allein gegen Gemini mit lokalen Grenz- und
Ähnlichkeitskandidaten auf denselben ungeschnittenen Aufzeichnungen prüfen.
Entwicklungs- und Prüfsitzungen trennen; für den Vergleich bereits einen
manuellen Browser-zu-Editor-Ablauf aufzeichnen. Den lokalen Zusatz nur übernehmen,
wenn er Segmentfehler oder falsche Vorschläge reduziert, ohne zusätzliche gültige
Wiederholungen zu verpassen oder Fehlvorschläge in Negativfällen zu erzeugen.
Ausgewählte Variante, Fallzahl, Laufzeiten und Modellverbrauch nach den
[Vergleichskriterien](06-recherche-workflow-erkennung.md#wie-wir-messen-ob-sich-der-zusatz-lohnt)
festhalten.

**Fertig, wenn:** Mehrere unterschiedliche manuelle CRM-Übertragungen ergeben
einen parametrisierten Kandidaten mit realen Episoden. Eine mehrdeutige
Support-Zuordnung löst eine konkrete Rückfrage aus; die gespeicherte Antwort
prägt den Vorschlag für ein neues Ticket. Ein Einzelbeispiel, Abbruch und
widersprüchliche Zuordnungen erzeugen keine unbelegte Wiederholungsbehauptung.
Der Beobachter hat keine Desktop-Steuerungswerkzeuge. Das Melde-Gate hält einen
Vorschlag während einer laufenden Übertragung zurück und zeigt ihn erst an der
nächsten Aufgabengrenze, genau einmal (AC-14).

## M4 · Freigeben, steuern und verifizieren

**Bauen:** Vorschau an Workflow-Version, aktuellen Datensatz, Ziel und
Desktop-Epoche binden. Freigabe und Laufanlage atomar machen. Nur der Executor
darf genehmigte Schritte über Cua ausführen. Vor jeder Mutation Zielkontext und
menschlichen Eingriff prüfen; danach sichtbaren fachlichen Nachzustand abgleichen.
Zuerst Demo A als vollständigen Durchlauf liefern.

**Fertig, wenn:** Ein neuer CRM-Fall ergibt nach einmaliger Freigabe genau einen
Entwurf mit korrekten Feldern; ein unabhängiger Test prüft den gespeicherten
Zustand. Am Cua-Adapter werden ohne gültige Freigabe null mutierende Aktionen
ausgelöst, auch bei Ablehnung, veralteter Vorschau oder geänderter Workflow-Version.
Doppelklick und Request-Wiederholung legen keinen zweiten Lauf an; zwei getrennt
freigegebene Läufe steuern den Desktop nicht gleichzeitig. Ein anderer Datensatz,
menschlicher Eingriff zwischen zwei Schritten oder unklarer Tool-Timeout verhindern
die nächste Aktion; ein unklarer Teilzustand bleibt sichtbar.

## M5 · Gesamtprobe und Demo-Freigabe

**Bauen und prüfen:** Demo B über denselben Executor abschließen. Chromium und
einen nativen Linux-Editor im selben Gast in einem separaten Test verbinden.
Die reguläre Host-CLI startet das integrierte System und wartet auf Display,
Cua, Recorder und Demo-Server. Beim Stop sperrt sie neue Aktionen, beendet die
Aufnahme und schreibt ausstehende Daten vor dem Entfernen des eigenen Containers.
Modell-, Netzwerk-, Recorder-, Cua- und Langfuse-Ausfall einzeln simulieren.
Laufzeiten, Nutzung und Speicherbedarf an begrenzten Demo-Sitzungen messen.

**Fertig, wenn:** In beiden Demos führen menschliche Demonstrationen mit
synthetischen Daten zu freigegebenen Läufen auf neuen Fällen. Inhalte und
Fensterpositionen über mehrere Prüfläufe variieren. CRM-Entwurf und
Ticket-Kategorie sind nach Neuladen korrekt. Demo A lässt die Quelle unverändert,
versendet nichts und zeigt bei fehlender Firma eine Rückfrage oder explizit
unvollständige Vorschau. In Demo B bestimmt die gespeicherte Nutzerregel die
Zuordnung eines neuen mehrdeutigen Falls. Der native Editor-Test läuft über
sichtbare Linux-UI-Eingaben.

Backend-Abbruch nach gesendeter Eingabe, aber vor der Ergebnisprüfung,
und Container-Neuanlage mit alter Vorschau bzw. Freigabe separat testen.
Workflow-Version, bestätigte Nutzerregel und Belege bleiben abrufbar; Demo-Daten
überleben die Container-Neuanlage. Alte Vorschläge und Fensterbindungen sind
ungültig. Neustart und Netzwerk-Reconnect senden keine alten Aktionen erneut;
unterbrochene Läufe bleiben als unbestätigt sichtbar.

## Ist-Stand der Abnahme (12.12.2026, Branch `feat/backend-mvp`)

Alle Läufe auf dem gepinnten Cua-Image (Docker). **Menschliche Eingaben sind in den
Tests simuliert** (`xdotool` ohne Dispatch-Marker, derselbe XTEST-Weg wie der Viewer).
Das ersetzt nicht die Abnahme mit einer echten Person. Modell: OpenAI `gpt-6.2-astra`.
Skripte: `scripts/e2e_demo.py` (`--only a|b|edges`), `scripts/e2e_editor.py`, `scripts/e2e_restart.py`;
Unit-Tests: `tests/` (23 Fälle). Code-Stand der Läufe: `d89cf24`.

| ID | Stand | Nachweis / offener Punkt |
|---|---|---|
| AC-01 | teilweise | Demo A: 3 simulierte Übertragungen → aktiver, parametrisierter Workflow. Echte menschliche Durchläufe im Viewer stehen aus |
| AC-02 | bestanden (simuliert) | Unit-Tests (zu wenige Episoden, unsichtbare Werte, Duplikate). Live: A-106 ohne Firma → Vorschau mit `missing: [firma]`, Feld bleibt leer |
| AC-03 | bestanden | Unit-Test und Demo A: vor Freigabe kein Lauf, keine Mutation |
| AC-04 | bestanden (simuliert) | Demo A: genau ein korrekter CRM-Entwurf D-0004, Quelle unverändert. Demo B: T-208 nach bestätigter Regel als Technik gespeichert |
| AC-05 | bestanden (simuliert) | Randfall-Lauf: Ablehnen → kein Lauf, kein neuer Vorschlag für A-105. Klick während des Laufs → `paused` vor der nächsten Eingabe, kein Entwurf |
| AC-06 | bestanden (simuliert) | `e2e_restart.py` nach Demo B: Workflows, Episoden, Belege (Dateien vorhanden) und bestätigte Regel bleiben; abgebrochener Lauf `unverified`, kein Lauf startet von selbst |
| AC-07 | bestanden | Identische Bildbytes werden referenziert (z. B. 40 gesendet, 4 dedupliziert) |
| AC-08 | bestanden | Demo A: Agentenaktionen in keiner menschlichen Episode; Unit-Test |
| AC-09 | bestanden (simuliert) | `e2e_editor.py`: Chromium → Mousepad, Herkunft exakt getrennt, Inhalt über die UI zurückgelesen. Zusätzlich mit `docker/Dockerfile` (Mousepad fest installiert). Gelernter Workflow über beide Apps nicht gezeigt |
| AC-10 | teilweise | Modellfehler (401/503) als fehlgeschlagene Analyse sichtbar; Lauf „unverified“ statt Erfolg. Gezielte Ausfalltests offen |
| AC-11 | bestanden (simuliert) | Container-Neuanlage: neue Epoche, Demo-Daten erhalten, alter Vorschlag `stale`, Freigabe darauf 409 |
| AC-12 | bestanden | M0-Nachweis; live im Randfall-Lauf: menschlicher Klick pausiert den Lauf |
| AC-13 | bestanden (Docker) | Recorder liest nur das Gast-Display. Nativ: Aufnahme nur bei laufender CLI, nur im Container getestet |
| AC-14 | bestanden (simuliert) | Live: Vorschlag A-105 entsteht beim Tippen → `held/user_active`, an der nächsten Aufgabengrenze genau ein Hinweis. Unit-Tests zusätzlich |

Ebenfalls umgesetzt: native Betriebsart (`COPILOT_DESKTOP=native`, im Container
getestet), Langfuse-Export, Korrektur-Endpunkt, Dashboard-Vertrag in `contracts/`.
Das Dashboard (`web/`) baut eine zweite Person ([HANDOFF-web.md](../HANDOFF-web.md)).

## Nachweise und Startpunkt

Pro Meilenstein bei der Abnahme festhalten: Datum, geprüfte Revision und
Image-Digest, Testfall, Ergebnis und offene Abweichungen. Bei Modellläufen die
relevante Sitzungs-/Trace-ID vermerken. Erwartete Ergebnisse bleiben beim Prüfer;
der Executor muss die sichtbare Demo-UI bedienen.

**Erster Arbeitsauftrag:** M0 lokal mit dem interaktiven Cua-Desktop durchführen.
Aus dem Repository-Root mit dem [bestehenden manuellen Startpfad](../README.md#manueller-linux-desktop-ohne-api-key)
beginnen: `uv run --env-file .env starter/openai_first_run.py --desktop`.
Dieser Start öffnet nur den Arbeitsdesktop; er belegt noch keine Aufzeichnung.
Die Recorder-Anbindung erst nach dem Eingabenachweis am gepinnten Image festlegen.
