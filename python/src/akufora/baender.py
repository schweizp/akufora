# SPDX-License-Identifier: GPL-3.0-or-later
"""Terzbaender nach IEC 61260 (Nennfrequenzen), festgelegt als interne Aufloesung."""

import numpy as np

#: Nenn-Mittenfrequenzen der Terzbaender von 20 Hz bis 10 kHz in Hz.
TERZ_MITTENFREQUENZEN: tuple[float, ...] = (
    20,
    25,
    31.5,
    40,
    50,
    63,
    80,
    100,
    125,
    160,
    200,
    250,
    315,
    400,
    500,
    630,
    800,
    1000,
    1250,
    1600,
    2000,
    2500,
    3150,
    4000,
    5000,
    6300,
    8000,
    10000,
)


def exakte_mittenfrequenzen() -> np.ndarray:
    """Exakte Mittenfrequenzen (Basis 10) zu den Nennfrequenzen, bezogen auf 1 kHz."""
    index = np.arange(-17, 11)  # 20 Hz ... 10 kHz
    return 1000.0 * 10.0 ** (index / 10.0)


def bandgrenzen(mitten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Untere und obere Bandgrenze je Terzband."""
    faktor = 10.0 ** (1.0 / 20.0)
    return mitten / faktor, mitten * faktor


def oktavenergie(terzenergie) -> np.ndarray:
    """Energie der neun Oktaven 31,5 Hz bis 8 kHz als Summe ihrer Terzen, (..., 28) -> (..., 9).

    Die 20-Hz-Terz gehoert zu keiner vollstaendigen Oktave und entfaellt.
    """
    energie = np.asarray(terzenergie, dtype=float)[..., 1:]
    # Bei grossen Feldern mehrfach schneller als eine Summe ueber eine Achse der Laenge 3
    return energie[..., 0::3] + energie[..., 1::3] + energie[..., 2::3]


def oktavmitten() -> np.ndarray:
    """Exakte Mittenfrequenzen zu `oktavenergie`."""
    return exakte_mittenfrequenzen()[2::3]


def terzwerte_bei(werte, frequenz_hz: np.ndarray) -> np.ndarray:
    """Terzbandwerte (Zahl oder 28 Werte) bei beliebigen Frequenzen, linear ueber log(f).

    Ausserhalb von 20 Hz bis 10 kHz gilt der Randwert.
    """
    je_band = np.broadcast_to(np.asarray(werte, dtype=float), len(TERZ_MITTENFREQUENZEN))
    return np.interp(np.log(frequenz_hz), np.log(exakte_mittenfrequenzen()), je_band)
