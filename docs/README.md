# Workflow Copilot — Pitch und Bauplan

**Stand: 12.12.2026. Status: Planung, keine Implementierungszusage.**
Workflow Copilot ist ein Arbeitsname.

**Zielumgebung: Linux-X11-Desktop in zwei Betriebsarten** ([Details](01-architektur.md#betriebsarten-docker-und-nativ)):

- **Docker** (Windows-/macOS-Hosts, Demo): Cua-Linux-Container aus dem vorhandenen
  Starter. Der Nutzer arbeitet über den interaktiven Viewer; der Host-Desktop wird
  nicht aufgenommen oder gesteuert.
- **Nativ** (Linux-Rechner mit X11-Sitzung): derselbe Recorder, Executor und
  dasselbe Backend direkt auf dem eigenen Desktop, nur nach ausdrücklichem Start.

> Du arbeitest wie gewohnt. Der Copilot erkennt wiederkehrende Abläufe,
> versteht mit deiner Hilfe die Absicht und übernimmt den nächsten Durchlauf
> nach deiner Freigabe.

## Problem und Lösungsansatz

Menschen übertragen Daten zwischen Anwendungen und treffen immer wieder ähnliche
Entscheidungen. Makros verlangen vorab bekannte Abläufe; Chat-Assistenten verlangen
eine Beschreibung dessen, was der Nutzer gerade bereits gezeigt hat.

Unser Agent beobachtet PC-Nutzung als zeitgestempelten Strom aus Aktionen,
Anwendungskontext und geänderten Screenshots. Gemini erkennt ähnliche Folgen mit
wechselnden Eingaben: sinngemäß `für jeden Datensatz → gleiche Schritte`.
Die Wiederholung liefert eine Hypothese über Aufgabengrenzen. Sichtbare
Ergebniszustände, neue Datensätze, Appwechsel und Zeitabstände ergänzen sie.

`Beobachten → Wiederholung erkennen → relevante Belege speichern →
Absicht klären → konkreten Durchlauf vorschlagen → freigeben → ausführen → prüfen`

Gemini darf eine Absicht vermuten, muss Unsicherheit aber sichtbar lassen und
gezielt nachfragen. Wiederholung, Absicht und Ausführbarkeit werden getrennt
bewertet. Modell-Confidence ist zunächst eine unkalibrierte Einschätzung,
keine gemessene Erfolgswahrscheinlichkeit und niemals eine Freigabe.

## Dokumentationskarte

| Dokument | Inhalt |
|---|---|
| [Architektur](01-architektur.md) | Komponenten, UML, Datenfluss, Ordnerstruktur und Umsetzung |
| [Techstack](02-techstack.md) | Technologien, Langfuse Cloud, Konfiguration, Kosten |
| [API-Schnittstellen](03-api-schnittstellen.md) | Recorder, Gemini, HTTP/SSE, Freigabe und Desktop-Tools |
| [Datenbankstrukturen](04-datenbankstrukturen.md) | Gedächtnis, Tabellen, Beziehungen und Retention |
| [Corporate Design](05-corporate-design.md) | Radix UI, visuelle Identität, Dashboard und Demo-UX |
| [Recherche: Workflow-Erkennung](06-recherche-workflow-erkennung.md) | Papers, bestehende Lösungen, Eignung für den MVP und Vergleichstest |
| [Fahrplan und Meilensteine](07-meilensteine.md) | Baufolge, Abhängigkeiten, Blocker und überprüfbare Zwischenziele |
| [Hackathon-Briefing](hackathon-brief.md) | Ursprüngliche README der Veranstalter mit Startern und Datensätzen |

Diese Datei ist Einstieg, Entscheidungsregister und Abnahmevertrag.
Alle Planungsdokumente sind in [AGENTS.md](../AGENTS.md) eingebunden.

## Entscheidungen

„Bestätigt“ bezeichnet Nutzervorgaben; „Vorschlag“ bezeichnet noch nicht bestätigte
technische Ausgestaltung. Änderungen hier datieren und in den Fachdateien nachführen.

| Datum | Status | Entscheidung und Begründung |
|---|---|---|
| 12.12.2026 | Umgesetzt | Separater Browser-Zugriff über AT-SPI ohne Host-Aufzeichnung. Restart prüft beide neuen Fenster vor dem Austausch. |
| 12.12.2026 | Umgesetzt | Bernsteinfarbener Workflow-Hinweis mit separater Freigabe. Lokale OCR und Vektorsuche für historische Textvorschläge in zugänglichen nativen X11-Feldern. Einrichtung in docs/02-techstack.md. |
| 12.12.2026 | Umgesetzt | Spotlight startet in der Höhe des Punkts. Erkannte Abläufe sind unabhängig von Vorschlägen sichtbar. Kürzere Analyseintervalle und schnellere Agenteneingabe reduzieren Wartezeiten. |
| 12.12.2026 | Bestätigt | Spotlight öffnet manuelle Aufgaben unabhängig von der Aufzeichnung. Gemeinsame Freigabe sichtbarer Schritte reduziert Unterbrechungen. Geänderte Pläne benötigen eine neue Freigabe. Aufzeichnung und Autocomplete sind anfangs aktiv. |
| 12.12.2026 | Bestätigt | Getrennte Wartezeiten für Workflow-Hinweise und Inline-Vervollständigung. Der Autocomplete-Schalter in der Konsole lässt die Workflow-Erkennung aktiv. |
| 12.12.2026 | Bestätigt | Automatische Desktop-Wahl für den normalen Start. Linux nutzt X11 direkt ohne Docker, andere Systeme behalten Docker. Explizite Auswahl bleibt möglich. |
| 12.12.2026 | Bestätigt | Gesamten Linux-Desktop im Docker-Container beobachten; appübergreifend statt nur Browser |
| 12.12.2026 | Bestätigt | Aktionen, Screenshots, Apps und Zeitstempel gemeinsam für Wiederholungen verwenden |
| 12.12.2026 | Bestätigt | Confidence berücksichtigen; Absichten vermuten und bei Unsicherheit nachfragen |
| 12.12.2026 | Bestätigt | Identische Bilder vor Versand filtern; Gemini wählt dauerhaft relevante Daten aus |
| 12.12.2026 | Bestätigt | Freigabe je konkretem Durchlauf; dezente Benachrichtigung öffnet Vorschau |
| 12.12.2026 | Bestätigt | CLI mit Webinterface für Bedienung, Observability und Debugging |
| 12.12.2026 | Bestätigt | Radix UI und eigenes Corporate Design anhand des angeforderten UI/UX-Skills |
| 12.12.2026 | Bestätigt | Langfuse Cloud; auch ausgewählte Bildschirm-/Eingabeinhalte dürfen exportiert werden |
| 12.12.2026 | Bestätigt | Zwei sinnvolle Browser-Demos müssen funktionieren; sie begrenzen nicht den Produktscope |
| 12.12.2026 | Bestätigt | Kosten sparsam halten; optionales OpenAI nur bei begründetem Bedarf |
| 12.12.2026 | Bestätigt, korrigiert | Linux in Docker mit Cua als Desktop-Grundlage; die frühere Windows-Zielplattform war falsch |
| 12.12.2026 | Bestätigt | Zusätzlich native Betriebsart auf Linux-X11 ohne Docker; Docker bleibt für Windows-Hosts und die Demo. Gleiche Komponenten, austauschbares Desktop-Backend |
| 12.12.2026 | Vorschlag | Python-Orchestrierung auf dem Host, Recorder und Demo-Apps im Linux-Gast; SQLite und React-Webinterface |
| 12.12.2026 | Offen | Konkrete Kosten-/Speicherlimits und Pufferdauer; vor Langzeitbetrieb messen und festlegen |
| 12.12.2026 | Vorschlag | Lokalen Sequenzvergleich plus Gemini gegen Gemini allein prüfen; [Recherche und Messplan](06-recherche-workflow-erkennung.md) |
| 12.12.2026 | Bestätigt | Melde-Regel „wann helfen, wann still“ als eigenes Abnahmekriterium (AC-14); Kernfrage des Briefings. Schwellenwerte sind Vorschlag |
| 12.12.2026 | Bestätigt | Kein Gemini Live: Audio wird nicht genutzt. Standard-Gemini-API mit Function Calling auf begrenzten Analysefenstern; einfacher, günstiger, besser nachvollziehbar |
| 12.12.2026 | Bestätigt | Beobachter-Modell standardmäßig OpenAI `gpt-6.2-astra` (Nutzerfreigabe: „OpenAI, wenn schneller“). Gemessen 2–9 s pro Analyse gegenüber 30–55 s mit Gemini 3.8 Flash. Gemini bleibt über `COPILOT_MODEL_PROVIDER=gemini` wählbar; kein automatischer Wechsel zwischen Anbietern |
| 12.12.2026 | Bestätigt | Langfuse Cloud angebunden; Schlüssel nur in der lokalen `.env`, Export pro Modellaufruf mit Sitzungs-ID geprüft |
| 12.12.2026 | Vorschlag | Mindestzahl menschlicher Episoden für aktive Workflows: 2 (`COPILOT_MIN_HUMAN_EPISODES`), damit die Demo kurz bleibt; Rückfragen und Kandidaten auch früher |

## Wann der Copilot sich meldet — und wann er still bleibt

Das Briefing fragt ausdrücklich, woran der Agent erkennt, wann Hilfe willkommen
ist. Derselbe Hinweis hilft **zwischen** zwei Aufgaben und stört **mitten** in einer.
Erkennen und Melden sind deshalb getrennt: Ein fertiger Vorschlag wird zunächst
**zurückgehalten** und nur an einer passenden Stelle angezeigt.

**Melden nur, wenn alles zutrifft:**

1. Es gibt einen konkreten, aktuellen Vorschlag (Workflow-Version, Datensatz, Vorschau).
2. Der Nutzer steht an einer **Aufgabengrenze**: Der vorige Durchlauf ist sichtbar
   abgeschlossen (z. B. „Entwurf gespeichert“), und der nächste Datensatz ist
   geöffnet oder als nächster in der Queue, aber noch nicht bearbeitet.
3. **Ruhe in der Eingabe:** Seit einigen Sekunden keine menschliche Tastatur-/Mauseingabe
   (Startwert 3 s), kein Textfeld mit ungespeicherten Änderungen im Fokus.
4. Keine Sperre aktiv (siehe unten) und kein anderer Hinweis sichtbar.

**Still bleiben, wenn eines zutrifft:**

- Mitten in einem Durchlauf: Formular halb ausgefüllt, Tippen, Ziehen, Dialog offen.
- Grenze, Herkunft oder Datensatz sind unsicher (`unknown`, Aufnahmelücke).
- Nach **„Später“**: dieselbe Vorschlagsversion in dieser Sitzung nicht erneut zeigen.
- Nach **„Ablehnen“**: erst wieder bei neuer Workflow-Version oder neuen Belegen.
- Ein angezeigter, unbeantworteter Hinweis wird für denselben Datensatz nicht wiederholt.
- Während ein freigegebener Lauf aktiv ist.

**Stufen:** Der Vorschlagszähler im Dashboard aktualisiert sich immer still.
Ein dezenter Hinweis im Linux-Desktop erscheint nur nach der Regel oben.
Niemals modal, kein Fokusdiebstahl, Hinweis verschwindet ohne Aktion.
Rückfragen zur Absicht folgen derselben Regel; sie dürfen im Dashboard warten.

**Wer entscheidet:** Gemini schlägt Episodengrenzen vor; ob gemeldet wird,
entscheidet eine deterministische Backend-Regel anhand der Recorder-Ereignisse.
So bleibt das Verhalten prüfbar und unabhängig von Modelllaune.

**Sichtbar machen:** Das Dashboard zeigt zurückgehaltene Vorschläge mit Grund,
z. B. „Zurückgehalten: Nutzer tippt in CRM-Formular“. In Demo A ist das ein
eigener Moment: Der Copilot hat den Ablauf erkannt, wartet während der dritten
Übertragung und meldet sich erst, wenn der Nutzer gespeichert und die nächste
Anfrage geöffnet hat.

## Verbindliche Demo-Ziele

Beide Szenarien nutzen denselben Recorder, Erkenner, Speicher, Freigabepfad und
Desktop-Executor wie andere Anwendungen. Ausschließlich synthetische Daten.
Die folgenden fachlichen Details bilden den vorgeschlagenen Abnahmevertrag.
Beide Browser-Demos laufen in Chromium **innerhalb desselben Linux-Containers**.
Der Host-Browser zeigt den interaktiven Cua-Viewer und das separate Copilot-Dashboard.
Der bisherige Watch-only-/Kiosk-Modus reicht für menschliche Demonstrationen nicht.

### A — Kundenanfragen in CRM-Entwürfe übertragen

**Nutzen:** wiederholtes Abtippen und Wechseln zwischen Eingang und CRM sparen.

Zwei Browserfenster: Anfrageeingang mit Nachrichtendetails und CRM mit den
Feldern Name, Firma, Anliegen sowie „Entwurf speichern“.
Der Nutzer überträgt mehrere unterschiedliche Anfragen manuell.
Gemini erkennt konstante Schritte und variable Inhalte. Bei einer neuen Anfrage
zeigt der Copilot eine konkrete Feldvorschau und übernimmt erst nach Freigabe.

Name, Firma und Anliegen werden aus der Quelle übernommen, nicht erfunden oder
ungefragt zusammengefasst. Fehlende Firma führt zur Rückfrage bzw. einer
explizit unvollständigen Vorschau. Es wird keine Nachricht versendet.

**Erfolg:** genau ein persistierter Entwurf mit korrekten Feldern, auch nach
Neuladen sichtbar; Quelle unverändert, keine Dublette.

### B — Supportanfragen nach einer geklärten Regel zuordnen

**Nutzen:** wiederkehrende Triage beschleunigen, ohne die Entscheidungsregel zu raten.

Browser-Demo „Support Desk“ mit Queue, Ticketdetail und Kategorien
Abrechnung, Technik und Vertragsänderung. Der Nutzer ordnet mehrere Tickets zu.
Ein mehrdeutiger Fall erwähnt etwa Rechnung und Loginfehler. Der Copilot fragt
nach der Prioritätsregel, speichert die Antwort und berücksichtigt sie bei einem
neuen Ticket. Vorschau zeigt Ticket, vorgeschlagene Kategorie, Regel und Belege.

**Erfolg:** begründete Rückfrage, persistierte Nutzerregel und richtige
gespeicherte Zuordnung eines neuen Falls nach Freigabe.

### Gemeinsame Abnahme

| ID | Nachweis |
|---|---|
| AC-01 | Mehrere reale menschliche Durchläufe belegen einen parametrisierten Workflow |
| AC-02 | Einzelbeispiel, Abbruch oder widersprüchliche Regel erzeugen keine unbelegte Sicherheit |
| AC-03 | Ohne Freigabe entstehen keine mutierenden Desktop-Tool-Aufrufe |
| AC-04 | Beide Demos funktionieren auf neuen Inhalten durch echte UI-Eingaben |
| AC-05 | Ablehnung, menschlicher Eingriff oder geänderter Datensatz verhindert unkontrolliertes Weiterlaufen |
| AC-06 | Neustart erhält Workflow-Versionen, bestätigte Absichten und Belege, startet aber keine alten Aktionen |
| AC-07 | Identische Bildbytes werden nicht erneut gesendet; kleine fachliche Änderungen bleiben sichtbar |
| AC-08 | Agentenaktionen erhöhen nicht die Zahl menschlicher Wiederholungen |
| AC-09 | Chromium-zu-nativem-Linux-Editor-Test im Container belegt den appübergreifenden Pfad |
| AC-10 | Modell-/Netzwerk-/Toolfehler werden sichtbar; unbestätigte Ergebnisse gelten nicht als Erfolg |
| AC-11 | Container-Neuanlage erhält Host-Gedächtnis und Demo-Daten, invalidiert aber alte Display-/Fensterbindungen |
| AC-12 | Viewer-Eingaben und Agentenaktionen bleiben unterscheidbar; gleichzeitiger menschlicher Eingriff pausiert den Agenten |
| AC-13 | Docker: Host-Eingaben außerhalb des Viewers werden weder aufgezeichnet noch durch den Agenten gesteuert. Nativ: Aufnahme nur nach ausdrücklichem Start, sichtbar und jederzeit pausierbar |
| AC-14 | Während eines laufenden menschlichen Durchlaufs erscheint kein Hinweis; an der nächsten Aufgabengrenze genau einmal; nach „Später“/„Ablehnen“ kein erneuter Hinweis für dieselbe Version bzw. denselben Datensatz ([Melde-Regel](#wann-der-copilot-sich-meldet--und-wann-er-still-bleibt)) |

Ist-Stand je Kriterium (mit simulierten menschlichen Eingaben): [Fahrplan, Ist-Stand der Abnahme](07-meilensteine.md#ist-stand-der-abnahme-12122026-branch-featbackend-mvp).
Die Abnahme mit einer echten Person im Viewer steht für alle Kriterien noch aus. Die Erkennung darf keine versteckten
Testfall-IDs oder erwarteten Kategorien aus Fixtures verwenden. Testharness darf
Ergebnisse unabhängig über Datenbank/DOM prüfen; der Agent darf darüber keine
UI-Bedienung abkürzen. Mehrere Läufe mit variierenden Texten und Fensterpositionen
sowie negative Fälle prüfen; keine Generalisierbarkeit aus einer Demo behaupten.

## Machbarkeit und Ist-Zustand

Ein fokussierter MVP ist realistisch. Beliebige zuverlässige PC-Automatisierung
ist anspruchsvoller: Aufgabenabschluss, implizite Regeln, Fensterfokus,
Unterbrechungen und Ergebnisprüfung bleiben die Hauptschwierigkeiten.

**Implementiert (Branch `feat/backend-mvp`, Stand 12.12.2026):**

- Gast-Recorder mit Herkunft (XInput2 + Dispatch-Marker, M0), Capture mit
  normalisierter Aktionskette, Bild-Deduplizierung und Accessibility-Zielen
- Gast-Demo-Server mit Anfrageeingang, CRM und Support Desk (synthetische Daten)
- Beobachter über zustandslose Modellaufrufe mit Meldewerkzeugen (Standard OpenAI,
  Gemini wählbar), Workflow-Gedächtnis mit Versionen, Regeln und Belegen
- Melde-Gate, Freigabe je Durchlauf mit Idempotenz, Executor mit sichtbaren
  UI-Eingaben und Ergebnisprüfung, FastAPI/SSE, CLI `uv run python -m copilot`
- native Betriebsart (`COPILOT_DESKTOP=native`, nur im Container getestet),
  abgeleitetes Image mit Mousepad (`docker/Dockerfile`, `COPILOT_IMAGE`)
- Dashboard in `web/` (zweite Person, [HANDOFF-web.md](../HANDOFF-web.md)), Vertrag in `contracts/`

**Bekannte Grenzen:** Umlaute gehen beim Tippen über den Cua-Viewer verloren
(Eingabeweg von Cua, nicht der Recorder). Chromium liefert keine Feldwerte über
Accessibility; geprüft wird deshalb das gespeicherte Ergebnis. Tippt ein Mensch
während einer Agenten-Texteingabe genau die erwartete Taste, zählt sie als Agent.

[starter/openai_first_run.py](../starter/openai_first_run.py) bleibt die Grundlage
für Image-Digest und Viewer-Muster. [Rework](../Rework/README.md) ist ein separater
Windows-Prototyp und nur Referenz; seine Tests belegen keine Linux-Kompatibilität.
