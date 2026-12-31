# Viewing directivity

[Deutsche Fassung](../richtcharakteristik.md)

How a loudspeaker radiates in which third-octave band, for choosing, aiming and checking imported data. Needs matplotlib: `pip install "akufora[karte]"`.

```python
projekt.zeichne_ballon("Links", "ballon.png")                                # 125, 500, 2000, 8000 Hz
projekt.zeichne_polar("Links", "polar.png", baender_hz=[500, 1000, 2000, 4000])
projekt.zeichne_richtdiagramm("Links", "richtdiagramm.png", richtung="horizontal")

box = lade_sofa("lautsprecher.sofa")                                         # without a project
zeichne_ballon(box, "ballon.png", box.name)
print(oeffnungswinkel_grad(box, [1000, 4000]))                               # horizontal, vertical
```

- **Levels** are always relative to the axis of the loudspeaker. Gain and EQ therefore do not change the image. The centre is 30 dB below, with `bereich_db=40` lower.
- **Balloon:** Length and colour show the same value, in steps of 6 dB. `ansicht=(60, 25)` turns the view as in the [3D view](ansicht.md#viewing-direction); front is x, left is y.
- **Polar diagrams:** horizontal seen from above, front is at the top of the image; vertical seen from the right, front is on the right. Positive angles point to the left and upwards, as for `azimut_grad` and `elevation_grad`.
- **Directivity plot:** all bands at once, frequency horizontally, angle vertically, level as colour in steps of 6 dB. The line shows where the level first falls 6 dB below the axis, starting from the axis. If the area between the lines gets narrower towards the right, the loudspeaker is more directional at high frequencies.
- **Direction:** `richtung="horizontal"` or `"vertikal"` shows only this section in polar diagram and directivity plot, otherwise both are side by side.
- **Coverage angle:** full angle between the points at which the level first falls 6 dB below the level on the axis, left plus right and up plus down. 360° means that it never falls that far.
- Up to eight third-octave bands per image for balloon and polar diagram.

## Recognising faulty data

| What you notice | Possible cause |
| --- | --- |
| Below the balloon it says “+13,2 dB bei Azimut 90°” (+13.2 dB at azimuth 90°) | Data is rotated: the loudspeaker is louder off the axis than on it |
| Left and right swapped | Azimuth counts clockwise in the file; only noticeable with asymmetrical loudspeakers |
| Sphere even in high bands | File contains no directions for these bands, the edge value applies (`bereich_hz`) |
| Single spikes | Measurement error or too coarse a measuring grid |

The note appears from 1 dB above the level on the axis. In low bands, with dipoles and line arrays this can also be real.

## In the room

```python
projekt.zeichne_ansicht("saal.png", "Parkett", ballon_hz=4000)
projekt.exportiere_gltf("saal.glb", "Parkett", ballon_hz=4000)
```

In the image the balloon replaces the loudspeaker and, like it, is always visible; in the 3D model it is additionally at the same place and can be hidden. Its size depends on the room: on the axis it is one tenth of the longest side of the
room. It shows only the shape of the radiation, not how far the sound reaches or which loudspeaker is louder.
