# Rechenkern in C++

Der Kern in `cpp/` übernimmt Schritt für Schritt die Rechnungen des Python-Prototyps. Die Python-Schnittstelle
bleibt gleich: Ist der Kern gebaut, nutzt ihn das Paket `raumakustik` von selbst, sonst rechnet Python.

| Teil | im Kern | Bemerkung |
| --- | --- | --- |
| Geometrie: Polygon, Raum, Volumen | ja | `geometrie.hpp` |
| Freie Sicht, nächste getroffene Fläche, Punkt in Fläche | ja | nutzen Spiegelquellen, Beugung, Ray Tracing und die FDTD bei gerichteten Quellen |
| Statistik: Sabine, Eyring, Schröder-Frequenz | ja | noch nicht an Python angebunden |
| Ray Tracing: Strahlen verfolgen, Energie in den Empfangskugeln | ja | `raytracing.hpp`; Startrichtungen, Richtwirkung und Pendelwege kommen aus Python |
| Spiegelquellen, Beugung, Pendelwege, FDTD | nein | rechnen in Python, fragen den Kern nur nach Strahlen |

## Bauen

Compiler, CMake und Ninja wie im [README](../README.md) beschrieben, dazu die Umgebung `.venv` mit dem Paket
`raumakustik`. Beim ersten Mal lädt CMake Embree, oneTBB und pybind11 als offizielle Pakete (rund 100 MB, entpackt
rund 400 MB in `build/_pakete`) und prüft ihre Prüfsummen.

```
cmake --preset python-msvc && cmake --build --preset python-msvc && ctest --preset python-msvc   # Windows, Developer PowerShell
cmake --preset python && cmake --build --preset python && ctest --preset python                  # Linux/macOS
```

Das Modul `_kern` landet mit seinen Bibliotheken in `python/src/raumakustik/` und wird nicht eingecheckt.
Nach einem Wechsel der Python-Version muss es neu gebaut werden.

- `RAUMAKUSTIK_KERN=python` schaltet den Kern ab, zum Beispiel zum Vergleichen.
- `RAUMAKUSTIK_KERN=cpp` verlangt ihn: Fehlt er, gibt es eine Fehlermeldung statt der langsamen Rechnung.

## Genauigkeit

Embree rechnet mit einfacher Genauigkeit. Es sucht deshalb nur die Flächen, deren Hüllquader ein Strahl trifft;
den Schnitt selbst rechnet der Kern mit doppelter Genauigkeit und denselben Toleranzen wie Python.
`python/tests/test_kern.py` vergleicht beide Wege: 20.000 Strecken und Strahlen je Raum ergeben dieselben Flächen,
auch bei einem Modell in Landeskoordinaten weit weg vom Ursprung.

Beim Ray Tracing würfelt der Kern anders als Python, sobald Flächen streuen:

- **Ohne Streuung** ergeben beide Wege dieselben Kurven (Test auf 10⁻⁶).
- **Mit Streuung** stimmen sie im Mittel überein. In einem Quader mit je Terz verschiedener Streuung (674 Läufe
  im Kern, 318 in Python) weicht die Energie je Zeitabschnitt und Terz um höchstens 0,25 % ab, das liegt innerhalb
  der Schwankung.
- **Großer Saal mit vier Lautsprechern und Publikum:** Mittel aus 5 Läufen im Kern gegen einen Lauf in Python.
  T30 weicht in fünf Terzen von 125 Hz bis 4 kHz um höchstens 1,7 % ab, C80 und Pegel um höchstens 0,1 dB.
- **Wiederholbar:** Gleiche Angaben und gleicher Startwert ergeben auf demselben Rechner Bit für Bit dasselbe,
  unabhängig von der Zahl der Threads. Ein Startwert liefert mit und ohne Kern verschiedene Zufallszahlen.

## Tempo

Audimax aus BRAS (CR4, 1.677 Flächen), i5-13500:

| Abfrage | Python | Kern | Faktor |
| --- | --- | --- | --- |
| Freie Sicht | 0,05 Mio. je s | 53 Mio. je s | rund 1.000 |
| Nächste Fläche | 0,04 Mio. je s | 27 Mio. je s | rund 700 |

Die ganze Rechnung wird weniger schneller, weil ihr Rest noch in Python läuft. Großer Saal mit 1.968 Flächen und
100 Hörplätzen (`validierung/gesamtzeit.py`):

| Stufe | Python | mit Kern |
| --- | --- | --- |
| Spiegelquellen, eine Kugelquelle | 3,1 s | 1,6 s |
| Ray Tracing, eine Kugelquelle | 12,5 s | 0,6 s |
| Ray Tracing, vier Lautsprecher mit Publikum | 135 s | 2,2 s |

Der Kern verteilt die Strahlen mit oneTBB auf alle Prozessorkerne. Beim Ray Tracing begrenzt die Einstellung
`kerne` die Zahl der Threads.
