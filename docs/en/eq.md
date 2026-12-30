# EQ and crossovers

[Deutsche Fassung](../eq.md)

Each source can have any number of filters in series. They act on magnitude and phase and apply in all methods, from direct sound to impulse response.

```python
from akufora import Glocke, Hochpass, Tiefpass

sub = subwoofer.quelle((1, 3, 0.5), filter=Tiefpass(100))
top = topteil.quelle((1, 3, 3), filter=[Hochpass(100), Glocke(2500, -4, 2)], verzoegerung_s=0.002)
```

| Filter | Settings | File (`art`) |
| --- | --- | --- |
| `Hochpass`, `Tiefpass` (high-pass, low-pass) | cut-off frequency in Hz, `ordnung` (order, 1 to 8, preset 4), `bauart` (type) | `hochpass`, `tiefpass` |
| `Glocke` (bell) | centre frequency in Hz, gain in dB, `guete` (Q, preset 1.4) | `glocke` |
| `TerzEQ` (third-octave EQ) | 28 values in dB, one per third-octave band from 20 Hz to 10 kHz | `terz-eq` |

- **Order:** 6 dB per octave and order. 24 dB per octave is order 4.
- **Type:** `"linkwitz-riley"` (preset, even order only, −6 dB at the cut-off frequency) or `"butterworth"` (−3 dB).
- **Crossover:** Linkwitz-Riley high-pass and low-pass with the same frequency add up to a flat level if both loudspeakers are equally far away. With 12 and 36 dB per
  octave, one path has to be inverted for this (`invertiert=True`).
- **Q:** Centre frequency divided by bandwidth, measured at half the gain in dB. One octave corresponds to 1.4, one third octave to 4.3. Some controllers measure bandwidth
  differently; the curve then deviates for the same number.
- **Third-octave EQ:** Between the bands the level runs straight over logarithmic frequency, outside them the edge value applies. The phase is that of a minimum-phase filter; an
  EQ with linear phase (FIR) behaves differently.
- Measured data of loudspeakers often already contains the manufacturer's crossover and EQ. Do not enter these again.

## Accuracy

Third-octave levels are averaged over eight sub-bands per band so that steep slopes, narrow bells and the phases at the crossover are included correctly. In the test case with sub,
top and a narrow bell, the deviation from a calculation with 400 frequencies per band is below 0.15 dB.

In the reverberation only the energy counts. The delay caused by the filters themselves (a few milliseconds at low cut-off frequencies) is therefore missing in energy-time curves and
reflectograms; it is included in direct sound, FDTD and the directional parts of the impulse response.
