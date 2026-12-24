# SPDX-License-Identifier: GPL-3.0-or-later
"""Cardioid-Subwoofer in der FDTD: gerichtete Quelle gegen zwei einzelne Treiber.

Aufruf: python validierung/cardioid.py (rund 10 Sekunden, ohne Messdaten)

Zwei Treiber im Abstand von 0,6 m, der hintere verpolt und um die Laufzeit verzoegert. Bezug sind
zwei ungerichtete Quellen in der FDTD. Verglichen wird eine einzige Quelle mit der
Richtcharakteristik dieser Anordnung, dazu dieselbe Quelle ungerichtet gerechnet (wie frueher).
Raum: 14 m x 10 m x 5 m, Absorptionsgrad 0,25.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import Quelle, kugel
from raumakustik.fdtd import multipolanteile, terzpegel_wellen
from raumakustik.geometrie import Material, quader
from raumakustik.luft import Luft

ABSTAND_M = 0.6
C = Luft().schallgeschwindigkeit_m_s
MITTE = np.array([3.1, 4.7, 0.5])
AZIMUT_GRAD = 15.0
BAENDER = slice(2, 9)  # 31,5 bis 125 Hz
VORN = [[8.0, 6.0, 1.2], [11.0, 3.0, 1.2], [6.0, 5.0, 1.7], [12.5, 8.0, 1.2]]
HINTEN = [[0.8, 3.9, 1.7], [1.5, 6.5, 1.7], [0.6, 1.5, 1.2], [1.0, 4.4, 1.2]]


def paar(richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
    """Fernfeld beider Treiber, bezogen auf einen einzelnen in der Mitte."""
    k = 2 * np.pi * frequenz_hz / C
    weg = np.outer(richtung[:, 0], k) * ABSTAND_M / 2
    return np.exp(1j * weg) - np.exp(-1j * (weg + k * ABSTAND_M))


def pegel_db(quellen) -> np.ndarray:
    raum = quader(14, 10, 5, Material("", 0.25))
    return terzpegel_wellen(
        quellen, VORN + HINTEN, raum, f_max_hz=125.0, punkte_je_wellenlaenge=14, kerne=4
    )[:, BAENDER]


def main():
    einzeln = Quelle(MITTE, azimut_grad=AZIMUT_GRAD, richtcharakteristik=paar)
    achse = einzeln.drehmatrix()[:, 0] * ABSTAND_M / 2
    treiber = [
        Quelle(MITTE + achse),
        Quelle(MITTE - achse, verzoegerung_s=ABSTAND_M / C, invertiert=True),
    ]
    # Ungerichtet mit demselben Pegel auf Achse
    mitten = np.array(TERZ_MITTENFREQUENZEN, dtype=float)
    auf_achse = np.abs(paar(np.array([[1.0, 0, 0]]), mitten))[0]
    rund = replace(
        einzeln,
        pegel_1m_db=94 + 20 * np.log10(np.maximum(auf_achse, 1e-3)),
        richtcharakteristik=kugel,
    )
    rest = multipolanteile(einzeln, mitten[BAENDER])[1]
    with ProcessPoolExecutor(3) as pool:
        bezug, gerichtet, ungerichtet = pool.map(pegel_db, (treiber, [einzeln], [rund]))
    print("f/Hz                        " + "".join(f"{f:7g}" for f in mitten[BAENDER]))
    print("Rest der Zerlegung in %     " + "".join(f"{100 * r:7.1f}" for r in rest))
    for ort, wahl in (("vorn", slice(0, 4)), ("hinten", slice(4, 8))):
        for name, werte in (("gerichtet", gerichtet), ("ungerichtet", ungerichtet)):
            fehler = np.sqrt(np.mean((werte - bezug)[wahl] ** 2, axis=0))
            print(f"{ort:7s}{name:12s}Fehler dB" + "".join(f"{x:7.1f}" for x in fehler))


if __name__ == "__main__":
    main()
