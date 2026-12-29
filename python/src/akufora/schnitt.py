# SPDX-License-Identifier: GPL-3.0-or-later
"""Schnittebenen durch das Raumvolumen mit einem Raster aus Punkten (Pflichtenheft, "Mappings")."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from akufora.geometrie import Raum
from akufora.texte import uebersetze, zahlentext

_AUF_ACHSE = 1e-9


@dataclass(frozen=True)
class Schnittebene:
    """Waagrechte oder senkrechte Ebene durch den ganzen Raum.

    hoehe_m: Hoehe z einer waagrechten Ebene. Fuer eine senkrechte stattdessen von_m und bis_m, zwei
        Punkte (x, y) im Grundriss: Die Ebene laeuft durch beide und darueber hinaus. Gezeigt wird
        sie mit bis_m rechts von von_m; laengs einer Achse steigt x bzw. y immer nach rechts.
    raster_m: groesste Seitenlaenge der Rasterzellen.
    abstand_m: so weit bleiben die Plaetze von allen Raumflaechen weg. Nachhall und Kennwerte
        brauchen mindestens 0,2 m, sonst reichen die Empfangskugeln in die Waende.
    """

    hoehe_m: float | None = None
    von_m: Sequence[float] | None = None
    bis_m: Sequence[float] | None = None
    raster_m: float = 0.25
    abstand_m: float = 0.0

    def __post_init__(self):
        senkrecht = self.von_m is not None and self.bis_m is not None
        if (self.hoehe_m is None) != senkrecht or (self.von_m is None) != (self.bis_m is None):
            raise ValueError("Schnittebene braucht entweder hoehe_m oder von_m und bis_m")
        if not self.raster_m > 0:
            raise ValueError("Rasterweite muss größer 0 sein")
        if not self.abstand_m >= 0:
            raise ValueError("Der Abstand zu den Flächen darf nicht negativ sein")
        if senkrecht:
            for name in ("von_m", "bis_m"):
                if np.shape(getattr(self, name)) != (2,):
                    raise ValueError("von_m und bis_m sind Punkte (x, y) im Grundriss")
                object.__setattr__(self, name, tuple(float(w) for w in getattr(self, name)))
            if np.hypot(*np.subtract(self.bis_m, self.von_m)) < 1e-3:
                raise ValueError("von_m und bis_m müssen verschieden sein")

    @property
    def normale(self) -> np.ndarray:
        return np.cross(*_lage(self)[1])

    def kanten_m(self, raum: Raum) -> np.ndarray:
        """Strecken (K, 2, 3), in denen die Ebene die Raumflaechen schneidet; ohne Raster."""
        return _kanten(self, raum)

    def raster(self, raum: Raum) -> "Schnittraster":
        """Rasterpunkte im Raum; die zuletzt gebrauchten Raster bleiben im Speicher."""
        return _raster(self, raum)


class Schnittraster:
    """Punkte einer Schnittebene im Raum, zum Rechnen und Zeichnen.

    punkte_m (P, 3): Zellmitten, die im Raum liegen. zellen_m (P, 4, 3): Ecken der Zellen.
    kanten_m (K, 2, 3): Strecken, in denen die Ebene die Raumflaechen schneidet.
    """

    def __init__(self, ebene: Schnittebene, raum: Raum):
        self.ebene = ebene
        self._ursprung, self._achsen, self._waagrecht = _lage(ebene)
        self.normale = ebene.normale
        self.kanten_m = ebene.kanten_m(raum)
        if not len(self.kanten_m):
            raise ValueError("Schnittebene liegt nicht im Raum")

        lage = self.lage_m(self.kanten_m).reshape(-1, 2)
        unten, spanne = lage.min(axis=0), np.ptp(lage, axis=0)
        if (spanne > 2 * ebene.abstand_m).all():  # sonst bleibt unten ohnehin nichts uebrig
            unten, spanne = unten + ebene.abstand_m, spanne - 2 * ebene.abstand_m
        anzahl = np.maximum(np.ceil(spanne / ebene.raster_m - 1e-9).astype(int), 1)
        schritt = spanne / anzahl
        gitter = np.stack(np.meshgrid(*map(np.arange, anzahl), indexing="ij"), axis=-1)
        gitter = gitter.reshape(-1, 2)
        mitten = self._ursprung + (unten + (gitter + 0.5) * schritt) @ self._achsen
        innen = raum.enthaelt(mitten)
        if not innen.any():
            raise ValueError("Kein Rasterpunkt der Schnittebene liegt im Raum")
        if ebene.abstand_m:
            innen[innen] = _weit_weg(raum, mitten[innen], ebene.abstand_m)
            if not innen.any():
                weite = zahlentext(f"{ebene.abstand_m:g}")
                raise ValueError(
                    f"Kein Rasterpunkt der Schnittebene hält {weite} m Abstand zu allen Flächen"
                )
        umlauf = np.array([(0, 0), (1, 0), (1, 1), (0, 1)])
        self.punkte_m = mitten[innen]
        ecken = unten + (gitter[innen, None] + umlauf) * schritt
        self.zellen_m = self._ursprung + ecken @ self._achsen
        for feld in (self.punkte_m, self.zellen_m, self.kanten_m):
            feld.setflags(write=False)  # dasselbe Raster geht an mehrere Aufrufer

    @property
    def achsennamen(self) -> tuple[str, str]:
        """Beschriftung der Zeichenachsen in der aktuellen Sprache."""
        if self.ebene.hoehe_m is not None:
            return self._waagrecht, "y in m"
        if self._waagrecht is not None:
            return self._waagrecht, "z in m"
        x, y = (zahlentext(f"{w:g}") for w in self._ursprung[:2])
        return uebersetze("Strecke ab ({x} m; {y} m) in m", x=x, y=y), "z in m"

    def lage_m(self, punkte_m) -> np.ndarray:
        """Zeichenkoordinaten (..., 2) von Raumpunkten (..., 3), senkrecht auf die Ebene."""
        return (np.asarray(punkte_m, dtype=float) - self._ursprung) @ self._achsen.T

    def abstand_m(self, punkte_m) -> np.ndarray:
        return np.abs((np.asarray(punkte_m, dtype=float) - self._ursprung) @ self.normale)


def _weit_weg(raum: Raum, punkte: np.ndarray, abstand_m: float) -> np.ndarray:
    """Welche Punkte (P, 3) mindestens abstand_m von jeder Raumflaeche entfernt sind."""
    weit, grenze = np.ones(len(punkte), dtype=bool), abstand_m - 1e-9
    for flaeche in raum.flaechen:
        ecken = flaeche.ecken_m
        # Die genaue Entfernung ist teuer, die meisten Punkte scheiden schon am Quader aus
        nahe = np.flatnonzero(
            weit
            & (punkte > ecken.min(axis=0) - abstand_m).all(axis=1)
            & (punkte < ecken.max(axis=0) + abstand_m).all(axis=1)
        )
        if len(nahe):
            weit[nahe] = flaeche.entfernung_m(punkte[nahe]) >= grenze
    return weit


def _lage(ebene: Schnittebene) -> tuple[np.ndarray, np.ndarray, str | None]:
    """Ursprung, die beiden Achsen in der Ebene und die Beschriftung der ersten."""
    if ebene.hoehe_m is not None:
        return np.array([0.0, 0.0, ebene.hoehe_m]), np.eye(3)[:2], "x in m"
    von = np.array([*ebene.von_m, 0.0])
    u = np.array([*ebene.bis_m, 0.0]) - von
    u /= np.linalg.norm(u)
    name = None
    for achse in (0, 1):
        if abs(u[1 - achse]) < _AUF_ACHSE:  # Beschriftung mit der Raumkoordinate
            u, name = np.eye(3)[achse], f"{'xy'[achse]} in m"
            von[achse] = 0.0
    return von, np.stack([u, [0.0, 0.0, 1.0]]), name


@lru_cache(maxsize=64)
def _kanten(ebene: Schnittebene, raum: Raum) -> np.ndarray:
    kanten = _schnittkanten(raum, _lage(ebene)[0], ebene.normale)
    kanten.setflags(write=False)
    return kanten


@lru_cache(maxsize=16)
def _raster(ebene: Schnittebene, raum: Raum) -> Schnittraster:
    return Schnittraster(ebene, raum)


def _schnittkanten(raum: Raum, ursprung: np.ndarray, normale: np.ndarray) -> np.ndarray:
    """Strecken (K, 2, 3), in denen eine Ebene die Raumflaechen schneidet.

    Flaechen in der Ebene selbst zaehlen nicht, ihre Raender liefern die Nachbarflaechen.
    """
    strecken = []
    for flaeche in raum.flaechen:
        a = flaeche.ecken_m
        b = np.roll(a, -1, axis=0)
        d_a, d_b = (a - ursprung) @ normale, (b - ursprung) @ normale
        # Halboffen gezaehlt: Eine Ecke genau auf der Ebene gehoert zur positiven Seite
        kreuzt = (d_a >= 0) != (d_b >= 0)
        if not kreuzt.any():
            continue
        t = d_a[kreuzt] / (d_a[kreuzt] - d_b[kreuzt])
        punkte = a[kreuzt] + t[:, None] * (b[kreuzt] - a[kreuzt])
        # Bei konkaven Flaechen liegt zwischen jedem zweiten Paar von Schnittpunkten eine Luecke
        laengs = np.cross(flaeche.normale, normale)
        strecken.append(punkte[np.argsort(punkte @ laengs)].reshape(-1, 2, 3))
    return np.concatenate(strecken) if strecken else np.empty((0, 2, 3))
