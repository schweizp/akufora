# Building halls without a 3D model

[Deutsche Fassung](../baukasten.md)

In the window this works without Python, also with a free floor plan: [*File → Build hall*](oberflaeche.md#building-a-hall-without-a-3d-model).

For halls for which there is only a floor plan, a section or your own measurements:

```
pip install --only-final=:all: -e "./python[baukasten]"
```

[Why `--only-final`?](../../README.en.md#installing-packages)

```python
from akufora import Dach, Material, Projekt, Saal, rechteck

putz, parkett = Material("Putz", 0.03, 0.1), Material("Parkett", 0.07, 0.1)
decke, holz = Material("Akustikdecke", 0.35, 0.2), Material("Holz", 0.1, 0.2)
vorhang, publikum = Material("Vorhang", 0.45, 0.3), Material("Publikum", 0.75, 0.6)

# 28 x 16 m, gable roof: eaves 8 m, ridge 10.5 m
saal = Saal(rechteck(0, 0, 28, 16), Dach(8, 10.5), boden=parkett, waende=putz, decke=decke)

# Stage house behind a proscenium in the 40 cm thick wall
saal.anbau("Portal", rechteck(-0.4, 3, 0.4, 10), 6)
saal.anbau("Bühnenhaus", rechteck(-10.4, 0, 10, 16), 14, waende=vorhang)
saal.buehne(rechteck(-10.4, 3, 12.4, 10), 1.0, holz)

# Balcony from 3.5 m at the front to 5 m at the rear, with parapet, on two columns
saal.rang("Rang", rechteck(20, 0, 8, 16), (3.5, 5), 0.35, holz, boden=publikum, bruestung_m=0.8)
for nr, y in enumerate((4, 12), 1):
    saal.stuetze(f"Stütze {nr}", (21, y), 0.4, putz, oben_m=3.6, rund=True)

saal.wandfeld("Tür", 1, 24, 26, 0, 2.2, holz)      # wall 1, 24 to 26 m, 0 to 2.2 m high
saal.bodenfeld("Publikum", rechteck(5, 2, 20, 12), publikum)

projekt = Projekt("Stadthalle", raum=saal.raum())
```

The numbers for the materials are examples, real ones are in the [material database](materialien.md).

## Dimensions and walls

- All dimensions in metres, x and y in the floor plan, z upwards. The hall floor is at z = 0.
- The floor plan runs **counterclockwise** seen from above. Wall 1 lies between the first and second corners. With `rechteck` this is the side with the smallest y,
  after that it continues round.
- `rechteck(x, y, laenge, breite, drehung_grad)` is a shortcut. Any other shape is a list of corners `[(x, y), …]`. Approximate curved walls with short straight
  pieces.
- If there is a CAD plan, the window can read it ([instructions](oberflaeche.md#floor-plan-from-a-dxf-drawing)). In Python, `dxf_grundrisse` returns the corners, see
  [Floor plans from DXF](import-raummodelle.md#floor-plans-from-a-2d-drawing).
- Angles (`richtung_grad`): 0 is the x axis, 90 the y axis. For the roof it is the direction across the ridge, for balconies and raked floors the direction in which
  they rise.

## Parts

| Call | Effect |
| --- | --- |
| `anbau` | Another part of the room. Where it touches others, the wall is open. `unten_m=-2` for an orchestra pit |
| `koerper` | Solid body with vertical sides; top and bottom horizontal or sloped (`(front, back)`) |
| `buehne`, `rang`, `stuetze` | Ready-made templates (stage, balcony, column) based on `koerper` |
| `wandfeld`, `bodenfeld` | Different material on part of a surface; later areas cover earlier ones |

- A raked floor:
  `saal.koerper("Tribüne", rechteck(14, 0, 6, 12), 0, (0, 2), holz, oben=publikum)`.
- Areas also work on extensions and bodies: `saal.bodenfeld("Teppich", …, teil="Buehne")`. On the ceiling with `seite="Decke"`.
- For bodies at oblique walls, let them extend beyond the wall rather than risk a narrow gap. What lies outside does not count.

## Good to know

- `saal.raum()` checks whether the hull is closed and reports extensions without a connection. If bodies cut off part of the room completely, a warning appears and only
  the largest part is calculated.
- Steps are not modelled. Their effect belongs in the scattering coefficient of the material.
- The project file stores the finished room, not the individual parts. Keep the script for later changes.
- Listening positions and audience areas for maps are created separately [in the project](publikum.md). The area “Publikum” only determines the absorption.

Tested against formulas for volume and areas and with about 7,000 random halls (rotated, concave, with roof, balcony and columns): all hulls were closed.
