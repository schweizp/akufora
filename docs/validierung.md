# Validierung mit gemessenen Räumen

Stand: 23.12.2026. Analytische Fälle und der Vergleich mit pyroomacoustics stehen in den Tests
unter `python/tests`.

## BRAS CR2: Seminarraum, 145 m³

Quelle: Aspöck et al., [BRAS – Benchmark for Room Acoustical Simulation](https://doi.org/10.14279/depositonce-6726.3),
Version 3, 2020, CC BY-SA 4.0. Mittel über 2 Quellen- und 5 Mikrofonpositionen, 3.000 Strahlen je
Terzband. „Initial“ sind unabhängig bestimmte Materialdaten, „fitted“ wurden von BRAS an die
gemessene Nachhallzeit angepasst und belegen deshalb keine eigenständige Vorhersage.

| Terz | T20 Messung | T20 initial | T20 fitted | C80 Messung | C80 initial | C80 fitted |
| --- | --- | --- | --- | --- | --- | --- |
| 500 Hz | 2,01 s | 2,02 s | 2,34 s | −1,9 dB | −1,0 dB | −1,9 dB |
| 1 kHz | 1,94 s | 1,91 s | 2,18 s | −0,3 dB | −0,7 dB | −1,5 dB |
| 2 kHz | 1,72 s | 1,54 s | 1,77 s | −0,3 dB | 0,5 dB | −0,4 dB |
| 4 kHz | 1,60 s | 1,24 s | 1,71 s | 0,2 dB | 1,9 dB | −0,1 dB |
| 8 kHz | 0,93 s | 0,69 s | 0,96 s | 3,8 dB | 6,3 dB | 3,7 dB |

Mittlere Abweichung von 500 Hz bis 8 kHz (alle Terzen):

| Materialsatz | T20 | EDT | C80 | Ziel (Pflichtenheft) |
| --- | --- | --- | --- | --- |
| initial | 12,8 % (meist zu kurz) | 13,7 % | 1,2 dB | T30 5 %, C80 1 dB |
| fitted | 8,4 % (zu lang) | 6,9 % | 0,4 dB | T30 5 %, C80 1 dB |

**Einordnung**

- Die Auswertung der Messung trifft die von BRAS veröffentlichten Kennwerte (T20 und EDT innerhalb
  2,5 %, C80 innerhalb 0,4 dB).
- Das Ziel für die Nachhallzeit ist noch nicht erreicht. Mit „initial“ überwiegt in den Höhen die
  Unsicherheit der Materialdaten.
- Mit „fitted“ fehlen dem Modell rund 12 m² Oberfläche (188 statt etwa 200 m²): Die Geometrie ist
  aus dem Raumplan rekonstruiert, Fensternischen und Heizkörperverkleidungen fehlen. Um 500 Hz
  verlängert zusätzlich der niedrige Streugrad (0,05) den Nachhall.
- Unter 250 Hz ist die geometrische Akustik in diesem Raum nicht gültig; der Vergleich mit FDTD
  steht aus.

## Vergleich selbst rechnen

Die Daten liegen nicht im Repository. Aus den BRAS-Archiven werden diese Dateien gebraucht:

| Ziel unter `$RAUMAKUSTIK_DATEN/referenzdaten/bras/` | Herkunft |
| --- | --- |
| `CR2/RIRs/CR2_RIR_*_Dodecahedron.wav` | `1_scene_descriptions-CR2.zip`, `RIRs/wav` |
| `CR2/kennwerte/Evaluation_CR2_*.txt` | `4_additional_data.zip`, `Room acoustic parameters/data` |
| `materialien/initial/mat_CR2_*.csv` | `3_surface_descriptions.zip`, `_csv/initial_estimates` |
| `materialien/fitted/mat_CR2_*.csv` | `3_surface_descriptions.zip`, `_csv/fitted_estimates` |

Danach im Ordner `python` (Beispiel für PowerShell):

```
$env:RAUMAKUSTIK_DATEN = "D:\dev\raumakustik-sim"
python validierung/bras_cr2.py initial 3000
```

Ohne gesetzte Variable werden die zugehörigen Tests übersprungen.
