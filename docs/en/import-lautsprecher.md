# Importing loudspeaker data

[Deutsche Fassung](../import-lautsprecher.md)

Single loudspeakers come from [SOFA](#sofa-aes69) or [CSV](#csv-your-own-measurements-and-data-sheets), whole systems from EASE Focus through
[XLD](#xld-systems-from-ease-focus).

## SOFA (AES69)

```
pip install -e "./python[sofa]"
```

```python
from akufora import lade_sofa, terzpegel

box = lade_sofa("lautsprecher.sofa")
print(box.name, box.lizenz, box.pegel_1m_db)
links = box.quelle((2, 1, 3), azimut_grad=20, elevation_grad=-10)
print(terzpegel([links], [10, 4, 1.2]))
```

The source works in all methods: direct sound, image sources, ray tracing and FDTD.

- It reads free-field measurements with one receiver per direction, as a spectrum (`FreeFieldDirectivityTF`) or impulse response (`GeneralFIR`). A full sphere is required; purely horizontal
  and vertical measurements are not enough. [sofar](https://pypi.org/project/sofar/) (MIT) does the reading.
- **Level:** SOFA does not define what the number 1 means. 1 Pa (94 dB) is assumed; otherwise give `bezugspegel_db`. The level applies to the signal of the measurement, not to 1 W or the
  maximum level.
- **Phase:** It is relative to the axis. Identical loudspeakers therefore add up correctly. For different types, the difference between their phase responses is missing.
- **Resolution:** Third-octave bands from 20 Hz to 10 kHz and 2.5° in angle. Outside the measured range (`bereich_hz`) the edge value applies.
- If the file contains several measurements, for example one per driver of a multi-way system, `messung` has to be given.

### Faulty files

Both files with measured data that we have checked so far had errors. So after importing, look at the level and the [directivity](richtcharakteristik.md).

| File | Error | Remedy |
| --- | --- | --- |
| Genelec 8030B, [Aalto University](https://zenodo.org/records/10255555), CC BY 4.0 | Angles are labelled as metres, azimuth clockwise | Import stops; `positionen=lambda p: p * [-1, 1, 1]` |
| ITA dodecahedron (BRAS), [example of the SOFA convention](https://sofacoustics.org/data/examples/), CC BY-SA 4.0 | Imaginary part missing for tweeter and midrange | Import warns; these two measurements are unusable |

With the correction the Genelec is plausible: left and right the same, almost omnidirectional in the bass, more than 10 dB quieter at the rear from 1 kHz on (`test_gemessener_studiomonitor`). For this
test the file is under `$AKUFORA_DATEN/referenzdaten/aalto_lautsprecher/`.

## CSV: your own measurements and data sheets

For measurements with a turntable or tables from a data sheet. Save as CSV from Excel or LibreOffice, with semicolon or comma as separator.

```
name;Testbox 12"
hersteller;
herkunft;eigene Messung Saal A, 24.12.2026
lizenz;
version;1
abstand_m;2
azimut_positiv;links
azimut;elevation;125;1000;4000;p125;p1000;p4000
0;0;90,1;92,3;91,0;0;0;0
10;0;90,1;92,0;89,5;0;-2;-9
...
0;10;90,1;92,1;90,2;0;-1;-6
```

```python
from akufora import lade_lautsprecher_csv

box = lade_lautsprecher_csv("testbox.csv")
links = box.quelle((2, 1, 3), azimut_grad=20)
```

**Which directions?** One of these two options:

- **Two circles** (usual with a turntable), ideally in steps of 5° or 10°:
  - horizontal: `azimut` 0 to 350, `elevation` 0
  - vertical: `azimut` 0, `elevation` 0 to 350 (90 = up, 180 = rear). Lay the loudspeaker on its side for this.
- **Full sphere:** all directions, `elevation` -90 to 90.

If half of a circle is missing, the other half is mirrored and a warning is given.

**Details and columns**

- `name` and `herkunft` (origin) are mandatory. File name and import date are stored automatically.
- `125`, `1000` …: level in dB, the column name is the nominal frequency of a third-octave band. Missing bands are interpolated, outside them the edge value applies.
- `p125` …: phase in degrees, optional; later arrival is negative. Without phase, all directions have the same one. In the main direction of radiation this is usually uncritical; to the side and rear
  the sum of several loudspeakers is then only approximate.
- `abstand_m`: measuring distance. It is used to convert the level to 1 m.
- `azimut_positiv`: `links` (left, counterclockwise from above, default) or `rechts` (right).
- **Normalised polar diagrams** (0 dB on axis): instead of `abstand_m`, a line with the level at 1 m in the table, for example `pegel_1m;;95;98;101`.

**Accuracy with two circles:** The directions in between are estimated. For the Genelec 8030B, the result up to 60° off axis deviates from the full measurement by less than 1 dB in most bands, but by 3 dB at
2.5 kHz and by 1 to 2 dB below 32 Hz (RMS, `test_zwei_runden_statt_voller_kugel`). This has not been checked for horns and line arrays; the full sphere is safer there.

Tables with manufacturer data belong in `daten/hersteller/` and not in the repository.

### Tables from the EASE GLL Viewer

Akufora does not read GLL files. The GLL Viewer can, however, output level and phase per direction as a table. If a script combines these tables into a CSV file with the following columns, it can be
imported directly, in the user interface and with `lade_lautsprecher_csv`:

```
meridian_deg,parallel_deg,freq_hz,level_db_1m_2v83,phase_deg
0,0,125,95.2,-138.5
```

- **Directions:** full sphere in even steps, ideally 5° (at most 15°). `parallel_deg` is the angle to the axis, `meridian_deg` the angle around the axis with 0° = left and 90° = up. If a direction or
  frequency is missing, the import stops.
- **Level:** converted to 1 m at 2.83 V. Set the operating level with the gain of the source.
- **Frequencies:** third-octave bands up to 10 kHz, everything else is skipped.
- **Details:** The name comes from the file name. Lines such as `name,Testbox` and `hersteller,Beispiel` before the table take precedence.

Clarify first whether the manufacturer and AFMG permit this use. Do not pass the data on.

## Enclosures and 3D models

Dimensions and model of an enclosure are for display only. In the program:
[Enclosure and 3D model](oberflaeche.md#enclosure-and-3d-model-of-a-loudspeaker). In Python:

```python
from akufora.gehaeuse import Gehaeuse

projekt.setze_gehaeuse(box, Gehaeuse((0.28, 0.30, 0.50)))  # depth, width, height in m
```

For many loudspeakers at once, the [bulk import](oberflaeche.md#collecting-loudspeakers-and-materials) reads one JSON file per loudspeaker. Lengths in m, z upwards, the front is −y:

| Field | Content |
| --- | --- |
| `datei` | name of the source file; required. Its name without extension is compared with that of the imported measurement file |
| `hersteller`, `system`, `name` | manufacturer, system and name of the loudspeaker; `name` decides if a source file contains several loudspeakers |
| `masse_mm` | `breite`, `hoehe`, `tiefe` (width, height, depth) in mm; applies if there is no model |
| `bezugspunkt_m` | reference point of the measurement; may be missing |
| `punkte_m` | vertices of the model; may be empty |
| `flaechen`, `kanten` | faces and edges as vertex numbers from 0, at least three per face, two per edge |
| `quellen` | sound sources; parts without sources, such as frames, take second place when assigning |

- **Edges only:** Without faces, Akufora puts a hull around each connected part. Recesses such as horn mouths are then covered, their edges stay visible.
- **Assignment:** Only clear matches are used, the rest is listed at the end. A measurement with “geneigt” (tilted) in its name gets the enclosure without the tilt.
- **Passing on:** Manufacturers' models are stored in the project file. Before passing it on, check whether this is allowed.

## XLD: systems from EASE Focus

XLD transfers the whole system: location, aiming, delay, gain and EQ of each loudspeaker. It contains no measured data, only the name of the model. The data of the loudspeakers therefore comes from a SOFA
or CSV file. In the [desktop user interface](oberflaeche.md#systems-from-ease-focus-xld) a dialog guides you through the import.

```python
from akufora import lade_lautsprecher_csv, lade_sofa, lies_xld

for e in lies_xld("theater.xld"):                       # What is in the file?
    print(e.name, e.modell, e.position_m, e.azimut_grad)

boxen = {"al-4": lade_sofa("topteil.sofa"), "Dual-18": lade_lautsprecher_csv("sub.csv")}
projekt.importiere_xld("theater.xld", boxen, ursprung_m=(0, 0, 0), drehung_grad=0)
projekt.zeichne_ansicht("anlage.png")                   # check position and aiming
```

- `boxen` assigns data to each model name. A source as a template is also possible, for example `Quelle((0, 0, 0))` for an omnidirectional one, or a `LineArray`. `None` leaves the model out.
- **Position in the room:** `ursprung_m` is the point of the file that becomes the origin in the room model. Then `drehung_grad` rotates the system around this point, counterclockwise seen from above.
- **Axes:** In the file, 0° points to −y, 90° to +x. This is stated in the
  [EASE 5 manual](https://www.afmg.eu/sites/default/files/2023-09/EASE_5-SE_UsersGuide.pdf) and matches the [example file from AFMG](https://www.afmg.eu/en/node/1061), an export from EASE Focus 3. An azimuth of
  0° in this program is +x.
- **Level:** XLD gives gain and EQ relative to the **maximum level** of the loudspeaker. The absolute level is only correct if `pegel_1m_db` of the loudspeaker is also the maximum level. Otherwise only the
  differences between loudspeakers of the same model are correct.
- **EQ:** 21 third-octave bands from 100 Hz to 10 kHz. Below that the value at 100 Hz continues; the crossover to the sub belongs in the template (`Quelle` with `Hochpass`). The phase of the EQ is not in the
  file, a minimum-phase filter is assumed.
- **Line arrays** are only one entry in XLD, without number of elements and splay angles. Enter these in a `LineArray` as a template, see [Line arrays](line-arrays.md). The reference point of the array in
  EASE Focus depends on the model and may differ from the front top edge: check it in the 3D view.
- **Rotated loudspeakers:** The sense of rotation around the main axis is not documented. The program warns for loudspeakers with rotation; please check their orientation.
- Existing sources with the same name are overwritten only with `ersetzen=True`.

Tested with the example file from AFMG and files we wrote ourselves. In the example file, delay, EQ and rotation are zero or flat throughout.
