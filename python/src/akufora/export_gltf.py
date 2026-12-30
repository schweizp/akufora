# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Modell mit Karten als glTF-Datei (Pflichtenheft, "Report, Bild- und 3D-Export").

Schreibt glTF 2.0 als eine Datei (.glb): je Material ein Teil des Raums, je Karte eine Flaeche mit
Farbtextur, Lautsprecher und Hoerplaetze als benannte Objekte und eine Tafel mit der Legende.
Raumflaechen sind nur von innen sichtbar wie in der 3D-Ansicht. Braucht matplotlib, Extra "karte".
"""

import io
import json
import struct
import textwrap
from collections.abc import Mapping, Sequence
from importlib import metadata
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from akufora.abstrahlung import ballonkoerper
from akufora.ansicht import (
    BALLONFARBE,
    BOXFARBEN,
    _faerbe,
    _kanten,
    ballon_m,
    boxmasse_m,
    wegfarbe,
    zielpunkt_m,
)
from akufora.benutzerdatenbank import _ersetze
from akufora.direktschall import Quelle
from akufora.gehaeuse import Modell
from akufora.geometrie import Material, Polygon, Raum
from akufora.karte import _NEBENTEXT, _TEXT, Einfaerbung
from akufora.publikum import Publikumsflaeche
from akufora.schnitt import Schnittraster
from akufora.symbol import Symbol, vorderkante_m
from akufora.wege import Weg, beschrifte_wege

#: Raumkoordinaten (z oben) nach glTF (y oben), als Matrix fuer Zeilenvektoren von rechts
_NACH_GLTF = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])
ABSTAND_KARTE_M = 0.03  # Karte ueber dem Boden, sonst flackern beide Flaechen durcheinander
BILDPUNKTE_JE_ZELLE = 8  # haelt die Zellen scharf, auch wenn ein Programm die Textur glaettet
_WUERFEL = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) / 2
_LINIEN, _DREIECKE = 1, 4
_BOXSTOFFE = {
    "gehaeuse": "Lautsprecher",
    "front": "Lautsprecher Front",
    "gitter": "Lautsprecher Gitter",
    "akzent": "Lautsprecher Vorderseite",
}


def speichere_gltf(
    raum: Raum,
    pfad: str | Path,
    titel: str,
    flaechen: Sequence[tuple[Publikumsflaeche | Schnittraster, object]] = (),
    quellen: Mapping[str, Quelle] | None = None,
    plaetze_m: Mapping[str, Sequence[float]] | None = None,
    ohne: Sequence[str] = (),
    ziellinien: bool = False,
    unterzeile: str = "",
    namen: Sequence[str] | None = None,
    wege: Sequence[Weg] = (),
    ballon_hz: float | None = None,
    symbole: Mapping[str, Symbol] | None = None,
    **farben,
):
    """Schreibt Raum, Karten, Lautsprecher und Hoerplaetze als .glb, Laengen in m.

    Parameter wie bei `ansicht.zeichne_ansicht`. namen: Namen der flaechen in der Datei.
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() != ".glb":
        raise ValueError("Der 3D-Export schreibt nur .glb (glTF in einer Datei)")
    bekannt = {n for f in raum.flaechen for n in (f.name, f.material.name)}
    if fehlt := [n for n in ohne if n not in bekannt]:
        raise ValueError(f"Weder Fläche noch Material im Raum: {', '.join(fehlt)}")
    sichtbare = [f for f in raum.flaechen if not {f.name, f.material.name} & set(ohne)]
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    unten, oben = ecken.min(axis=0), ecken.max(axis=0)
    groesse_m = float((oben - unten).max())
    skala, zellfarben = _faerbe(flaechen, farben)
    namen = namen or [f"Fläche {i + 1}" for i in range(len(flaechen))]

    datei = _Datei()
    _schreibe_raum(datei, sichtbare)
    for name, (flaeche, _), farbe in zip(namen, flaechen, zellfarben, strict=True):
        if farbe is None:
            if isinstance(flaeche, Publikumsflaeche):
                rand = np.stack([flaeche.ecken_m, np.roll(flaeche.ecken_m, -1, axis=0)], axis=1)
                rand = rand.reshape(-1, 3) + [0, 0, ABSTAND_KARTE_M]
                datei.objekt(name, [datei.teil(rand, datei.stoff("Umriss", _TEXT), _LINIEN)])
        else:
            _schreibe_karte(datei, name, flaeche, farbe)
    _schreibe_quellen(datei, quellen or {}, raum, groesse_m, ziellinien, symbole or {})
    _schreibe_plaetze(datei, plaetze_m or {}, groesse_m)
    _schreibe_wege(datei, wege, groesse_m)
    if ballon_hz is not None:
        _schreibe_ballons(datei, quellen or {}, ballon_hz, groesse_m)
    angaben = {"titel": titel, "unterzeile": unterzeile}
    if skala is not None:
        angaben |= {"einheit": skala.einheit, "grenzen": [float(g) for g in skala.grenzen]}
        _schreibe_legende(datei, skala, titel, unterzeile, unten, oben, groesse_m)
    inhalt = datei.als_glb(titel, angaben)
    _ersetze(pfad, lambda ziel: Path(ziel).write_bytes(inhalt))


def dreiecke(polygon: Polygon) -> np.ndarray:
    """Zerlegt ein ebenes Polygon in Dreiecke, Eckennummern (D, 3) im selben Umlaufsinn.

    Schneidet der Reihe nach Ohren ab: Ecken, in deren Dreieck keine andere Ecke liegt. Naehte zu
    Loechern (doppelt durchlaufene Kanten) sind erlaubt.
    """
    x = (polygon.ecken_m - polygon.ecken_m[0]) @ polygon._achsen
    toleranz = 1e-9 * max(polygon.flaeche_m2, 1e-6)
    rest = list(range(len(x)))
    ergebnis = []

    def kreuz(a, b, c):
        return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (
            c[..., 0] - a[..., 0]
        )

    def tiefe(a, b, c, p):  # positiv im Dreieck
        return np.minimum.reduce([kreuz(a, b, p), kreuz(b, c, p), kreuz(c, a, p)])

    while len(rest) > 2:
        p = x[rest]
        vor, nach = np.roll(p, 1, axis=0), np.roll(p, -1, axis=0)
        winkel = kreuz(vor, p, nach)
        # Gestreckte Ecken tragen keine Flaeche bei
        flach = np.flatnonzero(np.abs(winkel) <= toleranz)
        wahl = int(flach[0]) if len(flach) else -1
        if wahl < 0:
            for i in np.flatnonzero(winkel > 0):
                a, b, c = vor[i], p[i], nach[i]
                # Ecken auf dem Rand des Dreiecks stoeren nur, wenn von dort eine Kante in das
                # Dreieck hineinlaeuft; an Naehten liegen mehrere Ecken am selben Ort
                kanten = [0.99 * p + 0.01 * q for q in (vor, nach)]
                if not np.any(tiefe(a, b, c, np.concatenate([p, *kanten])) > toleranz):
                    wahl = int(i)
                    break
            if wahl < 0:  # sich selbst beruehrender Umriss: irgendwie weiter statt haengenbleiben
                wahl = int(np.argmax(winkel))
            ergebnis.append([rest[wahl - 1], rest[wahl], rest[(wahl + 1) % len(rest)]])
        del rest[wahl]
    return np.array(ergebnis, dtype=int).reshape(-1, 3)


class _Datei:
    """Sammelt Knoten, Netze, Stoffe und Binaerdaten einer glTF-Datei."""

    def __init__(self):
        self.daten = bytearray()
        self.json = {
            k: []
            for k in ("nodes", "meshes", "materials", "accessors", "bufferViews", "images",
                      "textures")
        }  # fmt: skip
        self._stoffe: dict[tuple, int] = {}

    def _anhaengen(self, liste: str, eintrag: dict) -> int:
        self.json[liste].append(eintrag)
        return len(self.json[liste]) - 1

    def _ablage(self, inhalt: bytes, **angaben) -> int:
        self.daten += b"\0" * (-len(self.daten) % 4)
        eintrag = {"buffer": 0, "byteOffset": len(self.daten), "byteLength": len(inhalt)}
        self.daten += inhalt
        return self._anhaengen("bufferViews", {**eintrag, **angaben})

    def _feld(self, werte, art: str) -> int:
        """Accessor zu 32-Bit-Zahlen; ganze Zahlen gelten als Eckennummern."""
        nummern = art == "SCALAR"
        werte = np.asarray(werte, dtype="<u4" if nummern else "<f4")
        eintrag = {
            "bufferView": self._ablage(werte.tobytes(), target=34963 if nummern else 34962),
            "componentType": 5125 if nummern else 5126,
            "count": len(werte),
            "type": art,
        }
        if art == "VEC3":
            eintrag |= {"min": werte.min(axis=0).tolist(), "max": werte.max(axis=0).tolist()}
        return self._anhaengen("accessors", eintrag)

    def stoff(self, name: str, farbe, beidseitig=False, leuchtend=True, textur=None) -> int:
        """Material; leuchtend: Farbe unabhaengig vom Licht. farbe: wie in matplotlib (sRGB)."""
        from matplotlib.colors import to_rgb

        srgb = np.array(to_rgb(farbe))
        # glTF erwartet Farbfaktoren linear, Texturen dagegen in sRGB
        linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
        schluessel = (name, *linear.tolist(), beidseitig, leuchtend, textur)
        if schluessel not in self._stoffe:
            grund = {
                "baseColorFactor": [*linear.tolist(), 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            }
            eintrag = {"name": name, "pbrMetallicRoughness": grund, "doubleSided": beidseitig}
            if textur is not None:
                grund["baseColorTexture"] = {"index": textur}
                eintrag |= {"alphaMode": "MASK", "alphaCutoff": 0.5}
            if leuchtend:
                eintrag["extensions"] = {"KHR_materials_unlit": {}}
            self._stoffe[schluessel] = self._anhaengen("materials", eintrag)
        return self._stoffe[schluessel]

    def textur(self, bild: np.ndarray, glatt: bool = False) -> int:
        """Bild (H, B, 4) mit 8 Bit, Zeile 0 oben; glatt: beim Verkleinern mitteln."""
        from PIL import Image

        puffer = io.BytesIO()
        Image.fromarray(bild).save(puffer, "PNG", optimize=True)
        ablage = self._ablage(puffer.getvalue())
        nummer = self._anhaengen("images", {"bufferView": ablage, "mimeType": "image/png"})
        return self._anhaengen("textures", {"source": nummer, "sampler": int(glatt)})

    def teil(self, ecken_m, stoff: int, art=_DREIECKE, normalen=None, uv=None) -> dict:
        """Netzteil aus Punkten in Raumkoordinaten; je drei bzw. zwei bilden Dreieck oder Linie."""
        werte = {"POSITION": self._feld(np.asarray(ecken_m) @ _NACH_GLTF, "VEC3")}
        if normalen is not None:
            werte["NORMAL"] = self._feld(np.asarray(normalen) @ _NACH_GLTF, "VEC3")
        if uv is not None:
            werte["TEXCOORD_0"] = self._feld(uv, "VEC2")
        return {"attributes": werte, "material": stoff, "mode": art}

    def netz(self, name: str, teile: list[dict]) -> int:
        return self._anhaengen("meshes", {"name": name, "primitives": teile})

    def objekt(self, name: str, teile: list[dict] | int, ort_m=None, drehung=None):
        """Benanntes Objekt; teile: neue Netzteile oder die Nummer eines vorhandenen Netzes."""
        netz = teile if isinstance(teile, int) else self.netz(name, teile)
        eintrag = {"name": name, "mesh": netz}
        if ort_m is not None:
            eintrag["translation"] = (np.asarray(ort_m, dtype=float) @ _NACH_GLTF).tolist()
        if drehung is not None:
            gedreht = _NACH_GLTF.T @ drehung @ _NACH_GLTF
            eintrag["rotation"] = Rotation.from_matrix(gedreht).as_quat().tolist()
        self._anhaengen("nodes", eintrag)

    def als_glb(self, titel: str, angaben: dict) -> bytes:
        try:
            version = metadata.version("akufora")
        except metadata.PackageNotFoundError:
            version = ""
        self.daten += b"\0" * (-len(self.daten) % 4)
        inhalt = {
            "asset": {"version": "2.0", "generator": f"Akufora {version}".strip()},
            "scene": 0,
            "scenes": [
                {"name": titel, "nodes": list(range(len(self.json["nodes"]))), "extras": angaben}
            ],
            "buffers": [{"byteLength": len(self.daten)}],
            **{k: w for k, w in self.json.items() if w},
        }
        if self.json["textures"]:  # naechster Bildpunkt oder geglaettet, am Rand nicht wiederholen
            inhalt["samplers"] = [
                {"magFilter": gross, "minFilter": klein, "wrapS": 33071, "wrapT": 33071}
                for gross, klein in ((9728, 9728), (9729, 9987))
            ]
        if any("extensions" in m for m in self.json["materials"]):
            inhalt["extensionsUsed"] = ["KHR_materials_unlit"]
        text = json.dumps(inhalt, ensure_ascii=False, allow_nan=False).encode()
        text += b" " * (-len(text) % 4)
        laenge = 12 + 8 + len(text) + 8 + len(self.daten)
        return b"".join(
            [
                struct.pack("<4sII", b"glTF", 2, laenge),
                struct.pack("<I4s", len(text), b"JSON"), text,
                struct.pack("<I4s", len(self.daten), b"BIN\0"), bytes(self.daten),
            ]
        )  # fmt: skip


def _schreibe_raum(datei: _Datei, flaechen: Sequence[Polygon]):
    """Je Material ein Objekt, damit sich Materialien einzeln ausblenden lassen."""
    gruppen: dict[str, list[Polygon]] = {}
    for f in flaechen:
        gruppen.setdefault(f.material.name, []).append(f)
    for name, gruppe in gruppen.items():
        netze = [f.ecken_m[dreiecke(f)].reshape(-1, 3) for f in gruppe]
        normalen = [np.tile(f.normale, (len(n), 1)) for f, n in zip(gruppe, netze, strict=True)]
        stoff = datei.stoff(name, "#e0e0e0", leuchtend=False)
        datei.objekt(
            name or "Raum",
            [datei.teil(np.concatenate(netze), stoff, normalen=np.concatenate(normalen))],
        )
    kanten = _kanten(flaechen, [True] * len(flaechen))[0]
    if len(kanten):
        stoff = datei.stoff("Raumkanten", _NEBENTEXT)
        datei.objekt("Raumkanten", [datei.teil(kanten.reshape(-1, 3), stoff, _LINIEN)])


def _schreibe_karte(datei: _Datei, name: str, flaeche, farben: np.ndarray):
    """Flaeche mit einer Textur, in der jede Rasterzelle ein Quadrat ist."""
    zellen = flaeche.zellen_m
    seiten = np.stack([zellen[0, 1] - zellen[0, 0], zellen[0, 3] - zellen[0, 0]])
    nach_zelle = seiten.T / np.sum(seiten**2, axis=1)  # Raumpunkt -> Lage in Zellen
    lage = (zellen.mean(axis=1) - zellen[0, 0]) @ nach_zelle
    ursprung = lage.min(axis=0) - 0.5
    spalte, zeile = np.floor(lage - ursprung).astype(int).T
    anzahl = np.array([spalte.max() + 1, zeile.max() + 1])
    bild = np.zeros((anzahl[1], anzahl[0], 4), dtype=np.uint8)
    bild[zeile, spalte, :3] = np.round(farben * 255)
    bild[zeile, spalte, 3] = 255
    bild = bild.repeat(BILDPUNKTE_JE_ZELLE, axis=0).repeat(BILDPUNKTE_JE_ZELLE, axis=1)

    if isinstance(flaeche, Publikumsflaeche):
        boden = Polygon(flaeche.ecken_m, Material("Publikum", 0.0))
        ecken = boden.ecken_m[dreiecke(boden)].reshape(-1, 3)
        hoehe = boden.normale * np.sign(boden.normale[2]) * ABSTAND_KARTE_M
    else:  # Rechteck um den Schnitt, ausserhalb des Raums durchsichtig
        umlauf = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)])
        ecken = zellen[0, 0] + (ursprung + umlauf * anzahl) @ seiten
        hoehe = np.zeros(3)
    uv = ((ecken - zellen[0, 0]) @ nach_zelle - ursprung) / anzahl
    stoff = datei.stoff(f"Karte {name}", "white", beidseitig=True, textur=datei.textur(bild))
    datei.objekt(name, [datei.teil(ecken + hoehe, stoff, uv=uv)])


def _quader(ecken: np.ndarray, seiten: Sequence[tuple[int, int]]) -> tuple[np.ndarray, np.ndarray]:
    """Dreiecke und Normalen (Achse, Vorzeichen) einzelner Seiten; ecken wie _WUERFEL."""
    punkte, normalen = [], []
    for achse, vorzeichen in seiten:
        a, b, c, d = ecken[_WUERFEL[:, achse] * vorzeichen > 0][[0, 1, 3, 2]]
        normale = np.eye(3)[achse] * vorzeichen
        if np.cross(b - a, c - a) @ normale < 0:
            b, d = d, b
        punkte += [a, b, c, a, c, d]
        normalen += [normale] * 6
    return np.array(punkte), np.array(normalen)


def _schreibe_quellen(
    datei: _Datei, quellen, raum: Raum, groesse_m: float, ziellinien: bool, symbole
):
    ueblich, netze = boxmasse_m(groesse_m), {}
    for name, quelle in quellen.items():
        symbol = symbole.get(name, Symbol(name))
        art = symbol.gehaeuse or tuple(symbol.masse_m(ueblich))
        if art not in netze:
            netze[art] = _boxnetz(datei, symbol, ueblich, groesse_m)
        datei.objekt(name, netze[art], quelle.position_m, quelle.drehmatrix())
        if ziellinien and (ziel := zielpunkt_m(quelle, raum)) is not None:
            linie = np.array([quelle.position_m, ziel], dtype=float)
            stoff = datei.stoff("Ziellinie", _TEXT)
            datei.objekt(f"Ziellinie {name}", [datei.teil(linie, stoff, _LINIEN)])


def _boxnetz(datei: _Datei, symbol: Symbol, ueblich, groesse_m: float):
    """Box, 3D-Modell oder Symbol mit Pfeil in Abstrahlrichtung."""
    seiten, masse = symbol.seiten(ueblich), symbol.masse_m(ueblich)
    vorne = vorderkante_m(seiten)
    modell = symbol.gehaeuse.modell if symbol.gehaeuse is not None else None
    teile = (
        [
            datei.teil(
                np.concatenate([s.dreiecke() for s in seiten if s.rolle == rolle]),
                datei.stoff(name, BOXFARBEN[rolle], leuchtend=False),
                normalen=np.concatenate(
                    [np.tile(s.normale, (len(s.dreiecke()), 1)) for s in seiten if s.rolle == rolle]
                ),
            )
            for rolle, name in _BOXSTOFFE.items()
            if any(s.rolle == rolle for s in seiten)
        ]
        if modell is None
        else _modellteile(datei, modell, symbol.gehaeuse.bezug_m)
    )
    # Pfeil nach vorne: Schaft und vierseitige Spitze
    laenge, dick = 0.07 * groesse_m, 0.05 * masse[2]
    schaft = _quader(
        _WUERFEL * [laenge, dick, dick] + [vorne + laenge / 2, 0, 0],
        [(1, -1), (1, 1), (2, -1), (2, 1)],
    )
    grund = np.array(
        [(vorne + laenge, y * dick, z * dick) for y, z in ((-2, -2), (2, -2), (2, 2), (-2, 2))]
    )
    ende = np.array([vorne + laenge + 6 * dick, 0, 0])
    punkte, normalen = [], []
    for i in range(4):
        a, b = grund[i], grund[(i + 1) % 4]
        for drei in ((a, b, ende), (grund[0], b, a)):
            normale = np.cross(drei[1] - drei[0], drei[2] - drei[0])
            betrag = np.linalg.norm(normale)
            if betrag > 1e-12:
                punkte += drei
                normalen += [normale / betrag] * 3
    schwarz = datei.stoff("Abstrahlrichtung", _TEXT, leuchtend=False)
    return datei.netz(
        "Lautsprecher",
        [
            *teile,
            datei.teil(schaft[0], schwarz, normalen=schaft[1]),
            datei.teil(np.array(punkte), schwarz, normalen=np.array(normalen)),
        ],
    )


def _modellteile(datei: _Datei, modell: Modell, bezug_m) -> list[dict]:
    """Ein Netzteil je Farbe."""
    ecken = modell.punkte_m[modell.dreiecke].astype(float) - np.asarray(bezug_m)
    normalen = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    betrag = np.linalg.norm(normalen, axis=1, keepdims=True)
    normalen = np.where(betrag > 0, normalen / np.where(betrag > 0, betrag, 1), [1.0, 0, 0])
    farben, gruppe = np.unique(modell.farben, axis=0, return_inverse=True)
    teile = []
    for nr, farbe in enumerate(farben):
        wahl = gruppe.ravel() == nr
        stoff = datei.stoff("Lautsprecher", tuple(farbe / 255), beidseitig=True, leuchtend=False)
        teile.append(
            datei.teil(
                ecken[wahl].reshape(-1, 3), stoff, normalen=np.repeat(normalen[wahl], 3, axis=0)
            )
        )
    if len(modell.kanten):
        linien = modell.punkte_m[modell.kanten].reshape(-1, 3).astype(float) - np.asarray(bezug_m)
        teile.append(datei.teil(linien, datei.stoff("Lautsprecher Kanten", "#14181c"), _LINIEN))
    return teile


def _schreibe_ballons(datei: _Datei, quellen, ballon_hz: float, groesse_m: float):
    """Abstrahlung am Ort jedes Lautsprechers; gleiche Typen teilen sich ein Netz."""
    netze = {}
    stoff = datei.stoff("Ballon", BALLONFARBE, leuchtend=False)
    for name, quelle in quellen.items():
        muster = quelle.richtcharakteristik
        if muster not in netze:
            k = ballonkoerper(quelle, ballon_hz, schritt_grad=5)
            ecken = ballon_m(groesse_m) * k.vierecke[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
            teil = datei.teil(ecken, stoff, normalen=np.repeat(k.normalen, 6, axis=0))
            netze[muster] = datei.netz("Ballon", [teil])
        datei.objekt(f"Ballon {name}", netze[muster], quelle.position_m, quelle.drehmatrix())


def _schreibe_plaetze(datei: _Datei, plaetze_m, groesse_m: float):
    """Hoerplaetze als kleine Doppelpyramiden."""
    if not plaetze_m:
        return
    spitzen = np.concatenate([np.eye(3), -np.eye(3)]) * max(0.12, 0.006 * groesse_m)
    punkte, normalen = [], []
    for x in (0, 3):
        for y in (1, 4):
            for z in (2, 5):
                drei = spitzen[[x, y, z]]
                normale = np.cross(drei[1] - drei[0], drei[2] - drei[0])
                if normale @ drei[0] < 0:
                    drei, normale = drei[::-1], -normale
                punkte += list(drei)
                normalen += [normale / np.linalg.norm(normale)] * 3
    stoff = datei.stoff("Hörplatz", "#f47230", leuchtend=False)
    netz = datei.netz("Hörplatz", [datei.teil(punkte, stoff, normalen=normalen)])
    for name, ort in plaetze_m.items():
        datei.objekt(name, netz, ort)


def _schreibe_wege(datei: _Datei, wege: Sequence[Weg], groesse_m: float):
    """Je Nummer ein Objekt aus duennen Staeben, Name mit Flaechen, Zeit und Pegel."""
    dick = max(0.02, 0.0015 * groesse_m)
    for nr, text in beschrifte_wege(wege, direktschall=True).items():
        gruppe = [w for w in wege if w.nummer == nr]
        ecken = []
        for w in gruppe:
            for a, b in zip(w.punkte_m, w.punkte_m[1:], strict=False):
                laengs = b - a
                if np.linalg.norm(laengs) < 1e-6:
                    continue
                quer = np.cross(laengs, np.eye(3)[np.argmin(np.abs(laengs))])
                quer *= dick / 2 / np.linalg.norm(quer)
                hoch = np.cross(laengs, quer) / np.linalg.norm(laengs)
                rand = [quer, hoch, -quer, -hoch]
                for r, s in zip(rand, rand[1:] + rand[:1], strict=True):
                    ecken += [a + r, a + s, b + s, a + r, b + s, b + r]
        ordnung = gruppe[0].ordnung
        art = ("Direktschall", "1. Ordnung", "2. Ordnung", "ab 3. Ordnung")[min(ordnung, 3)]
        stoff = datei.stoff(art, wegfarbe(ordnung), beidseitig=True)
        datei.objekt(f"Weg {nr}: " + text.replace("\n", ", "), [datei.teil(np.array(ecken), stoff)])


def karte_als_glb(
    titel: str, flaechen: Sequence[tuple], namen: Sequence[str], unterzeile: str, **farben
) -> tuple[bytes, bytes]:
    """Nur die Karten ohne Raum als .glb und ihre Legende als PNG, fuer `webansicht`.

    Flaechen ohne Werte bleiben weg. Orte wie bei `speichere_gltf`, beide Dateien passen zusammen.
    """
    from PIL import Image

    skala, zellfarben = _faerbe(flaechen, farben)
    datei = _Datei()
    for name, (flaeche, _), farbe in zip(namen, flaechen, zellfarben, strict=True):
        if farbe is not None:
            _schreibe_karte(datei, name, flaeche, farbe)
    puffer = io.BytesIO()
    Image.fromarray(_legendenbild(skala, titel, unterzeile)).convert("RGB").save(puffer, "PNG")
    return datei.als_glb(titel, {}), puffer.getvalue()


def _schreibe_legende(
    datei: _Datei, skala: Einfaerbung, titel: str, unterzeile: str, unten, oben, groesse_m: float
):
    """Tafel neben dem Raum, von beiden Seiten lesbar: Betrachter haben keine eigene Legende."""
    bild = _legendenbild(skala, titel, unterzeile)
    hoehe = 0.4 * groesse_m
    breite = hoehe * bild.shape[1] / bild.shape[0]
    links = np.array([oben[0] + 0.05 * groesse_m, unten[1], unten[2]])
    umlauf = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)], dtype=float)
    ecken = links + umlauf @ np.array([[breite, 0, 0], [0, 0, hoehe]])
    uv = np.column_stack([umlauf[:, 0], 1 - umlauf[:, 1]])
    # Rueckseite: umgekehrter Umlauf und gespiegelte Textur
    ecken = np.concatenate([ecken, ecken[::-1]])
    uv = np.concatenate([uv, uv[::-1] * [-1, 1] + [1, 0]])
    stoff = datei.stoff("Legende", "white", textur=datei.textur(bild, glatt=True))
    datei.objekt("Legende", [datei.teil(ecken, stoff, uv=uv)])


def _legendenbild(skala: Einfaerbung, titel: str, unterzeile: str) -> np.ndarray:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    zeilen = textwrap.wrap(titel, 24), textwrap.wrap(unterzeile, 32)
    kopf = 0.25 * len(zeilen[0]) + 0.19 * len(zeilen[1]) + 0.55
    hoehe = kopf + 3.6
    bild = Figure(figsize=(3, hoehe), dpi=200, facecolor="white")
    leinwand = FigureCanvasAgg(bild)
    bild.text(0.07, 1 - 0.12 / hoehe, "\n".join(zeilen[0]), va="top", color=_TEXT, fontsize=12,
              fontweight="bold")  # fmt: skip
    bild.text(0.07, 1 - (0.2 + 0.25 * len(zeilen[0])) / hoehe, "\n".join(zeilen[1]), va="top",
              color=_NEBENTEXT, fontsize=9)  # fmt: skip
    achse = bild.add_axes([0.05, 0.95 / hoehe, 0.05, 2.6 / hoehe])
    achse.set_axis_off()
    skala.zeichne_legende(achse, 2.0, -0.1, spalten=1)
    leinwand.draw()
    return np.asarray(leinwand.buffer_rgba()).copy()
