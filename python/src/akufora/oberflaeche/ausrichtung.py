# SPDX-License-Identifier: GPL-3.0-or-later
"""Wohin Lautsprecher und Gruppen zeigen: Achsen, Ausrichten auf einen Punkt, Abstrahlkegel."""

import numpy as np

from akufora.abstrahlung import grenzwinkel_grad
from akufora.direktschall import Quelle
from akufora.gruppe import Gruppe, LineArray
from akufora.oberflaeche.sprache import uebersetze as _t

STELLEN = 1  # Winkel in 0,1 Grad, wie in den Eigenschaften; auf 30 m sind das 5 cm
LAGEN_GRAD = np.arange(0, 360, 5.0)  # Richtungen rund um die Achse fuer den Kegel
SCHRITT_GRAD = 2.0  # Winkel zur Achse, dazwischen wird interpoliert


def achsen(objekt: Quelle | LineArray | Gruppe) -> list[tuple[np.ndarray, np.ndarray]]:
    """Ort und Richtung jeder Achse; auf dem Ende der ersten liegt der Zielpunkt.

    Beim Line-Array eine je Element von oben, sonst eine.
    """
    if isinstance(objekt, Gruppe):  # laesst sich nur drehen, nicht neigen
        objekt = Quelle(objekt.position_m, azimut_grad=objekt.azimut_grad)
    quellen = objekt.elemente().values() if isinstance(objekt, LineArray) else [objekt]
    return [(np.asarray(q.position_m, dtype=float), q.drehmatrix()[:, 0]) for q in quellen]


def winkel_zu(objekt: Quelle | LineArray | Gruppe, ziel_m) -> dict[str, float]:
    """Felder mit den Winkeln, bei denen die erste Achse durch ziel_m laeuft."""
    x, y, z = np.asarray(ziel_m, dtype=float) - objekt.position_m
    waagrecht = np.hypot(x, y)
    # Genau darueber oder darunter bleibt die Drehung, wie sie ist
    azimut = np.degrees(np.arctan2(y, x)) if waagrecht > 1e-6 else objekt.azimut_grad
    winkel = {"azimut_grad": azimut}
    if not isinstance(objekt, Gruppe) and np.hypot(waagrecht, z) > 1e-6:
        neigung = np.degrees(np.arctan2(z, waagrecht))
        if isinstance(objekt, LineArray):
            # Gehaengt an der Oberkante, die Achse laeuft eine halbe Elementhoehe darunter
            versatz = objekt.hoehe_m / 2 / np.hypot(waagrecht, z)
            neigung += np.degrees(np.arcsin(min(versatz, 1.0)))
        winkel["neigung_grad" if isinstance(objekt, LineArray) else "elevation_grad"] = neigung
    return {feld: round(float(w), STELLEN) + 0.0 for feld, w in winkel.items()}


def kegel(
    objekt: Quelle | LineArray | Gruppe, band_hz: float
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Raender (Orte, Richtungen), je (L, 3), des Bereichs bis 6 dB unter dem Pegel auf der Achse.

    Bei einer Gruppe hat jede Box ihren Kegel. Beim Line-Array ist es einer: seitlich die Grenze der
    Elemente, oben und unten die Achsen des ersten und letzten. Leer, wenn der Pegel einer Box
    nicht ringsum so weit abfaellt oder auf ihrer Achse nichts ankommt.
    """
    try:
        if isinstance(objekt, LineArray):
            return [_faecher(objekt, band_hz)]
        quellen = objekt.elemente().values() if isinstance(objekt, Gruppe) else [objekt]
        return [_rand(q, _grenze(q, band_hz, LAGEN_GRAD), LAGEN_GRAD) for q in quellen]
    except ValueError:
        return []


def _grenze(quelle: Quelle, band_hz: float, lagen_grad) -> np.ndarray:
    grenze = grenzwinkel_grad(quelle, [band_hz], lagen_grad, schritt_grad=SCHRITT_GRAD)[:, 0]
    if np.any(grenze >= 180):
        raise ValueError(_t("Pegel fällt nicht ringsum um 6 dB ab"))
    return grenze


def _rand(quelle: Quelle, winkel_grad, lage_grad) -> tuple[np.ndarray, np.ndarray]:
    """Ort und Richtungen im Winkel zur Achse, um sie gedreht: 0 Grad links, 90 oben."""
    w, lage = np.radians(winkel_grad), np.radians(lage_grad)
    richtung = np.column_stack([np.cos(w), np.sin(w) * np.cos(lage), np.sin(w) * np.sin(lage)])
    orte = np.broadcast_to(np.asarray(quelle.position_m, dtype=float), richtung.shape)
    return orte, richtung @ quelle.drehmatrix().T


def _faecher(array: LineArray, band_hz: float) -> tuple[np.ndarray, np.ndarray]:
    elemente = list(array.elemente().values())
    links, rechts = _grenze(elemente[0], band_hz, [0, 180])  # alle Elemente sind gleich
    quer = np.linspace(links, -rechts, 25)
    teile = [_rand(elemente[0], quer, 0)]
    teile += [_rand(q, [-rechts], 0) for q in elemente[1:-1]]
    teile += [_rand(elemente[-1], quer[::-1], 0)]
    teile += [_rand(q, [links], 0) for q in elemente[-2:0:-1]]
    return tuple(np.concatenate(t) for t in zip(*teile, strict=True))
