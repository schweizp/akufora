# Section planes

[Deutsche Fassung](../schnittebene.md)

A section plane shows the sound pressure level in a horizontal or vertical plane through the whole room. In the bass range it makes room modes and cancellations between subwoofers visible.

```python
from akufora import Schnittebene

projekt.schnitte["Ohrhöhe"] = Schnittebene(1.2)                                # horizontal, z = 1.2 m
projekt.schnitte["Mitte"] = Schnittebene(von_m=(0, 6), bis_m=(20, 6))          # vertical, lengthwise
projekt.schnitte["Schräg"] = Schnittebene(von_m=(2, 2.5), bis_m=(18, 11))      # vertical, oblique

bass = projekt.berechne("Bass", "wellen", schnitt="Mitte", frequenz_hz=[42.9, 63])
projekt.zeichne_karte("Bass", "bass.png")                                      # sum 20 to 250 Hz

# Single third-octave band (number 5 = 63 Hz) and sine tone
projekt.zeichne_karte("Bass", "terz.png", bass.daten.terzpegel_db()[:, 5], "Mitte: Terz 63 Hz")
projekt.zeichne_karte("Bass", "ton.png", bass.daten.einzelpegel_db[:, 1], "Mitte: Sinuston 63 Hz",
                      farbskala="turbo", stufenlos=True)
```

## Plane

- `von_m` and `bis_m` are two points in the floor plan. The plane runs through both and always reaches from wall to wall.
- `raster_m`: largest cell size, preset 0.25 m. This is enough up to 250 Hz.
- `abstand_m`: how far the positions stay away from all room surfaces, preset 0. `"energie_zeit_kurve"` and `"impulsantwort"` need a `radius_m` smaller than this distance; in the window 0.2 m is preset.
- Moving it means recalculating: with a new plane the old result is out of date.
- All methods are possible, for example `"direktschall"` to see the coverage in the longitudinal section.

## Method `wellen`

Wave-based calculation (FDTD) up to 250 Hz, also for audience areas and single listening positions. The room must be closed.

- **Third-octave band or single frequency:** A third-octave band averages over several modes and looks smoother. Only a sine tone (`frequenz_hz`, at most 280 Hz) shows single modes and cancellations. It has the level that the source has in its
  third-octave band.
- **Duration:** All loudspeakers are calculated together, their number hardly matters. Only for signals that become too long for this does each get its own calculation
  ([details](../validierung.md#mehrere-lautsprecher-in-einem-lauf), German). In a hall of 11,500 m³ a calculation takes about 1 to 2 minutes per second of sound on an i5-13500, see
  [calculation time](../validierung.md#rechenzeit-und-speicherbedarf-der-fdtd) (German). The size of the plane hardly matters.
- `f_max_hz=125` calculates much faster and is enough for most subwoofers. Example with 1,440 m³ and 1 s of sound: 2 s instead of 9 s.
- `dauer_s`: by default the Sabine reverberation time, at most 5 s. A shorter calculation widens narrow resonances.
- Points that do not lie in a free grid cell (very close to oblique walls) remain without a value.

## Map

Everything from [Audience areas and maps](publikum.md#map) applies, including contour lines, tolerance band and difference maps between variants. Differences:

- By default the map for the method `wellen` shows the unweighted overall level.
- The colour scale ends at the 98 % value at the top. Otherwise the high levels close to the loudspeakers would make the rest a single colour.
- Sources more than 0.5 m beside the plane are light circles, sources in the plane black dots.
- Vertical planes along x or y are labelled with the room coordinate, oblique ones with the distance from `von_m`.

## Animation of wave propagation

```python
from akufora.wellenfilm import speichere_gif

film = projekt.berechne_wellenfilm("Mitte", dauer_s=0.15, f_max_hz=250)
speichere_gif(film, "ausbreitung.gif", tempo=40)      # 40 times slower
```

All active sources emit a short pulse at the same time. `film.druck_pa` contains the sound pressure in Pa per frame and grid point, `film.zeit_s` the time after the pulse. What the film shows and what it does not is in the
[guide to the window](oberflaeche.md#wave-propagation-as-an-animation).
