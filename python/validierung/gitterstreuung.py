# SPDX-License-Identifier: GPL-3.0-or-later
"""Wie stark haengt T20 der FDTD vom Gitter ab, wenn Waende schraeg zum Gitter liegen?

Aufruf: python validierung/gitterstreuung.py (rund 3 Minuten, ohne Messdaten)

Derselbe Quader (8 m x 6 m x 3 m, Absorptionsgrad 0,1) mit Quelle und 5 Punkten liegt gerade oder
gedreht im Gitter. Physikalisch aendert die Drehung nichts, jede Abweichung ist ein Gitterfehler.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Material, extrusion
from raumakustik.kennwerte import kennwerte
from raumakustik.messung import kurve_aus_impulsantworten

BAENDER = slice(4, 12)  # 50 bis 250 Hz
WINKEL_GRAD = (0, 10, 30)
PUNKTE_JE_WELLENLAENGE = (11.7, 11.85, 12, 12.15, 12.3, 12.45)
ECKEN = np.array([(0.0, 0.0), (8.0, 0.0), (8.0, 6.0), (0.0, 6.0)])
QUELLE = np.array([1.1, 0.9, 0.8])
PUNKTE = np.array(
    [[6.5, 4.4, 1.2], [4.3, 2.6, 1.2], [2.2, 4.9, 1.2], [5.3, 1.3, 1.2], [3.1, 3.5, 1.2]]
)


def raummittel_t20_s(aufgabe) -> np.ndarray:
    winkel, aufloesung = aufgabe
    w = np.radians(winkel)
    drehung = np.eye(3)
    drehung[:2, :2] = [[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]]
    raum = extrusion(ECKEN @ drehung[:2, :2], 3.0, Material("", 0.1))
    antwort = wellenantwort(
        QUELLE @ drehung, PUNKTE @ drehung, raum, 2.5, 250.0, aufloesung, kerne=1
    )
    kurve = kurve_aus_impulsantworten(antwort.druck, 1 / antwort.zeitschritt_s)
    return kennwerte(kurve).t20_s[:, BAENDER].mean(axis=0)


def main():
    aufgaben = [(w, p) for w in WINKEL_GRAD for p in PUNKTE_JE_WELLENLAENGE]
    with ProcessPoolExecutor(8) as pool:
        t20 = np.array(list(pool.map(raummittel_t20_s, aufgaben)))
    t20 = t20.reshape(len(WINKEL_GRAD), len(PUNKTE_JE_WELLENLAENGE), -1)
    bezug = t20[0].mean(axis=0)
    print("f/Hz            " + "".join(f"{f:7g}" for f in TERZ_MITTENFREQUENZEN[BAENDER]))
    for winkel, werte in zip(WINKEL_GRAD, t20, strict=True):
        mittel = werte.mean(axis=0)
        for name, zeile in (
            ("T20 in s   ", mittel),
            ("Spanne in %", 100 * np.ptp(werte, axis=0) / mittel),
            ("Fehler in %", 100 * (mittel / bezug - 1)),
        ):
            print(f"{winkel:2d} Grad {name}" + "".join(f"{x:7.2f}" for x in zeile))


if __name__ == "__main__":
    main()
