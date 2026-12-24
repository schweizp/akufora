# Lautsprecherdaten importieren

## SOFA (AES69)

```
pip install -e "./python[sofa]"
```

```python
from raumakustik import lade_sofa, terzpegel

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
`$RAUMAKUSTIK_DATEN/referenzdaten/aalto_lautsprecher/`.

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
from raumakustik import lade_lautsprecher_csv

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
