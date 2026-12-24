# 3D-Ansicht

Das Raummodell als Bild, mit eingefärbten Publikumsflächen und Lautsprechern. Ausgabe als PNG, SVG
oder PDF (nach der Dateiendung). Benötigt matplotlib: `pip install "raumakustik[karte]"`.

```python
for name in ("Parkett", "Rang"):
    projekt.berechne(name, "reflexionen", flaeche=name, ordnung=0)   # Direktschall mit Verdeckung

projekt.zeichne_ansicht("saal.png", ["Parkett", "Rang"])
projekt.zeichne_ansicht("anlage.png", ziellinien=True, plaetze=True)   # ohne Karte
projekt.zeichne_ansicht("reihe12.png", ["Parkett", "Rang"], von_platz="Reihe 12")
```

- **Karten:** Alle genannten Ergebnisse teilen eine Farbskala. Ohne weitere Angabe erscheint der
  Summenpegel, mit `groesse=lambda d: kennwerte(d).c80_db[:, 17]` jeder andere Kennwert (dann
  `titel` und `unterzeile` selbst angeben). Auch [Schnittebenen](schnittebene.md) sind möglich.
  Publikumsflächen ohne Ergebnis erscheinen als Umriss.
- **Farben:** `stufe`, `grenzen`, `farbskala`, `stufenlos`, `einheit` und `toleranzband` wie bei
  [Karten](publikum.md#karte). Isolinien, Schraffur und Statistik gibt es nur in der 2D-Karte.
- **Lage der Farben:** Sie liegen auf dem Boden der Fläche, die Werte gelten in Ohrhöhe darüber.
- **Lautsprecher:** Quader mit heller Vorderseite, Pfeil in Abstrahlrichtung. Sie sind immer
  sichtbar, auch hinter Einbauten, und in großen Räumen größer als echt gezeichnet. Stumme fehlen.
- **`ziellinien=True`** verlängert die Achse jeder Box bis zur ersten Raumfläche; das Kreuz ist der
  Zielpunkt.
- **`plaetze=True`** zeichnet die Hörplätze ein.

## Blickrichtung

| Angabe | Blick |
| --- | --- |
| `ansicht="schraeg"` (Standard) | von schräg oben |
| `ansicht="oben"` | Grundriss, x nach rechts, y nach oben |
| `ansicht="vorne"` | gegen die x-Richtung |
| `ansicht="seite"` | in y-Richtung |
| `ansicht=(120, 25)` | eigene Winkel in Grad: Richtung vom Raum zur Kamera im Grundriss, ab der x-Achse gegen den Uhrzeigersinn, und Höhe |
| `von_platz="Reihe 12"` | vom Hörplatz zur Mitte der Lautsprecher, mit Perspektive |

Beim Blick vom Platz ändert `blickziel_m=(0, 9, 2)` das Ziel und `oeffnung_grad` den Bildwinkel
(voreingestellt 80°). Alle anderen Ansichten haben keine Perspektive, Längen bleiben vergleichbar.

## Ins Innere sehen

Raumflächen zeigen nur ihre Innenseite. Von außen betrachtet fallen Decke und vordere Wände deshalb
weg, dünne Linien deuten sie an. Deckensegel, Träger und Ränge haben eigene Oberseiten und verdecken,
was darunter liegt. `ohne=["Deckensegel", "mat_ceiling"]` blendet Flächen nach ihrem Namen oder nach
ihrem Material aus. Auf die Rechnung hat das keinen Einfluss.

Rechenzeit: einfache Räume rund 3 s, ein Hörsaal mit 1.700 Flächen 8 bis 15 s.

Zum Drehen und Zoomen: [3D-Modell exportieren](export-gltf.md).

Ohne Projekt: `zeichne_ansicht(raum, pfad, titel, [(flaeche, werte)], quellen)`.
