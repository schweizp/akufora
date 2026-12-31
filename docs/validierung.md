# Validierung mit gemessenen Räumen

Stand: 29.12.2026. Analytische Fälle und der Vergleich mit pyroomacoustics stehen in den Tests
unter `python/tests`.

## Räume aus BRAS

Quelle: Aspöck et al., [BRAS – Benchmark for Room Acoustical Simulation](https://doi.org/10.14279/depositonce-6726.3),
Version 3, 2020, CC BY-SA 4.0. Mittel über 2 Quellen- und 5 Mikrofonpositionen. „Initial“ sind
unabhängig bestimmte Materialdaten, „fitted“ wurden von BRAS mit der Eyring-Formel an die gemessene
Nachhallzeit angepasst und belegen deshalb keine eigenständige Vorhersage.

Mittlere Abweichung von 500 Hz bis 8 kHz (alle Terzen), Ziel laut Pflichtenheft: T30 5 %, C80 1 dB:

| Raum | Materialsatz | T20 | EDT | C80 |
| --- | --- | --- | --- | --- |
| CR2 | initial | 14,6 % (zu kurz) | 16,3 % | 1,3 dB |
| CR2 | fitted | **4,9 %** (zu lang) | 3,8 % | 0,4 dB |
| CR3 | initial | 14,8 % (tief zu lang, hoch zu kurz) | 13,9 % | 1,1 dB |
| CR3 | fitted | 16,7 % (zu lang) | 12,0 % | 0,7 dB |
| CR4 | initial | 16,8 % (meist zu kurz) | 20,2 % | 2,2 dB |
| CR4 | fitted | 13,6 % (zu lang) | 11,5 % | 0,8 dB |

### CR2: Seminarraum, 146 m³ (3.000 Strahlen je Terzband)

| Terz | T20 Messung | T20 initial | T20 fitted | C80 Messung | C80 initial | C80 fitted |
| --- | --- | --- | --- | --- | --- | --- |
| 500 Hz | 2,01 s | 1,89 s | 2,20 s | −1,9 dB | −0,7 dB | −1,5 dB |
| 1 kHz | 1,94 s | 1,82 s | 2,07 s | −0,2 dB | −0,4 dB | −1,2 dB |
| 2 kHz | 1,72 s | 1,56 s | 1,79 s | −0,3 dB | 0,4 dB | −0,5 dB |
| 4 kHz | 1,60 s | 1,19 s | 1,64 s | 0,2 dB | 2,1 dB | 0,1 dB |
| 8 kHz | 0,93 s | 0,68 s | 0,94 s | 3,8 dB | 6,5 dB | 3,8 dB |

### CR3: Kleiner Saal, Konzerthaus Berlin, 2.350 m³, mit Dachraum 3.331 m³ (2.000 Strahlen)

| Terz | T20 Messung | T20 initial | T20 fitted | C80 Messung | C80 initial | C80 fitted |
| --- | --- | --- | --- | --- | --- | --- |
| 500 Hz | 1,26 s | 1,86 s | 1,59 s | 1,7 dB | −0,3 dB | 0,9 dB |
| 1 kHz | 1,34 s | 1,45 s | 1,64 s | 1,9 dB | 1,3 dB | 0,6 dB |
| 2 kHz | 1,32 s | 1,15 s | 1,52 s | 1,4 dB | 2,9 dB | 0,8 dB |
| 4 kHz | 1,05 s | 1,04 s | 1,14 s | 2,8 dB | 3,3 dB | 2,6 dB |
| 8 kHz | 0,72 s | 0,61 s | 0,75 s | 6,5 dB | 7,6 dB | 5,9 dB |

### CR4: Audimax der TU Berlin, 8.657 m³ (2.000 Strahlen je Terzband)

| Terz | T20 Messung | T20 initial | T20 fitted | C80 Messung | C80 initial | C80 fitted |
| --- | --- | --- | --- | --- | --- | --- |
| 500 Hz | 2,05 s | 2,25 s | 2,41 s | 0,8 dB | −0,8 dB | −1,1 dB |
| 1 kHz | 2,15 s | 2,13 s | 2,63 s | −1,2 dB | 0,1 dB | −1,5 dB |
| 2 kHz | 1,89 s | 1,28 s | 2,14 s | −0,5 dB | 2,7 dB | −0,4 dB |
| 4 kHz | 1,41 s | 1,10 s | 1,53 s | 1,7 dB | 4,3 dB | 1,1 dB |
| 8 kHz | 0,82 s | 0,65 s | 0,90 s | 5,4 dB | 9,2 dB | 5,4 dB |

### Einordnung

- CR2 erreicht mit „fitted“ das Ziel für T20 im Mittel, einzelne Terzen weichen bis 10 % ab.
- Mit „fitted“ ist der Nachhall in allen drei Räumen zu lang, in CR3 und CR4 deutlich. Das liegt
  **nicht am Ray Tracing**: pyroomacoustics kommt zum selben Ergebnis (siehe Gegenrechnung). BRAS hat
  die Daten so angepasst, dass die Eyring-Formel die Messung trifft. Eyring setzt ein diffuses
  Schallfeld voraus und liefert in diesen Räumen zu kurze Zeiten. Für Ray Tracing sind die
  angepassten Absorptionsgrade daher zu niedrig.
- T20 schwankt in CR3 bei 2.000 bis 3.000 Strahlen um einige Prozent je Lauf.
- Mit „initial“ klingen CR2 und CR4 in den Höhen zu kurz. Hier überwiegt die Unsicherheit der
  Materialdaten.
- Bis 250 Hz wird CR2 mit FDTD gerechnet, siehe „Bassbereich in CR2“.

### Bassbereich in CR2 mit FDTD (50 bis 250 Hz)

14 Gitterpunkte je Wellenlänge, Mittel über 2 Quellen- und 5 Mikrofonpositionen
(`validierung/bras_bass.py`). Unter 50 Hz reicht der Störabstand der Messung nicht. „Pegel“
vergleicht den Terzpegel je Position, bezogen auf das Mittel aller zehn Positionen (Satz „fitted“).

| Terz | T20 Messung | T20 initial | T20 fitted | Pegelfehler | Korrelation |
| --- | --- | --- | --- | --- | --- |
| 50 Hz | 1,57 s | 3,83 s | 2,07 s | 1,9 dB | 0,94 |
| 63 Hz | 1,64 s | 3,73 s | 2,03 s | 0,8 dB | 0,96 |
| 80 Hz | 1,26 s | 3,66 s | 1,59 s | 3,7 dB | 0,44 |
| 100 Hz | 1,34 s | 3,40 s | 1,62 s | 2,9 dB | 0,49 |
| 125 Hz | 1,47 s | 2,95 s | 1,79 s | 1,3 dB | 0,74 |
| 160 Hz | 1,24 s | 2,58 s | 1,53 s | 1,4 dB | 0,56 |
| 200 Hz | 1,36 s | 1,94 s | 1,50 s | 2,8 dB | −0,04 |
| 250 Hz | 1,35 s | 1,54 s | 1,42 s | 1,2 dB | 0,51 |

- **Das Ziel von 5 % wird im Bass nicht erreicht.** T20 ist mit „fitted“ im Mittel 20 % zu lang
  (5 bis 32 %), mit „initial“ rund doppelt so lang wie gemessen. Die Ursache sind die
  Absorptionsgrade, nicht die FDTD (nächster Abschnitt).
- Bei 50 und 63 Hz folgt die Pegelverteilung im Raum der Messung gut, darüber nur mäßig, bei 200 Hz
  gar nicht.
- Die berechneten Resonanzen liegen rund 1 % zu tief (40 bis 175 Hz). Mit den früheren
  Treppenstufen war das bei 14 bis 20 Punkten je Wellenlänge gleich, und mit geschnittenen
  Randzellen bleibt es bei 0,75 bis 1,25 %. Ein Gitterfehler ist also unwahrscheinlich.
- Ungeklärt sind die Ursache dieser Verschiebung und die Abweichungen bei 80, 100 und 200 Hz.
  Mitschwingende Wände erklären sie nach heutigem Stand nicht (nächster Abschnitt). Zu
  Maßen und Positionen siehe „Maße und Positionen in CR2“. Auch der Übergang vom Subwoofer zum
  Mitteltöner bei 177 Hz erklärt sie nicht („Pegelfehler bei 80, 100 und 200 Hz“).

### Warum der Nachhall im Bass länger ist als nach Sabine

Dämpft die FDTD zu wenig? Für einen Quader mit absorbierenden Wänden gibt es eine exakte Lösung über
gedämpfte Raummoden, ohne Gitter (`validierung/quadermoden.py`). T20, Mittel über 5 Punkte, FDTD mit
8 Punkten je Wellenlänge bei 250 Hz:

| Raum, Absorptionsgrad | Sabine | Ray Tracing | Rechnung | 31,5 Hz | 50 Hz | 80 Hz | 125 Hz | 200 Hz |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8,4 × 6,7 × 2,6 m, überall 0,06 | 2,05 s | 2,11 s | exakt | 2,74 s | 2,82 s | 2,93 s | 3,07 s | 2,46 s |
| | | | FDTD | 2,74 s | 2,82 s | 2,96 s | 3,00 s | 2,57 s |
| 18 × 12 × 6 m, überall 0,12 | 2,20 s | 2,19 s | exakt | 2,84 s | 3,07 s | 2,68 s | 2,65 s | 2,34 s |
| | | | FDTD | 2,84 s | 3,09 s | 2,64 s | 2,51 s | 2,33 s |
| 18 × 12 × 6 m, Boden 0,5, sonst 0,06 | 1,46 s | 2,13 s | exakt | 1,91 s | 1,83 s | 1,90 s | 1,89 s | 2,35 s |
| | | | FDTD | 1,91 s | 1,83 s | 1,89 s | 1,71 s | 2,10 s |

- **Die FDTD dämpft richtig:** Bis 100 Hz weicht T20 höchstens 2 % von der exakten Lösung ab. Darüber
  sind es bei diesem groben Gitter bis 11 %. `test_fdtd_mit_absorbierenden_waenden` prüft das
  Schallfeld bis 100 Hz auf 4 %.
- **Der Unterschied zu Sabine ist physikalisch.** Eine Mode, die an einem Wandpaar nur entlangläuft,
  verliert dort halb so viel Energie wie eine, die darauf trifft. Bei wenigen Moden je Terz bestimmen
  diese langsamen den Nachhall. In gleichmäßig absorbierenden Quadern sind es 7 bis 56 %.
- In echten Sälen mit schrägen Wänden, Einbauten und Streuung fällt der Unterschied vermutlich kleiner
  aus. Quader sind der ungünstigste Fall.

**Folge für CR2:** Mit „fitted“ ergibt die Eyring-Formel in allen acht Terzen von 50 bis 250 Hz die
gemessene T20 (Verhältnis 0,96 bis 1,02). BRAS hat die Absorptionsgrade genau so aus der Messung
zurückgerechnet. Eine richtige Wellenrechnung muss mit ihnen länger nachhallen. Die unabhängigen Werte
„initial“ sind dagegen zu niedrig: Schon Eyring liegt mit ihnen von 50 bis 160 Hz 75 bis 135 % über
der Messung.

- CR2 taugt deshalb nicht als Nachweis für die Nachhallzeit im Bass, weder für noch gegen die FDTD.
  Dafür braucht es Messdaten mit unabhängig bestimmten Absorptionsgraden oder denselben Raum in
  mehreren Zuständen.
- Absorptionsgrade, die mit Sabine oder Eyring aus einer gemessenen Nachhallzeit stammen, sind für die
  Wellenrechnung im Bass zu niedrig.

### Frequenzabhängiger Absorptionsgrad in der FDTD

Die Tabelle oben braucht je Terz eine eigene Rechnung. Ohne diesen Umweg folgen die Wände dem
Absorptionsgrad über der Frequenz: ein reeller Leitwert und parallel dazu gedämpfte Resonanzkreise
im Terzabstand (`wandadmittanz`). T20 in CR2, 14 Punkte je Wellenlänge
(`validierung/bras_bass.py`, mit `gemeinsam`):

| Terz | Messung | initial: je Terz / gemeinsam | fitted: je Terz / gemeinsam |
| --- | --- | --- | --- |
| 50 Hz | 1,57 s | 3,83 / 4,02 s | 2,07 / 2,21 s |
| 63 Hz | 1,64 s | 3,73 / 3,65 s | 2,03 / 1,95 s |
| 80 Hz | 1,26 s | 3,66 / 3,56 s | 1,59 / 1,62 s |
| 100 Hz | 1,34 s | 3,40 / 3,40 s | 1,62 / 1,68 s |
| 125 Hz | 1,47 s | 2,95 / 2,97 s | 1,79 / 1,77 s |
| 160 Hz | 1,24 s | 2,58 / 2,61 s | 1,53 / 1,58 s |
| 200 Hz | 1,36 s | 1,94 / 2,03 s | 1,50 / 1,51 s |
| 250 Hz | 1,35 s | 1,54 / 1,60 s | 1,42 / 1,42 s |

- Beide Wege stimmen auf höchstens 7 % überein. Der Abstand zur Messung ändert sich kaum („fitted“:
  im Mittel 22 statt 20 % zu lang). Er liegt also nicht an der Art der Rechnung.
- Der Absorptionsgrad der Wände wird auf wenige Prozent getroffen. Ausnahme ist die Decke: Er fällt
  dort in einer Terz fast auf 0 (0,004 bzw. 0,007 bei 63 Hz), die Rechnung bleibt um bis zu 0,008 darüber.
- Der Absorptionsgrad sagt nichts über die Phase der Reflexion. Die Rechnung wählt einen kleinen
  Blindanteil; er kann Resonanzen leicht verschieben.
- Eine Rechnung dauert in CR2 rund 2,5-mal so lang wie mit festem Absorptionsgrad, ersetzt aber acht.
  In größeren Räumen ist der Aufschlag kleiner, weil es je Luftzelle weniger Wandzellen gibt.

### Mitschwingende Decke und Fenster in CR2

Die FDTD kann Wände als Masse, Feder und Dämpfer rechnen (`Schwinger` am Material); der angegebene
Absorptionsgrad bleibt dabei erhalten. BRAS nennt für CR2 weder Masse noch Aufbau der Decke, die
Fälle sind deshalb **Annahmen** (`validierung/bras_wand.py`, „fitted“, 14 Punkte je Wellenlänge).
„Versatz“ gibt an, um wie viel die berechneten Moden zu tief liegen, r die Korrelation der Spektren
mit der Messung nach / ohne Ausgleich des Versatzes.

| Fall | 40–75 Hz: Versatz, r | 70–115 Hz: Versatz, r | 110–175 Hz: Versatz, r |
| --- | --- | --- | --- |
| starr | 1,00 %, 0,89 / 0,86 | 1,25 %, 0,56 / 0,46 | 0,75 %, 0,44 / 0,37 |
| Fenster 20 kg/m², 20 Hz | 0,75 %, 0,88 / 0,87 | 1,00 %, 0,56 / 0,49 | 0,50 %, 0,45 / 0,39 |
| Decke 20 kg/m², 30 Hz | −0,50 %, 0,86 / 0,85 | 0,50 %, 0,57 / 0,54 | 0,25 %, 0,45 / 0,43 |
| Decke 10 kg/m², 30 Hz | −1,75 %, 0,80 / 0,75 | 0,25 %, 0,58 / 0,58 | 0,00 %, 0,44 / 0,44 |
| Decke 10 kg/m², 80 Hz | 4,00 %, 0,81 / 0,60 | −1,25 %, 0,39 / 0,33 | −0,25 %, 0,42 / 0,40 |

- Eine Masse verschiebt tiefe Moden viel stärker als hohe. Der beobachtete Versatz ist dagegen in
  allen Bereichen fast gleich. Keine der Decken passt überall.
- Eine gleichmäßige Stauchung um rund 1 % passt mindestens gleich gut (r nach Ausgleich, Zeile
  „starr“). Das deutet eher auf Maße oder Schallgeschwindigkeit hin. Für diese allein müsste die Luft
  rund 6 °C wärmer gewesen sein als die gemessenen 19,5 °C.
- Leichte Decken (bis 10 kg/m²) verschlechtern die gut getroffenen Moden unter 75 Hz deutlich.
  Für CR2 bleiben die Wände deshalb starr. Ausgeschlossen ist ein kleinerer Beitrag von Fenstern
  oder einer schweren Decke nicht.

### Maße und Positionen in CR2

`validierung/bras_masse.py`. Unsere Positionen und das Volumen entsprechen den Angaben von BRAS.

**Direktschall**, gemessener Weg minus Abstand im Modell:

| | MP1 | MP2 | MP3 | MP4 | MP5 |
| --- | --- | --- | --- | --- | --- |
| Quelle 1 | 9 cm | **−12 cm** | −5 cm | 7 cm | 8 cm |
| Quelle 2 | 16 cm | **32 cm** | −4 cm | 12 cm | 9 cm |

- Ein gemeinsamer Versatz von rund 10 cm ist unkritisch (Größe der Quelle, Ablesung der Ankunft).
- MP2 passt nicht zur angegebenen Position. Es stand der Messung nach rund 25 cm näher an Quelle 1
  (kleineres y); das Schallfeld von 70 bis 175 Hz weist in dieselbe Richtung. MP3 ist auffällig,
  aus zwei Quellen aber nicht sicher zu orten.

**Raummaße**, FDTD mit verkleinertem Raum (Versatz und r wie oben, r nach / ohne Ausgleich):

| Raum | 40–75 Hz | 70–115 Hz | 110–175 Hz |
| --- | --- | --- | --- |
| wie BRAS | 1,00 %, 0,89 / 0,86 | 1,25 %, 0,56 / 0,46 | 0,75 %, 0,44 / 0,37 |
| nur x −1,2 % | 0,75 %, 0,91 / 0,89 | 0,50 %, 0,52 / 0,50 | 0,50 %, 0,43 / 0,40 |
| nur y −1,2 % | 0,75 %, 0,87 / 0,86 | 0,75 %, 0,56 / 0,53 | 0,25 %, 0,41 / 0,40 |
| nur z −1,2 % | 0,50 %, 0,88 / 0,87 | 1,00 %, 0,57 / 0,49 | 0,25 %, 0,41 / 0,40 |
| alle −1,2 % | −0,25 %, 0,89 / 0,89 | −0,25 %, 0,58 / 0,58 | −0,50 %, 0,46 / 0,41 |

- Kein einzelnes falsches Maß erklärt den Versatz, erst eine Verkleinerung in allen drei Richtungen.
- Resonanzen hängen nur von Maß durch Schallgeschwindigkeit ab. 1,2 % kleinere Maße (3,5 cm in der
  Höhe, 10 cm in der Länge) und 7 °C wärmere Luft sind deshalb nicht zu unterscheiden. Beides
  widerspricht den Angaben von BRAS (Laservermessung auf Millimeter, 19,5 °C). Die Ursache bleibt offen.
- Die FDTD scheidet aus: Eine getrennte Eigenwertrechnung mit harten Wänden ergab dieselben
  Resonanzen auf 0,5 % (40,1 / 57,5 / 61,4 / 65,6 Hz gegen 40,3 / 57,8 / 61,5 / 65,8 Hz).
- Auch im verkleinerten Raum bleibt die Pegelverteilung bei 80 Hz schlecht (Korrelation 0,5).

Modell und Positionen bleiben unverändert wie von BRAS angegeben, sonst wäre der Vergleich nicht
mehr unabhängig.

### Pegelfehler bei 80, 100 und 200 Hz

**Übergang vom Subwoofer zum Mitteltöner** (`validierung/bras_weiche.py`, „fitted“, 14 Punkte je
Wellenlänge). Pegelfehler und Korrelation wie in der Tabelle „Bassbereich“. BRAS nennt nur die
Übergangsfrequenz, die Weiche (Linkwitz-Riley, 4. Ordnung) ist eine Annahme:

| Rechnung | 125 Hz | 160 Hz | 200 Hz | 250 Hz |
| --- | --- | --- | --- | --- |
| harter Wechsel bei 177 Hz | 1,4 dB, 0,70 | 1,4 dB, 0,58 | 2,7 dB, 0,04 | 1,1 dB, 0,52 |
| Weiche, gleiche Phase | 1,5 dB, 0,62 | 1,5 dB, 0,55 | 2,8 dB, −0,19 | 1,2 dB, 0,45 |
| Weiche, verpolt | 1,3 dB, 0,73 | 1,3 dB, 0,62 | 2,3 dB, 0,40 | 1,3 dB, 0,45 |

- **Der Übergang erklärt den Fehler bei 200 Hz nicht.** Die verpolte Summe ist nur scheinbar besser: Passt man
  Phase und Pegelverhältnis der Einheiten an einer Quelle an, bleibt der Fehler an der anderen gleich oder
  steigt (2,7 statt 2,7 dB und 2,3 statt 2,1 dB). `bras_bass.py` behält deshalb den harten Wechsel.

**Ungenaue Positionen** (`validierung/bras_positionen.py`, 12 Punkte je Wellenlänge): Quelle und Mikrofone
zufällig versetzt, verglichen mit der Rechnung an den angegebenen Positionen. „Erreichbar“ ist der Fehler,
den 95 % der Fälle bei 10 cm Standardabweichung je Achse nicht überschreiten:

| | 50 Hz | 63 Hz | 80 Hz | 100 Hz | 125 Hz | 160 Hz | 200 Hz | 250 Hz |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fehler gegen die Messung | 2,0 dB | 0,8 dB | **3,7 dB** | **3,0 dB** | 1,4 dB | 1,4 dB | **2,5 dB** | 1,2 dB |
| erreichbar durch 10 cm Versatz | 2,4 dB | 2,7 dB | 2,0 dB | 1,5 dB | 1,2 dB | 2,3 dB | 1,8 dB | 1,5 dB |

- **Bei 50, 63, 160 und 250 Hz genügen Positionsfehler dieser Größe als Erklärung,** bei 125 Hz knapp nicht.
  Der gemessene Direktschall lässt sie zu (Tabelle oben). Ein Beweis ist das nicht.
- **Bei 80, 100 und 200 Hz reicht das nicht.** Dort weicht das Modell selbst vom Raum ab:
  - 80 Hz: Quelle 1 ist im Mittel 2,8 dB zu laut, Quelle 2 ebenso viel zu leise. Quelle 2 hat ihre
    stärkste Resonanz in der Messung bei rund 85 Hz, in der Rechnung bei rund 82 Hz. Das ist mehr als der
    allgemeine Versatz von 1 %.
  - 100 Hz: Gemessen unterscheiden sich die Plätze viel stärker (3,3 dB Standardabweichung) als gerechnet
    (0,6 dB). Resonanzen zwischen 102 und 110 Hz sind in der Rechnung deutlich stärker.
  - Der Materialsatz „initial“ zeigt dasselbe Muster. Am Betrag der Absorption liegt es also nicht.
- Vermutlich fehlt dem Modell etwas, das einzelne Resonanzen verstimmt, etwa Einbauten oder schwingende
  Bauteile. Aus den veröffentlichten Angaben lässt sich das nicht entscheiden.

### Welche Eingangsdaten im Bass zählen

`validierung/bass_eingangsdaten.py` ändert jede Angabe einzeln und vergleicht mit der unveränderten Rechnung:
in CR2 („fitted“, 50 bis 160 Hz) und in einem gerechneten Saal mit 1.500 m³, Bühne und Rang (50 bis
125 Hz). Je 2 Quellen und 5 Mikrofone, FDTD mit 12 Punkten je Wellenlänge. T20 ist über die Positionen
gemittelt, der Terzpegel gilt je Position; angegeben sind Effektivwerte über die Terzen.

| Änderung | T20 in CR2 | T20 im Saal | Pegel in CR2 | Pegel im Saal |
| --- | --- | --- | --- | --- |
| Rechenrauschen (Gitter 1 % feiner) | 0,9 % | 0,5 % | 0,2 dB | 0,05 dB |
| alle Absorptionsgrade +30 % | **24 %** | **25 %** | 1,1 dB | 1,6 dB |
| wichtigstes Material +30 % (Beton bzw. Holz) | 11 % | 18 % | 0,5 dB | 1,2 dB |
| gleiche Absorption, überall gleich verteilt | 5 % | 5 % | 0,3 dB | 0,4 dB |
| ein Raummaß +1 % | 4 bis 7 % | 5 bis 6 % | 0,5 bis 0,7 dB | 0,4 bis 0,6 dB |
| Luft 3 °C wärmer | 2 % | 2 % | 0,4 dB | 0,2 dB |
| Quelle 10 cm verschoben | 1 % | 0,5 bis 1,4 % | **0,6 bis 0,9 dB** | 0,3 bis 0,4 dB |
| Mikrofone 10 cm waagrecht / in der Höhe | 0,4 / 1,5 % | 0,9 / 1,5 % | 0,4 / **1,0 dB** | 0,2 / 0,4 dB |
| Mikrofone 25 cm waagrecht / in der Höhe | 1,1 / 3,9 % | 1,9 / 3,3 % | 1,1 / **2,4 dB** | 0,6 / 0,9 dB |
| Decke schwingt mit (Annahme: 20 kg/m², 30 Hz) | 4 % | – | 1,1 dB | – |

- **Die Nachhallzeit bestimmt fast allein die Absorption.** Um das Ziel von 5 % zu treffen, muss die
  gesamte Absorption auf rund 6 % stimmen. So genau sind Tabellenwerte im Bass nicht zu erwarten: Schon
  die beiden Materialsätze von BRAS unterscheiden sich in CR2 bei 50 bis 125 Hz um rund den Faktor 2.
- **Das erklärt den Fehler in CR2:** Mit 30 % mehr Absorption wechselt T20 von im Mittel 21 % zu lang auf 7 %
  zu kurz, und bei jeder Terz bleibt der Fehler unter 13 %. Keine andere einzelne Angabe bringt T20 auch
  nur in die Nähe der Messung.
- **Die Pegelverteilung im Raum hängt an den Positionen.** Der Fehler gegenüber der Messung (2,3 dB) bleibt
  bei jeder Absorption gleich. Am meisten ändert sich, wenn die Quelle 10 cm in x-Richtung wandert (2,0 dB,
  Korrelation 0,78 statt 0,63). Das zeigt die Größenordnung, nicht den wahren Ort: Bei so vielen Fällen kann
  einer auch zufällig besser passen. Das Versetzen von MP2 um 25 cm bringt wenig (2,25 dB).
- **Grenzen:** Einzeln geprüft, nicht in Kombination. Zwei Räume, und der Saal ist nur gerechnet. Seine
  Materialien sind Annahmen.

Was bei einer Messung deshalb genau aufzunehmen ist, steht in [Einen Saal messen](messung.md). Eigene
Messungen sind vorerst nicht vorgesehen. Dieselbe Rangfolge gilt aber für die Auswahl veröffentlichter
Daten: Positionen, Maße und Angaben zu den Oberflächen müssen dabei sein.

### Kalibrierung und Vorhersage: Messraum Arni

[Arni](https://zenodo.org/records/6985104) (Aalto-Universität, 8,9 × 6,3 × 3,6 m, CC BY 4.0) hat 55 Elemente
an Wänden und Decke, die sich öffnen (schluckend) und schließen (hart) lassen. `validierung/arni.py` passt
die drei Materialien (Element offen, Element zu, übrige Hülle) mit `kalibriere` nur an „alle zu“ und „alle
offen“ an und sagt dann T20 in 40 anderen gemessenen Zuständen voraus. Startwerte sind die veröffentlichten
Tabellenwerte. Median des Fehlers je Zustand und Terz:

| Bereich | Simulation, Tabellenwerte | Simulation, kalibriert | Eyring, Tabellenwerte | Eyring, kalibriert |
| --- | --- | --- | --- | --- |
| 50–200 Hz (FDTD) | 49 % | **19 %** | 37 % | 19 % |
| 250–1250 Hz (Ray Tracing) | 61 % | **13 %** | 39 % | 13 % |
| 1,6–8 kHz (Ray Tracing) | 50 % | **5 %** | 36 % | 3 % |

Stand 30.12.2026, mit dem an diesem Tag umgebauten Anpassungsverfahren.

- **Die Kalibrierung lohnt sich.** Zwei gemessene Zustände senken den Fehler der Vorhersage auf zwei Fünftel
  (Bass) bis ein Zehntel. Das Ziel von 5 % wird aber nur ab 1,6 kHz und nur im Median erreicht.
- **Im Bass trifft die Anpassung die beiden gemessenen Zustände auf 12 % genau,** die 40 vorhergesagten im Median auf 19 %,
  bei 50 Hz nur auf 47 %. Zwischenzeitlich standen hier 23 %: Mit allen Elementen offen ist der Schall lange vor dem Ende der
  Rechnung fort, und Rundungsreste machten T20 bei mehreren Terzen unauswertbar. Die Anpassung hielt den Nachhall dort für zu
  lang statt für kurz. Noch früher standen hier 16 %; dieser Wert ließ sich nicht wiederholen.
- **Im Durchschnitt ist die Simulation hier nicht besser als die Eyring-Formel,** wenn beide gleich
  kalibriert sind. In einem kleinen Quader mit meist verteilter Absorption ist das plausibel.
- **Der Unterschied liegt bei ungleich verteilter Absorption.** Sind nur Ost- und Westwand hart, entsteht ein
  Flatterecho: bei 1 kHz gemessen 1,8 s, mehr als mit allen Elementen geschlossen (1,2 s). Die Simulation
  ergibt 0,8 s, Eyring 0,4 s. Sind nur Süd- und Nordwand hart: gemessen 0,46 s, Simulation 0,58 s,
  Eyring 0,39 s. Die Simulation erkennt also, welches Wandpaar flattert, unterschätzt aber die Dauer.
- **Warum die Dauer nicht stimmt, liegt nicht an der Strahlenrechnung.** Mit denselben Materialien ergibt
  auch die Wellenrechnung (FDTD, Terzen 250 bis 500 Hz) mit harter Ost- und Westwand 0,73 bis 1,08 s, die
  Strahlen ohne Streuung 0,93 s, die Messung 0,9 bis 1,55 s. Modell oder Materialwerte von Arni sind also
  ungenau. Ein harter Boden und kleinere Streugrade allein bringen bei 500 Hz nur 0,81 bis 0,94 s.
- **Die Werte enthalten die exakten [Pendelwege](#flatterechos).** Sie ändern in Arni im Mittel nichts.
- **Flatterechos brauchen viele Strahlen.** Mit 2.000 Strahlen schwankte T20 in diesen Fällen je nach
  Startwert um bis zu 60 %, selbst mit 50.000 noch um rund 50 %, wenn die Wände wenig streuen. Auch der
  Streugrad wirkt stark: 0,03 statt 0,1 verdoppelt T20.
- **Angepasste Werte sind Rechengrößen.** Die Hülle kommt auf 0,03 bis 0,2, weil in ihr auch Vorhänge, Tür,
  Heizung und die Seiten der Elemente stecken, die das Modell nicht einzeln kennt. Offene Elemente stoßen von
  125 bis 400 Hz an die Grenze von 0,95.
- **Grenzen:** ein kleiner Raum; Temperatur und Feuchte sind angenommen, ebenso der Streugrad (Vorgabe 0,05
  für glatte Flächen). Bei 50 Hz ist die Messung mit allen Elementen offen (1,57 s) länger als geschlossen
  (0,88 s); solche Werte bildet kein Absorptionsgrad ab.

### Lassen sich Absorptionsgrade aus der Nachhallzeit für den Bass umrechnen?

Wer Absorptionsgrade nach Eyring aus einer Messung zurückrechnet, erhält für die Wellenrechnung zu
niedrige Werte. `validierung/bass_absorption.py` ersetzt Eyring durch eine Schätzung aus den gedämpften
Moden eines Quaders mit den Außenmaßen des Raums. Sie braucht je Raum rund 0,1 s statt einer FDTD-Rechnung.
Fehler von T20, 50 bis 200 Hz; in CR2 ist T20 zugleich die Größe, an die angepasst wurde:

| Absorptionsgrade angepasst mit | CR2, FDTD danach: mittlerer Betrag | Arni, FDTD für 40 andere Zustände: Median |
| --- | --- | --- |
| nicht angepasst (Tabellenwerte) | 117 % | 49 % |
| Eyring | 20 % | 26 % |
| Moden eines Quaders | **7 %** | 58 % |
| FDTD im echten Raummodell (`kalibriere`), Stand 30.12.2026 | nicht gerechnet | **19 %** |

- **In CR2 trifft die Schätzung,** einem fast quaderförmigen Raum mit schwacher Absorption: 4 % zu kurz
  statt 20 % zu lang.
- **In Arni versagt sie** und ist schlechter als Eyring. Vermutlich streuen die 40 cm tiefen Elemente den
  Schall, und das Feld ist gleichmäßiger als in einem leeren Quader. Die Schätzung erwartet dann zu langen
  Nachhall und setzt die Absorption zu niedrig an. Starke Absorption allein ist nicht der Grund: Im Quader mit
  Boden 0,5 weicht sie von 40 bis 200 Hz nur in einer Terz um mehr als 15 % von der exakten Lösung ab
  (24 % bei 40 Hz).
- **Das Programm rechnet deshalb nicht um.** Einen Faktor, der ohne Kenntnis des Raums gilt, gibt es nicht. Der
  verlässliche Weg ist `kalibriere`: Es passt im Bass mit der FDTD im echten Raummodell an.
- **Grenzen:** nur zwei Räume, beide klein (146 und 170 m³).

### Vergleich mit ODEON und TREBLE: Nikolauskapelle Aachen

Die [Nikolauskapelle](https://zenodo.org/records/23312556) am Aachener Dom (3.050 m³, 4,5 s Nachhall,
M. Zerwas und S. Kayku, CC BY 4.0) ist an 45 Kombinationen aus Quelle und Platz vermessen und mit ODEON
und TREBLE gerechnet. S1 steht im Hauptraum, S2 im Chor, S3 auf der Empore. Das 3D-Modell ist nicht
öffentlich. `validierung/nikolauskapelle.py` baut die Kapelle deshalb nach: Grundriss aus dem
[DAGA-Beitrag](https://doi.org/10.71568/DAGA2026.137) der Autoren, Höhe aus dem Volumen, ebene Decken statt
Gewölbe. Die Oberfläche ist mit 1.829 m² 5 % kleiner als im Modell der Autoren (1.933 m²), beim Glas fehlen
17 %. Alle drei Programme rechnen mit denselben Absorptions- und Streugraden.

Mittlerer Betrag der Abweichung von der Messung je Weg, Oktaven 125 Hz bis 4 kHz, 20.000 Strahlen:

| Programm | T30 | EDT | C80 | D50 |
| --- | --- | --- | --- | --- |
| Dieses Projekt | 4,3 % | 7,1 % | 1,5 dB | 0,05 |
| ODEON | 5,1 % | 6,4 % | 1,4 dB | 0,06 |
| TREBLE | 3,5 % | 7,5 % | 1,6 dB | 0,05 |

Mittel je Quelle bei 1 kHz:

| Größe | Quelle | Messung | Dieses Projekt | ODEON | TREBLE |
| --- | --- | --- | --- | --- | --- |
| T30 | S1 / S2 / S3 | 4,42 / 4,49 / 4,61 s | 4,29 / 4,28 / 4,29 s | 4,44 / 4,41 / 4,45 s | 4,42 / 4,42 / 4,41 s |
| EDT | S1 / S2 / S3 | 3,97 / 3,89 / 4,79 s | 3,98 / 3,89 / 4,55 s | 4,15 / 4,03 / 4,59 s | 4,13 / 4,07 / 4,61 s |
| C80 | S1 / S2 / S3 | −2,8 / −4,6 / −11,6 dB | −2,9 / −3,9 / −10,8 dB | −2,1 / −3,6 / −10,4 dB | −3,1 / −4,0 / −9,4 dB |
| G | S1 / S2 / S3 | nicht veröffentlicht | 17,1 / 16,8 / 14,5 dB | 16,7 / 16,2 / 14,4 dB | 15,9 / 15,5 / 13,7 dB |

- **Der Nachhall ist keine unabhängige Prüfung:** Die Autoren haben die Absorptionsgrade in ODEON an T30 und
  EDT angepasst. Er zeigt nur, dass unser Verfahren mit denselben Werten zum selben Ergebnis kommt.
- **C80 erreicht das Ziel von 1 dB je Weg nicht**, auch nicht mit den beiden anderen Programmen.
- **Bei 63 Hz** ist der Nachhall 13 bis 20 % zu kurz. ODEON liegt ähnlich. Dieser Absorptionsgrad wurde nicht
  angepasst, und so tief gilt die geometrische Rechnung ohnehin nicht; die FDTD ist hier nicht gerechnet.
- **Der Vergleich hat einen Fehler aufgedeckt:** Ist der Direktschall verdeckt, begannen die Kennwerte erst mit
  der ersten Reflexion, bei S3 nach 64 bis 96 ms. Gemessen kommt der über die Brüstung gebeugte Schall
  schon nach 30 bis 43 ms an, 0 bis 9 ms nach der Laufzeit auf der Luftlinie. C80 lag dadurch bei S3 rund
  4 dB zu hoch. Seitdem rechnet das Programm den [gebeugten Schall](#beugung-an-kanten) mit und beginnt die
  Auswertung mit ihm; findet es keinen Weg, zählt die Laufzeit auf der Luftlinie. In den drei
  BRAS-Räumen CR2 bis CR4 ist kein Direktschall verdeckt.
- **Die Energie des gebeugten Schalls verbessert C80 hier nicht:** Bei S3 rückt er von −11,5 auf −10,8 dB, also
  näher an ODEON und weiter weg von der Messung (−11,6 dB). Ohne sie glichen sich zwei Fehler teilweise aus.

### Sprachverständlichkeit (STI)

`validierung/sti_messung.py` vergleicht den STI an 75 gemessenen Wegen in vier Räumen, mit 100.000 Strahlen und
ohne Störgeräusch, Verdeckung und Hörschwelle. Ziel laut Pflichtenheft: höchstens 0,03 Abweichung.

**Auswertung:** Aus denselben 45 Impulsantworten der Nikolauskapelle haben die Autoren den STI mit dem Programm
IRIS bestimmt. Unsere Auswertung weicht davon im Mittel um 0,002 ab, höchstens um 0,006.

**Simulation gegen Messung:**

| Raum | Materialsatz | STI Messung | STI Simulation | mittlerer Betrag der Abweichung | größte Abweichung | Plätze im Ziel |
| --- | --- | --- | --- | --- | --- | --- |
| CR2 | initial | 0,49 | 0,51 | 0,018 | 0,034 | 8 von 10 |
| CR3 | initial | 0,56 | 0,57 | 0,013 | 0,032 | 9 von 10 |
| CR4 | initial | 0,49 | 0,52 | 0,029 | 0,055 | 5 von 10 |
| CR2 | fitted | 0,49 | 0,47 | 0,018 | 0,032 | 9 von 10 |
| CR3 | fitted | 0,56 | 0,55 | 0,018 | 0,033 | 8 von 10 |
| CR4 | fitted | 0,49 | 0,47 | 0,028 | 0,055 | 6 von 10 |
| Nikolauskapelle | angepasst | 0,39 | 0,39 | 0,018 | 0,077 | 35 von 45 |

- **Im Mittel ist das Ziel in allen vier Räumen erreicht**, auch mit den nicht angepassten Materialdaten („initial“).
  In CR4 nur knapp, und **an einzelnen Plätzen nicht**.
- **Fehler je Oktave gleichen sich teilweise aus:** Mit „initial“ ist die Modulation in CR2 und CR4 bei 125 Hz zu
  niedrig (um 0,10 bis 0,15) und ab 4 kHz zu hoch (um 0,05 bis 0,07). Das passt zu den Abweichungen beim Nachhall.
- **Nicht geprüft** sind Störgeräusch, Pegel und Verdeckung an Messungen sowie Lautsprecheranlagen: Gemessen wurde
  immer mit einer einzelnen Quelle, die in alle Richtungen strahlt. Die Rechenvorschrift selbst ist an einem
  veröffentlichten Beispiel zur Norm geprüft (`test_sprache.py`).

**Zu wenige Strahlen heben den STI an.** Zufällige Schwankungen der Energie-Zeit-Kurve wirken wie zusätzliche
Modulation. In der Nikolauskapelle (Empfangsradius 0,3 m) ergibt sich für Quelle S3 im Mittel:

| Strahlen | 1.000 | 3.000 | 10.000 | 30.000 | 100.000 | Messung |
| --- | --- | --- | --- | --- | --- | --- |
| STI | 0,456 | 0,372 | 0,327 | 0,312 | 0,299 | 0,295 |

Die Oberfläche rechnet mit bis zu 1 m Radius, bei Plätzen nahe an einer Fläche mit weniger, mindestens 0,2 m. Mittlerer
Fehler in Quadersälen durch die Zahl der Strahlen, gegen eine Rechnung mit 1 Mio. Strahlen und 1 m Radius:

| Saal | Radius | Vorschau (20.000) | Standard (100.000) | Genau (500.000) |
| --- | --- | --- | --- | --- |
| 3.000 m³, T30 2,7 s | 0,2 m | +0,002 | 0,000 | −0,001 |
| 12.000 m³, T30 4,1 s | 1 m | +0,002 | +0,001 | 0,000 |
| 12.000 m³, T30 4,1 s | 0,2 m | +0,025 | +0,008 | +0,001 |
| 12.000 m³, T30 7,5 s | 0,2 m | +0,028 | +0,012 | +0,004 |

### Breitband-Impulsantwort in CR2

`breitband_impulsantwort` verbindet FDTD (bis 198 Hz allein), Spiegelquellen und Ray Tracing (ab
250 Hz allein) zu einer Impulsantwort. Ausgewertet wird sie wie eine Messung
(`validierung/bras_breitband.py`, 1.000 Strahlen je Terz). Mittlere Abweichung:

| Bereich | Materialsatz | T20 | EDT | C80 |
| --- | --- | --- | --- | --- |
| 50–250 Hz | initial | 113 % | 130 % | 4,9 dB |
| 50–250 Hz | fitted | 24 % | 32 % | 1,6 dB |
| 315–400 Hz | initial | 19 % | 17 % | 0,9 dB |
| 315–400 Hz | fitted | 11 % | 19 % | 1,7 dB |
| 500 Hz–8 kHz | initial | 14 % | 16 % | 1,2 dB |
| 500 Hz–8 kHz | fitted | 5,5 % | 3,8 % | 0,5 dB |

- Ab 500 Hz stimmen die Werte mit dem reinen Ray Tracing überein (oben: 14,6 und 4,9 % für T20).
  Die Umrechnung in eine Impulsantwort verfälscht die Kennwerte also nicht nennenswert.
- Von 50 bis 160 Hz weicht T20 im Mittel nur 3 % („fitted“) bzw. 2 % („initial“) von der
  FDTD-Rechnung je Terz ab. Der Fehler gegenüber der Messung ist dort derselbe wie im Abschnitt
  „Bassbereich“. Dass „initial“ mit dem früheren, über alle Terzen gemittelten Absorptionsgrad näher
  an der Messung lag (91 %), war Zufall: Die Mittelung hob die zu niedrigen Bass-Werte an.
- Bei 250 Hz gilt überwiegend die Geometrie, siehe „Übergangsfrequenz in CR2“.
- Der Nachhall über 250 Hz ist Rauschen mit der berechneten Energie. Einzelne späte Reflexionen
  stimmen deshalb nicht mit der Messung überein, nur Pegel und Abklingen je Terz.

### Übergangsfrequenz in CR2

Lohnt es sich, die FDTD über 250 Hz hinaus zu nutzen? `validierung/bras_uebergang.py` rechnet
50 bis 500 Hz einmal nur mit FDTD (10 Punkte je Wellenlänge bei 500 Hz) und einmal nur mit
Spiegelquellen und Ray Tracing (2.000 Strahlen je Terz). T20 und C80 als Mittel der 10 Positionen:

| Terz | T20 Messung | fitted: FDTD / Geometrie | initial: FDTD / Geometrie | C80 Messung | fitted: FDTD / Geometrie |
| --- | --- | --- | --- | --- | --- |
| 125 Hz | 1,47 s | 1,75 / 1,59 s | 2,98 / 2,74 s | 1,2 dB | −0,1 / 0,1 dB |
| 160 Hz | 1,24 s | 1,58 / 1,46 s | 2,57 / 2,47 s | 2,2 dB | −0,2 / 1,7 dB |
| 200 Hz | 1,36 s | 1,50 / 1,62 s | 1,96 / 2,15 s | 1,3 dB | 0,0 / −1,1 dB |
| 250 Hz | 1,35 s | 1,48 / 1,75 s | 1,55 / 1,84 s | 1,1 dB | 0,1 / 0,5 dB |
| 315 Hz | 1,88 s | 1,91 / 2,17 s | 1,34 / 1,52 s | 0,5 dB | −0,3 / −1,7 dB |
| 400 Hz | 1,95 s | 2,03 / 2,19 s | 1,40 / 1,62 s | −0,4 dB | −1,9 / −1,5 dB |
| 500 Hz | 2,01 s | 2,21 / 2,21 s | 1,83 / 1,94 s | −1,9 dB | −2,3 / −2,3 dB |

- **Die Grenze von 250 Hz bleibt.** Von 250 bis 400 Hz läge T20 mit FDTD und „fitted“ näher an der
  Messung (im Mittel 5 statt 19 % Abweichung), mit „initial“ gleich weit weg (je 24 %). C80 ändert
  sich in beiden Fällen kaum. Den Ausschlag geben die Materialdaten, nicht das Verfahren.
- Über 250 Hz trifft auch die FDTD die Pegelverteilung im Raum nicht (Korrelation mit der Messung
  ab 315 Hz null oder negativ). Ihr Vorteil, die echten Moden, ist nur bei 50 und 63 Hz deutlich
  (0,94 und 0,95 gegen 0,47 und 0,37 der Geometrie).
- Doppelte Grenzfrequenz heißt bei gleicher Auflösung rund 16-facher Aufwand.
- Der Vergleich gilt für einen kleinen Raum mit einer Schröder-Frequenz um 230 Hz. In großen Sälen
  liegt sie viel tiefer (12.000 m³, 2 s: 26 Hz).

### Gitterstreuung der FDTD und schräge Wände

Früher bildete die FDTD schräge Flächen als Treppen aus ganzen Zellen ab. Schon 1 % andere
Maschenweite änderte T20 in CR2 dadurch in einzelnen Terzen um bis zu 11 %. Jetzt rechnen Zellen an
schrägen Flächen mit ihrem Volumenanteil im Raum und dem offenen Anteil ihrer Seiten.

**Testraum** (`validierung/gitterstreuung.py`): derselbe Quader, 8 × 6 × 3 m, einmal gerade und
einmal um 10 oder 30° gegen das Gitter gedreht. Die Drehung ändert physikalisch nichts. Größte Werte
über alle Terzen von 50 bis 250 Hz bei 11,7 bis 12,45 Punkten je Wellenlänge:

| T20 | gerade | gedreht, Treppen | gedreht, geschnittene Zellen |
| --- | --- | --- | --- |
| Spanne bei veränderter Maschenweite | 1,1 % | 10 % | 2,0 % |
| Abweichung vom geraden Quader | – | −14 % | −6 % |

**CR2** („fitted“, Mittel der 5 Positionen je Quelle, 125 bis 250 Hz, größter Unterschied):

| Vergleich | Treppen | geschnittene Zellen |
| --- | --- | --- |
| 19,8 gegen 20 Punkte je Wellenlänge | 11 % | 6 % |
| 14 gegen 20 Punkte je Wellenlänge | 9 % | 5 % |
| 14 gegen 19,8 Punkte je Wellenlänge | 15 % | 7 % |

- Die Treppen verkürzten den Nachhall und verdeckten so einen Teil der Abweichung zur Messung. T20
  im Bass ist mit „fitted“ jetzt 20 statt 16 % zu lang. Die Rechnung ist verlässlicher geworden, der
  Abstand zur Messung größer.
- Unterschiede unter etwa 7 % zwischen zwei FDTD-Rechnungen in CR2 sind weiterhin nicht
  aussagekräftig. Woher der Rest der Streuung kommt, ist nicht geprüft.
- Das abfallende Spektrum der Anregung verfälscht T20 bei 250 Hz in der Tabelle „Bassbereich“ um
  einige Prozent.

### Vergleich der FDTD mit PFFDTD

[PFFDTD](https://github.com/bsxfun/pffdtd) (Brian Hamilton, MIT) ist ein unabhängiges FDTD-Programm für
Räume. Beide rechnen mit denselben Flächen, Wandadmittanzen, Pulsen und derselben Schallgeschwindigkeit
(`validierung/pffdtd.py`).

**Gleiches Gitter:** In einem Quader von 3 × 2,5 × 2 m weichen die Zeitverläufe höchstens um ein Millionstel
des Spitzendrucks voneinander ab, ob mit harten Wänden oder Absorptionsgrad 0,2. Mit frequenzabhängigen
Wänden sind es 0,03 %, weil nur wir deren Resonanzen auf den Zeitschritt umrechnen; ohne diese
Umrechnung bleiben Rundungsfehler. `test_vergleich_pffdtd.py` prüft das.

Dafür ist eine Vereinfachung von PFFDTD ausgeglichen: In Zellen an Kanten und Ecken zählt es nur eine der
Wände als absorbierend. Unverändert weicht das Spektrum in einem Quader von 6 × 5 × 3 m um 8 bis 9 % ab,
ausgeglichen um 0,2 %.

**Lage im Gitter:** Quader von 8 × 6 × 3 m, um 0, 10 und 30° gedreht, 11,7 bis 12,3 Punkte je
Wellenlänge, 50 bis 250 Hz. T20 schwankt je Terz bei uns um höchstens 2 %, bei PFFDTD um bis zu 12 %. Es
bildet Wände als Treppen ab, wir mit geschnittenen Zellen.

**CR2** („fitted“, 13 und 14,5 Punkte je Wellenlänge, PFFDTD unverändert). Der Pegelfehler vergleicht wie im
Abschnitt „Bassbereich“ den Terzpegel je Position mit der Messung:

| Terz | T20 Messung | T20 wir | T20 PFFDTD | Pegelfehler wir | Pegelfehler PFFDTD |
| --- | --- | --- | --- | --- | --- |
| 50 Hz | 1,57 s | 2,19 / 2,19 s | 2,62 / 2,25 s | 2,0 / 2,0 dB | 3,4 / 1,2 dB |
| 63 Hz | 1,64 s | 1,92 / 1,94 s | 2,35 / 1,98 s | 0,8 / 0,8 dB | 1,0 / 0,7 dB |
| 80 Hz | 1,26 s | 1,59 / 1,60 s | 1,76 / 1,67 s | 3,8 / 3,8 dB | 3,6 / 3,5 dB |
| 100 Hz | 1,34 s | 1,62 / 1,67 s | 1,99 / 1,83 s | 3,0 / 3,1 dB | 3,5 / 3,2 dB |
| 125 Hz | 1,47 s | 1,69 / 1,75 s | 2,07 / 1,87 s | 1,4 / 1,3 dB | 1,3 / 2,3 dB |
| 160 Hz | 1,24 s | 1,47 / 1,56 s | 1,95 / 1,54 s | 1,4 / 1,4 dB | 1,6 / 1,8 dB |
| 200 Hz | 1,36 s | 1,37 / 1,49 s | 1,75 / 1,64 s | 2,6 / 3,0 dB | 2,7 / 3,1 dB |
| 250 Hz | 1,35 s | 1,42 / 1,38 s | 1,77 / 1,61 s | 1,1 / 1,3 dB | 1,4 / 1,2 dB |

- **Die Abweichungen zur Messung kommen nicht aus unserem Rechenkern.** PFFDTD liegt bei 80, 100 und
  200 Hz ebenso weit daneben und hallt in fast allen Fällen länger nach als unsere FDTD.
- Es bleiben die Eingangsdaten: Absorptionsgrade, Verhalten der Wände, Raummaße, Einbauten und
  Positionen. Welche davon den Ausschlag gibt, zeigt dieser Vergleich nicht. Auch gemeinsame Annahmen
  beider Programme prüft er nicht, etwa lokal reagierende Wände.
- PFFDTD hallt vermutlich wegen der fehlenden Wandflächen an Kanten länger nach. In CR2 ist das nicht
  einzeln geprüft.

### Rechenzeit und Speicherbedarf der FDTD

Fächerförmiger Saal mit Satteldach, Bühne und Rang, frequenzabhängige Wände, bis 250 Hz mit 10 Punkten
je Wellenlänge, auf einem i5-13500 (`python validierung/fdtd_aufwand.py`, rund 1 Minute). „Vorher“ ist
die Fassung bis 24.12.2026:

| Saal | Zellen | Gitter aufbauen, vorher | jetzt | Rechnen je Sekunde Schall, vorher | jetzt | Speicher, vorher | jetzt |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1.000 m³ | 0,6 Mio. | 4 s | 2 s | 0,7 min | 0,3 min | 0,8 GB | 0,2 GB |
| 4.100 m³ | 2,3 Mio. | 9 s | 5 s | 2,3 min | 0,8 min | 2,0 GB | 0,6 GB |
| 12.500 m³ | 6,9 Mio. | 20 s | 10 s | 5,9 min | 2,2 min | 4,2 GB | 1,8 GB |

- **Ganze Rechnung:** Im größten Saal dauert eine Quelle mit 1.000 Empfangspunkten und 4,4 s Schall
  8 Minuten und braucht 2,0 GB. Weitere oder gerichtete Quellen kosten kaum mehr, siehe
  [Mehrere Lautsprecher in einem Lauf](#mehrere-lautsprecher-in-einem-lauf).
- **Viele Flächen:** 1.500 m³ mit 40 Stützen (538 Flächen) brach früher mit Speichermangel ab, das
  Gitter braucht jetzt 3 s. Im größten Saal mit 150 Stützen (1.968 Flächen) sind es 20 s.
- **Genauigkeit der Zahlen:** Gerechnet wird mit 32 statt 64 Bit. Die Rundung verstellt vor allem den
  mittleren Druck im Raum, am stärksten in kleinen Räumen mit langem Nachhall und im Tiefbass harten
  Wänden. Das Programm schätzt diesen Fehler vorab und rechnet mit 64 Bit, wenn er über 3·10⁻⁵ des
  Anfangssignals läge (−90 dB). In neun Vergleichsrechnungen lag der gemessene Fehler stets unter der
  Schätzung. `doppelt=True` erzwingt 64 Bit; so stimmt die Rechnung mit der früheren Fassung auf 6·10⁻¹⁵
  überein (gleiche Zuordnung der Wandflächen).
- **Gleich weit entfernte Flächen:** Einzelne Zellen am Übergang zweier Materialien sind von beiden gleich
  weit entfernt. Dort entschied früher die Rundung, jetzt gilt die erste Fläche. Das ändert die
  Druckverläufe in solchen Räumen um weniger als ein Tausendstel.
- **Threads:** Voreingestellt sind höchstens 4. Mehr brachten auf dem Testrechner nichts, weil dort der
  Arbeitsspeicher die Rechnung bremst.
- **Mit dem Rechenkern:** Die Tabelle gilt für den Python-Prototyp. Der [Rechenkern in C++](rechenkern.md) braucht
  im größten Saal 6 s statt 2,2 min je Sekunde Schall.

### Rechenzeit der ganzen Simulation

Der größte Saal von oben mit 150 runden Stützen, zusammen 1.968 Flächen: eine Kugelquelle, 100 Hörplätze,
20.000 Strahlen, Spiegelquellen bis zur 2. Ordnung, 4,4 s Schall im Bass
(`python validierung/gesamtzeit.py`, rund 7 Minuten; `--stufen spiegel strahlen` mit Rechenkern rund 10 s):

| Stufe | vorher | eine Kugelquelle | mit Publikum | vier Lautsprecher | mit Publikum |
| --- | --- | --- | --- | --- | --- |
| Direktschall | unter 0,1 s | unter 0,1 s | unter 0,1 s | unter 0,1 s | unter 0,1 s |
| Spiegelquellen | rund 20 min (hochgerechnet) | 2 s | 2 s | 9 s | 9 s |
| Ray Tracing | rund 7 min (hochgerechnet) | 7 s | 20 s | 25 s | 78 s |
| Bass (FDTD) | Abbruch schon bei 538 Flächen | 6,9 min | 6,9 min | 7,0 min | 7,0 min |
| **Summe** | | **7,0 min** | **7,2 min** | **7,6 min** | **8,5 min** |

- Vier Lautsprecher (`--anlage`): zwei Tops mit Nierencharakteristik und zwei Subwoofer mit Weiche.
- Publikum (`--publikum`): Parkett und Rang streuen wie besetzte Stuhlreihen, je Terz verschieden (0,3 bis
  0,7). Der Bass kennt keinen Streugrad, seine Zeit ist deshalb aus der Rechnung ohne Publikum übernommen.
- „Vorher“ gilt für eine Kugelquelle ohne Publikum.
- Die Zeile „Spiegelquellen“ enthält nur die Suche nach den Spiegelquellen. Die Beugung an den Kanten der Stützen
  und die Summe der Anteile fehlen darin: Mit ihnen braucht der Python-Prototyp über 100 s (abgebrochen), der
  Rechenkern 3 s für eine Kugelquelle und 12 s für vier Lautsprecher. `gesamtzeit.py` misst jetzt beides mit.
- Alle Zeiten gelten für den Python-Prototyp. Mit dem [Rechenkern in C++](rechenkern.md) braucht das Ray Tracing
  0,6 s für eine Kugelquelle und 2,2 s für vier Lautsprecher mit Publikum. Die ganze Rechnung mit einer
  Kugelquelle dauert mit Beugung rund 37 s, der Bass davon 33 s.

Das Ziel des Pflichtenhefts (unter 10 min) ist in allen vier Fällen erreicht. Eine Ausnahme bleibt:

- **Breitband-Impulsantwort:** Sie rechnet den Bass über das 1,5-Fache der längsten Nachhallzeit. In diesem
  sehr halligen Saal sind das 6 s Schall, also hochgerechnet rund 13 min nur für den Bass. Mit dem Rechenkern
  sind es hochgerechnet rund 1 min.

Die Ergebnisse bleiben gleich: In den Vergleichsräumen sind alle Spiegelquellen identisch, bis zu 538
Flächen. Beim Ray Tracing stimmen die Wege der Strahlen auf 10⁻¹¹ überein. Derselbe Startwert liefert jetzt
aber andere Zufallszahlen als in der Fassung bis 24.12.2026. Frühere Ergebnisse lassen sich deshalb nur
noch im Rahmen der statistischen Schwankung nachrechnen.

### Ray Tracing mit Publikum

Streut ein Material je Terz verschieden, brauchte früher jeder Streugrad eigene Strahlen, bei Publikum also
zehnmal so viele. Jetzt teilen sich ähnliche Terzen die Strahlwege, hier in vier Gruppen. Der Unterschied
im Streugrad steckt im Gewicht der Energie: Im Mittel ist das Ergebnis exakt, nur das Rauschen kann etwas
zunehmen. Außerdem rechnen bis zu vier Threads gleichzeitig. Zusammen sinkt die Zeit von 118 s auf 20 s.

- **Rauschen:** Die Gruppen sind so klein, dass die Varianz im Bereich der T30 rechnerisch höchstens um rund
  25 % zunimmt, die Schwankung also um rund 12 %.
- **Vergleich mit getrennten Strahlen:** Quader von 24 × 16 × 8 m mit Publikum, 16 Plätze, 65 Läufe früher und
  154 jetzt. Die Abklingzeit aus dem Bereich von etwa −9 bis −34 dB weicht je Terz um höchstens 1,5 % ab, im
  Mittel um 0,3 %. Der Standardfehler des Vergleichs liegt bei 0,7 bis 0,8 %, ein systematischer Fehler ist
  nicht zu erkennen.
- **Wiederholbar:** Gleiche Angaben und gleicher Startwert ergeben Bit für Bit dasselbe, unabhängig von der
  Zahl der Threads.

### Mehrere Lautsprecher in einem Lauf

Früher rechnete der Bass jeden Standort einzeln und gerichtete Quellen mehrfach, die vier Lautsprecher
von oben also sechsmal. Jetzt strahlen alle im selben Lauf, jeder mit einem eigenen Signal, in dem Pegel,
Filter, Verzögerung und Richtwirkung schon enthalten sind. Vergleich mit einzelnen Läufen in einem Quader
von 9 × 7 × 4 m, 30 Punkte, 2 s Schall, 20 bis 250 Hz:

| Anlage | Läufe früher | größte Abweichung einer Terz | größte Abweichung einer Frequenz |
| --- | --- | --- | --- |
| zwei gleiche Nieren, eine verzögert | 4 | unter 0,001 dB | 0,001 % |
| Gradienten-Sub (zwei gleiche, einer invertiert und verzögert) | 2 | unter 0,001 dB | 0,001 % |
| Subwoofer und zwei Tops mit Weiche und EQ | 3 | 0,01 dB | 1,8 % |
| zwei Tops mit verschiedenen, sehr zackigen Pegelkurven | 2 | 0,05 dB | 1,6 % |
| ein Lautsprecher mit Terz-EQ, einer ohne | 2 | 0,02 dB | 1,5 % |

- **Woher die Abweichung kommt:** Pegelkurven liegen je Terz vor und haben dort Knicke. Solche Signale
  klingen langsam ab und werden gekürzt. Was alle Lautsprecher gemeinsam haben, stört dabei nicht,
  gleiche Boxen rechnen deshalb praktisch exakt.
- **Grenze:** Das Programm bestimmt den Fehler der Signale vor dem Rechnen und wählt ihre Länge so, dass er
  je Frequenz unter 1 % der ganzen Anlage bleibt. Gelingt das nicht oder dauert es dadurch länger,
  rechnet es wie früher einzeln.
- **Einzelne Lautsprecher:** Der Lauf liefert nur die Summe. Nach `solo` oder `schalte_stumm` und nach
  Änderungen an Pegel, Filter oder Verzögerung muss der Bass wie bisher neu gerechnet werden.

### Dünne Hindernisse in der FDTD

Reflektoren, Brüstungen und Trennwände sind oft dünner als eine Zelle (10 cm bei 14 Punkten je
Wellenlänge). Früher waren sie je nach Lage im Gitter fast ganz durchlässig: Hinter einer
geschlossenen, 5 cm dicken Trennwand lag der Pegel meist nur rund 5 dB tiefer. Jetzt sind geschlossene
Hindernisse jeder Dicke und Neigung dicht (`test_duenne_trennwand_ist_dicht`), auch das Volumen
beiderseits stimmt.

**Frei hängender Reflektor** (`validierung/reflektor.py`): harte Platte, 2 × 2 m, 3 cm dick. Mittlere
Pegelabweichung von 60 bis 250 Hz gegen eine Rechnung mit 28 Punkten je Wellenlänge, größter Wert
von vier Empfangspunkten:

| Neigung | ohne Platte gerechnet | 10 Punkte | 14 Punkte | 20 Punkte |
| --- | --- | --- | --- | --- |
| 0° | 6,0 dB | 1,8 dB | 1,0 dB | 0,3 dB |
| 15° | 5,8 dB | 0,9 dB | 0,4 dB | 0,4 dB |

Mit den früheren Zellen lag der Fehler bei 15° Neigung und 14 Punkten bei 5,5 dB, die Platte war also
fast wirkungslos.

- Die Platten gelten als schalldicht; Schall, der durch ein leichtes Bauteil dringt, fehlt.
- Freie Kanten sind nur auf etwa eine halbe Zelle genau. Schlitze, die schmaler als eine Zelle sind,
  können ganz geschlossen oder zu weit offen sein.
- In CR2 verkürzt die Änderung T20 von 50 bis 250 Hz um 1 bis 2,5 % („fitted“, `gemeinsam`: im Mittel
  20 statt 22 % zu lang). Das liegt unter der Streuung von 7 %. Alle anderen CR2-Tabellen auf dieser
  Seite sind noch ohne diese Änderung gerechnet.

### Gerichtete Quellen in der FDTD

Früher strahlte in der FDTD jede Quelle ungerichtet. Jetzt wird ihre Richtcharakteristik je Frequenz in
Monopol, Dipole und Quadrupole zerlegt. Gegen die exakte Lösung über hartem Boden bleibt der Fehler
unter 6 % (`test_multipolquelle_ueber_hartem_boden`).

**Cardioid-Subwoofer** (`validierung/cardioid.py`): zwei Treiber im Abstand von 0,6 m, der hintere
verpolt und verzögert, in einem Raum von 14 × 10 × 5 m. Pegelfehler gegen die Rechnung mit zwei
einzelnen Treibern, Terzen von 31,5 bis 125 Hz, Mittel über je vier Punkte:

| Rechnung mit einer Quelle | vor dem Subwoofer | dahinter |
| --- | --- | --- |
| gerichtet | bis 0,1 dB | unter 0,1 dB |
| ungerichtet, gleicher Pegel auf Achse | 1,4 bis 5,0 dB | 7,1 bis 8,3 dB |

- Der Vergleich prüft das Verfahren, nicht einen echten Lautsprecher: Beide Seiten sind gerechnet.
- Alle Anteile rechnen in [einem Lauf](#mehrere-lautsprecher-in-einem-lauf).
- Feinere Richtcharakteristiken werden vereinfacht. Entfallen mehr als 10 % (bezogen auf
  den lautesten Bereich), erscheint eine Warnung.
- Näher als etwa eine Viertel Wellenlänge gilt das Nahfeld einer Punktquelle, nicht das des Gehäuses.
- Quadrupole weniger als eine halbe Zelle vor einer Wand sind ungenau (rund 20 % Fehler bei 5 cm).

### Beugung an Kanten

Sieht ein Platz eine Quelle nicht, ersetzt gebeugter Schall den Direktschall (`beugung.py`, UTD nach Kouyoumjian
und Pathak): über eine Kante oder über zwei parallele Kanten derselben Fläche, etwa eine Brüstung oder einen
eckigen Pfeiler. Für die ebene Welle an einer Halbebene stimmt die Rechnung mit der exakten Lösung von
Sommerfeld überein.

Messungen aus BRAS im reflexionsarmen Raum mit hartem Boden: RS5 ist eine 2,07 m hohe und 25 mm dünne Trennwand,
RS6 ein Quader mit 0,72 m Kantenlänge und 4,14 m Breite. Nur Kombinationen ohne freie Sicht,
`validierung/bras_beugung.py`, 250 Hz bis 10 kHz in Terzen:

| Szene | Wege | mittlere Abweichung | mittlerer Betrag je Terz |
| --- | --- | --- | --- |
| RS5, Trennwand | 11 | +3,0 dB | 3,1 dB |
| RS6, Quader | 8 | +0,5 dB | 1,9 dB |

- **Vermutlich fehlt bei RS5 vor allem die Richtwirkung des Lautsprechers.** Sie ist nicht gerechnet, betrifft
  aber den Umweg über den Boden. Am größten ist die Abweichung beim schräg nach oben gerichteten Lautsprecher
  LS4, am kleinsten hoch über dem Boden (LS2 nach MP3 im Mittel gut 1 dB).
- **Unter 250 Hz** weichen bei RS6 alle Wege gleich ab (125 Hz −4,5 dB, 160 und 200 Hz gut +4 dB). Das deutet auf
  die Bezugsmessung des Lautsprechers hin, nicht auf die Beugung.
- **Dünn oder dick:** Zwei Kanten wirken getrennt, wenn ihr Abstand größer ist als etwa ein Sechstel der
  Wellenlänge; darunter rechnet das Programm sie als eine. Dieser Übergang ist an RS5 und RS6 abgeglichen, dort
  aber unkritisch: Ab 400 Hz ändern der doppelte und der vierfache Wert die Mittel um höchstens 0,5 dB.
- **Schattengrenze:** Auch knapp außerhalb des Schattens kommt gebeugter Schall zum Direktschall, phasenrichtig
  und bis zu einem Umweg von einer Wellenlänge, höchstens 1 m. Ohne ihn sprang der Direktschall an der Grenze um 5 bis
  8 dB. Jetzt ist er dort rund 3 bis 8 dB leiser als ohne Hindernis und ändert sich an drei Wänden (2 cm, 30 cm und
  2 m dick) um höchstens 1 dB je 2 cm. Weiter oben schwankt er um 1 bis 2 dB, im Einzelfall 3 dB. Liegt die Quelle nur
  wenige Zentimeter über einer harten Oberseite, bleibt dicht darüber ein Sprung von 3 bis 5 dB.
  In CR3 und CR4 ändert das den Direktschall um höchstens 0,8 dB, in CR2 gar nicht; die Tabellen oben
  entstanden noch ohne diesen Anteil.
- **Frei hängende Körper:** Knapp neben ihrem Schatten zählen auch die Kanten auf der anderen Seite. Zuvor waren
  sie dort falsch gerechnet; an einer schwebenden Wand sprang der Pegel um bis zu 12 dB, jetzt
  um höchstens 1,6 dB je 2 cm.
- **Es fehlen** runde Säulen und Wege über mehr als zwei Kanten. Schallschluckende
  Flächen rechnet die Beugung als hart, der Schatten ist dort also etwas zu laut.

#### Gebeugte Reflexionen

Auch verdeckte Reflexionen ersetzt gebeugter Schall, etwa auf dem Weg Quelle – Decke – Brüstung – Platz. Vor und nach der
Beugung darf je eine Reflexion liegen, zusammen höchstens so viele wie die Ordnung der Spiegelquellen.

- **Prüfung:** Ein harter Boden wirkt wie ein Spiegel. In RS5 und RS6 liefert die Rechnung mit echtem Boden dieselben
  Wege und Pegel wie die mit gespiegeltem Körper. Ausgenommen sind Wege, die *zwischen* zwei Kanten am Boden
  reflektieren. Quelle und Platz lassen sich ohne Unterschied vertauschen.
- **Wirkung:** Groß ist sie nur im Schatten. In der Nikolauskapelle steht S3 auf der Empore. Auf 11 der 12 Plätze ihrer Messwege
  wächst der frühe Schall (Direktschall und Reflexionen bis zur 2. Ordnung) bei 1 kHz um 0,3 bis 4 dB, auf einem Platz tief hinter der Brüstung um
  33 dB: Dort kam bis dahin fast nichts an. In CR2 bis CR4 sind es im Mittel je Terz höchstens 1 dB (CR3,
  125 Hz) und ab 1 kHz höchstens 0,4 dB.
- **Die Kennwerte der Kapelle bessern sich dadurch nicht.** C80 rückt bei S3 im Bass
  weiter von der Messung weg (125 Hz: von −11,0 auf −10,4 dB, gemessen −12,6 dB), bei 1 kHz bleibt es bei
  −10,8 dB. Die mittleren Abweichungen in der Tabelle oben ändern sich höchstens in der letzten Stelle.
- **Neben dem Schatten** setzt der gebeugte Anteil weich ein wie beim Direktschall. Wege, die erst nach der Beugung
  reflektieren, haben dort oft mehr als 1 m Umweg und fallen weg. Der Pegel dieser einen Reflexion springt dadurch
  um bis zu 2,5 dB.
- **Grenzen:** Je Platz und Quelle zählen die 8 stärksten Wege. Zwei Reflexionen auf derselben Seite der Kante, am Rand einer
  Fläche gebeugter Schall ohne Hindernis und Beugung im Nachhall fehlen.
- **Aufwand:** rund 16 s je Quelle bei 2.000 Plätzen in der [Nikolauskapelle](#vergleich-mit-odeon-und-treble-nikolauskapelle-aachen)
  mit Spiegelquellen 2. Ordnung, 6 s mit 1. Ordnung und 1 s nur für den Direktschall. Für 5 Plätze in CR4 (1.677 Flächen) sind es
  rund 10 s.

### Gegenrechnung mit pyroomacoustics

Gleiche Geometrie, gleiche Absorptions- und Streugrade (1 kHz), ohne Luftdämpfung, Quelle 1, Mittel
über 5 Punkte (`validierung/gegenrechnung.py`). CR3 fitted ist das Mittel aus drei Läufen.

| Raum | Materialsatz | Streugrad | T20 wir | T20 pyroomacoustics | Eyring |
| --- | --- | --- | --- | --- | --- |
| CR2 | initial | BRAS | 1,91 s | 1,90 s | 1,77 s |
| CR2 | fitted | BRAS | 2,19 s | 2,18 s | 2,04 s |
| CR2 | fitted | 1,0 | 2,11 s | 2,11 s | 2,04 s |
| CR3 | initial | BRAS | 1,46 s | 1,54 s | 1,21 s |
| CR3 | fitted | BRAS | 1,70 s | 1,76 s | 1,39 s |
| CR3 | fitted | 1,0 | 1,57 s | 1,57 s | 1,39 s |
| CR4 | initial | BRAS | 2,14 s | 2,17 s | 1,67 s |
| CR4 | fitted | BRAS | 2,73 s | 2,80 s | 2,28 s |
| CR4 | fitted | 1,0 | 2,67 s | 2,76 s | 2,28 s |

Beide Programme stimmen auf 5 % überein und liegen gemeinsam 3 bis 30 % über Eyring.

**Seitenschallgrad LF:** In einem Quader von 22 × 14 × 9 m (Absorptionsgrad 0,25, ohne Streuung) stimmt LF an
drei Plätzen (0,22 bis 0,25) auf 0,001 mit der Summe der Spiegelquellen von pyroomacoustics überein
(`test_vergleich_pyroomacoustics.py`). Gemessene Werte zum Vergleich fehlen: Die
genutzten BRAS-Daten enthalten keine Aufnahmen mit Achtermikrofon.

### Auswertung der Messungen

T20 und EDT treffen die von BRAS veröffentlichten Kennwerte innerhalb 2,5 %. C80 liegt in CR2 im
Mittel 0,1 dB und in CR4 0,4 dB höher (einzelne Terzen in CR3 bis 0,7 dB, in CR4 bis 1,1 dB). An einem synthetischen Fall mit
bekanntem C80 ist unsere Auswertung richtig. Schneidet man dagegen das gefilterte Signal am Beginn
ab, geht die halbe Energie des Direktschalls verloren und C80 fällt rund 1 dB zu niedrig aus
(`test_direktschall_zaehlt_ganz`). Das erklärt den Unterschied vermutlich.

### Nachhallzeit aus einem Knall

Reicht statt einer Impulsantwort ein Knall? Dafür sind die je 10 gemessenen Impulsantworten von CR2, CR3 und CR4 mit
nachgebildeten Knallen gefaltet und mit rosa Rauschen gemischt (`validierung/knall.py`): der Luftballon als N-Welle von 3 ms, das
Klatschen als kurzes Rauschen um 1,5 kHz. Verglichen ist das mittlere T20 mit dem aus der Impulsantwort, jede zweite Terz
von 80 Hz bis 8 kHz.

| Aufnahme | Spitze über dem Rauschen | auswertbar | Abweichung |
| --- | --- | --- | --- |
| Luftballon | 60 dB | alle Terzen, meist alle Plätze | ab 125 Hz bis 4 %, bei 80 Hz bis 6 % |
| Luftballon | 45 dB | fast nur 125 bis 315 Hz | bis 10 % |
| Klatschen | 60 dB | ab 500 Hz gut, 315 Hz nur teilweise | ab 500 Hz bis 4 %, bei 315 Hz bis 9 % |
| Klatschen | 45 dB | 800 Hz bis 5 kHz teilweise | bis 4 % |

- **Leer statt falsch:** Eine Terz zählt nur, wenn die Spitze 35 dB über dem Rauschen liegt und der Schall am Ende
  abgeklungen ist. Ohne diese Prüfung lagen verrauschte Terzen bis Faktor 2 daneben.
- **Einzelne Treffer** in sonst zu leisen Terzen weichen bis 15 % ab. Das Programm nimmt eine Terz deshalb nur, wenn
  mindestens die Hälfte der Aufnahmen dort auswertbar ist.
- **Grenzen des Versuchs:** Die Knalle sind vereinfacht. Richtwirkung, Übersteuern und die Eigenheiten echter
  Aufnahmegeräte fehlen.

### Echo-Kriterium

Das Kriterium nach Dietsch und Kraak ist für Impulsantworten festgelegt. Das Ray Tracing liefert Energie je
Millisekunde, daraus wird es hier näherungsweise berechnet. Exponenten, Zeiten und Grenzen stehen im
[EASERA-Handbuch](https://www.afmg.eu/sites/default/files/2021-09/EASERAAppendix.pdf) (Abschnitte 3.6
und 5.4); die Originalarbeit lag nicht vor.

- **Messungen:** In CR2, CR3 und CR4 (30 Impulsantworten) liegt der Wert für Sprache zwischen 0,55 und 0,93,
  für Musik zwischen 0,54 und 0,95. Kein Platz überschreitet die Grenze. Ob dort jemand Echos hört, ist
  nicht dokumentiert. Räume mit bekanntem Echo fehlen in der Prüfung.
- **Modellsäle** mit 5.400 und 10.800 m³, je 24 Plätze, gegen eine Impulsantwort mit genauer Phase der
  frühen Reflexionen: Mit der vom Programm geforderten Strahlenzahl weicht der Wert im Mittel um höchstens
  0,03 ab, einzelne Plätze um bis zu 0,33. Dadurch lagen bei Sprache 0 bis 3 der 24 Plätze fälschlich über der
  Grenze.
- **Zu wenige Strahlen** heben den Wert an: Mit 5.000 Strahlen und 0,4 m Radius waren es 21 bis 23 falsche
  von 24. Das Programm warnt deshalb.

Nachrechnen: `python validierung/echo_kriterium.py` (rund 1 Minute).

### Flatterechos

- **Hörversuch:** Eine
  [Bachelorarbeit von A. Esselun](https://reposit.haw-hamburg.de/bitstream/20.500.12738/7920/1/Bachelorarbeit_A_Esselun.pdf)
  (HAW Hamburg 2015) ließ 15 Personen Klatschen in einem simulierten Raum von 6 × 5 × 2,4 m bewerten.
  Verändert wurde der Absorptionsgrad der beiden 5 m entfernten Längswände. Das Programm ordnet alle acht
  Varianten in derselben Reihenfolge wie die Versuchspersonen:

  | Absorptionsgrad der Wände | „flatternd“ (1 bis 5) | `hervortreten_db` |
  | --- | --- | --- |
  | 0 | 4,0 | 1,4 |
  | 0,05 | 3,1 | 1,2 |
  | 0,1 | 2,7 | 0,8 |
  | 0,15 | 2,3 | 0,5 |
  | 0,2 | 2,1 | 0,1 |
  | 0,25 | 1,9 | −0,3 |
  | 0,3 | 1,6 | −0,9 |
  | 0,5 überall (Vergleich) | 1,5 | −9,1 |

  Die Grenze 0 dB ist nach dieser Tabelle gewählt, die Tabelle bestätigt sie also nicht unabhängig. Es ist
  ein Raum mit einem Wandabstand. Messungen in Räumen mit bekanntem Flatterecho fehlen.
- **Impulse:** stimmen mit den Spiegelquellen des Programms auf 0,05 dB überein (`test_flatterecho.py`).
- **Übriger Nachhall:** Im halligen Saal (20 × 12 × 8 m) liegt er höchstens 0,5 dB neben Eyring. Mit harten
  glatten Längswänden und sonst gedämpften Flächen klingt er langsamer ab, nach 7 Umläufen liegt er 5 dB
  höher (Mittel aus 24 Läufen, einzelne 3 bis 7 dB), im Beispielsaal aus dem Baukasten bis zu 14 dB. Deshalb rechnet das Programm ihn mit Ray Tracing.

- **Pendelwege im Nachhall:** Schall, der zwischen zwei parallelen Ebenen pendelt, höchstens mit einer
  Zwischenreflexion an Boden, Decke oder Seitenwand, kommt aus exakten Spiegelquellen statt aus Strahlen.
  Zwischen zwei harten Wänden stimmt die Energie je Zeitschritt mit der analytischen Lösung überein
  (`test_pendelwege.py`). Im Mittel ändert sich nichts, der Zufall wird kleiner. T20 bei 1 kHz, 10.000 Strahlen,
  16 Läufe, Mittelwert ± Standardabweichung (`validierung/pendelwege.py`, rund 1 Minute):

  | Raum | nur Strahlen | mit Pendelwegen |
  | --- | --- | --- |
  | Saal 20 × 12 × 8 m, Längswände hart | 1,39 ± 0,39 s | 1,34 ± 0,15 s |
  | Quader 9 × 6 × 4 m, zwei Wandpaare | 0,70 ± 0,16 s | 0,64 ± 0,05 s |
  | Arni, nur Ost- und Westwand hart, Streugrad 0,05 | 0,72 ± 0,11 s | 0,73 ± 0,10 s |
  | ebenso, Streugrad 0,02 | 0,84 ± 0,09 s | 0,84 ± 0,08 s |

  In Arni hilft es kaum. Vermutlich überwiegt dort Schall, der erst einmal gestreut wird und dann pendelt; den
  verfolgen weiter die Strahlen. Der Mehraufwand beträgt 13 bis 17 %. Bei sehr vielen Plätzen in kleinen
  halligen Räumen entfallen die Pendelwege ganz oder teilweise, dann zählen die Strahlen sie wie bisher.
- **Nur genau parallele Ebenen:** Schon leicht schräge Wände rechnet das Programm wie bisher mit Strahlen.

Nachrechnen: `python validierung/flatterecho.py` (rund 15 s).

### Ungleichmäßiger Nachhall

Dämpfen nur einzelne Flächen, hängt T30 stark vom Streugrad ab. Vor welchen Räumen das Programm deshalb warnt, ist an 72 Fällen
festgelegt: Quader mit verschieden verteilter Dämpfung, der Beispielsaal, die drei BRAS-Räume, 42 Zustände von Arni und die
Nikolauskapelle. Maß für den Einfluss ist T30 mit halbem gegen T30 mit doppeltem Streugrad, Mittel der Oktaven 500 Hz und 1 kHz.
Gewarnt wird, wenn eines von beiden zutrifft:

- **Vor der Rechnung:** Nach Eyring klingt der Schall im ganzen Raum mindestens dreimal so schnell ab wie in der Ebene, in der er am
  längsten bleibt. Ein Würfel mit gleichen Flächen hat den Wert 3π/8 = 1,18.
- **Nach der Rechnung:** T30 ist mindestens das 1,5-Fache des Werts nach Eyring.

| Räume | Anzahl | Streugrad ändert T30 mindestens um Faktor 1,5 | davon erkannt | Hinweise insgesamt | davon Faktor unter 1,3 |
| --- | --- | --- | --- | --- | --- |
| zum Festlegen | 72 | 24 | 21 | 27 | 2 |
| Quader mit zufälligen Maßen, nicht zum Festlegen benutzt | 28 | 12 | 11 | 16 | 1 |

- **Validierte Räume ohne Hinweis:** BRAS (Ebene höchstens 1,85, T30 höchstens das 1,27-Fache) und die Nikolauskapelle (1,22 und 1,02)
  liegen deutlich unter beiden Grenzen.
- **Eyring allein reicht nicht:** Bei Streugrad 0,3 und nur einer dämpfenden Fläche liegt T30 teils nur 30 bis 50 % über Eyring, der
  Streugrad ändert es trotzdem um den Faktor 2 bis 3.
- **Übersehen** werden vor allem Räume mit einem dämpfenden Wandpaar und Zustände von Arni mit Faktoren von 1,5 bis 1,7.
- **Grenzen der Prüfung:** Je Fall und Streugrad ein Lauf mit 10.000 Strahlen, der Zufall ändert die Faktoren spürbar. Geprüft ist der
  Einfluss des Streugrads in der Simulation, nicht die Abweichung von Messungen.

Nachrechnen: `python validierung/ungleichmaessig.py` und `… zufall` (je rund 1 Minute).

### Einfluss geschätzter Materialwerte

Liegt die gemessene Nachhallzeit in dem Bereich, den *Einfluss geschätzter Materialwerte auf T30* nennt? Mittel der Oktaven 500 Hz und
1 kHz und der Plätze, 13 Läufe mit je 10.000 Strahlen. Gemessen ist T30, bei Arni T20.

| Räume | Fälle | nur Zufall und Streugrad (halb bis doppelt) | dazu Absorptionsgrad ±20 % |
| --- | --- | --- | --- |
| BRAS (3 Räume, je 2 Materialsätze) und Nikolauskapelle | 7 | 1 | 5 |
| Arni, 11 Zustände, nicht angepasste Materialwerte | 11 | 1 | 2 |

- **Der Streugrad allein reicht nicht.** Bei der Nikolauskapelle ergäbe er 4,28 bis 4,35 s, gemessen sind 4,55 s. Deshalb gehört der Absorptionsgrad
  dazu (entschieden am 31.12.2026), mit ihm sind es 3,63 bis 5,32 s.
- **Auch der ganze Bereich ist keine Genauigkeitsangabe.** Außerhalb liegen BRAS CR3 (1,31 s, Bereich ab 1,34 bzw. 1,40 s) und neun Zustände
  von Arni, dort rechnet das Modell bis zu 2,2-mal so lang wie gemessen. Das Programm schreibt deshalb dazu, dass andere Fehler im Modell dazukommen.
- **Die ±20 % sind eine Annahme** und nicht an diesen Räumen angepasst. Mit ±30 % kämen in einer Vorprüfung keine weiteren Fälle dazu.

Nachrechnen: `python validierung/materialeinfluss.py` (rund 1 Minute).

### Strahlen aufteilen statt würfeln

Trifft ein Strahl eine Fläche, entscheidet der Zufall, ob er gespiegelt oder gestreut weiterläuft. Der Vorschlag war, ihn bei den ersten
Reflexionen stattdessen aufzuteilen: gespiegelt mit dem Anteil 1 − s, dazu gestreute Strahlen mit zusammen s. Gemessen am 31.12.2026
mit einer geänderten Kopie des Python-Strahlengangs, je 40 Startwerte. Alle Varianten verfolgen gleich viele Wegstücke, ohne Aufteilen
sind das 8000 Strahlen. Angegeben ist der Gewinn: Varianz ohne Aufteilen durch Varianz mit Aufteilen, über 1 ist besser.

| Raum | T30, 1 Reflexion | T30, 3 Reflexionen | T30, 6 Reflexionen | C80, 1 Reflexion | C80, 3 Reflexionen | C80, 6 Reflexionen |
| --- | --- | --- | --- | --- | --- | --- |
| Beispielsaal | 0,93 | 0,34 | 0,23 | 0,63 | 0,63 | 0,42 |
| Quader, nur Decke dämpft, s 0,1 | 0,48 | 0,79 | 0,41 | 0,80 | 0,50 | 0,41 |
| Quader, nur Decke dämpft, s 0,3 | 0,87 | 1,03 | 0,59 | 0,94 | 1,57 | 0,90 |
| Quader, nur Boden dämpft, s 0,1 | 1,05 | 1,16 | 0,76 | 0,74 | 0,49 | 0,40 |
| Quader, alles α 0,25, s 0,1 | 0,65 | 0,28 | 0,34 | 0,82 | 0,68 | 0,46 |

- **Kein Einbau.** Bei T30 ist kein Gewinn gesichert, bei C80 nur in einem von 15 Fällen. Meist streuen die Werte stärker. Mit drei statt einem
  gestreuten Strahl je Reflexion wird es noch schlechter (C80 0,16 bis 0,94).
- **Vermutlicher Grund:** Die Teilstrahlen tragen sehr verschiedene Energien, und bei gleichem Aufwand starten weniger Strahlen in
  verschiedene Richtungen. Das wiegt schwerer als der eingesparte Zufall.
- **Grenzen der Prüfung:** Die Varianzverhältnisse selbst sind unsicher, bei T30 oft um den Faktor 2. Gegen den Zufall hilft weiterhin nur eine
  größere Strahlenzahl.

## Raummodelle

BRAS liefert die Räume nur als SketchUp-Dateien, sie wurden als OBJ exportiert. Geprüft (`test_bras.py`):

- Die Fläche jedes Materials stimmt in allen drei Räumen auf 0,01 m² mit der Angabe von BRAS überein,
  das Volumen auf 0,03 %.
- Die Laufzeiten der Messungen passen auf 0,3 m zu den Abständen der Quellen und Mikrofone.
- CR3 und CR4 enthalten im Original einzelne Splitter mit offenen Kanten oder Doppelflächen, die
  `Raum.pruefe` meldet. Verloren ging dadurch höchstens 1 von 120.000 Strahltreffern.

## Vergleich selbst rechnen

Die Daten liegen nicht im Repository. Aus den BRAS-Archiven werden diese Dateien gebraucht
(CRx: CR2 bis CR4):

| Ziel unter `$AKUFORA_DATEN/referenzdaten/bras/` | Herkunft |
| --- | --- |
| `CRx/RIRs/CRx_RIR_*_Dodecahedron.wav` | `1_scene_descriptions-CRx.zip`, `RIRs/wav` |
| `CRx/kennwerte/Evaluation_CRx_*.txt` | `4_additional_data.zip`, `Room acoustic parameters/data` |
| `materialien/initial/mat_CRx_*.csv` | `3_surface_descriptions.zip`, `_csv/initial_estimates` |
| `materialien/fitted/mat_CRx_*.csv` | `3_surface_descriptions.zip`, `_csv/fitted_estimates` |
| `materialien/beschreibung/mat_CRx.txt` | `3_surface_descriptions.zip`, `_descr` |
| `konvertierung/obj/CRx.obj` | `1_scene_descriptions-CRx.zip`, `Geometry/CRx.skp`, als OBJ mit Materialnamen, m, y oben |

Die Arni-Messungen lädt `python validierung/arni_laden.py` selbst (210 Impulsantworten, rund 90 MB, 5 Minuten).
Der Vergleich `python validierung/arni.py` dauert rund 17 Minuten.

Die Beugungsszenen von BRAS (26 MB) lädt `python validierung/bras_beugung.py laden`; der Vergleich dauert wenige
Sekunden.

Die Daten der Nikolauskapelle (270 MB) lädt `python validierung/nikolauskapelle.py laden`; der Vergleich
`python validierung/nikolauskapelle.py` dauert gut eine Minute.

Die Knalle rechnet `python validierung/knall.py` in rund einer Minute, je Raum auch einzeln (`knall.py CR2`).

Danach im Ordner `python` (Beispiel für PowerShell; CR2 dauert rund 2, CR3 rund 3, CR4 rund 7 Minuten):

```
$env:AKUFORA_DATEN = "D:\dev\akufora"
python validierung/bras.py CR4 initial 2000
```

Der Bassbereich von CR2 dauert rund 4 Minuten je Materialsatz, mit `gemeinsam`, die Wandvarianten,
die Maßprüfung, die Breitband-Antwort und die Gitterstreuung je 2 bis 4, die Übergangsfrequenz
rund 15, die Quadermoden rund 1:

```
python validierung/bras_bass.py fitted 14
python validierung/bras_bass.py fitted 14 gemeinsam
python validierung/bras_weiche.py
python validierung/bras_positionen.py
python validierung/bras_wand.py
python validierung/bras_masse.py
python validierung/bras_breitband.py fitted 1000
python validierung/bras_uebergang.py fitted
python validierung/gitterstreuung.py
python validierung/quadermoden.py
python validierung/bass_absorption.py CR2
python validierung/bass_absorption.py arni
python validierung/reflektor.py
python validierung/cardioid.py
```

Der Vergleich mit PFFDTD braucht dessen Quelltext in `$AKUFORA_DATEN/vergleich/pffdtd/quelle` und eine
eigene Python-Umgebung daneben in `venv`; die Pakete nennt der Kopf des Skripts. Der Quader dauert rund
1 Minute, der gedrehte Quader höchstens 5 und CR2 rund 9:

```
python validierung/pffdtd.py quader
python validierung/pffdtd.py gedreht
python validierung/pffdtd.py cr2
```

Ohne gesetzte Variable werden die zugehörigen Tests übersprungen.
