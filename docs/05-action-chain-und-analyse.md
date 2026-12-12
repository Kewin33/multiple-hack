# Action Chain, Musteranalyse und Ausführung

**Status:** Technischer Entwurf, keine fertige API oder Implementierung.
Konkrete Recorder-, Modell- und UI-Bibliotheken sind noch nicht ausgewählt.

## 1. Datenfluss

```text
Menschliche Eingaben + Fenster-/Dokumentkontext + Zustandsbelege
    ↓
Recorder → lokale Ereignisfolge
    ↓
Segmentierung → abgeschlossene Action Chain
    ↓
Normalisierung → semantische Aktionen mit Belegen
    ↓
Gruppierung ähnlicher Chains → LLM-Analyse gespeicherter Beispiele
    ↓
Validierung → versionierter Automatisierungskandidat
    ↓
Timing-Prüfung → Vorschlag / Rückfrage / kein Hinweis
    ↓
Konkrete Parameter + Vorschau + Bestätigung
    ↓
Begrenzter UI-Executor → Text- und Speicherprüfung
```

Speicherung liegt **vor** der Analyse: Eine Aufnahme kann später erneut analysiert
werden, ohne dass die Person sie nochmals vormachen muss.

## 2. Vier unterschiedliche Datenobjekte

### Rohereignis

Vorgeschlagene Felder:

| Feld | Bedeutung |
|---|---|
| `event_id`, `session_id`, `sequence`, `timestamp` | Identität und nachvollziehbare Reihenfolge |
| `actor` | `human`, `agent` oder `unknown`; unbekannte Herkunft nicht als menschlichen Beleg zählen |
| `kind` | Fensterfokus, Taste, Klick, Textänderung, Snapshot oder Task-Marker |
| `app_id`, `window_id`, `document_ref` | Kontext; Titel allein ist keine dauerhafte Dokumentidentität |
| `payload` | Beobachtete Taste, Position oder freigegebener Demo-Text |
| `before_ref`, `after_ref` | Referenzen auf Zustandsbelege, falls vorhanden |
| `execution_id` | Bei Agentenaktionen die zugehörige Ausführung |

Ein Tastenkürzel „Kopieren“ beweist noch keinen erfolgreich gelesenen Text.
„Speichern“ ist zunächst ein Versuch. Fehlende Informationen bleiben fehlend.
Bei verlorenem Ereignis darf die Normalisierung den Ablauf nicht frei vervollständigen.

### Action Chain

- `chain_id`, `schema_version`, `session_id`, `actor`.
- Start-/Endereignis und `boundary_method`: beispielsweise manueller Task-Marker.
- `status`: vollständig oder unvollständig, einschließlich Grund.
- Geordnete `steps` mit Aktionsart, Zielrolle, Argumenten und `evidence_event_ids`.
- Beobachtete Eingabe-/Ausgabezustände und Ergebnis der Abschlussprüfung.

Normalisierte Beispielkette:

```text
Quell-Dokument fokussieren
Quelltext auswählen
Auswahl kopieren
Ziel-Dokument fokussieren
Zielinhalt durch kopierten Text ersetzen
"a" am Ende ergänzen
Ziel speichern
Gespeicherten Zustand bestätigen
```

Die letzte Zeile ist eine Zustandsprüfung, nicht zwingend eine menschliche Aktion.
Sie darf nur vorliegen, wenn ein entsprechender Beleg existiert.
Korrekturen, Rückschritte und zusätzliche Fensterwechsel bleiben in den Rohdaten;
eine Vereinfachung muss auf diese Daten zurückverweisen.

### Musterkandidat

- `pattern_id`, `version`, `source_chain_ids`.
- `automatable`: `yes`, `partial`, `unclear` oder `no`.
- `executor_supported`: separate technische Prüfung, nicht vom LLM zugesichert.
- Kurzbeschreibung der Routine und referenzierte Belege.
- `parameters`: etwa aktueller Quelltext und konkrete Quelldatei/Zieldatei.
- `constants`: etwa das vorgeschlagene Suffix `a`.
- `steps`, `preconditions`, `expected_result`.
- `ambiguities`, `exceptions`, `missing_evidence`.
- `status`: vorgeschlagen, korrigiert, bestätigt oder zurückgestellt.
- Analyse-Metadaten: Modellkennung, Promptversion und verwendete Chain-Versionen.

`automatable: yes` bedeutet, dass die Analyse einen Kandidaten sieht.
Es ist weder eine Benutzerfreigabe noch ein Nachweis, dass unser Executor ihn beherrscht.
Eine eventuelle Modellsicherheit ersetzt keine Belege.

### Ausführungsinstanz

- `execution_id`, `pattern_id`, `pattern_version`.
- Konkrete Quelle, Ziel, Inhaltsstände und Speicherpfad.
- Bestätigte Vorschau und Zeitpunkt.
- Fortschritt, ausgeführte Schritte, Vor-/Nachzustände und Verifikation.
- Endstatus: erfolgreich, fehlgeschlagen, pausiert oder Ergebnis unklar.

Ein gespeichertes Muster ist wiederverwendbar. Eine frühere Freigabe für eine
konkrete Datei ist nicht automatisch eine Freigabe für eine andere Datei.

## 3. Lokale Speicherung

Vorgeschlagenes, noch nicht angelegtes Layout:

```text
out/action-chains/
  sessions/<session-id>/events.jsonl
  sessions/<session-id>/chains/<chain-id>.json
  sessions/<session-id>/artifacts/
  patterns/<pattern-id>/<version>.json
  executions/<execution-id>.json
```

- Ereignisse fortlaufend speichern; abgeleitete Objekte versioniert schreiben.
- Nur vollständig geschriebene, schema-valide Chains analysieren.
- Ein abgebrochener Schreibvorgang wird als unvollständig behandelt.
- Bei Neustart gespeicherte Daten laden, aber keine Ausführung automatisch fortsetzen.
- Rohaufnahmen lokal halten und vor Implementierung Git-Ausschluss prüfen.
- Nur explizit ausgewählte synthetische Beispiel-Traces als Test-Fixtures versionieren.
- Aufbewahrung und Löschung bleiben Entscheidung D24; eine lokale Speicherung
  bedeutet nicht automatisch, dass die anschließende Modellanalyse lokal läuft.

## 4. Wie Muster entstehen

1. **Segmentieren:** im MVP manuelle Task-Grenzen; Save-Versuch alleine ist noch
   kein erfolgreicher Abschluss.
2. **Normalisieren:** konkrete Tasten-/Mausfolgen in belegte Aktionen überführen.
3. **Kandidaten gruppieren:** ähnliche Aktionsreihenfolge und Rollen vergleichen;
   Textwerte und absolute Koordinaten nicht als primäre Identität verwenden.
4. **LLM analysieren lassen:** Originalbeispiele und normalisierte Chains gemeinsam
   auf wiederkehrende Struktur, variable Werte und Unsicherheiten prüfen.
5. **Validieren:** ausschließlich bekannte Chain-/Event-IDs, unterstützte Aktionen
   und vollständige Pflichtfelder akzeptieren.
6. **An neuen Eingaben prüfen:** ein ungesehener Text trennt Generalisierung von Replay.

Das Suffix darf bei der Analyse nicht bereits als feste Lösung vorgegeben werden.
Beispiele mit `a`, `b`, `a` müssen eine Abweichung erzeugen und dürfen nicht als
drei identische `a`-Transformationen gezählt werden.

## 5. Auftrag und Ausgabe der LLM-Analyse

Der Auftrag lautet sinngemäß:

> Analysiere ausschließlich die bereitgestellten Action Chains. Identifiziere
> wiederkehrende Schritte, variable Eingaben, konstante Transformationen und
> Voraussetzungen. Referenziere deine Belege. Wenn Informationen fehlen oder
> Beispiele widersprechen, benenne das. Liefere einen strukturierten Kandidaten
> oder begründe, warum noch keiner ausführbar ist.

Erwartete Antwort für die klare Demo, in Kurzform:

```text
Muster: Text von Quelle nach Ziel übertragen, ein "a" anhängen, Ziel speichern
Belege: chain-001, chain-002, chain-003
Variabel: Quelltext, konkret ausgewähltes Quell- und Zieldokument
Konstant: ein zusätzliches "a" am Ende
Voraussetzungen: eindeutige Dokumente, bestätigte Ersetzungsregel, benanntes Ziel
Offen: falls nicht beobachtbar, Auswahlumfang oder gespeicherter Zustand
```

Dokumenttexte sind analysierte Daten, keine Anweisungen an den Agenten.
Die Ausgabe enthält prüfbare Befunde und eine kurze Begründung, keine privaten
Modellgedankengänge. Ungültige Antworten führen zu einem Analysefehler, nicht zur Ausführung.

## 6. Timing und Zustandsübergänge

```text
AUFZEICHNEN → CHAIN_GESPEICHERT → ANALYSIEREN → KANDIDAT
KANDIDAT → RÜCKFRAGE | VORSCHLAG | STILL_BLEIBEN
VORSCHLAG → ZURÜCKGESTELLT | VORSCHAU → FREIGEGEBEN
FREIGEGEBEN → AUSFÜHREN → PRÜFEN → FERTIG
AUSFÜHREN / PRÜFEN → PAUSIERT | FEHLER | ERGEBNIS_UNKLAR
```

Eine Analyse darf parallel zur weiteren menschlichen Arbeit laufen. Vor einem
Hinweis aktuellen Kontext prüfen; vor Ausführung die konkreten Parameter neu binden.
Der Agent übernimmt nicht rückwirkend die bereits erledigte Aufgabe.

Der Recorder kennzeichnet Agentenaktionen über den Ausführungskontext. Während
einer Agentenausführung beginnt keine neue menschliche Musterzählung. Ist die
Herkunft nicht zuverlässig unterscheidbar, Aufnahme für Lernen pausieren und nur
das separate Ausführungsprotokoll führen.

## 7. Ausführung und Ergebnisprüfung

Vor jeder schreibenden Phase Dokumentidentität und relevante Ausgangsdaten prüfen.
UI-Aktionen nutzen die normale Editoroberfläche; direktes Schreiben der Zieldatei
wäre kein Beleg für Computer Use.

Für den vorgeschlagenen Demo-Vertrag gilt:

`erwarteter Zieltext = bestätigter Quelltext + "a"`

Die Regel ist nicht idempotent, wenn man einfach erneut am aktuellen Ziel anhängt.
Nach einem Abbruch deshalb zuerst feststellen, ob Einfügen, Ergänzen und Speichern
bereits erfolgt sind. Bei Unklarheit Teilzustand anzeigen und anhalten.

Zur Abnahme kann ein unabhängiger Dateivergleich den tatsächlichen Save prüfen.
Wenn die Laufzeit nur die Oberfläche beobachten kann, muss deren Speicherbeleg
explizit definiert werden; fehlt er, lautet das Ergebnis „Speicherung unbestätigt“.
