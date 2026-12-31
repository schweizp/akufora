# 3D view

[Deutsche Fassung](../ansicht.md)

The room model as an image, with coloured audience areas and loudspeakers. Output as PNG, SVG or PDF (by file extension). Needs matplotlib:
`pip install "akufora[karte]"`.

```python
for name in ("Parkett", "Rang"):
    projekt.berechne(name, "reflexionen", flaeche=name, ordnung=0)   # direct sound with obstruction

projekt.zeichne_ansicht("saal.png", ["Parkett", "Rang"])
projekt.zeichne_ansicht("anlage.png", ziellinien=True, plaetze=True)   # without a map
projekt.zeichne_ansicht("reihe12.png", ["Parkett", "Rang"], von_platz="Reihe 12")
```

- **Maps:** All results named share one colour scale. Without further details the overall level appears, with `groesse="c80"` a
  [different parameter](publikum.md#quantities). [Section planes](schnittebene.md) are possible too. Audience areas without a result appear as
  outlines.
- **Colours:** `stufe`, `grenzen`, `farbskala`, `stufenlos`, `einheit` and `toleranzband` as for [maps](publikum.md#map). Contour lines, hatching
  and statistics exist only in the 2D map.
- **Position of the colours:** They lie on the floor of the area, the values apply at ear height above it.
- **Loudspeakers:** Boxes with a light front, arrow in the direction of radiation. They are always visible, even behind fixtures, and in large rooms
  drawn larger than life. Muted ones are missing.
- **`ziellinien=True`** extends the axis of each loudspeaker to the first room surface; the cross is the target point.
- **`plaetze=True`** draws the listening positions, `plaetze=["Reihe 12"]` only those named.
- **Numbers:** Loudspeakers appear as numbers and listening positions as letters, with the names in the legend below, see
  [Numbers in the picture](oberflaeche.md#numbers-in-the-picture). With `wege` the names are in the image, because then the paths are numbered.

- **`ballon_hz=4000`** shows the directivity of the loudspeakers in this third-octave band instead of the boxes, see
  [Directivity](richtcharakteristik.md#in-the-room).

## Viewing direction

| Value | View |
| --- | --- |
| `ansicht="schraeg"` (default) | obliquely from above |
| `ansicht="oben"` | floor plan, x to the right, y upwards |
| `ansicht="vorne"` | against the x direction |
| `ansicht="seite"` | in the y direction |
| `ansicht=(120, 25)` | your own angles in degrees: direction from the room to the camera in the floor plan, counterclockwise from the x axis, and elevation |
| `von_platz="Reihe 12"` | from the listening position to the centre of the loudspeakers, with perspective |

For the view from a position, `blickziel_m=(0, 9, 2)` changes the target and `oeffnung_grad` the field of view (preset 80°). All other views have no
perspective, so lengths remain comparable.

## Reflection paths

Shows over which surfaces the sound reaches a listening position, for example to trace an [echo](publikum.md#finding-echoes):

```python
suche = dict(quellen="Links", ab_ms=30, anzahl=3)   # the three strongest reflections from 30 ms
projekt.zeichne_reflektogramm("Reihe 12", "r.png", **suche)
wege = projekt.reflexionswege("Reihe 12", **suche)
projekt.zeichne_ansicht("wege.png", wege=wege, plaetze=["Reihe 12"])
```

With the same settings, a number in the [reflectogram](diagramme.md#reflectogram) and in the 3D view belongs to the same path. On the right, surfaces, time
after the first arrival and level are listed per number. Colours as in the reflectogram: direct sound black, 1st order blue, 2nd order orange.

| Setting | Effect |
| --- | --- |
| `ordnung=2` | at most this many reflections in succession |
| `quellen="Links"` | only these loudspeakers, otherwise all active ones |
| `ab_ms`, `bis_ms` | time range after the first arrival; `ab_ms` applies only to the numbers of the reflections |
| `bereich_db=50` | leaves out paths far below the loudest one |
| `leiser_db=10` | exact limit: only paths down to 10 dB below the loudest one |
| `anzahl=4` | this many reflections get a number |
| `band_hz=1000` | level of this third-octave band instead of A-weighted, `(40, 100)` for a [range](publikum.md#frequency-range-and-weighting) |

Only numbered paths are drawn. The lines are also visible behind fixtures; the number is at each reflection point, for direct sound halfway along. Paths that
arrive at the same time with the same level, for example with symmetrically placed loudspeakers, share a number.

## Looking inside

Room surfaces show only their inner side. Seen from outside, the ceiling and front walls therefore disappear and thin lines indicate them. Ceiling panels, beams
and balconies have their own upper sides and hide what is below them. `ohne=["Deckensegel", "mat_ceiling"]` hides surfaces by their name or their material. This has
no influence on the calculation.

Calculation time: about 3 s for simple rooms, 8 to 15 s for a lecture hall with 1,700 surfaces.

For rotating and zooming: [export a 3D model](export-gltf.md).

Without a project: `zeichne_ansicht(raum, pfad, titel, [(flaeche, werte)], quellen)`.
