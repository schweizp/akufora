# Project file

[Deutsche Fassung](../projektdatei.md)

A project file (`.akufora`, before the program was renamed `.raumakustik`; both can be opened) contains everything that belongs to a calculation: room, materials, loudspeakers, listening positions, audience areas, section planes,
state of the air and results. It contains a copy of the material and loudspeaker data used. The project can therefore be opened and recalculated on any computer, even without the user database and after changes to it.

```python
from akufora import Benutzerdatenbank, Projekt, kennwerte, lade_obj, lade_projekt

db = Benutzerdatenbank()
box = db.lade_lautsprecher("acme-x12")

projekt = Projekt("Stadthalle", raum=raum)     # room from quader, extrusion, lade_obj or lade_skp
projekt.quellen["Links"] = box.quelle((1, 3, 5), azimut_grad=10)
projekt.quellen["Rechts"] = box.quelle((1, 9, 5), azimut_grad=-10)
projekt.punkte_m["Reihe 5"] = (8, 6, 1.2)

ergebnis = projekt.berechne("Nachhall", strahlen=20_000)
print(kennwerte(ergebnis.daten).t30_s)
projekt.speichere("stadthalle.akufora")

projekt = lade_projekt("stadthalle.akufora")
projekt.ist_aktuell("Nachhall")                # False as soon as an input has changed
```

- Methods: `berechne(name, "direktschall")`, `"reflexionen"` (third-octave levels), `"wellen"` (bass range), `"energie_zeit_kurve"` (default) and `"impulsantwort"`. With `flaeche="Parkett"` the calculation applies to the positions
  of an [audience area](publikum.md), with `schnitt="Mitte"` to a [section plane](schnittebene.md).
- For each result, all parameters including seed, date and program version are stored. To recalculate: `projekt.berechne("neu", ergebnis.verfahren, **ergebnis.angaben)`.
- Renaming sources, listening positions or areas also makes a result out of date; the name and description of the project do not. Neither does a different grid: the result stays valid at its positions, found in `projekt.ergebnisort(ergebnis).punkte_m`.
- Sources need measured data (`Lautsprecher.quelle`), `kugel` (omnidirectional) or `niere` (cardioid). Directivities you write yourself cannot be saved.

## Variants

`projekt.variante("Mit Vorhang", raum=anderer_raum)` creates an independent copy without results. With `projekt.varianten.append(kopie)` it becomes part of the project and is in the same file after saving. The names must differ.
To compare: `kopie.zeichne_differenz(...)` and `projekt.zeichne_vergleich(...)`, see [Audience areas and maps](publikum.md), or in the [desktop user interface](oberflaeche.md).

## Passing it on

`projekt.exportiere(pfad)` writes the same file as `speichere` and warns if it contains data from manufacturers or other imported data. `projekt.importierte_daten()` lists them. With `mit_ergebnissen=False` the results are left out, and the file is usually only a few MB. After loading, `projekt.offen` holds the settings of these calculations; `projekt.noch_zu_rechnen()` returns their names, and `projekt.berechne(name, **projekt.rechenangaben(name))` runs one of them again. With `mit_rohdaten=False`, audience areas and section planes keep only levels and parameters, and the file becomes many times smaller. `ergebnis.mit_rohdaten` is then `False`; impulse response and energy-time curve of single grid positions need a new calculation. With `mit_webansicht=True`, the hall and maps are added as 3D models for the web platform. In the window, *File → Copy to pass on* does the same.
Whether they may be passed on must be clarified first. Project files do not belong in the repository (`.gitignore`).

## File format

ZIP archive, format `akufora-projekt`, version 1; with groups version 2; with variants version 3; with contour lines, target range or histogram in `darstellung` version 4; with its own `stufenzahl` there version 5; with `abstand_m` for a
section plane version 6, with `material` for an audience area version 7, with `bezug` in a `toleranzband` version 8. The program rejects newer versions.

| File in the archive | Content |
| --- | --- |
| `projekt.json` | the entire structure, see below |
| `lautsprecher/<n>.h5` | one per loudspeaker, format as in the [user database](benutzerdatenbank.md) |
| `gehaeuse/<n>.h5` | dimensions and 3D model per loudspeaker type, format as in the user database; missing without details |
| `ergebnisse.h5` | one group per result with its number, plus `auswertung <number>` with the finished quantities per position (from 0.1.2 for reverberation and impulse response; older versions skip them); missing without results. From 0.2.1 impulse responses and energy-time curves are rounded to 10 mantissa bits (relative error up to 0.05 %), the number type stays float32 |
| `varianten/<n>.akufora` | a complete project file per variant, counted from 0; missing without variants |
| `web/ansicht.json` | 3D view for the web platform: `format` (`akufora-ansicht`), `version` (1) and `staende` with `name`, `saal` and `karten` (`titel`, `text`, `modell`, `legende`); usually missing, Akufora ignores it when loading |
| `web/*.glb`, `web/*.png` | models of the hall and maps in m, y pointing up, and their legends |
| `web/report_*.pdf` | report of a version, named in its directory entry under `report`, from 0.2.1 |

| Field in `projekt.json` | Content |
| --- | --- |
| `format`, `version`, `programmversion` | identifier and version of the format, version of the program |
| `herkunft` | identifiers (32 hexadecimal digits) of the last 200 saved states the file was built from, its own last. The web platform uses them to detect missing changes; missing up to 0.1.2 and in variants |
| `name`, `beschreibung` | name and description of the project |
| `luft` | `temperatur_c`, `feuchte_prozent`, `druck_kpa` |
| `materialien` | list with `name`, `absorptionsgrad` and `streugrad` (one number or 28 third-octave values), optionally `schwinger` and `eintrag` (original values and origin as in the [material database](materialien.md)) |
| `flaechen` | list with `name`, `material` (number in `materialien`, from 0) and `ecken_m`, counterclockwise seen from inside |
| `quellen` | per name: location, level, aiming, gain, delay, `invertiert`, optionally `filter` (list, see [EQ](eq.md)) and either `lautsprecher` (number of the file) or `richtcharakteristik` (`kugel`, `niere`) |
| `punkte_m` | the location of the listening position per name |
| `publikum` | per name `ecken_m`, `hoehe_m` and `raster_m` of the audience area, plus `material` (like an entry in `materialien`) if an occupancy is chosen; may be missing |
| `schnitte` | per name `raster_m` and either `hoehe_m` or `von_m` and `bis_m` of the section plane, optionally `abstand_m` to the room surfaces; may be missing |
| `sprache` | `stoerpegel_db` (7 octave values or `null`) and `sprachpegel_1m_dba` (number or `null`) for the [STI](publikum.md#speech-intelligibility-with-background-noise); may be missing |
| `gruppen` | per name `art` (`line_array` or `gruppe`) and the settings as in [Line arrays](line-arrays.md); `element` and `quellen` are structured like `quellen`; may be missing |
| `stumm` | names of the sources and groups that are switched off; may be missing |
| `ordner` | per name of a source or group its folder in the project tree of the window, from 0.2.1; older versions ignore it; may be missing |
| `farbskala`, `farbskalen` | name of the colour scale for [maps](publikum.md) and copies of your own scales in use (`name`, `farben`, optionally `werte` and `stufig`); may be missing |
| `darstellung` | per quantity (`pegel`, `t30`, …) the settings for [maps](publikum.md#storing-colours-in-the-project) that differ: `stufe`, `von` and `bis`, `stufenlos`, `toleranzband` (`ziel`, `unter`, `ueber`, colours, from 0.2.1 optionally `bezug`: `mittel` or `median`), `differenzstufe`, `farbskala`, `isolinien` (`true` or list of values), `ziel_von`, `ziel_bis`, `histogramm`; may be missing |
| `saalplan` | dimensions of the hall if it was [built from dimensions](oberflaeche.md#building-a-hall-without-a-3d-model) in the window (`laenge_m`, `breite_m`, `breite_hinten_m`, `hoehe_m`, `dach`, `first_m`, `teile` with `art`, `name` and `masse`, with a free floor plan `ecken_m`, for halls created in English `schichten` with the names for floor, walls, ceiling and upper sides); the calculation uses `flaechen`; may be missing |
| `nullpunkt_m` | where the origin (x, y) lies in the hall plan or imported model; in the hall plan, (0, 0) is the middle of the front wall. All locations in the file already count from the origin. May be missing, then (0, 0); for a rectangular `saalplan` from early test versions of 0.1.2 the left end of the front wall |
| `offene_rechnungen` | per name `verfahren`, optionally `flaeche` or `schnitt`, and the parameters of a calculation whose result was left out when passing on; may be missing, versions up to 0.1.2 skip it |
| `ergebnisse_ohne_rohdaten` | like `ergebnisse`, for results passed on without curves and impulse responses; `ergebnisse.h5` holds only their group `auswertung <number>`. The same names are also in `offene_rechnungen`, so that version 0.2.0 can recalculate them; may be missing, from 0.2.1 |
| `rechenzeiten_s` | duration of the calculation in s per result; may be missing, from 0.2.1 |
| `fertig_um` | time at which the calculation was finished, per result, ISO 8601 with time zone; may be missing, from 0.2.1 |
| `materialeinfluss` | T30 in s per run and listening position (`t30_s`), per run the factors on absorption and scattering coefficient and the seed (`laeufe`), `punkte` and checksum `eingabe`, see [Influence of estimated material values](oberflaeche.md#influence-of-estimated-material-values); may be missing, versions up to 0.2.0 ignore it |
| `nachhall_gemessen_s` | reverberation time measured in the hall in s per third-octave centre frequency, for example `{"125": 1.8}`, for [fitting the materials](kalibrierung.md); may be missing, versions up to 0.1.2 skip it |
| `gehaeuse` | the number of the file per identifier from manufacturer and name; for display only, only in the main project; may be missing, versions up to 0.1.2 skip it |
| `ergebnisse` | per name: `verfahren`, `angaben` (parameters), `punkte` (order), `flaeche` (audience area, otherwise empty), `schnitt` (section plane, otherwise empty), `eingabe` (SHA-256 of the input), `datum`, `programmversion`, `gruppe` |

| Method | Datasets of the group |
| --- | --- |
| `direktschall`, `reflexionen` | `pegel_db` (points × 28), in dB re 20 µPa |
| `wellen` | `pegel_db` (points × 28, no value above the cut-off frequency), `frequenz_hz`, `einzelpegel_db` (points × frequencies) |
| `energie_zeit_kurve` | `energie_pa2` (points × time × 28), `aufloesung_s`, `beginn_s` (points), `verlorener_anteil` |
| `impulsantwort` | `druck_pa` (points × time), `abtastrate_hz`, `f_max_wellen_hz` |

All units SI, coordinates in m with z upwards. `projekt.verschiebe_nullpunkt(x_m, y_m)` moves the origin, also in the variants; results stay up to date. Curves have single precision (32 bit).
