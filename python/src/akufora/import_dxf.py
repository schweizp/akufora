# SPDX-License-Identifier: GPL-3.0-or-later
"""Import von CAD-Zeichnungen im Format DXF, Pflichtenheft F01.

Optional: Das Lesen uebernimmt ezdxf (MIT), zu installieren mit `pip install akufora[dxf]`.

`lade_dxf` liest 3D-Modelle aus Flaechen (3DFACE, Polyface- und Polygonnetze, MESH, Linienzuege mit
Objekthoehe), auch in Bloecken. Der Layer bestimmt das Material. Danach laeuft dieselbe Aufbereitung
wie bei OBJ, siehe `import_obj`. `dxf_grundrisse` liest geschlossene Linienzuege fuer den Baukasten,
`lies_plan` alle Linien eines 2D-Plans zum Ansehen und Nachzeichnen.
Ausgeschaltete und gefrorene Layer bleiben weg.
"""

import warnings
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from akufora.geometrie import FANG_M, Material, Raum
from akufora.import_obj import baue_raum, vereine_seiten

_BOGEN_M = 0.01  # so weit liegen hochgezogene Boegen hoechstens neben dem Kreis
_LINIENFANG_M = 0.01  # so nah liegen die Enden von Linien, die zusammengehoeren
_VOLUMEN = {"3DSOLID", "BODY", "REGION", "SURFACE", "EXTRUDEDSURFACE", "LOFTEDSURFACE",
            "REVOLVEDSURFACE", "SWEPTSURFACE"}  # fmt: skip
_LINIEN = {"LWPOLYLINE", "POLYLINE", "CIRCLE", "ELLIPSE", "SPLINE", "LINE", "ARC"}


class OhneEinheit(ValueError):
    """Die Zeichnung nennt keine Einheit; `einheit_m` muss sie angeben."""


class NurPlan(ValueError):
    """Die Zeichnung hat keine 3D-Flaechen."""


@dataclass(frozen=True, eq=False)
class Planzeichnung:
    """Linien eines 2D-Plans von oben gesehen, je Layer als Punkte (P, 2) in Zeichnungseinheiten.

    einheit_m: Laenge einer Zeichnungseinheit laut Datei; None, wenn sie keine nennt.
    """

    linien: dict[str, list[np.ndarray]]
    einheit_m: float | None = None

    def grundrisse(self, einheit_m: float) -> dict[str, list[np.ndarray]]:
        """Geschlossene Linienzuege je Layer wie bei `dxf_grundrisse`, in Zeichnungseinheiten."""
        gefunden = {n: _umlaeufe(z, einheit_m) for n, z in sorted(self.linien.items())}
        return {name: zuege for name, zuege in gefunden.items() if zuege}


def lade_dxf(
    pfad: str | Path,
    materialien: Mapping[str, Material],
    einheit_m: float | None = None,
    ohne: Sequence[str] = (),
) -> Raum:
    """Raum aus einer DXF-Datei mit 3D-Flaechen; danach `Raum.pruefe` aufrufen.

    materialien: Zuordnung vom Layernamen. Objekte eines Blocks auf Layer 0 gehoeren zum Layer, auf
        dem der Block eingefuegt ist.
    einheit_m: Laenge einer Zeichnungseinheit in m; ohne Angabe die Einheit aus der Datei.
    ohne: Layer, die wegbleiben.
    """
    zeichnung, einheit_m = _oeffne(Path(pfad), einheit_m)
    punkte, flaechen, layer = [], [], []
    fremd: Counter = Counter()
    anzahl = 0
    for objekt, name in _objekte(zeichnung, ohne):
        art = objekt.dxftype()
        if art in _VOLUMEN:
            fremd[art] += 1
        for ecken, seiten in _netze(objekt, _BOGEN_M / einheit_m):
            punkte.append(ecken)
            flaechen += [[i + anzahl for i in f] for f in seiten]
            layer += [name] * len(seiten)
            anzahl += len(ecken)
    if fremd:
        warnings.warn(
            "Volumenkörper sind in DXF verschlüsselt und fehlen im Raum: "
            + ", ".join(f"{n} x {art}" for art, n in sorted(fremd.items()))
            + ". Im CAD-Programm vorher in Netze umwandeln",
            stacklevel=2,
        )
    if not flaechen:
        raise NurPlan(f"{Path(pfad).name} enthält keine 3D-Flächen. Für 2D-Pläne: dxf_grundrisse")
    orte = np.concatenate(punkte) * einheit_m
    if not np.all(np.isfinite(orte)):
        raise ValueError(f"{Path(pfad).name} enthält ungültige Koordinaten")
    return baue_raum(orte, *vereine_seiten(orte, flaechen, layer, layer), materialien)


def dxf_grundrisse(
    pfad: str | Path, einheit_m: float | None = None, abweichung_m: float = 0.05
) -> dict[str, list[np.ndarray]]:
    """Geschlossene Linienzuege je Layer als Ecken (E, 2) in m, der groesste zuerst.

    Sie laufen gegen den Uhrzeigersinn und passen damit als Grundriss in `baukasten.Saal`. Boegen
    werden zu geraden Stuecken, die hoechstens abweichung_m neben dem Bogen liegen. Einzelne Linien
    gelten als geschlossen, wenn an jedem ihrer Enden genau eine weitere desselben Layers anfaengt.
    """
    if not abweichung_m > 0:
        raise ValueError("abweichung_m muss größer 0 sein")
    zeichnung, einheit_m = _oeffne(Path(pfad), einheit_m)
    linien = _plan_linien(zeichnung, lambda _: abweichung_m / einheit_m)
    gefunden = {n: _umlaeufe(z, einheit_m) for n, z in sorted(linien.items())}
    return {n: [e * einheit_m for e in zuege] for n, zuege in gefunden.items() if zuege}


def lies_plan(pfad: str | Path) -> Planzeichnung:
    """Alle Linien einer Zeichnung; ValueError, wenn es keine gibt.

    Boegen sind unabhaengig von der Einheit auf ein Tausendstel ihrer Groesse genau.
    """
    zeichnung = _lies(Path(pfad))
    linien = _plan_linien(zeichnung, lambda groesse: groesse / 1000)
    if not linien:
        raise ValueError(f"{Path(pfad).name} enthält keine Linien")
    return Planzeichnung(linien, _einheit_m(zeichnung))


def _plan_linien(zeichnung, abweichung) -> dict[str, list[np.ndarray]]:
    """Linienzuege (P, 2) je Layer. abweichung: aus der Groesse eines Objekts seine Genauigkeit."""
    from ezdxf import path

    linien: dict[str, list[np.ndarray]] = {}
    for objekt, name in _objekte(zeichnung, ()):
        if objekt.dxftype() not in _LINIEN or _ist_netz(objekt):
            continue
        punkte = np.array([tuple(p) for p in path.make_path(objekt).control_vertices()])
        if len(punkte) < 2 or not np.all(np.isfinite(punkte)):
            continue
        if groesse := float(np.ptp(punkte, axis=0).max()):
            zug = _linienzug(objekt, abweichung(groesse))[:, :2]
            linien.setdefault(name, []).append(zug)
    return linien


def _umlaeufe(zuege: list[np.ndarray], einheit_m: float) -> list[np.ndarray]:
    """Geschlossene Zuege gegen den Uhrzeigersinn ohne doppelte Ecken, der groesste zuerst."""
    fang = FANG_M / einheit_m
    zu = [len(z) > 3 and np.linalg.norm(z[0] - z[-1]) <= fang for z in zuege]
    offen = [z for z, ist_zu in zip(zuege, zu, strict=True) if not ist_zu]
    ergebnis = []
    for ecken in [z[:-1] for z, ist_zu in zip(zuege, zu, strict=True) if ist_zu] + _verkette(
        offen, _LINIENFANG_M / einheit_m
    ):
        ecken = ecken[np.linalg.norm(ecken - np.roll(ecken, 1, axis=0), axis=1) > fang]
        if len(ecken) < 3:
            continue
        x, y = (ecken - ecken[0]).T
        inhalt = float(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2
        if abs(inhalt) * einheit_m**2 > 1e-6:
            ergebnis.append((abs(inhalt), ecken[:: int(np.sign(inhalt))]))
    return [e for _, e in sorted(ergebnis, key=lambda z: -z[0])]


def _verkette(zuege: list[np.ndarray], fang: float) -> list[np.ndarray]:
    """Ringe aus offenen Linien; wo sich mehr als zwei treffen, ist unklar, wie es weitergeht."""
    if len(zuege) < 2:
        return []
    enden = np.array([(z[0], z[-1]) for z in zuege]).reshape(-1, 2)
    paare = cKDTree(enden).query_pairs(fang, output_type="ndarray")
    netz = coo_array((np.ones(len(paare)), paare.T), shape=(len(enden),) * 2)
    knoten = connected_components(netz, directed=False)[1].reshape(-1, 2)
    kanten: dict[tuple, int] = {}
    for nr, (a, b) in enumerate(knoten.tolist()):
        if a != b:  # doppelt gezeichnete gerade Linien zaehlen einmal
            kanten.setdefault((min(a, b), max(a, b), 0 if len(zuege[nr]) == 2 else nr + 1), nr)
    an: dict[int, list[int]] = {}
    for nr in kanten.values():
        for k in knoten[nr].tolist():
            an.setdefault(k, []).append(nr)
    ringe, benutzt = [], set()
    for start in kanten.values():
        nr, (anfang, ort), ring = start, knoten[start].tolist(), []
        while nr not in benutzt:
            benutzt.add(nr)
            vorwaerts = knoten[nr, 1] == ort
            ring.append((zuege[nr] if vorwaerts else zuege[nr][::-1])[:-1])
            if ort == anfang or len(an[ort]) != 2:
                break
            nr = next(n for n in an[ort] if n != nr)
            a, b = knoten[nr].tolist()
            ort = b if a == ort else a
        if ort == anfang and len(an[anfang]) == 2 and len(ring) > 1:
            ringe.append(np.concatenate(ring))
    return ringe


def _ist_netz(objekt) -> bool:
    """Ob ein POLYLINE-Objekt ein Netz ist statt eines Linienzugs."""
    return objekt.dxftype() == "POLYLINE" and not (objekt.is_2d_polyline or objekt.is_3d_polyline)


def _netze(objekt, abweichung: float):
    """Flaechen eines Objekts als (Ecken, Eckennummern je Flaeche) in Zeichnungseinheiten."""
    from ezdxf import disassemble

    art = objekt.dxftype()
    if art == "3DFACE":
        ecken = np.array([tuple(p) for p in objekt.wcs_vertices()])
        yield ecken, [list(range(len(ecken)))]
    elif art == "MESH" or _ist_netz(objekt):
        netz = disassemble.make_primitive(objekt).mesh
        if netz is not None and netz.faces:
            yield np.array([tuple(p) for p in netz.vertices]), [list(f) for f in netz.faces]
    elif art in _LINIEN and (hoehe := objekt.dxf.get("thickness", 0.0)):
        unten = _linienzug(objekt, abweichung)
        n = len(unten)
        richtung = np.array(tuple(objekt.dxf.get("extrusion", (0, 0, 1))), dtype=float)
        oben = unten + hoehe * richtung / np.linalg.norm(richtung)
        yield np.concatenate([unten, oben]), [[i, i + 1, n + i + 1, n + i] for i in range(n - 1)]


def _linienzug(objekt, abweichung: float) -> np.ndarray:
    """Ecken (E, 3) in Zeichnungseinheiten, bei geschlossenen Zuegen ist die letzte die erste."""
    from ezdxf import path

    if _ist_netz(objekt):
        return np.empty((0, 3))
    zug = path.make_path(objekt)
    return np.array([tuple(p) for p in zug.flattening(abweichung)], dtype=float).reshape(-1, 3)


def _oeffne(pfad: Path, einheit_m: float | None):
    """Zeichnung und Laenge einer Einheit in m."""
    zeichnung = _lies(pfad)
    if einheit_m is None:
        einheit_m = _einheit_m(zeichnung)
        if einheit_m is None:
            raise OhneEinheit(
                f"{pfad.name} nennt keine Einheit; einheit_m angeben, z. B. 0.001 bei Millimetern"
            )
    if not einheit_m > 0:
        raise ValueError("einheit_m muss größer 0 sein")
    return zeichnung, einheit_m


def _einheit_m(zeichnung) -> float | None:
    from ezdxf import units

    return units.conversion_factor(zeichnung.units, units.M) if zeichnung.units else None


def _lies(pfad: Path):
    try:
        import ezdxf
        from ezdxf import recover
    except ImportError as fehler:
        raise ImportError("Für DXF-Dateien fehlt ezdxf: pip install akufora[dxf]") from fehler
    if not pfad.is_file():
        raise FileNotFoundError(pfad)
    try:
        zeichnung, _ = recover.readfile(str(pfad))
    except (OSError, ezdxf.DXFError) as fehler:
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler}") from fehler
    return zeichnung


def _objekte(zeichnung, ohne: Sequence[str]):
    """Sichtbare Objekte des Modellbereichs mit ihrem Layer, Bloecke aufgeloest."""
    # Layernamen unterscheiden in DXF nicht zwischen Gross- und Kleinschreibung
    namen = {layer.dxf.name.casefold(): layer.dxf.name for layer in zeichnung.layers}
    aus = {
        layer.dxf.name.casefold()
        for layer in zeichnung.layers
        if layer.is_off() or layer.is_frozen()
    }
    weg = {n.casefold() for n in ohne}
    gesehen = set()

    def durchlaufe(objekte, eltern: str | None, tiefe: int):
        for objekt in objekte:
            name = objekt.dxf.get("layer", "0")
            if name == "0" and eltern is not None:
                name = eltern
            name = namen.get(name.casefold(), name)
            gesehen.add(name.casefold())
            if name.casefold() in aus or objekt.dxf.get("invisible", 0):
                continue
            if objekt.dxftype() == "INSERT":
                if tiefe > 20:
                    raise ValueError("Blöcke sind zu tief verschachtelt")
                teile = objekt.multi_insert() if objekt.mcount > 1 else [objekt]
                for teil in teile:
                    yield from durchlaufe(teil.virtual_entities(), name, tiefe + 1)
            elif name.casefold() not in weg:
                yield objekt, name

    yield from durchlaufe(zeichnung.modelspace(), None, 0)
    if fehlt := weg - gesehen - set(namen):
        raise ValueError(f"Layer gibt es nicht: {', '.join(sorted(fehlt))}")
