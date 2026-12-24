# SPDX-License-Identifier: GPL-3.0-or-later
"""Wie genau rechnet die FDTD einen Reflektor, der duenner als eine Zelle ist?

Aufruf: python validierung/reflektor.py (rund 1 Minute, ohne Messdaten)

Eine 3 cm dicke, harte Platte (2 m x 2 m) haengt gerade oder um 15 Grad geneigt in einem Raum von
5 m x 4 m x 3 m. Ausgegeben wird je Empfangspunkt die mittlere Pegelabweichung von 60 bis 250 Hz
gegen eine Rechnung mit 28 Punkten je Wellenlaenge.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Material, Polygon, Raum, quader

HART = Material("hart", 0.0)
QUELLE = (2.3, 2.0, 0.7)
PUNKTE = [[2.4, 2.0, 2.7], [1.2, 3.0, 2.6], [4.0, 2.5, 1.2], [2.6, 1.5, 1.0]]
WINKEL_GRAD = (0, 15)
PUNKTE_JE_WELLENLAENGE = (10, 14, 20)
BEZUG = 28


def raum(winkel_grad: float, mit_platte: bool = True) -> Raum:
    w = np.radians(winkel_grad)
    drehung = np.array([[np.cos(w), 0, np.sin(w)], [0, 1, 0], [-np.sin(w), 0, np.cos(w)]])
    flaechen = list(quader(5, 4, 3, Material("", 0.5)).flaechen)
    if mit_platte:  # umgekehrte Eckenfolge: Die Normalen zeigen in den Raum
        flaechen += [
            Polygon((f.ecken_m @ drehung.T + [1.5, 1.03, 1.83])[::-1], HART)
            for f in quader(2, 2, 0.03, HART).flaechen
        ]
    return Raum(flaechen)


def pegel_db(aufgabe) -> np.ndarray:
    """Pegel (Punkte, 10 Frequenzbereiche) der Uebertragungsfunktion."""
    winkel, mit_platte, aufloesung = aufgabe
    antwort = wellenantwort(
        QUELLE, PUNKTE, raum(winkel, mit_platte), 0.8, 250.0, aufloesung, kerne=1
    )
    energie = np.abs(antwort.uebertragung(np.linspace(60, 250, 200))) ** 2
    return 10 * np.log10(energie.reshape(len(PUNKTE), 10, 20).mean(axis=2))


def main():
    aufgaben = [(w, True, p) for w in WINKEL_GRAD for p in (BEZUG, *PUNKTE_JE_WELLENLAENGE)]
    aufgaben.append((0, False, 20))
    with ProcessPoolExecutor(8) as pool:
        pegel = dict(zip(aufgaben, pool.map(pegel_db, aufgaben), strict=True))
    for winkel in WINKEL_GRAD:
        bezug = pegel[winkel, True, BEZUG]
        zeilen = [(f"{p} Punkte   ", pegel[winkel, True, p]) for p in PUNKTE_JE_WELLENLAENGE]
        for name, werte in [("ohne Platte ", pegel[0, False, 20]), *zeilen]:
            fehler = np.sqrt(np.mean((werte - bezug) ** 2, axis=1))
            print(f"{winkel:2d} Grad {name}" + "".join(f"{x:6.1f}" for x in fehler) + " dB")


if __name__ == "__main__":
    main()
