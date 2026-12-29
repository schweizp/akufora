# Rechenkern in C++

Der Kern in `cpp/` übernimmt Schritt für Schritt die Rechnungen des Python-Prototyps. Die Python-Schnittstelle
bleibt gleich: Ist der Kern gebaut, nutzt ihn das Paket `akufora` von selbst, sonst rechnet Python.

| Teil | im Kern | Bemerkung |
| --- | --- | --- |
| Geometrie: Polygon, Raum, Volumen | ja | `geometrie.hpp` |
| Freie Sicht, nächste getroffene Fläche, Punkt in Fläche | ja | nutzen Spiegelquellen, Beugung, Ray Tracing und die FDTD bei gerichteten Quellen |
| Statistik: Sabine, Eyring, Schröder-Frequenz | ja | noch nicht an Python angebunden |
| Ray Tracing: Strahlen verfolgen, Energie in den Empfangskugeln | ja | `raytracing.hpp`; Startrichtungen, Richtwirkung und Pendelwege kommen aus Python |
| FDTD: Zeitschritte mit Wandkreisen, Schwingern, Quellen und Empfängern | ja | `fdtd.hpp` |
| FDTD-Gitter: Zellen mit dem Raum schneiden, Wandflächen zuordnen | ja | `gitter.hpp`; dünne Hindernisse, Stabilitätsgrenze und Koeffizienten rechnet Python |
| Spiegelquellen suchen, alle Anteile phasenrichtig summieren | ja | `spiegelquellen.hpp`; Pegel und Phase jedes Anteils rechnet Python |
| Beugung: Kanten und freie Wege suchen, Beugungsformel (UTD) | ja | `beugung.hpp`, `beugungsformel.hpp` |
| Auswertung: Impulsantworten in Terzen filtern, Kennwerte aus Abklingkurven | ja | `auswertung.hpp`; STI, Echo-Kriterium und Pegel rechnet Python |
| Pendelwege | nein | rechnen in Python, fragen den Kern nur nach Strahlen; ihr Anteil an der Rechenzeit ist sehr klein |

## Bauen

Compiler, CMake und Ninja wie im [README](../README.md) beschrieben, dazu die Umgebung `.venv` mit dem Paket
`akufora`. Beim ersten Mal lädt CMake Embree, oneTBB und pybind11 als offizielle Pakete (rund 100 MB, entpackt
rund 400 MB in `build/_pakete`) und prüft ihre Prüfsummen.

```
cmake --preset python-msvc && cmake --build --preset python-msvc && ctest --preset python-msvc   # Windows, Developer PowerShell
cmake --preset python && cmake --build --preset python && ctest --preset python                  # Linux/macOS
```

Stand der Prüfung:

| System | Kern und C++-Tests | Python-Modul und Python-Tests |
| --- | --- | --- |
| Windows (MSVC) | bestanden | bestanden |
| Linux (Debian 12, GCC 12, Python 3.11) | bestanden | bestanden |
| macOS (Apple Silicon, CI, Python 3.12) | bestanden | bestanden |
| macOS (Intel) | nur übersetzt, nicht ausgeführt | nur übersetzt, nicht ausgeführt |

- **Apple Silicon:** Das oneTBB-Paket für macOS enthält nur Programme für Intel. CMake baut oneTBB dort aus dem
  Quelltext. Auf anderen Systemen geht das mit `-DAKUFORA_TBB_QUELLTEXT=ON`.
- **CI:** `.github/workflows` baut und testet auf allen drei Systemen, unter macOS nur auf Apple Silicon.
  Die Python-Tests laufen dort ohne und mit Kern. Seit dem 26.12.2026 bestehen alle Jobs. Tests, die
  Referenzdaten brauchen, überspringen sich in der CI.

Das Modul `_kern` landet mit seinen Bibliotheken in `python/src/akufora/` und wird nicht eingecheckt.
Nach einem Wechsel der Python-Version muss es neu gebaut werden.

- `AKUFORA_KERN=python` schaltet den Kern ab, zum Beispiel zum Vergleichen.
- `AKUFORA_KERN=cpp` verlangt ihn: Fehlt er, gibt es eine Fehlermeldung statt der langsamen Rechnung.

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

Spiegelquellen und Beugung sind mit und ohne Kern dieselben: In einem Saal mit neun Stützen und 40 Hörplätzen
waren alle Folgen und Plätze gleich, der Druck wich um höchstens 3 · 10⁻¹⁶ des größten Werts ab. Seit auch die
Beugungsformel im Kern rechnet, weicht der Druck eines gebeugten Wegs um höchstens 2 · 10⁻¹³ seines größten Werts
ab (185.000 Wege im großen Saal), weil der Kern das Fresnel-Integral anders berechnet als SciPy.

Die FDTD rechnet im Kern in derselben Reihenfolge wie in Python. In einem Saal mit schrägen Wänden, Wandkreisen und
Schwingern waren die Druckverläufe unter Windows Bit für Bit gleich, mit 32 und mit 64 Bit. Die Zahl der Threads
ändert nichts. Auch das Gitter ist dasselbe: In einem Saal mit 40 Stützen waren Volumen, Öffnungen und Wandflächen
aller Zellen gleich.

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
| Spiegelquellen und Beugung, eine Kugelquelle | über 100 s (abgebrochen) | 3 s |
| Spiegelquellen und Beugung, vier Lautsprecher | nicht gemessen | 12 s |
| Ray Tracing, eine Kugelquelle | 12,5 s | 0,6 s |
| Ray Tracing, vier Lautsprecher mit Publikum | 135 s | 2,2 s |

Danach kamen die Beugungsformel und eine schnellere Wegsuche in den Kern. Gemessen am 27.12.2026 auf demselben, dabei
anderweitig belasteten Rechner: Spiegelquellen und Beugung mit vier Lautsprechern brauchen 10 s statt 24,5 s. Beide
Werte sind untereinander vergleichbar, aber nicht mit der Tabelle.

Zeitschritte der FDTD im fächerförmigen Saal, bis 250 Hz (`validierung/fdtd_aufwand.py`):

| Saal | Zellen | Rechnen je Sekunde Schall, Python | mit Kern |
| --- | --- | --- | --- |
| 1.000 m³ | 0,6 Mio. | 0,3 min | 1 s |
| 4.100 m³ | 2,3 Mio. | 0,8 min | 4 s |
| 12.500 m³ | 6,9 Mio. | 2,2 min | 6 s |

Die ganze Simulation des großen Saals (eine Kugelquelle, 4,4 s Schall im Bass) dauert damit rund 37 s statt über
8 min, davon entfallen 33 s auf den Bass. Der Aufbau des Gitters braucht davon rund 5 s (nur Python: 21 s).

Bei der FDTD bremst der Arbeitsspeicher. Der Kern lässt deshalb mehrere Zeitschritte dicht hintereinander durch den
Raum laufen, solange die Werte noch im Cache liegen: Zeitschritt n + 1 folgt eine Ebene hinter Zeitschritt n. Die
Größe dieses Fensters (`kFensterBytes` in `cpp/src/fdtd.cpp`) ist auf dem i5-13500 mit 24 MB L3-Cache gemessen. Auf
anderen Prozessoren kann ein anderer Wert schneller sein, das Ergebnis ändert er nicht.

Breitband-Impulsantwort im Stadtsaal (2.963 m³, sechs Lautsprecher, 100.000 Strahlen, Spiegelquellen 2. Ordnung,
4,1 s), gemessen am 29.12.2026: Vor der Umstellung summierte Python die Reflexionen, das brauchte allein rund 2,1 s je
Platz. Im Kern (`spektrum_kohaerent`) sind es 0,006 s, die Spektren weichen um höchstens 10⁻¹² des größten Werts ab. Eine Fläche mit
2.576 Plätzen braucht damit 317 s:

| Schritt | Dauer |
| --- | --- |
| Ray Tracing | 166 s |
| Kenngrößen | 63 s |
| Nachhall und Zusammensetzen | 42 s |
| Reflexionen und Beugung suchen und summieren | 24 s |
| FDTD bis 250 Hz | 21 s |

Auswertung einer Impulsantwort von 4 s je Platz, gemessen am 29.12.2026 am Stadtsaal mit 168 Plätzen: Vorher kostete jede
Größe beim Umschalten der Karte 22 s (0,13 s je Platz). Jetzt entstehen alle Größen zusammen in rund 4 s (0,025 s je
Platz) am Ende der Rechnung, das Umschalten dauert unter 0,1 s.

Der Kern verteilt die Strahlen mit oneTBB auf alle Prozessorkerne. Bei Ray Tracing und FDTD begrenzt die
Einstellung `kerne` die Zahl der Threads.
