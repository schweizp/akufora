# Importing room models

[Deutsche Fassung](../import-raummodelle.md)

```python
from akufora import Material, lade_obj

raum = lade_obj("saal.obj", {"Putz": Material("Putz", 0.03), "Boden": Material("Boden", 0.1)})
print(raum.pruefe())  # empty list: hull is closed
```

The names on the left are the material names from the 3D program. If an assignment is missing, the error message lists all missing names.

## Reading SketchUp files directly (optional)

```
pip install -e "./python[skp]"
```

```python
from akufora import lade_skp

raum = lade_skp("saal.skp", {"Putz": Material("Putz", 0.03), "Boden": Material("Boden", 0.1)})
```

- [openskp](https://pypi.org/project/openskp/) (MIT) does the reading, SketchUp is not needed.
- If front and back have different materials, the side facing the air applies. Surfaces without a material need an assignment under the name `""`.
- Hidden surfaces and groups, and groups on a hidden tag, are left out. A hidden tag that is attached only to a single surface or to a parent group is not taken into account.
- Tested with the three BRAS rooms (SketchUp 2015): every material area matches to 0.01 m². Real files from SketchUp 2021 on have not been tested yet. If in doubt, cross-check through OBJ.

## Reading building models in IFC format (optional)

```
pip install --only-final=:all: -e "./python[ifc]"
```

[Why `--only-final`?](../../README.en.md#installing-packages)

```python
from akufora import Material, ifc_materialien, ifc_raeume, lade_ifc

for r in ifc_raeume("theater.ifc"):          # the largest room first
    print(r.name, r.kennung, round(r.volumen_m3))
print(ifc_materialien("theater.ifc", "Saal"))  # {"Plasterboard": 50.1, "IfcWindow": 11.7, ...} in m²

stoffe = {
    "Plasterboard": Material("Gipskarton", 0.08),
    "IfcWindow": Material("Glas", 0.05),
    "": Material("offen", 1.0),
}
raum = lade_ifc("theater.ifc", stoffe, "Saal")
```

[IfcOpenShell](https://ifcopenshell.org/) (LGPL) does the reading, [manifold3d](https://github.com/elalish/manifold) (Apache-2.0) joins and subtracts bodies. What is read is the room body (`IfcSpace`), not the
mesh of the walls: it is the finished air volume without gaps and wall thicknesses. **Rooms must therefore be created in the architecture program and included in the export.**

- **Material:** Each surface gets the material of the component that lies at most `tiefe_m` (0.5 m) behind it. With several layers, the one facing the room applies. Components without a material are named after
  their class, for example `IfcDoor`. `""` stands for surfaces without a component behind them: openings to neighbouring rooms, but also ceilings that exist only in the structural engineer's model.
- **Simplification:** Doors, windows and other components become rectangles in the plane of the wall. Reveals and frames are dropped, edges up to 6 cm apart are merged.
- **Several rooms:** `lade_ifc("theater.ifc", stoffe, ["Saal", "Bühnenhaus"])` joins rooms that touch or that have an opening without a door between them, such as the proscenium. Otherwise an error message names
  the separate rooms. Call `ifc_materialien` with the same list.
- **Components in the room:** Columns, balconies, beams, stairs and ceiling panels are taken over as bodies with their material. Rods less than 10 cm thick are dropped. `einbauten=False` leaves all of them out,
  `einbauten=["IfcColumn", "IfcSlab"]` takes only these classes. Stairs often bring hundreds of small surfaces that slow down the calculation; in that case it is better to leave them out.
- **Coordinates:** The world coordinates of the file apply, in metres, z upwards. `ursprung_m` sets the origin, useful with national grid coordinates. The corner points are in `ifc_raeume`.

Check before calculating:

- **Floor coverings:** Older exports from Revit (IFC 2x3) give the layers of floors in reverse order. The lowest layer then appears, for example insulation. The list from `ifc_materialien` shows this; simply
  assign the material of the covering to that name.
- **Separated parts:** If components cut the room into pieces, for example a closed intermediate ceiling, only the largest is calculated. A warning appears from 1 % of the volume.
- **Not taken over:** Components with an open body (a warning names them) as well as furniture and seating (without a warning).

Tested with two models from [buildingSMART](https://github.com/buildingsmart-community/Community-Sample-Test-Files) (CC BY 4.0, both from Revit, IFC 2x3): without fixtures, all 290 rooms give closed hulls. With one
exception the volumes match the values from Revit to 0.01 %; one plant room under the roof is 1.4 % short. With fixtures, 287 rooms are closed; for three (two staircases, one hall) `Raum.pruefe` reports three open
edges each. A real event hall and files from ArchiCAD or in IFC 4 have not been tested yet. For the test, put the model `Duplex_A` at `ifc/Duplex_A.ifc` in the folder of `AKUFORA_DATEN`.

## glTF files (.glb, .gltf)

```python
from akufora import lade_gltf

raum = lade_gltf("saal.glb", {"Putz": Material("Putz", 0.03), "": Material("ohne", 0.1)}, ohne=["Stühle"])
```

- No extra package needed. glTF always measures in metres with y upwards, the import rotates the model. If a program does not follow this, `einheit_m` helps.
- `ohne` leaves out objects (including child objects) or materials, for example furniture.
- Files with Draco or Meshopt compression are rejected; export without compression in the 3D program.
- Our own [3D export](export-gltf.md) can be read back in. Leave out loudspeakers and listening positions with `ohne`, and preferably do not export maps in the first place.
- Attractive models from games or visualisations are rarely suitable for calculating: they have hundreds of thousands of triangles and no closed hull.

## DXF files from CAD programs (optional)

```
pip install -e "./python[dxf]"
```

```python
from akufora import lade_dxf

raum = lade_dxf("saal.dxf", {"WAENDE": Material("Putz", 0.03), "BODEN": Material("Parkett", 0.07)})
```

[ezdxf](https://ezdxf.mozman.at/) (MIT) does the reading.

- **Material:** The layer counts. Objects of a block on layer 0 belong to the layer on which the block is inserted. Layers that are switched off or frozen are left out, others with `ohne`.
- **Unit:** It comes from the file. If it is missing there, give `einheit_m`, for example `0.001` for millimetres.
- **What is read:** 3D faces (3DFACE), meshes (polyface, polygon mesh, MESH) and lines or polylines with thickness.
- **Solids** (3DSOLID, REGION, surfaces) are stored in DXF only in encrypted form; a warning names them. Convert them to meshes in the CAD program first, in AutoCAD for example with `_MESHSMOOTH`.
- Save DWG files as DXF in the CAD program first.

### Floor plans from a 2D drawing

Most CAD plans are two-dimensional. Closed polylines from them fit directly into the [construction kit](baukasten.md):

```python
from akufora import Saal, dxf_grundrisse

plaene = dxf_grundrisse("grundriss.dxf")     # {"SAAL": [corners, …], "STUETZEN": [corners, …]} in metres
saal = Saal(plaene["SAAL"][0], 6, boden=parkett, waende=putz, decke=decke)
for nr, ecken in enumerate(plaene["STUETZEN"]):
    saal.koerper(f"Stütze {nr}", ecken, 0, 7, beton)
```

In the window this works with *File → Floor plan from DXF*, where you can also [trace](oberflaeche.md#floor-plan-from-a-dxf-drawing) the outline.

For each layer the largest polyline comes first. Curves become straight pieces (`abweichung_m`, preset 5 cm). Single lines of the same layer count as a closed polyline if exactly one other line starts at each end (to
within 1 cm). With gaps or branching walls they do not form a floor plan: in that case trace the inner contour in the window or in the CAD program. `lies_plan` returns all lines of a drawing.

Tested: The BRAS rooms CR2 to CR4, written as glTF and DXF with our export and ezdxf and read back, have the same material areas as through OBJ (deviation at most 0.05 m²). Small example files from Khronos for glTF were
also tested. Files directly from AutoCAD, Vectorworks or Blender have not been tested yet.

## Export from SketchUp as OBJ

File > Export > 3D Model > OBJ, then under “Options”:

| Option | Setting |
| --- | --- |
| Units | Meters (otherwise give `einheit_m`, for example `0.001` for millimetres) |
| Triangulate all faces | on |
| Export two-sided faces | **off** (otherwise every surface exists twice) |
| Swap YZ coordinates | off (otherwise give `y_oben=True`) |

Other converters keep the geometry but sometimes merge materials (seen with the Innerscene 3D Viewer). To check, open the OBJ file in a text editor: all material names of the model must appear after `usemtl`.

## What the import does

- Orient normals towards the air. The part with the largest volume counts as the room hull, all parts separate from it count as bodies in the room (columns, reflectors).
- Combine flat triangles of the same material into one surface, also with holes.
- Join points up to 0.1 mm apart.
- Split edges where the corner of another surface lies in the middle of them.

## Rules for the model

- The hull must be closed. `Raum.pruefe` reports gaps but does not repair them.
- Draw reflectors and partitions with a thickness. A single surface reflects only on one side, the other absorbs everything.
