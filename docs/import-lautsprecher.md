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
Richtcharakteristik ansehen.

| Datei | Fehler | Abhilfe |
| --- | --- | --- |
| Genelec 8030B, [Aalto-Universität](https://zenodo.org/records/10255555), CC BY 4.0 | Winkel sind als Meter beschriftet, Azimut im Uhrzeigersinn | Import bricht ab; `positionen=lambda p: p * [-1, 1, 1]` |
| ITA-Dodekaeder (BRAS), [Beispiel der SOFA-Konvention](https://sofacoustics.org/data/examples/), CC BY-SA 4.0 | Imaginärteil fehlt bei Hoch- und Mitteltöner | Import warnt; diese beiden Messungen sind unbrauchbar |

Mit der Korrektur ist der Genelec plausibel: links und rechts gleich, im Bass fast kugelförmig, ab
1 kHz hinten mehr als 10 dB leiser (`test_gemessener_studiomonitor`). Für diesen Test liegt die Datei unter
`$RAUMAKUSTIK_DATEN/referenzdaten/aalto_lautsprecher/`.
