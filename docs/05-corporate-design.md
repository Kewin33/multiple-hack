# Corporate Design und Demo-UX

**Status: Designentwurf für die Umsetzung.** Arbeitsname: Workflow Copilot.
Verhalten und Abnahme: [Einstieg](README.md).

## Richtung

**Ruhig, präzise, nachvollziehbar.** Sichtbar trennen: beobachtet, vermutet,
bestätigt, freigegeben und erfolgreich geprüft.

Der angeforderte UI/UX-Pro-Max-Skill wurde ausgeführt. Seine Empfehlung für
„desktop automation observability dashboard“ war eine kompakte Anwendungshülle
mit Sidebar, filterbarer Liste und Detailpanel sowie technischer dunkler Farbwelt
und Fira Sans/Fira Code. Diese Richtung wird übernommen, dekoratives Glühen und
große Marketingflächen zugunsten der Lesbarkeit weggelassen.

Radix UI Primitives sind gesetzt. Design-Tokens und fachliche Zustände zentral
definieren; keine unterschiedlichen Dialog-/Button-Systeme pro Seite.

## Tokens

Erster konsistenter Modus: dunkle Oberfläche. Light Mode ist optional später.

| Token | Farbe | Zweck |
|---|---|---|
| `background` | `#020617` | Hintergrund |
| `surface` | `#0F172A` | Karten und Sidebar |
| `surface-raised` | `#1E293B` | Dialoge und erhöhte Panels |
| `text-primary` | `#F8FAFC` | Haupttext |
| `text-secondary` | `#94A3B8` | Ergänzungen |
| `border-subtle` | `#334155` | dekorative Trennung |
| `border-control` | `#64748B` | erkennbare Eingabegrenze |
| `accent` | `#60A5FA` | primäre Aktion |
| `on-accent` | `#020617` | Text auf primärem Button |
| `success` | `#4ADE80` | verifiziertes Ergebnis |
| `warning` | `#FBBF24` | Rückfrage / Unsicherheit |
| `danger` | `#F87171` | Fehler / Abbruch |
| `focus-ring` | `#93C5FD` | Tastaturfokus |

Statusfarbe immer mit Text/Icon. Kein Erfolgsgrün allein für „KI hat etwas erkannt“.
Kontrast bei Umsetzung je Kombination prüfen: Text mindestens 4,5:1,
große Schrift und relevante UI-Grenzen/Fokus mindestens 3:1.

- Fira Sans für UI, Fallback `system-ui`; Fira Code für IDs/Zeitstempel,
  Fallback `monospace`. Fonts nach Lizenzprüfung lokal ausliefern.
- Fließtext 16 px / 1,5; Tabellen 14 px / 1,45; Nebeninformationen mindestens 12 px.
- Titel 28–32 px, Abschnitt 20 px, Kartenüberschrift 16–18 px.
- 4-px-Abstandsraster: 4, 8, 12, 16, 24, 32; Panel-Innenabstand 16–24.
- Radien 8 px für Controls, 12 px für Karten; zurückhaltende Schatten.
- Interaktive Ziele mindestens 44 × 44 px.
- Kurze Übergänge 120–180 ms; reduzierte Bewegung respektieren, kein Dauerpulsieren.
- Einheitliche SVG-Icons; wichtige Aktionen zusätzlich beschriften.

## Anwendungshülle

**Zwei klar benannte Oberflächen:** Host-Dashboard für Copilot-Bedienung und
interaktiver Cua-Viewer für den Linux-Desktop. Demo-Fenster laufen in Chromium
im Gast, nicht neben dem Viewer im Host-Browser. Das Dashboard zeigt eine Aktion
„Linux-Desktop öffnen“; ein eingebetteter Viewer ist erst nach Prüfung der
Viewer-Integration vorgesehen, nicht stillschweigend vorausgesetzt.

Navigation: **Live**, **Workflows**, **Vorschläge**, **Ausführungen**, **Demos**.
Desktop: Sidebar etwa 224 px, Statusleiste, Liste/Timeline und Detailpanel.
Unter etwa 1100 px Detail separat öffnen; schmale Ansichten einspaltig.
Keine seitliche Gesamtseiten-Scrollpflicht; breite Tabellen bekommen eigenen
benannten Scrollbereich.

Statusleiste zeigt Linux-Container/Display, Viewer, Recorder, Gemini-Verbindung,
aktiven Lauf und Budget/Speicher. „Desktop getrennt“ ist ein anderer Zustand
als „Gemini getrennt“. Ziel-Desktop und Sitzung sind bei jeder Freigabe sichtbar.
Live-Timeline zeigt Zeit, App und Herkunft Mensch/Agent/Unbekannt.
Auto-Follow abschaltbar; beim Lesen älterer Einträge keine erzwungenen Sprünge.
Frames als ausgewählte Vorschau, keine ungefilterte Bilderwand.
„Bild gesendet“ und „Modellantwort erhalten“ unterscheiden; keine erfundenen
Fortschrittsprozente.

Workflow-Detail: Absicht mit Herkunft, Version, Schritte, Parameter und Belege.
Drei Confidence-Anzeigen als niedrig/mittel/hoch mit Begründung statt
scheinpräziser Prozentwerte.

## Rückfrage und Approval

Hinweis im Linux-Desktop bzw. Viewer-Bereich:
„Wiederkehrender Ablauf erkannt — Vorschlag im Copilot-Dashboard ansehen“.
Er erscheint nur an Aufgabengrenzen nach der
[Melde-Regel](README.md#wann-der-copilot-sich-meldet--und-wann-er-still-bleibt).
Zurückgehaltene Vorschläge zeigt das Dashboard mit Grund in gedämpfter Farbe
(„Zurückgehalten: Nutzer tippt“), damit die Zurückhaltung sichtbar wird.
Kein Fokusdiebstahl, keine Freigabe durch bloßes Öffnen. Keine Abhängigkeit von
Windows-Toast-APIs. Gast-Hinweisbrücke gesondert integrieren; Dashboard-Banner
und Vorschlagszähler funktionieren unabhängig davon.
Eine Linux-Desktop-Meldung öffnet nicht automatisch den Host-Browser:
Host-Navigation nur über eine explizite Viewer-/Dashboard-Integration.

Radix-basierte Vorschau:

1. Was passiert konkret?
2. Welche Quelle, welches Ziel, welcher Datensatz?
3. Welche Felder/Kategorie ändern sich?
4. Welche Regel und Belege stützen den Vorschlag?
5. **Diesen Durchlauf ausführen**, **Korrigieren**, **Später**, **Ablehnen**.

Keine voreingestellte Dauerfreigabe. Veraltete Vorschau sichtbar sperren.
Doppelklickschutz zusätzlich zur Backend-Idempotenz.
Während Ausführung Schrittstatus und **Stoppen**; danach geprüft erfolgreich,
fehlgeschlagen, pausiert oder Ergebnis unbestätigt.

Rückfrage konkret, z. B. „Wenn Rechnung und Login betroffen sind: Welches Team
hat Vorrang?“ Auswahl plus Freitext, keine als bestätigt vorausgewählte Antwort.
Neue Regel und ihre Version anschließend anzeigen.

## Die zwei Demo-Oberflächen

### A — Anfrageeingang und CRM

Anfrageeingang mit Absender, Firma, Betreff, Status und lesbarer Nachricht.
Zweites Chromium-Fenster im Linux-Gast mit glaubwürdigem CRM-Formular und
gespeicherten Entwürfen. Beide über den interaktiven Viewer bedienbar.
Speicherbestätigung enthält Entwurfs-ID und wiederaufrufbaren Datensatz.
Verschiedene Textlängen und fehlende Angaben berücksichtigen.
Normales manuelles Arbeiten muss vollständig möglich sein.

### B — Support Desk

Queue mit Betreff, Vorschau und Bearbeitungsstatus. Detail mit vollständigem Text,
bisheriger Kategorie und Zuordnungsauswahl. Gespeicherte Änderung sichtbar bestätigen.
Mehrdeutige Tickets sind sinnvolle fachliche Beispiele, keine künstlichen Fehlerdialoge.
Auch diese Demo läuft im Gast-Chromium und wird über denselben Desktop-Pfad bedient.

### Demo-Steuerung

Separater Copilot-Bereich für Szenario öffnen, synthetische Daten zurücksetzen,
Gedächtnis separat zurücksetzen und Nachweise ansehen.
Manuelle Demonstration, Modellanalyse, Agentenausführung und Testauswertung
sichtbar unterscheiden. Reset-/Prüfaktionen sind nicht Teil des erlernten Workflows.

## Zugänglichkeit und visuelle Abnahme

- Radix Dialog/Tabs/Tooltip gezielt nutzen; Labels und fachliche Zustandsmeldungen
  bleiben explizite Aufgaben der Anwendung.
- Vollständige Tastaturbedienung, sichtbarer Fokus und Rückkehr zum Auslöser.
- Ankommender Enter-Tastendruck darf nicht versehentlich einen neuen Approval bestätigen.
- Wichtige Änderungen mit Live-Regionen melden, nicht jeden Frame-Zähler.
- Leere Listen, lange Texte, Laden, Offline- und Fehlerzustände gestalten.
- 100 % und 200 % Zoom prüfen; Bedienung nicht nur über Hover ermöglichen.
- Viewer-Skalierung und Gast-Auflösung separat prüfen; keine Host-Pixel als
  Gast-Klickkoordinaten verwenden. Tastaturfokus zwischen Viewer und Dashboard
  nachvollziehbar wechseln; Hotkeys dürfen nicht versehentlich den Host bedienen.
- UI-Abnahme umfasst echte Belege, Rückfragen, verständliche Vorschau, Speicherung,
  Ablehnung und Unterbrechung — nicht nur einen schönen Screenshot.

### Rückgängig per Tastatur

Strg+Umschalt+Z verwirft einen angezeigten Vorschlag für den Datensatz oder
fordert den Abbruch eines aktiven Laufs an. In CRM und Support Desk gibt es
dafür keine zusätzliche Schaltfläche. Nach einem vom Agenten ausgelösten
Speichern kann die Person auf der Bestätigungsseite den letzten Entwurf
entfernen bzw. die vorherige Ticketkategorie wiederherstellen. Die Demo-App
gleicht die auslösende Eingabe mit der Zuordnung des Recorders ab. Manuelle
und nicht zuordenbare Eingaben bleiben unverändert. Erneutes Speichern in
derselben App, Neustart und Reset machen die vorherige Rücknahme ungültig.

### Getrennte Vorschlagszeiten

Unter Preferences → General werden die Wartezeiten für Workflows und
Textvervollständigung getrennt gespeichert. Die beiden Schalter „Continuously record and suggest“ und „Autocomplete suggestions“ liegen in
der Konsole unter Preferences → General und wirken direkt nach Bestätigung
durch das Backend. Die globale Pause und aktive Läufe unterdrücken Inline-Vorschläge.

Erste Umsetzung für die Testseiten im Browser. Nach mindestens drei Zeichen
wird die längste passende Wortfolge vor dem Feldende mit sichtbarem Text aus Fenstern desselben
Ursprungs gesucht. Beispiel im CRM bei sichtbarer Anfrage A-101 im Posteingang
und aktiver Vervollständigung im Feld Firma „Nord“ schreiben und warten.
Tab zweimal übernimmt die graue Ergänzung, Esc verwirft sie. Strg+Umschalt+Z
entfernt eine unveränderte Ergänzung im selben Feld. Keine dauerhafte
Indexierung, OCR oder semantische Vektorsuche in dieser Ausbaustufe.

### Spotlight und Tastenkürzel

Ein Klick auf den Punkt oder Alt+Umschalt+Leertaste öffnet Spotlight.
Doppelklick öffnet die Konsole. Manuelle Aufgaben bleiben bei pausierter
Aufzeichnung verfügbar. Unter Preferences → Shortcuts werden Tastenkürzel
geändert. Escape bleibt als zusätzliche Abbruchtaste aktiv.
Gelb signalisiert ausstehende Freigabe, Grün pulsiert nach Erfolg.

Spotlight öffnet die Eingabe mit 490 × 64 Pixeln am unteren rechten
Bildschirmrand. Erst nach dem Absenden wächst das Fenster nach oben.
„Recognized workflows“ zeigt erkannte Abläufe mit Status, abgeschlossenen
Beispielen und aufklappbaren Schritten unabhängig von offenen Vorschlägen.

### Workflow-Hinweis und lokale Textvorschau

Bei einem benachrichtigungsbereiten Vorschlag leuchtet der Punkt bernsteinfarben.
„Automate this workflow?“ führt über „Review steps“ zur Prüfung in der Konsole.
Die Freigabe bleibt separat. „Hide“ blendet den Hinweis aus.
Native X11-Textfelder mit AT-SPI erhalten eine graue Vorschau am Textende.
Tab zweimal übernimmt, Escape verwirft und Strg+Umschalt+Z entfernt die
unveränderte Ergänzung innerhalb von 30 Sekunden. Die Kürzel sind anpassbar.
Die Testseiten verwenden weiterhin ihre eigene Inline-Darstellung.

„Restart“ erzeugt Konsole und Punkt im laufenden Electron-Prozess neu.
Erst nach erfolgreichem Laden und Statusprüfung werden die alten Fenster
geschlossen. Die getrennte Backend-Sitzung und ihre Aufzeichnung bleiben
erhalten. Im CRM hat der sichtbare Text Vorrang. Bleibt der Inline-Hinweis
aus, kann die native Suche nach einer kurzen Wartezeit einspringen.
