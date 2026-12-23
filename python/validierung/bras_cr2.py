# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich mit der Messung im Seminarraum CR2 der Datenbank BRAS.

Quelle: Aspoeck et al., BRAS - Benchmark for Room Acoustical Simulation, Version 3, 2020,
https://doi.org/10.14279/depositonce-6726.3, CC BY-SA 4.0. Die Daten liegen nicht im Repository.
Ihr Ordner steht in der Umgebungsvariable RAUMAKUSTIK_DATEN (darin referenzdaten/bras).

Aufruf: python validierung/bras_cr2.py [fitted|initial] [Strahlen]

Die Geometrie ist aus dem Raumplan rekonstruiert (Massstab aus dem Volumen von 145 m^3, Lage des
Ursprungs aus dem Szenenbild), Genauigkeit einige Zentimeter. Fensternischen und Heizkoerper
fehlen. Die drei Einheiten der Dodekaederquelle liegen vereinfacht auf Hoehe der mittleren.
"""

import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, Polygon, Raum
from raumakustik.kennwerte import Kennwerte, kennwerte
from raumakustik.luft import Luft
from raumakustik.messung import kurve_aus_impulsantworten
from raumakustik.raytracing import energie_zeit_kurve

LUFT = Luft(temperatur_c=19.5, feuchte_prozent=41.7)
QUELLEN_M = [(0.931, -2.547, 0.723), (0.119, 2.880, 0.723)]
PUNKTE_M = np.array(
    [
        (-0.993, 1.426, 1.23),
        (0.439, -0.147, 1.23),
        (1.361, -0.603, 1.23),
        (-1.110, -0.256, 1.23),
        (-0.998, -1.409, 1.23),
    ]
)
BAENDER = slice(11, 27)  # 250 Hz bis 8 kHz; darunter gilt die geometrische Akustik hier nicht


def datenordner() -> Path | None:
    """Ordner der BRAS-Daten oder None, wenn sie fehlen."""
    wurzel = os.environ.get("RAUMAKUSTIK_DATEN")
    ordner = Path(wurzel, "referenzdaten", "bras") if wurzel else None
    return ordner if ordner and (ordner / "CR2" / "RIRs").is_dir() else None


def lade_material(ordner: Path, satz: str, name: str) -> Material:
    """Absorption und Streuung in Terzen; BRAS reicht bis 20 kHz, genutzt wird bis 10 kHz."""
    werte = np.loadtxt(ordner / "materialien" / satz / f"mat_CR2_{name}.csv", delimiter=",")
    return Material(name, werte[1, :28], werte[2, :28])


def raum(ordner: Path, satz: str) -> Raum:
    m = {n: lade_material(ordner, satz, n) for n in
         ("ceiling", "concrete", "floor", "plaster", "windows")}  # fmt: skip
    hoehe, nische = 3.006, 2.503
    # Eckpunkte des Grundrisses, von oben gegen den Uhrzeigersinn, mit Wandmaterial der Kante
    # zum naechsten Punkt. Die Nische (x = -3.033) ist niedriger als der Raum.
    a, b = (-2.864, -2.920), (-2.864, 3.797)
    ecken = [
        (a, "concrete"),  # Tuervorsprung
        ((-1.608, -2.920), "concrete"),
        ((-1.608, -4.261), "plaster"),  # Vorderwand
        ((3.109, -4.261), "concrete"),
        ((3.109, -3.713), "concrete"),  # Saeule
        ((2.507, -3.713), "concrete"),
        ((2.507, -1.701), "concrete"),
        ((3.109, -1.701), "concrete"),  # Seitenwand B
        ((3.109, 3.797), "concrete"),
        ((2.883, 3.797), "concrete"),
        ((2.883, 4.171), "windows"),  # Fensterwand
        ((-2.864, 4.171), "concrete"),
        (b, None),  # Nische in Seitenwand A
    ]
    xy = [e[0] for e in ecken]
    flaechen = [
        Polygon([(*p, 0) for p in xy], m["floor"], "Boden"),
        Polygon([(*p, hoehe) for p in reversed(xy)], m["ceiling"], "Decke"),
    ]
    for (p, name), (q, _) in zip(ecken, ecken[1:], strict=False):
        punkte = [(*q, 0), (*p, 0), (*p, hoehe), (*q, hoehe)]
        # Zusaetzliche Eckpunkte, damit die Nische luecklos anschliesst
        if p == a:
            punkte.insert(2, (*p, nische))
        if q == b:
            punkte.append((*q, nische))
        flaechen.append(Polygon(punkte, m[name], f"Wand {name}"))
    c, d = (-3.033, a[1]), (-3.033, b[1])
    flaechen += [
        Polygon([(*a, 0), (*b, 0), (*d, 0), (*c, 0)], m["floor"], "Nische Boden"),
        Polygon([(*c, nische), (*d, nische), (*b, nische), (*a, nische)], m["concrete"], "Sturz"),
        Polygon([(*c, 0), (*d, 0), (*d, nische), (*c, nische)], m["plaster"], "Nische Wand"),
        Polygon([(*a, 0), (*c, 0), (*c, nische), (*a, nische)], m["concrete"], "Nische links"),
        Polygon([(*d, 0), (*b, 0), (*b, nische), (*d, nische)], m["concrete"], "Nische rechts"),
        Polygon([(*a, nische), (*b, nische), (*b, hoehe), (*a, hoehe)], m["concrete"], "Balken"),
    ]
    return Raum(flaechen)


def messung(ordner: Path) -> Kennwerte:
    """Kennwerte der 10 gemessenen Impulsantworten, erst Quelle 1, dann Quelle 2."""
    antworten = []
    for quelle in (1, 2):
        for punkt in range(1, 6):
            pfad = ordner / "CR2" / "RIRs" / f"CR2_RIR_LS{quelle}_MP{punkt}_Dodecahedron.wav"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", wavfile.WavFileWarning)
                abtastrate, h = wavfile.read(pfad)
            antworten.append(h)
    return kennwerte(kurve_aus_impulsantworten(antworten, abtastrate))


def _ein_band(aufgabe) -> list[np.ndarray]:
    ordner, satz, strahlen, quelle, band = aufgabe
    kurve = energie_zeit_kurve(
        [Quelle(quelle)], PUNKTE_M, raum(ordner, satz), strahlen,
        spiegelordnung=2, radius_m=0.8, luft=LUFT, seed=band, baender=[band],
    )  # fmt: skip
    werte = kennwerte(kurve)
    return [getattr(werte, name)[:, band] for name in Kennwerte.__dataclass_fields__]


def simulation(
    ordner: Path, satz: str, strahlen: int = 3000, baender: slice = BAENDER, prozesse: int = 6
) -> Kennwerte:
    """Kennwerte der Simulation in derselben Reihenfolge wie `messung`; sonst nan.

    Jedes Band hat eigene Streugrade und damit eigene Strahlwege, deshalb ein Prozess je Band.
    """
    aufgaben = [
        (ordner, satz, strahlen, q, b)
        for q in QUELLEN_M
        for b in range(baender.start, baender.stop, baender.step or 1)
    ]
    felder = np.full((7, 10, 28), np.nan)
    with ProcessPoolExecutor(prozesse) as pool:
        for (_, _, _, q, b), werte in zip(aufgaben, pool.map(_ein_band, aufgaben), strict=True):
            start = 5 * QUELLEN_M.index(q)
            felder[:, start : start + 5, b] = werte
    return Kennwerte(*felder)


def bras_auswertung(ordner: Path, name: str) -> np.ndarray:
    """Von BRAS veroeffentlichtes Mittel ueber alle 10 Messungen, 28 Baender (nan unter 80 Hz)."""
    pfad = ordner / "CR2" / "kennwerte" / f"Evaluation_CR2_{name}.txt"
    werte = np.full(28, np.nan)
    werte[6:] = np.loadtxt(pfad, delimiter=",")[1, :22]
    return werte


def main():
    ordner = datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf dieser Datei (RAUMAKUSTIK_DATEN)")
    satz = sys.argv[1] if len(sys.argv) > 1 else "initial"
    strahlen = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    m, s = messung(ordner), simulation(ordner, satz, strahlen)
    frequenz = np.round(1000 * 10 ** (np.arange(-17, 11) / 10)).astype(int)
    print(f"BRAS CR2, Materialsatz {satz}, {strahlen} Strahlen; Mittel ueber 10 Positionen")
    print("  f/Hz | T20/s BRAS Mess.  Sim. | EDT/s BRAS Mess.  Sim. | C80/dB BRAS Mess.  Sim.")
    for b in range(BAENDER.start, BAENDER.stop):
        zeile = f"{frequenz[b]:6d} |"
        for feld, name in (("t20_s", "T20"), ("edt_s", "EDT"), ("c80_db", "C80")):
            werte = (bras_auswertung(ordner, name)[b],
                     getattr(m, feld)[:, b].mean(), getattr(s, feld)[:, b].mean())  # fmt: skip
            zeile += "    " + " ".join(f"{w:5.2f}" for w in werte) + "  |"
        print(zeile)


if __name__ == "__main__":
    main()
