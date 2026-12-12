# MVP und Demo

Dieser Plan setzt die vorgeschlagene Richtung „Task Copilot für Einkauf“ voraus.
Er startet erst nach Bestätigung der wesentlichen Entscheidungen D01–D08.
Zeitbudget und Teamgröße sind noch unbekannt; deshalb Reihenfolge statt erfundener Termine.

## MVP-Umfang

- Eine Übungsoberfläche, ein Workflow, ein aktiver Fall.
- Sichtbare Fakten lesen und eine explizite Demo-Policy anwenden.
- Kontextabhängigen Hinweis oder gezielte Rückfrage anzeigen.
- Übernehmen, korrigieren und zurückstellen.
- Eine bestätigte Routing-Aktion ausführen und Ergebnis verifizieren.
- Abbruch und Fallwechsel korrekt behandeln.

Später: dauerhaftes Lernen, mehrere Apps, Sprachsteuerung, umfangreiche
Workflow-Erkennung und autonome Stapelverarbeitung.

## Umsetzung in überprüfbaren Schritten

### 1. Grundpfad und Fachregeln festlegen

- Desktop-Starter und vorhandene Fälle auf dem Demo-Rechner prüfen.
- Replay und Live-Ausführung getrennt prüfen und kennzeichnen.
- Ziel-Queue für jede Fallklasse fachlich festlegen.
- Bei technischem Blocker früh über den Browser-Pfad entscheiden.

**Fertig, wenn:** Ein Fall lässt sich durchgängig lesen, routen und verifizieren;
die Demo-Policy und die Umgebungsentscheidung sind dokumentiert.

### 2. Zuerst eine vollständige Übergabe

- Einen bekannten Fall lesen.
- Vorschlag mit Fakten, Ziel-Queue und Fall-ID zeigen.
- Bestätigung erfassen, Aktion ausführen, Ergebnis zurücklesen.

**Fertig, wenn:** Die Person den Fall nicht neu erklären muss und das Ergebnis
in der Arbeitsoberfläche sichtbar ist.

### 3. Timing ergänzen

- Erkennbare Prüfschritte und aktive Eingabe als Signale nutzen.
- Hinweis nur für einen passenden, stabilen Kontext anzeigen.
- „Später“ unterdrückt Wiederholungen im selben Kontext.
- Signale, die nur die Demo-App liefert, ausdrücklich als solche dokumentieren;
  keine allgemeine Desktop-Erkennung behaupten.

**Fertig, wenn:** Sowohl ein hilfreicher Hinweis als auch bewusstes Stillbleiben
reproduzierbar demonstriert werden können.

### 4. Mehrdeutigkeit und Unterbrechungen

- Fehlende Policy gezielt erfragen.
- Korrektur nur auf den freigegebenen Fall anwenden.
- Veraltete Vorschläge bei Fallwechsel verwerfen.
- Bei unklarem Ausführungsergebnis anhalten und den Zustand anzeigen.

**Fertig, wenn:** Die Szenarien unten bestehen.

### 5. Demo stabilisieren

- Synthetische Fälle und Ausgangszustände reproduzierbar zurücksetzen.
- Ereignisse und Ergebnisse für die Abnahme erfassen.
- Live-Probe durchführen; Replay-Fallback klar beschriften.
- README-Startanweisungen an die tatsächlich gebaute Lösung anpassen.

## Vorgeschlagene Abnahmeszenarien

| Szenario | Erwartung |
|---|---|
| Einfacher Fall mit vollständiger Policy | Richtiger Vorschlag mit sichtbaren Fakten |
| Person arbeitet noch aktiv | Kein störender Hinweis und keine Agentenklicks |
| Hinweis wird zurückgestellt | Keine Wiederholung im unveränderten Kontext |
| Lieferantenregel fehlt | Konkrete Frage statt erfundener Queue |
| Budget- und Lieferantenregel kollidieren | Priorität aus Policy anwenden oder gezielt nachfragen |
| Person korrigiert den Vorschlag | Nur korrigierte, bestätigte Aktion ausführen |
| Fallwechsel vor Ausführung | Alte Freigabe wird ungültig |
| Person übernimmt während Ausführung | Agent pausiert; keine konkurrierenden Folgeaktionen |
| Klick liefert keinen eindeutigen Beleg | Neu beobachten, keine blinde Wiederholung, kein falscher Erfolg |
| Erfolgreiches Routing | Fall-ID und gespeicherte Queue stimmen mit der Freigabe überein |

Für jeden Lauf erfassen: erwartete Aktion, beobachtete Aktion, Anzahl Hinweise,
Anzahl Rückfragen, Zeit bis zum Vorschlag und Verifikationsstatus.
Ziel für die definierte Demo-Suite: keine unfreigegebene Änderung und kein
fälschlich gemeldeter Erfolg. Das ist noch kein Nachweis allgemeiner Zuverlässigkeit.

## Demo-Story — etwa drei Minuten

1. **Problem:** „Routine lässt sich automatisieren. Die eigentliche Frage ist:
   Wann darf der Agent helfen und welche Entscheidung braucht mich?“
2. **Stillbleiben:** Die Person prüft einen Fall; der Agent unterbricht nicht.
3. **Passender Moment:** Nach der Prüfung erscheint ein konkreter Vorschlag mit Begründung.
4. **Übergabe:** Ein Klick auf „Übernehmen“; der Agent routet und zeigt das Ergebnis.
5. **Ausnahme:** Ein neuer Fall enthält eine offene Regel. Der Agent stellt eine
   gezielte Frage und setzt die Antwort ausschließlich für diesen Fall um.
6. **Schluss:** „Weniger erklären, weniger Routineklicks, Kontrolle am Entscheidungspunkt.“

## Offene Rahmenbedingungen

- Verfügbare Hackathon-Zeit und Teamgröße.
- Zusätzliche Jury- oder Einreichungsanforderungen, falls außerhalb der README vorhanden.
- Demo-Rechner und Verfügbarkeit des Live-Modells.
- Präsentationssprache und gewünschter visueller Stil.

