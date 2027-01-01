# Desktop-Oberfläche

[English version](en/oberflaeche.md)

```
pip install --only-final=:all: -e "./python[desktop]"
akufora                          # oder: akufora saal.akufora
```

[Warum `--only-final`?](../README.md#pakete-installieren) Unter Windows und Linux liegt `akufora` in der Umgebung, also `.venv\Scripts\akufora` bzw.
`.venv/bin/akufora`. Für Windows, macOS und Linux gibt es
[Installationspakete](installation.md), die kein Python brauchen.

**Zum Ausprobieren:** auf der Startseite oder unter *Datei* den *Beispielsaal laden*, rechts *Orte: Alle Publikumsflächen* wählen, *Rechnen* drücken und danach
unter *Karte* die Größe wechseln.

## Einen eigenen Saal anlegen

1. **Raum:** *Datei → Raummodell importieren* (OBJ, glTF, DXF, IFC, mit Zusatzpaket SKP) oder den Saal
   [aus Maßen bauen](#einen-saal-ohne-3d-modell-bauen). Links steht danach, ob die Hülle geschlossen ist. Eine offene Hülle lässt sich nur mit dem
   Direktschall rechnen; sie muss im 3D-Programm geschlossen werden.
2. **Materialien:** Jede Schicht des Modells steht links unter *Materialien*. Anklicken, dann *Material
   zuweisen*. Bis dahin gilt ein Platzhalter mit Absorptionsgrad 0,10, die Schicht ist rot markiert.
   Die Suche versteht gängige deutsche Begriffe auch bei englisch benannten Einträgen.
   Passt die Aufteilung nicht, siehe [Flächen umgruppieren](#flächen-umgruppieren).
3. **Lautsprecher, Hörplätze, Flächen:** über *Einfügen* oder mit einem Rechtsklick
   auf die Überschrift im Projektbaum. Alle Werte stehen unter *Eigenschaften*, eigene
   Lautsprecherdaten (SOFA, CSV) lassen sich dort importieren, viele auf einmal über das Menü [*Datenbank*](#lautsprecher-und-materialien-sammeln). Zu Arrays siehe unten.
4. **Verschieben in 3D:** Lautsprecher, Array oder Hörplatz anklicken, dann ziehen: auf gleicher Höhe, mit der
   Umschalttaste nur nach oben und unten, in Schritten von 10 cm. Der Direktschall folgt dabei laufend, siehe unten.

### Einen Saal ohne 3D-Modell bauen

*Saal bauen* in der Werkzeugleiste, *Datei → Saal bauen* oder Strg+1 wechselt in den **Baumodus**. Er macht aus Maßen vom
Grundriss oder vom Laser einen geschlossenen Raum. Zurück geht es mit *Akustik rechnen* oder Strg+2. Alles steht im
Hauptfenster: der Saal in 3D, seine Teile links im Projektbaum, ihre Maße unter *Eigenschaften*, rechts *Grundriss* und
Längsschnitt mit dem Volumen und dem, was nicht passt. Jeder Schritt lässt sich mit *Rückgängig* zurücknehmen.

- **Saal:** Länge, Breite und Höhe, auf Wunsch hinten breiter oder schmaler als vorn. Die Decke ist eben, schräg oder ein
  Satteldach mit niedrigster und höchster Stelle.
- **Freier Grundriss:** *frei, mit einzelnen Ecken* unter *Eigenschaften*, für L-förmige, schräge oder verwinkelte Säle. Er
  beginnt mit dem jetzigen Grundriss. Die Ecken stehen als Tabelle da, mit **+** kommt eine dazu, mit **−** fällt sie weg. Im
  *Grundriss* lassen sich Ecken und ganze Wände ziehen; ein Doppelklick auf eine Wand fügt eine Ecke ein, ein Rechtsklick auf
  eine Ecke löscht sie. Die Stirnwand bleibt gerade, ihre beiden Enden lassen sich seitlich schieben. Die Zahlen zählen ab
  dem [Nullpunkt](#nullpunkt). Ohne den Haken gelten wieder Länge und Breite von vorher. Bogen lassen sich mit mehreren Ecken annähern.
- **Teil hinzufügen** (Werkzeugleiste oder Rechtsklick auf *Raum*): Bühne, Bühnenhaus hinter einem Portal, Rang an Rückwand
  oder Seite, ansteigende Tribüne, Stütze. Felder auf Wand oder Boden bekommen ein eigenes Material, etwa Vorhang, Fenster
  oder Bestuhlung.
- **Fläche anklicken:** Bei Rang und Wandfeld fragt Akufora nach der Wand, bei Tribüne, Stütze und Bodenfeld nach der Stelle auf
  dem Boden. Das geht im Grundriss, im Längsschnitt und im 3D-Bild; die Wand unter der Maus und das Teil daran sind in allen drei
  hervorgehoben. Der Längsschnitt zeigt den Saal von der Mitte nach rechts gesehen, linke Wände also im Grundriss oder 3D-Bild
  wählen. *Ohne Anklicken einfügen* nimmt einen üblichen Ort, Esc bricht ab. Bühne und Bühnenhaus kommen gleich an die Stirnwand.
- **Mit der Maus:** Ein Teil anklicken, dann ziehen. Die Würfel (im Grundriss Kästchen) ändern Größe und Höhe, auch die des
  Saals. Die Breite wächst dabei nach beiden Seiten, die Mittellinie bleibt. Im Grundriss geht beides in einem Zug, im 3D-Bild dreht Ziehen sonst den Blick. An
  Wänden bleibt ein Teil stehen.
- **Raster:** *Raster* in der Werkzeugleiste lässt die Maße beim Ziehen einrasten, voreingestellt auf 0,10 m. Die Weite daneben
  geht von 0,01 bis 5 m. Bei feinem Raster ist im Bild nur jede zweite, fünfte oder zehnte Linie gezeichnet. Ohne Raster
  gilt 1 cm. Eingetippte Zahlen gelten immer genau.
- **Rechtsklick auf ein Teil:** ausschneiden, kopieren, einfügen, verdoppeln, umbenennen, löschen. Ausgegraute Einträge
  im Projektbaum lassen sich erst unter *Akustik rechnen* wieder ändern.
- **Teile an Wänden:** Rang und Wandfeld liegen an einer Wand nach Wahl, beim freien Grundriss mit der Nummer ihrer Ecken. Ändern lässt
  sie sich unter *Eigenschaften* in der Liste oder mit *Wand im Bild wählen*. Die Wand des gewählten Teils ist in allen drei
  Bildern hervorgehoben. Ist ein Feld breiter als die neue Wand, wird es schmaler. Ein
  Rang muss nicht über die ganze Wand gehen. Kommt eine Ecke dazu, bleibt ein Teil auf dem Stück, auf dem es überwiegend liegt;
  ein Rang endet dann dort, für das andere Stück braucht es einen zweiten.
- **Links und rechts** gelten vom Publikum aus mit Blick zur Stirnwand. Eine negative Zahl bei *Aus der Mitte nach rechts*
  schiebt nach links.
- **Materialien:** Jedes Teil wird eine Schicht mit seinem Namen. Bei Rang und Tribüne ist die Oberseite eine eigene
  Schicht, damit dort das Publikum liegen kann. Zugewiesen werden sie unter *Akustik rechnen*.
- **Später ändern:** wieder *Saal bauen*. Zugewiesene Materialien bleiben, Ergebnisse sind danach veraltet. Hörplätze und
  Lautsprecher bleiben, wo sie sind. Umgruppierte Flächen und umbenannte Schichten fallen dabei weg, Akufora fragt vorher.
- **Importierte Modelle** lassen sich hier nicht umbauen. Akufora fragt, ob ein neuer Saal das Modell ersetzen soll.

Stufen werden nicht nachgebildet, ihre Wirkung gehört in den Streugrad. Für Raumteile mit verschiedenen Höhen
gibt es den [Baukasten in Python](baukasten.md) oder ein 3D-Programm.

### Grundriss aus einem DXF-Plan

*Datei → Grundriss aus DXF-Plan* macht aus einem 2D-Plan einen Saal mit freiem Grundriss. Der Befehl steht im Baumodus auch
beim Rechtsklick auf *Raum*, und *Raummodell importieren* bietet ihn an, wenn eine DXF-Datei keine 3D-Flächen enthält.
DWG-Dateien vorher im CAD-Programm als DXF speichern.

1. **Umriss wählen:** in den Saal klicken. Liegen mehrere Umrisse übereinander, gilt der kleinste unter der Maus; die übrigen
   stehen in der Liste *Umriss*. Das Mausrad vergrößert, Ziehen verschiebt den Plan. Unter *Layer im Bild* lässt sich
   ausblenden, was stört, etwa die Bestuhlung.
2. **Umriss nachzeichnen**, wenn es keinen passenden gibt, etwa weil Türen die Wände unterbrechen: die Ecken der Reihe nach
   anklicken, sie rasten an Linienenden ein. Die erste Ecke noch einmal anklicken schließt den Umriss.
3. **Stirnwand wählen:** die Wand anklicken, an der die Bühne liegt. Sie muss außen liegen, der ganze Saal dahinter. Der Saal wird
   passend gedreht, der [Nullpunkt](#nullpunkt) liegt in ihrer Mitte.
4. **Maße prüfen:** *Einheit* kommt aus der Datei; fehlt sie dort, ist sie geschätzt. Unten rechts stehen Größe und Volumen.
   Die *Höhe des Saals* steht nicht im Plan und ist einzugeben.

*Vereinfachen bis* lässt Vorsprünge und Nischen weg, die kleiner sind, und macht aus Bogen gerade Stücke (voreingestellt
0,05 m). Weniger Ecken lassen sich danach leichter ändern. Der neue Saal ersetzt den bisherigen mit seinen Teilen, *Rückgängig*
holt ihn zurück. Bühne, Ränge und Stützen kommen nicht aus dem Plan, sondern mit *Teil hinzufügen*.

### Nullpunkt

Alle Koordinaten zählen ab dem Nullpunkt: **x** nach hinten in den Saal, **y** nach rechts (vom Publikum aus mit Blick nach
vorn), **z** nach oben. Bei einem gebauten Saal liegt er an der Stirnwand auf der Mittellinie, meist also in Bühnenmitte. Ein
Lautsprecherpaar steht damit bei y = −4 und y = 4. Im 3D-Bild und im Grundriss zeigt ihn eine Marke mit den Achsen x und y.

- **Mit der Maus:** Marke anklicken, dann ziehen, in beiden Modi. Beim Bauen gilt das Raster, sonst 10 cm.
- **Mit Zahlen:** links unter *Raum* den Nullpunkt anklicken, unter *Eigenschaften* den Abstand zur Stirnwand und zur Mitte
  eintragen. *Auf die Mittellinie* bringt ihn quer zurück, der Abstand zur Stirnwand bleibt.
- **Es ändern sich nur die Zahlen:** Saal, Lautsprecher, Hörplätze und Flächen bleiben, wo sie sind, auch in den Varianten.
  Ergebnisse bleiben gültig. Während einer Rechnung lässt er sich nicht verschieben.
- **Importierte Modelle** behalten zuerst den Nullpunkt ihrer Datei, damit eine Anlage aus derselben Planung dazu passt. Die
  Marke fehlt im Bild, wenn er weit weg liegt, etwa bei Landeskoordinaten. Die Angaben unter *Eigenschaften* gehen auch dann. Wird
  das Modell noch einmal importiert, kommt es an denselben Ort.

**Kopieren und bearbeiten:** Ein Rechtsklick auf einen Lautsprecher, Hörplatz, eine Publikumsfläche oder Schnittebene bietet
an, was damit geht; dasselbe steht im Menü *Bearbeiten*.

| Befehl | Taste | Wirkung |
| --- | --- | --- |
| Ausschneiden, Kopieren | Strg+X, Strg+C | Merkt sich das Objekt mit allen Einstellungen |
| Einfügen | Strg+V | Setzt es an den alten Ort. Liegt dort schon eines, 1 m daneben, waagrechte Schnittebenen 0,5 m höher oder tiefer. Geht auch in einer anderen Variante oder einem anderen Projekt |
| Verdoppeln | Strg+D | Kopieren und Einfügen in einem Schritt |
| Umbenennen | F2 | Springt zum Namen unter *Eigenschaften* |
| Löschen | Entf | Mit *Rückgängig* wieder da, außer bei Ergebnissen; dort fragt Akufora vorher |

Bei einem Material bietet der Rechtsklick an, es zuzuweisen, umzubenennen und im Bild auszublenden.

**Pegel in 1 m** ist bei einfachen Mustern der Summenpegel in dB(A) auf der Achse, 20 Hz bis 10 kHz, ohne Verstärkung und
EQ. Er verteilt sich gleichmäßig auf alle Terzen: Bei 105,7 dB(A) sind es 94 dB je Terz. Nennt das Datenblatt einen
unbewerteten Summenpegel, sind bei dieser Verteilung 2,8 dB abzuziehen. Aus Python bleibt `pegel_1m_db` der Pegel je Terz.

**Außerhalb des Raums:** Lautsprecher, Hörplätze und Flächen, die nicht ganz in der geschlossenen Hülle liegen, sind links
rot markiert, etwa nach dem Wechsel des Raums. *Rechnen* fragt dann nach. Bei offener Hülle entfällt die Prüfung.

**Rechnen ist grau?** Darüber steht, was noch fehlt.

*Bearbeiten* nimmt bis zu 100 Schritte zurück. Gelöschte Ergebnisse kommen nicht zurück, das Programm fragt
vorher. Ein neuer Raum ersetzt den alten; Lautsprecher, Plätze und Flächen bleiben stehen. Heißen Schichten gleich wie
bisher, etwa nach einer Korrektur im 3D-Programm, bietet Akufora an, ihre Materialien zu übernehmen.
Nennt eine DXF-Datei keine Einheit, fragt der Import danach. Die Maße des Saals stehen anschließend in der Statuszeile.

Zahlen gelten mit Komma und mit Punkt. Das Mausrad ändert ein Feld nur, wenn es angeklickt ist.

**Ohne Maus:** Die Tabulatortaste geht durch das Fenster: Projekt, Eigenschaften, *Rechnen*, *Karte*, Hörplätze. In
Tabellen wechseln die Pfeiltasten die Zelle, Tab geht weiter zum nächsten Feld. Schriftgröße und helles oder dunkles
Farbschema übernimmt Akufora vom System; Saal und Diagramme behalten ihren hellen Grund.

## Flächen umgruppieren

*Bearbeiten → Flächen umgruppieren* verschiebt einzelne Flächen in eine andere oder eine neue Schicht, damit sie ein eigenes
Material bekommen.

1. Flächen in der Liste wählen oder im Saal anklicken. Zusammenhängende Teile einer Ebene gelten als eine Fläche;
   *Einzelne Teilflächen* hebt das auf.
2. Unter *In Schicht* eine vorhandene Schicht wählen oder einen neuen Namen eintippen, dann *Verschieben*. Eine neue
   Schicht übernimmt zunächst das Material der bisherigen.

Schichten umbenennen: links anklicken und unter *Eigenschaften* den Namen ändern. Wände teilen kann Akufora nicht, dafür
muss die Grenze im 3D-Modell stehen.

## Lautsprecher und Materialien sammeln

Alles Importierte liegt in einer Datenbank auf dem eigenen Rechner und steht in jedem Projekt zur Wahl.

- **Viele auf einmal:** *Datenbank → Lautsprecher und/oder Materialien aus ZIP-Dateien importieren* oder *… aus Ordner importieren*.
  Akufora sucht darin selbst nach Lautsprechern (CSV, SOFA, HDF5) und Materialien (CSV, JSON), einzeln oder gemischt; auspacken ist nicht nötig. Was es schon gibt, bleibt, außer
  mit *Vorhandene Einträge ersetzen*. Am Ende steht, was aufgenommen, übergangen oder fehlerhaft war. Nach einem Abbruch
  bleibt das schon Aufgenommene erhalten.
- **Gehäuse dazu:** Der Ordner darf auch [Gehäusedaten](import-lautsprecher.md#gehäuse-und-3d-modelle) (JSON) enthalten, zusammen
  mit den Lautsprechern oder später allein. Akufora ordnet sie nach Messdatei und Name zu.
- **Suchen und wählen:** *Aus der Datenbank wählen* in den Eigenschaften eines Lautsprechers öffnet den Baum mit Suche und
  Ordnung nach Hersteller.
- **Verwalten:** *Datenbank → Lautsprecher verwalten* oder *Materialien verwalten*: ansehen, suchen, löschen. Projekte behalten
  ihre eigene Kopie, sie rechnen auch nach dem Löschen weiter.
- **Platz und Zeit:** rund 2 MB je Lautsprecher. 1.500 Lautsprecher brauchen etwa 2,7 GB und einige Minuten. Einen anderen Ort legt
  `AKUFORA_BENUTZERDATEN` fest, siehe [Benutzerdatenbank](benutzerdatenbank.md#speicherort).

## Gehäuse und 3D-Modell eines Lautsprechers

Ohne Angaben steht im 3D-Bild ein Trichter als Symbol, seine Größe sagt nichts aus. Für eine Box in echter Größe:

1. Lautsprecher oder Line-Array anklicken, unter *Eigenschaften* auf *Gehäuse und 3D-Modell …*.
2. Breite, Höhe und Tiefe aus dem Datenblatt eintragen oder *3D-Modell laden …* (GLB, glTF, OBJ, DXF, SKP oder Gehäusedaten als
   JSON). Bei einem Modell Einheit und Richtungen prüfen, bis in der Vorschau *vorne* und *oben* stimmen.
3. Steht der Lautsprecher an seinem Bezugspunkt der Messung, etwa in der Mitte der Box, dessen Lage angeben. Bei 0 ist es
   die Mitte der Vorderseite. Um diesen Punkt dreht sich die Box.

Das Gehäuse gilt für alle Boxen dieses Typs und über die Datenbank auch in neuen Projekten. Für mehrere Typen zugleich:
*Datenbank → Lautsprecher verwalten*, dort zeigt die Spalte *Gehäuse*, was schon eines hat.

Das Gehäuse dient nur der Darstellung, Ergebnisse ändern sich nicht. In Line-Arrays sitzt jede Box mit der Mitte ihrer
Vorderseite am Ort des Elements. Der Report zeigt statt eines Modells eine Box mit dessen Maßen.

## Speichern und automatische Sicherung

*Datei → Speichern* bestätigt unten in der Statuszeile, wohin gespeichert wurde. Bei großen Projekten zeigt ein Fenster,
dass gespeichert wird und wie lange schon. *Datei → Zuletzt geöffnet* nennt die
letzten acht Projekte, die Startseite links bis zu fünf mit Name und Ordner, in kleinen Fenstern weniger.
Was gelöscht, verschoben oder gerade nicht erreichbar ist, fehlt dort.

Hat jemand anders die geöffnete Projektdatei inzwischen geändert, etwa auf einem Netzlaufwerk, fragt das Speichern nach:
*Speichern unter* behält beide Fassungen, *Überschreiben* verwirft die fremde.

Solange es ungespeicherte Änderungen gibt, sichert Akufora sie im Hintergrund: alle zwei Minuten und nach jeder fertigen
Rechnung. Geht das nicht, steht unten rechts eine rote Warnung. Stürzt das Programm ab oder fällt der Strom aus, bietet der nächste Start die Sicherung an:

- **Wiederherstellen** öffnet den gesicherten Stand. Er ist noch nicht gespeichert, die Projektdatei bleibt bis dahin
  unverändert. Wurde sie seither anderswo geändert, fragt das Speichern nach einem neuen Ort.
- **Später** fragt beim nächsten Start wieder, **Sicherung löschen** verwirft sie endgültig.

Verloren gehen kann also, was seit der letzten Sicherung dazukam. Speichern, Verwerfen und normales Beenden löschen die
Sicherung; das Speichern ersetzt sie nicht. Sie liegt im Benutzerordner unter `sicherung`, unter Windows
`%LOCALAPPDATA%\akufora\sicherung`, und lässt sich notfalls wie jede Projektdatei öffnen.

### Größe und Rechenzeit

Klicke im Projektbaum auf ein Ergebnis. Unter *Eigenschaften* steht dann, womit es gerechnet ist, auch in welchem Raster und mit welcher
Genauigkeit, wie lange das gedauert hat und wie viel Platz es in der Datei braucht. Dazu kommt, wann es fertig war, auf die Sekunde genau (bei Ergebnissen aus 0.2.0 und
früher nur das Datum). Rechenzeit und Größe stehen auch im Hinweis, wenn der Mauszeiger auf dem Ergebnis ruht.

Ein Klick auf die Überschrift *Ergebnisse* zeigt die Summen über alle Varianten, die Größe der Projektdatei und die drei größten
Ergebnisse. Was du nicht mehr brauchst, löschst du mit *Entf*, die Datei wird beim nächsten Speichern kleiner.

- **Rechenzeit:** Sie gilt für den Rechner, auf dem gerechnet wurde. Bei Ergebnissen aus Version 0.2.0 und früher steht *nicht
  aufgezeichnet*. Die Summe zählt nur vorhandene Ergebnisse, keine gelöschten oder wiederholten Läufe.
- **Größe:** Bis zur ersten Sicherung nach dem Rechnen ist sie geschätzt, dann steht *höchstens* davor.
- **Öffnen und Speichern:** Dauert es länger, zeigt ein Fenster die Größe und wie weit es ist. Einige GB brauchen je nach Rechner und
  Laufwerk rund eine halbe Minute oder mehr.

### Projekt weitergeben

Eine Projektdatei enthält die Messdaten der verwendeten Lautsprecher und importierte Materialien vollständig. *Datei →
Kopie zum Weitergeben* zählt sie vorher auf, mit Hersteller und bei Lautsprechern auch mit Lizenz, und speichert dann eine Kopie. Ob du sie
weitergeben darfst, musst du selbst klären. Beim normalen Speichern steht in der Statuszeile *Enthält importierte Daten*.

Hat das Projekt Ergebnisse, wählst du außerdem, was in die Kopie kommt. Daneben steht, wie groß sie ungefähr wird:

- **Ohne Rechenergebnisse** (Vorgabe): Saal, Lautsprecher, Plätze und alle Varianten, dazu eine Liste der Rechnungen mit ihren
  Einstellungen. Die Datei hat meist nur wenige MB.
- **Mit Karten und Kennwerten, ohne Rohdaten der Flächen:** Karten, Kennwerte, Vergleich, Report und 3D-Ansicht sind nach dem Öffnen sofort da, die
  Hörplätze sind vollständig, auch zum Anhören. Nur einzelnen Plätzen auf Publikumsflächen und Schnittebenen fehlen Impulsantwort, Energie-Zeit-Kurve
  und der Export als WAV oder SOFA. Dafür rechnet man das Ergebnis dort mit Rechtsklick neu. Die Datei ist
  bei großen Sälen etwa 15- bis 70-mal kleiner als mit allen Rohdaten. Die Wahl erscheint, wenn es solche Rohdaten gibt.
- **Mit Rechenergebnissen:** alles, auch die Rohdaten jedes Platzes. Bei großen Sälen können das auch gepackt über 1 GB sein. Für
  die Rohdaten je Platz genügen dabei gut drei Stellen, Karten und Kennwerte bleiben unverändert, siehe [Projektdatei](projektdatei.md).

Mit *Mit 3D-Ansicht für den Browser* legt Akufora Saal, Lautsprecher, Hörplätze und die angehakten Karten (Pegel, T30, C80, STI) als
fertige 3D-Modelle dazu. Die Web-Plattform zeigt sie im Browser, auch ohne Rechenergebnisse. Messdaten der Lautsprecher stecken nicht
in der Ansicht, geladene 3D-Modelle von Gehäusen schon. Die Ansicht zeigt den Stand beim Speichern der Kopie; wer die Kopie in Akufora
öffnet und neu speichert, hat sie nicht mehr darin. Die Web-Plattform ist noch in Arbeit.

*Report als PDF dazulegen* fügt der Ansicht je Variante einen Report mit allen aktuellen Ergebnissen hinzu, in der Sprache aus *Datei →
Einstellungen*. Auf der Web-Plattform lässt er sich neben der 3D-Ansicht herunterladen. Er nennt die Absorptionsgrade der Materialien, deshalb braucht
es dort das Recht *lesen*. Bei großen Projekten dauert das Vorbereiten der Kopie dadurch länger.

Dein geöffnetes Projekt bleibt in jedem Fall, wie es ist. Mit einer Kopie, der etwas fehlt, lässt sich die geöffnete Datei nicht überschreiben.

Wer eine Kopie ohne Ergebnisse öffnet, sieht die Rechnungen im Projektbaum unter *Ergebnisse* als *noch zu rechnen*. *Offene
Rechnungen starten* rechts unter *Rechnen* oder im Menü *Bearbeiten* rechnet sie nacheinander, auch in den Varianten. Nach
*Abbrechen* bleibt der Rest in der Liste. Was du nicht brauchst, nimmst du mit *Entf* heraus. Version 0.1.2 öffnet solche Dateien
auch, zeigt die Liste aber nicht und verliert sie beim Speichern.

Ergebnisse ohne Rohdaten zeigt erst Version 0.2.1. In 0.2.0 stehen sie als *noch zu rechnen* in der Liste, frühere Versionen zeigen sie nicht. Speichert eine
ältere Version die Datei, fehlen sie danach.

### Auf die Web-Plattform hochladen

*Datei → Auf die Web-Plattform hochladen* legt dieselbe Kopie direkt auf der Plattform ab, ohne Umweg über eine Datei. Die Plattform ist
noch in Arbeit; Adresse und Konto bekommst du, sobald sie läuft.

1. Beim ersten Mal mit Adresse, Anmeldename und Passwort anmelden. Akufora merkt sich Adresse und Name, aber nie das Passwort, und
   du bleibst angemeldet, bis du Akufora beendest. Hat dein Konto einen zweiten Faktor, fragt Akufora danach nach dem Code aus der
   Authenticator-App. Einrichten lässt er sich im Browser unter deinem Namen.
   Ist das Handy weg, geht dort auch einer der Notfallcodes, die du beim Einrichten bekommen hast. Das neue Handy richtest du im
   Browser ein.
2. Ziel wählen: ein neues Projekt, wenn dein Konto welche anlegen darf, oder eines, in dem du das Recht *bearbeiten* hast. Gehört dir genau eines mit demselben
   Namen, ist es schon gewählt, ebenso ein Projekt, das du zum Bearbeiten geöffnet hast. Bei Projekten anderer steht dabei, wem sie gehören. Jedes Hochladen ergibt eine neue Fassung, frühere bleiben erhalten.
3. Inhalt wählen wie bei der Kopie zum Weitergeben. Vorgewählt sind hier Karten und Kennwerte ohne die Rohdaten der Flächen und die
   3D-Ansicht für den Browser samt Report. Wer das Projekt von der Plattform öffnet und weiterbearbeitet, hat diese Rohdaten nicht. Bewahre deine eigene Datei auf.

Ein neues Projekt siehst zuerst nur du. Freigeben kannst du es im Browser. Enthält das Projekt importierte Daten, können alle mit dem
Recht *lesen* sie herunterladen, ebenso den Report; mit dem Recht *ansehen* gibt es nur die 3D-Ansicht. Akufora verbindet sich nur mit der Plattform, wenn du
hochlädst oder von dort öffnest, und nur verschlüsselt.

### Von der Web-Plattform öffnen

An einem Projekt der Plattform arbeitet immer nur eine Person. *Datei → Von der Web-Plattform öffnen* zeigt die Projekte und bei wem
sie gerade in Arbeit sind. Geöffnet wird die neueste Fassung; Akufora fragt, wo die Datei auf deinem Rechner liegen soll.

- **Zum Bearbeiten öffnen:** Das Projekt ist für dich reserviert, andere können keine Fassung hochladen. Nach deinem nächsten
  Hochladen ist es wieder frei. Mit *Danach weiter daran arbeiten* behältst du es.
- **Nur ansehen:** Du bekommst die Datei, reservierst aber nichts. Das geht auch, während jemand anderes daran arbeitet.
- **Anfragen:** Liegt das Projekt bei jemand anderem, sagst du damit, dass du wartest, auf Wunsch mit einer Nachricht. Sie steht dort im
  Browser und beim Hochladen in Akufora. Im Browser siehst du, sobald das Projekt frei ist. E-Mails verschickt die Plattform nicht.

Doch nichts geändert? *Zurückgeben* geht im Browser auf der Seite des Projekts. Eine Reservierung läuft nicht von selbst ab. Vergessene
beendet dort, wer das Projekt besitzt.

Akufora merkt sich in der Projektdatei, von welcher Fassung sie stammt. Hat inzwischen jemand anderes eine neuere hochgeladen, die in
deiner Datei fehlt, bricht das Hochladen mit einem Hinweis ab. Übertrage deine Änderungen dann in die neueste Fassung, oder lade deinen
Stand als neues Projekt hoch.

## Lautsprecher ausrichten

1. Lautsprecher oder Array anklicken. Seine Achse erscheint bis zur ersten Raumfläche, am Ende steht der Zielpunkt
   mit der Entfernung.
2. Den Zielpunkt ziehen: Er folgt der Raumfläche unter der Maus, Drehung und Neigung stellen sich in Schritten von
   0,1° ein. Der Direktschall folgt mit, siehe unten. Ein Zug ist ein Schritt für *Rückgängig*.

- **Line-Array:** Der Zielpunkt gehört zum obersten Element, die Winkel zwischen den Elementen bleiben. Dünne Linien
  zeigen, wohin die übrigen Elemente zielen.
- **Sub-Array:** Es lässt sich nur drehen, die Neigung der Boxen bleibt.
- **Abstrahlkegel:** *Ansicht → Abstrahlkegel (−6 dB)* zeigt für eine Terz, wo der Pegel zum ersten Mal 6 dB unter
  dem auf der Achse liegt, bis zu den Raumflächen. Ohne Auswahl erscheinen die Kegel aller Lautsprecher, die nicht
  stumm sind. Strahlt eine Box nicht ringsum so weit gebündelt, etwa eine Kugel, steht das unten im Fenster.
- **Kegel eines Line-Arrays:** Seitlich gilt die Grenze der einzelnen Elemente, oben und unten enden sie an den
  Achsen des obersten und untersten. Bei tiefen Terzen strahlt das Array nach oben und unten weiter, das zeigt nur
  die Karte.
- Der Kegel enthält weder Entfernung noch das Zusammenspiel mehrerer Boxen, die Karte beides.

## Lautsprecher einrichten: Direktschall folgt laufend

1. Einmal *Direktschall* für eine Publikumsfläche oder Schnittebene rechnen, sodass die Karte zu sehen ist.
2. Lautsprecher ziehen, drehen, stumm schalten, Pegel, Delay oder EQ ändern: Karte und Werte rechnen sofort neu,
   ebenso der Direktschall in der Tabelle der Hörplätze. Das gilt auch nach *Rückgängig*.
3. In einer neuen Variante den Direktschall zuerst einmal rechnen, danach folgt er auch dort. Mit *Differenz zu* ist
   beim Ziehen direkt zu sehen, was sich gegenüber dem anderen Stand ändert.

- **Feines Raster:** Dauert die Rechnung zu lange, zeigt die Karte beim Ziehen eine Vorschau in gröberem Raster.
  Steht die Maus still, folgt das volle Raster; bis dahin steht *Vorschau* unter der Karte.
- **Farben:** Ohne [feste Grenzen](#farben-linien-und-ziel) richtet sich der Farbbereich nach dem jeweils lautesten
  Platz, die Stufen nach der Streuung; beides kann beim Ziehen springen.
- **Nur Direktschall:** Reflexionen, Nachhall und Bassbereich rechnen weiterhin erst auf *Rechnen*. Direktschall
  heißt ohne Raum und ohne Verdeckung.
- *Bei Änderungen sofort neu rechnen* unter der Karte schaltet das Nachführen aus.

Gemessen auf einem Rechner mit 20 logischen Kernen: 17 ms je Mausschritt im Beispielsaal. Mit zwei Arrays aus je 12
Elementen mit Messdaten und EQ auf 12.288 Plätzen (Raster 0,25 m) rund 0,1 s je Schritt als Vorschau, das volle
Raster steht 2 s nach dem Loslassen.

**Einen Lautsprecher allein hören:** links auswählen, dann *Bearbeiten → Nur diesen Lautsprecher einschalten (Solo)* oder
dasselbe mit der rechten Maustaste. *Alle Lautsprecher einschalten* hebt es auf, auch einzeln gesetzte Häkchen. Beides steht auch unter
*Eigenschaften* als *Nur diesen* und *Alle*. Das Häkchen an der Überschrift *Lautsprecher* schaltet alle ein oder aus.

**Lautsprecher in Ordner legen:** *Einfügen → Neuer Ordner für Lautsprecher* oder Rechtsklick im Projektbaum, dann Namen eingeben und
Lautsprecher ankreuzen, auch Line-Arrays und andere Gruppen.

- Das Häkchen am Ordner schaltet alle darin. Ein Klick auf den Ordner hebt sie im 3D-Bild hervor, *Nur diese* schaltet alle anderen aus.
- Mit Rechtsklick auf einen Lautsprecher und *In Ordner* wechselt er den Ordner oder kommt heraus. Kopien liegen im selben Ordner.
- *Ordner auflösen* entfernt nur den Ordner, die Lautsprecher bleiben.
- Ordner dienen nur der Übersicht: Nummern, Rechnung und Ergebnisse bleiben gleich. Mehrere Boxen, die sich gemeinsam bewegen und drehen,
  sind ein [Line-Array oder Sub-Array](#eq-line-arrays-und-sub-arrays).

**Delays vorschlagen lassen:** *Bearbeiten → Delays vorschlagen* oder Rechtsklick auf einen Lautsprecher.

1. Der Hauptanlage die Aufgabe *Bezug* geben, den Stützen *Delay anpassen*. Was sich nicht ändern soll und auch nicht
   zählt, bleibt *unverändert*.
2. *Später als der Bezug um* einstellen, üblich sind 5 bis 20 ms: Dann bleibt der Schall für die Zuhörer vorne. Bei 0 ms
   treffen alle gleichzeitig ein.
3. Die Tabelle zeigt das Delay und wie viel später die Stütze auf ihren Plätzen ankommt. *Übernehmen* trägt es ein.

Es zählen nur Plätze, auf denen die Stütze höchstens 6 dB leiser ist als der Bezug, und dort der mittlere Wert (Median). Ein
Line-Array oder eine Gruppe bekommt ein gemeinsames Delay. Laufzeiten von Filtern und Weichen sind nicht enthalten,
Subwoofer lassen sich so nicht einstellen.

**Ausrichtung vorschlagen lassen:** *Bearbeiten → Ausrichtung vorschlagen* sucht für die angehakten Lautsprecher Azimut und
Neigung, bei denen der Direktschall auf allen Plätzen möglichst gleich laut und dabei hoch ist. Darunter steht der Unterschied
zwischen lauten und leisen Plätzen, bisher und mit dem Vorschlag; die je 5 % lautesten und leisesten Plätze zählen dafür nicht.

- Die Achse zeigt immer ins Publikum. Ort und Pegel bleiben, ebenso Line-Arrays und Gruppen, die aber mitzählen.
- Beide Vorschläge rechnen mit dem Direktschall von 1 bis 4 kHz, ohne Reflexionen, und beachten Hindernisse im Saal. Sie sind ein
  Anfang und ersetzen das Einmessen und Hören nicht. *Rückgängig* nimmt sie in einem Schritt zurück.
- Mehrere Lautsprecher zählen mit ihrer Energie; Auslöschungen zwischen ihnen zeigt erst die Karte.

**Delays selbst abgleichen:** *Ausgabe → Diagramme und Bilder*, Bild *Ankunftszeit (Delays)*. Mit einem Lautsprecher und einem
unter *Verglichen mit* zeigt die Karte, um wie viel der Direktschall des ersten später kommt; negativ heißt früher. An der
Linie bei 0 ms treffen beide gleichzeitig ein.

## Am Hörplatz anhören

*Ausgabe → Am Hörplatz anhören* (Strg+H) oder Rechtsklick auf einen Hörplatz spielt einen Klang so ab, wie er dort ankommt. Bitte
mit **Kopfhörer** hören, zuerst leise.

1. Einmal das Verfahren *Breitband-Impulsantwort* für den Ort *Hörplätze* rechnen.
2. Hörplatz und Klang wählen: Klatschen, eine Tonfolge oder *Aus Datei* eine eigene WAV-Aufnahme bis 2 Minuten. Am besten eignen
   sich Aufnahmen ohne eigenen Hall.
3. *Im Saal anhören*, zum Vergleich *Ohne Saal anhören*. *Als WAV speichern* legt die Hörprobe als Datei ab.

- **Lautstärke:** Pegelunterschiede zwischen den Plätzen eines Ergebnisses bleiben hörbar, außer mit *Alle Plätze gleich laut
  abspielen*. Verschiedene Ergebnisse und Varianten sind dagegen nicht im Pegel vergleichbar.
- **Blick zu:** wohin der Kopf schaut, zur Mitte aller Lautsprecher oder zu einem davon.
- **Kopf:** Der berechnete Kopf ist eine Kugel ohne Ohrmuscheln: Links und rechts stimmen, vorne und hinten sowie oben und
  unten sind kaum zu unterscheiden. Mit *Aus Datei* gilt eine gemessene Kopf-Übertragungsfunktion (HRTF) im Format SOFA
  (*SimpleFreeFieldHRIR*).
- **Richtungen:** Direktschall, Beugung und frühe Reflexionen kommen aus ihrer Richtung, der Nachhall gleichmäßig von allen
  Seiten. Ein spätes einzelnes Echo hat deshalb keine Richtung.
- Alle Lautsprecher geben dasselbe Signal wieder. Zum Vergleichen von Plätzen geeignet, nicht zum Beurteilen des Klangs.

## Temperatur und Feuchte

*Bearbeiten → Temperatur und Feuchte* oder ein Doppelklick oder Rechtsklick auf die Zeile *Luft* links unter *Raum* stellt die
Luft im Saal ein, vorgegeben sind 20 °C, 50 % und 1013 hPa. Davon hängen die
Dämpfung hoher Töne und die Laufzeiten ab. Der angezeigte Direktschall rechnet danach neu, andere Ergebnisse sind veraltet.
Die Nachhallzeiten nach Sabine und Eyring links unter *Raum* berücksichtigen die Luft nicht, sie dienen nur zum Vergleich.

## Publikumsflächen anlegen und ändern

*Einfügen → Publikumsfläche als Rechteck*, dann im 3D-Bild zwei gegenüberliegende Ecken auf dem Boden anklicken. Der Umriss
folgt der Maus, seine Größe steht in der Statuszeile, Esc bricht ab. Das passt auch in verwinkelte Säle: Das Rechteck liegt
parallel zur nächsten Wand und in der Neigung des Bodens. Von oben geht es am einfachsten (*Ansicht*).
*Publikumsfläche auf ganzem Boden* belegt wie bisher eine ganze Bodenfläche.

Eine gewählte Publikumsfläche hat Würfel, an denen die Maus zieht:

- **Mitte:** verschiebt die Fläche.
- **Kante oder Ecke eines Rechtecks:** ändert die Größe, die gegenüberliegende Seite bleibt stehen.
- **Ecke einer anderen Form:** verschiebt nur diese Ecke. Aus einem Rechteck wird eine andere Form, wenn unter *Eigenschaften*
  *Ecke einfügen* gewählt oder ein Eckpunkt geändert wird.

Maße und Orte rasten auf 0,1 m ein. Genauer geht es unter *Eigenschaften*: Länge, Breite, Mitte und Drehung eines Rechtecks oder
jeder Eckpunkt. Gezogen wird immer in der Ebene der Fläche. Für eine andere Ebene, etwa einen Rang, dort eine neue Fläche
einfügen. Ein gezeigter Direktschall rechnet beim Ziehen mit, andere Ergebnisse sind danach veraltet.

### Ungleichmäßiger Nachhall

Dämpfen in einem Saal vor allem Boden und Decke, läuft der Schall lange waagrecht zwischen den Wänden hin und her. T30 hängt dann stark
vom Streugrad der Materialien ab, und der ist meist nur geschätzt. Akufora weist darauf hin und nennt den Grund:

- **Vor dem Rechnen** im Bereich *Rechnen*, bei *Nachhall und Kennwerte*, *Breitband-Impulsantwort* und *Alle Verfahren*.
- **Beim Ergebnis** unter *Karte* für T30, T20 und EDT sowie bei den Hörplätzen, dort mit dem Wert nach Eyring zum Vergleich.
- **Im Report** unter *Annahmen und Grenzen*.

Der Hinweis heißt nicht, dass etwas falsch eingegeben ist. T30 ist dort nur ein Anhaltspunkt. Wie viel der Streugrad ausmacht, zeigt eine
[Variante](#varianten-vergleichen) mit anderem Streugrad. Woher die Grenze kommt, steht in der [Validierung](validierung.md#ungleichmäßiger-nachhall).

### Einfluss geschätzter Materialwerte

Absorptions- und Streugrade kennt man selten genau. *Ausgabe → Einfluss geschätzter Materialwerte auf T30* zeigt, was das ausmacht. Akufora
rechnet dafür 13-mal an den Hörplätzen, nur für die Oktaven 500 Hz und 1 kHz: mit dem halben und dem doppelten Streugrad, mit um 20 %
kleineren und größeren Absorptionsgraden und mit anderen Zufallszahlen. Je Hörplatz stehen dann zwei Bereiche für T30 da:

- **Mit den eingestellten Materialwerten:** mehrere Rechnungen, in denen alles gleich ist. Die Strahlen starten zufällig, deshalb ergibt jede ein
  etwas anderes T30. Ist schon dieser Bereich breit, lohnen mehr Strahlen.
- **Wenn die Materialwerte abweichen:** alle Rechnungen zusammen, auch die mit kleineren und größeren Materialwerten. Ist dieser Bereich viel
  breiter als der erste, kommt es auf gute Materialwerte an.

Der Bereich steht danach auch beim Ergebnis und im Report, bis sich am Modell etwas ändert. **Er ist keine Genauigkeitsangabe.** Fehlen im Modell
Flächen oder passt ein Material gar nicht, liegt die wirkliche Nachhallzeit auch außerhalb. In Vergleichen mit Messungen war das öfter so, siehe
[Validierung](validierung.md#einfluss-geschätzter-materialwerte). Sicherer wird T30 nur mit einer Messung im Saal, siehe
[Materialien anpassen](kalibrierung.md).

### Besetzung

Stühle und Publikum schlucken viel mehr Schall als ein blanker Boden. In vielen Sälen entscheidet das über den Nachhall. Unter
*Eigenschaften → Besetzung* steht deshalb, womit Akufora innerhalb der Fläche rechnet:

- **Besetzte Stuhlreihen** und **Leere Stuhlreihen:** dasselbe Gestühl aus der Materialdatenbank, mit und ohne Personen.
- **Anderes Material …:** jedes Material aus der Datenbank, etwa Polsterstühle oder stehendes Publikum.
- **Wie der Boden:** das Material der Schicht darunter. Richtig ist das, wenn der Raum dort schon eine Schicht für Bestuhlung oder
  Publikum hat; sonst zählte sie doppelt oder gar nicht.

Beim Anlegen auf hartem Boden (α unter 0,3) fragt Akufora gleich danach. Bleibt es beim blanken Boden, steht im Bereich *Rechnen*
ein Hinweis, und vor dem Rechnen kommt einmal eine Rückfrage. Projekte aus älteren Versionen rechnen unverändert weiter,
bekommen aber denselben Hinweis.

Das Material gilt genau im Umriss, auch bei importierten Modellen, und auch für Sabine und Eyring links unter *Raum*. Der Raum selbst
ändert sich nicht. Zum Vergleich von leer und besetzt eine Variante anlegen, dort nur die Besetzung umstellen und beide rechnen.
Liegt unter der Fläche kein Boden, etwa weil sie schwebt, meldet Akufora das und rechnet dort ohne das Material.

## Mehrere Publikumsflächen

*Orte → Alle Publikumsflächen* rechnet Parkett, Rang und weitere Flächen nacheinander. Die Karte zeigt alle Flächen
gemeinsam, mit einer Farbskala für alle; darunter stehen die Werte zusammen und je Fläche.

- **Zusammen zählt nach Quadratmetern:** Mittel, Standardabweichung und Anteile hängen dadurch nicht davon ab, wie fein das Raster der
  einzelnen Flächen ist.
- **Flächen vergleichen:** Ein Klick auf die Überschrift *Publikumsflächen* im Projektbaum zeigt alle Flächen gemeinsam, siehe
  [Detailauswertung](#detailauswertung). Unter *Ausgabe → Diagramme und Bilder* gibt es dieselben Bilder, und der Report enthält den
  Vergleich, sobald mindestens zwei gleich gerechnete Flächen angehakt sind.

- Gemeinsam erscheinen nur Ergebnisse mit gleichem Verfahren und gleicher Genauigkeit, die nicht veraltet sind.
- *3D-Ansicht mit Karte* und das 3D-Modell zeigen ebenfalls alle Flächen, das Bild *Karte* zuerst nur die gewählte,
  weitere kommen über den Knopf *Nur diese Fläche* dazu.
- Bei Verfahren mit Ray Tracing oder Wellenrechnung dauert es je Fläche entsprechend länger.

## Alles auf einmal rechnen, etwa über Nacht

*Verfahren → Alle Verfahren* und *Orte → Alle Orte* (Hörplätze, Publikumsflächen und Schnittebenen) lassen sich einzeln oder
zusammen wählen, auf Wunsch mit *Variante → Alle Varianten*. Akufora rechnet dann nacheinander, die schnellen Verfahren zuerst.

- **Fragen kommen vorher:** Was sich nicht rechnen lässt, etwa Nachhall in einem offenen Raummodell, steht mit Grund da und wird
  ausgelassen. Danach läuft alles ohne weitere Fragen durch.
- **Scheitert eine Rechnung,** geht es mit der nächsten weiter. Am Ende steht, was nicht gelungen ist.
- **Fortsetzen:** Aktuelle Ergebnisse mit denselben Einstellungen bleiben. Nach einem Abbruch dieselbe Auswahl noch einmal
  rechnen, dann kommt nur der Rest dran. Jedes fertige Ergebnis geht in die automatische Sicherung.
- **Der Rechner bleibt wach,** solange gerechnet wird, nur der Bildschirm darf ausgehen. Notebook ans Netz anschließen und
  aufgeklappt lassen. Unter Linux braucht es dafür systemd.

## Schnittebenen legen

*Einfügen → Schnittebene* legt eine waagrechte Ebene in Ohrhöhe oder eine senkrechte längs durch die Raummitte an. Sie steht
sofort im 3D-Bild: als Linie dort, wo sie Wände, Boden und Einbauten schneidet, und rot gefüllt, solange sie gewählt ist.

- **Verschieben:** am Würfel der Ebene ziehen, in Schritten von 0,1 m. Waagrechte Ebenen gehen dabei nach oben und unten,
  senkrechte zur Seite, die Richtung bleibt. Nicht gewählte Ebenen zuerst an ihrem Würfel anklicken. Genau von oben lässt
  sich eine waagrechte Ebene nicht ziehen, dafür die Ansicht schräg stellen.
- **Genau eingeben oder drehen:** unter *Eigenschaften* die Höhe oder die Punkte *Von* und *Bis* ändern. Beide sind bei der
  gewählten Ebene im Bild beschriftet, sie läuft durch beide Punkte und darüber hinaus bis zu den Wänden.
- **Abstand zu Flächen:** Die Plätze einer neuen Ebene bleiben 0,2 m von Wänden, Boden, Decke und Einbauten weg. So viel
  brauchen *Nachhall und Kennwerte*. Unter *Eigenschaften* geht mehr, bis 1 m macht das die Werte ruhiger, oder weniger, etwa
  0 m für Bassbereich und Direktschall. Ebenen aus älteren Projekten haben 0 m, dort bei Bedarf eintragen.
- Trifft eine Ebene den Raum nicht, erscheint sie als Rahmen mit dem Zusatz *außerhalb des Raums*.

## Raster der Karte

*Raster* im Bereich *Rechnen* legt fest, wie dicht die Plätze der gewählten Flächen oder der Schnittebene liegen: 2, 1, 0,5, 0,25
oder 0,1 m. Dahinter steht, wie viele Plätze das ergibt. Zwischenwerte: Fläche links anklicken und unter *Eigenschaften* eintragen.

- **Halbes Raster, vierfacher Aufwand:** Es ergibt viermal so viele Plätze und eine entsprechend längere Rechnung. Für den Überblick genügt 1 m, für
  Einzelheiten und den Report 0,5 m.
- Das Raster gehört zur Fläche und zählt ab der nächsten Rechnung. Bisherige Ergebnisse bleiben in ihrem Raster gültig; welches das ist, steht
  unter *Eigenschaften*. Nur ein angezeigter Direktschall rechnet gleich im neuen Raster.
- *Neu berechnen* nimmt das Raster, das jetzt bei der Fläche steht. Andere Varianten behalten ihres, eine Differenzkarte braucht in beiden dasselbe.
- **Sehr feine Raster:** Mit Nachhall braucht jeder Platz rund 0,1 MB je Sekunde Rechendauer. Ab etwa 2 GB fragt Akufora vor dem
  Rechnen nach. Direktschall braucht fast nichts und eignet sich auch für 0,1 m.

## Kennwerte einer Publikumsfläche

Eine Publikumsfläche im 3D-Bild anklicken. Unter *Eigenschaften* stehen dann:

- **Besetzung:** womit in der Fläche gerechnet wird, siehe [oben](#besetzung).
- **Boden:** die Schicht darunter mit ihrem Absorptionsgrad α bei 500 Hz und 1 kHz.
- **Kennwerte** zu jedem Ergebnis auf dieser Fläche: Mittel und Bereich von Pegel, T30, EDT, C80, D50 und STI, ohne unter
  *Karte* die Größe umzuschalten. Beim Direktschall, mit *Reflexionen* und im Bassbereich gibt es nur den Pegel.
- **In Klammern** der Unterschied zur Variante unter *Differenz zu*.

Ein zweiter Klick wählt die Schicht unter dem Publikum, um ihr Material zu ändern. Das Mittel zählt jede Rasterzelle
gleich; Plätze ohne auswertbaren Wert fehlen darin.

## Nummern im Bild

Lautsprecher und Gruppen haben eine Zahl, Hörplätze einen Buchstaben. Sie stehen im Projektbaum vor dem Namen und sind in 3D-Bild,
Karten, *Diagramme und Bilder* und Report dieselben.

- **3D-Bild:** Der volle Name erscheint, wenn die Maus auf dem Lautsprecher oder Hörplatz steht oder er gewählt ist. Nummern, die sich
  überdecken würden, stehen zusammen auf einem Schild, etwa *3–8*. Näher heran trennen sie sich. Beim Drehen mit der
  Maus bleiben sie etwas länger beisammen, damit sie nicht flackern.
- **Karten und gespeicherte Bilder:** Unter dem Bild steht eine Legende mit den Namen. In der kleinen Karte der
  [Detailauswertung](#detailauswertung) fehlt sie, dort hilft der Projektbaum.
- **Reihenfolge:** Erst einzelne Lautsprecher, dann Line-Arrays und andere Gruppen, jeweils in der Folge des Projektbaums. Stumme
  behalten ihre Nummer. Nach dem Löschen rücken die folgenden nach, ältere Ausdrucke können also andere Nummern zeigen.
- **Bilder mit Reflexionswegen:** Dort sind die Wege nummeriert, Lautsprecher und Hörplätze stehen mit Namen.

## Werte in der Karte ablesen

Die Maus ohne gedrückte Taste über die Karte im Saal führen: Neben ihr stehen Wert und Ort (x; y; z), in jeder
Blickrichtung, auf Publikumsflächen und Schnittebenen, und bei *Differenz zu* der Unterschied.

- Der Wert gilt für den Hörplatz in der Mitte der Rasterzelle, nichts ist dazwischen geschätzt. Bei
  Publikumsflächen ist z die Ohrhöhe, auf ansteigenden samt Boden. Für genauere Orte das Raster der Fläche verkleinern.
- *nicht auswertbar* heißt, dass es an diesem Platz keinen Wert gibt, etwa für T30.
- In Diagrammen und Bildern geht das ebenso, siehe [Detailauswertung](#detailauswertung).

### Pegel mit oder ohne A-Bewertung

Unter *Karte* und unter *Ausgabe → Diagramme und Bilder* lässt sich bei der Größe *Pegel* die *Bewertung* wählen:

| Auswahl | Bedeutung |
| --- | --- |
| Wie üblich (Vorgabe) | alle Terzen zusammen A-bewertet, einzelne Terzen und Bereiche unbewertet; im Bassbereich auch die Summe unbewertet |
| A-bewertet, dB(A) | wie das Ohr: tiefe Töne zählen weniger |
| Unbewertet (Z) | alle Töne zählen gleich. Gut, um den Bass zu beurteilen |

Welche Bewertung gilt, steht über der Legende und im Titel des Bildes. Differenzen, Detailauswertung und 3D-Modell folgen der Auswahl.

## Hineinsehen und messen

- **Schichten ausblenden:** Decke, Rang oder eine andere Schicht anklicken, unter *Eigenschaften* bei *Anzeige*
  *durchsichtig* oder *ausgeblendet* wählen. Das betrifft nur das Bild, gerechnet wird immer mit allen Flächen. Durch
  beides hindurch lassen sich Werte ablesen. *Ansicht → Alle Schichten zeigen* holt alle zurück; auch
  links unter *Materialien* bleibt jede Schicht wählbar. Die Einstellung gilt bis zum Schließen des Projekts.
- **Blick vom Hörplatz:** Hörplatz wählen, *Eigenschaften → Blick von hier*. Die Kamera schaut zur Mitte der aktiven
  Lautsprecher. Ziehen dreht den Kopf, das Mausrad holt das Bild heran. Zurück geht es mit *Ansicht → Schräg*.
- **Publikumsflächen in Ohrhöhe:** *Ohrhöhe* in der Werkzeugleiste oder *Ansicht → Publikumsflächen in Ohrhöhe* hebt Umriss und
  Karte vom Boden auf die Höhe, für die gerechnet wird. Daneben steht die Deckkraft der Karte, voreingestellt sind 70 %. Dünne
  Linien zeigen den Boden dazu, die Würfel zum Ziehen bleiben dort. Beim Blick vom Hörplatz und unter *Saal bauen* liegt
  alles auf dem Boden.
- **Dach durchsichtig:** *Dach* in der Werkzeugleiste oder *Ansicht → Dach durchsichtig* macht alles über einer Höhe durchsichtig,
  auch Träger und den oberen Teil der Wände. Daneben stehen dann die Höhe, gemessen ab dem tiefsten Punkt des Raums (vorgegeben
  3 m), und die Deckkraft (10 %, *Dach aus* blendet ganz aus). Klicks gehen durch das Dach hindurch. Gerechnet wird immer mit dem
  ganzen Raum. Beim Blick vom Hörplatz und unter *Saal bauen* bleibt das Dach fest.
- **Maße des Raums:** Links auf *Raum* klicken. *Eigenschaften* zeigt Länge, Breite, Höhe, Volumen, Oberfläche und Teile. Ändern
  geht nur unter *Saal bauen*, der Knopf dort führt hin. Bei importierten Modellen sind es die größten Maße; ihre Form ändert
  nur das Programm, aus dem sie stammen.
- **Lot:** Eine dünne Linie führt von jedem Hörplatz senkrecht zum Boden darunter und macht seine Höhe sichtbar.
- **Abstand messen:** *Ansicht → Abstand messen* (Strg+M), dann zwei Punkte anklicken. Sie rasten an Lautsprechern,
  Hörplätzen und Raumecken ein. Der Abstand steht im Bild, unten dazu die waagrechte Strecke und der
  Höhenunterschied. Wird ein eingerasteter Lautsprecher später verschoben, geht die Strecke mit. Ein dritter Klick
  beginnt neu, Strg+M beendet das Messen.

## EQ, Line-Arrays und Sub-Arrays

- **EQ und Weichen:** bei jedem Lautsprecher und Array unter *Eigenschaften → EQ und Weichen*. Hochpass und
  Tiefpass (Linkwitz-Riley, Butterworth), Glocke und Terz-EQ wirken nacheinander, die Kurve zeigt die Summe
  ([EQ und Frequenzweichen](eq.md)).
- **Line-Array:** *Einfügen → Line-Array*. Ort ist die vordere Oberkante des obersten Elements. Die Tabelle nennt
  je Element den Winkel zum Element darüber und den Gain; der Knopf darunter öffnet die Filter der gewählten
  Zeile. Unter *Flugwerk* lassen sich die zulässigen Winkel eintragen, andere lehnt das Programm dann ab.
- **Sub-Array:** *Einfügen → Sub-Array*, nebeneinander oder als Niere. Bei der Niere spielt der hintere Sub
  umgepolt und um die Laufzeit des Abstands später. Ändert sich der Abstand, die Verzögerung mit anpassen.

Nötig sind die Messdaten eines einzelnen Elements, nicht die des ganzen Arrays. Was die Rechnung leistet und was
nicht, steht unter [Line-Arrays](line-arrays.md). Lasten und Statik prüft das Programm nicht.

## Anlagen aus EASE Focus (XLD)

*Datei → Anlage aus EASE Focus importieren (XLD)* übernimmt Ort, Ausrichtung, Delay, Gain und EQ aller
Lautsprecher einer Datei. Was schon im Projekt steht, bleibt. Der ganze Import lässt sich mit einem Schritt
rückgängig machen.

1. **Messdaten je Modell:** XLD enthält keine, nur den Namen des Modells. Heißt ein eigener Lautsprecher genauso,
   ist er schon gewählt. Sonst über *Datei …* eine SOFA- oder CSV-Datei angeben, ein einfaches Muster nehmen oder
   das Modell mit *nicht importieren* auslassen.
2. **Maximalpegel:** Gain und EQ in der Datei gelten relativ zum Maximalpegel der Box. Bei einfachen Mustern gehört
   er in das Feld *Maximalpegel in 1 m*, in dB(A), die Vorgabe von 105,7 dB(A) ist nur ein Platzhalter. Messdaten bringen ihren
   Pegel mit; er ist nicht immer der Maximalpegel.
3. **Line-Arrays:** Die Datei nennt nur einen Eintrag je Array. Zahl und Höhe der Elemente im Dialog eintragen, die
   Winkel danach in den Eigenschaften. Steht ein passendes Array schon im Projekt, übernimmt *wie „…“* seinen Aufbau
   samt Winkeln.
4. **Lage:** Angeben, welcher Punkt der Datei der [Nullpunkt](#nullpunkt) des Projekts wird und wie die Anlage gedreht ist. Darunter
   steht laufend, wie weit Anlage und Raum reichen und welche Lautsprecher außerhalb liegen.

Achsen, Bezugspunkte und Grenzen des Formats stehen in
[Lautsprecherdaten importieren](import-lautsprecher.md#xld-anlagen-aus-ease-focus).

## Varianten vergleichen

Eine Variante ist ein zweiter Stand desselben Projekts, etwa mit Vorhang, anderer Bestuhlung oder anderen
Lautsprechern. Alle Stände liegen in derselben Projektdatei.

1. *Varianten → Neue Variante* kopiert den angezeigten Stand ohne seine Ergebnisse, *Mit Ergebnissen kopieren* samt Ergebnissen. Oben neben
   dem Knopf *Varianten* steht danach die Auswahl; alles, was du änderst, gilt nur für den gewählten Stand. *Rückgängig* zählt je Stand für sich.
   Karte und Tabelle bleiben leer, bis die Variante gerechnet ist.
2. Rechts unter *Variante* den Eintrag *Alle Varianten* wählen und rechnen. Was schon mit denselben Einstellungen gerechnet und
   aktuell ist, bleibt stehen.
3. *Differenz zu* unter *Karte* zeigt den Unterschied zu einem anderen Stand: rot mehr, blau weniger, grau kaum
   Unterschied. In der Tabelle der Hörplätze steht er in Klammern.
4. *Varianten → Karten nebeneinander* zeigt die Stände mit gemeinsamer Farbskala und den Mitteln der Kennwerte. Zuerst sind es alle mit demselben,
   aktuellen Ergebnis; der Knopf *Varianten* links neben dem Bild schränkt das ein. Was grau ist, muss erst gerechnet werden.
   *Kennwerte als Tabelle (CSV)* speichert die Zahlen.

- **Umbenennen, löschen und mehr** stehen im Menü *Varianten* und am gleichnamigen Knopf in der Werkzeugleiste.
- **An eine Messung anpassen:** *Varianten → An gemessene Nachhallzeit anpassen* ändert die Absorptionsgrade so, dass die
  Rechnung die gemessene Nachhallzeit trifft, und legt das Ergebnis als Variante an, siehe
  [Materialien anpassen](kalibrierung.md#im-programm).
- **Ohne Differenz:** Fehlt das Ergebnis im anderen Stand noch, zeigt die Karte die eigenen Werte und sagt das darunter.
- **Gleiche Plätze:** Differenzen gibt es nur, wenn die Plätze in beiden Ständen am selben Ort liegen. Karten
  nebeneinander gehen auch mit anderer Bestuhlung.
- **Kleine Unterschiede:** T30 streut je Platz (siehe *Genauigkeit* unten). Bei einzelnen Plätzen ist ein
  Unterschied in dieser Größe noch keine Aussage, das Mittel über die Fläche ist verlässlicher.
- **Umschalten ohne Differenz:** Ohne [feste Grenzen](#farben-linien-und-ziel) richtet sich der Bereich der Farben nach
  dem jeweiligen Stand. Mit festen Grenzen bedeutet dieselbe Farbe überall dasselbe.
- Der Report beschreibt den angezeigten Stand. Eine gelöschte Variante kommt nicht zurück, das Programm fragt
  vorher.

## Sprachverständlichkeit mit Störgeräusch

**Für den STI mindestens mit *Standard* rechnen:** In großen, halligen Sälen zeigt die *Vorschau* ihn bis rund 0,03 zu gut,
wenn ein Hörplatz nahe an einer Wand oder am Boden liegt. An einzelnen Plätzen kann es mehr sein.

Ohne weitere Angaben zeigt der STI nur den Einfluss von Hall und Echos und fällt im besetzten Saal zu gut aus.
*Bearbeiten → Sprache und Störgeräusch …* ergänzt, was noch dazugehört. Derselbe Knopf steht unter der Karte, wenn
der STI zu sehen ist. Eine neue Rechnung ist nicht nötig.

1. **Störgeräusch am Platz:** am besten gemessene Pegel je Oktave eintragen. Ohne Messung die Grenzkurve NR aus der
   Vorgabe für die Lüftung nehmen; sie enthält kein Publikum.
2. **Pegel der Sprache:** im Mittel der Plätze eines Ergebnisses, an einem Hörplatz oder in 1 m vor dem lautesten
   Lautsprecher. Beim Wechsel des Orts rechnet das Feld um, die Sprache bleibt gleich laut. Für die Plätze braucht es
   ein aktuelles Ergebnis mit *Nachhall und Kennwerte* oder *Breitband-Impulsantwort*.

- Gespeichert wird der Pegel in 1 m. Verschiebst du danach Lautsprecher, bleibt dieser gleich, der Pegel an den
  Plätzen ändert sich also mit. Die Größe *Sprachpegel* zeigt ihn als Karte.
- Mit mehreren Varianten gilt die Angabe wahlweise für alle.
- Unter der Karte, in CSV-Tabellen und im Report steht, womit der STI gerechnet ist. *Rückgängig* betrifft die Angaben
  nicht.

Was genau gerechnet wird, steht unter [Sprachverständlichkeit](publikum.md#sprachverständlichkeit-mit-störgeräusch).

## Farben, Linien und Ziel

Der Knopf *Farben, Linien und Ziel …* unter der Karte stellt ein, wie die gewählte Größe dargestellt wird. Das gilt für
die Karte im Saal, alle Bilder, den Report und das 3D-Modell, und zwar in allen Varianten des Projekts.

| Einstellung | Wirkung |
| --- | --- |
| Farbskala | Für alle Größen. Vorgabe ist Turbo; Turbo und Jet trennen feine Unterschiede, Blau, Viridis und Cividis sind auch bei Farbsehschwäche lesbar. [Eigene Skalen](#eigene-farbskalen) stehen mit in der Liste; bringt eine feste Werte mit, gilt sie nur für diese Größe |
| Auch für neue Projekte | Macht die Farbskala zum Standard auf diesem Rechner |
| Stufen und Bereich automatisch anpassen | Vorgabe. Wählt für jede Karte die Stufenbreite so, dass die Werte den ganzen Farbbereich nutzen, siehe [unten](#automatische-farbstufen) |
| Höchstens so viele Stufen | Vorgabe 20, möglich sind 2 bis 40 |
| Breite einer Stufe | Ohne Automatik, etwa 3 dB. Die Karte zeigt dann vom größten Wert nach unten höchstens so viele Stufen wie darüber eingestellt |
| Fließende Übergänge | Farbverlauf statt Stufen |
| Feste Grenzen | Ohne Automatik. Der Bereich bleibt gleich, auch nach Änderungen und beim Umschalten der Variante. *Aus den Karten* wählt Grenzen, die für alle Varianten dieses Ergebnisses passen. Höchstens 40 Stufen |
| Stufe der Differenzkarte | Farbstufe beim Vergleich zweier Varianten |
| Isolinien | Linien gleicher Werte, an höchstens 8 runden Stufengrenzen oder an eigenen Werten, zum Beispiel `85; 88` |
| Histogramm | Nur für Bilder und Report, dort steht es neben der Farbskala. Im Fenster ist es immer zu sehen |
| Zielbereich | *Mindestens*, *höchstens* oder beides. Plätze außerhalb sind schraffiert, etwa alle mit einem STI unter 0,5. Der Anteil der Plätze im Ziel steht unter der Karte |
| Toleranzband | Färbt alle Plätze um einen Zielwert einheitlich, etwa 92 dB, bis 3 dB darunter und 1 dB darüber. Als *Ziel* gilt das *Mittel der Karte*, der *Median der Karte* oder ein *Fester Wert*; Mittel und Median folgen jeder Karte von selbst. Ein neues Band beginnt mit dem Mittel und ±3 dB. Ziel und Anteil der Plätze im Band steht unter der Karte. Wahlweise bekommen auch die Plätze daneben je eine Farbe |

Feste Grenzen, eigene Werte für Isolinien, Zielbereich und Toleranzband einer Größe gelten für jede Terz. Beim Pegel passen Grenzen für den Summenpegel
deshalb meist nicht zu einer einzelnen Terz. *Vorgaben* stellt alles zurück. Die Einstellungen stehen in der
Projektdatei; *Rückgängig* betrifft sie nicht.

Isolinien und Zielbereich erscheinen im Saal, in den 2D-Karten und im Report. Differenzkarten, das Bild der
3D-Ansicht und das 3D-Modell zeigen sie nicht. Ältere Versionen des Programms lehnen Projekte mit Isolinien, Zielbereich,
Histogramm oder eigener Stufenzahl ab.

Neben jeder Farbstufe steht, welcher Anteil der Plätze in ihr liegt, darüber Mittel, kleinster und größter Wert und
Standardabweichung.

### Automatische Farbstufen

Kleine Unterschiede bekommen schmale Stufen, große breite: 0,3 dB, wenn der Pegel um 5 dB schwankt, 2 dB bei
30 dB. Die Breite ist immer rund (1; 1,5; 2; 2,5; 3; 4; 5; 6 oder 8 mal eine Zehnerpotenz), mit höchstens 20 Stufen je
Karte, auf Wunsch bis 40. Reicht der Unterschied für die feinste Breite nicht aus, sind es weniger Stufen.

- **Dieselbe Farbe bedeutet nicht in jeder Karte dasselbe.** Auch ein sehr gleichmäßig beschallter Saal zeigt helle und
  dunkle Farben. Maßgeblich sind die Zahlen der Legende. Zum Vergleich von Ständen oder Sälen die Automatik
  ausschalten und feste Grenzen setzen; *Varianten → Karten nebeneinander* und
  der Report nutzen je Größe immer eine gemeinsame Skala.
- **Untergrenze:** Feiner als 0,2 dB beim Pegel, 0,06 dB bei C50 und C80, 0,006 s bei T30 und 0,003 beim STI wird es nicht.
  So feine Stufen zeigen bei T30 und C80 auch die Streuung der Strahlen: Ein Farbwechsel zwischen Nachbarplätzen ist dann
  noch keine Aussage.
- **Legende:** Bei mehr als 12 Stufen steht nur ein Teil der Zahlen daneben. Die Maus darüber nennt Bereich und Anteil jeder
  Stufe.
- **Ausreißer:** Die 2 % der Plätze mit den kleinsten und die 2 % mit den größten Werten verbreitern die Stufen nicht. Was
  außerhalb liegt, steht in der Legende als „unter …“ oder „über …“. Minimum und Maximum in der Statistik bleiben die
  echten Werte.
- **Toleranzband:** Seine Grenzen sind immer auch Stufengrenzen. Dafür werden die Stufen etwas breiter oder am Band ungleich.
- **Ausschalten:** Die Stufe bleibt zunächst, wie die Automatik sie für alle Varianten gewählt hat, und lässt sich
  dann ändern.
- Differenzkarten behalten ihre eigene, feste Stufe. Skalen mit festen Werten passen sich nicht an.

### Eigene Farbskalen

*Neu …* legt eine Skala an und beginnt mit den Farben der gewählten, *Ändern …* und *Löschen* gibt es nur für eigene.
Die Farben gelten auf eine von drei Arten:

| Farben gelten | Bedeutung |
| --- | --- |
| Gleichmäßig über den Bereich der Karte | Wie bei den mitgelieferten Skalen, für alle Größen |
| An festen Werten, dazwischen fließend | Zum Beispiel Blau bei 80 dB, Grün bei 95 dB, Rot bei 105 dB |
| Stufen mit festen Grenzen | Zum Beispiel Rot bis STI 0,45, Gelb bis 0,6, darüber Grün |

- **+** fügt über einer Farbe eine weitere ein, **−** entfernt sie. *Aus der Karte* verteilt die Werte über den Bereich
  der gezeigten Karte.
- Gespeichert wird erst mit *OK* im Fenster *Farben, Linien und Ziel*, und zwar in der
  [Benutzerdatenbank](benutzerdatenbank.md) für alle Projekte. Verwendete Skalen liegen zusätzlich im Projekt.
- Eine Änderung wirkt in allen Varianten des offenen Projekts. Andere Projekte behalten ihre Kopie. Ein anderer Name
  beim Ändern legt eine zweite Skala an.
- Braucht eine andere Größe die Skala noch, lässt sie sich nicht löschen.

## Detailauswertung

Unter dem 3D-Bild steht die Auswertung zu dem, was gerade gewählt ist, im Projektbaum oder mit einem Klick im Saal:

| Gewählt | Diagramme |
| --- | --- |
| Hörplatz | Frequenzgang, Nachhallzeit je Terz, Energie-Zeit-Kurve, Impulsantwort, Reflektogramm |
| Überschrift *Hörplätze* | Dieselben Diagramme für alle Plätze, dazu die Reflexionswege aller Hörplätze im Saal |
| Lautsprecher, Line-Array, Sub-Array | Polardiagramm, Richtdiagramm, Abstrahlballon, Reflektogramm nur dieses Lautsprechers. Rechts oben ist die Richtung wählbar: *Horizontal*, *Vertikal* oder beides. Was die Bilder zeigen: [Richtcharakteristik ansehen](richtcharakteristik.md) |
| Überschrift *Lautsprecher* | Reflektogramm aller eingeschalteten Lautsprecher |
| Publikumsfläche, Schnittebene | Karte von oben in Größe und Terz aus dem Bereich *Karte*, Ankunftszeit |
| Überschrift *Publikumsflächen* | Gemeinsame Karte, Frequenzgang, Nachhallzeit je Terz und Verteilung aller Flächen, auch für alle zusammen |
| Ergebnis | Bei Hörplätzen alle Plätze in einem Diagramm (bis zu 16, wählbar), sonst die Karte |

- **Läuft mit:** Direktschall und Reflektogramm folgen jeder Änderung, auch beim Ziehen mit der Maus. Nachhall, Impulsantwort und
  Bassbereich gelten nach einer Änderung als veraltet, F5 rechnet sie neu.
- **Reflexionswege im Saal:** Beim *Reflektogramm* den Schalter *Wege im Saal* einschalten. Das 3D-Bild zeigt dann alle
  Schallwege des Diagramms in denselben Farben, die stärksten kräftig und mit derselben Nummer. Ein Klick auf einen Punkt im
  Diagramm hebt seinen Weg rot hervor und schaltet die Wege bei Bedarf ein. Noch ein Klick auf denselben Punkt oder daneben
  hebt das auf. Liegen mehrere Wege auf einem Punkt, etwa von linkem und rechtem Lautsprecher, sind alle hervorgehoben. Mit der
  Tastatur gehen Pfeil links und rechts durch die Punkte, Esc wählt ab. Berücksichtigt sind Reflexionen bis zur 2. Ordnung,
  dazu Beugung an Kanten.
- **Relative Pegel:** Der Schalter *Relative Pegel* beim *Reflektogramm* setzt den Direktschall auf 0 dB. Jede Reflexion zeigt dann,
  wie viel leiser (−) oder lauter (+) sie ist. Bei mehreren Lautsprechern gilt der Direktschall, der zuerst eintrifft, bei
  verdecktem Direktschall die erste Ankunft. Welcher Weg 0 dB ist und sein Pegel stehen über dem Diagramm.
- **Wege filtern:** Der Knopf *Filter* beim *Reflektogramm* lässt nur Reflexionen 1. Ordnung übrig, nur solche bis zu einer
  Zeit nach der ersten Ankunft oder nur die lautesten, etwa bis 10 dB unter dem lautesten Weg. Das gilt im Diagramm und im
  Saal. Am Knopf steht, wie viele Filter an sind; wie viele Ankünfte fehlen, steht über dem Diagramm.
- **Wege aller Hörplätze:** Im Projektbaum auf die Überschrift *Hörplätze* klicken und beim *Reflektogramm* *Wege im Saal*
  einschalten. Zu sehen sind je Platz der Direktschall und die vier stärksten Reflexionen, alle Wege wären zu unübersichtlich.
  Ein Diagramm gibt es dazu nicht, es gilt immer für einen Platz.
- **Reflexionen eines Lautsprechers:** Lautsprecher anklicken, *Reflektogramm* wählen und daneben den Hörplatz einstellen. Mit
  der Überschrift *Lautsprecher* sind es alle eingeschalteten.
- **Mehrere Flächen in einer Karte:** Der Knopf *Nur diese Fläche* über der Karte nimmt weitere Flächen dazu, mit gemeinsamer Farbskala.
  Zur Wahl stehen Flächen, die mit gleichem Verfahren und gleicher Genauigkeit gerechnet sind. Liegen Flächen übereinander, etwa der Rang
  über dem Parkett, zeigt die Karte dort die obere. Mittel und Verteilung zählen trotzdem beide ganz.
- **Hörplätze wählen:** Ein Diagramm zeigt höchstens 16 Plätze, mehr Kurven lassen sich nicht mehr unterscheiden. Der Knopf über dem
  Diagramm wählt, welche es sind. Ab der neunten Kurve wiederholen sich die Farben, dann gestrichelt und mit hohlen Zeichen.
- **Publikumsflächen vergleichen:** Frequenzgang und Nachhallzeit zeigen je Fläche eine Linie, den Median der Plätze, und ein blasses
  Band, in dem 80 % der Plätze liegen (bis zu 16 Flächen). Die *Verteilung* zeigt die Größe aus dem Bereich *Karte* mit Mittel, Standardabweichung und
  dem Bereich ohne die äußersten 5 %, je Fläche und für alle zusammen nach Quadratmetern. Beim STI steht dort auch das Mittel minus
  Standardabweichung, ein vorsichtigerer Wert als das Mittel. Der Knopf *Alle Flächen* grenzt ein, welche Flächen dabei sind;
  dieselbe Wahl gilt unter *Diagramme und Bilder*. Verglichen wird nur, was mit gleichem Verfahren und gleicher Genauigkeit gerechnet ist.
- **Abstrahlballon:** Ziehen dreht ihn, das Mausrad zoomt, ein Doppelklick stellt den Blick zurück. Rechts oben steht die Terz;
  beim Wechsel bleibt der Blick, so lassen sich Frequenzen gut vergleichen. Mit der Tastatur: Pfeiltasten, Plus, Minus und Pos1.
  Vorne, links und oben gelten für den Lautsprecher selbst, nicht für seine Ausrichtung im Saal.
- **Heranholen und verschieben:** In Diagrammen und Karten holt das Mausrad dort heran, wo der Mauszeiger steht, mit Umschalt feiner. Ziehen
  verschiebt den Ausschnitt, ein Doppelklick oder *Ganz zeigen* zeigt wieder alles. Steht die Maus auf der Beschriftung einer Achse, ändert das
  Mausrad nur diese. *Achsen …* oder ein Rechtsklick legt Anfang und Ende als Zahlen fest, auch weiter als üblich. Karten behalten ihren Maßstab.
  Beim Wechsel zu einem anderen Hörplatz bleibt der Ausschnitt, so lassen sich Plätze vergleichen. Mit der Tastatur: Plus, Minus, 0 für alles
  und die Pfeiltasten, im Reflektogramm nur auf und ab. Polardiagramme haben keine solchen Achsen, dort wird das ganze Bild größer.
- **Werte ablesen:** Die Maus über das Bild führen, ohne zu drücken. In Diagrammen steht der Wert jeder Kurve da,
  die nächste ist markiert; ein Ring zeigt die Stelle. In Karten sind es Wert und Ort, über einer Nummer der Name des Lautsprechers, beim
  Abstrahlballon Richtung und Pegel. Das geht auch unter *Ausgabe → Diagramme und Bilder*.
- **Graue Reiter** gehen gerade nicht. Anklicken zeigt den Grund und was hilft, etwa welches Verfahren fehlt.
- **Mehrere Ergebnisse:** Rechts oben lässt sich wählen, woraus das Diagramm entsteht. Zuerst gilt, was in Karte oder Tabelle steht.
- **Mehr Platz:** Den Rand zum 3D-Bild ziehen oder den Bereich an seiner Titelzeile herausziehen, etwa auf einen zweiten Bildschirm.
- **Ausblenden:** *Ansicht → Detailauswertung*. Die Tabelle der Hörplätze liegt als Reiter daneben und lässt sich ebenso
  herausziehen.

Zum Speichern der Bilder gibt es *Ausgabe → Diagramme und Bilder*.

## Ergebnisse ausgeben

Alles steht im Menü *Ausgabe*. Veraltete Ergebnisse lassen sich nicht ausgeben, sie müssen neu gerechnet werden.

| Eintrag | Inhalt |
| --- | --- |
| Diagramme und Bilder | Eigenes Fenster: Frequenzgang, Nachhallzeit, Energie-Zeit-Kurve, Impulsantwort, Karte, 3D-Ansicht, Frequenzgang, Nachhallzeit und Verteilung je Publikumsfläche, Varianten nebeneinander, Differenzkarte, Reflektogramm, Reflexionswege im Saal, Ankunftszeit, Polardiagramm, Richtdiagramm, Abstrahlballon. Speichern als PNG, SVG oder PDF, oder über die Zwischenablage weitergeben. Heranholen und Achsen wie in der [Detailauswertung](#detailauswertung), gespeichert wird der gezeigte Ausschnitt |
| Wellenausbreitung als Animation | Ein Impuls breitet sich in einer Ebene des Saals aus, siehe [unten](#wellenausbreitung-als-animation) |
| Report erstellen (PDF) | Raum, Lautsprecher, Materialien, Karten und Kennwerte, Vergleich der Publikumsflächen, auf Deutsch oder Englisch. Entsteht im Hintergrund und lässt sich abbrechen |
| Tabelle (CSV) | Übersicht, alle Werte je Terz oder der Frequenzgang einer Impulsantwort |
| Impulsantworten als WAV, SOFA | Braucht ein Ergebnis mit dem Verfahren *Breitband-Impulsantwort* |
| 3D-Modell (glTF) | Der Saal mit der Karte, die gerade zu sehen ist |

Welche Bilder möglich sind, hängt vom Ergebnis ab. Reflektogramm, Reflexionswege, Ankunftszeit und Abstrahlung brauchen keines.

**Auflösung:** Für PNG-Bilder und die Zwischenablage stehen 150, 300 und 600 dpi zur Wahl. 300 dpi reichen für den Druck in einem
Bericht, 600 dpi für große Ausdrucke. SVG und PDF bleiben bei Linien und Text in jeder Größe scharf.

### Wellenausbreitung als Animation

*Ausgabe → Wellenausbreitung als Animation* zeigt, was der Bass im Saal macht. Alle eingeschalteten Lautsprecher geben zugleich einen kurzen
Impuls ab, mit ihrem Pegel, Delay, EQ und ihrer Polung. Rot ist Überdruck, blau Unterdruck.

1. **Ebene:** *Waagrecht in Ohrhöhe*, längs oder quer durch die Raummitte, oder eine eigene [Schnittebene](#schnittebenen-legen).
2. **Dauer:** vorgeschlagen ist die Zeit, in der der Schall anderthalbmal durch den Saal läuft.
3. **Frequenzen:** Der Impuls reicht bis 63, 125 oder 250 Hz. Tiefe Töne haben lange Wellen und sind schneller gerechnet.
4. *Berechnen*. Danach läuft der Film in Zeitlupe, 20- bis 160-mal langsamer. Mit dem Regler geht es zu jedem Zeitpunkt.
5. *Als Video speichern (GIF)* schreibt ein animiertes GIF in der gewählten Zeitlupe. Es läuft im Browser und in Präsentationen und hat
   meist einige MB.

- Der Film zeigt, wohin der Schall läuft, aber keine Pegel. Dafür gibt es das Verfahren *Bassbereich* und die Karte.
- Leise Wellen sind kräftiger gefärbt, als es ihrem Druck entspricht, sonst wären Reflexionen kaum zu sehen.
- Pegel und Abstrahlung einer Box gelten für den ganzen Impuls wie bei seiner mittleren Frequenz.
- Der Film bleibt nicht im Projekt. Die Raumhülle muss geschlossen sein, Hörplätze braucht es nicht.

## Maus im 3D-Bild

| Maus | Wirkung |
| --- | --- |
| Links ziehen | dreht |
| Rechts ziehen, Umschalt und links ziehen | verschiebt |
| Mitte ziehen | verschiebt, mit Umschalt dreht es. Unter [Einstellungen](#einstellungen) umkehrbar |
| Mausrad | holt heran, was unter dem Zeiger liegt, bis auf 0,3 m, oder schiebt es weg |
| Umschalt und Mausrad | dasselbe in kleinen Schritten, einem Viertel der üblichen |
| Klick | wählt ein Objekt. Lautsprecher, Hörplätze und Griffe des gewählten Objekts lassen sich dann mit links ziehen |

Beim *Blick von hier* an einem Hörplatz bleibt der Ort fest: Ziehen dreht den Kopf, das Mausrad holt das Bild heran.

## Einstellungen

*Datei → Einstellungen* (Strg+Komma, auf dem Mac im Programmmenü). Was dort steht, gilt für alle Projekte und bleibt bis zum
nächsten Start:

- **Oberfläche:** Deutsch, Englisch oder wie das Betriebssystem (bei anderen Sprachen Englisch). Der Wechsel gilt ab dem
  nächsten Start. Namen im Projekt, etwa von Flächen und Hörplätzen, bleiben, wie sie sind, ebenso die Namen der
  mitgelieferten Materialien. *Hilfe* öffnet die Anleitung in der Sprache der Oberfläche.
- **Report und Tabellen:** Deutsch oder Englisch für Report und Tabellen (CSV), ohne eigene Wahl wie die Oberfläche. Im
  Reportdialog lässt sich die Sprache noch einmal ändern.
- **Farbschema:** hell, dunkel oder wie das Betriebssystem.
- **Publikumsflächen, Deckkraft der Karte:** dieselbe Wahl wie *Ohrhöhe* in der Werkzeugleiste. Gerechnet wird immer in Ohrhöhe.
- **Dach im 3D-Bild, Durchsichtig ab, Deckkraft des Dachs:** dieselbe Wahl wie *Dach* in der Werkzeugleiste.
- **Maus:** ob die mittlere Taste im 3D-Bild verschiebt oder dreht und ob das Mausrad nach vorn heranholt oder wegschiebt, siehe
  [Maus im 3D-Bild](#maus-im-3d-bild). Die Richtung des Mausrads und die kleinen Schritte mit Umschalt gelten auch für den Plan und den Abstrahlballon.
- **Grafikkarte:** *automatisch* rechnet sie Nachhall und Kennwerte ab 300 Plätzen, wenn der Rechner eine eigene Karte hat.
  *Immer* nutzt sie auch für wenige Plätze und mit eingebauter Grafik. *Grafikkarte prüfen* zeigt, welche gefunden wurde und
  ob sie richtig rechnet. Ist die Variable `AKUFORA_GPU` gesetzt, geht sie vor.

Einstellungen, die zu einer Ansicht gehören, bleiben dort, etwa das Bearbeitungsraster unter *Saal bauen*.

## Hilfe

**Was bedeutet der Wert?** Unter *Verfahren* steht, was das Ergebnis aussagt, unter *Größe*, was die Kenngröße bedeutet und
welche Werte üblich sind. Die Spaltenköpfe der Tabelle, die Einträge der Auswahl und die Kennwerte einer Fläche zeigen
dasselbe, wenn die Maus darauf steht. Alles zusammen: *Hilfe → Kenngrößen und Verfahren erklärt* (Umschalt+F1), dort auch mit Bildern zu den Verfahren; das Fenster kann offen
bleiben. Richtwerte sind Anhaltspunkte, keine Grenzwerte.

*Hilfe* öffnet diese Anleitung (F1) und den Praxistest im Browser. *Fehlerbericht zeigen* öffnet die Datei mit
unerwarteten Fehlern; wiederholt sich einer, steht das nur unten in der Statuszeile. *Über Akufora* nennt Version, Rechenkern und System für Rückmeldungen.

## Was geht

| Bereich | Inhalt |
| --- | --- |
| Projekt (links) | Raum, Materialien, Lautsprecher, Hörplätze, Flächen, Ergebnisse. Das Häkchen schaltet einen Lautsprecher, einen Ordner oder alle stumm, ein Klick auf ein Ergebnis zeigt es an |
| Eigenschaften (links unten) | Werte des gewählten Objekts oder Materials ändern |
| Werkzeugleiste (oben) | Öffnen, Speichern, Rückgängig, der Wechsel zwischen *Saal bauen* und *Akustik rechnen*, der Knopf *Varianten* samt [Auswahl](#varianten-vergleichen), sobald es mehrere gibt, und das, was im jeweiligen Modus oft gebraucht wird. Dieselben Symbole stehen in den Menüs und im Projektbaum. Dort heißt ein Dreieck: Material nicht zugewiesen oder Objekt außerhalb des Raums; ein Kreispfeil: Ergebnis ist veraltet |
| Mitte | Saal in 3D, siehe [Maus im 3D-Bild](#maus-im-3d-bild). *Ansicht* stellt feste Blickrichtungen ein. Die Aufteilung des Fensters bleibt bis zum nächsten Start, *Ansicht → Fensteraufteilung zurücksetzen* stellt die ursprüngliche her |
| Rechnen (rechts oben) | Variante, Verfahren, Orte und Genauigkeit wählen. Eine laufende Rechnung lässt sich jederzeit abbrechen; der Balken zeigt den Anteil des laufenden Schritts, siehe unten |
| Karte (rechts unten) | Größe und Terz der Karte, mit *bis Terz* auch ein Bereich: beim Pegel als Summe, sonst als Mittel. Beim Pegel auch die [Bewertung](#pegel-mit-oder-ohne-a-bewertung). Dazu Legende, Anteil der Plätze je Stufe, Mittel, Bereich und Standardabweichung. Einzelne Werte zeigt die Maus im Saal |
| Detailauswertung (unten) | Diagramme zum gewählten Objekt, siehe [Detailauswertung](#detailauswertung) |
| Hörplätze (unten, eigener Reiter) | Pegel, T30, EDT, C50, C80, D50 und STI je Hörplatz. Ein Klick auf eine Zeile wählt den Hörplatz auch im 3D-Bild und im Projekt; umgekehrt ist seine Zeile markiert |

- **Veraltet:** Ändert sich etwas, das in die Rechnung eingeht, rechnet der angezeigte Direktschall von selbst neu.
  Jedes andere Ergebnis ist danach als „veraltet“ markiert und verschwindet aus Karte und Tabelle. Raster und Genauigkeit zählen nicht dazu.
- **Neu berechnen:** Rechtsklick auf ein Ergebnis rechnet es mit seinen bisherigen Einstellungen neu, Rechtsklick auf
  *Ergebnisse* alle oder nur die veralteten. Dasselbe steht unter *Bearbeiten*; F5 rechnet alle veralteten.
- **Karte wechseln:** Alle Größen entstehen gleich bei der Rechnung, im Schritt *Kenngrößen*. Die Karte wechselt danach
  sofort. Dauert es doch einmal länger, steht *wird berechnet* gelb und fett im Bereich *Karte*.
- **Ergebnisse aus 0.1.1 und älter** enthalten die Größen noch nicht. Akufora holt sie beim ersten Wechsel der Größe
  einmal nach und zeigt solange ein Wartefenster. Bei Impulsantworten auf sehr vielen Plätzen kann das über eine Minute
  dauern. Nach dem Speichern sind sie im Projekt enthalten.
- **Nicht jede Größe geht immer:** Das Stärkemaß G gilt nur für einen einzelnen Lautsprecher, der Seitenschallgrad LF
  braucht eine Blickrichtung. Passt etwas nicht, steht der Grund sofort im Bereich *Karte*, ohne Rechnung.
- **Genauigkeit:** T30 schwankt mit den gewürfelten Strahlen. Im Beispielsaal streut es je Hörplatz bei 20.000
  Strahlen um bis zu 0,4 s, bei 100.000 um rund 0,1 s, bei 500.000 um rund 0,06 s.
- **Fortschritt:** Unter dem Balken steht der Schritt: *Direktschall*, *Reflexionen*, *Strahlen*, *Wellen*, *Impulsantworten* und
  *Kenngrößen* mit Prozent, *Raumgitter* ohne. Die Prozente sind der Anteil am Rechenaufwand des Schritts, bei Direktschall und Reflexionen
  die fertigen Plätze. Jeder Schritt beginnt wieder bei 0 %. Durchgehend läuft der Balken beim Report, beim Einfluss geschätzter
  Materialwerte und in jedem Durchgang der Materialanpassung. Klingt der Saal länger nach als geschätzt, rechnet Akufora
  die Strahlen mit doppelter Dauer noch einmal.
- **IACC** steht in der Tabelle der Hörplätze nur bei Impulsantworten, die ab Version 0.2.1 gerechnet sind.
- **Ein Strich** in der Tabelle heißt: An diesem Platz ist der Wert nicht auswertbar.

## Was noch fehlt

In [Python](publikum.md) vorbereitete Projekte lassen sich hier öffnen, ändern und rechnen, die Projektdatei ist dieselbe. Form und Lage der Raumflächen lassen sich nicht verändern, das bleibt Sache des
3D-Programms.

## Aufbau

Paket `akufora.oberflaeche`, mit PySide6 (Qt 6, LGPL-3.0) und VTK (BSD-3-Clause). Das Startbild steht im eigenen Paket
`akufora_start`, das nur Qt lädt und deshalb sofort da ist:

| Datei | Aufgabe |
| --- | --- |
| `fenster.py` | Hauptfenster |
| `bearbeiten.py` | Änderungen am Projekt ohne Qt: Import, Materialien, Rückgängig |
| `eigenschaften.py`, `filterdialog.py`, `anlagendialog.py`, `farbdialog.py`, `skalendialog.py`, `farben.py`, `sprachdialog.py`, `dialoge.py`, `datenbankdialog.py`, `gehaeusedialog.py`, `flaechenwahl.py` | Eingabefelder und Dialoge |
| `einstellungen.py`, `merkliste.py` | Dialog Einstellungen und was sich das Programm merkt |
| `sprache.py`, `englisch.py`, `englisch_kern.py` | Sprache der Oberfläche und englische Texte. Im Code steht der deutsche Text in `_t("…")`; ein Test meldet, wenn die Übersetzung fehlt |
| `publikumsbau.py`, `publikumsmodus.py` | Publikumsflächen als Rechteck zeichnen und an Griffen ziehen, ohne und mit Fenster |
| `szene.py`, `ansicht3d.py` | 3D-Szene und ihr Fensterteil |
| `karte.py` | Farben, Legende und Tabelle zu einem Ergebnis, auch als Differenz zu einer Variante |
| `rechnung.py` | Rechnung und Report in einem eigenen Prozess, damit das Fenster bedienbar bleibt |
| `hoerdialog.py` | Anhören am Hörplatz und Wiedergabe |
| `vorschlagdialog.py` | Vorschläge für Delays und Ausrichtung zeigen und übernehmen |
| `filmfenster.py` | Wellenausbreitung als Animation: Angaben, Abspielen, Speichern |
| `anpassdialog.py` | Messwerte für die Anpassung der Materialien eingeben, Ergebnis zeigen |
| `ausrichtung.py` | Achsen, Ausrichten auf einen Punkt, Abstrahlkegel |
| `nachfuehrung.py` | Direktschall in kurzen Abschnitten und als Vorschau, im Prozess des Fensters |
| `details.py`, `detailfeld.py` | Detailauswertung: welche Diagramme es zum gewählten Objekt gibt, warum gerade keine, und ihr Bereich |
| `flaechenknopf.py` | Auswahl der Publikumsflächen und Hörplätze, die Detailauswertung und Bilder gemeinsam zeigen |
| `ballonansicht.py` | Abstrahlballon zum Drehen |
| `ausgabe.py`, `bilder.py` | mögliche Bilder zu einem Projekt und das Fenster dazu |
| `bildfeld.py` | zeigt ein Bild; heranholen, verschieben, Achsen einstellen |
| `startseite.py`, `hilfe.py` | erste Schritte bei leerem Projekt, Menü *Hilfe* |
| `erklaerungen.py`, `verfahrensbild.py`, `kenngroessenfenster.py` | Texte und Bilder zu Kenngrößen und Verfahren, Fenster zum Nachschlagen |
| `warten.py` | zeigt bei Importen und beim Öffnen, dass gearbeitet wird |
| `wachhalten.py` | hält den Rechner während einer Rechnung wach |
| `aufraeumen.py` | Pythons Speicherbereinigung nur im Hauptfaden, sonst stürzt Qt ab |
| `felder.py`, `meldungen.py` | Eingabefelder, die sich nicht unbemerkt verstellen; Fehler in verständlichen Worten |
| `sicherung.py`, `merkliste.py` | automatische Sicherung; zuletzt geöffnete Projekte und Fensteraufteilung |
| `besetzung.py` | Besetzung der Publikumsflächen: Auswahl, Nachfrage beim Anlegen, Hinweis auf blanken Boden |
| `beispiel.py` | Beispielsaal |
