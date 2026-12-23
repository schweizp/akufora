# Raummodelle als OBJ importieren

```python
from raumakustik import Material, lade_obj

raum = lade_obj("saal.obj", {"Putz": Material("Putz", 0.03), "Boden": Material("Boden", 0.1)})
print(raum.pruefe())  # leere Liste: Hülle ist geschlossen
```

Die Namen links sind die Materialnamen aus dem 3D-Programm. Fehlt eine Zuordnung, nennt die
Fehlermeldung alle fehlenden Namen.

## Export aus SketchUp

Datei > Exportieren > 3D-Modell > OBJ, dann unter „Optionen“:

| Option | Einstellung |
| --- | --- |
| Einheit | Meter (sonst `einheit_m` angeben, z. B. `0.001` für Millimeter) |
| Alle Flächen triangulieren | an |
| Zweiseitige Flächen exportieren | **aus** (sonst liegt jede Fläche doppelt) |
| YZ-Koordinaten vertauschen | aus (sonst `y_oben=True` angeben) |

## Was der Import erledigt

- Normalen zur Luft hin ausrichten. Der Teil mit dem größten Volumen gilt als Raumhülle, alle davon
  getrennten Teile gelten als Körper im Raum (Säulen, Reflektoren).
- Ebene Dreiecke gleichen Materials zu einer Fläche zusammenfassen, auch mit Löchern.
- Punkte im Abstand bis 0,1 mm verbinden.

## Regeln für das Modell

- Die Hülle muss geschlossen sein. `Raum.pruefe` meldet Lücken, repariert sie aber nicht.
- Stößt eine Fläche mitten an eine andere, muss die Kante dort geteilt sein. In SketchUp geschieht
  das von selbst, außer zwischen getrennten Gruppen und Komponenten: diese vorher auflösen.
- Reflektoren und Trennwände mit Dicke zeichnen. Eine einzelne Fläche reflektiert nur auf einer
  Seite, die andere schluckt alles.
