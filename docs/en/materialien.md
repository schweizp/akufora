# Material database

[Deutsche Fassung](../materialien.md)

```python
from akufora import lade_materialien, lade_obj

daten = lade_materialien()
for e in daten.suche("gypsum"):
    print(e.kennung, e.name, e.absorptionsgrad, e.herkunft)

raum = lade_obj("saal.obj", {"Wand": daten["ptb-280"].material(),
                             "Decke": daten["ptb-275"].material()})
```

The names are in the language of the source, German or English. For common terms the search knows both: “Vorhang” also finds “curtain”, “Beton” also “concrete” (list `ENGLISCH` in
[`materialien.py`](../../python/src/akufora/materialien.py)). `suche(kategorie="Holz")` shows a whole group.

## Origin

422 general building materials, each with its source:

| Source | Entries | Conditions |
| --- | --- | --- |
| [Absorption coefficient table of PTB](https://www.ptb.de/cms/ptb/fachabteilungen/abt1/fb-16/ag-163/absorption-coefficient-database.html), as of 2012, no longer maintained | 334 | “can be downloaded and used as you like” |
| M. Vorländer, *Auralization*, Springer 2008, appendix, through pyroomacoustics | 88 | package under MIT |

Not supplied from the PTB table (2,575 rows):

- 1,825 rows with a company, trade or brand name: these are manufacturer data, see below.
- 405 rows from commercial software (CATT, ODEON, RAMSETE).
- 3 wrongly labelled rows: nos. 466 to 468 (“seats fully occupied”) contain the values of unoccupied seats. 5 more are incomplete, 3 are duplicates.

## Manufacturer data

Products of manufacturers are used, but neither supplied nor checked in (specification, section “Umgang mit Herstellerdaten”). For development they can be generated locally:

1. Put `abstab_wf.xls` from the PTB page linked above into `daten/hersteller/ptb_absorption/`.
2. In the folder `python`: `python werkzeuge/baue_materialdatenbank.py`

This recreates the supplied file and also writes `daten/hersteller/materialien.json` with 1,798 products of 94 manufacturers.

```python
daten = lade_materialien() | lade_materialien("daten/hersteller/materialien.json")
for e in daten.suche("rigips schlitzplatte"):
    print(e.kennung, e.hersteller, e.name, e.bemerkung)
```

- Each entry gives manufacturer, original file, version and import date. For 38 entries the source has only a brand name; the manufacturer is then “unbekannt” (unknown).
- **Age:** The data dates from the years up to 2012. Many products no longer exist in this form. For planning, use the manufacturer's current data sheet (import as CSV, see below).
- 27 measurements at normal incidence are missing because they cannot be compared with reverberation room values. No. 2083 is missing because of a typing error (86 instead of presumably 0.86), one row is empty.

## What to consider when calculating

- **Range:** Most sources give octaves from 125 Hz to 4 kHz. Each octave value applies to the three third-octave bands of its octave; report and user interface state this with the source as “taken from octaves”. Between
  third-octave values and for missing octaves, values are interpolated over log(f); outside the range the edge value applies. Below 100 Hz the values are therefore mostly estimated; `bereich_hz` shows the measured range.
- **Scattering coefficient:** Neither source gives it for these materials. 0.05 is assumed, for audience and seating 0.3 to 0.7. It can be set with `material(streugrad=...)`.
- **Values above 1** are possible in the reverberation room (ISO 354). They are kept in the database and limited to 1 for the calculation. Freely suspended panels reach almost 2 because both sides absorb. In the model, a
  single surface also absorbs on both sides, so use half the value there.
- Sources partly contradict each other: “Putz auf Lattung” (plaster on lath) has 0.14 (Harris) or 0.02 (Davis) at 125 Hz. For planning, always compare several entries.

## Your own materials and data sheets

As a table from Excel or LibreOffice, saved as CSV (UTF-8). An entry without an origin is rejected.

```
kennung;name;kategorie;herkunft;hersteller;version;125;250;500;1000;2000;4000;s1000
molton-1;Bühnenmolton 300 g/m²;Vorhang;eigene Messung 2026;;;0,05;0,12;0,35;0,48;0,60;0,62;0,2
```

```python
from akufora import lade_materialien_csv

daten = lade_materialien() | lade_materialien_csv("eigene.csv")
daten.speichere("projekt.json")  # open later with lade_materialien("projekt.json")
```

Columns with an “s” before the frequency contain the scattering coefficient. File name and import date are stored per entry. A saved project file contains the data itself, including that of manufacturers.
