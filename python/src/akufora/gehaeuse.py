# SPDX-License-Identifier: GPL-3.0-or-later
"""Gehaeuse der Lautsprecher: Masse, Bezugspunkt und wahlweise ein 3D-Modell (Pflichtenheft F05).

Nur zum Zeichnen. Gerechnet wird mit der gemessenen Richtcharakteristik, in der das Gehaeuse schon
steckt; deshalb gehoert es weder zu den Messdaten noch zur Pruefsumme der Ergebnisse.

Achsen wie bei `Quelle`: x nach vorne, y nach links, z nach oben. Nullpunkt des Gehaeuses ist die
Mitte seiner Vorderseite.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

import h5py
import numpy as np

from akufora.hdf5 import hole
from akufora.lautsprecher import Lautsprecher

FORMAT, VERSION = "akufora-gehaeuse", 1
GROESSTES_M = 10.0  # laengste Seite; mehr ist eine falsche Einheit
FASE_M, RAND_M, VOR_M = 0.03, 0.02, 0.002  # Kante vorne, Rahmen um das Gitter, Gitter davor
_MODELLFELDER = ("punkte_m", "dreiecke", "farben", "kanten")
RUECKSEITE = 0.45  # Rueckseite des Symbols im Verhaeltnis zur Vorderseite


@dataclass(frozen=True, eq=False)
class Modell:
    """3D-Modell eines Gehaeuses in dessen Achsen.

    punkte_m: (N, 3). dreiecke: Punktnummern (D, 3). farben: sRGB mit 8 Bit je Dreieck (D, 3).
    kanten: Punktnummern (K, 2) von Linien, etwa aus einem Drahtmodell; meist leer.
    """

    punkte_m: np.ndarray
    dreiecke: np.ndarray
    farben: np.ndarray
    kanten: np.ndarray = field(default_factory=lambda: np.empty((0, 2), dtype=np.int32))

    def __post_init__(self):
        setze = object.__setattr__
        setze(self, "punkte_m", np.asarray(self.punkte_m, dtype=np.float32))
        setze(self, "dreiecke", np.asarray(self.dreiecke, dtype=np.int32))
        setze(self, "farben", np.asarray(self.farben, dtype=np.uint8))
        setze(self, "kanten", np.asarray(self.kanten, dtype=np.int32).reshape(-1, 2))
        n = len(self.dreiecke)
        if not n or self.dreiecke.shape != (n, 3) or self.farben.shape != (n, 3):
            raise ValueError("Das 3D-Modell braucht Dreiecke mit je einer Farbe")
        if self.punkte_m.ndim != 2 or self.punkte_m.shape[1] != 3:
            raise ValueError("Das 3D-Modell enthält ungültige Koordinaten")
        if not np.isfinite(self.punkte_m).all():
            raise ValueError("Das 3D-Modell enthält ungültige Koordinaten")
        nummern = self._nummern()
        if nummern.min() < 0 or nummern.max() >= len(self.punkte_m):
            raise ValueError("Das 3D-Modell nennt Ecken, die es nicht gibt")

    def _nummern(self) -> np.ndarray:
        return np.concatenate([self.dreiecke.ravel(), self.kanten.ravel()])

    @property
    def masse_m(self) -> tuple[float, float, float]:
        return tuple(float(m) for m in np.ptp(self.punkte_m[self._nummern()], axis=0))


@dataclass(frozen=True)
class Gehaeuse:
    """masse_m: Tiefe, Breite, Hoehe.

    bezug_m: der Punkt, der am Ort der Quelle liegt und um den sie sich dreht, also der
        Bezugspunkt der Messung; ab der Mitte der Vorderseite nach vorne, links und oben.
    herkunft: woher das Modell stammt, etwa der Dateiname.
    """

    masse_m: Sequence[float]
    bezug_m: Sequence[float] = (0.0, 0.0, 0.0)
    modell: Modell | None = None
    herkunft: str = ""

    def __post_init__(self):
        for name in ("masse_m", "bezug_m"):
            werte = tuple(float(w) for w in getattr(self, name))
            if len(werte) != 3 or not np.isfinite(werte).all():
                raise ValueError("Maße und Bezugspunkt brauchen je drei Zahlen")
            object.__setattr__(self, name, werte)
        if min(self.masse_m) <= 0 or max(self.masse_m) > GROESSTES_M:
            raise ValueError(f"Gehäusemaße müssen größer 0 und höchstens {GROESSTES_M:g} m sein")


def gehaeusekennung(box: Lautsprecher) -> str | None:
    """Unter diesem Namen liegt das Gehaeuse in Projekt und Datenbank; None ohne Namen."""
    return kennung_aus(box.hersteller, box.name)


def gehaeusekennungen(hersteller: str, name: str, originaldatei: str) -> tuple[str, ...]:
    """Wo ein Gehaeuse liegen kann, das erste vorhandene gilt.

    Meist zaehlen nur Hersteller und Name. Gibt es unter einem Namen verschiedene Gehaeuse, etwa
    liegend und stehend, steht das zweite unter einer Kennung, die auch die Messdatei nennt.
    """
    stamm = Path(originaldatei).stem
    alle = (kennung_aus(hersteller, f"{name} {stamm}") if stamm else None,)
    return tuple(k for k in (*alle, kennung_aus(hersteller, name)) if k is not None)


def kennungen_von(box: Lautsprecher) -> tuple[str, ...]:
    return gehaeusekennungen(box.hersteller, box.name, box.originaldatei)


@lru_cache(4096)
def kennung_aus(hersteller: str, name: str) -> str | None:
    from akufora.benutzerdatenbank import _kennung  # braucht seinerseits dieses Modul

    doppelt = name.casefold().startswith(hersteller.casefold())
    try:
        return _kennung(name if doppelt else f"{hersteller} {name}")
    except ValueError:
        return None


# Zeichnen


@dataclass(frozen=True)
class Seite:
    """Ebenes, konvexes Vieleck eines Gehaeuses; rolle: gehaeuse, gitter, akzent oder front."""

    ecken_m: np.ndarray
    normale: np.ndarray
    rolle: str

    def dreiecke(self) -> np.ndarray:
        """Hintereinander liegende Dreiecke (D * 3, 3)."""
        e = self.ecken_m
        return np.concatenate([[e[0], e[i], e[i + 1]] for i in range(1, len(e) - 1)])


def _seite(ecken, rolle: str) -> Seite:
    ecken = np.asarray(ecken, dtype=float)
    normale = np.cross(ecken[1] - ecken[0], ecken[2] - ecken[1])
    return Seite(ecken, normale / np.linalg.norm(normale), rolle)


def _rechteck(x: float, breite: float, unten: float, oben: float, rolle: str) -> Seite:
    """Nach vorne zeigendes Rechteck an der Stelle x."""
    b = breite / 2
    return _seite([(x, -b, unten), (x, b, unten), (x, b, oben), (x, -b, oben)], rolle)


@lru_cache(256)
def box_seiten(gehaeuse: Gehaeuse) -> tuple[Seite, ...]:
    """Massstaebliche Box um den Ort der Quelle, vorne mit Gitter und farbigem Streifen."""
    t, b, h = gehaeuse.masse_m
    fase = min(FASE_M, t / 4, b / 8)
    umriss = [
        (0, -b / 2 + fase), (0, b / 2 - fase), (-fase, b / 2),
        (-t, b / 2), (-t, -b / 2), (-fase, -b / 2),
    ]  # fmt: skip
    unten, oben = ([(x, y, z) for x, y in umriss] for z in (-h / 2, h / 2))
    seiten = [
        _seite([unten[i], unten[(i + 1) % 6], oben[(i + 1) % 6], oben[i]], "gehaeuse")
        for i in range(6)
    ]
    seiten += [_seite(oben, "gehaeuse"), _seite(unten[::-1], "gehaeuse")]
    rand = min(RAND_M, b / 12, h / 12)
    breite, streifen = b - 2 * fase - 2 * rand, max(0.05 * h, min(0.02, h / 6))
    grenze = -h / 2 + rand + streifen
    seiten.append(_rechteck(VOR_M, breite, grenze, h / 2 - rand, "gitter"))
    seiten.append(_rechteck(VOR_M, breite, -h / 2 + rand, grenze, "akzent"))
    versatz = -np.asarray(gehaeuse.bezug_m)
    return tuple(Seite(s.ecken_m + versatz, s.normale, s.rolle) for s in seiten)


def symbol_seiten(masse_m: Sequence[float]) -> tuple[Seite, ...]:
    """Trichter fuer Lautsprecher ohne bekannte Masse: zeigt Ort und Richtung, nicht die Groesse."""
    return _symbol_seiten(tuple(float(m) for m in masse_m))


@lru_cache(256)
def _symbol_seiten(masse_m: tuple[float, ...]) -> tuple[Seite, ...]:
    t, b, h = masse_m
    vorn, hinten = (
        [(x, y * f * b / 2, z * f * h / 2) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for x, f in ((t / 2, 1.0), (-t / 2, RUECKSEITE))
    )
    seiten = [
        _seite([hinten[(i + 1) % 4], vorn[(i + 1) % 4], vorn[i], hinten[i]], "gehaeuse")
        for i in range(4)
    ]
    return (*seiten, _seite(hinten[::-1], "gehaeuse"), _seite(vorn, "front"))


# Dateien


def speichere_gehaeuse(gehaeuse: Gehaeuse, pfad: str | Path | BinaryIO):
    """HDF5: Attribute format, formatversion, masse_m, bezug_m, herkunft; mit Modell die
    Datensaetze punkte_m, dreiecke, farben und kanten, siehe `Modell`."""
    with h5py.File(pfad, "w") as datei:
        datei.attrs["format"], datei.attrs["formatversion"] = FORMAT, VERSION
        for name in ("masse_m", "bezug_m", "herkunft"):
            datei.attrs[name] = getattr(gehaeuse, name)
        if gehaeuse.modell is not None:
            for name in _MODELLFELDER:
                feld = getattr(gehaeuse.modell, name)
                datei.create_dataset(name, data=feld, compression="gzip", shuffle=True)


def lade_gehaeuse(pfad: str | Path | BinaryIO) -> Gehaeuse:
    with h5py.File(pfad, "r") as datei:
        if datei.attrs.get("format") != FORMAT:
            raise ValueError(f"{datei.filename} ist keine Gehäusedatei von Akufora")
        if (version := datei.attrs["formatversion"]) > VERSION:
            raise ValueError(f"Format {version} ist neuer als dieses Programm ({VERSION})")
        modell = None
        if "dreiecke" in datei:
            modell = Modell(*(hole(datei, n)[()] for n in _MODELLFELDER))
        masse, bezug = datei.attrs["masse_m"], datei.attrs["bezug_m"]
        return Gehaeuse(masse, bezug, modell, str(datei.attrs["herkunft"]))
