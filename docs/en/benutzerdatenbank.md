# User database

[Deutsche Fassung](../benutzerdatenbank.md)

Materials and loudspeakers you have imported stay stored here, separate from the program and the supplied database. This way they are not lost in an update and are not
distributed with the software.

```python
from akufora import Benutzerdatenbank

db = Benutzerdatenbank()
db.importiere_materialien("vorhaenge.csv")
kennung = db.importiere_lautsprecher("testbox.csv")  # or .sofa

print(db.lautsprecher())                       # identifier, name, manufacturer, origin
box = db.lade_lautsprecher(kennung)
materialien = db.alle_materialien()            # supplied and your own
```

**Everything at once** from ZIP files, folders or single files, in the program through the menu
[*Database*](oberflaeche.md#collecting-loudspeakers-and-materials):

```python
from akufora.sammelimport import importiere_sammlung

ergebnis = importiere_sammlung("lautsprecher.zip")  # or a folder or a list
print(ergebnis.lautsprecher, ergebnis.vorhanden, ergebnis.fehler)
```

- The identifier of a loudspeaker is formed from manufacturer and name; you can also give your own.
- What already exists is overwritten only with `ersetzen=True`. A material of your own with the identifier of a supplied one then takes precedence.
- Deleting: `entferne_material(kennung)`, `entferne_lautsprecher(kennung)`.
- SOFA files often lack name and manufacturer. In that case give them when importing:
  `db.importiere_lautsprecher("box.sofa", name="8030B", hersteller="Genelec")`.
- SOFA files with peculiarities: add further arguments of `lade_sofa`, for example `db.importiere_lautsprecher("box.sofa", messung=1)`.

## Storage location

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\akufora` |
| macOS | `~/Library/Application Support/akufora` |
| Linux | `$XDG_DATA_HOME/akufora`, otherwise `~/.local/share/akufora` |

The environment variable `AKUFORA_BENUTZERDATEN` sets a different location, for example another drive. To back up or move the database, copy the whole folder. Do not
import from two programs at the same time.

## File formats

- `materialien.json`: like the [supplied material database](materialien.md).
- `lautsprecher/<kennung>.h5`: HDF5, one loudspeaker per file, about 2 MB.
- `lautsprecher/verzeichnis.json`: names and origin for fast lists, recreated when needed.
- `gehaeuse/<kennung>.h5`: HDF5 with dimensions, reference point and optionally a 3D model, see [enclosures](import-lautsprecher.md#enclosures-and-3d-models). Kept when the
  loudspeaker is deleted.
- `farbskalen.json`: your own [colour scales](publikum.md) for maps.
- `einstellungen.json`: name of the default colour scale.

| Content of the HDF5 file | Meaning |
| --- | --- |
| Attributes `format`, `formatversion` | `akufora-lautsprecher`, 1 |
| Attributes `name`, `lizenz`, `herkunft`, `hersteller`, `originaldatei`, `version`, `importdatum` | name, licence, origin, manufacturer, original file, version, import date |
| Attribute `bereich_hz` | measured range |
| `frequenz_hz` (28) | nominal frequencies of the third-octave bands |
| `pegel_1m_db` (28) | level on axis at 1 m, in dB re 20 µPa |
| `betrag` (73 × 144 × 28) | sound pressure relative to the axis; elevation −90° to 90°, azimuth 0° to 357.5° counterclockwise, in steps of 2.5° |
| `phase_rad` (73 × 144 × 28) | phase relative to the axis |

The converted grid is stored, not the original file. So keep the original.
