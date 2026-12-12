# Lösungsideen

Alle Ideen sind Vorschläge. Die Einschätzung des Aufwands ist relativ und noch
nicht durch einen technischen Prototyp validiert.

## A. Task Copilot — Empfehlung

**Versprechen:** „Ich sehe den nächsten sinnvollen Schritt und kann ihn übernehmen.“

Beispiel Einkauf: Die Person prüft eine Anfrage. Nach dem Prüfen der relevanten
Informationen erscheint ein kleiner Hinweis:

> Der bevorzugte Lieferant ist inaktiv. Soll ich diese Anfrage in die
> Lieferantenprüfung geben?

Aktionen: **Übernehmen**, **Anders entscheiden**, **Später**.
Die Begründung zeigt Fakten und eine zuvor bestätigte Fachregel.
Ohne diese Regel fragt der Agent nach, statt das Ziel zu behaupten.

Nach Übernahme führt er die Aktion sichtbar aus und zeigt die gespeicherte Queue.
Während einer Eingabe oder nach „Später“ erscheint kein weiterer Hinweis für
denselben unveränderten Entscheidungspunkt.

**Stärke:** Timing, Urteil und echte Computer-Use-Ausführung sind in einer kurzen
Demo gemeinsam sichtbar. Der Einkaufs-Starter liefert bereits einen engen Ablauf.

**Schwierigkeit:** Ein guter Hinweis braucht erkennbare Arbeitsphasen und eine
saubere Übergabe zwischen Person und Agent.

## B. Teach Once — aus Korrekturen Vorschläge für Regeln machen

**Versprechen:** „Erkläre die Ausnahme einmal; beim nächsten passenden Fall erinnere ich dich.“

Die Person korrigiert eine Entscheidung mit Begründung. Der Agent schlägt eine
explizite Regel mit Geltungsbereich vor. Erst nach Bestätigung darf sie auf weitere
Fälle angewandt werden.

**Stärke:** Zeigt Anpassung an die Arbeitsweise einer Person.

**Schwierigkeit:** Zwei ähnliche Klickabläufe beweisen keine allgemeine Fachregel.
Regeln können kollidieren oder nur für einen Einzelfall gelten.

**Einordnung:** Gute Erweiterung von A, aber nicht Teil des ersten MVP.
Zunächst nur fallbezogene Antworten verwenden.

## C. Follow-up Copilot — Zusagen in nächste Schritte übersetzen

**Versprechen:** „Ich verliere keine Zusage und erinnere nicht zum falschen Zeitpunkt.“

Der Agent liest eine Kundenantwort. Bei klarem Zahlungstermin schlägt er gemäß
vereinbarter Policy ein Follow-up vor; bei vager Aussage einen Erinnerungsentwurf
oder eine gezielte Rückfrage. Er speichert nur in der lokalen Übungsoberfläche.

**Stärke:** Leicht verständlicher Nutzen; vorhandene Browseroberfläche und zwei
Beispiele ermöglichen einen schmalen Einstieg.

**Schwierigkeit:** Datumsinterpretation, Tonalität und fachliche Regeln müssen
explizit sein. Nur Text zu erzeugen wäre noch keine überzeugende Computer-Use-Demo.

## Abwägung

| Idee | Nutzen schnell erklärbar | Eigener Schwerpunkt | Relativer Aufwand |
|---|---|---|---|
| A: Task Copilot | Hoch | Timing und kontrollierte Übergabe | Mittel |
| B: Teach Once | Hoch | Bestätigtes Lernen aus Korrekturen | Hoch |
| C: Follow-up Copilot | Hoch | Kontextabhängige nächste Schritte | Niedrig bis mittel |

## Empfohlener Schnitt

**A als Produkterfahrung, Einkaufs-Routing als erster Workflow.**

Das nutzt den vorhandenen Desktop-Pfad und hält die Aktionen klein genug, um
Timing und Vertrauen sichtbar zu gestalten. Falls Desktop-Betrieb zu viel
Hackathon-Zeit verbraucht, ist C eine alternative erste Vertikale; diesen Wechsel
früh und bewusst entscheiden.

Nicht gleichzeitig Einkauf, Rechnungen und beliebige Desktop-Apps unterstützen.
Der erste Beweis ist ein durchgängiger guter Arbeitsmoment, kein universeller Assistent.

