# SPDX-License-Identifier: GPL-3.0-or-later
"""Import von Raummodellen im Format glTF 2.0 (.glb, .gltf), Pflichtenheft F01.

glTF misst in Metern mit y nach oben. Gelesen werden die Dreiecke aller Objekte der Szene, danach
laeuft dieselbe Aufbereitung wie bei OBJ, siehe `import_obj`. Linien, Texturen, Animationen und
Verformungen werden ignoriert.
"""

import base64
import json
import struct
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import unquote

import numpy as np
from scipy.spatial.transform import Rotation

from raumakustik.geometrie import Material, Raum
from raumakustik.import_obj import baue_raum, vereine_seiten, y_nach_z

_ZAHLEN = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_BREITE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
# Erweiterungen, ohne die sich die Geometrie nicht richtig lesen laesst
_UNLESBAR = {
    "KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_meshopt_compression",
    "EXT_mesh_gpu_instancing",
}  # fmt: skip


def lade_gltf(
    pfad: str | Path,
    materialien: Mapping[str, Material],
    ohne: Sequence[str] = (),
    einheit_m: float = 1.0,
) -> Raum:
    """Raum aus einer glTF-Datei; danach `Raum.pruefe` aufrufen.

    materialien: Zuordnung vom Materialnamen der Datei, "" fuer Flaechen ohne Material.
    ohne: Namen von Objekten (samt ihren Unterobjekten) oder Materialien, die wegbleiben.
    einheit_m: nur fuer Dateien, die sich nicht an Meter halten, z. B. 0.001 bei Millimetern.
    """
    punkte, dreiecke, stoffe, namen = _lies(Path(pfad), set(ohne))
    punkte = y_nach_z(punkte) * einheit_m
    return baue_raum(punkte, *vereine_seiten(punkte, dreiecke, stoffe, namen), materialien)


def _lies(pfad: Path, ohne: set[str]):
    """Punkte (y nach oben), Dreiecke als Punktnummern, Material und Objektname je Dreieck."""
    roh = pfad.read_bytes()
    try:
        inhalt, binaer = _zerlege(roh)
        if not str(inhalt["asset"]["version"]).startswith("2"):
            raise ValueError("nur glTF 2.0 wird gelesen")
        gebraucht = _UNLESBAR & {
            *inhalt.get("extensionsRequired", []),
            *(e for n in inhalt.get("nodes", []) for e in n.get("extensions", {})),
        }
        if gebraucht:
            raise ValueError(f"bitte ohne {', '.join(sorted(gebraucht))} exportieren")
        ergebnis = _Leser(pfad, inhalt, binaer, ohne).lies()
    except (KeyError, IndexError, TypeError, AttributeError, RecursionError, struct.error) as f:
        raise ValueError(f"{pfad.name} ist nicht lesbar: {f!r}") from f
    except ValueError as f:  # auch JSON-, Unicode- und Base64-Fehler
        raise ValueError(f"{pfad.name} ist nicht lesbar: {f}") from f
    if fehlt := ohne - ergebnis[4]:
        raise ValueError(f"Weder Objekt noch Material der Datei: {', '.join(sorted(fehlt))}")
    if not ergebnis[1]:
        raise ValueError(f"{pfad.name} enthaelt keine Flaechen")
    if not np.all(np.isfinite(ergebnis[0])):
        raise ValueError(f"{pfad.name} enthaelt ungueltige Koordinaten")
    return ergebnis[:4]


def _zerlege(roh: bytes) -> tuple[dict, bytes]:
    """JSON-Teil und angehaengte Binaerdaten."""
    if roh[:4] != b"glTF":
        return json.loads(roh.decode("utf-8-sig")), b""
    version, _ = struct.unpack_from("<II", roh, 4)
    if version != 2:
        raise ValueError("nur glTF 2.0 wird gelesen")
    teile, ort = {}, 12
    while ort + 8 <= len(roh):
        laenge, art = struct.unpack_from("<I4s", roh, ort)
        teile.setdefault(art, roh[ort + 8 : ort + 8 + laenge])
        ort += 8 + laenge
    return json.loads(teile[b"JSON"]), teile.get(b"BIN\0", b"")


class _Leser:
    def __init__(self, pfad: Path, inhalt: dict, binaer: bytes, ohne: set[str]):
        self._pfad, self._inhalt, self._binaer, self._ohne = pfad, inhalt, binaer, ohne
        self._puffer: dict[int, bytes] = {}
        self._bekannt: set[str] = set()
        self._punkte: list[np.ndarray] = []
        self._dreiecke: list[list[int]] = []
        self._stoffe: list[str] = []
        self._namen: list[str] = []
        self._anzahl = 0

    def lies(self):
        knoten = self._inhalt.get("nodes", [])
        if szenen := self._inhalt.get("scenes"):
            wurzeln = szenen[self._inhalt.get("scene", 0)].get("nodes", [])
        else:
            wurzeln = set(range(len(knoten))) - {k for n in knoten for k in n.get("children", [])}
        for nr in sorted(wurzeln):
            self._knoten(nr, np.eye(4))
        punkte = np.concatenate(self._punkte) if self._punkte else np.empty((0, 3))
        return punkte, self._dreiecke, self._stoffe, self._namen, self._bekannt

    def _knoten(self, nr: int, eltern: np.ndarray):
        k = self._inhalt["nodes"][nr]
        name = k.get("name", "")
        self._bekannt.add(name)
        if name in self._ohne and name:
            # Auch die Namen darunter sind bekannt
            for kind in k.get("children", []):
                self._bekannt.add(self._inhalt["nodes"][kind].get("name", ""))
            return
        if "matrix" in k:
            lage = np.array(k["matrix"], dtype=float).reshape(4, 4).T
        else:
            lage = np.eye(4)
            dreh = Rotation.from_quat(k.get("rotation", [0, 0, 0, 1])).as_matrix()
            lage[:3, :3] = dreh * np.array(k.get("scale", [1, 1, 1]), dtype=float)
            lage[:3, 3] = k.get("translation", [0, 0, 0])
        lage = eltern @ lage
        if "mesh" in k:
            netz = self._inhalt["meshes"][k["mesh"]]
            for teil in netz["primitives"]:
                self._teil(teil, name or netz.get("name", ""), lage)
        for kind in k.get("children", []):
            self._knoten(kind, lage)

    def _teil(self, teil: dict, name: str, lage: np.ndarray):
        art = teil.get("mode", 4)
        stoff = ""
        if "material" in teil:
            stoff = self._inhalt["materials"][teil["material"]].get("name", "")
            self._bekannt.add(stoff)
        if art not in (4, 5, 6) or (stoff and stoff in self._ohne):
            return
        punkte = self._feld(teil["attributes"]["POSITION"]).astype(float)
        if punkte.shape[1] != 3:
            raise ValueError("Punkte ohne drei Koordinaten")
        if "indices" in teil:
            folge = self._feld(teil["indices"])[:, 0].astype(int)
        else:
            folge = np.arange(len(punkte))
        if len(folge) and folge.max() >= len(punkte):
            raise ValueError("Eckennummer ausserhalb der Punkte")
        if art == 4:
            dreiecke = folge[: len(folge) // 3 * 3].reshape(-1, 3)
        elif art == 5:  # Streifen: jedes zweite Dreieck laeuft andersherum
            dreiecke = np.column_stack([folge[:-2], folge[1:-1], folge[2:]])
            dreiecke[1::2] = dreiecke[1::2, ::-1]
        else:
            dreiecke = np.column_stack([np.full(len(folge) - 2, folge[0]), folge[1:-1], folge[2:]])
        self._punkte.append(punkte @ lage[:3, :3].T + lage[:3, 3])
        self._dreiecke += (dreiecke + self._anzahl).tolist()
        self._stoffe += [stoff] * len(dreiecke)
        self._namen += [name] * len(dreiecke)
        self._anzahl += len(punkte)

    def _feld(self, nr: int) -> np.ndarray:
        """Werte eines Accessors, Form (Anzahl, Breite)."""
        a = self._inhalt["accessors"][nr]
        zahl, breite = np.dtype(_ZAHLEN[a["componentType"]]), _BREITE[a["type"]]
        werte = np.zeros((a["count"], breite), dtype=zahl)
        if "bufferView" in a:
            werte = self._lies_ablage(a, a["count"], zahl, breite)
        if duenn := a.get("sparse"):
            i, w = duenn["indices"], duenn["values"]
            nummer = np.dtype(_ZAHLEN[i["componentType"]])
            stellen = self._lies_ablage(i, duenn["count"], nummer, 1)
            neu = self._lies_ablage(w, duenn["count"], zahl, breite)
            werte = werte.copy()
            werte[stellen[:, 0]] = neu
        if a.get("normalized") and zahl.kind != "f":
            return np.maximum(werte / np.iinfo(zahl).max, -1.0)
        return werte

    def _lies_ablage(self, feld: dict, anzahl: int, zahl: np.dtype, breite: int):
        ablage = self._inhalt["bufferViews"][feld["bufferView"]]
        daten = self._hole_puffer(ablage["buffer"])
        von = ablage.get("byteOffset", 0) + feld.get("byteOffset", 0)
        schritt = ablage.get("byteStride") or zahl.itemsize * breite
        ende = von + (anzahl - 1) * schritt + zahl.itemsize * breite
        if anzahl < 0 or von < 0 or schritt < 1 or ende > len(daten):
            raise ValueError("Binaerdaten sind unvollstaendig")
        return np.ndarray((anzahl, breite), zahl, daten, von, (schritt, zahl.itemsize))

    def _hole_puffer(self, nr: int) -> bytes:
        if nr not in self._puffer:
            uri = self._inhalt["buffers"][nr].get("uri")
            if uri is None:
                self._puffer[nr] = self._binaer
            elif uri.startswith("data:"):
                self._puffer[nr] = base64.b64decode(uri.partition(",")[2], validate=True)
            else:
                ordner = self._pfad.resolve().parent
                datei = (ordner / unquote(uri)).resolve()
                if not datei.is_relative_to(ordner):
                    raise ValueError(f"'{uri}' liegt ausserhalb des Ordners der Datei")
                if not datei.is_file():
                    raise ValueError(f"die zugehoerige Datei '{uri}' fehlt")
                self._puffer[nr] = datei.read_bytes()
        return self._puffer[nr]
