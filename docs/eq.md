# EQ und Frequenzweichen

[English version](en/eq.md)

Jede Quelle kann beliebig viele Filter in Reihe haben. Sie wirken auf Betrag und Phase und gelten in
allen Verfahren, vom Direktschall bis zur Impulsantwort.

```python
from akufora import Glocke, Hochpass, Tiefpass

sub = subwoofer.quelle((1, 3, 0.5), filter=Tiefpass(100))
top = topteil.quelle((1, 3, 3), filter=[Hochpass(100), Glocke(2500, -4, 2)], verzoegerung_s=0.002)
```

| Filter | Angaben | Datei (`art`) |
| --- | --- | --- |
| `Hochpass`, `Tiefpass` | Grenzfrequenz in Hz, `ordnung` (1 bis 8, voreingestellt 4), `bauart` | `hochpass`, `tiefpass` |
| `Glocke` | Mittenfrequenz in Hz, Verstärkung in dB, `guete` (voreingestellt 1,4) | `glocke` |
| `TerzEQ` | 28 Werte in dB, einer je Terz von 20 Hz bis 10 kHz | `terz-eq` |

- **Ordnung:** 6 dB je Oktave und Ordnung. 24 dB je Oktave sind Ordnung 4.
- **Bauart:** `"linkwitz-riley"` (voreingestellt, nur gerade Ordnung, −6 dB bei der Grenzfrequenz) oder
  `"butterworth"` (−3 dB).
- **Übernahme:** Hoch- und Tiefpass nach Linkwitz-Riley mit gleicher Frequenz ergeben zusammen einen
  ebenen Pegel, wenn beide Boxen gleich weit entfernt sind. Bei 12 und 36 dB je Oktave gehört dafür
  ein Weg umgepolt (`invertiert=True`).
- **Güte:** Mittenfrequenz durch Bandbreite, gemessen bei halber Verstärkung in dB. Eine Oktave
  entspricht 1,4, eine Terz 4,3. Manche Controller messen die Bandbreite anders, dann weicht die
  Kurve bei gleichem Zahlenwert ab.
- **Terz-EQ:** Zwischen den Terzen verläuft der Pegel gerade über der logarithmischen Frequenz, außerhalb
  gilt der Randwert. Die Phase gehört zu einem Minimalphasenfilter; ein EQ mit linearer Phase (FIR) verhält
  sich anders.
- Messdaten von Lautsprechern enthalten oft schon Weiche und EQ des Herstellers. Diese nicht noch
  einmal eintragen.

## Genauigkeit

Terzpegel werden über acht Teilbänder je Terz gemittelt, damit steile Flanken, schmale Glocken und die
Phasen an der Übernahme richtig eingehen. Im Testfall mit Sub, Topteil und schmaler Glocke liegt die
Abweichung von einer Rechnung mit 400 Frequenzen je Terz unter
0,15 dB.

Im Nachhall zählt nur die Energie. Die Verzögerung durch die Filter selbst (wenige Millisekunden an
tiefen Grenzfrequenzen) fehlt deshalb in Energie-Zeit-Kurven und Reflektogrammen, in Direktschall,
FDTD und den gerichteten Anteilen der Impulsantwort ist sie enthalten.
