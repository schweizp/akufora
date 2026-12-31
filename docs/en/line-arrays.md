# Line arrays and groups

[Deutsche Fassung](../line-arrays.md)

A line array or sub array is created, aimed and levelled as a whole. Each element is calculated individually; the directivity of the array results from the sum in correct phase.

## Line array

```python
from dataclasses import replace
from akufora import Benutzerdatenbank, LineArray

box = Benutzerdatenbank().lade_lautsprecher("acme-la8")      # measured data of a single element

projekt.gruppen["PA links"] = LineArray(
    box.quelle((0, 0, 0)),
    position_m=(2, 4, 8),                 # front top edge of the top element
    hoehe_m=0.28,                         # height of one element at the front
    splay_grad=[1, 1, 2, 3, 4, 6, 8],     # 8 elements, angles from top to bottom
    neigung_grad=-2,                      # top element, negative downwards
    azimut_grad=5,
)
projekt.zeichne_ansicht("array.png", ziellinien=True)          # where each element aims
projekt.zeichne_polar("PA links", "polar.png", baender_hz=[250, 1000, 4000])

# Change
projekt.gruppen["PA links"] = replace(projekt.gruppen["PA links"], neigung_grad=-4)
print(projekt.gruppen["PA links"].unterkante_m)                # height of the bottom edge
```

| Setting | Effect |
| --- | --- |
| `verstaerkung_db`, `verzoegerung_s`, `invertiert`, `filter` | for the whole array, in addition to the settings of the element |
| `gain_je_element_db` | per element from the top, for example `[0, 0, 0, 0, -1, -2, -3, -4]` |
| `filter_je_element` | a list per element, for example high frequencies for the far zone |
| `erlaubte_splay_grad` | angles of the rigging, the program rejects others |

The elements touch at their front edges. Each radiates from the centre of its front.

## Group, for example a sub array

```python
from akufora import Gruppe

projekt.gruppen["Subs"] = Gruppe(
    {
        "vorne": sub.quelle((0, 0, 0.5)),
        "hinten": sub.quelle((-0.9, 0, 0.5), verzoegerung_s=0.0026, invertiert=True),
    },
    position_m=(2, 9, 0), azimut_grad=0,
)
```

Locations and directions apply in the system of the group, x points to the front. `position_m` moves it, `azimut_grad` rotates it. It is better to create left and right as two groups.

## Using them

- Elements are called “PA links 1” (top), “PA links 2” and so on. `solo`, `schalte_stumm` and the selection `quellen=` accept the name of the group or of single elements.
- Maps and 3D view label the group once. The [report](report.md) states suspension, bottom edge and splay angles.
- `zeichne_ballon`, `zeichne_polar` and `zeichne_richtdiagramm` show the group at a great distance, averaged over the third-octave band. In the near field it looks different; use maps and [section planes](schnittebene.md) for that.

## How it is calculated

| Method | Elements of a group | Different groups and sources |
| --- | --- | --- |
| `direktschall`, `reflexionen`, `wellen` | in phase | in phase |
| `energie_zeit_kurve` | direct sound and image sources in phase, the remaining reverberation with the directivity of the group at a great distance | added as energies |
| `impulsantwort` | in phase, the diffuse reverberation as for `energie_zeit_kurve` | in phase, reverberation as energies |

So do not create the elements individually in `projekt.quellen`: the `energie_zeit_kurve` would then add them only as energies. With 8 elements, up to 9 dB of direct sound on the axis would be missing, and C80 and STI would be
wrong.

## Limits

- **Measured data of a single element** is needed, with phase if available. Data of the whole array or a data sheet curve “8 elements” is not suitable.
- Each element is a point source. The shadow of the neighbouring cabinets and the coupling of the drivers are missing. Closer than about one element width, the values are unusable.
- If the distance of the elements approaches one wavelength, side lobes occur. With 0.28 m this is the case from about 1.2 kHz. How strong they are depends on the directivity of the element: with `niere` (cardioid) as a
  substitute they are much stronger than with a real element with a waveguide.
- The program does not check loads and statics. The manufacturer's software always applies for that.
- `"g"` ([strength](publikum.md#quantities)) exists only for a single source.
