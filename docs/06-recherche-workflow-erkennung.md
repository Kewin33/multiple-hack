# Recherche: Wiederkehrende Workflows erkennen und speichern

**Stand: 12.12.2026 · Status: Recherche und Umsetzungsvorschlag.**

## Fazit für den Hackathon

**Gemini mit einem lokalen Sequenzvergleich ergänzen und gegen Gemini allein testen.**
Der Sequenzvergleich schlägt anhand echter Aktionen vor, wo ein Durchlauf beginnt
und endet und welche Durchläufe sich ähneln. Gemini nutzt Aktionen und Screenshots,
um Schritte, variable Eingaben, sichtbare Ergebnisse und offene Absichten zu deuten
und relevante Belege auszuwählen. Das Backend prüft Herkunft und Belegreferenzen
und speichert das Ergebnis als versioniertes Rezept im bestehenden Gedächtnis. So
können wir nachprüfen, warum ein Workflow vorgeschlagen wurde.

Die Quellen stützen diese Bausteine einzeln. Für wenige Wiederholungen in unserem
interaktiven Cua-Linux-Gast liegt kein direkter Vergleich vor. Ob der Hybridansatz
zuverlässiger ist, bleibt bis zum Vergleich mit eigenen Aufzeichnungen offen.

## Forschung: Was ist belegt?

| Quelle | Ergebnis und Grenze | Nutzen für uns |
|---|---|---|
| Leno et al. (2020), [Identifying Candidate Routines for Robotic Process Automation From Unsegmented UI Logs](https://arxiv.org/html/2008.05782v2), §§ III–IV | Normalisiert UI-Aktionen nach Kontext statt Eingabewert, findet Schleifen im Aktionsgraphen und vergleicht wiederkehrende Teilsequenzen mit Lücken. In zwei kontrollierten Logs wurden jeweils 50 von 50 Segmenten gefunden, allerdings mit Abweichungen bei den Aktionsfolgen. In zwei durchmischten Varianten wurden je 50 statt 100 Segmente erkannt, weil unterschiedliche Routinen zusammenfielen. Die frei aufgezeichneten Logs wurden qualitativ bewertet. | **Direkt relevant für Wiederholung und Segmentierung.** Struktur und Eingabewerte trennen, Varianten und Unterbrechungen testen. Die Studie setzt aussagekräftige Zielmerkmale voraus; rohe Klickkoordinaten im Cua-Gast liefern diese nicht automatisch. |
| Wornow et al. (2024), [WONDERBREAD](https://arxiv.org/html/2406.13264v2), Preprint, §§ 3–6 | 2.928 Demonstrationen zu 598 Workflows auf vier Websites. Bei der Schrittbeschreibung stieg der F1-Wert von GPT‑4 von 0,71 mit Absicht und Keyframes auf 0,82 mit zusätzlichem Aktionslog; bei Gemini Pro 1 von 0,46 auf 0,58. Exakte Übereinstimmung mit einem vorgegebenen Ablauf erreichte bestenfalls F1 0,27. Segmentierung wurde an aneinandergeschnittenen Beispielen getestet. | **Gute Vorlage für Eingabe und Auswertung.** Ereignisse zeitlich mit Bildern verbinden und behauptete Schritte auf Belege zurückführen. Die Werte gelten für die damaligen Modelle und Benchmark-Aufgaben, nicht für das bei uns eingesetzte Gemini-Modell. |
| Wang et al. (2025), [Agent Workflow Memory (AWM)](https://proceedings.mlr.press/v267/wang25bx.html), ICML | Leitet wiederverwendbare Rezepte aus Web-Agentenläufen ab und macht sie für neue Aufgaben verfügbar. Die Autoren berichten gegenüber ihren Baselines einen relativen Anstieg der Erfolgsrate um 24,6 % auf Mind2Web und 51,1 % auf WebArena. Gemessen wurde Web-Navigation, keine passive Erkennung aus menschlicher Desktop-Arbeit. | **Relevant für das Gedächtnis.** Abstrahierte Schritte mit variablen Eingaben passend zum aktuellen Kontext abrufen. Für uns kommen versionierte Belege, bestätigte Nutzerregeln und getrennte Freigaben hinzu. |

## Bestehende Lösungen: Kaufen, integrieren oder als Referenz nutzen?

| Lösung | Dokumentierte Funktion | Eignung für unseren MVP |
|---|---|---|
| [Screenpipe](https://github.com/screenpipe/screenpipe) · [Workflow Discovery](https://docs.screenpi.pe/workflow-discovery) · [Lizenz](https://raw.githubusercontent.com/screenpipe/screenpipe/main/LICENSE.md) | Lokale, durchsuchbare Desktop-Aufzeichnung; der dokumentierte Discovery-Ablauf betrachtet zwei oder drei Wiederholungen in ungefähr eingegrenzten Zeitfenstern und erstellt einen Bericht mit Belegen und Ausnahmen. Das Projekt nennt Linux als Plattform. | **Nächste Produktreferenz für Aufzeichnung und Belegansicht.** Die geprüfte Doku belegt weder Erkennungsqualität in ungeschnittenen Cua-Sitzungen noch die Unterscheidung von Viewer- und Agenteneingaben. Die aktuelle Quellcode-Lizenz ist kommerziell und schränkt u. a. Einbettung und Nutzung für konkurrierende Produkte ein. Für den MVP als Referenz verwenden. |
| [RPM_Segmentator](https://github.com/volodymyrLeno/RPM_Segmentator) | Java-Forschungswerkzeug zur Erkennung wiederkehrender Teilsequenzen in unsegmentierten, strukturierten UI-Logs; Referenzimplementierung zu Leno et al. | **Optionaler Offline-Vergleich**, falls der einfache Sequenzvergleich zu viele Varianten verpasst. Erfordert eine Abbildung unserer normalisierten Aktionen auf sein Logformat. Keine Aufzeichnung, Bilddeutung oder Workflow-Speicherung für unseren Gast. |
| [UiPath Task Mining](https://docs.uipath.com/task-mining/automation-cloud/latest/user-guide/faq) | Laut Anbieter werden Bildschirmbelege und separat aufgezeichnete Varianten einer bekannten Aufgabe zusammengeführt. Der Recorder setzt Windows voraus. Das frühere [Unassisted Task Mining für Automation Suite](https://docs.uipath.com/task-mining/automation-suite/2024.10/user-guide/faq) ist abgekündigt. | **Referenz für Variantenansicht und Export.** Recorder und Erkennungsablauf passen nicht zur passiven Beobachtung im Linux-Gast. |
| [Microsoft Power Automate Task Mining](https://learn.microsoft.com/en-us/power-automate/process-advisor-processes) · [Desktop-Voraussetzungen](https://learn.microsoft.com/en-us/power-automate/desktop-flows/requirements) | Prozess vorab anlegen, Aufnahme manuell starten und beenden; ähnliche Aktionen werden zu editierbaren Aktivitäten gruppiert. Der Desktop-Recorder setzt Windows voraus. | **Referenz für manuelle Korrekturen und Prozesskarten.** Kein direkter Ersatz für den Linux-Recorder oder die passive Grenzerkennung. |

Herstellerdokumentation belegt angebotene Funktionen, keine vergleichbare
Erkennungsquote. Keiner der geprüften Kandidaten deckt nachweislich Gast-Aufnahme,
passive Erkennung, versioniertes Gedächtnis und Freigabe je Durchlauf gemeinsam ab.

## Umsetzungsvorschlag

1. **Aktionen vergleichbar machen.** Im Gast erfasste Ereignisse und Bildreferenzen
   unverändert lassen. Daraus eine normalisierte Aktionsfolge ableiten:
   Aktionstyp, App-/Fensterrolle und beobachtbare Zielrolle, soweit erkennbar.
   Konkrete Werte und Pixelpositionen nicht als Identität eines Schritts verwenden.
   Unklare Zielrollen und Aufnahmelücken kennzeichnen.
2. **Grenzen und Wiederholungen vorschlagen.** In begrenzten Fenstern geordnete
   Folgen vergleichen und kleine Einschübe tolerieren. Kontextwechsel, sichtbaren
   Nachzustand und Beginn des nächsten Datensatzes gemeinsam berücksichtigen.
   Abbruch, fehlende Belege und überlappende Ausschnitte dürfen keine zusätzlichen
   abgeschlossenen menschlichen Beispiele erzeugen. Generische Klick- und
   Schreibfolgen allein reichen nicht für eine Übereinstimmung.
3. **Mit Gemini fachlich einordnen.** Kandidatenfenster mit zeitlich passenden
   Bildern und Ereignis-IDs übergeben. Gemini benennt Schritte, variable Eingaben,
   sichtbaren Abschluss und offene Regeln. Bei widersprüchlichen Supportfällen
   nachfragen; bei fehlender Firma keinen Wert ergänzen. Die Kandidatenfenster
   priorisieren die Analyse; auch Aufzeichnungen ohne Treffer bleiben im
   Vergleich relevant, damit der Vorfilter seltenere Varianten nicht verdeckt.
4. **Rezept und Belege getrennt speichern.** Das vorhandene Zielschema verwenden:
   `episodes` für Grenzen und Verlauf, `workflow_versions` für Parameter,
   Schritte und erwartetes Ergebnis, `workflow_evidence` für die Verknüpfung.
   Für einen Schritt Beleg-IDs referenzieren; eine Referenzprüfung bestätigt
   deren Verfügbarkeit, nicht automatisch die fachliche Deutung. Gemini wählt
   die dauerhaft benötigten Belege, der Host speichert sie mit den Referenzen.
   Eine Nutzerantwort erzeugt eine neue Version; die konkreten Eingaben eines
   neuen Laufs werden erst in dessen Vorschau gebunden und freigegeben.

## Wie wir messen, ob sich der Zusatz lohnt

Nach dem [Recorder-Nachweis](01-architektur.md#menschliche-aktionen-tatsächlich-erfassen)
echte menschliche Viewer-Sitzungen mit synthetischen Daten aufnehmen. In beiden
Demos jeweils mehrere Durchläufe mit wechselnden Inhalten, Fensterpositionen und
Bedienvarianten erfassen. Dazu Negativfälle: Einzelfall, Lesen ohne Speichern,
Abbruch, Wechsel zwischen Aufgaben, fehlende Firma, widersprüchliche Triage-Regel,
agentenerzeugte Aktionen und eine Aufnahmelücke. Einen Browser-zu-Editor-Ablauf
ergänzen. Grenzen, Zugehörigkeit, Ergebnis und offene Regeln von Hand markieren;
die Markierungen bleiben beim Prüfer.

Dieselben **ungeschnittenen** Sitzungen chronologisch wiedergeben: **A** Gemini
mit Ereignissen und Bildern; **B** dasselbe Modell und dieselben Quellen,
ergänzt um lokale Grenz- und Ähnlichkeitskandidaten. Entwicklungs- und
Prüfsitzungen trennen. Beide Varianten erhalten die gleichen Regeln für
Belegprüfung und Vorschläge.

| Prüffrage | Messung |
|---|---|
| Erkennt das System die richtigen Durchläufe und hält es unterschiedliche Aufgaben auseinander? | Präzision und Recall für Episoden: Start und Ende separat und als Paar messen, Toleranz vorab in Ereignissen festlegen und jede Referenzepisode höchstens einmal zuordnen. Zusammengelegte und gesplittete Episoden separat zählen. |
| Taugt das Rezept für einen neuen Fall? | Korrekte Feldquellen in Demo A, korrekte Rückfrage und spätere Regelanwendung in Demo B; unbelegte Schritte und falsche konkrete Vorschläge zählen. |
| Bleibt das Gedächtnis nachvollziehbar und klein? | Nach Neustart und Neuanlage des Gasts Workflow-Version, Belege und Nutzerregel abrufen; beleglose Versionen, dauerhaft gespeicherte Bytes, Modellverbrauch und Zeit bis zum Vorschlag erfassen. |

Für den MVP den Zusatz nur übernehmen, wenn er auf den zurückgehaltenen
Sitzungen falsche konkrete Vorschläge oder Segmentfehler reduziert, ohne mehr
gültige Wiederholungen zu verpassen oder in den Negativfällen neue falsche
Vorschläge zu erzeugen. Kosten, Laufzeit und Fallzahlen mitberichten; bei einem
kleinen Demo-Datensatz sind die Resultate ein Projektnachweis, keine allgemeine
Erfolgsquote. Die [bestehende Demo-Abnahme](README.md#gemeinsame-abnahme)
prüft Freigabe und tatsächliche UI-Ausführung separat.

### Rechercheumfang

Explorative Webrecherche, keine systematische Markt- oder Literaturübersicht.
Suchbegriffe u. a. `UI log task segmentation robotic process mining routine
discovery`, `screen recording workflow discovery repeated tasks Wonderbread`,
`agent workflow memory` und `task mining recorder Linux`. Ausgewertet wurden
Originalveröffentlichungen, öffentliche Projekt-Repositories und
Herstellerdokumentation. Keine Fremdprodukte im Gast installiert oder gemessen.
