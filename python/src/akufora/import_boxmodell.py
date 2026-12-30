# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Modelle von Lautsprechern einlesen: glTF, OBJ, DXF, SKP und Gehaeusedaten als JSON.

Anders als beim Raum muss das Modell nicht geschlossen sein. Es bleibt bei Dreiecken mit Farben,
sehr feine Modelle werden vereinfacht. Texturen fehlen.

Ein Drahtmodell bekommt Flaechen: die konvexe Huelle jedes Teils, das ueber Kanten zusammenhaengt.
Einspringende Teile wie Hornmuender sind dadurch zugedeckt, die Aussenmasse stimmen.
"""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError

from akufora import import_dxf, import_gltf, import_obj, import_skp
from akufora.gehaeuse import Gehaeuse, Modell

ENDUNGEN = (".glb", ".gltf", ".obj", ".dxf", ".skp")
EINHEITEN_M = (1.0, 0.001, 0.01, 0.0254)
UEBLICH_M = (0.08, 4.0)  # laengste Seite einer Box, um die Einheit zu vermuten
GRAU = (110, 116, 123)  # ohne Farbe in der Datei
HOECHSTENS = 20_000  # Dreiecke
KORPUS, FRONT = (74, 82, 91), (112, 121, 131)  # Huelle eines Drahtmodells
DUENNSTES_M = 0.001  # Platten ohne Dicke
RICHTUNGEN = {
    "+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0),
    "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1),
}  # fmt: skip


@dataclass(frozen=True, eq=False)
class Rohmodell:
    """Netz in den Achsen und der Einheit der Datei.

    einheit_m: aus der Datei, None, wenn sie keine nennt. vorne, oben: uebliche Richtungen des
    Formats, siehe `RICHTUNGEN`.
    """

    punkte: np.ndarray
    dreiecke: np.ndarray
    farben: np.ndarray
    einheit_m: float | None
    vorne: str
    oben: str
    kanten: np.ndarray = field(default_factory=lambda: np.empty((0, 2), dtype=int))

    @property
    def groesse(self) -> np.ndarray:
        """Ausdehnung laengs x, y und z in Einheiten der Datei."""
        return np.ptp(self.punkte[self.dreiecke].reshape(-1, 3), axis=0)

    def vermute_einheit_m(self, masse_m: Sequence[float] | None = None) -> float:
        """Die Einheit der Datei, wenn damit eine Box herauskommt, sonst die wahrscheinlichste.

        masse_m: bekannte Masse der Box, dann gewinnt die Einheit, die am besten dazu passt.
        """
        laengste = float(self.groesse.max())
        if masse_m is not None:
            soll = max(masse_m)
            return min(EINHEITEN_M, key=lambda e: abs(np.log(max(laengste * e, 1e-9) / soll)))
        reihe = [e for e in (self.einheit_m, *EINHEITEN_M) if e]
        passend = [e for e in reihe if UEBLICH_M[0] <= laengste * e <= UEBLICH_M[1]]
        return (passend or reihe)[0]


def lies_boxmodell(pfad: str | Path, hoechstens: int = HOECHSTENS) -> Rohmodell:
    """Liest eine Datei; danach `forme_modell` aufrufen.

    hoechstens: Zahl der Dreiecke, darueber wird vereinfacht.
    """
    pfad = Path(pfad)
    leser = {".glb": _gltf, ".gltf": _gltf, ".obj": _obj, ".dxf": _dxf, ".skp": _skp}
    if (endung := pfad.suffix.lower()) not in leser:
        raise ValueError(f"{pfad.name}: 3D-Modelle nur als .glb, .gltf, .obj, .dxf oder .skp")
    if endung == ".obj" and (draht := _obj_draht(pfad)) is not None:
        return draht
    punkte, flaechen, stoffe, farben, einheit_m, vorne, oben = leser[endung](pfad)
    if min(map(len, flaechen)) == max(map(len, flaechen)) == 3:
        dreiecke, nummern = np.asarray(flaechen), np.arange(len(flaechen))
    else:
        teile = [
            (nr, drei) for nr, f in enumerate(flaechen) for drei in _zerlege(np.asarray(f), punkte)
        ]
        nummern = np.array([nr for nr, _ in teile], dtype=int)
        dreiecke = np.array([drei for _, drei in teile]).reshape(-1, 3)
    namen = {name: farben.get(name, GRAU) for name in set(stoffe)}
    tabelle = np.array([namen[name] for name in stoffe], dtype=np.uint8)
    netz = _vereinfache(np.asarray(punkte, dtype=float), dreiecke, tabelle[nummern], hoechstens)
    if not len(netz[1]):
        raise ValueError(f"{pfad.name} enthält keine Flächen")
    return Rohmodell(*netz, einheit_m, vorne, oben)


def forme_modell(roh: Rohmodell, einheit_m: float, vorne: str, oben: str) -> Modell:
    """In Metern und den Achsen des Gehaeuses, Nullpunkt in der Mitte der Vorderseite.

    vorne, oben: wohin die Vorder- und die Oberseite in der Datei zeigen, siehe `RICHTUNGEN`.
    """
    x, z = (np.array(RICHTUNGEN[r], dtype=float) for r in (vorne, oben))
    if x @ z:
        raise ValueError("Vorderseite und Oberseite müssen verschiedene Achsen sein")
    if not einheit_m > 0:
        raise ValueError("einheit_m muss größer 0 sein")
    punkte = roh.punkte @ np.stack([x, np.cross(z, x), z]).T * einheit_m
    ecken = punkte[np.concatenate([roh.dreiecke.ravel(), roh.kanten.ravel()])]
    unten, oberste = ecken.min(axis=0), ecken.max(axis=0)
    null = np.array([oberste[0], *(unten + oberste)[1:] / 2])
    farben = roh.farben
    if len(roh.kanten):
        farben = _huellfarben(punkte - null, roh.dreiecke)
    return Modell(punkte - null, roh.dreiecke, farben, roh.kanten)


@dataclass(frozen=True)
class Gehaeusedaten:
    """Inhalt einer JSON-Datei; datei: Messdatei, aus der die Box stammt, ohne Ordner."""

    gehaeuse: Gehaeuse | None
    datei: str
    hersteller: str
    system: str
    name: str
    hat_quellen: bool


def ist_gehaeusedatei(daten) -> bool:
    return isinstance(daten, dict) and {"masse_mm", "punkte_m", "name", "datei"} <= daten.keys()


def lies_gehaeusedaten(pfad: str | Path) -> Gehaeusedaten:
    """Masse, Bezugspunkt und Geometrie einer Box aus JSON; gehaeuse None, wenn alles fehlt.

    Laengen in m, z nach oben, vorne ist -y. Felder: datei, hersteller, system, name, masse_mm
    (breite, hoehe, tiefe), bezugspunkt_m, punkte_m, kanten und flaechen als Punktnummern, quellen.
    """
    pfad = Path(pfad)
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8-sig"))
    except ValueError as fehler:
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler}") from fehler
    if not ist_gehaeusedatei(daten):
        raise ValueError(f"{pfad.name} enthält keine Gehäusedaten")
    try:
        gehaeuse = _aus_json(daten, pfad.name)
        return Gehaeusedaten(
            gehaeuse,
            str(daten["datei"]).replace("\\", "/").rsplit("/", 1)[-1],
            *(str(daten.get(k) or "") for k in ("hersteller", "system", "name")),
            bool(daten.get("quellen")),
        )
    except (KeyError, IndexError, TypeError) as fehler:
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler!r}") from fehler


def _aus_json(daten: dict, name: str) -> Gehaeuse | None:
    punkte = np.asarray(daten["punkte_m"], dtype=float).reshape(-1, 3)
    if not np.isfinite(punkte).all():
        raise ValueError(f"{name} enthält ungültige Koordinaten")
    kanten = np.asarray(daten.get("kanten") or [], dtype=int).reshape(-1, 2)
    flaechen = [np.asarray(f, dtype=int) for f in daten.get("flaechen") or [] if len(f) > 2]
    for nummern in (kanten, *flaechen):
        if nummern.size and not 0 <= nummern.min() <= nummern.max() < len(punkte):
            raise ValueError(f"{name} nennt Ecken, die es nicht gibt")
    modell = None
    if flaechen:
        dreiecke = np.concatenate([_zerlege(f, punkte) for f in flaechen])
        farben = np.tile(np.uint8(GRAU), (len(dreiecke), 1))
        roh = Rohmodell(*_vereinfache(punkte, dreiecke, farben, HOECHSTENS), 1.0, "-y", "+z")
    elif len(kanten):
        roh = _drahtmodell(punkte, kanten, 1.0, "-y", "+z")
    else:
        roh = None
    if roh is not None and len(roh.dreiecke):
        modell = forme_modell(roh, 1.0, "-y", "+z")
        masse = modell.masse_m
        ecken = roh.punkte[np.concatenate([roh.dreiecke.ravel(), roh.kanten.ravel()])]
    else:
        angaben = daten["masse_mm"] or {}
        masse = [float(angaben.get(k) or 0) / 1000 for k in ("tiefe", "breite", "hoehe")]
        ecken = punkte
    if max(masse) < 10 * DUENNSTES_M:
        return None
    bezug = np.zeros(3)
    if daten.get("bezugspunkt_m") is not None and len(ecken):
        # Mitte der Vorderseite in den Achsen der Datei
        unten, oben = ecken.min(axis=0), ecken.max(axis=0)
        ab = np.asarray(daten["bezugspunkt_m"], dtype=float) - [
            (unten[0] + oben[0]) / 2, unten[1], (unten[2] + oben[2]) / 2
        ]  # fmt: skip
        bezug = np.array([-ab[1], ab[0], ab[2]]).round(6) + 0.0
    return Gehaeuse([max(m, DUENNSTES_M) for m in masse], bezug, modell, name)


def _drahtmodell(punkte, kanten, einheit_m: float | None, vorne: str, oben: str) -> Rohmodell:
    """Je zusammenhaengendem Teil die konvexe Huelle; flache Teile bleiben Linien."""
    _, teil = connected_components(
        coo_array((np.ones(len(kanten)), kanten.T), shape=(len(punkte), len(punkte))),
        directed=False,
    )
    dreiecke = [np.empty((0, 3), dtype=int)]
    for nr in np.unique(teil[kanten[:, 0]]):
        nummern = np.flatnonzero(teil == nr)
        if len(nummern) > 3:
            try:
                dreiecke.append(nummern[ConvexHull(punkte[nummern]).simplices])
            except QhullError:  # eben oder eine Linie
                continue
    dreiecke = np.concatenate(dreiecke)
    farben = np.tile(np.uint8(KORPUS), (len(dreiecke), 1))
    return Rohmodell(punkte, dreiecke, farben, einheit_m, vorne, oben, kanten)


def _huellfarben(punkte, dreiecke) -> np.ndarray:
    """Was vorne liegt und nach vorne zeigt, ist heller."""
    ecken = punkte[dreiecke]
    normalen = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    betrag = np.linalg.norm(normalen, axis=1)
    schraeg = np.abs(normalen[:, 0]) > 0.7 * betrag
    vorne = ecken[..., 0].mean(axis=1) > ecken[..., 0].min() / 3
    return np.where((schraeg & vorne)[:, None], np.uint8(FRONT), np.uint8(KORPUS))


def _obj_draht(pfad: Path) -> Rohmodell | None:
    """OBJ nur aus Linien; None, wenn die Datei Flaechen hat."""
    zeilen = pfad.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    if any(z.startswith("f ") for z in zeilen) or not any(z.startswith("l ") for z in zeilen):
        return None
    try:
        punkte = np.array([[float(w) for w in z.split()[1:4]] for z in zeilen if z[:2] == "v "])
        kanten = []
        for z in zeilen:
            if z.startswith("l "):
                zug = [int(w.split("/")[0]) for w in z.split()[1:]]
                kanten += zip(zug[:-1], zug[1:], strict=True)
    except ValueError as fehler:
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler}") from fehler
    kanten = np.array(kanten, dtype=int).reshape(-1, 2) - 1
    if punkte.ndim != 2 or not np.isfinite(punkte).all():
        raise ValueError(f"{pfad.name} enthält ungültige Koordinaten")
    if not len(kanten) or kanten.min() < 0 or kanten.max() >= len(punkte):
        raise ValueError(f"{pfad.name} nennt Ecken, die es nicht gibt")
    # Manche Programme schreiben Einheit und Richtungen als Kommentar in den Kopf
    kopf = " ".join(z for z in zeilen[:5] if z.startswith("#"))
    z_oben = re.search(r"z zeigt nach oben, vorne ist -y", kopf, re.I)
    einheit_m = 1.0 if re.search(r"einheit: meter", kopf, re.I) else None
    roh = _drahtmodell(punkte, kanten, einheit_m, *(("-y", "+z") if z_oben else ("+z", "+y")))
    if not len(roh.dreiecke):
        raise ValueError(f"{pfad.name} enthält keine Flächen")
    return roh


def _vereinfache(punkte, dreiecke, farben, hoechstens: int):
    """Fasst Punkte in Wuerfeln zusammen, so fein, wie es die Zahl der Dreiecke zulaesst."""
    groesse = float(np.ptp(punkte[dreiecke].reshape(-1, 3), axis=0).max())
    ergebnis = _raste(punkte, dreiecke, farben, max(groesse, 1e-9) * 1e-5)
    if len(ergebnis[1]) <= hoechstens:
        return ergebnis
    fein, grob = 10.0, 2000.0  # Wuerfel je laengste Seite: der feinste, der noch passt
    for _ in range(12):
        mitte = np.sqrt(fein * grob)
        versuch = _raste(punkte, dreiecke, farben, groesse / mitte)
        if len(versuch[1]) <= hoechstens:
            fein, ergebnis = mitte, versuch
        else:
            grob = mitte
    if len(ergebnis[1]) > hoechstens:
        ergebnis = _raste(punkte, dreiecke, farben, groesse / 10)
    return ergebnis


def _raste(punkte, dreiecke, farben, weite: float):
    """Je Wuerfel bleibt die Ecke mit den groessten Flaechen, damit ebene Seiten eben bleiben."""
    ecken = punkte[dreiecke]
    flaeche = np.linalg.norm(np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0]), axis=1)
    gewicht = np.bincount(dreiecke.ravel(), np.repeat(flaeche, 3), minlength=len(punkte))
    wuerfel = np.floor((punkte - ecken.reshape(-1, 3).min(axis=0)) / weite + 0.5).astype(np.int64)
    wuerfel = np.clip(wuerfel, 0, 2**21 - 1)  # unbenutzte Punkte koennen ausserhalb liegen
    _, gruppe = np.unique(wuerfel @ [1, 2**21, 2**42], return_inverse=True)
    gruppe = gruppe.ravel()
    folge = np.lexsort((-gewicht, gruppe))
    erste = folge[np.unique(gruppe[folge], return_index=True)[1]]
    neu = gruppe[dreiecke]
    echt = (neu[:, 0] != neu[:, 1]) & (neu[:, 1] != neu[:, 2]) & (neu[:, 2] != neu[:, 0])
    neu, farben = neu[echt], farben[echt]
    if not len(neu):
        return punkte[:0], neu, farben
    a, b, c = np.sort(neu, axis=1).T
    folge = np.lexsort((np.arange(len(a)), c, b, a))  # gleiche Dreiecke hintereinander
    gleich = np.diff(np.stack([a, b, c])[:, folge], prepend=-1).any(axis=0)
    einmal = folge[gleich]
    einmal.sort()
    neu, farben = neu[einmal], farben[einmal]
    benutzt, neu = np.unique(neu, return_inverse=True)
    return punkte[erste[benutzt]], neu.reshape(-1, 3), farben


def _zerlege(folge: np.ndarray, punkte: np.ndarray) -> np.ndarray:
    """Dreiecke eines Vielecks, das auch einspringende Ecken haben darf."""
    if len(folge) == 3:
        return folge[None]
    from akufora.export_gltf import dreiecke
    from akufora.geometrie import Material, Polygon

    if len(folge) > 4:
        lokal = punkte[folge] - punkte[folge].mean(axis=0)
        laenge = np.abs(lokal).max()
        try:  # auf 1 m gebracht: Die Einheit steht hier noch nicht fest
            vieleck = Polygon(lokal / laenge, Material("", 0.1))
            return folge[dreiecke(vieleck)]
        except (ValueError, FloatingPointError):  # uneben oder ohne Flaeche
            pass
    n = len(folge)
    return np.column_stack([np.full(n - 2, folge[0]), folge[1:-1], folge[2:]])


# Leser: Punkte, Flaechen, Stoff je Flaeche, Farbe je Stoff, Einheit, vorne, oben


def _srgb(linear) -> tuple[int, ...]:
    """glTF nennt Farben linear."""
    f = np.clip(np.asarray(linear[:3], dtype=float), 0, 1)
    f = np.where(f <= 0.0031308, 12.92 * f, 1.055 * f ** (1 / 2.4) - 0.055)
    return tuple(int(w) for w in np.round(255 * f))


def _gltf_farben(stoffe: Sequence[dict]) -> dict[str, tuple[int, ...]]:
    farben = {}
    for stoff in stoffe:
        grund = stoff.get("pbrMetallicRoughness") or {}
        if "baseColorTexture" not in grund or "baseColorFactor" in grund:
            farben[stoff.get("name") or ""] = _srgb(grund.get("baseColorFactor", (1, 1, 1)))
    return farben


def _gltf(pfad: Path):
    punkte, dreiecke, stoffe, _ = import_gltf._lies(pfad, set())
    inhalt, _ = import_gltf._zerlege(pfad.read_bytes())
    farben = _gltf_farben(inhalt.get("materials", []))
    return punkte, dreiecke, stoffe, farben, 1.0, "+z", "+y"


def _obj(pfad: Path):
    punkte, flaechen, stoffe, _ = import_obj._lies(pfad)
    return punkte, flaechen, stoffe, _mtl_farben(pfad), None, "+z", "+y"


def _mtl_farben(pfad: Path) -> dict[str, tuple[int, ...]]:
    """Farben (Kd) aus den Materialdateien, die neben der OBJ-Datei liegen."""
    farben = {}
    zeilen = pfad.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    for name in [z.split(None, 1)[1].strip() for z in zeilen if z.startswith("mtllib ")]:
        datei = pfad.parent / Path(name.replace("\\", "/")).name  # nie ausserhalb des Ordners
        if not datei.is_file():
            continue
        stoff = ""
        for zeile in datei.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            befehl, _, rest = zeile.strip().partition(" ")
            if befehl == "newmtl":
                stoff = rest.strip()
            elif befehl == "Kd":
                try:
                    werte = [min(max(float(w), 0.0), 1.0) for w in rest.split()[:3]]
                except ValueError:
                    continue
                if len(werte) == 3:
                    farben[stoff] = tuple(round(255 * w) for w in werte)
    return farben


def _dxf(pfad: Path):
    from ezdxf import colors

    zeichnung = import_dxf._lies(pfad)
    einheit_m = import_dxf._einheit_m(zeichnung)
    punkte, flaechen, layer, volumen, anzahl = [], [], [], False, 0
    for objekt, name in import_dxf._objekte(zeichnung, ()):
        volumen |= objekt.dxftype() in import_dxf._VOLUMEN
        for ecken, seiten in import_dxf._netze(objekt, import_dxf._BOGEN_M / (einheit_m or 0.001)):
            punkte.append(ecken)
            flaechen += [[i + anzahl for i in f] for f in seiten]
            layer += [name] * len(seiten)
            anzahl += len(ecken)
    if not flaechen:
        if volumen:
            raise ValueError(
                f"{pfad.name} enthält nur Volumenkörper. Im CAD-Programm vorher in Netze umwandeln"
            )
        raise ValueError(f"{pfad.name} enthält keine Flächen")
    farben = {
        eintrag.dxf.name: tuple(eintrag.rgb or colors.aci2rgb(abs(eintrag.color)))
        for eintrag in zeichnung.layers
        if eintrag.rgb or 1 <= abs(eintrag.color) <= 255
    }
    orte = np.concatenate(punkte)
    if not np.isfinite(orte).all():
        raise ValueError(f"{pfad.name} enthält ungültige Koordinaten")
    return orte, flaechen, layer, farben, einheit_m, "-y", "+z"


def _skp(pfad: Path):
    punkte, dreiecke, stoffe, _ = import_skp._lies(pfad)
    farben = _gltf_farben(import_skp._oeffne(pfad).gltf_materials)
    return punkte, dreiecke, [vorn for vorn, _ in stoffe], farben, 1.0, "-y", "+z"
