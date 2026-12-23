# SPDX-License-Identifier: GPL-3.0-or-later
"""Schallausbreitung in Luft: Schallgeschwindigkeit und Daempfung nach ISO 9613-1."""

from dataclasses import dataclass

import numpy as np

T0_K = 293.15  # Bezugstemperatur (20 Grad C)
T01_K = 273.16  # Tripelpunkt von Wasser
P0_KPA = 101.325  # Bezugsluftdruck


@dataclass(frozen=True)
class Luft:
    """Luftzustand; relative Feuchte in Prozent, Luftdruck in kPa."""

    temperatur_c: float = 20.0
    feuchte_prozent: float = 50.0
    druck_kpa: float = P0_KPA

    def __post_init__(self):
        if self.temperatur_c <= -273.15:
            raise ValueError("Temperatur liegt unter dem absoluten Nullpunkt")
        if not 0 <= self.feuchte_prozent <= 100:
            raise ValueError("Relative Feuchte muss zwischen 0 und 100 % liegen")
        if self.druck_kpa <= 0:
            raise ValueError("Luftdruck muss groesser 0 sein")

    @property
    def schallgeschwindigkeit_m_s(self) -> float:
        """Schallgeschwindigkeit in m/s."""
        return 343.2 * float(np.sqrt((self.temperatur_c + 273.15) / T0_K))

    @property
    def kennimpedanz_pa_s_m(self) -> float:
        """Kennimpedanz rho * c trockener Luft in Pa*s/m."""
        dichte = self.druck_kpa * 1000 / (287.05 * (self.temperatur_c + 273.15))
        return dichte * self.schallgeschwindigkeit_m_s

    def daempfung_db_m(self, frequenz_hz) -> np.ndarray:
        """Daempfungskoeffizient reiner Toene in dB/m (ISO 9613-1, Gl. 3 bis 5)."""
        f2 = np.asarray(frequenz_hz, dtype=float) ** 2
        t_k = self.temperatur_c + 273.15
        t = t_k / T0_K
        p = self.druck_kpa / P0_KPA

        # Molare Konzentration des Wasserdampfs in Prozent
        h = self.feuchte_prozent * 10 ** (-6.8346 * (T01_K / t_k) ** 1.261 + 4.6151) / p
        # Relaxationsfrequenzen von Sauerstoff und Stickstoff in Hz
        f_o = p * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
        f_n = p * t**-0.5 * (9 + 280 * h * np.exp(-4.170 * (t ** (-1 / 3) - 1)))

        klassisch = 1.84e-11 / p * np.sqrt(t)
        sauerstoff = 0.01275 * np.exp(-2239.1 / t_k) / (f_o + f2 / f_o)
        stickstoff = 0.1068 * np.exp(-3352.0 / t_k) / (f_n + f2 / f_n)
        return 8.686 * f2 * (klassisch + t**-2.5 * (sauerstoff + stickstoff))
