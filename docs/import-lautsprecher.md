# Lautsprecherdaten importieren

[English version](en/import-lautsprecher.md)

Einzelne Boxen kommen aus [SOFA](#sofa-aes69) oder [CSV](#csv-eigene-messungen-und-datenblätter), ganze
Anlagen aus EASE Focus über [XLD](#xld-anlagen-aus-ease-focus).

## SOFA (AES69)

```
pip install -e "./python[sofa]"
```

```python
from akufora import lade_sofa, terzpegel

box = lade_sofa("lautsprecher.sofa")
print(box.name, box.lizenz, box.pegel_1m_db)
links = box.quelle((2, 1, 3), azimut_grad=20, elevation_grad=-10)
print(terzpegel([links], [10, 4, 1.2]))
```

Die Quelle funktioniert in allen Verfahren: Direktschall, Spiegelquellen, Ray Tracing und FDTD.

- Gelesen werden Freifeldmessungen mit einem Empfänger je Richtung, als Spektrum
  (`FreeFieldDirectivityTF`) oder als Impulsantwort (`GeneralFIR`). Nötig ist eine volle Kugel; reine
  Horizontal- und Vertikalmessungen reichen nicht. Das Lesen übernimmt
  [sofar](https://pypi.org/project/sofar/) (MIT).
- **Pegel:** SOFA legt nicht fest, was der Zahlenwert 1 bedeutet. Angenommen wird 1 Pa (94 dB), sonst
  `bezugspegel_db` angeben. Der Pegel gilt für das Signal der Messung, nicht für 1 W oder den
  Maximalpegel.
- **Phase:** Sie gilt relativ zur Achse. Gleiche Lautsprecher summieren sich damit richtig. Bei
  verschiedenen Typen fehlt der Unterschied ihrer Phasengänge.
- **Auflösung:** Terzen von 20 Hz bis 10 kHz und 2,5° im Winkel. Außerhalb des gemessenen Bereichs
  (`bereich_hz`) gilt der Randwert.
- Enthält die Datei mehrere Messungen, etwa eine je Einheit eines Mehrwegsystems, muss `messung`
  angegeben werden.

### Fehlerhafte Dateien

Beide bisher geprüften Dateien mit Messdaten hatten Fehler. Nach dem Import daher Pegel und
[Richtcharakteristik ansehen](richtcharakteristik.md).

| Datei | Fehler | Abhilfe |
| --- | --- | --- |
| Genelec 8030B, [Aalto-Universität](https://zenodo.org/records/10255555), CC BY 4.0 | Winkel sind als Meter beschriftet, Azimut im Uhrzeigersinn | Import bricht ab; `positionen=lambda p: p * [-1, 1, 1]` |
| ITA-Dodekaeder (BRAS), [Beispiel der SOFA-Konvention](https://sofacoustics.org/data/examples/), CC BY-SA 4.0 | Imaginärteil fehlt bei Hoch- und Mitteltöner | Import warnt; diese beiden Messungen sind unbrauchbar |

Mit der Korrektur ist der Genelec plausibel: links und rechts gleich, im Bass fast kugelförmig, ab
1 kHz hinten mehr als 10 dB leiser (`test_gemessener_studiomonitor`). Für diesen Test liegt die Datei unter
`$AKUFORA_DATEN/referenzdaten/aalto_lautsprecher/`.

## CSV: eigene Messungen und Datenblätter

Für Messungen mit dem Drehteller oder Tabellen aus einem Datenblatt. Als CSV aus Excel oder LibreOffice
speichern, Trennzeichen Semikolon oder Komma.

```
name;Testbox 12"
hersteller;
herkunft;eigene Messung Saal A, 24.12.2026
lizenz;
version;1
abstand_m;2
azimut_positiv;links
azimut;elevation;125;1000;4000;p125;p1000;p4000
0;0;90,1;92,3;91,0;0;0;0
10;0;90,1;92,0;89,5;0;-2;-9
...
0;10;90,1;92,1;90,2;0;-1;-6
```

```python
from akufora import lade_lautsprecher_csv

box = lade_lautsprecher_csv("testbox.csv")
links = box.quelle((2, 1, 3), azimut_grad=20)
```

**Welche Richtungen?** Eine der beiden Möglichkeiten:

- **Zwei Runden** (üblich mit Drehteller), am besten in Schritten von 5° oder 10°:
  - horizontal: `azimut` 0 bis 350, `elevation` 0
  - vertikal: `azimut` 0, `elevation` 0 bis 350 (90 = oben, 180 = hinten). Dafür die Box auf die Seite
    legen.
- **Volle Kugel:** alle Richtungen, `elevation` -90 bis 90.

Fehlt bei einer Runde eine Hälfte, wird die andere gespiegelt und eine Warnung ausgegeben.

**Angaben und Spalten**

- `name` und `herkunft` sind Pflicht. Dateiname und Importdatum werden automatisch gespeichert.
- `125`, `1000` …: Pegel in dB, Spaltenname ist die Nennfrequenz einer Terz. Fehlende Terzen werden
  interpoliert, außerhalb gilt der Randwert.
- `p125` …: Phase in Grad, wahlweise; späteres Eintreffen ist negativ. Ohne Phase haben alle Richtungen
  dieselbe. Im Hauptabstrahlbereich ist das meist unkritisch, seitlich und hinten stimmt die Summe
  mehrerer Boxen dann nur ungefähr.
- `abstand_m`: Messabstand. Der Pegel wird damit auf 1 m umgerechnet.
- `azimut_positiv`: `links` (gegen den Uhrzeigersinn von oben, Vorgabe) oder `rechts`.
- **Normierte Polardiagramme** (0 dB auf Achse): statt `abstand_m` eine Zeile mit dem Pegel in 1 m in die
  Tabelle, zum Beispiel `pegel_1m;;95;98;101`.

**Genauigkeit mit zwei Runden:** Die Richtungen dazwischen sind geschätzt. Beim Genelec 8030B weicht das
Ergebnis bis 60° neben der Achse in den meisten Terzen um weniger als 1 dB von der vollen Messung ab,
bei 2,5 kHz aber um 3 dB und unter 32 Hz um 1 bis 2 dB (Effektivwert,
`test_zwei_runden_statt_voller_kugel`). Bei Hörnern und Line-Arrays wurde das nicht geprüft; dafür ist
die volle Kugel sicherer.

Tabellen mit Herstellerdaten gehören nach `daten/hersteller/` und nicht ins Repository.

### Tabellen aus dem EASE GLL Viewer

GLL-Dateien liest Akufora nicht. Der GLL Viewer kann aber Pegel und Phase je Richtung als Tabelle ausgeben. Fasst ein
Skript diese Tabellen in einer CSV-Datei mit den folgenden Spalten zusammen, lässt sie sich direkt importieren, in der
Oberfläche und mit `lade_lautsprecher_csv`:

```
meridian_deg,parallel_deg,freq_hz,level_db_1m_2v83,phase_deg
0,0,125,95.2,-138.5
```

- **Richtungen:** volle Kugel in gleichmäßigen Schritten, am besten 5° (höchstens 15°). `parallel_deg` ist der Winkel
  zur Achse, `meridian_deg` der Winkel um die Achse mit 0° = links und 90° = oben. Fehlt eine Richtung oder Frequenz, bricht der
  Import ab.
- **Pegel:** bei 2,83 V auf 1 m umgerechnet. Den Betriebspegel über die Verstärkung der Quelle einstellen.
- **Frequenzen:** Terzen bis 10 kHz, alles andere wird übergangen.
- **Angaben:** Der Name kommt vom Dateinamen. Zeilen wie `name,Testbox` und `hersteller,Beispiel` vor der Tabelle
  gehen vor.

Ob Hersteller und AFMG diese Nutzung erlauben, vorher klären. Die Daten nicht weitergeben.

## Gehäuse und 3D-Modelle

Maße und Modell eines Gehäuses dienen nur der Darstellung. Im Programm:
[Gehäuse und 3D-Modell](oberflaeche.md#gehäuse-und-3d-modell-eines-lautsprechers). In Python:

```python
from akufora.gehaeuse import Gehaeuse

projekt.setze_gehaeuse(box, Gehaeuse((0.28, 0.30, 0.50)))  # Tiefe, Breite, Höhe in m
```

Für viele Lautsprecher zugleich liest der [Sammelimport](oberflaeche.md#lautsprecher-und-materialien-sammeln) je Box eine
JSON-Datei. Längen in m, z nach oben, vorne ist −y:

| Feld | Inhalt |
| --- | --- |
| `datei` | Name der Quelldatei; Pflicht. Ihr Name ohne Endung wird mit dem der importierten Messdatei verglichen |
| `hersteller`, `system`, `name` | Angaben zur Box; `name` entscheidet, wenn eine Quelldatei mehrere Boxen enthält |
| `masse_mm` | `breite`, `hoehe`, `tiefe` in mm; gilt, wenn das Modell fehlt |
| `bezugspunkt_m` | Bezugspunkt der Messung; darf fehlen |
| `punkte_m` | Ecken des Modells; darf leer sein |
| `flaechen`, `kanten` | Nummern der Ecken ab 0, je Fläche mindestens drei, je Kante zwei |
| `quellen` | Schallquellen; Teile ohne Quellen, etwa Rahmen, treten beim Zuordnen zurück |

- **Nur Kanten:** Ohne Flächen legt Akufora um jedes zusammenhängende Teil eine Hülle. Vertiefungen wie Hornmünder sind dann
  zugedeckt, ihre Kanten bleiben sichtbar.
- **Zuordnung:** Nur eindeutige Treffer werden übernommen, der Rest steht am Ende in der Liste. Eine Messung mit „geneigt“
  im Namen bekommt das ungedrehte Gehäuse.
- **Weitergabe:** Modelle von Herstellern liegen in der Projektdatei. Vor dem Weitergeben klären, ob das erlaubt ist.

## XLD: Anlagen aus EASE Focus

XLD überträgt die ganze Anlage: Ort, Ausrichtung, Delay, Gain und EQ jeder Box. Messdaten sind nicht
enthalten, nur der Name des Modells. Die Daten der Boxen kommen deshalb aus einer SOFA- oder CSV-Datei.
In der [Desktop-Oberfläche](oberflaeche.md#anlagen-aus-ease-focus-xld) führt ein Dialog durch den Import.

```python
from akufora import lade_lautsprecher_csv, lade_sofa, lies_xld

for e in lies_xld("theater.xld"):                       # Was steht in der Datei?
    print(e.name, e.modell, e.position_m, e.azimut_grad)

boxen = {"al-4": lade_sofa("topteil.sofa"), "Dual-18": lade_lautsprecher_csv("sub.csv")}
projekt.importiere_xld("theater.xld", boxen, ursprung_m=(0, 0, 0), drehung_grad=0)
projekt.zeichne_ansicht("anlage.png")                   # Lage und Ausrichtung prüfen
```

- `boxen` ordnet jedem Modellnamen Daten zu. Möglich ist auch eine Quelle als Vorlage, etwa
  `Quelle((0, 0, 0))` für eine Kugel, oder ein `LineArray`. `None` lässt das Modell aus.
- **Lage im Raum:** `ursprung_m` ist der Punkt der Datei, der im Raummodell der Nullpunkt wird. Danach dreht
  `drehung_grad` die Anlage um diesen Punkt, von oben gesehen gegen den Uhrzeigersinn.
- **Achsen:** 0° zeigt in der Datei nach −y, 90° nach +x. So steht es im
  [EASE-5-Handbuch](https://www.afmg.eu/sites/default/files/2023-09/EASE_5-SE_UsersGuide.pdf), und dazu passt
  die [Beispieldatei von AFMG](https://www.afmg.eu/en/node/1061), ein Export aus EASE Focus 3. Ein Azimut
  von 0° in diesem Programm ist +x.
- **Pegel:** XLD nennt Gain und EQ relativ zum **Maximalpegel** der Box. Der absolute Pegel stimmt nur, wenn
  `pegel_1m_db` der Box auch der Maximalpegel ist. Sonst stimmen nur die Unterschiede zwischen Boxen desselben
  Modells.
- **EQ:** 21 Terzen von 100 Hz bis 10 kHz. Darunter gilt der Wert bei 100 Hz weiter; die Trennung zum Sub
  gehört in die Vorlage (`Quelle` mit `Hochpass`). Die Phase des EQ steht nicht in der Datei, angenommen ist
  ein Minimalphasenfilter.
- **Line-Arrays** stehen in XLD nur als ein Eintrag, ohne Zahl der Elemente und Splay-Winkel. Diese in einem
  `LineArray` als Vorlage eintragen, siehe [Line-Arrays](line-arrays.md). Der Bezugspunkt des Arrays in EASE
  Focus hängt vom Modell ab und kann von der vorderen Oberkante abweichen: in der 3D-Ansicht nachmessen.
- **Gedrehte Boxen:** Der Drehsinn um die Hauptachse ist nicht dokumentiert. Bei Boxen mit Drehung warnt das
  Programm, bitte die Ausrichtung prüfen.
- Vorhandene Quellen gleichen Namens überschreibt nur `ersetzen=True`.

Geprüft mit der Beispieldatei von AFMG und selbst geschriebenen Dateien. In der Beispieldatei sind Delay, EQ
und Drehung überall null oder flach.
