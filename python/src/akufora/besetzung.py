# SPDX-License-Identifier: GPL-3.0-or-later
"""Bestuhlung und Publikum in den Raum einsetzen: Material nur im Umriss einer Publikumsflaeche.

Der Umriss wird senkrecht auf den Boden darunter gelegt und dort ausgeschnitten. Die Huelle bleibt
geschlossen, die Flaeche bleibt eben: Seitenflaechen und Hoehe der Sitzreihen fehlen.
"""

from collections.abc import Mapping
from dataclasses import replace
from weakref import WeakKeyDictionary

import numpy as np

from akufora.geometrie import Material, Polygon, Raum, gleiche_punkte
from akufora.publikum import MAX_NEIGUNG_GRAD, Publikumsflaeche

BODEN_SPIEL_M = 0.5  # so weit darf der Boden abweichen, etwa bei Stufen unter einer Schraege
RAND_M = 2e-3  # naeher am Umriss wird nicht geschnitten, sonst entstehen Splitter
_MERKE = 8  # Besetzungen je Raum

_fertige: WeakKeyDictionary = WeakKeyDictionary()


def stoffnamen(raum: Raum, flaechen: Mapping[str, Publikumsflaeche]) -> dict[str, str]:
    """Name des eingesetzten Materials je Flaeche: ihr eigener, ausser eine Schicht heisst so."""
    vergeben = {f.material.name for f in raum.flaechen}
    namen = {}
    for name, flaeche in flaechen.items():
        if flaeche.material is not None:
            neu, nr = name, 2
            while neu in vergeben:
                neu, nr = f"{name} {nr}", nr + 1
            namen[name] = neu
            vergeben.add(neu)
    return namen


def besetze(raum: Raum, flaechen: Mapping[str, Publikumsflaeche]) -> tuple[Raum, tuple[str, ...]]:
    """Raum mit den Materialien der Publikumsflaechen und die Namen derer ohne Boden darunter.

    Flaechen ohne Material aendern nichts; hat keine eines, kommt derselbe Raum zurueck.
    Ueberlappen sich zwei, gilt die erste.
    """
    belegt = {n: f for n, f in flaechen.items() if f.material is not None}
    if not belegt:
        return raum, ()
    schluessel = tuple((n, f.ecken_m.tobytes(), id(f.material)) for n, f in belegt.items())
    merke = _fertige.setdefault(raum, {})
    if schluessel not in merke:
        while len(merke) >= _MERKE:
            merke.pop(next(iter(merke)))
        # Die Materialien bleiben dabei, damit ihre id nicht neu vergeben wird
        stoffe = [f.material for f in belegt.values()]
        merke[schluessel] = (*_setze_ein(raum, belegt), stoffe)
    return merke[schluessel][:2]


def _setze_ein(raum: Raum, belegt: Mapping[str, Publikumsflaeche]):
    namen, ohne = stoffnamen(raum, belegt), []
    dicht = not raum.pruefe()
    for name, flaeche in belegt.items():
        neu = _lege_auf(raum, flaeche, replace(flaeche.material, name=namen[name]), name,
                        {namen[n] for n in belegt})  # fmt: skip
        if neu is None or (dicht and neu.pruefe()):
            ohne.append(name)
        else:
            raum = neu
    return raum, tuple(ohne)


def _lege_auf(raum: Raum, flaeche: Publikumsflaeche, material: Material, name: str, fremde: set):
    from akufora.baukasten import _lege_feld  # braucht seinerseits viele Module
    from akufora.export_gltf import dreiecke

    umriss = Polygon(flaeche.ecken_m, material, name)
    if umriss.normale[2] < 0:
        umriss = Polygon(flaeche.ecken_m[::-1], material, name)
    ziele = [
        nr
        for nr, f in enumerate(raum.flaechen)
        if f.normale[2] > np.cos(np.radians(MAX_NEIGUNG_GRAD)) - 1e-6
        and f.material.name not in fremde
        and _liegt_unter(f, umriss, flaeche.zellen_m.mean(axis=1), dreiecke)
    ]
    if not ziele:
        return None
    zellen = [_zelle(umriss.ecken_m[d][:, :2]) for d in dreiecke(umriss)]
    stuecke, nummern = [], []
    for nr in ziele:
        f = raum.flaechen[nr]
        for d in dreiecke(f):
            stuecke.append(f.ecken_m[d])
            nummern.append(nr)
    neu = len(raum.flaechen)
    stuecke, nummern, getroffen = _lege_feld(stuecke, nummern, set(ziele), zellen, neu, RAND_M)
    if not getroffen:
        return None
    return _fuege_zusammen(raum, set(ziele), stuecke, nummern, material, name)


def _liegt_unter(f: Polygon, umriss: Polygon, mitten: np.ndarray, dreiecke) -> bool:
    """Ob sich Boden und Umriss von oben gesehen decken und dabei hoechstens wenig abweichen."""
    if np.any(f.ecken_m[:, :2].max(axis=0) < umriss.ecken_m[:, :2].min(axis=0)) or np.any(
        f.ecken_m[:, :2].min(axis=0) > umriss.ecken_m[:, :2].max(axis=0)
    ):
        return False
    # Beide Richtungen: kleine Stufen verfehlt das Raster, kleine Umrisse die Dreiecke des Bodens
    return _nahe(mitten, f) or _nahe(f.ecken_m[dreiecke(f)].mean(axis=1), umriss)


def _nahe(punkte: np.ndarray, ziel: Polygon) -> bool:
    hoehe = -ziel.abstand_m(punkte) / ziel.normale[2]
    nah = np.abs(hoehe) < BODEN_SPIEL_M
    lote = punkte[nah] + np.outer(hoehe[nah], [0, 0, 1])
    return bool(len(lote) and ziel.enthaelt(lote).any())


def _zelle(dreieck: np.ndarray) -> np.ndarray:
    """Senkrechte Ebenen ueber den Seiten, je Zeile Normale nach innen und Abstand."""
    kante = np.roll(dreieck, -1, axis=0) - dreieck
    innen = np.column_stack([-kante[:, 1], kante[:, 0]])
    innen /= np.linalg.norm(innen, axis=1)[:, None]
    return np.column_stack([innen, np.zeros(3), -np.einsum("ij,ij->i", innen, dreieck)])


def _fuege_zusammen(raum, ersetzt: set[int], stuecke, nummern, material, name) -> Raum:
    """Raum mit den Stuecken statt der ersetzten Flaechen; Nachbarn bekommen die neuen Ecken."""
    from akufora.import_obj import FANG_IMPORT_M, _fasse_zusammen, _teile_kanten

    bleibt = [(nr, f) for nr, f in enumerate(raum.flaechen) if nr not in ersetzt]
    alle = [*(f.ecken_m for _, f in bleibt), *stuecke]
    punkte = np.concatenate(alle)
    ecken = gleiche_punkte(punkte, FANG_IMPORT_M).tolist()
    netz, start = [], 0
    for teil in alle:
        folge = ecken[start : start + len(teil)]
        start += len(teil)
        netz.append([e for e, v in zip(folge, folge[-1:] + folge[:-1], strict=True) if e != v])
    da = [i for i, f in enumerate(netz) if i < len(bleibt) or len(f) > 2]
    herkunft = [*(nr for nr, _ in bleibt), *nummern]
    herkunft, netz = [herkunft[i] for i in da], _teile_kanten([netz[i] for i in da], punkte)
    flaechen = {}
    for (nr, f), folge in zip(bleibt, netz, strict=False):
        # Unveraenderte Flaechen behalten genau ihre Ecken
        neue = len(folge) > len(f.ecken_m)
        flaechen[nr] = [replace(f, ecken_m=punkte[folge]) if neue else f]
    rest = netz[len(bleibt) :]
    stoff = [str(nr) for nr in herkunft[len(bleibt) :]]
    for start, folge in _fasse_zusammen(rest, stoff, punkte):
        nr = int(stoff[start])
        if nr == len(raum.flaechen):
            f = Polygon(punkte[folge], material, name)
        else:
            f = replace(raum.flaechen[nr], ecken_m=punkte[folge])
        flaechen.setdefault(nr, []).append(f)
    return Raum([f for nr in sorted(flaechen) for f in flaechen[nr]])
