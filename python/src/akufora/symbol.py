# SPDX-License-Identifier: GPL-3.0-or-later
"""Wie Lautsprecher einer Gruppe in Karte, 3D-Ansicht und 3D-Modell erscheinen."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Symbol:
    """beschriftung: gemeinsamer Name, steht nur einmal. hoehe_m: Hoehe des Gehaeuses."""

    beschriftung: str
    hoehe_m: float | None = None

    def masse_m(self, ueblich) -> np.ndarray:
        """Tiefe, Breite und Hoehe in m; ueblich: die Masse einzelner Lautsprecher im Bild."""
        if self.hoehe_m is None:
            return np.asarray(ueblich, dtype=float)
        return np.array([1.2 * self.hoehe_m, 3.0 * self.hoehe_m, self.hoehe_m])


def gemeinsame_namen(orte: list[tuple[str, tuple]], symbole: Mapping[str, Symbol]) -> list[tuple]:
    """Paare (Name, Ort im Bild); je Symbol bleibt nur der oberste Ort mit der Beschriftung."""
    ergebnis: dict = {}
    for name, ort in orte:
        symbol = symbole.get(name)
        schluessel, text = (("", name), name) if symbol is None else (symbol, symbol.beschriftung)
        if schluessel not in ergebnis or ort[1] > ergebnis[schluessel][1][1]:
            ergebnis[schluessel] = (text, ort)
    return list(ergebnis.values())
