# Raummodelle importieren

[English version](en/import-raummodelle.md)

```python
from akufora import Material, lade_obj

raum = lade_obj("saal.obj", {"Putz": Material("Putz", 0.03), "Boden": Material("Boden", 0.1)})
print(raum.pruefe())  # leere Liste: Hülle ist geschlossen
```

Die Namen links sind die Materialnamen aus dem 3D-Programm. Fehlt eine Zuordnung, nennt die
Fehlermeldung alle fehlenden Namen.

## SketchUp-Dateien direkt lesen (optional)

```
pip install -e "./python[skp]"
```

```python
from akufora import lade_skp

raum = lade_skp("saal.skp", {"Putz": Material("Putz", 0.03), "Boden": Material("Boden", 0.1)})
```

- Das Lesen übernimmt [openskp](https://pypi.org/project/openskp/) (MIT), SketchUp wird nicht gebraucht.
- Haben Vorder- und Rückseite verschiedene Materialien, gilt die Seite, die zur Luft zeigt. Flächen
  ohne Material brauchen eine Zuordnung unter dem Namen `""`.
- Ausgeblendete Flächen und Gruppen sowie Gruppen auf einem ausgeblendeten Tag werden ausgelassen.
  Nicht berücksichtigt wird ein ausgeblendetes Tag, das nur an einer einzelnen Fläche oder an einer
  übergeordneten Gruppe hängt.
- Geprüft an den drei BRAS-Räumen (SketchUp 2015): Jede Materialfläche stimmt auf 0,01 m². Mit echten
  Dateien ab SketchUp 2021 fehlt die Prüfung noch. Im Zweifel über OBJ gegenprüfen.

## Gebäudemodelle im Format IFC lesen (optional)

```
pip install --only-final=:all: -e "./python[ifc]"
```

[Warum `--only-final`?](../README.md#pakete-installieren)

```python
from akufora import Material, ifc_materialien, ifc_raeume, lade_ifc

for r in ifc_raeume("theater.ifc"):          # der größte Raum zuerst
    print(r.name, r.kennung, round(r.volumen_m3))
print(ifc_materialien("theater.ifc", "Saal"))  # {"Plasterboard": 50.1, "IfcWindow": 11.7, ...} in m²

stoffe = {
    "Plasterboard": Material("Gipskarton", 0.08),
    "IfcWindow": Material("Glas", 0.05),
    "": Material("offen", 1.0),
}
raum = lade_ifc("theater.ifc", stoffe, "Saal")
```

Das Lesen übernimmt [IfcOpenShell](https://ifcopenshell.org/) (LGPL), das Verbinden und Abziehen von
Körpern [manifold3d](https://github.com/elalish/manifold) (Apache-2.0). Gelesen wird der Raumkörper
(`IfcSpace`), nicht das Netz der Wände: Er ist das fertige Luftvolumen ohne Fugen und Wanddicken.
**Im Architekturprogramm müssen deshalb Räume angelegt und mit exportiert sein.**

- **Material:** Jede Fläche bekommt das Material des Bauteils, das höchstens `tiefe_m` (0,5 m) hinter
  ihr liegt. Bei mehreren Schichten gilt die, die zum Raum zeigt. Bauteile ohne Material heißen wie
  ihre Klasse, etwa `IfcDoor`. `""` steht für Flächen ohne Bauteil dahinter: Durchgänge zu
  Nachbarräumen, aber auch Decken, die nur im Modell des Statikers stehen.
- **Vereinfachung:** Türen, Fenster und andere Bauteile werden Rechtecke in der Wandebene. Leibungen
  und Rahmen fallen weg, Kanten im Abstand bis 6 cm fallen zusammen.
- **Mehrere Räume:** `lade_ifc("theater.ifc", stoffe, ["Saal", "Bühnenhaus"])` verbindet Räume, die
  sich berühren oder zwischen denen ein Durchbruch ohne Tür liegt, etwa das Bühnenportal. Sonst nennt
  eine Fehlermeldung die getrennten Räume. `ifc_materialien` mit derselben Liste aufrufen.
- **Bauteile im Raum:** Stützen, Ränge, Unterzüge, Treppen und Deckensegel werden als Körper mit ihrem
  Material übernommen. Stangen unter 10 cm Dicke fallen weg. `einbauten=False` lässt alle weg,
  `einbauten=["IfcColumn", "IfcSlab"]` übernimmt nur diese Klassen. Treppen bringen oft Hunderte
  kleiner Flächen mit, die die Rechnung bremsen; dann besser weglassen.
- **Koordinaten:** Es gelten die Weltkoordinaten der Datei in Metern, z nach oben. `ursprung_m`
  legt den Nullpunkt fest, sinnvoll bei Landeskoordinaten. Die Eckpunkte stehen in `ifc_raeume`.

Vor dem Rechnen prüfen:

- **Bodenbeläge:** Ältere Exporte aus Revit (IFC 2x3) geben die Schichten von Böden verkehrt herum an.
  Dann erscheint die unterste Schicht, etwa eine Dämmung. Die Liste aus `ifc_materialien` zeigt das;
  dem Namen einfach das Material des Belags zuordnen.
- **Abgetrennte Teile:** Schneiden Bauteile den Raum in Stücke, etwa eine geschlossene Zwischendecke,
  wird nur mit dem größten gerechnet. Ab 1 % des Volumens erscheint eine Warnung.
- **Nicht übernommen:** Bauteile mit offenem Körper (eine Warnung nennt sie) sowie Möbel und
  Bestuhlung (ohne Warnung).

Geprüft an zwei Modellen von
[buildingSMART](https://github.com/buildingsmart-community/Community-Sample-Test-Files) (CC BY 4.0,
beide aus Revit, IFC 2x3): Ohne Einbauten ergeben alle 290 Räume geschlossene Hüllen. Die Volumen
stimmen bis auf eine Ausnahme auf 0,01 % mit den Angaben von Revit überein, bei einer Dachzentrale
fehlen 1,4 %. Mit Einbauten sind 287 Räume geschlossen, bei dreien (zwei Treppenhäuser, eine Halle)
meldet `Raum.pruefe` je drei offene Kanten. Ein echter Saal und Dateien aus ArchiCAD oder in IFC 4
fehlen noch. Für den Test das Modell `Duplex_A` nach `ifc/Duplex_A.ifc` im Ordner von
`AKUFORA_DATEN` legen.

## glTF-Dateien (.glb, .gltf)

```python
from akufora import lade_gltf

raum = lade_gltf("saal.glb", {"Putz": Material("Putz", 0.03), "": Material("ohne", 0.1)}, ohne=["Stühle"])
```

- Kein zusätzliches Paket nötig. glTF misst immer in Metern mit y nach oben, der Import dreht das Modell.
  Hält sich ein Programm nicht daran, hilft `einheit_m`.
- `ohne` lässt Objekte (samt Unterobjekten) oder Materialien weg, etwa Möbel.
- Dateien mit Draco- oder Meshopt-Kompression werden abgelehnt; im 3D-Programm ohne Kompression
  exportieren.
- Ein eigener [3D-Export](export-gltf.md) lässt sich wieder einlesen. Lautsprecher und Hörplätze dabei
  mit `ohne` weglassen, Karten am besten gar nicht erst mit exportieren.
- Schön anzusehende Modelle aus Spielen oder Visualisierungen taugen selten zum Rechnen: Sie haben
  Hunderttausende Dreiecke und keine geschlossene Hülle.

## DXF-Dateien aus CAD-Programmen (optional)

```
pip install -e "./python[dxf]"
```

```python
from akufora import lade_dxf

raum = lade_dxf("saal.dxf", {"WAENDE": Material("Putz", 0.03), "BODEN": Material("Parkett", 0.07)})
```

Das Lesen übernimmt [ezdxf](https://ezdxf.mozman.at/) (MIT).

- **Material:** Es zählt der Layer. Objekte eines Blocks auf Layer 0 gehören zum Layer, auf dem der Block
  eingefügt ist. Ausgeschaltete und gefrorene Layer bleiben weg, weitere über `ohne`.
- **Einheit:** Sie kommt aus der Datei. Fehlt sie dort, `einheit_m` angeben, z. B. `0.001` bei Millimetern.
- **Gelesen werden** 3D-Flächen (3DFACE), Netze (Polyface, Polygonnetz, MESH) und Linien oder Linienzüge
  mit Objekthöhe.
- **Volumenkörper** (3DSOLID, REGION, Flächen) stehen in DXF nur verschlüsselt, eine Warnung nennt sie. Im
  CAD-Programm vorher in Netze umwandeln, in AutoCAD etwa mit `_MESHSMOOTH`.
- DWG-Dateien vorher im CAD-Programm als DXF speichern.

### Grundrisse aus einem 2D-Plan

Die meisten CAD-Pläne sind zweidimensional. Geschlossene Linienzüge daraus passen direkt in den
[Baukasten](baukasten.md):

```python
from akufora import Saal, dxf_grundrisse

plaene = dxf_grundrisse("grundriss.dxf")     # {"SAAL": [Ecken, …], "STUETZEN": [Ecken, …]} in Metern
saal = Saal(plaene["SAAL"][0], 6, boden=parkett, waende=putz, decke=decke)
for nr, ecken in enumerate(plaene["STUETZEN"]):
    saal.koerper(f"Stütze {nr}", ecken, 0, 7, beton)
```

Im Fenster geht das mit *Datei → Grundriss aus DXF-Plan*, dort lässt sich der Umriss auch
[nachzeichnen](oberflaeche.md#grundriss-aus-einem-dxf-plan).

Je Layer kommt der größte Linienzug zuerst. Bögen werden zu geraden Stücken (`abweichung_m`, voreingestellt
5 cm). Einzelne Linien desselben Layers zählen als geschlossener Zug, wenn an jedem Ende genau eine weitere
anfängt (auf 1 cm genau). Mit Lücken oder abzweigenden Wänden ergeben sie keinen Grundriss: dann im Fenster oder
im CAD-Programm die Innenkontur nachzeichnen. `lies_plan` liefert alle Linien einer Zeichnung.

Geprüft: Die BRAS-Räume CR2 bis CR4, mit unserem Export bzw. ezdxf als glTF und DXF geschrieben und wieder
gelesen, haben dieselben Materialflächen wie über OBJ (Abweichung höchstens 0,05 m²). Dazu kommen kleine
Beispieldateien von Khronos für glTF. Dateien direkt aus AutoCAD, Vectorworks oder Blender fehlen noch.

## Export aus SketchUp als OBJ

Datei > Exportieren > 3D-Modell > OBJ, dann unter „Optionen“:

| Option | Einstellung |
| --- | --- |
| Einheit | Meter (sonst `einheit_m` angeben, z. B. `0.001` für Millimeter) |
| Alle Flächen triangulieren | an |
| Zweiseitige Flächen exportieren | **aus** (sonst liegt jede Fläche doppelt) |
| YZ-Koordinaten vertauschen | aus (sonst `y_oben=True` angeben) |

Andere Konverter behalten zwar die Geometrie, fassen aber teils Materialien zusammen (beobachtet beim
Innerscene 3D Viewer). Zur Kontrolle die OBJ-Datei im Texteditor öffnen: Hinter `usemtl` müssen alle
Materialnamen des Modells vorkommen.

## Was der Import erledigt

- Normalen zur Luft hin ausrichten. Der Teil mit dem größten Volumen gilt als Raumhülle, alle davon
  getrennten Teile gelten als Körper im Raum (Säulen, Reflektoren).
- Ebene Dreiecke gleichen Materials zu einer Fläche zusammenfassen, auch mit Löchern.
- Punkte im Abstand bis 0,1 mm verbinden.
- Kanten teilen, wo die Ecke einer anderen Fläche mitten auf ihnen liegt.

## Regeln für das Modell

- Die Hülle muss geschlossen sein. `Raum.pruefe` meldet Lücken, repariert sie aber nicht.
- Reflektoren und Trennwände mit Dicke zeichnen. Eine einzelne Fläche reflektiert nur auf einer
  Seite, die andere schluckt alles.
