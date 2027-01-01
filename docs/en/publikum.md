# Audience areas and maps

[Deutsche Fassung](../publikum.md)

An audience area is a flat piece of floor, horizontal or rising. The program distributes a grid of listening positions at ear height over it. Maps and statistics are made from these.

```python
from akufora import Publikumsflaeche, flaechenstatistik

projekt.publikum["Parkett"] = Publikumsflaeche([(6, 2, 0), (28, 2, 0), (28, 18, 0), (6, 18, 0)])
projekt.publikum["Tribüne"] = Publikumsflaeche(
    [(28, 2, 0), (36, 2, 3), (36, 18, 3), (28, 18, 0)], raster_m=0.5
)

projekt.berechne("Direktschall", "direktschall", flaeche="Parkett")
projekt.zeichne_karte("Direktschall", "parkett.png")       # overall level dB(A)

# Single third-octave band and target range
projekt.zeichne_karte("Direktschall", "parkett_125.png", band_hz=125)
pegel = projekt.kartenwerte("Direktschall", "pegel", band_hz=125)
print(flaechenstatistik(pegel, ziel=(87, 93)))             # mean, range, share within target

# Clarity C80, mean of the octaves 500 Hz and 1 kHz
projekt.berechne("Nachhall", flaeche="Parkett", radius_m=0.4)
projekt.zeichne_karte("Nachhall", "c80.png", groesse="c80")
```

## Area

- Corner points of the floor in m, in either direction of rotation, also concave (L shape). Up to 60° slope.
- `hoehe_m`: ear height vertically above the floor, preset 1.2 m (seated), standing 1.7 m.
- `raster_m`: largest cell size, preset 1 m. The grid follows the longest edge.
- If the floor is already in the room model: `Publikumsflaeche(raum.flaechen[4].ecken_m)`.
- Several levels (stalls, circle, balcony) are several areas.
- `material`: occupancy of the area. Without it, the material of the room surface below applies.

### Occupancy

```python
from akufora import lade_materialien

materialien = lade_materialien()
parkett = [(6, 2, 0), (28, 2, 0), (28, 18, 0), (6, 18, 0)]
projekt.publikum["Parkett"] = Publikumsflaeche(parkett, material=materialien["ptb-456"].material())
projekt.berechne("Besetzt", flaeche="Parkett")

print(projekt.rechenraum.volumen_m3)                       # the room as it is calculated
print(projekt.ohne_boden())                                # areas with no floor below them
```

`ptb-456` is occupied, `ptb-457` empty rows of chairs. Akufora cuts the outline vertically out of the floor and puts the material
there. `projekt.raum` stays unchanged; calculations use `projekt.rechenraum`, including Sabine and Eyring.

- The floor is searched up to 0.5 m above and below the area. Where areas overlap, the first one applies.
- The material lies flat on the floor. The sides of an audience block, which also absorb sound, are missing. For small,
  free-standing blocks the reverberation therefore comes out slightly too long.
- If the room already has a layer for audience or seating there, leave out `material`.

## Methods

| Method | Result | Note |
| --- | --- | --- |
| `direktschall` (direct sound) | third-octave levels without reflections | Also without a room. Balconies and columns cast no shadow |
| `reflexionen` (reflections) | third-octave levels with early reflections | Takes obstruction into account; `ordnung=0`: direct sound with obstruction only |
| `energie_zeit_kurve` (energy-time curve) | curves for all parameters | The receiver spheres must not touch a wall: `radius_m` smaller than the distance of the positions to the wall |
| `wellen` (waves) | third-octave levels up to 250 Hz with room modes and diffraction | See [Section planes](schnittebene.md#method-wellen) |
| `impulsantwort` (impulse response) | impulse response per position | Needs a lot of memory, only for small areas |

Curves need memory: about 0.7 MB per position for a duration of 3 s. For 500 positions that is about 0.35 GB.

Maps from curves can look grainy because the rays hit at random. Example C80 at 1 kHz in a hall of 9,600 m³: with 20,000 rays a position varies by 1.0 dB at `radius_m=0.4`, by 0.4 dB at `radius_m=0.9` or with 100,000 rays. For accurate maps, let
the area end at least 1 m away from the walls and choose a large radius, otherwise increase `strahlen`.

## Quantities

`groesse` chooses the parameter, `band_hz` a third-octave band or a [range](#frequency-range-and-weighting). Without `band_hz`, the mean of the octaves 500 Hz and 1 kHz applies as in ISO 3382-1. Both also exist in `zeichne_differenz`,
`zeichne_ansicht` and `exportiere_gltf`; `kartenwerte` returns the numbers.

| `groesse` | Meaning | Unit |
| --- | --- | --- |
| `"pegel"` | level of the band or range, without `band_hz` the overall level in dB(A) | dB |
| `"t20"`, `"t30"`, `"edt"` | reverberation time, early decay time | s |
| `"c50"`, `"c80"`, `"d50"` | clarity for speech and music, definition (0 to 1) | dB, dB, – |
| `"ts"` | centre time | ms |
| `"g"` | strength: how much the room amplifies the source | dB |
| `"lf"` | [lateral energy fraction](#lateral-energy-fraction): how spacious the hall sounds, 0 to 1 | – |
| `"sti"` | [speech intelligibility](#speech-intelligibility-with-background-noise), 0 to 1, without `band_hz` | – |
| `"sprachpegel"` | level of the speech at the position in dB(A), without `band_hz` | dB |
| `"echo_sprache"`, `"echo_musik"` | [echo criterion](#finding-echoes) for speech and music, without `band_hz` | – |

All except the level need a result with `energie_zeit_kurve` or `impulsantwort`.

**Strength G** is the level at the position minus the level that the same sound power produces at 10 m in the open air. It does not depend on how loud the loudspeaker is set. It applies to a single source, so first call `projekt.solo("Links")` and
recalculate. For comparison with measurements or guide values, use an omnidirectional source as the standard requires: a loudspeaker aimed at the audience gives higher values there.

### Lateral energy fraction

LF (J<sub>LF</sub> in the standard) is the share of early sound energy that comes from the side. A lot of early lateral sound makes a sound source seem wider and the sound more spacious.

```python
projekt.berechne("Nachhall", flaeche="Parkett", strahlen=50_000, radius_m=0.9, blick_m=(0, 0, 1.5))
projekt.zeichne_karte("Nachhall", "lf.png", groesse="lf")
```

- `blick_m` is the point all listeners look at, usually the middle of the stage. Without it there is no lateral energy fraction. It doubles the memory needed for the calculation.
- Counted according to ISO 3382-1: lateral energy from 5 to 80 ms divided by the total energy up to 80 ms. Without `band_hz`, the mean of the octaves 125 Hz to 1 kHz applies.
- About 0.05 to 0.35 is usual in concert halls. A difference of 0.05 is just audible.
- For comparison with measurements or guide values, switch on only one omnidirectional source on the stage. With a sound system of several loudspeakers, their direct sound also counts as lateral if it arrives more than 5 ms after the first.
- Only for `energie_zeit_kurve`, not for `impulsantwort`. The third-octave values are also in the [CSV table](export-daten.md) `terzwerte`.

### Similarity at both ears (IACC)

IACC tells how alike the sound is at both ears: 1 means identical, 0 entirely different. The smaller, the more spacious it sounds. The values are available at listening positions with the method `impulsantwort`, without further details:

```python
projekt.berechne("Impulsantwort", "impulsantwort", radius_m=0.9)
frueh, spaet = projekt.ergebnisse["Impulsantwort"].iacc_mittel   # per listening position
```

- **Early** (up to 80 ms after the first sound) describes how wide the source sounds, **late** (80 ms to 1 s) how much the reverberation envelops you. Both are the mean of the octaves 500 Hz to 2 kHz; `iacc` contains the octaves from 125 Hz to 4 kHz individually.
- The head faces the centre of the loudspeakers that are switched on. It is a sphere without outer ears, so measurements with a dummy head differ, above all from 2 kHz.
- Direct sound and first reflections come from their direction, the remaining sound evenly from all sides. If the reverberation in the hall comes mainly from one direction, the late value is too small.
- Up to about 250 Hz the calculation makes both ears almost identical, so the value means nothing there.
- Very good concert halls have about 0.3 to 0.4 early, with an omnidirectional source on the stage. With loudspeakers in front the value is higher; this does no harm to speech.

### Frequency range and weighting

```python
projekt.zeichne_karte("Direktschall", "sub.png", band_hz=(40, 100))       # subwoofer, unweighted
projekt.zeichne_karte("Direktschall", "summe.png", bewertung="Z")         # all bands, unweighted
projekt.zeichne_karte("Nachhall", "c80.png", groesse="c80", band_hz=(500, 4000))
```

- `band_hz=(40, 100)` gives the lowest and highest third-octave band, both are included. The range therefore reaches from the lower limit of the 40 Hz band to the upper limit of the 100 Hz band.
- **Level:** sum of the bands. `bewertung="A"` or `"Z"` (unweighted) applies only to the level. By default the overall level is A-weighted, with `band_hz` and for wave calculations unweighted.
- **Other parameters:** mean of the third-octave values. All bands count equally, even if the loudspeaker is quieter in one of them.
- Wave calculations reach only up to their highest frequency. The program rejects a range beyond that.

## Speech intelligibility with background noise

Without further details `"sti"` shows the value without background noise, that is only the influence of reverberation and echoes. Ventilation, audience and speech that is too quiet lower it. The project needs two settings for this:

```python
from akufora import Sprachsituation, nr_kurve

projekt.sprache = Sprachsituation(stoerpegel_db=nr_kurve(35))    # background noise at the position
projekt.stelle_sprachpegel_ein("Nachhall", 70)                   # speech 70 dB(A) on average
projekt.zeichne_karte("Nachhall", "sti.png", groesse="sti", ziel=(0.5, 1.0))
projekt.zeichne_karte("Nachhall", "sprache.png", groesse="sprachpegel")
```

- **Background noise:** 7 octave levels in dB from 125 Hz to 8 kHz, ideally measured in the hall. Without a measurement, `nr_kurve` returns the limit curve that is often stated in the specification for the ventilation. It applies equally to all
  positions.
- **Speech level:** `stelle_sprachpegel_ein` adjusts all loudspeakers together until the speech has this level in the energetic mean of the result or, with `platz="Reihe 5"`, at one listening position. You can set it directly with
  `Sprachsituation(sprachpegel_1m_dba=…)`: level on axis at 1 m in front of the loudest loudspeaker, for a person without a sound system about 60 dB(A) with a normal voice.
- The program includes the speech spectrum of the standard. Gain, EQ and the ratios of the loudspeakers to each other are kept. Level maps and loudspeakers in the project do not change.
- **Only background noise given:** Then the level used for the calculation counts. This is only right if the sources already have the level and spectrum of speech (`sprachpegel_terz_db`).
- With either setting, masking and hearing threshold according to IEC 60268-16 also count. Very loud speech becomes less intelligible as a result.
- A change needs no new calculation. It affects maps, 3D view, CSV overview and [report](report.md); the label states speech level and background noise.

## Finding echoes

A late, loud reflection or a second loudspeaker can become audible as an echo. The echo criterion by Dietsch and Kraak (1986) assesses how strongly the sound still builds up late after the direct sound. It takes into account that reverberation in between
masks an echo.

```python
projekt.berechne("Nachhall", flaeche="Parkett", strahlen=50_000, radius_m=0.9)
projekt.zeichne_karte("Nachhall", "echo.png", groesse="echo_sprache")   # positions with echo hatched

funde = projekt.echos("Nachhall")                                       # strongest first
platz, echo = next(iter(funde.items()))
print(platz, echo.wert, echo.zeit_ms, echo.ort_m)

# Where does it come from?
projekt.punkte_m["Echo"] = echo.ort_m
wege = projekt.reflexionswege("Echo", ab_ms=echo.zeit_ms - 5, bis_ms=echo.zeit_ms + 5)
projekt.zeichne_ansicht("echoweg.png", wege=wege, plaetze=["Echo"])
```

| | Speech | Music |
| --- | --- | --- |
| Echo audible above | 1.0 | 1.8 |
| Evaluated | 700 Hz to 1.4 kHz | 700 Hz to 2.8 kHz |

- The limits are mean values from listening tests, not a sharp transition. For values just below, it is worth listening. The limit for music applies to fast, sensitive pieces; slow, sustained music tolerates more.
- **Enough rays:** With too few rays, gaps in the reverberation simulate echoes. The program then warns and states the number needed.
- **Accuracy:** Single positions vary by about 0.2, occasionally 0.3. Between 0.8 and 1.2 (speech) the result is therefore open. See [Validation](../validierung.md#echo-kriterium) (German).
- All active loudspeakers are included. An echo caused by a wrongly set delay loudspeaker is therefore found; `reflexionswege` then shows it as direct sound.
- `reflexionswege` knows only specular reflections up to the chosen `ordnung`. If the list stays empty, the echo came over more surfaces or scattered.
- Flutter echoes between parallel walls are found by a separate function, see below.

## Finding flutter echoes

Between two smooth, hard and parallel surfaces, sound bounces back and forth. If this decays more slowly than the rest of the reverberation, you hear a flutter or buzz after a clap.

```python
for f in projekt.flatterechos():                # strongest first, without a previous calculation
    print(f.namen, f.abstand_m, f.periode_ms, f.nachhallzeit_s, f.hervortreten_db)
```

`hervortreten_db` says how far the individual impulses rise at most above the rest of the reverberation, in the least favourable third-octave band around 500 Hz, 1, 2 or 4 kHz. They are reported from 0 dB. `ab_db=-3` adds borderline cases. `mitte_m`
gives a place in the hall where clapping is worthwhile. `flatterechos=True` adds the list to the [report](report.md).

- **Duration:** a few seconds per suspicious pair, up to a minute in total in a large hall.
- **Remedy:** Make at least one of the two surfaces strongly absorbing or strongly scattering, or tilt it (from 5° the program no longer reports them). Then search again.
- **State the scattering coefficient:** Without it, walls count as perfectly smooth and the program reports too much. Walls with doors, niches or radiators scatter.
- **No standard:** There is no standardised limit. The 0 dB are fitted to a single listening test in a small room. This has not been tested in a large hall; there, clapping on site is what counts. See
  [Validation](../validierung.md#flatterechos) (German).
- **Accuracy:** Near 0 dB the value varies by 0.1 to 0.2 dB because of the randomness in ray tracing, for very pronounced flutter echoes by about 2 dB.
- **Worst case:** The calculation is for a short sound in the middle between the surfaces. Anyone sitting to the side or further away hears less. Speech flutters less clearly than clapping.
- **Not covered:** curved surfaces (barrel vaults, domes), even if they are composed of flat pieces, and circulating paths over more than two surfaces.
- The room model must be closed.

## Arrival time and delay

```python
projekt.zeichne_ankunftszeit("ankunft.png", "Parkett")                  # first arrival after the signal
projekt.zeichne_ankunftszeit("delay.png", "Parkett", quellen="Delay", bezug=["Links", "Rechts"])
print(projekt.ankunftszeiten_ms("Delay", ["Links", "Rechts"]))          # at the listening positions
```

With `bezug` (reference) the map shows how much later the delay loudspeaker arrives than the earliest of the main loudspeakers. Negative values mean: the delay loudspeaker arrives first, and the sound seems to come from it. The line at 0 ms separates
the two zones.

Example: If the position shows −30 ms and the delay loudspeaker should arrive 10 ms after the main system, its delay has to be increased by 40 ms (`verzoegerung_s`).

Akufora can also calculate this itself, as well as an aiming for even direct sound. Neither changes the project:

```python
v = projekt.schlage_delays_vor(["Links", "Rechts"], ["Delay"], nach_ms=10)["Delay"]
print(v.delay_s, v.plaetze, v.von_s, v.bis_s)
a = projekt.schlage_ausrichtung_vor(["Links", "Rechts"])
print(a.vorher, a.nachher)
projekt.quellen.update(a.quellen)                                       # apply
```

- The map is calculated at once, without `berechne`, and takes the delay set into account.
- Grey positions have no direct sound, for example behind a column.
- The level does not count. Where the delay loudspeaker can hardly be heard, for example behind it, the values have no meaning.
- The delay of filters and crossovers is missing. When aligning subwoofers it can amount to several milliseconds.

## Map

Top view with room edges and loudspeakers, as PNG, SVG or PDF depending on the file extension. Needs matplotlib: `pip install "akufora[karte]"`.

- The width of the colour steps adapts [automatically](oberflaeche.md#automatic-colour-steps) to the values; `stufe` fixes it, `automatisch=False` gives the usual width of 3 dB. The scale reaches from the largest value down by at most 20 steps
  (`stufenzahl`, up to 40), anything smaller gets the lowest colour (arrow on the legend). `stufenlos=True` draws smooth transitions.
- `grenzen=[78, 81, 84, 87, 90]`: fixed scale so that several maps can be compared.
- `isolinien=True` draws lines at up to 8 round step limits, `isolinien=[85, 88]` at your own values.
- `ziel=(84, 90)` hatches all positions outside the target range and states the share within the target. One-sided: `ziel=(0.5, float("inf"))`, for example for STI from 0.5.
- `toleranzband=Toleranzband(92, unter=3, ueber=1)` colours all positions from 89 to 93 dB uniformly, see below.
- `histogramm=True` shows next to the legend how much of the area falls into each colour step, with the standard deviation below. What lies above or below the scale is shown at the arrow. As numbers: `haeufigkeit(pegel, [81, 84, 87, 90])`.
- **Several areas in one map:** `projekt.zeichne_karte(["Parkett", "Rang"], "alle.png")` with the names of the results, all calculated the same way.
  The colour scale applies to all, mean and shares count by square metres. Where areas lie above each other, the upper one is visible.
- **Numbers:** Loudspeakers appear as numbers in the map, with the names in the legend below. `namen=False` leaves out the legend,
  `marken=1.5` enlarges the numbers, for example for small images. `projekt.lautsprechernummern()` returns the numbers.
- Grey positions with crosses have no value, for example because T30 cannot be evaluated.
- The program does not draw a map for out-of-date results, recalculate first.
- Without a project: `zeichne_karte(flaeche, werte, pfad, titel)`.

### Tolerance band

```python
from akufora import Toleranzband

band = Toleranzband(92, unter=3, ueber=1)      # 89 to 93 dB, green
projekt.zeichne_karte("Direktschall", "karte.png", toleranzband=band)

# Too quiet and too loud in their own colours instead of the colour scale
band = Toleranzband(92, 3, 1, farbe="#0aac23", farbe_unter="#257de0", farbe_ueber="#dc3c3d")
```

- By default ±2 applies, in the unit of the map. This works for every parameter, for example `Toleranzband(0.6, 0.05, 0.4)` for the STI.
- `Toleranzband(unter=3, ueber=3, bezug="mittel")` follows the mean of each map, `bezug="median"` the median, weighted by square metres
  and rounded to 0.1 dB (0.01 without dB). Variants shown side by side share one target.
- The limits belong to the band. They are stated below the map and marked on the colour bar; the share of positions within the band is below the title.
- As a number: `flaechenstatistik(pegel, ziel=band.grenzen).anteil_im_ziel`.
- Red and green are hard to tell apart with red-green colour blindness; in that case use blue, white and orange (`"#f47230"`), for example.
- In `turbo`, `jet` and `viridis` green already occurs in the scale. Choose another `farbe` there, for example `"#ffffff"`.

### Comparing variants

`variante` creates an independent copy of the project without results. After the calculation, a difference map shows what changes:

```python
vorhang = projekt.variante("Mit Vorhang", raum=raum_mit_vorhang)
for p in (projekt, vorhang):
    p.berechne("Nachhall", flaeche="Parkett", radius_m=0.9)
vorhang.zeichne_differenz(
    "Nachhall", projekt, "vorhang.png", "c80", "C80: Wirkung des Vorhangs"
)
```

- The calculation is this project minus the other. Red means more, blue less, grey at most half a step of difference. If no quantity is given, the overall level in dB(A) applies.
- The scale is symmetrical with at most four steps on each side (`stufe`, preset 1 dB). Larger differences get the outermost colour.
- Both results must have the same name, be up to date and have the same positions. Calculate with the same number of rays and the same seed.

`zeichne_vergleich` puts two or more variants side by side, with a common colour scale and the same size scale. Below is a table with the means of level, T30, EDT, C80, D50 and STI:

```python
projekt.zeichne_vergleich("Nachhall", [vorhang, delay], "vergleich.png", groesse="sti")
projekt.exportiere_vergleich("Nachhall", [vorhang, delay], "vergleich.csv")
werte = projekt.vergleichswerte("Nachhall", vorhang)   # {"Leer": {"Pegel": ..., "T30": ...}, ...}
```

- Differences (in brackets and in the last column of the CSV file) are relative to the project that draws the comparison. Without reverberation (`direktschall`, `reflexionen`, `wellen`) only the level is shown.
- Unlike the difference map, positions, grid and room may differ. But the results must have the same name, be up to date and have been calculated with the same method for the same area or plane. With other settings that differ, such as fewer rays, a
  warning appears.
- Means count only positions with a valid value. A dash in the table means that no position can be evaluated. For T30 the calculated duration is usually too short; increase `dauer_s`.
- `spalten` sets how many maps are side by side (preset 2), `tabelle=False` leaves out the table. `band_hz`, `ziel`, `stufe`, `grenzen`, `isolinien` and `toleranzband` work as in `zeichne_karte` and apply to all maps.

### Muting and soloing loudspeakers

```python
projekt.solo("Sub")              # only the sub
projekt.schalte_stumm("Links")   # switched off as well
projekt.schalte_stumm()          # all on again
```

Muted sources are missing in calculation and map but stay in the project. Results apply to the state in which they were calculated: after switching they are out of date, after switching back they are up to date again without a new calculation.

### Storing colours in the project

```python
from akufora import Darstellung, Toleranzband

projekt.darstellung["pegel"] = Darstellung(stufe=2, von=84, bis=100)
projekt.darstellung["sti"] = Darstellung(toleranzband=Toleranzband(0.6, 0.05, 0.4))
projekt.darstellung["c80"] = Darstellung(isolinien=(0, 3), ziel_von=0, histogramm=True)
```

Without `stufe` and fixed limits, the step width adapts [automatically](oberflaeche.md#automatic-colour-steps) to the values. `Darstellung(stufe=3)` switches this off for one quantity, `Darstellung(stufenzahl=40)` allows more steps than 20,
`automatisch=False` when drawing switches it off for one map.

The settings apply to all maps of this quantity, also in the 3D view, in the report and in the [desktop user interface](oberflaeche.md#colours-lines-and-target), and are stored in the project file. `variante` takes them over. `differenzstufe` sets the step of
the difference maps, `farbskala` a scale for this quantity only. Settings given when drawing take precedence: `stufe` or `grenzen` there also replace the fixed limits.

`isolinien` (`True` or values), `ziel_von` and `ziel_bis` (also just one of them) and `histogramm` work in 2D maps, report and user interface, not in difference maps, 3D view and glTF. `zeichne_vergleich` takes contour lines and target range from the first
project.

### Colour scales

| Name | Property |
| --- | --- |
| `blau` (blue), `viridis`, `cividis` | also readable with colour vision deficiency and in greyscale |
| `turbo` (default), `jet` | rainbow, separate fine level differences well; hardly readable with colour vision deficiency and in greyscale |

```python
from akufora import Benutzerdatenbank, Farbskala

projekt.zeichne_karte("Direktschall", "karte.png", farbskala="turbo")

db = Benutzerdatenbank()
db.standardfarbskala = "turbo"                 # applies to all new projects

# Colours at fixed values, smooth in between
spl = Farbskala("SPL", ["#0e3d7e", "#0aac23", "#dc3c3d"], [80, 95, 105])
# Fixed steps: one value more than colours
sti = Farbskala("STI", ["#dc3c3d", "#fbb315", "#0aac23"], [0, 0.45, 0.6, 1], stufig=True)
db.speichere_farbskala(spl)
projekt.zeichne_karte("Direktschall", "karte.png", farbskala="SPL")
```

- A scale of your own with values sets the range and steps of the map itself. Without values its colours are distributed evenly over the range, as with the predefined ones.
- You can also create your own scales in the [user interface](oberflaeche.md#your-own-colour-scales). They are stored in the [user database](benutzerdatenbank.md). If a project uses one of them, a copy goes into the project file. Reports thus look the same on every
  computer.
- The first map sets the default scale of the project (`projekt.farbskala`). Anyone who opens the project with other settings still sees the same colours.

Mean and standard deviation apply to the dB values themselves, not to the sound energy.
