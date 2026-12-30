# Säle ohne 3D-Modell bauen

[English version](en/baukasten.md)

Im Fenster geht das ohne Python, auch mit freiem Grundriss: [*Datei → Saal bauen*](oberflaeche.md#einen-saal-ohne-3d-modell-bauen).

Für Säle, zu denen es nur einen Grundriss, einen Schnitt oder ein eigenes Aufmaß gibt:

```
pip install --only-final=:all: -e "./python[baukasten]"
```

[Warum `--only-final`?](../README.md#pakete-installieren)

```python
from akufora import Dach, Material, Projekt, Saal, rechteck

putz, parkett = Material("Putz", 0.03, 0.1), Material("Parkett", 0.07, 0.1)
decke, holz = Material("Akustikdecke", 0.35, 0.2), Material("Holz", 0.1, 0.2)
vorhang, publikum = Material("Vorhang", 0.45, 0.3), Material("Publikum", 0.75, 0.6)

# 28 x 16 m, Satteldach: Traufe 8 m, First 10,5 m
saal = Saal(rechteck(0, 0, 28, 16), Dach(8, 10.5), boden=parkett, waende=putz, decke=decke)

# Bühnenhaus hinter einem Portal in der 40 cm dicken Wand
saal.anbau("Portal", rechteck(-0.4, 3, 0.4, 10), 6)
saal.anbau("Bühnenhaus", rechteck(-10.4, 0, 10, 16), 14, waende=vorhang)
saal.buehne(rechteck(-10.4, 3, 12.4, 10), 1.0, holz)

# Rang von 3,5 m vorn auf 5 m hinten, mit Brüstung, auf zwei Stützen
saal.rang("Rang", rechteck(20, 0, 8, 16), (3.5, 5), 0.35, holz, boden=publikum, bruestung_m=0.8)
for nr, y in enumerate((4, 12), 1):
    saal.stuetze(f"Stütze {nr}", (21, y), 0.4, putz, oben_m=3.6, rund=True)

saal.wandfeld("Tür", 1, 24, 26, 0, 2.2, holz)      # Wand 1, 24 bis 26 m, 0 bis 2,2 m hoch
saal.bodenfeld("Publikum", rechteck(5, 2, 20, 12), publikum)

projekt = Projekt("Stadthalle", raum=saal.raum())
```

Die Zahlen für die Materialien sind Beispiele, echte stehen in der
[Materialdatenbank](materialien.md).

## Maße und Wände

- Alle Maße in Metern, x und y im Grundriss, z nach oben. Der Saalboden liegt bei z = 0.
- Der Grundriss läuft von oben gesehen **gegen den Uhrzeigersinn**. Wand 1 liegt zwischen der ersten und
  der zweiten Ecke. Bei `rechteck` ist das die Seite mit dem kleinsten y, danach geht es reihum weiter.
- `rechteck(x, y, laenge, breite, drehung_grad)` ist eine Abkürzung. Jede andere Form ist eine Liste von
  Ecken `[(x, y), …]`. Runde Wände mit kurzen geraden Stücken annähern.
- Gibt es einen CAD-Plan, übernimmt ihn das Fenster ([Anleitung](oberflaeche.md#grundriss-aus-einem-dxf-plan)).
  In Python liefert `dxf_grundrisse` die Ecken, siehe
  [Grundrisse aus DXF](import-raummodelle.md#grundrisse-aus-einem-2d-plan).
- Winkel (`richtung_grad`): 0 ist die x-Achse, 90 die y-Achse. Beim Dach ist es die Richtung quer zum First,
  bei Rang und Tribüne die Richtung, in der sie ansteigen.

## Teile

| Aufruf | Wirkung |
| --- | --- |
| `anbau` | Weiterer Raumteil. Wo er andere berührt, ist die Wand offen. `unten_m=-2` für einen Orchestergraben |
| `koerper` | Fester Körper mit senkrechten Seiten; Ober- und Unterseite waagrecht oder schräg (`(vorn, hinten)`) |
| `buehne`, `rang`, `stuetze` | Fertige Vorlagen auf Grundlage von `koerper` |
| `wandfeld`, `bodenfeld` | Anderes Material auf einem Teil einer Fläche; spätere Felder überdecken frühere |

- Eine ansteigende Tribüne:
  `saal.koerper("Tribüne", rechteck(14, 0, 6, 12), 0, (0, 2), holz, oben=publikum)`.
- Felder gehen auch auf Anbauten und Körper: `saal.bodenfeld("Teppich", …, teil="Buehne")`. Auf die Decke mit
  `seite="Decke"`.
- Körper an schrägen Wänden lieber über die Wand hinausragen lassen, als eine schmale Fuge zu riskieren.
  Was außerhalb liegt, zählt nicht.

## Gut zu wissen

- `saal.raum()` prüft, ob die Hülle geschlossen ist, und meldet Anbauten ohne Verbindung. Trennen Körper
  einen Teil des Raums ganz ab, erscheint eine Warnung, und gerechnet wird nur mit dem größten Teil.
- Stufen werden nicht nachgebildet. Ihre Wirkung gehört in den Streugrad des Materials.
- Die Projektdatei speichert den fertigen Raum, nicht die einzelnen Teile. Für spätere Änderungen das
  Skript aufheben.
- Hörplätze und Publikumsflächen für Karten werden getrennt [im Projekt angelegt](publikum.md). Das
  Feld „Publikum“ bestimmt nur die Absorption.

Geprüft gegen Formeln für Volumen und Flächen sowie mit rund 7.000 zufälligen Sälen (gedreht, konkav,
mit Dach, Rang und Stützen): Alle Hüllen waren geschlossen.
