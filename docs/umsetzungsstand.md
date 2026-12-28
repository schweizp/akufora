# Akufora: Umsetzungsstand

Stand: 28.12.2026, Fassung 0.1.1 · Claude Doc: https://claude.ai/artifact/5eckEu4DQo5u3vSHRTtQgg

Einen Saal aufbauen, Lautsprecher setzen, rechnen, vergleichen und als Report ausgeben: Das geht und lässt sich testen.
Von den 26 Anforderungen aus dem [Pflichtenheft](pflichtenheft.md) sind 20 fertig, 3 teilweise fertig und 3 offen. Es
fehlen vor allem der CLF-Import, das Anhören am Hörplatz und die Web-Plattform. Die angestrebte Genauigkeit ist noch
nicht überall erreicht.

**Neu seit 0.1.0,** in den Testpaketen noch nicht enthalten: Kopie zum Weitergeben mit Warnung vor Herstellerdaten, Solo,
Temperatur und Feuchte, Nachhallzeit nach Eyring, Bereiche aus mehreren Terzen, Karte der Ankunftszeit und Reflexionswege.

- **fertig:** im Programm benutzbar. Ob es im Alltag taugt, zeigt euer [Praxistest](praxistest.md).
- **teilweise:** Ein Teil fehlt oder geht nur mit Python-Skripten, nicht im Fenster.
- **offen:** noch nicht begonnen oder nicht benutzbar.

## Funktionen

Muss = für Version 1 nötig, Soll = für Version 1 gewünscht, Kann = später.

| Nr. | Funktion | Priorität | Stand | Wo im Programm, was fehlt |
| --- | --- | --- | --- | --- |
| F01 | Raummodell importieren | Muss | fertig | *Datei → Raummodell importieren*: OBJ, glTF, DXF, IFC, SKP. Rhino und Laserscans (Kann) fehlen |
| F02 | Geometrie prüfen | Muss | fertig | Links steht, ob die Hülle geschlossen ist. Lücken im 3D-Programm schließen, Akufora repariert sie nicht |
| F03 | Flächen zu Materialschichten gruppieren | Muss | teilweise | Schichten kommen aus dem 3D-Modell. Einzelne Flächen lassen sich in Akufora nicht umgruppieren |
| F04 | Materialdatenbank in Terzen | Muss | fertig | Schicht anklicken, *Material zuweisen*. Eigene Materialien als CSV oder JSON |
| F05 | Lautsprecherdatenbank, CLF und SOFA | Muss | teilweise | SOFA und CSV gehen. **CLF fehlt**, weil die Formatbeschreibung noch nicht vorliegt |
| F06 | Lautsprecher platzieren, Pegel, Delay, Polarität, EQ | Muss | fertig | *Einfügen → Lautsprecher*, dann ziehen oder *Eigenschaften* |
| F07 | Publikumsflächen und Hörplätze | Muss | fertig | *Einfügen* |
| F08 | Direktschall-Karte | Muss | fertig | *Verfahren: Direktschall*, folgt beim Ziehen |
| F09 | Impulsantworten und Energie-Zeit-Kurven | Muss | fertig | *Verfahren: Breitband-Impulsantwort* |
| F10 | T20, T30, EDT, C50, C80, D50, STI | Muss | fertig | *Verfahren: Nachhall und Kennwerte* |
| F11 | Nachhallzeit nach Sabine und Eyring | Muss | fertig | Links unter dem Raum |
| F12 | Projektdatei speichern und laden | Muss | fertig | *Datei* |
| F13 | Line-Arrays und Gruppen | Soll | fertig | *Einfügen → Line-Array* oder *Sub-Array* |
| F14 | Bassbereich bis 250 Hz als Wellenrechnung | Muss | fertig | *Verfahren: Bassbereich bis 250 Hz*. Zur Genauigkeit siehe unten |
| F15 | Report als PDF | Soll | fertig | *Ausgabe → Report erstellen*, deutsch oder englisch |
| F16 | Varianten vergleichen | Soll | fertig | Menü *Varianten* |
| F17 | Anlagen aus EASE Focus (XLD) | Kann | fertig | *Datei → Anlage aus EASE Focus importieren*. Messdaten der Boxen getrennt importieren |
| F18 | Anhören am Hörplatz (binaural) | Kann | offen | Impulsantworten gibt es als WAV in Mono |
| F19 | Ausrichtung und Delays automatisch optimieren | Kann | offen | |
| F20 | Web-Plattform zum Austauschen und Ansehen | Soll | offen | Projekte bis dahin als Datei weitergeben |
| F21 | Automatische Sicherung | Muss | fertig | alle 2 Minuten und nach jeder Rechnung |
| F22 | Rückgängig und Wiederholen | Muss | fertig | *Bearbeiten*, bis zu 100 Schritte |
| F23 | Prüfung vor dem Rechnen | Muss | fertig | Hinweis über *Rechnen*, Objekte außerhalb des Raums sind rot |
| F24 | Fortschritt und Abbruch | Muss | fertig | rechts oben |
| F25 | Startseite und Hilfe | Soll | fertig | Startseite bei leerem Projekt, Menü *Hilfe* |
| F26 | Tastatur, Bildschirmleser, dunkles Farbschema, große Schrift | Soll | teilweise | Eingebaut, aber noch nicht mit echtem Bildschirmleser geprüft. Haken in Kästchen sind im dunklen Schema möglicherweise schlecht zu sehen |

## Ergebnisse und Darstellung

Einzelheiten der Karten haben im Pflichtenheft keine eigene Priorität. Hier gilt die der Karten: Muss.

| Vorgabe | Priorität | Stand | Hinweis |
| --- | --- | --- | --- |
| Karten für Pegel, STI, C50, C80, D50, T20, T30, EDT | Muss | fertig | Größe unter *Karte* wählen |
| Karte der Ankunftszeit, für den Delay-Abgleich | Muss | fertig | *Ausgabe → Diagramme und Bilder* |
| Einzelne Terz oder alle zusammen | Muss | fertig | Mit *bis Terz* auch Bereiche. Oktaven nur im Report |
| Farbskalen, Isolinien, Zielbereich, Toleranzband | Muss | fertig | *Farben, Linien und Ziel* unter der Karte |
| Anteil einzelner Lautsprecher zeigen (Stumm, Solo) | Muss | fertig | Stumm über das Häkchen links, Solo unter *Bearbeiten* |
| 3D-Ansicht mit Karte, Abstrahlkegel, Abstände messen, Blick vom Hörplatz | Muss | fertig | Menü *Ansicht* und *Eigenschaften* |
| Schnittebenen, waagrecht und senkrecht | Muss | fertig | *Einfügen → Schnittebene* |
| Diagramme je Hörplatz | Muss | fertig | *Ausgabe → Diagramme und Bilder* |
| Reflexionswege | Soll | fertig | *Ausgabe → Diagramme und Bilder*, als Reflektogramm und als Wege im Saal |
| Polardiagramm und Abstrahlballon | Soll | fertig | *Ausgabe → Diagramme und Bilder* |
| Stärkemaß G, Schwerpunktzeit Ts, Echo-Kriterium | Soll | fertig | als Größe der Karte. G nur, wenn beim Rechnen genau ein Lautsprecher aktiv ist |
| Seitenschallgrad LF und IACC | Kann | teilweise | LF als Karte, IACC fehlt |
| Animation der Wellenausbreitung | Kann | offen | |
| Export als PDF, PNG, SVG, CSV, WAV, SOFA, glTF | ohne Angabe | fertig | Menü *Ausgabe* |

## Bedienung

Die Vorgaben zu Einstieg, Eingaben, Meldungen und Sicherung sind umgesetzt, dazu gehören Komma und Punkt, die Abfrage
fehlender Einheiten bei DXF und verständliche Fehlermeldungen. Offen oder unsicher ist:

| Vorgabe | Priorität | Stand | Hinweis |
| --- | --- | --- | --- |
| Oberfläche auf Deutsch und Englisch | ohne Angabe | teilweise | Oberfläche nur deutsch, Report auch englisch |
| Warnung vor dem Weitergeben von Herstellerdaten im Projekt | ohne Angabe | fertig | *Datei → Kopie zum Weitergeben* zählt die enthaltenen Daten auf |
| Temperatur und Luftfeuchte | Muss | fertig | *Bearbeiten → Temperatur und Feuchte* |
| Einfacher Modellierer für Säle ohne 3D-Modell | ohne Angabe | teilweise | im Fenster nur Rechtecksaal; Ränge, Dächer und Bühnen in Python |

## Genauigkeit und Technik

| Vorgabe | Ziel | Stand | Bisher |
| --- | --- | --- | --- |
| Nachhallzeit ab 500 Hz | höchstens 5 % Abweichung | teilweise | Ohne Anpassung der Materialien rund 15 % (drei gemessene Räume). In der Nikolauskapelle Aachen 4,3 % (125 Hz bis 4 kHz), dort waren die Materialien angepasst |
| C80 | höchstens 1 dB | teilweise | 1,1 bis 2,2 dB ohne Anpassung |
| STI | höchstens 0,03 | offen | noch nicht an Messungen geprüft |
| Bass bis 250 Hz | wie oben | teilweise | In einem gemessenen Seminarraum im Mittel 20 % zu lang, obwohl die Materialien angepasst waren |
| Karte folgt beim Ziehen | unter 1 s | fertig | 17 ms im Beispielsaal, rund 0,1 s als Vorschau bei zwei großen Arrays |
| Ganzer Saal mit 2.000 Flächen | unter 10 min | fertig | rund 37 s mit einem Lautsprecher und 100 Hörplätzen |
| Windows, macOS, Linux | alle drei | fertig | Pakete für alle drei, noch nicht signiert: Beim ersten Start erscheint eine Warnung |
| Grafikkarte zum Rechnen | optional | offen | gerechnet wird auf dem Prozessor |

Einzelheiten zur Genauigkeit stehen unter [Validierung](validierung.md).
