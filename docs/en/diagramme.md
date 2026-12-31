# Diagrams per listening position

[Deutsche Fassung](../diagramme.md)

Frequency response, reverberation time, impulse response, energy-time curve and reflectogram of single positions, as PNG, SVG or PDF (by file extension). Needs
matplotlib: `pip install "akufora[karte]"`.

```python
projekt.punkte_m["Reihe 5"] = (8, 6, 1.2)
projekt.punkte_m["Reihe 12"] = (15, 6, 1.2)
projekt.berechne("Nachhall")                      # energy-time curves
projekt.berechne("Breitband", "impulsantwort")

projekt.zeichne_diagramm("Nachhall", "pegel.png")                               # all listening positions
projekt.zeichne_diagramm("Breitband", "fein.png", plaetze="Reihe 5")            # 1/12 octave
projekt.zeichne_diagramm("Nachhall", "t.png", "nachhallzeit", plaetze="Reihe 5")
projekt.zeichne_diagramm("Nachhall", "e.png", "energie_zeit_kurve", plaetze="Reihe 5", band_hz=500)
projekt.zeichne_diagramm("Breitband", "h.png", "impulsantwort", plaetze="Reihe 5", bis_ms=100)
projekt.zeichne_reflektogramm("Reihe 5", "r.png")
```

| Diagram | Calculation method | Positions per image | What for |
| --- | --- | --- | --- |
| `frequenzgang` (frequency response) | all | 1 to 8 | differences in sound between positions, comb filters |
| `nachhallzeit` (reverberation time) | `energie_zeit_kurve`, `impulsantwort` | 1 (T30, T20, EDT) or up to 8 (T30) | reverberance per band |
| `energie_zeit_kurve` (energy-time curve) | `energie_zeit_kurve`, `impulsantwort` | 1 | course of the decay; recognise a bend or echo |
| `impulsantwort` (impulse response) | `impulsantwort` | 1 | time structure of the first reflections |
| Reflectogram | none, calculated at once | 1 | Which surface returns which loudspeaker when and how loud? |

- **Resolution:** `aufloesung="terz"` (third-octave, default) or `"oktave"`, for frequency response and reverberation time. The frequency response from an impulse response
  has a fine resolution unless you specify otherwise. Only there can comb filters and single room modes be seen; a third-octave level averages them away.
- **Times** count from the first arrival at the position. Its travel time is below the title. If an obstacle blocks the direct sound, decay curve and parameters count from
  the sound diffracted around the edge. In the reflectogram it is called “Beugung an Kante” (diffraction at edge); for obstructed reflections the surfaces follow, for
  example “Beugung an Kante + Decke”.
- **Grid positions:** For results on an [audience area](publikum.md) or [section plane](schnittebene.md), the positions are numbers from 0, for example `plaetze=[0, 12]`.
  Their locations are in the same order in `punkte_m` of the area.
- **Missing values:** Bands without an evaluable reverberation time stay empty, as do bands above the cut-off frequency for the method `wellen`.
- **Out-of-date results** are rejected by the program, as for maps.

## Reflectogram

Each line is a sound path from an active loudspeaker to the position, direct or over up to two surfaces (`ordnung=3` for three). Up to four loudspeakers and the four
strongest reflections are numbered and listed on the right with surface, loudspeaker, time and level. The order in “Wand 1 + Boden” (wall 1 + floor) is the path starting
from the loudspeaker. The names come from the room model; meaningful surface names are worthwhile.

The levels apply to each path individually, A-weighted or with `band_hz=1000` for one third-octave band. Scattered sound and reverberation are missing. With `relativ=True` the direct sound that
arrives first counts as 0 dB, and the other values are the difference to it.

`ab_ms`, `bis_ms`, `anzahl` and `quellen` narrow down the numbered paths. The same paths in the room: [reflection paths in the 3D view](ansicht.md#reflection-paths).

## Comparing audience areas

```python
flaechen = ["Parkett", "Rang"]        # names of the results, one per area, all calculated the same way
projekt.zeichne_flaechen(flaechen, "gang.png")                                  # frequency response
projekt.zeichne_flaechen(flaechen, "t30.png", "nachhallzeit")
projekt.zeichne_flaechen(flaechen, "sti.png", "verteilung", groesse="sti")
*je_flaeche, alle = projekt.flaechenverteilungen(flaechen, "sti")
print(alle.statistik.mittel, alle.statistik.standardabweichung)
```

- **Lines and band:** Median of the positions per third-octave band, behind it the range from 10 to 90 % of the positions. At most eight areas per image.
- **Distribution:** Dot for the median, box from 25 to 75 %, line from 5 to 95 % of the area, with the numbers next to it.
- **All together** is weighted by square metres. An area with a finer grid therefore does not count more just because it has more
  positions.

## Comparing variants

The drawing functions accept any curves, also from several projects:

```python
from akufora import zeichne_frequenzgang

leer = projekt.ergebnisse["Nachhall"].daten.terzpegel_db()[0]
voll = mit_publikum.ergebnisse["Nachhall"].daten.terzpegel_db()[0]
zeichne_frequenzgang({"Saal leer": leer, "Saal voll": voll}, "vergleich.png", "Reihe 5")
```

`zeichne_nachhallzeit` works in the same way. Instead of 28 third-octave values you can also give a pair of frequencies and values, as returned by
`Impulsantwort.pegel_db(1/24)`.

## Calculating from impulse responses

`Impulsantwort.terzpegel_db()` returns third-octave levels, `Impulsantwort.energie_zeit_kurve()` the input for `kennwerte` and `sti`. Below about 200 Hz the values differ from
those of ray tracing because the wave calculation applies there and single room modes determine level and reverberation time. Longer reverberation times than those from Sabine or
ray tracing are normal there, see [Validation](../validierung.md#warum-der-nachhall-im-bass-länger-ist-als-nach-sabine) (German). In very narrow bands the reverberation time of a
single impulse response also fluctuates, as in a measurement.
