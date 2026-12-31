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
| Auswertung: Impulsantworten in Terzen filtern, Kennwerte aus Abklingkurven | ja | `auswertung.hpp`; dazu das Echo-Kriterium für Impulsantworten. STI und Pegel rechnet Python |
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

## Grafikkarte

Das Ray Tracing läuft wahlweise auf der Grafikkarte (`akufora/gpu.py`, Shader in `daten/strahlen.wgsl`). Das Paket
[wgpu](https://github.com/pygfx/wgpu-py) spricht sie unter Windows und Linux über Vulkan an, unter macOS über Metal. Es
gehört zu den Extras `gpu`, `desktop` und `dev`. Spiegelquellen, Beugung und FDTD rechnen auf dem Prozessor.
Bei der Impulsantwort laufen Karte und Prozessor gleichzeitig: Während die Karte die Strahlen verfolgt, rechnet der Prozessor die FDTD
(`fortschritt.gleichzeitig`). Am Ergebnis ändert das nichts.

- **Von selbst** rechnet die Karte ab 300 Plätzen und 10 Mio. Paaren aus Platz und Strahl. Bei weniger Plätzen
  lohnt es sich kaum. Eingebaute Grafik nutzt Akufora dabei nicht, außer bei Apple.
- `AKUFORA_GPU=aus` schaltet die Karte ab, `AKUFORA_GPU=an` nutzt sie auch für kleine Rechnungen und eingebaute Grafik.
  Im Fenster steht dasselbe unter *Datei → Einstellungen*, dort lässt sich die Karte auch prüfen.
- **Probe:** Vor jeder Rechnung verfolgen Karte und C++-Kern dieselben Strahlen in einem kleinen Quader. Weichen sie um
  mehr als 1 % ab, fehlt eine Karte oder scheitert sie unterwegs, übernimmt der Prozessor. Ohne gebauten Kern entfällt
  die Probe.
- **Geprüft** ist bisher nur eine NVIDIA GTX 1060 unter Windows. AMD, Intel, Apple und Linux stehen aus.

Eine eigene Vulkan-Anbindung in C++ ist als spätere Option vorgemerkt.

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
- **Auf der Grafikkarte** gilt das nur bis auf die Rundung. Sie rechnet mit einfacher Genauigkeit und würfelt anders als
  der Kern. Ohne Streuung weicht die Energie je Platz und Terz um höchstens 0,5 % ab (0,02 dB, `python/tests/test_gpu.py`),
  im Stadtsaal mit je 12 Startwerten um höchstens 0,01 dB je Terz. Rund 6 von 100.000 Strahlen gehen verloren, weil
  sie genau eine Kante treffen.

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

Mit dem Ray Tracing auf der Grafikkarte (GTX 1060, am selben Tag) dauert dieselbe Rechnung 136 s. Das Ray Tracing selbst
braucht je nach Lauf 21 bis 27 s statt 166 s. Den größten Teil hatten danach die Kenngrößen (56 s).

Seit dem 30.12.2026 dauert dieselbe Rechnung 87 s:

| Schritt | vorher | jetzt |
| --- | --- | --- |
| Kenngrößen | 56 s | 17,5 s |
| Nachhall und Zusammensetzen | 42 s | 27 s |
| Ray Tracing auf der Grafikkarte | 21 bis 27 s | 21 s |
| FDTD bis 250 Hz, mit Gitter | 21 s | 11 s (Code unverändert, Grund nicht untersucht) |

- **Terzfilter:** Sie rechnen jetzt mit Vektorbefehlen und stückweise aus dem Cache. Der Rückweg des Filters rechnet dafür
  jedes Stück des Hinwegs noch einmal, statt alles aufzuheben. Das Ergebnis ist Bit für Bit dasselbe, je Platz dauert es 2,4 statt
  6,1 ms.
- **Echo-Kriterium:** Es läuft für Impulsantworten im Kern und weicht um höchstens 2 · 10⁻¹⁴ von Python ab.
- **Nachhall:** Jede Terz rechnet nur mit der Abtastrate, die sie braucht, statt immer mit 48 kHz (4 statt 12 ms je Platz).
  Die Zufallsfolgen sind dadurch andere, einzelne Plätze ändern sich also im Rahmen ihrer Streuung. Mit bekannter Abklingkurve und
  800 Plätzen ergaben volle und verkürzte Rate dasselbe C80 (3,58 und 3,56 bis 3,57 dB). Am Stadtsaal mit 500 Plätzen
  unterschieden sich alter und neuer Stand nur zufällig.

**FDTD auf der Grafikkarte: geprüft, nicht eingebaut.** Ein Versuch über wgpu rechnet den fächerförmigen Saal richtig (größte
Abweichung vom Kern 1 · 10⁻⁶ des höchsten Drucks), ist auf der GTX 1060 aber nicht schneller:

| Saal | Kern, i5-13500 | GTX 1060 |
| --- | --- | --- |
| 3.100 m³, 1,8 Mio. Zellen | 0,50 ms je Schritt | 0,56 ms |
| 12.500 m³, 7,1 Mio. Zellen | 1,51 ms | 1,76 ms |

`python validierung/bass_karte.py` misst das auf anderen Rechnern: Kartenname, Zeit je Schritt für Karte und Kern, Abweichung.
Am Stadtsaal hat die FDTD nur noch 8 von 87 s Anteil, viel wäre dort also auch mit einer schnelleren Karte nicht zu gewinnen.

So viel liest und schreibt der Shader je Zelle und Schritt, gemittelt über alle Zellen des Gitters. Gezählt ist jeder Wert je
Programm einmal, Nachbarzellen kommen im besten Fall aus dem Cache der Karte. Großer Saal, die drei Fassungen im Wechsel gemessen:

| Fassung | Luft | Wände und geschnittene Zellen | zusammen | Zeit |
| --- | --- | --- | --- | --- |
| volle Koeffizientenfelder | 16,0 Byte | 11,0 Byte | 27,0 Byte | 2,97 ms |
| Materialnummer mit 16 Bit, Zustände der Wände neu geordnet | 10,0 Byte | 11,0 Byte | 21,0 Byte | 1,85 ms |
| Materialnummer mit 8 Bit, Summe der Wandkreise nicht mehr gespeichert | 9,0 Byte | 10,2 Byte | 19,2 Byte | 1,74 ms |

- In den Sälen gibt es nur 13 bis 14 verschiedene Koeffizientenpaare. Ab 256 nimmt das Skript von selbst 16 Bit.
- Eine Luftzelle braucht mindestens 12 Byte (alten und neuen Druck lesen, neuen schreiben), dazu kommt jetzt 1 Byte. Leere Zellen der
  Box lesen nur ihre Nummer. Hier ist kaum noch etwas zu holen.
- Bei den Wänden überwiegen die Zustände der Resonanzkreise mit 12 Byte je Kreis. Weniger ginge nur mit weniger Kreisen, also einem
  anderen Wandmodell, oder mit geringerer Genauigkeit.
- Den größten Gewinn an den Wänden brachte die Anordnung im Speicher, nicht die Menge (1,63 auf 0,67 ms).
- Die Karte kommt so auf rund 80 GB/s, nominell schafft sie 192. Der Durchsatz allein erklärt die Zeit also nicht; was sonst
  bremst, ist nicht untersucht.

Auswertung einer Impulsantwort von 4 s je Platz, gemessen am 29.12.2026 am Stadtsaal mit 168 Plätzen: Vorher kostete jede
Größe beim Umschalten der Karte 22 s (0,13 s je Platz). Jetzt entstehen alle Größen zusammen in rund 4 s (0,025 s je
Platz) am Ende der Rechnung, das Umschalten dauert unter 0,1 s.

Am 31.12.2026 kamen Änderungen dazu, gemessen auf dem i5-13500 mit GTX 1060:

- **Anpassung der Materialien:** Die Karte hilft hier nicht. Je Quelle brauchen die Strahlen 0,1 bis 0,2 s, die FDTD 2 bis 9 s, weil
  nur wenige Plätze gerechnet werden; auf der Karte (GTX 1060) dauern die Strahlen doppelt so lange. Zwei FDTD-Rechnungen
  gleichzeitig auf dem Prozessor sparen dagegen rund ein Drittel (12.000 m³, zwei Quellen: 11,9 statt 17,8 s), drei oder vier in
  großen Sälen nicht mehr. Deshalb rechnet `kalibriere` je zwei Quellen oder Materialproben zugleich (`fortschritt.zu_zweit`),
  bitgenau mit demselben Ergebnis. Mit einer Quelle ohne Materialproben ändert sich nichts.
- **Direktschall und Reflexionen in Teilen:** Je 500 Plätze rechnen nacheinander (`direktschall.in_teilen`), danach meldet Python den
  Anteil. Bei 57.200 Plätzen (0,1 m, sechs Quellen, 36 s) weicht er höchstens einen Prozentpunkt von der verstrichenen Zeit ab. Die
  Speicherspitze sinkt bei 12.000 Plätzen von 2,1 auf 0,2 GB, die Rechenzeit bleibt gleich.
- **Strahlen und FDTD gleichzeitig:** Beides zusammen dauert im Stadtsaal mit 2.576 Plätzen 20,6 statt 29,3 s.
- **Zahl der Threads bei der FDTD:** Der Arbeitsspeicher bremst oft schon bei wenigen Threads. `_Threadwahl` probiert deshalb in den
  ersten Abschnitten der Rechnung mehrere Zahlen und bleibt bei der schnellsten. Auch diese Abschnitte gehören zum Ergebnis, das nicht von
  der Zahl abhängt.

| Ganze Bassrechnung, 4 s Schall, mit Gitter | alle 20 Threads | gesucht |
| --- | --- | --- |
| 3.100 m³ | 6,9 s | 5,7 s (8 Threads) |
| 12.500 m³ | 24,8 s | 22,0 s (6 Threads) |

Läuft die FDTD ohnehin neben den Strahlen, bestimmt die Karte das Ende. Die Threadwahl spart dann nichts mehr.

**FDTD auf Prozessor und Karte aufteilen: geprüft, nicht eingebaut.** Beide müssten laufend ihre Randwerte austauschen. Das
unterbricht das Rechnen aus dem Cache: Einfach gekoppelt war es in jeder Messung langsamer als der Prozessor allein. Als Fließband
wären ab 12.500 m³ höchstens rund 1,3- bis 1,4-fache Geschwindigkeit möglich (Schätzung ohne Wartezeiten), bei 3.100 m³ nichts.

Der Kern verteilt die Strahlen mit oneTBB auf alle Prozessorkerne. Bei Ray Tracing und FDTD legt die
Einstellung `kerne` die Zahl der Threads fest.
