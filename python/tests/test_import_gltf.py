# SPDX-License-Identifier: GPL-3.0-or-later
import base64
import json

import numpy as np
import pytest

from raumakustik import Material, Projekt, Publikumsflaeche, Quelle, lade_gltf, quader

M, N = Material("Putz", 0.1), Material("Boden", 0.2)
STOFFE = {"Putz": M, "Boden": N, "": Material("ohne", 0.3)}


def netz(raum, einheit=np.float32):
    """Dreiecke eines Quaders mit y nach oben: Punkte und Nummern je Material."""
    punkte = np.concatenate([f.ecken_m for f in raum.flaechen])[:, [0, 2, 1]] * [1, 1, -1]
    vier = np.arange(24).reshape(6, 4)
    dreiecke = np.concatenate([vier[:, [0, 1, 2]], vier[:, [0, 2, 3]]], axis=1)
    return punkte.astype(einheit), dreiecke


def schreibe(pfad, puffer: bytes, uri=None, **teile):
    uri = uri or "data:application/octet-stream;base64," + base64.b64encode(puffer).decode()
    inhalt = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(puffer), "uri": uri}]}
    pfad.write_text(json.dumps(inhalt | teile), encoding="utf-8")
    return pfad


def saal(pfad, knoten=None, uri=None, **mehr):
    """10 x 8 x 4 m, Boden mit eigenem Material; verschraenkte Punkte, 16-Bit-Nummern."""
    punkte, d = netz(quader(10, 8, 4, M))
    verschraenkt = np.hstack([punkte, np.zeros_like(punkte)]).tobytes()  # Punkt, Normale
    boden, rest = d[4].astype("<u2"), np.delete(d, 4, axis=0).astype("<u2")
    puffer = verschraenkt + boden.tobytes() + rest.tobytes()
    n = len(verschraenkt)
    felder = [
        {"bufferView": 0, "componentType": 5126, "count": 24, "type": "VEC3"},
        {"bufferView": 1, "componentType": 5123, "count": 6, "type": "SCALAR"},
        {"bufferView": 1, "byteOffset": 12, "componentType": 5123, "count": 30, "type": "SCALAR"},
    ]
    teile = dict(
        bufferViews=[
            {"buffer": 0, "byteLength": n, "byteStride": 24},
            {"buffer": 0, "byteOffset": n, "byteLength": 72},
        ],
        accessors=felder,
        materials=[{"name": "Putz"}, {"name": "Boden"}],
        meshes=[{"name": "Saal", "primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1, "material": 1},
            {"attributes": {"POSITION": 0}, "indices": 2, "material": 0},
            {"attributes": {"POSITION": 0}, "mode": 1},
        ]}],
        nodes=knoten or [{"mesh": 0}],
        scenes=[{"nodes": [0]}],
    )  # fmt: skip
    schreibe(pfad, puffer, uri, **(teile | mehr))
    return puffer


def test_masse_material_und_achsen(tmp_path):
    saal(tmp_path / "s.gltf")
    raum = lade_gltf(tmp_path / "s.gltf", STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
    assert len(raum.flaechen) == 6
    boden = [f for f in raum.flaechen if f.material is N]
    assert len(boden) == 1 and boden[0].normale[2] == pytest.approx(1)
    assert boden[0].flaeche_m2 == pytest.approx(80)
    assert boden[0].ecken_m[:, 1].max() == pytest.approx(8)
    assert {f.name for f in raum.flaechen} == {"Saal"}


def test_verschachtelte_objekte(tmp_path):
    """Aussen 90 Grad um die Hochachse und verschoben, innen auf das Doppelte vergroessert."""
    s = np.sqrt(0.5)
    knoten = [
        {"children": [1, 2], "rotation": [0, s, 0, s], "translation": [100, 5, 0]},
        {"mesh": 0, "scale": [2, 2, 2], "name": "Gross"},
        {"name": "Weg", "children": [3]},
        {"mesh": 0, "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 50, 0, 0, 1]},
    ]
    saal(tmp_path / "s.gltf", knoten)
    raum = lade_gltf(tmp_path / "s.gltf", STOFFE, ohne=["Weg"])
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320 * 8)
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    # x zeigt nach der Drehung in Richtung y des Raums (glTF: -z)
    assert ecken.min(axis=0) == pytest.approx([84, 0, 5])
    assert ecken.max(axis=0) == pytest.approx([100, 20, 13])


def test_streifen_und_faecher(tmp_path):
    """Waende als Streifen, Boden und Decke als Faecher ohne Nummern."""
    unten = np.array([(0, 0, 0), (10, 0, 0), (10, 0, -8), (0, 0, -8)], dtype="<f4")
    oben = unten + np.array([0, 4, 0], dtype="<f4")
    ring = np.stack([unten, oben], axis=1).reshape(-1, 3)
    puffer = np.vstack([ring, ring[:2], unten, oben]).tobytes()
    pfad = schreibe(
        tmp_path / "s.gltf", puffer,
        bufferViews=[{"buffer": 0, "byteLength": len(puffer)}],
        accessors=[{"bufferView": 0, "byteOffset": 12 * von, "componentType": 5126, "count": n,
                    "type": "VEC3"} for von, n in ((0, 10), (10, 4), (14, 4))],
        meshes=[{"primitives": [{"attributes": {"POSITION": i}, "mode": m}
                                for i, m in ((0, 5), (1, 6), (2, 6))]}],
        nodes=[{"mesh": 0}],
    )  # fmt: skip
    raum = lade_gltf(pfad, STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)


def test_beide_seiten_gezeichnet(tmp_path):
    """Wie manche SketchUp-Exporte: jede Flaeche zweimal, die Rueckseite mit anderem Material."""
    punkte, d = netz(quader(10, 8, 4, M))
    nummern = np.concatenate([d.reshape(-1, 3), d.reshape(-1, 3)[:, ::-1]]).astype("<u4")
    puffer = punkte.tobytes() + nummern.tobytes()
    pfad = schreibe(
        tmp_path / "s.gltf", puffer,
        bufferViews=[{"buffer": 0, "byteLength": 288}, {"buffer": 0, "byteOffset": 288,
                     "byteLength": nummern.nbytes}],
        accessors=[{"bufferView": 0, "componentType": 5126, "count": 24, "type": "VEC3"}]
        + [{"bufferView": 1, "byteOffset": von, "componentType": 5125, "count": 36,
            "type": "SCALAR"} for von in (0, 144)],
        materials=[{"name": "Putz"}, {"name": "Boden"}],
        meshes=[{"primitives": [{"attributes": {"POSITION": 0}, "indices": i + 1, "material": i}
                                for i in (0, 1)]}],
        nodes=[{"mesh": 0}],
    )  # fmt: skip
    raum = lade_gltf(pfad, STOFFE)
    assert raum.pruefe() == []
    assert {f.material for f in raum.flaechen} == {M}


def test_eigener_export_und_zurueck(tmp_path):
    pytest.importorskip("matplotlib")
    raum = quader(10, 8, 4, [M, M, M, M, N, M])
    p = Projekt("Hin und zurueck", raum=raum, quellen={"PA": Quelle((1, 4, 2), 100)})
    p.publikum["Parkett"] = Publikumsflaeche([(2, 1, 0), (8, 1, 0), (8, 7, 0), (2, 7, 0)])
    p.exportiere_gltf(tmp_path / "s.glb")
    neu = lade_gltf(tmp_path / "s.glb", STOFFE, ohne=["PA"])
    assert neu.pruefe() == []
    assert neu.volumen_m3 == pytest.approx(320)
    assert sum(f.flaeche_m2 for f in neu.flaechen if f.material is N) == pytest.approx(80)


def test_externe_datei_und_fehler(tmp_path):
    puffer = saal(tmp_path / "s.gltf", uri="daten%20teil.bin")
    with pytest.raises(ValueError, match="'daten%20teil.bin' fehlt"):
        lade_gltf(tmp_path / "s.gltf", STOFFE)
    (tmp_path / "daten teil.bin").write_bytes(puffer)
    assert lade_gltf(tmp_path / "s.gltf", STOFFE).volumen_m3 == pytest.approx(320)
    assert lade_gltf(tmp_path / "s.gltf", STOFFE, einheit_m=0.5).volumen_m3 == pytest.approx(40)
    (tmp_path / "daten teil.bin").write_bytes(puffer[:100])
    with pytest.raises(ValueError, match="unvollstaendig"):
        lade_gltf(tmp_path / "s.gltf", STOFFE)
    saal(tmp_path / "a.gltf", uri="../geheim.bin")
    with pytest.raises(ValueError, match="ausserhalb des Ordners"):
        lade_gltf(tmp_path / "a.gltf", STOFFE)
    saal(tmp_path / "b.gltf", extensionsRequired=["KHR_draco_mesh_compression"])
    with pytest.raises(ValueError, match="ohne KHR_draco_mesh_compression exportieren"):
        lade_gltf(tmp_path / "b.gltf", STOFFE)
    saal(tmp_path / "c.gltf", [{"mesh": 0, "children": [0]}])
    with pytest.raises(ValueError, match="nicht lesbar"):
        lade_gltf(tmp_path / "c.gltf", STOFFE)
    saal(tmp_path / "d.gltf")
    with pytest.raises(ValueError, match="ohne Zuordnung: 'Boden', 'Putz'"):
        lade_gltf(tmp_path / "d.gltf", {})
    with pytest.raises(ValueError, match="noch Material der Datei: Stuhl"):
        lade_gltf(tmp_path / "d.gltf", STOFFE, ohne=["Stuhl"])
    for inhalt in (b"kein glTF", b"glTF\2\0\0\0", b"{}", b"[]"):
        (tmp_path / "e.glb").write_bytes(inhalt)
        with pytest.raises(ValueError, match="e.glb ist nicht lesbar"):
            lade_gltf(tmp_path / "e.glb", STOFFE)


def test_duenn_besetzte_und_normierte_werte(tmp_path):
    """Punkte als 16-Bit-Ganzzahlen bis 1, durch das Objekt gestreckt; eine Ecke nachgetragen."""
    punkte, d = netz(quader(10, 8, 4, M))
    ganz = np.round((punkte + [0, 0, 8]) / [10, 4, 8] * 65535).astype("<u2")
    falsch = ganz.copy()
    falsch[5] = 0
    puffer = falsch.tobytes() + d.astype("<u4").tobytes() + b"\5\0" + ganz[5].tobytes()
    n = ganz.nbytes
    grenzen = [0, n, n + 144, n + 146, n + 152]
    ecken = {"bufferView": 0, "componentType": 5123, "normalized": True, "count": 24}
    ecken["sparse"] = {
        "count": 1,
        "indices": {"bufferView": 2, "componentType": 5123},
        "values": {"bufferView": 3},
    }
    pfad = schreibe(
        tmp_path / "s.gltf",
        puffer,
        bufferViews=[
            {"buffer": 0, "byteOffset": von, "byteLength": bis - von}
            for von, bis in zip(grenzen[:-1], grenzen[1:], strict=True)
        ],
        accessors=[
            ecken | {"type": "VEC3"},
            {"bufferView": 1, "componentType": 5125, "count": 36, "type": "SCALAR"},
        ],
        meshes=[{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        nodes=[{"mesh": 0, "scale": [10, 4, 8]}],
    )
    raum = lade_gltf(pfad, STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
