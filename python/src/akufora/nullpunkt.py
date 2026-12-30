# SPDX-License-Identifier: GPL-3.0-or-later
"""Nullpunkt eines Projekts verschieben: Alles behaelt seine Lage zueinander, nur die Zahlen nicht.

x laeuft von der Stirnwand nach hinten, y quer dazu nach rechts, z nach oben. Verschoben wird nur
waagrecht, der Boden bleibt bei seiner Hoehe.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np

from akufora.geometrie import Polygon, Raum

STELLEN = 12  # sonst wuerde aus 5,1 - 1,2 eine krumme Zahl


def raum_ab(raum: Raum, ort_m: Sequence[float]) -> Raum:
    """Derselbe Raum mit dem Nullpunkt an ort_m (x, y)."""
    if not np.any(ort_m):
        return raum
    return Raum([Polygon(_ab(f.ecken_m, ort_m), f.material, f.name) for f in raum.flaechen])


def lage_ab(felder: Mapping, ort_m: Sequence[float]) -> dict:
    """Die Felder eines `Projekt`, die Orte enthalten, mit dem Nullpunkt an ort_m (x, y).

    felder: alle mit Orten nach ihrem Namen in `Projekt`; andere bleiben unbeachtet.
    """

    def boxen(feld):
        return {
            n: replace(q, position_m=tuple(_ab(q.position_m, ort_m).tolist()))
            for n, q in felder[feld].items()
        }

    raum = felder["raum"]
    return {
        "raum": raum and raum_ab(raum, ort_m),
        "quellen": boxen("quellen"),
        "gruppen": boxen("gruppen"),
        "punkte_m": {n: tuple(_ab(o, ort_m).tolist()) for n, o in felder["punkte_m"].items()},
        "publikum": {
            n: replace(f, ecken_m=_ab(f.ecken_m, ort_m)) for n, f in felder["publikum"].items()
        },
        "schnitte": {
            n: s if s.von_m is None else replace(
                s, von_m=tuple(_ab(s.von_m, ort_m)), bis_m=tuple(_ab(s.bis_m, ort_m))
            )
            for n, s in felder["schnitte"].items()
        },
        "offen": {
            n: a if a.get("blick_m") is None
            else {**a, "blick_m": _ab(a["blick_m"], ort_m).tolist()}
            for n, a in felder["offen"].items()
        },
        "nullpunkt_m": tuple(np.add(felder["nullpunkt_m"], ort_m).round(STELLEN).tolist()),
    }  # fmt: skip


def _ab(orte_m, ort_m: Sequence[float]) -> np.ndarray:
    """Orte (..., 2) oder (..., 3), gezaehlt ab ort_m."""
    neu = np.array(orte_m, dtype=float)
    neu[..., :2] -= ort_m
    return neu.round(STELLEN) + 0.0  # ohne negative Null
