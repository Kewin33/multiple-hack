# MVP und Demo

**Status:** Planungsentwurf für die gewählte Action-Chain-Richtung.
Die Ergebnisbeispiele setzen die noch zu bestätigende Textsemantik aus
[Lösungsideen](02-loesungsideen.md) voraus.

## Umsetzung in vertikalen Schritten

### 1. Aufzeichnung technisch beweisen

- Einen Desktop und zwei Editor-Dokumente auswählen.
- Menschlichen Ablauf inklusive Fensterwechsel, Kopieren, Einfügen, `a` und
  Save-Versuch mit geordneten Ereignissen und Zustandsbelegen erfassen.
- Recorder für menschliche Eingabe und Executor für Agenteneingabe getrennt prüfen.
- Noch offene Text- und Speichersemantik vor schreibender Ausführung festlegen.

**Ergebnis:** Eine tatsächlich aufgezeichnete Chain, nicht eine handgeschriebene
Liste, die als Aufnahme präsentiert wird.

### 2. Chain speichern und wieder einlesen

- Sitzung explizit starten/beenden; Chain zunächst manuell abgrenzen.
- Rohereignisse und normalisierte Aktionen mit gemeinsamen Beleg-IDs speichern.
- Nach Neustart dieselbe Chain laden können.
- Unvollständige Aufnahmen und fehlende Zustandsbelege markieren.

**Ergebnis:** Persistierte, nachvollziehbare Eingabe für die Analyse.

### 3. LLM-Analyse ohne Ausführung

- Drei menschliche Durchläufe mit unterschiedlichen Texten sammeln.
- Ähnliche Aktionsfolgen gruppieren und dem LLM die gespeicherten Chains geben.
- Strukturierte Ausgabe prüfen: Muster, Variablen, Transformation, Belege,
  Voraussetzungen, offene Fragen und Ausführbarkeit.
- Gegenbeispiele mit fehlendem Save oder wechselndem Suffix hinzufügen.

**Ergebnis:** Belegter Automatisierungsvorschlag oder begründete Rückfrage;
eine Analyse kann keine UI-Aktion direkt auslösen.

### 4. Vorschlag und einen neuen Durchlauf verbinden

- Hinweis an einer Aufgabengrenze zeigen.
- Konkrete Quelle/Zieldatei und Vorschau darstellen.
- Bestätigten Plan mit bisher ungesehenem Quelltext über die UI ausführen.
- Zieltext und gespeicherte Datei prüfen; Status sichtbar melden.

**Ergebnis:** Beobachtete Routine funktioniert für eine neue Eingabe.

### 5. Timing und Unterbrechung abschließen

- Keine Hinweise während Eingaben; „Später“ respektieren.
- Bei Fenster-, Dokument- oder Inhaltswechsel Vorschau invalidieren.
- Bei Nutzereingabe pausieren.
- Bei unklarem Save-Zustand anhalten statt Erfolg behaupten oder blind wiederholen.
- Agenteneingaben aus der menschlichen Muster-Evidenz ausschließen.

**Ergebnis:** Nicht nur der Happy Path, sondern auch Stillbleiben und Abbruch
sind reproduzierbar demonstrierbar.

## Abnahmekriterien

Alle Kriterien sind **erforderlich**; Status derzeit **ungeprüft**.
Ausführungstests verwenden ausschließlich synthetische, zurücksetzbare Testdateien.

| ID | Ausgangslage und Auslöser | Erwartetes Ergebnis / auszuschließender Effekt | Nachweis |
|---|---|---|---|
| AC-001 | Mensch führt die Notepad-Routine aus und beendet die Aufnahme | Ereignisreihenfolge und Quell-/Zielkontext sind gespeichert; Reload erhält IDs und Inhalte | Aufnahmeprotokoll und Persistenztest |
| AC-002 | Drei vergleichbare menschliche Chains mit verschiedenen Texten werden analysiert | Kandidat referenziert echte Belege, parametrisiert den Text und schlägt `a` als Suffix vor; nicht bloß Replay eines festen Texts | Schema-/Referenzprüfung plus Review gegen die Aufnahmen |
| AC-003 | Erst eine Chain oder widersprüchliche Suffixe liegen vor | Kein unbelegter Wiederholungsnachweis; Widerspruch wird als Variable oder offene Frage behandelt, nicht still vereinheitlicht | Gegenbeispiel-Suite und Prüfung der Modellantwort |
| AC-004 | Kandidat ist bereit, Person tippt oder wählt „Später“ | Kein Hinweis während Eingabe; keine Wiederholung derselben Musterversion nach „Später“ in dieser Sitzung; keine Ausführung | Ereignislog und manuelle UX-Prüfung |
| AC-005 | Bestätigtes Rezept, neue Quelle `Mond`, erwartetes Ziel gebunden | Ziel enthält und speichert exakt `Monda`; Quelle unverändert; kein zweites `a` | Reale UI-Ausführung, unabhängiger Vergleich beider Dateien |
| AC-006 | Vor/während Ausführung ändert sich Kontext, Person greift ein oder Save scheitert | Alte Freigabe verfällt beziehungsweise Ausführung pausiert; Teilzustand sichtbar; kein falscher Erfolg und kein blindes Wiederholen | Gezielte Unterbrechungs-/Fehlerfälle mit Vor-/Nachzuständen |
| AC-007 | Agentendurchlauf wird aufgezeichnet oder eine Chain hat fehlende Belege | Agentenlauf erhöht nicht menschliche Wiederholungszahl; unbelegte Aktionen machen den Kandidaten nicht ausführbar | Herkunfts-/Validierungstest und negative Fixtures |

## Messgrößen

- Mustererkennung: passende Vorschläge und Fehlalarme in einer benannten Positiv-/
  Negativ-Suite; Anzahl der geprüften Fälle immer mitberichten.
- Generalisierung: neue Quelltexte, mehrzeiliger Text und Text, der bereits auf `a`
  endet. Unter der vorgeschlagenen Regel wird auch dort genau ein weiteres `a` ergänzt.
- Ergebnis: Anteil der Durchläufe mit exakt richtigem Text und nachgewiesenem Save.
- Timing: Hinweise während aktiver Eingabe und nach Zurückstellung.
- Aufwand: Zeit vom Chain-Abschluss bis zum Vorschlag, Modellaufrufe und
  manuelle Eingaben vor/nach Übernahme.

Noch keine gemessenen Werte oder garantierten Latenzen vorhanden.
LLM-Analyse auf denselben Fixtures mehrfach prüfen und Streuung dokumentieren.

## Demo-Story — etwa drei Minuten

1. **Vormachen:** Die Person kopiert `Haus`, ergänzt `a`, speichert.
2. **Wiederholen:** Dasselbe mit `Baum` und `Buch`; gespeicherte Chains erscheinen
   in einer kleinen Verlaufsliste. Ein manueller Aufnahme-Endmarker bleibt sichtbar.
3. **Erkennen:** Das LLM liefert den Vorschlag mit drei Belegen.
4. **Passender Moment:** Erst nach Abschluss erscheint die Übernahmekarte.
5. **Generalisieren:** Die Person öffnet den neuen Quelltext `Mond`, bestätigt
   Ziel und Vorschau. Der Agent führt die Routine aus; gespeichert steht `Monda`.
6. **Kontrolle zeigen:** Bei falschem Ziel oder Eingriff hält er an;
   alternativ „Später“ wählen und sichtbar weiterarbeiten.

Falls Aufzeichnungen vorab vorbereitet sind, diesen Teil als aufgezeichnet
kennzeichnen. Live-Analyse, Live-Ausführung und Replay nicht vermischen.

## Offene Rahmenbedingungen

Hackathon-Zeit, Teamgröße, Demo-Rechner, Modellzugang und Präsentationssprache.
Die technische Auswahl folgt dem ersten Recorder-/Executor-Versuch; eine echte
Desktop-Demo nicht stillschweigend durch eine Browser-Simulation ersetzen.
