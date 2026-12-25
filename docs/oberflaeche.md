# Desktop-Oberfläche

```
pip install -e "./python[desktop]"
raumakustik                          # oder: raumakustik saal.raumakustik
```

Unter Windows und Linux liegt `raumakustik` in der Umgebung, also `.venv\Scripts\raumakustik` bzw.
`.venv/bin/raumakustik`. Fertige Installationspakete gibt es noch nicht.

**Zum Ausprobieren:** *Datei → Beispielsaal laden*, rechts *Orte: Parkett* wählen, *Rechnen* drücken und danach
unter *Karte* die Größe wechseln.

## Was geht

| Bereich | Inhalt |
| --- | --- |
| Projekt (links) | Raum, Lautsprecher, Hörplätze, Flächen, Ergebnisse. Das Häkchen schaltet einen Lautsprecher stumm, ein Klick auf ein Ergebnis zeigt es an |
| Mitte | Saal in 3D: links ziehen dreht, mittlere Taste verschiebt, Mausrad zoomt. *Ansicht* stellt feste Blickrichtungen ein |
| Rechnen (rechts oben) | Verfahren, Orte und Genauigkeit wählen. Eine laufende Rechnung lässt sich jederzeit abbrechen |
| Karte (rechts unten) | Größe und Terz der Karte, mit Legende, Mittel und Bereich |
| Hörplätze (unten) | Pegel, T30, EDT, C50, C80, D50 und STI je Hörplatz |

- **Veraltet:** Ändert sich etwas, das in die Rechnung eingeht, ist das Ergebnis als „veraltet“ markiert und
  verschwindet aus Karte und Tabelle. Die Rechnung mit denselben Einstellungen ersetzt es.
- **Genauigkeit:** T30 schwankt mit den gewürfelten Strahlen. Im Beispielsaal streut es je Hörplatz bei 20.000
  Strahlen um bis zu 0,4 s, bei 100.000 um rund 0,1 s, bei 500.000 um rund 0,06 s.
- **Ein Strich** in der Tabelle heißt: An diesem Platz ist der Wert nicht auswertbar.

## Was noch fehlt

Raummodelle importieren, Lautsprecher und Plätze setzen und verschieben, Materialien zuweisen, Diagramme und
Report gehen bisher nur über [Python](projektdatei.md). Die Projektdatei ist dieselbe: In Python vorbereitete
Projekte lassen sich hier öffnen und rechnen. Die Oberfläche gibt es nur auf Deutsch.

## Aufbau

Paket `raumakustik.oberflaeche`, mit PySide6 (Qt 6, LGPL-3.0) und VTK (BSD-3-Clause):

| Datei | Aufgabe |
| --- | --- |
| `fenster.py` | Hauptfenster; ruft nur Methoden von `Projekt` auf |
| `szene.py`, `ansicht3d.py` | 3D-Szene und ihr Fensterteil |
| `karte.py` | Farben, Legende und Tabelle zu einem Ergebnis |
| `rechnung.py` | rechnet in einem eigenen Prozess, damit das Fenster bedienbar bleibt |
| `beispiel.py` | Beispielsaal |
