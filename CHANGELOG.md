# Akufora: Änderungen

Was sich in jeder Version für die Anwendung ändert, die neueste zuerst. Welche Version läuft, steht unter
*Hilfe → Über Akufora*. Was insgesamt schon geht und was fehlt, steht im
[Umsetzungsstand](https://github.com/schweizp/akufora/blob/main/docs/umsetzungsstand.md).

## 0.1.2 (in Arbeit)

Projektdateien aus 0.1.0 und 0.1.1 lassen sich weiter öffnen.

### Neu

- **Säle ohne 3D-Modell bauen:** *Datei → Saal bauen* ersetzt *Rechtecksaal anlegen*. Mit Satteldach oder schräger Decke, Bühne,
  Bühnenhaus, Rängen, Tribünen, Stützen und Feldern für Vorhänge, Fenster oder Bestuhlung. Grundriss und Längsschnitt zeigen
  jede Eingabe sofort, und der Saal lässt sich später ändern.
- **Delays vorschlagen:** *Bearbeiten → Delays vorschlagen* berechnet, wie viel Verzögerung Stützlautsprecher und Line-Arrays
  gegenüber der Hauptanlage brauchen, und zeigt, wie viel später sie auf ihren Plätzen ankommen.
- **Ausrichtung vorschlagen:** *Bearbeiten → Ausrichtung vorschlagen* sucht Azimut und Neigung für möglichst gleichmäßigen
  Direktschall und zeigt den Unterschied zu vorher.
- **Am Hörplatz anhören:** *Ausgabe → Am Hörplatz anhören* spielt Klatschen, eine Tonfolge oder eine eigene Aufnahme so ab, wie
  sie am Hörplatz mit Kopfhörer klingt, auf Wunsch mit gemessener Kopf-Übertragungsfunktion (HRTF) aus einer SOFA-Datei.

### Behoben

- Um die Erklärung unter *Verfahren* und die Texte unter *Karte* blieb unnötig viel Leerraum, vor allem auf dem Mac.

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
