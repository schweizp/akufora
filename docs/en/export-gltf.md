# Exporting a 3D model (glTF)

[Deutsche Fassung](../export-gltf.md)

The hall with maps and loudspeakers as one file for rotating and zooming. The format glTF 2.0 (`.glb`) is open; many 3D programs can read it, for example Blender. Needs matplotlib:
`pip install "akufora[karte]"`.

```python
projekt.exportiere_gltf("saal.glb", ["Parkett", "Rang"])
projekt.exportiere_gltf("anlage.glb", ziellinien=True)          # without a map
projekt.exportiere_gltf("c80.glb", "Nachhall", "c80", band_hz=1000)
```

Results, colours, `ohne` and `ziellinien` work as in the [3D view](ansicht.md). Listening positions are included by default, `plaetze=False` leaves them out. `wege=…` adds
[reflection paths](ansicht.md#reflection-paths), `ballon_hz=4000` the [directivity of the loudspeakers](richtcharakteristik.md#in-the-room).

| Object in the file | Name | Content |
| --- | --- | --- |
| Room | the name of each material | visible only from inside: from outside you look through the ceiling and front walls |
| Room edges | `Raumkanten` | lines |
| Map | audience area or section plane | each grid cell in the colour of the 2D map, independent of lighting |
| Loudspeaker | as in the project | [enclosure](import-lautsprecher.md#enclosures-and-3d-models) at its real size, otherwise a horn as a symbol; arrow in the direction of radiation |
| Listening position | as in the project | small orange body |
| Balloon | `Ballon Links` | directivity in one third-octave band, single colour |
| Reflection path | `Weg 2: Decke + Boden, 15,1 ms, 76,9 dB(A)` | thin rods, one object per number, can be switched off individually |
| Legend | `Legende` | panel next to the room, readable from both sides |

- **Hiding materials:** In programs with an object list, each material can be switched off individually, for example a suspended ceiling. Or leave it out when exporting with
  `ohne=["Deckensegel"]`.
- **Names** of loudspeakers and positions appear only in the object list, not as text in the model.
- **Dimensions** in m, with y upwards as glTF requires: x stays x, our z becomes y, our y becomes −z.
- Maps lie 3 cm above the floor so that the two surfaces do not overlap.
- Some viewers show walls from both sides anyway. In that case leave out the ceiling with `ohne`.

The file contains room geometry, material names, locations of the loudspeakers and colours, but no measured data from manufacturers. Loaded 3D models of loudspeakers are included. Online viewers may upload it to third-party servers.

For the web platform, title, unit and step limits are in `scenes[0].extras`.

Without a project: `speichere_gltf(raum, pfad, titel, [(flaeche, werte)], quellen)`.
