# SPDX-License-Identifier: GPL-3.0-or-later
"""Wie Lautsprecher einer Gruppe in Karte, 3D-Ansicht und 3D-Modell erscheinen."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from akufora.gehaeuse import Gehaeuse, Seite, box_seiten, symbol_seiten


@dataclass(frozen=True)
class Symbol:
    """beschriftung: gemeinsamer Name, steht nur einmal.

    hoehe_m: Hoehe eines Array-Elements. gehaeuse: echte Masse, None zeichnet ein Symbol.
    nummer: steht im Bild statt der Beschriftung, None: der Reihe nach.
    """

    beschriftung: str
    hoehe_m: float | None = None
    gehaeuse: Gehaeuse | None = None
    nummer: int | None = None

    def masse_m(self, ueblich) -> np.ndarray:
        """Tiefe, Breite und Hoehe in m; ueblich: die Masse einzelner Lautsprecher im Bild."""
        if self.gehaeuse is not None:
            return np.asarray(self.gehaeuse.masse_m)
        if self.hoehe_m is None:
            return np.asarray(ueblich, dtype=float)
        return np.array([1.2 * self.hoehe_m, 3.0 * self.hoehe_m, self.hoehe_m])

    def seiten(self, ueblich) -> tuple[Seite, ...]:
        """Was am Ort der Quelle zu zeichnen ist, in ihren Achsen."""
        if self.gehaeuse is not None:
            return box_seiten(self.gehaeuse)
        return symbol_seiten(self.masse_m(ueblich))


def vorderkante_m(seiten: tuple[Seite, ...]) -> float:
    """Wie weit das Gehaeuse vor den Ort der Quelle reicht; dort beginnt der Pfeil."""
    return max(float(s.ecken_m[:, 0].max()) for s in seiten)


def gemeinsame_namen(orte: list[tuple[str, tuple]], symbole: Mapping[str, Symbol]) -> list[tuple]:
    """Paare (Name, Ort im Bild); je Symbol bleibt nur der oberste Ort mit der Beschriftung."""
    ergebnis: dict = {}
    for name, ort in orte:
        symbol = symbole.get(name)
        schluessel, text = (("", name), name) if symbol is None else (symbol, symbol.beschriftung)
        if schluessel not in ergebnis or ort[1] > ergebnis[schluessel][1][1]:
            ergebnis[schluessel] = (text, ort)
    return list(ergebnis.values())
