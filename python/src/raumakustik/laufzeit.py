# SPDX-License-Identifier: GPL-3.0-or-later
"""Ankunftszeit des Direktschalls je Quelle und Platz, zum Einstellen von Delays."""

from collections.abc import Sequence

import numpy as np

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.direktschall import Quelle, _anteil, _pruefe
from raumakustik.geometrie import Raum
from raumakustik.luft import Luft
from raumakustik.spiegelquellen import _anteile


def ankunftszeiten_s(
    quellen: Sequence[Quelle], punkte_m, raum: Raum | None = None, luft: Luft | None = None
) -> np.ndarray:
    """Laufzeit plus Verzoegerung der Quelle, Form (P, Q).

    nan, wo kein Direktschall ankommt; mit raum auch hinter Hindernissen. Die Laufzeit von Filtern
    und Weichen ist nicht enthalten.
    """
    punkte, luft = _pruefe(quellen, punkte_m), luft or Luft()
    mitten = exakte_mittenfrequenzen()
    ergebnis = np.full((len(punkte), len(quellen)), np.nan)
    for q, quelle in enumerate(quellen):
        if raum is None:
            teile = [_anteil(quelle, punkte, mitten, luft)]
        else:
            anteile = _anteile(quelle, punkte, raum, 0, mitten, luft, mit_beugung=False)
            teile = [(a, zeit) for _, a, zeit in anteile]
        for amplitude, zeit in teile:
            da = np.any(amplitude != 0, axis=1)
            ergebnis[da, q] = zeit[da]
    return ergebnis


def erste_ankunft_s(zeiten_s: np.ndarray) -> np.ndarray:
    """Frueheste Ankunft je Platz (P,); nan, wo keine der Quellen ankommt."""
    erste = np.min(np.where(np.isnan(zeiten_s), np.inf, zeiten_s), axis=1)
    return np.where(np.isfinite(erste), erste, np.nan)
