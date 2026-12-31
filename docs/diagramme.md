# Diagramme je Hörplatz

[English version](en/diagramme.md)

Frequenzgang, Nachhallzeit, Impulsantwort, Energie-Zeit-Kurve und Reflektogramm einzelner Plätze,
als PNG, SVG oder PDF (nach der Dateiendung). Benötigt matplotlib:
`pip install "akufora[karte]"`.

```python
projekt.punkte_m["Reihe 5"] = (8, 6, 1.2)
projekt.punkte_m["Reihe 12"] = (15, 6, 1.2)
projekt.berechne("Nachhall")                      # Energie-Zeit-Kurven
projekt.berechne("Breitband", "impulsantwort")

projekt.zeichne_diagramm("Nachhall", "pegel.png")                               # alle Hörplätze
projekt.zeichne_diagramm("Breitband", "fein.png", plaetze="Reihe 5")            # 1/12 Oktave
projekt.zeichne_diagramm("Nachhall", "t.png", "nachhallzeit", plaetze="Reihe 5")
projekt.zeichne_diagramm("Nachhall", "e.png", "energie_zeit_kurve", plaetze="Reihe 5", band_hz=500)
projekt.zeichne_diagramm("Breitband", "h.png", "impulsantwort", plaetze="Reihe 5", bis_ms=100)
projekt.zeichne_reflektogramm("Reihe 5", "r.png")
```

| Diagramm | Verfahren der Rechnung | Plätze je Bild | Wofür |
| --- | --- | --- | --- |
| `frequenzgang` | alle | 1 bis 8 | Klangunterschiede zwischen Plätzen, Kammfilter |
| `nachhallzeit` | `energie_zeit_kurve`, `impulsantwort` | 1 (T30, T20, EDT) oder bis 8 (T30) | Halligkeit je Band |
| `energie_zeit_kurve` | `energie_zeit_kurve`, `impulsantwort` | 1 | Verlauf des Abklingens; Knick oder Echo erkennen |
| `impulsantwort` | `impulsantwort` | 1 | Zeitstruktur der ersten Reflexionen |
| Reflektogramm | keines, wird sofort gerechnet | 1 | Welche Fläche wirft welche Box wann und wie laut zurück? |

- **Auflösung:** `aufloesung="terz"` (Standard) oder `"oktave"`, bei Frequenzgang und
  Nachhallzeit. Der Frequenzgang aus einer Impulsantwort ist ohne Angabe fein aufgelöst. Erst dort
  sind Kammfilter und einzelne Raummoden zu sehen; ein Terzpegel mittelt sie weg.
- **Zeiten** zählen ab der ersten Ankunft am Platz. Ihre Laufzeit steht unter dem Titel. Verdeckt ein
  Hindernis den Direktschall, zählen Abklingkurve und Kennwerte ab dem Schall, der um die Kante
  gebeugt wird. Im Reflektogramm heißt er „Beugung an Kante“, bei verdeckten Reflexionen stehen die Flächen
  dahinter, etwa „Beugung an Kante + Decke“.
- **Rasterplätze:** Bei Ergebnissen auf einer [Publikumsfläche](publikum.md) oder
  [Schnittebene](schnittebene.md) sind die Plätze Nummern ab 0, etwa `plaetze=[0, 12]`. Ihre Orte
  stehen in derselben Reihenfolge in `punkte_m` der Fläche.
- **Fehlende Werte:** Bänder ohne auswertbare Nachhallzeit bleiben leer, ebenso beim Verfahren
  `wellen` die Bänder oberhalb der Grenzfrequenz.
- **Veraltete Ergebnisse** lehnt das Programm ab, wie bei Karten.

## Reflektogramm

Jede Linie ist ein Schallweg von einer aktiven Box zum Platz, direkt oder über bis zu zwei Flächen
(`ordnung=3` für drei). Bis zu vier Boxen und die vier stärksten Reflexionen sind nummeriert
und rechts mit Fläche, Box, Zeit und Pegel aufgelistet. Die Reihenfolge bei „Wand 1 + Boden“ ist der
Weg von der Box aus. Die Namen kommen aus dem Raummodell; sprechende Flächennamen lohnen sich.

Die Pegel gelten für jeden Weg einzeln, A-bewertet oder mit `band_hz=1000` für eine Terz. Gestreuter
Schall und der Nachhall fehlen. Mit `relativ=True` zählt der zuerst eintreffende Direktschall als 0 dB, die übrigen Werte sind der
Unterschied dazu.

`ab_ms`, `bis_ms`, `anzahl` und `quellen` grenzen die nummerierten Wege ein. Dieselben Wege im Raum:
[Reflexionswege in der 3D-Ansicht](ansicht.md#reflexionswege).

## Publikumsflächen vergleichen

```python
flaechen = ["Parkett", "Rang"]        # Namen der Ergebnisse, je Fläche eines, alle gleich gerechnet
projekt.zeichne_flaechen(flaechen, "gang.png")                                  # Frequenzgang
projekt.zeichne_flaechen(flaechen, "t30.png", "nachhallzeit")
projekt.zeichne_flaechen(flaechen, "sti.png", "verteilung", groesse="sti")
*je_flaeche, alle = projekt.flaechenverteilungen(flaechen, "sti")
print(alle.statistik.mittel, alle.statistik.standardabweichung)
```

- **Linien und Band:** Median der Plätze je Terz, dahinter der Bereich von 10 bis 90 % der Plätze. Höchstens acht Flächen je Bild.
- **Verteilung:** Punkt für den Median, Kasten von 25 bis 75 %, Linie von 5 bis 95 % der Fläche, daneben die Zahlen.
- **Alle zusammen** ist nach Quadratmetern gewichtet. Eine Fläche mit feinerem Raster zählt also nicht mehr, nur weil sie mehr
  Plätze hat.

## Varianten vergleichen

Die Zeichenfunktionen nehmen beliebige Kurven, auch aus mehreren Projekten:

```python
from akufora import zeichne_frequenzgang

leer = projekt.ergebnisse["Nachhall"].daten.terzpegel_db()[0]
voll = mit_publikum.ergebnisse["Nachhall"].daten.terzpegel_db()[0]
zeichne_frequenzgang({"Saal leer": leer, "Saal voll": voll}, "vergleich.png", "Reihe 5")
```

Ebenso `zeichne_nachhallzeit`. Statt 28 Terzwerten geht auch ein Paar aus Frequenzen und Werten, wie
es `Impulsantwort.pegel_db(1/24)` liefert.

## Aus Impulsantworten rechnen

`Impulsantwort.terzpegel_db()` liefert Terzpegel, `Impulsantwort.energie_zeit_kurve()` die Eingabe für
`kennwerte` und `sti`. Unter etwa 200 Hz weichen die Werte von denen des Ray Tracings ab, weil dort die
Wellenrechnung gilt und einzelne Raummoden Pegel und Nachhallzeit bestimmen. Längere
Nachhallzeiten als nach Sabine oder Ray Tracing sind dort normal, siehe
[Validierung](validierung.md#warum-der-nachhall-im-bass-länger-ist-als-nach-sabine). In sehr schmalen
Bändern schwankt die Nachhallzeit einer einzelnen Impulsantwort zusätzlich, wie bei einer Messung.
