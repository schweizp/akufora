# SPDX-License-Identifier: GPL-3.0-or-later
"""Statistische Raumakustik als Plausibilitaetscheck (Pflichtenheft F11).

Dieselben Formeln wie im C++-Kern (cpp/src/statistik.cpp); beide Seiten werden
gegen dieselben Testwerte geprueft.
"""

from collections.abc import Iterable

import numpy as np

SABINE_KONSTANTE = 0.161  # s/m, bei ca. 20 Grad C


def absorptionsflaeche(flaechen_m2: Iterable[float], alpha: Iterable[float]) -> float:
    """Aequivalente Absorptionsflaeche A = Summe(S_i * alpha_i) in m^2."""
    s = np.asarray(list(flaechen_m2), dtype=float)
    a = np.asarray(list(alpha), dtype=float)
    if np.any((a < 0) | (a > 1)):
        raise ValueError("Absorptionsgrad muss zwischen 0 und 1 liegen")
    return float(np.sum(s * a))


def nachhallzeit_sabine(volumen_m3: float, flaechen_m2, alpha) -> float:
    """Nachhallzeit nach Sabine in s (ohne Luftdaempfung)."""
    a = absorptionsflaeche(flaechen_m2, alpha)
    if a <= 0:
        raise ValueError("Absorptionsflaeche muss groesser 0 sein")
    return SABINE_KONSTANTE * volumen_m3 / a


def nachhallzeit_eyring(volumen_m3: float, flaechen_m2, alpha) -> float:
    """Nachhallzeit nach Eyring in s (ohne Luftdaempfung)."""
    s = np.asarray(list(flaechen_m2), dtype=float)
    a = np.asarray(list(alpha), dtype=float)
    alpha_mittel = absorptionsflaeche(s, a) / s.sum()
    if not 0 < alpha_mittel < 1:
        raise ValueError("Mittlerer Absorptionsgrad muss zwischen 0 und 1 liegen")
    return SABINE_KONSTANTE * volumen_m3 / (-s.sum() * np.log(1 - alpha_mittel))


def schroeder_frequenz(nachhallzeit_s: float, volumen_m3: float) -> float:
    """Schroeder-Frequenz in Hz: f_S = 2000 * sqrt(T / V)."""
    return 2000.0 * float(np.sqrt(nachhallzeit_s / volumen_m3))
