# Designentscheidungen

**Status:** Alle Einträge sind offen. Die Empfehlungsspalte ist kein Beschluss.
Bei Bestätigung Status, Datum und Begründung ergänzen.

| ID | Entscheidung | Empfehlung für den MVP | Alternative / Konsequenz |
|---|---|---|---|
| D01 | Person und Workflow | Sachbearbeitung im Einkaufs-Routing | Rechnungs-Follow-up ist verständlich, braucht Datums- und Textlogik |
| D02 | Arbeitsumgebung | Vorhandenen Übungsdesktop zuerst technisch erproben | Browser-only reduziert Desktop-Betrieb; Produktversprechen entsprechend anpassen |
| D03 | Hinweisoberfläche | Kleine fallbezogene Karte nahe am Arbeitskontext | Terminal ist einfacher, zeigt die gewünschte Zusammenarbeit aber schwächer |
| D04 | Wann helfen? | Nach relevantem Prüfschritt, nur bei stabiler Ansicht und ohne aktive Eingabe | Reiner Timer ist einfach, aber kein belastbarer Intent-Nachweis |
| D05 | Wann still bleiben? | Bei Eingabe, Ablehnung, Fallwechsel oder fehlendem relevanten Kontext | Dauernde Vorschläge machen die Demo aktiver, aber störender |
| D06 | Was darf der Agent tun? | Lesen und Vorschlagen; Änderung nach fallgebundener Übernahme | Vollautomatik erfordert belastbarere Regeln und mehr Abnahmefälle |
| D07 | Woher kommen Regeln? | Explizite kleine Fach-Policy; fehlende Regel erfragen | Aus Traces gelernte Regeln sind zunächst nur Hypothesen |
| D08 | Wahrnehmung und Aktion | Für Desktop: sichtbare Oberfläche per Screenshot und UI-Aktion | Browser mit strukturiertem Seitenkontext ist eine eigene Variante; transparent benennen |
| D09 | Modell versus Programmcode | Modell interpretiert; Zustandslogik regelt Timing, Freigabe und Grenzen | Alles im Prompt ist schnell, aber schwer zuverlässig zu prüfen |
| D10 | Erinnerung | Im MVP fallbezogen und sitzungsgebunden | Dauerhafte Regeln erst nach expliziter Bestätigung samt Geltungsbereich |
| D11 | Gleichzeitige Bedienung | Während Ausführung klare Übergabe; neue Nutzereingabe pausiert den Agenten | Gleichzeitiges Klicken kann auf einen inzwischen anderen Zustand wirken |
| D12 | Ergebnisprüfung | Fall-ID und gespeichertes Ziel nach der Aktion abgleichen | „Klick gesendet“ genügt nicht als Erfolgsnachweis |
| D13 | Ausführungsgrenzen | Begrenzte Schritte und Laufzeit; bei unklarem Ergebnis erst neu beobachten | Blindes Wiederholen kann Änderungen doppelt auslösen |
| D14 | Demo-Betrieb | Live-Pfad plus klar gekennzeichneter Replay-Fallback | Replay allein belegt keine autonome Agentenleistung |

## Fachliche Entscheidungen vor der Implementierung

Für Einkauf müssen wir insbesondere klären:

1. Welche Queue ist bei Budgetüberschreitung richtig?
2. Was gilt bei inaktivem bevorzugtem Lieferanten und aktiver Alternative?
3. Welche Regel hat Vorrang, wenn Budget und Lieferant gleichzeitig problematisch sind?
4. Wann ist die normale Queue zulässig?

Diese Antworten sind nicht allein aus Beträgen oder aufgezeichneten Klicks ableitbar.
Die Demo-Policy muss sie ausdrücklich festlegen; bis dahin bleibt eine Rückfrage korrekt.

## Vorgeschlagenes Zustandsmodell

`BEOBACHTEN → VORSCHLAG → FREIGEGEBEN → AUSFÜHREN → PRÜFEN → FERTIG`

Zusätzliche Übergänge:

- Fehlende Fachregel: `BEOBACHTEN → RÜCKFRAGE → BEOBACHTEN`.
- „Später“: `VORSCHLAG → ZURÜCKGESTELLT`; derselbe Kontext erzeugt keinen neuen Hinweis.
- Fallwechsel oder relevante Datenänderung: Vorschlag und Freigabe verwerfen.
- Neue Nutzereingabe während der Ausführung: pausieren, neu beobachten und vor
  weiteren Änderungen die Übergabe erneut klären.
- Unerwarteter Bildschirm oder fehlender Beleg: `PRÜFEN → ANGEHALTEN`.

Eine Freigabe gehört zu **Fall-ID, relevantem Zustand und konkreter Aktion**.
Eine globale Variable „Person wurde schon gefragt“ reicht dafür als Produktmodell nicht.

## Technischer Zuschnitt — noch kein Implementierungsbeschluss

- **Kontextaufnahme:** sichtbarer Fall und Arbeitsphase.
- **Hinweislogik:** entscheidet deterministisch, ob ein Hinweis zulässig ist.
- **Entscheidungskomponente:** Fakten, Policy, Vorschlag oder gezielte Frage.
- **Übergabeoberfläche:** übernehmen, korrigieren, zurückstellen, stoppen.
- **Ausführung:** führt ausschließlich den freigegebenen Schritt über die UI aus.
- **Prüfung:** liest das Ergebnis zurück und meldet Erfolg oder Unklarheit.
- **Ereignisprotokoll:** Zeit, Fall, Hinweis, Nutzerentscheidung, Aktion und Ergebnis;
  keine privaten Modellgedankengänge.

Zuerst diese Verantwortlichkeiten sauber trennen; daraus müssen nicht sofort
separate Dienste oder zusätzliche Frameworks werden.

