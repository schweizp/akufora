# Line-Arrays und Gruppen

[English version](en/line-arrays.md)

Ein Line-Array oder Sub-Array wird als Ganzes angelegt, ausgerichtet und gepegelt. Gerechnet wird mit
jedem Element einzeln, die Richtwirkung des Arrays entsteht aus der phasenrichtigen Summe.

## Line-Array

```python
from dataclasses import replace
from akufora import Benutzerdatenbank, LineArray

box = Benutzerdatenbank().lade_lautsprecher("acme-la8")      # Messdaten eines einzelnen Elements

projekt.gruppen["PA links"] = LineArray(
    box.quelle((0, 0, 0)),
    position_m=(2, 4, 8),                 # vordere Oberkante des obersten Elements
    hoehe_m=0.28,                         # Höhe eines Elements vorne
    splay_grad=[1, 1, 2, 3, 4, 6, 8],     # 8 Elemente, Winkel von oben nach unten
    neigung_grad=-2,                      # oberstes Element, negativ nach unten
    azimut_grad=5,
)
projekt.zeichne_ansicht("array.png", ziellinien=True)          # wohin jedes Element zielt
projekt.zeichne_polar("PA links", "polar.png", baender_hz=[250, 1000, 4000])

# Ändern
projekt.gruppen["PA links"] = replace(projekt.gruppen["PA links"], neigung_grad=-4)
print(projekt.gruppen["PA links"].unterkante_m)                # Höhe der Unterkante
```

| Angabe | Wirkung |
| --- | --- |
| `verstaerkung_db`, `verzoegerung_s`, `invertiert`, `filter` | für das ganze Array, zusätzlich zu den Angaben des Elements |
| `gain_je_element_db` | je Element von oben, zum Beispiel `[0, 0, 0, 0, -1, -2, -3, -4]` |
| `filter_je_element` | je Element eine Liste, etwa Höhen für die Fernzone |
| `erlaubte_splay_grad` | Winkel des Flugwerks, andere lehnt das Programm ab |

Die Elemente berühren sich an den vorderen Kanten. Jedes strahlt aus der Mitte seiner Vorderseite.

## Gruppe, etwa ein Sub-Array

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

Orte und Richtungen gelten im System der Gruppe, x zeigt nach vorne. `position_m` verschiebt sie,
`azimut_grad` dreht sie. Links und rechts besser als zwei Gruppen anlegen.

## Verwenden

- Elemente heißen „PA links 1“ (oben), „PA links 2“ usw. `solo`, `schalte_stumm` und die Auswahl
  `quellen=` nehmen den Namen der Gruppe oder einzelner Elemente.
- Karten und 3D-Ansicht beschriften die Gruppe einmal. Der [Report](report.md) nennt Aufhängung,
  Unterkante und Splay-Winkel.
- `zeichne_ballon`, `zeichne_polar` und `zeichne_richtdiagramm` zeigen die Gruppe in großer Entfernung, gemittelt über die Terz. Im Nahfeld sieht es anders aus, dafür sind Karten und [Schnittebenen](schnittebene.md) da.

## Wie gerechnet wird

| Verfahren | Elemente einer Gruppe | Verschiedene Gruppen und Quellen |
| --- | --- | --- |
| `direktschall`, `reflexionen`, `wellen` | phasenrichtig | phasenrichtig |
| `energie_zeit_kurve` | Direktschall und Spiegelquellen phasenrichtig, der übrige Nachhall mit der Richtwirkung der Gruppe in großer Entfernung | als Energien addiert |
| `impulsantwort` | phasenrichtig, der diffuse Nachhall wie bei `energie_zeit_kurve` | phasenrichtig, Nachhall als Energien |

Deshalb die Elemente nicht einzeln in `projekt.quellen` anlegen: Die `energie_zeit_kurve` würde sie dann
nur als Energien addieren. Bei 8 Elementen fehlen so bis zu 9 dB Direktschall auf der Achse, und C80 und
STI fallen falsch aus.

## Grenzen

- **Messdaten eines einzelnen Elements** sind nötig, mit Phase, wenn vorhanden. Daten des ganzen Arrays
  oder einer Datenblatt-Kurve „8 Elemente“ passen nicht.
- Jedes Element ist eine Punktquelle. Der Schatten der Nachbargehäuse und die Koppelung der Chassis
  fehlen. Näher als etwa eine Elementbreite sind die Werte unbrauchbar.
- Reicht der Abstand der Elemente an eine Wellenlänge heran, entstehen Nebenkeulen. Bei 0,28 m ist das
  ab etwa 1,2 kHz der Fall. Wie stark sie sind, hängt von der Richtcharakteristik des Elements ab: Mit
  `niere` als Ersatz sind sie viel stärker als bei einem echten Element mit Waveguide.
- Lasten und Statik prüft das Programm nicht. Dafür gilt immer die Software des Herstellers.
- `"g"` ([Stärkemaß](publikum.md#größen)) gibt es nur für eine einzelne Quelle.
