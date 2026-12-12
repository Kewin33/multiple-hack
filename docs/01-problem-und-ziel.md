# Problem und Ziel

## Hackathon-Bezug

Das [Briefing](../README.md) verlangt einen Computer-Use-Agenten, der dort hilft,
wo Menschen arbeiten, und erkennt, wann Hilfe passend oder störend ist.

Unsere Antwort darauf: **wiederkehrende Arbeit aus beobachteten Aktionen erkennen
und ihre Übernahme am passenden Moment anbieten.**
Die Mustererkennung liefert den Anlass für Hilfe; Arbeitsphase und Nutzerreaktion
bestimmen, ob der Agent jetzt einen Hinweis zeigen soll.

## Nutzerproblem

Menschen wiederholen kleine Arbeitsabläufe, deren manuelle Ausführung einfacher
erscheint als das Einrichten eines Makros: Fenster wechseln, Text kopieren,
anpassen und speichern. Ein Chat-Assistent verlangt dafür eine erneute Beschreibung.
Unser Agent soll die bereits ausgeführte Arbeit als Ausgangspunkt nutzen.

### Konkretes Beispiel des Nutzers

1. Inhalt aus einem Notepad kopieren.
2. In einem anderen Notepad einfügen.
3. Ein `a` hinzufügen.
4. Speichern.

Diese Action Chain wird gespeichert. Ein LLM analysiert, ob der Ablauf oder
Teile davon automatisierbar sind. Bei ähnlichen weiteren Durchläufen soll es
Konstanten, variable Eingaben und mögliche Ausnahmen unterscheiden.

## Vier getrennte Aufgaben

| Aufgabe | Leitfrage | Erwartetes Ergebnis |
|---|---|---|
| Erfassen | Was hat die Person tatsächlich gemacht? | Geordnete, dauerhaft gespeicherte Ereignisse mit Kontext |
| Verstehen | Welche Struktur wiederholt sich? | Muster mit referenzierten Beispielen und offenen Annahmen |
| Timing | Ist jetzt ein guter Übergabepunkt? | Hinweis nach Abschluss, nicht mitten in der Eingabe |
| Übernehmen | Funktioniert das Muster auch mit neuem Inhalt? | Begrenzte UI-Ausführung mit geprüftem Text und Speicherziel |

Ein einzelner Durchlauf kann einen Automatisierungskandidaten zeigen, aber noch
keine Wiederholung beweisen. Ähnliche Klickpositionen beweisen weder dieselbe
Aufgabe noch dieselbe Absicht.

## Vorhandene Grundlage und Lücke

- [Desktop-Starter](../starter/openai_first_run.py): vorhandener Pfad für
  Beobachten, Klicken, Rückfragen und eine begrenzte Einkaufs-Demo.
- [Browser-Starter](../starter/first_run.py): vorhandener UI-Checkpoint.
- [Beispieldaten](../data/invoice-follow-up/workflow.json) und
  [Einkaufsworkflow](../data/purchase-routing/workflow.json): Inspiration für Abläufe.
- [Starter-Tests](../tests/test_openai_first_run.py): keine Abnahme der neuen Produktrichtung.

Die vorhandenen Starter sind kein allgemeiner Recorder menschlicher
Desktop-Eingaben. Aufzeichnung, persistierte Chains, Normalisierung, LLM-Analyse,
Musterverwaltung und Texteditor-Ausführung müssen für dieses Ziel ergänzt werden.
Die bestehenden Klickgrenzen der Einkaufs-Demo sind nicht auf Editoren übertragbar.

## Erfolgskriterien

- Ein tatsächlich vorgemachter Ablauf wird gespeichert und später erneut analysiert.
- Mehrere ähnliche Durchläufe mit unterschiedlichen Inhalten ergeben einen
  belegten Kandidaten, statt nur ein hart codiertes Notepad-Makro auszulösen.
- Das System benennt Quelle, Ziel, Transformation, Speicheraktion und Unklarheiten.
- Eine neue Eingabe wird nach bestätigter Regel verarbeitet; der Demo-Text wird
  nicht einfach wiederholt.
- Menschliche Eingaben und Agentenaktionen werden getrennt gezählt.
- Der Hinweis kommt an einer Aufgabengrenze; „Später“ wird respektiert.
- Erfolg bedeutet nachgewiesenen Zielinhalt und gespeicherten Zustand,
  nicht nur gesendete Tastendrücke.

Diese Kriterien sind unsere Projektziele, keine behaupteten offiziellen Jurykriterien.
