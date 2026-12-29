# SPDX-License-Identifier: GPL-3.0-or-later
"""Publikumsflaechen als Rechteck auf den Boden legen und an Griffen aendern, ohne Fenster."""

from dataclasses import dataclass

import numpy as np

from akufora.geometrie import Raum
from akufora.oberflaeche.bauen import Achse, Griff
from akufora.publikum import MAX_NEIGUNG_GRAD, Publikumsflaeche

SCHRITT_M = 0.1  # darauf rasten Orte und Masse ein
KLEINSTE_M = 0.5
WAND_AB_M = 1.0  # schmalere Waende, etwa an Saeulen, geben keine Richtung vor
HOECHSTENS_ECKEN = 40  # bei mehr Ecken gibt es nur den Griff zum Verschieben
#: Wo die Ecken eines Rechtecks laengs und quer liegen: 0 am Anfang, 1 am Ende
SEITEN = ((0, 0), (1, 0), (1, 1), (0, 1))


@dataclass(frozen=True, eq=False)
class Anfang:
    """Erste Ecke eines Rechtecks und seine Richtungen in der Ebene des Bodens."""

    ort_m: np.ndarray
    laengs: np.ndarray
    quer: np.ndarray


@dataclass(frozen=True, eq=False)
class Rechteck:
    """ort_m: erste Ecke; laengs und quer: Einheitsvektoren; laenge_m und breite_m dazu."""

    ort_m: np.ndarray
    laengs: np.ndarray
    quer: np.ndarray
    laenge_m: float
    breite_m: float

    @classmethod
    def aus(cls, ecken_m) -> "Rechteck | None":
        """None, wenn die Ecken (E, 3) kein Rechteck bilden."""
        ecken = np.asarray(ecken_m, dtype=float)
        if len(ecken) != 4 or np.linalg.norm(ecken[0] - ecken[1] + ecken[2] - ecken[3]) > 2e-3:
            return None
        a, b = ecken[1] - ecken[0], ecken[3] - ecken[0]
        laenge, breite = np.linalg.norm(a), np.linalg.norm(b)
        if min(laenge, breite) < 1e-3 or abs(a @ b) > 1e-3 * laenge * breite:
            return None
        return cls(ecken[0], a / laenge, b / breite, float(laenge), float(breite))

    @property
    def ecken_m(self) -> np.ndarray:
        a, b = self.laenge_m * self.laengs, self.breite_m * self.quer
        return np.array([self.ort_m + i * a + j * b for i, j in SEITEN])

    @property
    def mitte_m(self) -> np.ndarray:
        return self.ecken_m.mean(axis=0)

    @property
    def waagrecht(self) -> bool:
        return bool(max(abs(self.laengs[2]), abs(self.quer[2])) < 1e-6)

    @property
    def drehung_grad(self) -> float:
        """Richtung der Laenge im Grundriss, ab der x-Achse."""
        return float(np.degrees(np.arctan2(self.laengs[1], self.laengs[0])))

    def mit(self, laenge_m=None, breite_m=None, drehung_grad=None, mitte_m=None) -> "Rechteck":
        """Aendert Masse und Richtung um die Mitte. mitte_m (x, y): sie bleibt auf der Ebene.

        drehung_grad gilt nur fuer waagrechte Rechtecke.
        """
        mitte, laengs, quer = self.mitte_m, self.laengs, self.quer
        if mitte_m is not None:
            normale = np.cross(laengs, quer)
            weg = np.asarray(mitte_m, dtype=float) - mitte[:2]
            mitte = mitte + [*weg, -(weg @ normale[:2]) / normale[2]]
        if drehung_grad is not None:
            w = np.radians(drehung_grad - self.drehung_grad)
            drehe = np.array([[np.cos(w), -np.sin(w), 0], [np.sin(w), np.cos(w), 0], [0, 0, 1]])
            laengs, quer = drehe @ laengs, drehe @ quer
        a = self.laenge_m if laenge_m is None else float(laenge_m)
        b = self.breite_m if breite_m is None else float(breite_m)
        return Rechteck(mitte - (a * laengs + b * quer) / 2, laengs, quer, a, b)


def traegt_publikum(normale) -> bool:
    return bool(normale[2] > np.cos(np.radians(MAX_NEIGUNG_GRAD)))


def beginne(raum: Raum, nummer: int, ort_m) -> Anfang | None:
    """Erste Ecke auf der Raumflaeche nummer; None, wenn dort niemand sitzen kann.

    Das Rechteck liegt parallel zur naechsten Wand, damit es auch in schraegen Saelen passt.
    """
    normale = raum.flaechen[nummer].normale
    if not traegt_publikum(normale):
        return None
    ort = np.array(ort_m, dtype=float)
    weg = np.round(ort[:2] / SCHRITT_M) * SCHRITT_M - ort[:2]
    ort = ort + [*weg, -(weg @ normale[:2]) / normale[2]]
    laengs = np.array([*_wandrichtung(raum, ort), 0.0])
    laengs -= (laengs @ normale) * normale
    laengs /= np.linalg.norm(laengs)
    return Anfang(ort, laengs, np.cross(normale, laengs))


def _wandrichtung(raum: Raum, ort_m) -> np.ndarray:
    """Waagrechte Richtung (2,) der naechsten Wand, ohne Waende die x-Achse."""
    richtung, naechste = np.array([1.0, 0.0]), np.inf
    for f in raum.flaechen:
        if abs(f.normale[2]) > 0.1:
            continue
        laengs = np.array([-f.normale[1], f.normale[0]]) / np.hypot(*f.normale[:2])
        if np.ptp(f.ecken_m[:, :2] @ laengs) < WAND_AB_M:
            continue
        weite = float(f.entfernung_m(ort_m[None])[0])
        if weite < naechste - 1e-6:
            # Gleiche Richtung, egal von welcher Seite: zwischen -45 und 135 Grad
            richtung, naechste = laengs * (1 if laengs.sum() > 0 else -1), weite
    return richtung


def spanne_auf(anfang: Anfang, weg_m) -> np.ndarray | None:
    """Ecken (4, 3) des Rechtecks bis zur zweiten Ecke; None, wenn es noch zu klein ist.

    weg_m: Weg von der ersten zur zweiten Ecke laengs und quer.
    """
    a, b = np.round(np.asarray(weg_m, dtype=float) / SCHRITT_M) * SCHRITT_M
    if min(abs(a), abs(b)) < KLEINSTE_M - 1e-9:
        return None
    ort = anfang.ort_m + min(a, 0) * anfang.laengs + min(b, 0) * anfang.quer
    return Rechteck(ort, anfang.laengs, anfang.quer, abs(a), abs(b)).ecken_m


def _richtungen(flaeche: Publikumsflaeche) -> tuple[np.ndarray, np.ndarray]:
    if r := Rechteck.aus(flaeche.ecken_m):
        return r.laengs, r.quer
    a, b, _, d = flaeche.zellen_m[0]
    return (b - a) / np.linalg.norm(b - a), (d - a) / np.linalg.norm(d - a)


def griffe(flaeche: Publikumsflaeche) -> dict[str, Griff]:
    """Griffe zum Verschieben, an den Ecken und bei Rechtecken an den Kanten."""
    ecken = flaeche.ecken_m
    laengs, quer = _richtungen(flaeche)
    frei = Achse(laengs, 0.0, {}), Achse(quer, 0.0, {})
    zellen = flaeche.zellen_m.mean(axis=1)
    mitte = ecken.mean(axis=0)
    if (r := Rechteck.aus(ecken)) is None:  # sonst laege sie bei einem Winkel daneben
        mitte = zellen[np.linalg.norm(zellen - mitte, axis=1).argmin()]
    alle = {"mitte": Griff(mitte, frei)}
    if len(ecken) <= HOECHSTENS_ECKEN:
        alle |= {f"ecke {i}": Griff(e, frei) for i, e in enumerate(ecken)}
    if r:
        for i in range(4):
            achse = Achse(r.quer if i % 2 == 0 else r.laengs, 0.0, {})
            alle[f"kante {i}"] = Griff((ecken[i] + ecken[(i + 1) % 4]) / 2, (achse,))
    return alle


def _raste(weg) -> np.ndarray:
    return np.round(np.asarray(weg, dtype=float) / SCHRITT_M) * SCHRITT_M


def ziehe(flaeche: Publikumsflaeche, griff: str, weg_m) -> np.ndarray:
    """Ecken, nachdem ein Griff um weg_m je Achse gezogen ist. Rechtecke bleiben Rechtecke."""
    ecken, (art, _, nr) = flaeche.ecken_m, griff.partition(" ")
    r = Rechteck.aus(ecken)
    if art == "mitte" or r is None:
        weg = sum(w * a for w, a in zip(_raste(weg_m), _richtungen(flaeche), strict=True))
        if art == "mitte":
            return ecken + weg
        neu = ecken.copy()
        neu[int(nr)] += weg
        return neu
    i = int(nr)
    if art == "ecke":
        seiten, wege = SEITEN[i], list(weg_m)
    else:  # die Kante hinter Ecke i: vorn quer, rechts laengs, hinten quer, links laengs
        seiten, wege = (int(i == 1), int(i == 2)), [0.0, 0.0]
        wege[1 if i % 2 == 0 else 0] = weg_m[0]
    masse, ort = [r.laenge_m, r.breite_m], r.ort_m
    for nr_achse, richtung in enumerate((r.laengs, r.quer)):
        weg = wege[nr_achse] * (1 if seiten[nr_achse] else -1)
        if abs(weg) < SCHRITT_M / 2:
            continue
        neu = max(KLEINSTE_M, float(_raste(masse[nr_achse] + weg)))
        if not seiten[nr_achse]:  # die gegenueberliegende Seite bleibt stehen
            ort = ort + (masse[nr_achse] - neu) * richtung
        masse[nr_achse] = neu
    return Rechteck(ort, r.laengs, r.quer, *masse).ecken_m
