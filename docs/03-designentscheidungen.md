# Designentscheidungen

## Status und Richtungswechsel

**12. Dezember 2026:** Die Nutzervorgabe ersetzt die bisherige Empfehlung
„Einkaufs-Routing“ durch Mustererkennung gespeicherter Action Chains.
Die alten Entscheidungs-IDs werden hier mit neuer Bedeutung für diese Richtung
verwendet; die früheren Einträge sind kein aktiver Implementierungsauftrag.

**Vorgegeben** = ausdrücklich vom Nutzer gewünscht.
**Vorschlag** = empfohlene Ausgestaltung, noch nicht beschlossen.
**Offen** = vor dem jeweiligen Umsetzungsschritt zu klären.
Keine Entscheidung ist bereits als implementiert oder verifiziert markiert.

## Produkt und Ablauf

| ID | Frage | Status | Entscheidung oder Empfehlung | Grund / Alternative |
|---|---|---|---|---|
| D01 | Was bauen wir? | Vorgegeben | Wiederkehrende Arbeit anhand gespeicherter Action Chains analysieren und automatisieren | Enger Anwendungsfall statt universeller Aufgabenagent |
| D02 | Was ist das Leitbeispiel? | Vorgegeben | Notepad → anderes Notepad → `a` hinzufügen → speichern | Einfach vorführbarer Ablauf mit sichtbarem Ergebnis |
| D03 | Welche Rolle hat das LLM? | Vorgegeben | Gespeicherte Chains auf Automatisierbarkeit analysieren | Interpretation der beobachteten Arbeit ist Kern des Produkts |
| D04 | Was bedeutet Textübertragung genau? | Offen | Vorschlag: ganzen Quelltext übernehmen, im Ziel ersetzen, `a` am Ende ergänzen | Auswahl/Zeile oder Anhängen sind andere Regeln; nicht stillschweigend mischen |
| D05 | Wann vorschlagen? | Vorschlag | Nach drei ähnlichen abgeschlossenen menschlichen Chains, am nächsten ruhigen Aufgabenübergang | Drei ist eine testbare Demo-Heuristik, kein statistischer Beweis |
| D06 | Was passiert nach einem Beispiel? | Vorschlag | Kandidat analysieren und intern speichern; noch keine wiederkehrende Routine behaupten | Optional später vom Nutzer aktiv abrufbar |
| D07 | Was übernimmt der MVP? | Vorschlag | Genau einen nächsten Durchlauf nach Vorschau und Bestätigung | Stapel- oder vollautomatischer Betrieb erst später |
| D08 | Wann still bleiben? | Vorschlag | Während Eingabe, unvollständiger Chain, Agentenausführung und nach „Später“ | Ablehnung für dieselbe Musterversion in dieser Sitzung unterdrückt Wiederholung |

## Aufzeichnung und Analyse

| ID | Frage | Status | Entscheidung oder Empfehlung | Grund / Alternative |
|---|---|---|---|---|
| D09 | Welche Umgebung? | Offen | Eine Umgebung wählen: vorhandener isolierter Desktop oder nativer Windows-Desktop | „Notepad“ legt noch keine Betriebssystemwahl fest; zwei Demo-Editoren wären gesondert zu kennzeichnen |
| D10 | Wie erfassen wir menschliche Arbeit? | Offen | Recorder für Eingaben, Fenster-/Dokumentkontext und ausgewählte Zustandsbilder erproben | Der bestehende Agenten-Starter zeichnet nicht automatisch menschliche Interaktion auf |
| D11 | Welche Aufzeichnung? | Vorschlag | Explizit gestartete Sitzung, auf die Demo-Editoren begrenzt | Vollständige Desktop-Daueraufzeichnung ist für den MVP unnötig |
| D12 | Wie speichern? | Vorschlag | Lokal: unveränderliche Ereignisfolge, versionierte Chains und versionierte Kandidaten | Kein Datenbankdienst für den ersten Prototyp nötig |
| D13 | Wie begrenzen wir eine Chain? | Vorschlag | Explizite Start-/Endmarkierung als Baseline; später bestätigtes Speichern als Endsignal | Pause allein beweist kein Aufgabenende; manuellen Marker in der Demo benennen |
| D14 | Wie erkennen wir Ähnlichkeit? | Vorschlag | Aktionen normalisieren, ähnliche Sequenzen gruppieren, dann LLM auf Beispiele anwenden | Koordinaten und konkrete Textwerte nicht als Musteridentität verwenden |
| D15 | Was bekommt das LLM? | Vorschlag | Fertige Chains mit Aktionsstruktur, relevanten Vor-/Nachzuständen und Beleg-IDs | Nicht für jeden Tastendruck eine neue Analyse; Bilder nur bei Kontextbedarf |
| D16 | Was liefert das LLM? | Vorschlag | Automatisierbarkeit, parametrisierte Schritte, Belege, Voraussetzungen und offene Fragen | Kein beliebiger ausführbarer Code und keine unbelegte Sicherheitsskala |
| D17 | Wie oft analysieren? | Vorschlag | Ein Auftrag je neuem vollständigem Chain-Stand; laufende Aufgaben bündeln | Ergebnis bei zwischenzeitlichem Kontextwechsel nicht direkt ausführen |
| D18 | Wie lernen wir aus Korrekturen? | Vorschlag | Korrigierter Kandidat bekommt neue Version; Rohbeobachtungen bleiben unverändert | Agentenläufe nicht als zusätzliche menschliche Evidenz zählen |

## Ausführung und Nachweis

| ID | Frage | Status | Entscheidung oder Empfehlung | Grund / Alternative |
|---|---|---|---|---|
| D19 | Wie steuern wir die Editoren? | Offen | Echte UI-Aktionen; stabile Fenster-/Dokumentidentität prüfen, Zustand nachlesen | Technologie nach kurzem Recorder-/Executor-Versuch auswählen; keine feste Koordinatenwiedergabe als Robustheitsnachweis |
| D20 | Was bindet die Freigabe? | Vorschlag | Musterversion, Quelle, Ziel, relevante Inhaltsstände und Speicherziel | Änderungen vor Ausführung machen die alte Vorschau ungültig |
| D21 | Was geschieht bei Nutzerinput? | Vorschlag | Agent pausiert; Zustand erneut erfassen und Übergabe neu klären | Keine konkurrierenden Eingaben in denselben Editor |
| D22 | Wie prüfen wir Erfolg? | Vorschlag | Exakter Zieltext und Speicherung in der erwarteten Datei, Quelle unverändert | Sichtbarer Text allein beweist keinen erfolgreichen Save |
| D23 | Was bei einem Fehler? | Vorschlag | Teilzustand zeigen und anhalten; vor Wiederholung prüfen, ob Einfügen/Anhängen bereits erfolgte | Blindes Wiederholen könnte ein zweites `a` erzeugen |
| D24 | Was speichern wir langfristig? | Offen | Vorschlag: Chains lokal bis explizitem Löschen; Ausführung erst nach neuer Kontextprüfung | Aufbewahrung, Bilder und eventuell an ein Modell gesendete Inhalte vor Implementierung festlegen |

## Wichtige Abwägungen

### Allgemeine Idee, enger erster Beweis

Die Architektur soll Chains statt eines fest codierten Notepad-Ablaufs analysieren.
Der Executor darf zunächst nur die benötigten Editor-Aktionen unterstützen.
„Das LLM erkennt ein Muster“ und „wir können dieses Muster ausführen“ sind
unterschiedliche Aussagen und müssen getrennt angezeigt werden.

### Semantik vor Replay

`Quelle lesen → Ziel setzen → "a" anhängen → Ziel speichern` bleibt bei neuem Text
gleich. Dieselben Koordinaten und Tastendrücke können dagegen in einem anderen
Fenster etwas völlig anderes auslösen. Kontextprüfungen gehören deshalb zur Ausführung.

### Speichern ist Teil der Aufgabe

Ein Shortcut ist zunächst ein Save-Versuch. Unbenannte Dokumente, Dialoge,
abweichende Pfade und ungespeicherte Änderungen sind eigene Zustände.
Für die erste Demo empfehlen wir bereits benannte Testdateien.

## Vor der Umsetzung zu klären

1. D04: Auswahl oder Ganztext; anhängen oder ersetzen; genaue Position des `a`.
2. D09/D10/D19: Desktop, Recorder und UI-Steuerung durch technischen Versuch festlegen.
3. D22: Welche Beobachtung belegt die Speicherung? Für die lokale Demo empfehlen
   wir zusätzlich einen unabhängigen Dateivergleich.
4. D24: Welche gespeicherten Text-/Bilddaten gehen an welches Modell?

Zeitbudget und Teamgröße bestimmen danach die Umsetzungstiefe, nicht das
Produktversprechen.
