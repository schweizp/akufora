# 3D-Ansicht

[English version](en/ansicht.md)

Das Raummodell als Bild, mit eingefärbten Publikumsflächen und Lautsprechern. Ausgabe als PNG, SVG
oder PDF (nach der Dateiendung). Benötigt matplotlib: `pip install "akufora[karte]"`.

```python
for name in ("Parkett", "Rang"):
    projekt.berechne(name, "reflexionen", flaeche=name, ordnung=0)   # Direktschall mit Verdeckung

projekt.zeichne_ansicht("saal.png", ["Parkett", "Rang"])
projekt.zeichne_ansicht("anlage.png", ziellinien=True, plaetze=True)   # ohne Karte
projekt.zeichne_ansicht("reihe12.png", ["Parkett", "Rang"], von_platz="Reihe 12")
```

- **Karten:** Alle genannten Ergebnisse teilen eine Farbskala. Ohne weitere Angabe erscheint der
  Summenpegel, mit `groesse="c80"` ein [anderer Kennwert](publikum.md#größen).
  Auch [Schnittebenen](schnittebene.md) sind möglich.
  Publikumsflächen ohne Ergebnis erscheinen als Umriss.
- **Farben:** `stufe`, `grenzen`, `farbskala`, `stufenlos`, `einheit` und `toleranzband` wie bei
  [Karten](publikum.md#karte). Isolinien, Schraffur und Statistik gibt es nur in der 2D-Karte.
- **Lage der Farben:** Sie liegen auf dem Boden der Fläche, die Werte gelten in Ohrhöhe darüber.
- **Lautsprecher:** Quader mit heller Vorderseite, Pfeil in Abstrahlrichtung. Sie sind immer
  sichtbar, auch hinter Einbauten, und in großen Räumen größer als echt gezeichnet. Stumme fehlen.
- **`ziellinien=True`** verlängert die Achse jeder Box bis zur ersten Raumfläche; das Kreuz ist der
  Zielpunkt.
- **`plaetze=True`** zeichnet die Hörplätze ein, `plaetze=["Reihe 12"]` nur die genannten.
- **Nummern:** Lautsprecher stehen als Zahl und Hörplätze als Buchstabe im Bild, die Namen in der Legende darunter, siehe
  [Nummern im Bild](oberflaeche.md#nummern-im-bild). Mit `wege` stehen die Namen im Bild, weil dann die Wege nummeriert sind.

- **`ballon_hz=4000`** zeigt statt der Boxen ihre Abstrahlung in dieser Terz, siehe
  [Richtcharakteristik](richtcharakteristik.md#im-raum).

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

## Reflexionswege

Zeigt, über welche Flächen der Schall zu einem Hörplatz kommt, etwa um ein [Echo](publikum.md#echos-finden) zu
verfolgen:

```python
suche = dict(quellen="Links", ab_ms=30, anzahl=3)   # die drei stärksten Reflexionen ab 30 ms
projekt.zeichne_reflektogramm("Reihe 12", "r.png", **suche)
wege = projekt.reflexionswege("Reihe 12", **suche)
projekt.zeichne_ansicht("wege.png", wege=wege, plaetze=["Reihe 12"])
```

Mit denselben Angaben gehört eine Nummer im [Reflektogramm](diagramme.md#reflektogramm) und in der
3D-Ansicht zum selben Weg. Rechts stehen je Nummer Flächen, Zeit nach der ersten Ankunft und Pegel.
Farben wie im Reflektogramm: Direktschall schwarz, 1. Ordnung blau, 2. Ordnung orange.

| Angabe | Wirkung |
| --- | --- |
| `ordnung=2` | höchstens so viele Reflexionen hintereinander |
| `quellen="Links"` | nur diese Boxen, sonst alle aktiven |
| `ab_ms`, `bis_ms` | Zeitbereich nach der ersten Ankunft; `ab_ms` gilt nur für die Nummern der Reflexionen |
| `bereich_db=50` | lässt Wege weg, die weit unter dem lautesten liegen |
| `leiser_db=10` | genaue Grenze: nur Wege bis 10 dB unter dem lautesten |
| `anzahl=4` | so viele Reflexionen bekommen eine Nummer |
| `band_hz=1000` | Pegel dieser Terz statt A-bewertet, `(40, 100)` für einen [Bereich](publikum.md#frequenzbereich-und-bewertung) |

Gezeichnet werden nur Wege mit Nummer. Die Linien sind auch hinter Einbauten zu sehen; die Nummer
sitzt auf jedem Reflexionspunkt, beim Direktschall auf halbem Weg. Gleichzeitige und gleich laute
Wege, etwa bei symmetrisch aufgestellten Boxen, teilen sich eine Nummer.

## Ins Innere sehen

Raumflächen zeigen nur ihre Innenseite. Von außen betrachtet fallen Decke und vordere Wände deshalb
weg, dünne Linien deuten sie an. Deckensegel, Träger und Ränge haben eigene Oberseiten und verdecken,
was darunter liegt. `ohne=["Deckensegel", "mat_ceiling"]` blendet Flächen nach ihrem Namen oder nach
ihrem Material aus. Auf die Rechnung hat das keinen Einfluss.

Rechenzeit: einfache Räume rund 3 s, ein Hörsaal mit 1.700 Flächen 8 bis 15 s.

Zum Drehen und Zoomen: [3D-Modell exportieren](export-gltf.md).

Ohne Projekt: `zeichne_ansicht(raum, pfad, titel, [(flaeche, werte)], quellen)`.
