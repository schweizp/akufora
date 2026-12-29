# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich mit gemessenen Raeumen der Datenbank BRAS.

CR2: Seminarraum, CR3: Kleiner Saal im Konzerthaus Berlin, CR4: Audimax der TU Berlin.

Quelle: Aspoeck et al., BRAS - Benchmark for Room Acoustical Simulation, Version 3, 2020,
https://doi.org/10.14279/depositonce-6726.3, CC BY-SA 4.0. Die Daten liegen nicht im Repository.
Ihr Ordner steht in der Umgebungsvariable AKUFORA_DATEN (darin referenzdaten/bras).

Aufruf: python validierung/bras.py [CR2|CR3|CR4] [initial|fitted] [Strahlen]

Raummodelle: OBJ-Export der SketchUp-Dateien mit Materialnamen, in m, y nach oben. Die drei
Einheiten der Dodekaederquelle liegen vereinfacht auf Hoehe der mittleren.
"""

import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum
from akufora.import_obj import lade_obj
from akufora.kennwerte import Kennwerte, kennwerte
from akufora.luft import Luft
from akufora.messung import kurve_aus_impulsantworten
from akufora.raytracing import energie_zeit_kurve


@dataclass(frozen=True)
class Szene:
    name: str
    luft: Luft
    quellen_m: tuple
    punkte_m: tuple
    radius_m: float  # Empfangskugel im Ray Tracing
    dauer_s: float


CR2 = Szene(
    "CR2",
    Luft(temperatur_c=19.5, feuchte_prozent=41.7),
    ((0.931, -2.547, 0.723), (0.119, 2.880, 0.723)),
    (
        (-0.993, 1.426, 1.23),
        (0.439, -0.147, 1.23),
        (1.361, -0.603, 1.23),
        (-1.110, -0.256, 1.23),
        (-0.998, -1.409, 1.23),
    ),
    radius_m=0.8,
    dauer_s=3.0,
)
CR3 = Szene(
    "CR3",
    Luft(temperatur_c=22.4, feuchte_prozent=40.9),
    ((-2.020, 2.000, 2.380), (-3.320, -2.000, 2.380)),
    (
        (7.840, 0.000, 1.23),
        (2.165, 3.441, 1.23),
        (9.227, 2.366, 1.23),
        (5.860, -2.359, 1.23),
        (12.726, -3.240, 1.23),
    ),
    radius_m=1.0,
    dauer_s=2.5,
)
CR4 = Szene(
    "CR4",
    Luft(temperatur_c=20.9, feuchte_prozent=37.5),
    ((0.0, 4.5, 1.38), (-2.8, -4.5, 1.38)),
    (
        (8.5, 0.0, 1.09),
        (3.33, -7.95, 0.57),
        (9.33, -6.96, 1.18),
        (5.91, 6.34, 0.83),
        (11.83, 8.43, 1.43),
    ),
    radius_m=1.0,
    dauer_s=3.0,
)
SZENEN = {s.name: s for s in (CR2, CR3, CR4)}
BAENDER = slice(11, 27)  # 250 Hz bis 8 kHz; darunter gilt die geometrische Akustik in CR2 nicht


def datenordner() -> Path | None:
    """Ordner der BRAS-Daten oder None, wenn sie fehlen."""
    wurzel = os.environ.get("AKUFORA_DATEN")
    ordner = Path(wurzel, "referenzdaten", "bras") if wurzel else None
    return ordner if ordner and (ordner / "CR2" / "RIRs").is_dir() else None


def modellpfad(ordner: Path, szene: Szene) -> Path:
    return ordner / "konvertierung" / "obj" / f"{szene.name}.obj"


def raum(ordner: Path, szene: Szene, satz: str) -> Raum:
    """Raummodell mit Absorption und Streuung in Terzen (BRAS bis 20 kHz, genutzt bis 10 kHz)."""
    materialien = {}
    for pfad in (ordner / "materialien" / satz).glob(f"mat_{szene.name}_*.csv"):
        werte = np.loadtxt(pfad, delimiter=",")
        materialien[pfad.stem] = Material(pfad.stem, werte[1, :28], werte[2, :28])
    return lade_obj(modellpfad(ordner, szene), materialien, y_oben=True)


def impulsantworten(ordner: Path, szene: Szene) -> tuple[int, np.ndarray]:
    """Abtastrate in Hz und die 10 Messungen (10, T), erst Quelle 1, dann Quelle 2."""
    antworten = []
    for quelle in (1, 2):
        for punkt in range(1, 6):
            pfad = (
                ordner
                / szene.name
                / "RIRs"
                / (f"{szene.name}_RIR_LS{quelle}_MP{punkt}_Dodecahedron.wav")
            )
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", wavfile.WavFileWarning)
                abtastrate, h = wavfile.read(pfad)
            antworten.append(h.astype(float))
    return abtastrate, np.array(antworten)


def messung(ordner: Path, szene: Szene) -> Kennwerte:
    """Kennwerte der gemessenen Impulsantworten in der Reihenfolge von `impulsantworten`."""
    abtastrate, antworten = impulsantworten(ordner, szene)
    return kennwerte(kurve_aus_impulsantworten(antworten, abtastrate))


def _ein_band(aufgabe) -> list[np.ndarray]:
    ordner, szene, satz, strahlen, quelle, band = aufgabe
    kurve = energie_zeit_kurve(
        [Quelle(quelle)], szene.punkte_m, raum(ordner, szene, satz), strahlen, spiegelordnung=1,
        radius_m=szene.radius_m, dauer_s=szene.dauer_s, luft=szene.luft, seed=band, baender=[band],
    )  # fmt: skip
    werte = kennwerte(kurve)
    return [getattr(werte, name)[:, band] for name in Kennwerte.__dataclass_fields__]


def simulation(
    ordner: Path,
    szene: Szene,
    satz: str,
    strahlen: int = 3000,
    baender: slice = BAENDER,
    prozesse: int = 6,
) -> Kennwerte:
    """Kennwerte der Simulation in derselben Reihenfolge wie `messung`; sonst nan.

    Jedes Band hat eigene Streugrade und damit eigene Strahlwege, deshalb ein Prozess je Band.
    """
    aufgaben = [
        (ordner, szene, satz, strahlen, q, b)
        for q in szene.quellen_m
        for b in range(baender.start, baender.stop, baender.step or 1)
    ]
    felder = np.full((7, 10, 28), np.nan)
    with ProcessPoolExecutor(prozesse) as pool:
        for (*_, q, b), werte in zip(aufgaben, pool.map(_ein_band, aufgaben), strict=True):
            start = 5 * szene.quellen_m.index(q)
            felder[:, start : start + 5, b] = werte
    return Kennwerte(*felder)


def bras_auswertung(ordner: Path, szene: Szene, name: str) -> np.ndarray:
    """Von BRAS veroeffentlichtes Mittel ueber alle 10 Messungen, 28 Baender (nan unter 80 Hz)."""
    pfad = ordner / szene.name / "kennwerte" / f"Evaluation_{szene.name}_{name}.txt"
    werte = np.full(28, np.nan)
    werte[6:] = np.loadtxt(pfad, delimiter=",")[1, :22]
    return werte


def main():
    ordner = datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf dieser Datei (AKUFORA_DATEN)")
    szene = SZENEN[sys.argv[1] if len(sys.argv) > 1 else "CR2"]
    satz = sys.argv[2] if len(sys.argv) > 2 else "initial"
    strahlen = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
    m, s = messung(ordner, szene), simulation(ordner, szene, satz, strahlen)
    frequenz = np.round(1000 * 10 ** (np.arange(-17, 11) / 10)).astype(int)
    print(f"BRAS {szene.name}, Materialsatz {satz}, {strahlen} Strahlen, Mittel aller Punkte")
    print("  f/Hz | T20/s BRAS Mess.  Sim. | EDT/s BRAS Mess.  Sim. | C80/dB BRAS Mess.  Sim.")
    for b in range(BAENDER.start, BAENDER.stop):
        zeile = f"{frequenz[b]:6d} |"
        for feld, name in (("t20_s", "T20"), ("edt_s", "EDT"), ("c80_db", "C80")):
            werte = (bras_auswertung(ordner, szene, name)[b],
                     getattr(m, feld)[:, b].mean(), getattr(s, feld)[:, b].mean())  # fmt: skip
            zeile += "    " + " ".join(f"{w:5.2f}" for w in werte) + "  |"
        print(zeile)


if __name__ == "__main__":
    main()
