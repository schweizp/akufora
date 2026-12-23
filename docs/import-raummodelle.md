# Raummodelle importieren

```python
from raumakustik import Material, lade_obj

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
from raumakustik import lade_skp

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
