# Akufora: Änderungen

[English version](https://github.com/schweizp/akufora/blob/main/CHANGELOG.en.md)

Was sich in jeder Version für die Anwendung ändert, die neueste zuerst. Welche Version läuft, steht unter
*Hilfe → Über Akufora*. Was insgesamt schon geht und was fehlt, steht im
[Umsetzungsstand](https://github.com/schweizp/akufora/blob/main/docs/umsetzungsstand.md).

## 0.2.1, 01.01.2027

Projektdateien aus 0.1.0 bis 0.2.0 lassen sich weiter öffnen. Umgekehrt öffnet 0.2.0 Projekte nicht, in denen das Toleranzband dem
Mittel oder Median folgt, und kennt Ordner für Lautsprecher und Ergebnisse ohne Rohdaten nicht. Arbeitet ihr zu mehreren an einem
Projekt, wechselt am besten gemeinsam.

### Neu

- **Pegel mit oder ohne A-Bewertung:** Unter *Karte* und bei den Bildern lässt sich die *Bewertung* wählen, unbewertet etwa, um den
  Bass zu beurteilen. Bisher war sie fest vorgegeben.
- **Reflexionswege filtern:** Der Knopf *Filter* beim Reflektogramm zeigt nur Reflexionen 1. Ordnung, nur frühe oder nur laute, im
  Diagramm und im Saal.
- **Verfahren in Bildern:** *Hilfe → Kenngrößen und Verfahren erklärt* zeigt, wie Akufora den Schall im Saal verfolgt und welche Töne
  und welcher Teil des Schalls in jedem Verfahren stecken.
- **Hinweis auf ungleichmäßigen Nachhall:** Dämpfen zum Beispiel nur Boden und Decke, ist die Nachhallzeit T30 unsicher. Akufora sagt das
  jetzt samt Grund, schon vor dem Rechnen, beim Ergebnis und im Report.
- **Varianten in der Werkzeugleiste:** Hat ein Projekt Varianten, steht die Auswahl jetzt oben neben *Akustik rechnen* statt klein über
  dem Projektbaum. So ist immer zu sehen, welcher Stand gezeigt und geändert wird. *Rückgängig* und *Wiederholen* zeigen dafür nur noch
  ihr Symbol.
- **Varianten schneller bearbeiten:** Der neue Knopf *Varianten* in der Werkzeugleiste legt an, kopiert, benennt um und löscht. Mit *Mit
  Ergebnissen kopieren* behält die Kopie ihre Rechnungen; bisher begann jede Variante leer.
- **Ordner für Lautsprecher:** Im Projektbaum lassen sich Lautsprecher in Ordner legen, etwa *Delays* oder *Rang*. Das Häkchen am
  Ordner schaltet alle darin ein und aus, auch *Nur diesen Ordner einschalten (Solo)* geht. An der Rechnung ändern Ordner nichts.
- **Werte unter der Maus:** In Diagrammen und Karten der Detailauswertung und unter *Ausgabe → Diagramme und Bilder* stehen die Werte
  neben dem Mauszeiger, etwa Frequenz und Pegel aller Kurven. Auch der Abstrahlballon zeigt Richtung und Pegel.
- **Karten nebeneinander mit Auswahl:** Der Knopf *Varianten* neben dem Bild legt fest, welche Varianten zu sehen sind. Bisher waren es
  immer alle mit demselben, aktuellen Ergebnis.
- **Startbild:** Beim Start erscheint sofort ein Bild mit Name und Version, bis das Fenster da ist.
- **Maus einstellen:** Unter *Datei → Einstellungen* lässt sich wählen, ob die mittlere Taste im 3D-Bild verschiebt oder dreht und in welche
  Richtung das Mausrad heranholt.
- **Größe und Rechenzeit:** Ein Klick auf ein Ergebnis zeigt unter *Eigenschaften*, wie lange die Rechnung gedauert hat und wie viel Platz sie
  braucht, dazu Raster und Genauigkeit. Die Überschrift *Ergebnisse* zeigt die Summen, die Größe der Projektdatei und die größten Ergebnisse.
- **Viel kleinere Kopien mit Karten:** Beim Weitergeben und Hochladen lassen sich die Rohdaten der Flächen weglassen. Karten, Kennwerte,
  Vergleich und Report bleiben, aus Gigabytes werden meist einige zehn MB. Beim Hochladen ist das jetzt vorgewählt, bisher war es die Kopie ohne Ergebnisse.
- **Publikumsflächen vergleichen:** Ein Klick auf die Überschrift *Publikumsflächen* im Projekt zeigt Frequenzgang, Nachhallzeit und Verteilung
  aller Flächen in einem Bild, dazu die Werte für alle zusammen. Einzelne Flächen lassen sich abwählen. Dieselben Bilder gibt es unter
  *Ausgabe*, und der Report enthält den Vergleich von selbst.
- **Eine Karte für mehrere Publikumsflächen:** Die Ansicht von oben in der Detailauswertung kann mehrere Flächen gemeinsam zeigen, mit einer
  Farbskala. Der Knopf über der Karte wählt sie aus, zuerst steht dort *Nur diese Fläche*. Das geht auch unter *Ausgabe → Diagramme und
  Bilder*, und der Report enthält die gemeinsame Karte von selbst.
- **Feiner zoomen:** Mit gedrückter Umschalttaste holt das Mausrad in kleinen Schritten heran, im 3D-Bild, im Plan und beim Abstrahlballon.
- **Richtdiagramm für Lautsprecher:** Die Detailauswertung zeigt in einem farbigen Bild, wie breit eine Box je Terz abstrahlt, horizontal und
  vertikal, mit einer Linie bei −6 dB. *Horizontal*, *Vertikal* oder beides ist wählbar, auch beim Polardiagramm und unter
  *Ausgabe → Diagramme und Bilder*. Das geht auch für Line-Arrays und Sub-Arrays.
- **Report auf der Web-Plattform:** Beim Hochladen und bei der Kopie zum Weitergeben legt Akufora auf Wunsch je Variante den Report als PDF
  dazu, beim Hochladen ist das vorgewählt. Im Browser steht er neben der 3D-Ansicht zum Herunterladen, für alle mit dem Recht *lesen*.
  Bei großen Projekten dauert das Vorbereiten dadurch länger; der Haken *Report als PDF dazulegen* schaltet es ab.
- **Wellenausbreitung als Animation:** *Ausgabe → Wellenausbreitung als Animation* zeigt in Zeitlupe, wie ein tiefer Impuls aus allen
  eingeschalteten Lautsprechern durch den Saal läuft, auf Wände trifft und sich überlagert. Die Ebene ist wählbar, und der Film lässt sich als
  animiertes GIF speichern, etwa für eine Präsentation.
- **Wie räumlich klingt es?** Bei Impulsantworten steht je Hörplatz der Wert IACC in Tabelle, Report und CSV. Er sagt, wie ähnlich der Schall
  an beiden Ohren ist: je kleiner, desto räumlicher. Vorhandene Ergebnisse dafür neu rechnen.
- **Wie sicher ist T30?** *Ausgabe → Einfluss geschätzter Materialwerte auf T30* rechnet mit abweichenden Absorptions- und Streugraden und
  nennt je Hörplatz, zwischen welchen Werten T30 dann liegt. Der Bereich steht auch beim Ergebnis und im Report. Daneben steht, wie weit T30 schon ohne
  diese Abweichungen schwankt, weil die Strahlen zufällig starten. Andere Fehler im Modell,
  etwa fehlende Flächen, deckt er nicht ab.
- **Diagramme und Karten heranholen:** In der Detailauswertung und unter *Ausgabe → Diagramme und Bilder* holt das Mausrad heran, Ziehen
  verschiebt, und ein Doppelklick zeigt wieder alles. Über der Beschriftung einer Achse ändert das Mausrad nur diese. *Achsen …* legt Anfang
  und Ende als Zahlen fest. Gespeichert und kopiert wird der gezeigte Ausschnitt.
- **Toleranzband um Mittel oder Median:** Unter *Farben, Linien und Ziel* kann das Ziel jetzt dem Mittel oder dem Median jeder Karte
  folgen, auch nach einer neuen Rechnung. Ein neues Band beginnt mit dem Mittel und ±3 dB. Projekte mit dieser Wahl öffnet erst 0.2.1.
- **Schärfere Bilder:** PNG-Bilder und die Zwischenablage gibt es auch mit 300 und 600 dpi, für den Druck.

### Verbessert

- **Ergebnisse bleiben beim Wechsel des Rasters gültig:** Wer nur das Raster einer Fläche oder Schnittebene umstellt, behält die
  bisherige Karte in ihrem Raster, sie gilt nicht mehr als veraltet. Das neue Raster zählt ab der nächsten Rechnung. Der Direktschall rechnet weiter von selbst nach.
- **Fortschritt beim Öffnen und Speichern:** Bei großen Projekten stehen jetzt die Größe und der Verlauf da, nicht nur ein laufender Balken.
- **Fortschritt in Prozent beim Rechnen:** Direktschall und Reflexionen zeigen jetzt, welcher Anteil der Plätze fertig ist. Bisher lief dort
  nur ein Balken hin und her, bei feinem Raster minutenlang. Bei der Anpassung der Materialien, beim Einfluss geschätzter Materialwerte und
  beim Report läuft der Balken jetzt einmal durch, statt immer wieder von vorn zu beginnen oder gar nichts anzuzeigen.
- **Feines Raster braucht viel weniger Arbeitsspeicher:** Direktschall mit Reflexionen auf 12.000 Plätzen kam im Test mit 0,2 statt 2,1 GB
  aus. An den Ergebnissen und der Rechenzeit ändert sich nichts.
- **Größe beim Öffnen und Speichern erklärt:** Neben der Zahl steht jetzt, was sie bedeutet: die Größe der Projektdatei oder der
  Rechenergebnisse in der Datei.
- **Bis zu 16 Kurven je Diagramm:** Bisher waren es acht. Ab der neunten sind die Linien gestrichelt. Hat ein Projekt mehr Hörplätze, wählst
  du am Knopf über dem Diagramm, welche es zeigt, auch unter *Ausgabe → Diagramme und Bilder*. Im Report verteilen sie sich auf mehrere Diagramme.
- **Materialien schneller an eine Messung angepasst:** Mit mehreren Lautsprechern dauert es rund ein Drittel weniger, weil je zwei
  gleichzeitig gerechnet werden. Die Ergebnisse sind dieselben.
- **Impulsantworten schneller fertig:** Rechnet die Grafikkarte den Nachhall, läuft der Bassbereich jetzt gleichzeitig auf dem Prozessor
  statt danach. Im Stadtsaal mit 2.576 Plätzen spart das rund 9 Sekunden.
- **Bassbereich schneller:** Akufora sucht beim Rechnen selbst, mit wie vielen Prozessorkernen es am schnellsten geht, denn mehr sind oft
  langsamer. Auf dem Testrechner spart das 10 bis 18 % der Zeit, an den Ergebnissen ändert sich nichts.
- **Zeitpunkt der Rechnung:** Unter *Eigenschaften* steht bei neuen Ergebnissen auf die Sekunde genau, wann sie fertig waren.
- **Nummern statt Namen in den Karten:** Lautsprecher stehen als Zahl und Hörplätze als Buchstabe im Bild, die Namen in einer Legende
  darunter. So bleibt die Karte frei, und nichts überlagert sich mehr. Dieselben Nummern stehen im Projektbaum und in den Listen des Reports.
  Im 3D-Bild zum Drehen fassen sich dicht stehende Nummern zusammen, etwa „3–8“; den vollen Namen zeigt es beim Anklicken oder unter der Maus.
- **Hörplatz überall markiert:** Ein Klick auf eine Zeile der Tabelle *Hörplätze* wählt den Platz im 3D-Bild und im Projekt. Wer ihn
  dort anklickt, sieht seine Zeile markiert.
- **Verschieben ohne mittlere Taste:** Im 3D-Bild verschiebt jetzt auch Ziehen mit der rechten Maustaste, die bisher heranholte, oder mit
  der linken bei gedrückter Umschalttaste.
- **Projektdateien etwa halb so groß:** Bei großen Sälen mit Nachhall oder Impulsantworten halbiert sich die Datei ungefähr, beim Speichern,
  Weitergeben und Hochladen. Karten und Kennwerte bleiben gleich. Vorhandene Projekte werden kleiner, sobald man sie einmal speichert.
- **Schraffur besser zu sehen:** Plätze außerhalb des Zielbereichs und mit hörbarem Echo sind enger schraffiert, mit schwarzen, hell
  gesäumten Linien. So heben sie sich von jeder Farbe ab, im 3D-Bild und in der Karte von oben.
- **Farben, Linien und Ziel:** Die Pfeile an den dB-Feldern gehen jetzt in Schritten von 0,5 dB statt bis zu 3 dB.
- **Startseite:** *Zuletzt geöffnet* steht jetzt als eigene Spalte ganz links, mit bis zu fünf Projekten statt drei, jedes mit Name und
  Ordner.
- **Variante beim Rechnen wählen:** Unter *Rechnen* steht jetzt, welche Variante gerechnet wird. *Alle Varianten* steht in derselben Liste
  statt als eigenes Häkchen darunter.
- **Lautsprecher schneller ein- und ausschalten:** *Nur diesen* und *Alle* stehen jetzt auch unter *Eigenschaften*, und das Häkchen an der
  Überschrift *Lautsprecher* schaltet alle auf einmal.
- **Hersteller des Lautsprechers:** Er steht jetzt unter *Eigenschaften* beim Typ.
- **Installieren auf dem Mac:** Beim Öffnen des Pakets zeigt ein Bild mit Pfeil, wohin Akufora gehört und was beim ersten Öffnen zu tun ist.
- **Reihenfolge der Verfahren:** *Nachhall und Kennwerte* steht jetzt an dritter Stelle, beim Rechnen und in der Hilfe.
- **Ruhigere Nummern im 3D-Bild:** Beim Drehen flackerten dicht stehende Nummern, weil sie sich ständig neu zusammenfassten. Jetzt bleiben
  sie beim Ziehen beisammen und ordnen sich erst neu, wenn genug Platz ist oder du die Maus loslässt.
- **Kleinere Würfel im 3D-Bild:** Hörplätze und alle Punkte zum Anfassen, etwa an Publikumsflächen, Bauteilen und am Ziel eines
  Lautsprechers, sind jetzt gleich groß: 15 cm, und nur so viel mehr, dass sie von weitem sichtbar bleiben.
  Anklicken lassen sie sich so leicht wie bisher.

### Behoben

- **Hochladen großer Projekte:** Dauerte es nach der Übertragung länger als 30 Sekunden, bis der Server antwortet, meldete Akufora
  eine abgerissene Verbindung, obwohl alles angekommen sein konnte. Jetzt wartet es bis zu zehn Minuten; abbrechen kannst du jederzeit.
- **Varianten wechseln:** Eine neue Variante hat jetzt wirklich keine Ergebnisse, bis du sie rechnest. Bisher erschien dort von selbst der
  Direktschall des anderen Stands. Beim Zurückwechseln verschwindet auch die eigene Karte nicht mehr, wenn der andere Stand noch nicht
  gerechnet ist; darunter steht dann *Ohne Differenz*.
- **Mittelwert über mehrere Flächen:** Hatten die Flächen verschiedene Raster, zählte die feiner gerechnete zu viel. Jetzt zählen
  Quadratmeter. Die Werte je Fläche waren richtig.
- **Report bei großen Projekten:** Mit Ergebnissen von mehreren GB konnte er gleich am Anfang mit einem Fehlerbericht abbrechen. Er
  startet jetzt auch deutlich schneller und braucht weniger Arbeitsspeicher.
- **Sehr große Ergebnisse:** Eine einzelne Rechnung mit mehr als 4 GB Ergebnis ging unter Windows am Ende verloren.
- **Falscher Pegel bei einzelnen Plätzen:** Unter dem Frequenzgang eines einzelnen Platzes stand bei Ergebnissen mit Nachhall der
  Summenpegel des ersten Platzes, ebenso in Tabellen, die über Python nur für einzelne Plätze entstehen. Die Kurven selbst und die Karten waren richtig.
- **Sprache auf dem Mac:** Akufora konnte englisch starten, obwohl das System auf Deutsch eingestellt ist. Jetzt gilt die Sprache aus
  den Systemeinstellungen, auch eine eigene Wahl für Akufora dort.
- **Heranholen endete mitten im Raum:** Nach dem Verschieben im 3D-Bild ging es manchmal nicht näher heran, wie an einer unsichtbaren Wand.
  Jetzt geht es immer bis dicht an das, was unter dem Mauszeiger liegt.
- **3D-Bild reagierte nicht mehr:** Lag der ganze Saal hinter der Kamera, etwa nach starkem Heranholen mit dem Trackpad, brachte jede
  Mausbewegung eine neue Fehlermeldung, und Akufora war nicht mehr zu bedienen. Jetzt geht das Heranholen nicht mehr am Saal vorbei, und
  derselbe unerwartete Fehler meldet sich höchstens einmal pro Minute.
- **Bereiche auf dem Mac verbreitern:** Die Grenzen zwischen *Projekt*, *Eigenschaften* und dem 3D-Bild waren kaum zu fassen, stattdessen
  drehte sich der Saal. Sie sind jetzt breiter.
- **Zuletzt geöffnet:** Dateien, die es nicht mehr gibt, stehen nicht mehr in der Liste. Solche auf einem USB-Stick oder Netzlaufwerk
  erscheinen wieder, sobald es erreichbar ist.
- **Mausrad im 3D-Bild:** Es holte den Saal bisher nicht heran. Jetzt geht es, und zwar dorthin, wo der Mauszeiger steht.
- **Projektbaum:** Er springt nicht mehr, wenn sich unter *Eigenschaften* ein Wert ändert oder ein Lautsprecher an- oder abgeschaltet wird.
- **Hochladen auf die Web-Plattform:** *Datei → Auf die Web-Plattform hochladen* brach in 0.2.0 immer mit einem Fehlerbericht ab.
  Auch die Übertragung über eine echte Internetleitung geht jetzt, beim Hochladen und beim Öffnen von der Plattform.

## 0.2.0, 31.12.2026

**Auf dem Mac bitte aktualisieren:** Version 0.1.2 kann dort abstürzen.

Projektdateien aus 0.1.0 bis 0.1.2 lassen sich weiter öffnen. Umgekehrt öffnet 0.1.2 Projekte nicht, in denen eine Besetzung
gewählt ist. Die Web-Plattform ist noch nicht in Betrieb, die Menüpunkte dafür sind schon eingebaut.

### Neu

- **Detailauswertung unter dem 3D-Bild:** Hörplatz, Lautsprecher, Publikumsfläche oder Schnittebene anklicken, und die Diagramme
  dazu stehen sofort da: Frequenzgang, Nachhallzeit, Energie-Zeit-Kurve, Impulsantwort, Reflektogramm, Karte, Ankunftszeit und
  Abstrahlung. Sie laufen bei Änderungen mit, auch beim Ziehen mit der Maus. Geht etwas gerade nicht, steht dort der Grund und
  was hilft. Ein- und ausblenden unter *Ansicht → Detailauswertung*.
- **Reflexionswege im Saal:** Beim Reflektogramm in der Detailauswertung zeigt *Wege im Saal* die Schallwege zum Hörplatz direkt
  im 3D-Bild. Ein Klick auf einen Punkt im Diagramm hebt den zugehörigen Weg hervor. So ist sofort zu sehen, welche Wand oder
  Decke eine starke Reflexion verursacht. Die Überschrift *Hörplätze* im Projektbaum zeigt die stärksten Wege aller Hörplätze
  zugleich, ein Klick auf einen Lautsprecher nur seine.
- **Relative Pegel im Reflektogramm:** Mit *Relative Pegel* zählt der Direktschall als 0 dB, und jede Reflexion zeigt direkt, wie
  viel leiser oder lauter sie ist. Geht in der Detailauswertung und unter *Diagramme und Bilder*.
- **Publikumsflächen in Ohrhöhe:** *Ohrhöhe* in der Werkzeugleiste oder im Menü *Ansicht* hebt Umriss und Karte im 3D-Bild vom
  Boden auf die Ohrhöhe. Daneben lässt sich die Deckkraft der Karte einstellen. Dünne Linien zeigen, zu welchem Boden die
  Fläche gehört. Ohne eigene Wahl bleibt alles wie bisher.
- **Dach durchsichtig:** *Dach* in der Werkzeugleiste oder im Menü *Ansicht* macht alles über einer einstellbaren Höhe
  durchsichtig, auch Träger und den oberen Teil der Wände. So verdecken aufwendige Dachkonstruktionen den Saal nicht mehr, und
  Klicks gehen hindurch. Höhe und Deckkraft stehen daneben im selben Rahmen, auch unter *Einstellungen*. Gerechnet wird mit dem ganzen Raum.
- **Lot unter den Hörplätzen:** Eine dünne Linie führt von jedem Hörplatz zum Boden. So ist seine Höhe im 3D-Bild zu erkennen.
- **Maße des Raums nachsehen:** Unter *Akustik rechnen* zeigt ein Klick auf *Raum* im Projektbaum Länge, Breite, Höhe, Volumen,
  Oberfläche und Teile unter *Eigenschaften*. Zum Ändern führt dort ein Knopf zu *Saal bauen*.
- **Abstrahlballon zum Drehen:** Lautsprecher, Line-Array oder Sub-Array anklicken und in der Detailauswertung *Abstrahlballon*
  wählen. Mit der Maus drehen und zoomen, daneben die Terz einstellen.
- **Kopie ohne Rechenergebnisse:** *Datei → Kopie zum Weitergeben* lässt auf Wunsch die Ergebnisse weg. Aus mehreren GB werden so
  meist wenige MB. Welche Rechnungen es gab, steht mit in der Datei: Nach dem Öffnen startet *Offene Rechnungen starten* sie
  nacheinander mit denselben Einstellungen, auch in den Varianten. Version 0.1.2 öffnet die Datei auch, kennt aber die Liste nicht.
- **3D-Ansicht für den Browser:** *Datei → Kopie zum Weitergeben* legt auf Wunsch Saal, Lautsprecher und Karten als fertige
  3D-Modelle in die Kopie. Gedacht ist das für die Web-Plattform, die noch in Arbeit ist. Ältere Versionen öffnen solche Kopien auch.
- **Auf die Web-Plattform hochladen:** *Datei → Auf die Web-Plattform hochladen* legt das Projekt direkt dort ab, als neues Projekt oder
  als neue Fassung eines vorhandenen. Das Passwort wird nicht gespeichert. Die Plattform selbst ist noch in Arbeit.
- **Von der Web-Plattform öffnen:** *Datei → Von der Web-Plattform öffnen* holt die neueste Fassung, zum Bearbeiten oder nur zum Ansehen.
  Zum Bearbeiten hat ein Projekt immer nur eine Person; wer es auch braucht, kann anfragen. Akufora bemerkt beim Hochladen außerdem,
  wenn in deiner Datei Änderungen von jemand anderem fehlen.
- **Lautsprecher in echter Größe:** Mit den Außenmaßen aus dem Datenblatt stehen Boxen und Line-Arrays maßstäblich im
  3D-Bild, im Report und im glTF-Export. Lautsprecher anklicken, dann *Gehäuse und 3D-Modell* unter *Eigenschaften*. Ohne
  Maße steht dort ein Trichter als Symbol. Auf die Ergebnisse hat das Gehäuse keinen Einfluss.
- **3D-Modelle für Lautsprecher:** Dort lässt sich auch ein Modell als GLB, glTF, OBJ, DXF oder SKP laden, mit Vorschau. Es
  gilt für alle Boxen dieses Typs und auch in neuen Projekten.
- **Gehäuse für viele Lautsprecher auf einmal:** *Datenbank → … aus Ordner importieren* nimmt auch Gehäusedaten (JSON) und
  ordnet sie den Lautsprechern in der Datenbank zu. Was sich nicht eindeutig zuordnen lässt, steht am Ende in der Liste.
- **Besetzung der Publikumsflächen:** Stühle und Publikum schlucken viel mehr Schall als ein blanker Boden. Unter *Eigenschaften →
  Besetzung* steht jetzt, womit Akufora in der Fläche rechnet: besetzte oder leere Stuhlreihen, ein anderes Material aus der
  Datenbank oder wie der Boden. Neue Flächen auf hartem Boden fragen gleich danach. So lassen sich leer und besetzt auch als
  Varianten vergleichen. **Bitte vorhandene Projekte prüfen:** Bisher galt immer der Boden darunter. Ist er blank und hat keine
  eigene Schicht für Bestuhlung, war der Nachhall für den besetzten Saal zu lang. Akufora weist jetzt vor dem Rechnen darauf hin.
- **Materialien an eine Messung anpassen:** *Varianten → An gemessene Nachhallzeit anpassen* ändert die Absorptionsgrade so, dass
  die gerechnete Nachhallzeit zur gemessenen passt. Die Messwerte lassen sich eintippen oder aus Aufnahmen lesen, etwa von einem
  platzenden Luftballon. Welche Materialien sich ändern dürfen, wählt ihr selbst. Das Ergebnis wird eine neue Variante, der
  bisherige Stand bleibt.
- **Dokumente auf Englisch:** Anleitung, Praxistest, Installation, Umsetzungsstand, diese Änderungen und die übrigen Dokumente
  für Anwender gibt es jetzt auch auf Englisch. Mit englischer Oberfläche öffnet das Menü *Hilfe* die englische Fassung.

### Verbessert

- Die Tabelle *Hörplätze* liegt jetzt als Reiter neben der Detailauswertung. Die Aufteilung des Fensters beginnt deshalb einmal
  von vorn.
- **Impulsantworten sind schneller fertig:** Im Stadtsaal mit 2.576 Plätzen dauert die Rechnung 87 statt 136 Sekunden, vor allem
  weil Akufora die Kenngrößen schneller auswertet. Rechnet ihr ein altes Projekt neu, weichen einzelne Plätze etwas ab, weil der
  Nachhall neu gewürfelt wird. Im Mittel bleiben die Werte gleich.

### Behoben

- **Fremde Projektdateien sicher öffnen:** Eine böswillig präparierte Projekt-, Lautsprecher- oder SOFA-Datei konnte Inhalte anderer
  Dateien deines Rechners in das Projekt holen. Beim Weitergeben wären sie mitgegangen. Namen aus einer Datei konnten außerdem Bilder
  aus dem Netz laden oder als Link in Meldungen erscheinen. Beides geht nicht mehr. Bis zu dieser Version nur Dateien von Personen
  öffnen, denen du vertraust.
- **Absturz auf dem Mac:** Akufora konnte beim Start und beim Arbeiten abstürzen.
- **CSV-Export:** Texte stehen in Anführungszeichen. So verrutschen Spalten auch dann nicht, wenn ein Name Komma oder Strichpunkt enthält.

## 0.1.2, 30.12.2026

Projektdateien aus 0.1.0 und 0.1.1 lassen sich weiter öffnen.

### Neu

- **Säle ohne 3D-Modell bauen:** *Saal bauen* ersetzt *Rechtecksaal anlegen*. Mit Satteldach oder schräger Decke, Bühne,
  Bühnenhaus, Rängen, Tribünen, Stützen und Feldern für Vorhänge, Fenster oder Bestuhlung. Der Saal lässt sich später ändern.
- **Freier Grundriss:** Der Saal muss nicht mehr rechteckig sein. Ecken lassen sich einfügen, löschen, mit der Maus ziehen oder als
  Zahlen eingeben, etwa für L-förmige oder schräge Säle. Ränge und Wandfelder liegen an jeder Wand, Ränge auch nur an einem Teil.
- **Grundriss aus einem DXF-Plan:** *Datei → Grundriss aus DXF-Plan* liest einen 2D-Plan aus dem CAD-Programm. Umriss und
  Stirnwand anklicken, Höhe eingeben, fertig ist der Saal. Ergeben die Wände im Plan keinen geschlossenen Umriss, lässt er
  sich mit der Maus nachzeichnen. Danach geht es im Baumodus weiter.
- **Nullpunkt auf der Mittellinie:** Bei gebauten Sälen liegt er in der Mitte der Stirnwand, ein Lautsprecherpaar steht also bei
  gleich großen Werten links (−) und rechts (+). Er lässt sich mit der Maus oder unter *Eigenschaften* verschieben, auch bei
  importierten Modellen. Dabei bleibt alles an seinem Platz, und Ergebnisse bleiben gültig.
- **Baumodus im Hauptfenster:** Gebaut wird mit der Maus im 3D-Bild, im Grundriss und im Längsschnitt oder mit Zahlen unter
  *Eigenschaften*. Ein Raster mit einstellbarer Weite (0,10 m) lässt die Maße einrasten. Die Teile stehen im Projektbaum, mit
  Rechtsklick zum Kopieren, Verdoppeln, Umbenennen und Löschen.
- **Fläche für ein Teil anklicken:** Wandfelder, Ränge, Bodenfelder, Tribünen und Stützen kommen dorthin, wo man klickt, im
  Grundriss, im Längsschnitt oder im 3D-Bild. Schon vorher zeigt Akufora, welche Wand es ist und wo das Teil liegen wird. Die
  Wand des gewählten Teils ist in allen drei Bildern hervorgehoben, auch wenn sie aus der Liste kommt.
- **Publikumsflächen als Rechteck zeichnen:** *Einfügen → Publikumsfläche als Rechteck*, zwei Ecken auf dem Boden anklicken,
  fertig. So lassen sich auch in verwinkelten Sälen einzelne Bereiche rechnen. Jede Publikumsfläche lässt sich danach im
  3D-Bild an Würfeln verschieben und in der Größe ändern, Rechtecke auch über Länge, Breite und Drehung.
- **Oberfläche auf Englisch:** Menüs, Dialoge, Erklärungen und Meldungen gibt es jetzt auch auf Englisch. Akufora richtet sich
  nach der Sprache des Betriebssystems, umstellen lässt es sich unter *Datei → Einstellungen*, wirksam ab dem nächsten Start.
  Die Anleitungen und die Namen der mitgelieferten Materialien bleiben, wie sie sind.
- **Einstellungen** an einem Ort: *Datei → Einstellungen* mit Sprache für die Oberfläche, Sprache für Report und Tabellen,
  hellem oder dunklem Farbschema und der Grafikkarte, samt Knopf zum Prüfen der Karte.
- **Werkzeugleiste** mit den häufigsten Befehlen und dem Wechsel zwischen *Saal bauen* und *Akustik rechnen*.
- **Eigene Symbole** in Werkzeugleiste, Menüs und Projektbaum, passend zum hellen und dunklen Farbschema. Was fehlt, außerhalb
  des Raums liegt oder veraltet ist, erkennt man im Projektbaum jetzt auch am Symbol.
- **Delays vorschlagen:** *Bearbeiten → Delays vorschlagen* berechnet, wie viel Verzögerung Stützlautsprecher und Line-Arrays
  gegenüber der Hauptanlage brauchen, und zeigt, wie viel später sie auf ihren Plätzen ankommen.
- **Ausrichtung vorschlagen:** *Bearbeiten → Ausrichtung vorschlagen* sucht Azimut und Neigung für möglichst gleichmäßigen
  Direktschall und zeigt den Unterschied zu vorher.
- **Am Hörplatz anhören:** *Ausgabe → Am Hörplatz anhören* spielt Klatschen, eine Tonfolge oder eine eigene Aufnahme so ab, wie
  sie am Hörplatz mit Kopfhörer klingt, auf Wunsch mit gemessener Kopf-Übertragungsfunktion (HRTF) aus einer SOFA-Datei.

### Verbessert

- **Schnittebenen** halten beim Anlegen 0,2 m Abstand zu Wänden, Boden, Decke und Einbauten. Damit gehen auf ihnen auch Nachhall
  und Kennwerte. Der Abstand steht unter *Eigenschaften*. Solche Projekte lassen sich in 0.1.1 und älter nicht öffnen.
- **Breitband-Impulsantwort viel schneller:** Bei vielen Plätzen rechnet sie ein Vielfaches schneller, vor allem mit mehreren
  Lautsprechern. Ein Saal mit 3.000 m³, sechs Lautsprechern und 2.576 Plätzen (Raster 0,25 m) braucht rund 5 Minuten, vorher
  über eine Stunde. Dazu braucht sie deutlich weniger Arbeitsspeicher.
- **Rechnen auf der Grafikkarte:** Den Nachhall (Ray Tracing) rechnet ab 300 Plätzen die Grafikkarte, wenn der Rechner eine
  eigene hat. Der Saal mit 2.576 Plätzen von oben braucht damit gut 2 statt 5 Minuten. Vorher prüft Akufora die Karte kurz;
  passt etwas nicht, rechnet wie bisher der Prozessor. Abschalten geht unter *Einstellungen*. Getestet ist bisher nur eine Karte von NVIDIA, Rückmeldungen zu AMD
  und Apple sind willkommen.
- **Speichern zeigt, dass es läuft:** Dauert es länger, erscheint ein Fenster mit der verstrichenen Zeit. Große Projekte
  speichern außerdem deutlich schneller.
- **Karten wechseln sofort:** Stärkemaß G, C80, STI und alle anderen Größen entstehen jetzt gleich bei der Rechnung. Bisher
  rechnete Akufora sie erst beim Umschalten, bei Impulsantworten auf vielen Plätzen mehrere Minuten je Größe. Bei Ergebnissen
  aus älteren Projekten holt es das einmal nach, danach das Projekt speichern.
- Die Meldung, dass eine Größe berechnet wird, ist jetzt gelb hinterlegt und fett.
- Die Aufteilung des Fensters beginnt wegen der neuen Bereiche einmal von vorn.

### Behoben

- Dass das Stärkemaß G nur für einen einzelnen Lautsprecher gilt, stand erst nach minutenlanger Rechnung da. Akufora prüft das
  und Ähnliches jetzt vorher und nennt den Grund sofort.
- Um die Erklärung unter *Verfahren* und die Texte unter *Karte* blieb unnötig viel Leerraum, vor allem auf dem Mac.
- Auf dem Mac waren Auswahlfelder zum Teil zu schmal und schnitten ihren Text ab, etwa *Orte* unter *Rechnen*.

## 0.1.1 (Alpha), 28.12.2026

Projektdateien aus 0.1.0 lassen sich weiter öffnen.

### Neu

**Saal und Lautsprecher**

- **Flächen umgruppieren:** *Bearbeiten → Flächen umgruppieren* legt einzelne Flächen in eine andere oder neue Schicht, damit sie
  ein eigenes Material bekommen. Schichten lassen sich umbenennen.
- **Datenbank für Lautsprecher und Materialien:** Das Menü *Datenbank* importiert ganze ZIP-Dateien oder Ordner auf einmal. Die
  Einträge lassen sich durchsuchen, ansehen und löschen.
- **Solo:** Ein Befehl schaltet nur den gewählten Lautsprecher ein.
- **Ausschneiden, Kopieren und Einfügen** für Lautsprecher, Arrays, Hörplätze, Publikumsflächen und Schnittebenen, auch in eine
  andere Variante oder ein anderes Projekt.
- **Rechtsklick im Projektbaum:** Auf den Überschriften fügt er Neues ein, auf den Einträgen bietet er die passenden Befehle.

**Rechnen**

- **Alles auf einmal, etwa über Nacht:** *Alle Orte* und *Alle Verfahren* rechnen alles nacheinander. Ein Fehler hält die übrigen
  Rechnungen nicht auf, und der Rechner bleibt solange wach.
- **Raster der Karten:** beim Rechnen von 2 m bis 0,1 m wählbar, mit der Zahl der Plätze.
- **Neu berechnen:** Rechtsklick auf ein Ergebnis rechnet es mit seinen bisherigen Einstellungen neu, F5 alle veralteten.
- **Temperatur und Feuchte** der Luft im Saal sind einstellbar. 0.1.0 rechnete immer mit 20 °C und 50 %.
- **Nachhallzeit nach Eyring** steht zum Vergleich neben der nach Sabine.

**Ergebnisse**

- **Schnittebenen im 3D-Bild:** Eine neue Ebene ist sofort im Saal zu sehen und lässt sich mit der Maus verschieben.
- **Ankunftszeit:** Eine Karte zeigt für den Delay-Abgleich, wann der Direktschall ankommt.
- **Reflexionswege** sind im Saal zu sehen.
- **Bereiche aus mehreren Terzen** lassen sich als Karte zeigen.
- **Erklärungen** zu Kenngrößen und Verfahren stehen direkt im Programm, gesammelt unter *Hilfe → Kenngrößen und Verfahren erklärt*.

**Projekte**

- **Kopie zum Weitergeben:** zählt vorher auf, welche importierten Lautsprecher- und Materialdaten im Projekt stecken.

### Verbessert

- Karten wechseln schneller zwischen Kenngrößen und Terzen. Solange gerechnet wird, steht das unter der Karte.
- Beim Importieren, Öffnen und Exportieren zeigt ein Fenster, dass gearbeitet wird.
- *Verdoppeln* geht auch bei Publikumsflächen und Schnittebenen, F2 benennt um.
- Senkrechte Schnittebenen reichen beim Anlegen von Wand zu Wand.

### Behoben

- Ein möglicher Absturz beim Importieren, Sichern und Rechnen ist behoben.
- Unter macOS konnte Akufora beim Importieren eines Modells und bei *Diagramme und Bilder* abstürzen.

## 0.1.0 (Alpha), 28.12.2026

Erste Version für den Praxistest: Säle importieren oder anlegen, Lautsprecher setzen, rechnen, Varianten vergleichen und als
Report ausgeben. Pakete und Einzelheiten stehen beim
[Release 0.1.0](https://github.com/schweizp/akufora/releases/tag/v0.1.0).
