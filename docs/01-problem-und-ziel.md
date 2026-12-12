# Problem und Ziel

## 1. Was ist die Aufgabe?

Laut [Hackathon-Briefing](../README.md) sollen wir einen Computer-Use-Agenten bauen,
der dort lebt, wo Menschen bereits arbeiten: auf dem Desktop oder im Browser.
Er soll zeigen, wann er helfen und wann er still bleiben sollte.
Der konkrete Workflow und die Oberfläche sind frei wählbar.

**Unsere Problemformulierung:** Menschen müssen bei wiederkehrender Wissensarbeit
zwischen Routineklicks und kontextabhängigen Entscheidungen wechseln. Ein Agent
könnte die Ausführung übernehmen, kennt aber weder automatisch die Absicht noch
die richtige Fachregel oder den passenden Moment für eine Unterbrechung.

Ein Chat, dem man jede Aufgabe erneut erklären muss, adressiert dieses Problem
nur teilweise. Ein ungefragt klickender Agent kann wiederum Vertrauen zerstören.

## 2. Drei getrennte Herausforderungen

| Herausforderung | Leitfrage | Beobachtbares Verhalten |
|---|---|---|
| Timing | Ist jetzt Hilfe erwünscht und nützlich? | Kein Hinweis mitten in einer Eingabe; Ablehnung respektieren |
| Urteil | Reichen die sichtbaren Informationen für einen Vorschlag? | Fehlende Regel gezielt erfragen, statt aus alten Klicks zu raten |
| Ausführung | Hat der Agent die richtige Änderung tatsächlich vorgenommen? | Richtigen Fall bearbeiten und gespeichertes Ergebnis zurücklesen |

**Wichtige Trennung:** Inaktivität bedeutet nicht automatisch Zustimmung.
Eine frühere Einzelfallentscheidung ist nicht automatisch eine allgemeine Regel.

## 3. Was haben wir bereits?

### Rechnungs-Follow-up

- [Oberfläche](../app/index.html): überfällige Rechnungen, Kundenantworten,
  Erinnerungsentwurf und Follow-up-Datum.
- [Workflow](../data/invoice-follow-up/workflow.json): nach dem Lesen der Antwort
  entweder einen Entwurf erstellen oder ein Follow-up planen.
- Beide Verzweigungen haben `condition: null`: Die Entscheidungslogik ist bewusst offen.
- [Browser-Starter](../starter/first_run.py): öffnet einen Fall, liest die Antwort,
  macht einen Screenshot und hält vor einer Änderung an.

Das Beispiel unterscheidet eine vage Zusage („soon“) von einem konkreten Datum.
Wann daraus eine Erinnerung oder ein Follow-up werden soll, braucht eine festgelegte
Fachregel. Relative Datumsangaben und historische Beispieldaten benötigen einen
expliziten Demo-Zeitbezug.

### Einkaufs-Routing

- [Fälle](../app/purchase/cases.json): Betrag, Budget und Lieferantenstatus.
- [Workflow](../data/purchase-routing/workflow.json): Budget und Lieferanten prüfen,
  Ziel-Queue wählen, gespeichertes Ergebnis verifizieren.
- [Desktop-Starter](../starter/openai_first_run.py): Screenshot, eingeschränkte Klicks,
  Rückfrage an die Person und Live- beziehungsweise Replay-Pfad.
- Zusätzlich existiert ein interaktiver manueller Desktop-Modus.
- [Vorhandene Tests](../tests/test_openai_first_run.py) prüfen Starter-Verhalten mit Mocks;
  sie belegen noch keine reale Ende-zu-Ende-Agentenleistung.

## 4. Was fehlt zur Produktdemo?

Das gelesene Starter-Verhalten liefert noch keine kontextabhängige Hinweislogik,
keine integrierte Übergabeoberfläche und keine bestätigte allgemeine Routing-Policy.
Genau dort liegt unser sinnvoller eigener Beitrag.

## 5. Vorgeschlagene Erfolgskriterien

Keine offiziellen Jurykriterien, sondern unsere geplanten Abnahmekriterien:

- Die Person muss den Fall nicht noch einmal vollständig in einen Chat kopieren.
- Ein Vorschlag nennt sichtbare Fakten und die verwendete Regel.
- Ein mehrdeutiger Fall löst eine konkrete Rückfrage aus.
- Die Demo zeigt ausdrücklich einen Moment ohne Unterbrechung.
- Eine akzeptierte Aktion endet mit sichtbarem, überprüftem Ergebnis.
- Ablehnung, Fallwechsel und Abbruch verhindern veraltete Aktionen.
- In einer kleinen definierten Testsuite messen wir falsche Hinweise,
  unnötige Rückfragen, erfolgreiche Ausführungen und Zeit bis zum Vorschlag.

