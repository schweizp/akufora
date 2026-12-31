# Report as PDF

[Deutsche Fassung](../report.md)

A project as a document to pass on, A4 portrait, in German or English. Needs matplotlib: `pip install "akufora[karte]"`.

```python
projekt.berechne("Parkett", flaeche="Parkett")
projekt.berechne("Rang", flaeche="Rang")
projekt.berechne("Hörplätze")

projekt.erstelle_report("saal.pdf", bearbeiter="Technikteam")
projekt.erstelle_report("hall.pdf", sprache="en")          # English version
```

| Section | Content |
| --- | --- |
| Cover page | title, date, description, [3D view](ansicht.md) with maps, room data, air, list of calculations |
| Loudspeakers | [line arrays](line-arrays.md) with splay angles and bottom edge; type, location, aiming, level on axis, gain, delay, EQ; muted ones are marked. The number is the one from the maps |
| Materials | area, absorption coefficient per octave, source of the data |
| Flutter echoes | parallel surfaces between which sound may audibly bounce back and forth (only with `flatterechos=True`, takes up to a minute) |
| Maps | the level for each result; for results with reverberation also C80 and STI, plus an overview with T30 |
| Audience areas compared | as soon as at least two areas are calculated in the same way: joint map of the level, frequency response, reverberation time and distribution per area, table also for all together, weighted by square metres |
| Listening positions | table with the letter from the 3D image, level, T30, EDT, C80, D50 and STI, for impulse responses also IACC; frequency response and reverberation time |
| Influence of estimated material values on T30 | range per listening position, if it has been [calculated](oberflaeche.md#influence-of-estimated-material-values) and still matches the model |
| Assumptions and limitations | in general and for each method used, plus a note on [uneven reverberation](oberflaeche.md#uneven-reverberation) |

T30, EDT, C80 and D50 are means of the octaves 500 Hz and 1 kHz. The STI applies without background noise as long as the project contains no details on it, see
[Speech intelligibility](publikum.md#speech-intelligibility-with-background-noise). The report states the conditions next to the value.

## Customising

```python
projekt.erstelle_report(
    "saal.pdf",
    ["Parkett", "Hörplätze"],                        # selection and order
    titel="Stadthalle, Variante B",
    karten={"Parkett": {"stufe": 1, "ziel": (92, 98)}},
    ansicht={"ohne": ["Deckensegel"], "ansicht": (120, 25)},
    weitere_bilder={"Unterschied zu Variante A": "differenz.png"},
)
```

- **Results:** Without a selection, all that still match the model are included. Out-of-date ones are left out with a warning; naming them explicitly is an error.
- **`karten`** changes the level map of a result, with the settings for [maps](publikum.md#map). Without steps of their own, all maps of a quantity have the same scale, including section planes and the cover page: same colour means
  same value. Pure direct sound, overall level with reflections and the unweighted levels of a wave calculation count as different quantities.
- **`ansicht`** takes the settings of the [3D view](ansicht.md).
- **`weitere_bilder`** appends image files (PNG, JPEG), for example comparisons of variants, difference maps or reflectograms.

## English

`sprache="en"` switches all labels, also in maps and diagrams, plus decimal point and date (2026-12-24). What comes from the project stays unchanged: title, description, names of loudspeakers, positions, areas and results, material names
and sources.

Single images in English:

```python
from akufora import textsprache

with textsprache("en"):
    projekt.zeichne_karte("Parkett", "map.png")
    projekt.zeichne_diagramm("Hörplätze", "response.png")
```

In the [3D model](export-gltf.md) the object names stay German. New labels in the program need an entry in `akufora/texte.py`, otherwise a test fails.

## Notes

- For maps, more rays are worthwhile than for single positions. Too few show up as patchy maps of C80 and T30 values that jump from position to position.
- Tables and texts are searchable, maps and diagrams are images.
- **Passing it on:** The report names loudspeaker types and shows absorption coefficients, including those of imported materials. For manufacturer data, check first whether this is permitted.
- Calculation time: a few seconds, longer in rooms with very many surfaces because of the 3D view.

Without the method of the project: `akufora.report.erstelle_report(projekt, pfad)`.
