# Produkterfahrung: Routine aus Vormachen erkennen

## Gewählte Idee

**Action-Chain Copilot:** Ein Agent beobachtet eine begrenzte Arbeitssitzung,
speichert Aktionsketten und lässt ein LLM daraus Automatisierungsvorschläge ableiten.
Die Produktrichtung stammt aus der Nutzervorgabe vom 12. Dezember 2026.

> „Ich habe einen ähnlichen Ablauf mehrfach gesehen: Text kopieren, im Ziel ein
> `a` ergänzen und speichern. Soll ich den nächsten Durchlauf übernehmen?“

Die Formulierung „mehrfach“ ist nur zulässig, wenn entsprechende menschliche
Durchläufe gespeichert sind. Bei einem Beispiel heißt es stattdessen:
„Dieser Ablauf könnte automatisierbar sein.“

## Notepad-Demo

### Arbeitsannahme für einen klar prüfbaren ersten Durchlauf

Noch zu bestätigen:

- Quelle und Ziel sind zwei eindeutig identifizierte Textdokumente.
- Der gesamte Quelltext wird übernommen.
- Der Zielinhalt wird durch `Quelltext + "a"` ersetzt, ohne zusätzliches Leerzeichen
  oder automatisch eingefügten Zeilenumbruch.
- Gespeichert wird das bereits benannte Zieldokument.
- Die Quelle bleibt unverändert; die Demo verwendet ausschließlich eigene Testdateien.

„Inhalt ersetzen“ ist eine Planungsannahme, keine bereits erteilte Freigabe zur
Änderung existierender Dateien. Alternative: Auswahl kopieren und an den Zielinhalt
anhängen. Diese Alternative verändert Muster, Vorbedingungen und Ergebnisprüfung.

| Menschlicher Durchlauf | Quelle | Ergebnis unter obiger Annahme |
|---|---|---|
| 1 | `Haus` | `Hausa` |
| 2 | `Baum` | `Bauma` |
| 3 | `Buch` | `Bucha` |
| Neuer Agentendurchlauf | `Mond` | `Monda` |

Die Regel muss aus den aufgezeichneten Beispielen vorgeschlagen werden.
Die Beispielergebnisse sind Testvorgaben, kein fest eingebauter Erkennungsersatz.

## Ablauf für die Person

1. **Aufzeichnung starten:** sichtbarer Status und gewählter Arbeitsbereich.
2. **Normal arbeiten:** kopieren, wechseln, einfügen, ergänzen, speichern.
3. **Analyse im Hintergrund:** fertige Chains speichern und vergleichen.
4. **Hinweis am Abschluss:** kompakte Karte mit erkanntem Muster und Beispielen.
5. **Vorschau:** konkrete Quelle, konkretes Ziel, Änderung und Speicheraktion sehen.
6. **Übernehmen oder korrigieren:** zunächst genau einen weiteren Durchlauf.
7. **Ergebnis:** Zieltext und Speicherstatus prüfen; Erfolg oder Unsicherheit zeigen.

Aktionen am Vorschlag: **Nächsten Durchlauf übernehmen**, **Regel korrigieren**,
**Später**. Während der Ausführung gibt es **Stoppen**.

## Warum ein LLM statt eines reinen Makros?

Der Mehrwert liegt im Interpretieren:

- Kopier-/Einfügeschritte als Textübertragung zusammenfassen.
- Unterschiedliche Inhalte als Parameter erkennen.
- `a` als mögliche konstante Transformation erkennen.
- Abweichungen und fehlende Informationen benennen.
- Vollständige oder nur teilweise Automatisierbarkeit unterscheiden.

Das LLM erzeugt einen strukturierten Vorschlag, keinen unmittelbar ausgeführten
Programmcode. Eine begrenzte Ausführungskomponente setzt den bestätigten Plan um.
Nach Bestätigung braucht nicht jeder einzelne Tastendruck eine neue Modellentscheidung.

## Fokus des MVP

Eine Desktop-Umgebung, zwei Editor-Dokumente, eine Aufgabenfamilie und ein
übernommener Durchlauf. Kleine Varianten beim Text und bei der Fensterposition
sollen möglich sein.

Später: mehrere Aufgabenfamilien, automatisch erkannte komplexe Task-Grenzen,
bestätigte Stapelverarbeitung und dauerhaft nutzbare Automatisierungsrezepte.

Der überzeugende Moment ist: **Der nächste Durchlauf funktioniert mit neuem Text,
ohne dass die Person vorher ein Makro programmiert hat.**
