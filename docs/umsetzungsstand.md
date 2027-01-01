# Akufora: Umsetzungsstand

[English version](en/umsetzungsstand.md)

Stand: 01.01.2027 · **Zum Testen: Version 0.2.1** · Claude Doc: https://claude.ai/artifact/5eckEu4DQo5u3vSHRTtQgg

Einen Saal aufbauen, Lautsprecher setzen, rechnen, vergleichen und als Report ausgeben: Das geht und lässt sich testen.
Von den 29 Anforderungen aus dem [Pflichtenheft](pflichtenheft.md) sind in Version 0.1.0 21 fertig, 3 teilweise
fertig und 5 offen; in Version 0.1.1 sind es 24, 2 und 3, in Version 0.1.2 26, 2 und 1, in den Versionen 0.2.0 und 0.2.1 27, 1 und 1. Es fehlt vor allem die Web-Plattform. Die angestrebte Genauigkeit ist noch
nicht überall erreicht.

## Welche Version gilt für mich?

Eure Version steht unter *Hilfe → Über Akufora* und im Namen des Pakets. In den Tabellen gilt die Spalte mit dieser Nummer. Für 0.1.2, 0.2.0 und 0.2.1 gilt die Spalte 0.1.1 und dazu, was in der letzten Spalte mit „Ab 0.1.2“ beginnt, ab 0.2.0 auch „Ab 0.2.0“, für 0.2.1 auch „Ab 0.2.1“.

| Version | Datum | Paket | Neu |
| --- | --- | --- | --- |
| **0.2.1** | 01.01.2027 | [Testpakete](https://github.com/schweizp/akufora/releases/tag/v0.2.1) | Mausrad im 3D-Bild, Varianten in der Werkzeugleiste, Ordner für Lautsprecher, Publikumsflächen gemeinsam auswerten, Werte unter der Maus, Diagramme heranholen, Richtdiagramm, Wellenausbreitung als Animation, IACC, Unsicherheit von T30, kleinere Projektdateien, Fortschritt in Prozent, schnellere Impulsantworten, Installationsfenster auf dem Mac, Fehler beim Report großer Projekte und im 3D-Bild behoben |
| 0.2.0 | 31.12.2026 | [Testpakete](https://github.com/schweizp/akufora/releases/tag/v0.2.0) | Absturz auf dem Mac behoben, Detailauswertung unter dem 3D-Bild, Reflexionswege im Saal für alle Hörplätze, Pegel relativ zum Direktschall, drehbarer Abstrahlballon, Karten in Ohrhöhe, durchsichtiges Dach, Lautsprecher in echter Größe oder als 3D-Modell, Besetzung der Publikumsflächen, Materialien an gemessene Nachhallzeit anpassen, Kopie ohne Rechenergebnisse, Dokumente auf Englisch, sicheres Öffnen fremder Projektdateien |
| 0.1.2 | 30.12.2026 | [Testpakete](https://github.com/schweizp/akufora/releases/tag/v0.1.2) | Säle ohne 3D-Modell bauen, mit freiem Grundriss oder aus einem DXF-Plan, Publikumsflächen als Rechteck, Oberfläche auf Englisch, Einstellungen, Werkzeugleiste, Vorschläge für Delays und Ausrichtung, Anhören am Hörplatz, Nachhall auf der Grafikkarte, schnellere Impulsantwort, Karten wechseln sofort |
| 0.1.1 | 28.12.2026 | [Testpakete](https://github.com/schweizp/akufora/releases/tag/v0.1.1) | Kopie zum Weitergeben mit Warnung vor Herstellerdaten, Solo, Temperatur und Feuchte, Nachhallzeit nach Eyring, Bereiche aus mehreren Terzen, Karte der Ankunftszeit, Reflexionswege im Saal, Flächen umgruppieren, Sammelimport aus ZIP oder Ordner mit Datenbank, Erklärungen zu Kenngrößen und Verfahren, schnellerer Wechsel der Karte, Ergebnisse per Rechtsklick neu berechnen, Einfügen per Rechtsklick im Projektbaum, Anzeige während eines Imports, Rasterauswahl beim Rechnen, alle Orte und Verfahren auf einmal rechnen, Schnittebenen im 3D-Bild, Kopieren und Einfügen, Bearbeiten per Rechtsklick im Projektbaum |
| 0.1.0 | 28.12.2026 | [Testpakete](https://github.com/schweizp/akufora/releases/tag/v0.1.0) | erste Fassung für den Praxistest |

- **fertig:** im Programm benutzbar. Ob es im Alltag taugt, zeigt euer [Praxistest](praxistest.md).
- **teilweise:** Ein Teil fehlt oder geht nur mit Python-Skripten, nicht im Fenster.
- **offen:** noch nicht begonnen oder nicht benutzbar.

## Funktionen

Muss = für Version 1 nötig, Soll = für Version 1 gewünscht, Kann = später.

| Nr. | Funktion | Priorität | 0.1.0 | 0.1.1 | Wo im Programm, was fehlt |
| --- | --- | --- | --- | --- | --- |
| F01 | Raummodell importieren | Muss | fertig | fertig | *Datei → Raummodell importieren*: OBJ, glTF, DXF, IFC, SKP. Rhino und Laserscans (Kann) fehlen |
| F02 | Geometrie prüfen | Muss | fertig | fertig | Links steht, ob die Hülle geschlossen ist. Lücken im 3D-Programm schließen, Akufora repariert sie nicht |
| F03 | Flächen zu Materialschichten gruppieren | Muss | teilweise | fertig | Ab 0.1.1 *Bearbeiten → Flächen umgruppieren*. In 0.1.0 gelten die Schichten des 3D-Modells |
| F04 | Materialdatenbank in Terzen | Muss | fertig | fertig | Schicht anklicken, *Material zuweisen*. Eigene Materialien als CSV oder JSON |
| F05 | Lautsprecherdatenbank, SOFA und CSV | Muss | fertig | fertig | *Eigenschaften → Aus der Datenbank wählen* oder *Datei …*. CLF ist nur noch optional: Es kommt, falls die Formatbeschreibung verfügbar wird |
| F06 | Lautsprecher platzieren, Pegel, Delay, Polarität, EQ | Muss | fertig | fertig | *Einfügen → Lautsprecher*, dann ziehen oder *Eigenschaften* |
| F07 | Publikumsflächen und Hörplätze | Muss | fertig | fertig | *Einfügen*. Ab 0.1.2 Publikumsflächen auch als Rechteck zeichnen und mit der Maus ändern. Ab 0.2.0 im 3D-Bild wahlweise in Ohrhöhe und mit Besetzung (besetzte oder leere Stuhlreihen, anderes Material) |
| F08 | Direktschall-Karte | Muss | fertig | fertig | *Verfahren: Direktschall*, folgt beim Ziehen |
| F09 | Impulsantworten und Energie-Zeit-Kurven | Muss | fertig | fertig | *Verfahren: Breitband-Impulsantwort* |
| F10 | T20, T30, EDT, C50, C80, D50, STI | Muss | fertig | fertig | *Verfahren: Nachhall und Kennwerte* |
| F11 | Nachhallzeit nach Sabine und Eyring | Muss | fertig | fertig | Links unter dem Raum. 0.1.0 zeigt nur den Wert nach Sabine |
| F12 | Projektdatei speichern und laden | Muss | fertig | fertig | *Datei*. Ab 0.2.0 Kopie zum Weitergeben auch ohne Rechenergebnisse, mit Liste der Rechnungen zum Nachholen. Ab 0.2.1 mit Ergebnissen etwa halb so groß, Kopie auch ohne die Rohdaten der Flächen, Anzeige von Größe und Rechenzeit, Verlauf beim Öffnen und Speichern |
| F13 | Line-Arrays und Gruppen | Soll | fertig | fertig | *Einfügen → Line-Array* oder *Sub-Array* |
| F14 | Bassbereich bis 250 Hz als Wellenrechnung | Muss | fertig | fertig | *Verfahren: Bassbereich bis 250 Hz*. Zur Genauigkeit siehe unten |
| F15 | Report als PDF | Soll | fertig | fertig | *Ausgabe → Report erstellen*, deutsch oder englisch |
| F16 | Varianten vergleichen | Soll | fertig | fertig | Menü *Varianten*. Ab 0.2.1 auch in der Werkzeugleiste, mit Ergebnissen kopieren und wählen, welche Karten nebeneinander stehen |
| F17 | Anlagen aus EASE Focus (XLD) | Kann | fertig | fertig | *Datei → Anlage aus EASE Focus importieren*. Messdaten der Boxen getrennt importieren |
| F18 | Anhören am Hörplatz (binaural) | Kann | offen | offen | Impulsantworten gibt es als WAV in Mono. Ab 0.1.2 fertig: *Ausgabe → Am Hörplatz anhören* mit Kopfhörer |
| F19 | Ausrichtung und Delays automatisch optimieren | Kann | offen | offen | Ab 0.1.2 fertig: *Bearbeiten → Delays vorschlagen* und *Ausrichtung vorschlagen*. Line-Arrays bekommen nur Delays |
| F20 | Web-Plattform zum Austauschen und Ansehen | Soll | offen | offen | Programmiert, aber noch nicht in Betrieb; Projekte bis dahin als Datei weitergeben. Die Menüpunkte unter *Datei* sind ab 0.2.0 schon da. Ab 0.2.1 liegt der 3D-Ansicht auf Wunsch der Report als PDF bei |
| F21 | Automatische Sicherung | Muss | fertig | fertig | alle 2 Minuten und nach jeder Rechnung |
| F22 | Rückgängig und Wiederholen | Muss | fertig | fertig | *Bearbeiten*, bis zu 100 Schritte |
| F23 | Prüfung vor dem Rechnen | Muss | fertig | fertig | Hinweis über *Rechnen*, Objekte außerhalb des Raums sind rot. Hinweis auf ungleichmäßigen Nachhall ab 0.2.1, dazu *Ausgabe → Einfluss geschätzter Materialwerte auf T30* |
| F24 | Fortschritt und Abbruch | Muss | fertig | fertig | rechts oben. Ab 0.2.1 auch bei Direktschall und Reflexionen in Prozent |
| F25 | Startseite und Hilfe | Soll | fertig | fertig | Startseite bei leerem Projekt, ab 0.2.1 mit eigener Spalte für zuletzt geöffnete Projekte, Menü *Hilfe* |
| F26 | Tastatur, Bildschirmleser, dunkles Farbschema, große Schrift | Soll | teilweise | teilweise | Eingebaut, aber noch nicht mit echtem Bildschirmleser geprüft. Haken in Kästchen sind im dunklen Schema möglicherweise schlecht zu sehen |
| F27 | Lautsprecher und Materialien gesammelt importieren und verwalten | Soll | offen | fertig | Ab 0.1.1 Menü *Datenbank*. In 0.1.0 jede Datei einzeln importieren. Ab 0.2.0 auch Gehäusedaten, mit Zuordnung zu den Lautsprechern |
| F28 | Kenngrößen und Verfahren im Programm erklärt | Soll | offen | fertig | Ab 0.1.1 unter *Verfahren* und *Größe*, gesammelt unter *Hilfe → Kenngrößen und Verfahren erklärt*. Bilder zu den Verfahren ab 0.2.1 |
| F29 | Materialien an gemessene Nachhallzeiten anpassen | Soll | teilweise | teilweise | Bis 0.1.2 nur mit Python. Ab 0.2.0 fertig: *Varianten → An gemessene Nachhallzeit anpassen*, mit eingetippten Werten oder aus Aufnahmen. An einem unserer Säle noch nicht erprobt, weil Messwerte fehlen |

## Ergebnisse und Darstellung

Einzelheiten der Karten haben im Pflichtenheft keine eigene Priorität. Hier gilt die der Karten: Muss.

| Vorgabe | Priorität | 0.1.0 | 0.1.1 | Hinweis |
| --- | --- | --- | --- | --- |
| Karten für Pegel, STI, C50, C80, D50, T20, T30, EDT | Muss | fertig | fertig | Größe unter *Karte* wählen |
| Karte der Ankunftszeit, für den Delay-Abgleich | Muss | teilweise | fertig | *Ausgabe → Diagramme und Bilder*. In 0.1.0 nur in Python |
| Einzelne Terz oder alle zusammen | Muss | teilweise | fertig | Unter *Karte*. Bereiche mit *bis Terz* ab 0.1.1, darüber lassen sich auch Oktaven einstellen. Pegel wahlweise mit oder ohne A-Bewertung ab 0.2.1 |
| Raster der Karte: 2 bis 0,1 m | Muss | teilweise | fertig | Ab 0.1.1 *Raster* unter *Rechnen*. In 0.1.0 Fläche links anklicken, dann *Eigenschaften → Raster*. Ab 0.2.1 bleiben Ergebnisse beim Wechsel des Rasters gültig |
| Farbskalen, Isolinien, Zielbereich, Toleranzband | Muss | fertig | fertig | *Farben, Linien und Ziel* unter der Karte. Ab 0.2.1 Toleranzband auch um Mittel oder Median der Karte |
| Anteil einzelner Lautsprecher zeigen (Stumm, Solo) | Muss | teilweise | fertig | Stumm über das Häkchen links, ab 0.2.1 auch für Ordner, in denen Lautsprecher im Projektbaum liegen. Solo unter *Bearbeiten* ab 0.1.1 |
| 3D-Ansicht mit Karte, Abstrahlkegel, Abstände messen, Blick vom Hörplatz | Muss | fertig | fertig | Menü *Ansicht* und *Eigenschaften*. Das Mausrad zoomt erst ab 0.2.1, mit Umschalt feiner, davor mit der rechten Taste ziehen. Ab 0.2.0 auch die Maße des Raums: links *Raum* anklicken, und das Dach ab einer Höhe durchsichtig: *Dach* in der Werkzeugleiste. Ab 0.2.0 Lautsprecher in echter Größe oder als 3D-Modell: *Eigenschaften → Gehäuse und 3D-Modell*. Ab 0.2.1 Nummern statt Namen im Bild, der volle Name erscheint unter der Maus |
| Schnittebenen, waagrecht und senkrecht | Muss | teilweise | fertig | *Einfügen → Schnittebene*. Ab 0.1.1 im 3D-Bild sichtbar und verschiebbar, in 0.1.0 nur über Zahlen unter *Eigenschaften*. Ab 0.1.2 mit einstellbarem Abstand zu Wänden und Einbauten, damit auch Nachhall und Kennwerte gehen |
| Diagramme je Hörplatz | Muss | fertig | fertig | *Ausgabe → Diagramme und Bilder*. Ab 0.2.0 auch als *Detailauswertung* unter dem 3D-Bild. Auflösung bis 600 dpi und bis zu 16 wählbare Hörplätze je Diagramm ab 0.2.1, ebenso heranholen, verschieben, Achsen einstellen und Werte unter der Maus ablesen |
| Publikumsflächen gemeinsam auswerten | Soll | offen | offen | Ab 0.2.1 fertig: links die Überschrift *Publikumsflächen* anklicken, dazu *Ausgabe → Diagramme und Bilder* und der Report. Dazu eine gemeinsame Karte mehrerer Flächen: Knopf *Nur diese Fläche* über der Karte |
| Reflexionswege | Soll | teilweise | fertig | *Ausgabe → Diagramme und Bilder*: Reflektogramm, ab 0.1.1 auch Wege im Saal. Ab 0.2.0 direkt im 3D-Bild, auch für alle Hörplätze, und Pegel relativ zum Direktschall. Filter nach Ordnung, Zeit und Pegel ab 0.2.1 |
| Polardiagramm und Abstrahlballon | Soll | fertig | fertig | *Ausgabe → Diagramme und Bilder*. Ab 0.2.0 auch beim Anklicken des Lautsprechers, der Ballon drehbar. Ab 0.2.1 dazu das Richtdiagramm, horizontal, vertikal oder beides |
| Stärkemaß G, Schwerpunktzeit Ts, Echo-Kriterium | Soll | fertig | fertig | als Größe der Karte. G nur, wenn beim Rechnen genau ein Lautsprecher aktiv ist; ab 0.1.2 steht das sofort da, nicht erst nach langer Rechnung |
| Seitenschallgrad LF und IACC | Kann | teilweise | teilweise | LF als Karte. IACC ab 0.2.1 an den Hörplätzen einer Impulsantwort, mit Kugelkopf |
| Animation der Wellenausbreitung | Kann | offen | offen | Ab 0.2.1 fertig: *Ausgabe → Wellenausbreitung als Animation*, speichern als animiertes GIF |
| Export als PDF, PNG, SVG, CSV, WAV, SOFA, glTF | ohne Angabe | fertig | fertig | Menü *Ausgabe* |

## Bedienung

Die Vorgaben zu Einstieg, Eingaben, Meldungen und Sicherung sind umgesetzt, dazu gehören Komma und Punkt, die Abfrage
fehlender Einheiten bei DXF und verständliche Fehlermeldungen. Offen oder unsicher ist:

| Vorgabe | Priorität | 0.1.0 | 0.1.1 | Hinweis |
| --- | --- | --- | --- | --- |
| Oberfläche auf Deutsch und Englisch | ohne Angabe | teilweise | teilweise | Bis 0.1.1 Oberfläche nur deutsch, Report auch englisch. Ab 0.1.2 auch die Oberfläche englisch, wählbar unter *Datei → Einstellungen*; ab 0.2.0 auch die Anleitungen |
| Warnung vor dem Weitergeben von Herstellerdaten im Projekt | ohne Angabe | teilweise | fertig | Ab 0.1.1 *Datei → Kopie zum Weitergeben*. **In 0.1.0 selbst darauf achten:** Projektdateien enthalten die Daten der verwendeten Lautsprecher |
| Sofort sichtbar, dass gearbeitet wird | Muss | teilweise | fertig | 0.1.0 zeigt es nur beim Rechnen. Beim Wechsel der Karte und beim Import dort kurz warten. Ab 0.1.2 kommen alle Größen gleich mit der Rechnung, die Karte wechselt danach sofort. Startbild ab 0.2.1 |
| Veraltete Ergebnisse direkt neu berechnen | Soll | offen | fertig | Ab 0.1.1 Rechtsklick auf das Ergebnis oder F5. In 0.1.0 noch einmal mit denselben Einstellungen rechnen |
| Alle Orte und alle Verfahren auf einmal rechnen | Soll | teilweise | fertig | Ab 0.1.1 *Alle Orte* und *Alle Verfahren* unter *Rechnen*. In 0.1.0 nur alle Publikumsflächen und Varianten |
| Einfügen per Rechtsklick im Projektbaum | Soll | offen | fertig | In 0.1.0 über das Menü *Einfügen* |
| Ausschneiden, Kopieren, Einfügen, Verdoppeln, Umbenennen und Löschen im Menü und per Rechtsklick | Soll | teilweise | fertig | In 0.1.0 im Menü *Bearbeiten* nur Verdoppeln (Lautsprecher und Hörplätze) und Löschen; umbenennen unter *Eigenschaften* |
| Temperatur und Luftfeuchte | Muss | teilweise | fertig | Ab 0.1.1 *Bearbeiten → Temperatur und Feuchte*. 0.1.0 rechnet immer mit 20 °C und 50 % |
| Einfacher Modellierer für Säle ohne 3D-Modell | ohne Angabe | teilweise | teilweise | Im Fenster nur Rechtecksaal. Ab 0.1.2 Baumodus *Saal bauen* mit Dächern, Bühne, Rängen, Tribünen und Stützen, mit der Maus auf einem Raster zu bearbeiten, und mit freiem Grundriss aus einzelnen Ecken; Nullpunkt auf der Mittellinie und verschiebbar. Wand oder Bodenstelle für ein Teil im Bild anklicken, die Wand ist hervorgehoben. Dazu ab 0.1.2 *Datei → Grundriss aus DXF-Plan*, auch zum Nachzeichnen. Raumteile mit verschiedenen Höhen nur in Python |

## Genauigkeit und Technik

| Vorgabe | Ziel | 0.1.0 | 0.1.1 | Bisher |
| --- | --- | --- | --- | --- |
| Nachhallzeit ab 500 Hz | höchstens 5 % Abweichung | teilweise | teilweise | Ohne Anpassung der Materialien rund 15 % (drei gemessene Räume). In der Nikolauskapelle Aachen 4,3 % (125 Hz bis 4 kHz), dort waren die Materialien angepasst |
| C80 | höchstens 1 dB | teilweise | teilweise | 1,1 bis 2,2 dB ohne Anpassung |
| STI | höchstens 0,03 | teilweise | teilweise | In vier gemessenen Räumen im Mittel 0,01 bis 0,03, an einzelnen Plätzen bis 0,08. Geprüft ohne Störgeräusch und mit einer Quelle, noch nicht mit einer Anlage |
| Bass bis 250 Hz | wie oben | teilweise | teilweise | In einem gemessenen Seminarraum im Mittel 20 % zu lang, obwohl die Materialien angepasst waren |
| Karte folgt beim Ziehen | unter 1 s | fertig | fertig | 17 ms im Beispielsaal, rund 0,1 s als Vorschau bei zwei großen Arrays |
| Ganzer Saal mit 2.000 Flächen | unter 10 min | fertig | fertig | rund 37 s mit einem Lautsprecher und 100 Hörplätzen |
| Windows, macOS, Linux | alle drei | fertig | fertig | Pakete für alle drei, noch nicht signiert: Beim ersten Start erscheint eine Warnung |
| Grafikkarte zum Rechnen | optional | offen | offen | Ab 0.1.2 teilweise: Nachhall (Ray Tracing) ab 300 Plätzen, geprüft auf einer NVIDIA-Karte unter Windows. Karten von AMD und Apple sind noch zu testen (*Datei → Einstellungen → Grafikkarte prüfen*), der Bassbereich rechnet auf dem Prozessor, ab 0.2.1 bei Impulsantworten gleichzeitig mit der Karte |

Einzelheiten zur Genauigkeit stehen unter [Validierung](validierung.md).
