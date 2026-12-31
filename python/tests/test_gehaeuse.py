# SPDX-License-Identifier: GPL-3.0-or-later
"""Gehaeusemasse und 3D-Modelle von Lautsprechern."""

import json
import warnings
import zipfile
from dataclasses import replace

import numpy as np
import pytest

from akufora import Gruppe, LineArray, Material, Projekt, lade_projekt, quader
from akufora.benutzerdatenbank import Benutzerdatenbank
from akufora.export_gltf import speichere_gltf
from akufora.gehaeuse import (
    Gehaeuse,
    Modell,
    box_seiten,
    gehaeusekennung,
    lade_gehaeuse,
    speichere_gehaeuse,
    symbol_seiten,
)
from akufora.import_boxmodell import forme_modell, lies_boxmodell, lies_gehaeusedaten
from akufora.import_gltf import _lies
from akufora.import_obj import y_nach_z
from akufora.lautsprecher import RASTERFORM, Ballon, Lautsprecher
from akufora.sammelimport import importiere_sammlung
from akufora.symbol import vorderkante_m

MASSE = (0.4, 0.3, 0.6)


def box(name="Box 1", hersteller="Muster"):
    ballon = Ballon(np.ones((*RASTERFORM, 28), dtype=complex))
    return Lautsprecher(name, np.full(28, 90.0), ballon, (100, 10_000), "frei", "Test", hersteller)


def ecken(seiten):
    return np.concatenate([s.ecken_m for s in seiten])


def schreibe_obj(pfad, tiefe=400, breite=300, hoehe=600, zusatz=""):
    """Quader in mm mit y nach oben und der roten Vorderseite in Richtung +z."""
    x, y, z = breite / 2, hoehe, tiefe
    punkte = [(-x, 0, 0), (x, 0, 0), (x, y, 0), (-x, y, 0)]
    punkte += [(a, b, z) for a, b, _ in punkte]
    zeilen = [f"v {a} {b} {c}" for a, b, c in punkte]
    zeilen += ["usemtl korpus", "f 4 3 2 1", "f 1 2 6 5", "f 2 3 7 6", "f 3 4 8 7", "f 4 1 5 8"]
    zeilen += ["usemtl front", "f 5 6 7 8"]
    pfad.write_text(zusatz + "\n".join(zeilen), encoding="utf-8")


def test_box_hat_die_angegebenen_masse():
    seiten = box_seiten(Gehaeuse(MASSE))
    korpus = ecken(s for s in seiten if s.rolle == "gehaeuse")
    assert np.ptp(korpus, axis=0) == pytest.approx(MASSE)
    assert korpus.max(axis=0) == pytest.approx([0, 0.15, 0.3])  # Bezug: Mitte der Vorderseite
    volumen = sum(
        np.einsum("i,i", d[0], np.cross(d[1], d[2])) / 6
        for s in seiten if s.rolle == "gehaeuse"
        for d in s.dreiecke().reshape(-1, 3, 3)
    )  # fmt: skip
    assert volumen == pytest.approx(0.4 * 0.3 * 0.6 - 0.03**2 * 0.6, rel=0.03)  # geschlossen


def test_bezugspunkt_liegt_am_ort_der_quelle():
    korpus = ecken(box_seiten(Gehaeuse(MASSE, (-0.1, 0.02, 0.05))))
    assert korpus[:, 0].max() == pytest.approx(0.102)  # Gitter 2 mm vor der Vorderseite
    assert korpus[:, 1].min() == pytest.approx(-0.17)
    assert korpus[:, 2].max() == pytest.approx(0.25)


def test_symbol_zeigt_nach_vorne():
    seiten = symbol_seiten(MASSE)
    assert vorderkante_m(seiten) == pytest.approx(0.2)
    front = next(s for s in seiten if s.rolle == "front")
    assert front.normale == pytest.approx([1, 0, 0])
    for s in seiten:  # alle Normalen nach aussen
        assert s.normale @ s.ecken_m.mean(axis=0) > 0


@pytest.mark.parametrize("masse", [(0, 1, 1), (1, 1, 11), (1, np.nan, 1), (1, 1)])
def test_unsinnige_masse(masse):
    with pytest.raises(ValueError):
        Gehaeuse(masse)


def test_obj_in_millimetern(tmp_path):
    datei = tmp_path / "box.obj"
    schreibe_obj(datei, zusatz="mtllib box.mtl\n")
    (tmp_path / "box.mtl").write_text("newmtl front\nKd 1 0 0\n", encoding="utf-8")
    roh = lies_boxmodell(datei)
    assert roh.einheit_m is None
    assert roh.vermute_einheit_m() == 0.001
    modell = forme_modell(roh, 0.001, roh.vorne, roh.oben)
    assert modell.masse_m == pytest.approx(MASSE)
    assert modell.punkte_m.max(axis=0) == pytest.approx([0, 0.15, 0.3])
    rot = modell.dreiecke[(modell.farben == [255, 0, 0]).all(axis=1)]
    assert len(rot) == 2
    assert modell.punkte_m[rot][..., 0] == pytest.approx(np.zeros((2, 3)))  # die Vorderseite


def test_richtungen_ohne_spiegelung(tmp_path):
    """Eine Marke rechts oben bleibt aus Sicht der Box dort, wie man die Datei auch dreht."""
    datei = tmp_path / "box.obj"
    datei.write_text("v 0 0 0\nv 1 0 0\nv 0 2 0\nv 0 0 3\nf 1 2 3\nf 1 2 4\nf 1 3 4\n")
    roh = lies_boxmodell(datei)
    for vorne, oben in (("+x", "+z"), ("-y", "+x"), ("+z", "-y")):
        m = forme_modell(roh, 0.1, vorne, oben)
        null = m.punkte_m[np.argmax(np.bincount(m.dreiecke.ravel()))]
        arme = np.array([q - null for q in m.punkte_m if not np.allclose(q, null)], dtype=float)
        laengen = np.argsort(np.linalg.norm(arme, axis=1))
        assert np.linalg.det(arme[laengen]) == pytest.approx(0.006, rel=1e-4)
    with pytest.raises(ValueError, match="verschiedene Achsen"):
        forme_modell(roh, 1, "+x", "-x")


def test_bekannte_masse_bestimmen_die_einheit(tmp_path):
    datei = tmp_path / "box.obj"
    schreibe_obj(datei, 40, 30, 60)  # 60: Zentimeter, als Zoll waeren es 1,5 m
    assert lies_boxmodell(datei).vermute_einheit_m(MASSE) == 0.01


def test_feines_modell_wird_vereinfacht(tmp_path):
    n = 160
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, n), np.linspace(-1, 1, n))
    r = np.sqrt(1 - b**2)
    punkte = np.stack([r * np.cos(a), r * np.sin(a), b], axis=-1).reshape(-1, 3) / 2
    zeilen = [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in punkte]
    for i in range(n - 1):
        for j in range(n - 1):
            e = i * n + j + 1
            zeilen += [f"f {e} {e + 1} {e + n + 1}", f"f {e} {e + n + 1} {e + n}"]
    datei = tmp_path / "kugel.obj"
    datei.write_text("\n".join(zeilen))
    modell = forme_modell(lies_boxmodell(datei, 5000), 1, "+x", "+z")
    assert 2000 < len(modell.dreiecke) <= 5000
    assert modell.masse_m == pytest.approx((1, 1, 1), abs=0.03)


def test_dxf_mit_farbe_und_einheit(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    zeichnung = ezdxf.new(units=ezdxf.units.MM)
    zeichnung.layers.add("Front", color=1)
    raum = zeichnung.modelspace()
    raum.add_3dface(
        [(0, 0, 0), (300, 0, 0), (300, 0, 600), (0, 0, 600)], dxfattribs={"layer": "Front"}
    )
    raum.add_3dface([(0, 0, 0), (300, 0, 0), (300, 400, 0), (0, 400, 0)])
    zeichnung.saveas(tmp_path / "box.dxf")
    roh = lies_boxmodell(tmp_path / "box.dxf")
    assert roh.vermute_einheit_m() == 0.001
    modell = forme_modell(roh, 0.001, roh.vorne, roh.oben)
    assert modell.masse_m == pytest.approx(MASSE)
    assert modell.farben[0].tolist() == [255, 0, 0]


def test_falsche_dateien(tmp_path):
    (tmp_path / "box.step").write_text("ISO-10303-21;")
    with pytest.raises(ValueError, match="nur als"):
        lies_boxmodell(tmp_path / "box.step")
    (tmp_path / "leer.obj").write_text("v 0 0 0\n")
    with pytest.raises(ValueError, match="keine Flächen"):
        lies_boxmodell(tmp_path / "leer.obj")


def beispielmodell():
    p = [(0, 0, 0), (-0.4, 0, 0), (0, 0.3, 0), (0, 0, 0.6)]
    dreiecke = [(0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)]
    return Modell(p, dreiecke, [(200, 10, 10)] * 3 + [(10, 10, 200)])


def test_datei_hin_und_zurueck(tmp_path):
    g = Gehaeuse(MASSE, (-0.1, 0, 0), beispielmodell(), "box.glb")
    speichere_gehaeuse(g, tmp_path / "g.h5")
    neu = lade_gehaeuse(tmp_path / "g.h5")
    assert (neu.masse_m, neu.bezug_m, neu.herkunft) == (g.masse_m, g.bezug_m, g.herkunft)
    for feld in ("punkte_m", "dreiecke", "farben"):
        assert np.array_equal(getattr(neu.modell, feld), getattr(g.modell, feld))


def projekt(b):
    raum = quader(8, 6, 4, Material("Wand", 0.2))
    p = Projekt("Saal", raum, {"L": b.quelle((1, 1, 2)), "R": b.quelle((1, 5, 2))})
    p.punkte_m["P"] = (6, 3, 1.2)
    p.gruppen["Array"] = LineArray(b.quelle((0, 0, 0)), (1, 3, 3.5), 0.25, [2, 2])
    p.gruppen["Subs"] = Gruppe({"1": b.quelle((0, 0, 0))}, (2, 3, 0.5))
    return p


def test_ergebnisse_bleiben_aktuell(tmp_path):
    """Ein Gehaeuse ist nur Darstellung: Pruefsumme und Messdaten aendern sich nicht."""
    b = box()
    p = projekt(b)
    p.berechne("Direkt", "direktschall")
    p.setze_gehaeuse(b, Gehaeuse(MASSE, (-0.1, 0, 0), beispielmodell(), "box.glb"))
    assert p.ist_aktuell("Direkt")
    p.varianten.append(p.variante("Zwei"))
    p.speichere(tmp_path / "p.akufora")
    with zipfile.ZipFile(tmp_path / "p.akufora") as archiv:
        namen = archiv.namelist()
        kopf = json.loads(archiv.read("projekt.json"))
        assert namen.count("gehaeuse/0.h5") == 1
        assert kopf["gehaeuse"] == {"muster-box-1": 0}
        archiv.extract("varianten/0.akufora", tmp_path)
    with zipfile.ZipFile(tmp_path / "varianten/0.akufora") as archiv:
        assert not [n for n in archiv.namelist() if n.startswith("gehaeuse")]  # nur einmal
    neu = lade_projekt(tmp_path / "p.akufora")
    assert neu.ist_aktuell("Direkt")
    for stand in (neu, neu.varianten[0]):
        g = stand.gehaeuse_von(stand.quellen["L"].lautsprecher)
        assert g.masse_m == pytest.approx(MASSE) and len(g.modell.dreiecke) == 4


def test_symbole_der_gruppen():
    b = box()
    p = projekt(b)
    p.setze_gehaeuse(b, Gehaeuse(MASSE, (-0.1, 0, 0)))
    symbole = p._symbole()
    assert symbole["L"].gehaeuse.bezug_m == (-0.1, 0, 0)
    assert symbole["Array 1"].gehaeuse.bezug_m == (0, 0, 0)  # Ort: Mitte der Vorderseite
    assert symbole["Subs 1"].beschriftung == "Subs"
    p.setze_gehaeuse(b, None)
    assert p._symbole()["L"].gehaeuse is None


def test_unbenutztes_gehaeuse_kommt_nicht_in_die_datei(tmp_path):
    p = projekt(box())
    p.setze_gehaeuse(box("Andere"), Gehaeuse(MASSE))
    p.speichere(tmp_path / "p.akufora")
    with zipfile.ZipFile(tmp_path / "p.akufora") as archiv:
        assert not [n for n in archiv.namelist() if n.startswith("gehaeuse")]


def test_datenbank(tmp_path, monkeypatch):
    monkeypatch.setenv("AKUFORA_BENUTZERDATEN", str(tmp_path))
    b, db = box(), Benutzerdatenbank()
    kennung = gehaeusekennung(b)
    assert db.gehaeuse(kennung) is None and not db.gehaeusekennungen()
    db.setze_gehaeuse(kennung, Gehaeuse(MASSE))
    assert db.gehaeusekennungen() == {kennung}
    assert db.lautsprecher() == {}  # kein Lautsprecher
    p = projekt(b)
    p.varianten.append(p.variante("Zwei"))
    assert p.hole_gehaeuse() == 1
    assert p.varianten[0].gehaeuse_von(b).masse_m == MASSE
    db.setze_gehaeuse(kennung, Gehaeuse((1, 1, 1)))
    assert p.hole_gehaeuse() == 0 and p.gehaeuse_von(b).masse_m == MASSE  # das Projekt gilt
    (tmp_path / "gehaeuse" / f"{kennung}.h5").write_bytes(b"kaputt")
    with pytest.warns(UserWarning, match="nicht lesbar"):
        assert db.gehaeuse(kennung) is None
    db.setze_gehaeuse(kennung, None)
    assert not db.gehaeusekennungen()


def test_weitergabe_nennt_das_modell(tmp_path):
    b = box()
    p = projekt(b)
    p.setze_gehaeuse(b, Gehaeuse(MASSE))
    assert not [z for z in p.importierte_daten() if "3D-Modell" in z]  # Masse sind frei
    p.setze_gehaeuse(b, Gehaeuse(MASSE, modell=beispielmodell(), herkunft="box.glb"))
    assert "3D-Modell zu Box 1 (box.glb)" in p.importierte_daten()


@pytest.mark.parametrize("modell", [None, beispielmodell()])
def test_bild_und_3d_export(tmp_path, modell):
    """Im exportierten 3D-Modell stehen die Boxen in echter Groesse am richtigen Ort."""
    pytest.importorskip("matplotlib")
    b = box()
    raum = quader(8, 6, 4, Material("Wand", 0.2))
    p = Projekt("Saal", raum, {"L": b.quelle((1, 1, 2), azimut_grad=90)})
    p.setze_gehaeuse(b, Gehaeuse(MASSE, (-0.1, 0, 0), modell, "box.glb"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        p.zeichne_ansicht(tmp_path / "a.png")
    speichere_gltf(raum, tmp_path / "b.glb", "Saal", quellen=p.quellen, symbole=p._symbole())
    punkte, dreiecke, stoffe, namen = _lies(tmp_path / "b.glb", {"Abstrahlrichtung"})
    wahl = [d for d, n, s in zip(dreiecke, namen, stoffe, strict=True)
            if n == "L" and s in ("Lautsprecher", "Lautsprecher Front")]  # fmt: skip
    lage = y_nach_z(punkte)[np.array(wahl)].reshape(-1, 3)
    # Gedreht um 90 Grad zeigt vorne nach +y, die Vorderseite liegt 0,1 m vor dem Ort
    assert lage[:, 1].max() == pytest.approx(1.1, abs=1e-5)
    assert np.ptp(lage, axis=0) == pytest.approx((0.3, 0.4, 0.6), abs=1e-5)


ECKEN = [(x, y, z) for x in (-0.15, 0.15) for y in (0.1, 0.5) for z in (-0.4, 0.2)]
KANTEN = [
    (i, j) for i in range(8) for j in range(i + 1, 8)
    if sum(a != b for a, b in zip(ECKEN[i], ECKEN[j], strict=True)) == 1
]  # fmt: skip


def gehaeusejson(datei="Box 1.gll", name="Box 1", **felder):
    """Drahtmodell eines Quaders, z nach oben, vorne -y, dazu ein flacher Kreis vorne."""
    daten = {
        "datei": datei, "system": name, "hersteller": "Muster", "name": name,
        "quellen": [{"name": "Q"}], "bezugspunkt_m": [0.02, 0.2, 0.0],
        "masse_mm": {"breite": 300, "hoehe": 600, "tiefe": 400},
        "punkte_m": [*ECKEN, (0, 0.1, 0), (0.1, 0.1, 0), (0, 0.1, 0.1)],
        "kanten": [*KANTEN, (8, 9), (9, 10), (10, 8)], "flaechen": [],
    }  # fmt: skip
    return json.dumps(daten | felder)


def test_drahtmodell_aus_json(tmp_path):
    (tmp_path / "a.json").write_text(gehaeusejson(), encoding="utf-8")
    daten = lies_gehaeusedaten(tmp_path / "a.json")
    g = daten.gehaeuse
    assert g.masse_m == pytest.approx(MASSE)
    # 0,1 m hinter der Vorderseite (y = 0,1), 0,02 m links, 0,1 m ueber der Mitte (z = -0,1)
    assert g.bezug_m == pytest.approx((-0.1, 0.02, 0.1))
    assert len(g.modell.dreiecke) == 12 and len(g.modell.kanten) == 15
    hell = g.modell.dreiecke[(g.modell.farben == g.modell.farben.max(axis=0)).all(axis=1)]
    assert len(hell) == 2 and g.modell.punkte_m[hell][..., 0] == pytest.approx(np.zeros((2, 3)))


@pytest.mark.parametrize(
    ("felder", "masse"),
    [
        ({"flaechen": [[0, 1, 3, 2], [4, 5, 7, 6]], "kanten": []}, MASSE),
        ({"punkte_m": [], "kanten": []}, MASSE),
        ({"punkte_m": [], "kanten": [], "masse_mm": None}, None),
    ],
)
def test_json_mit_flaechen_oder_nur_massen(tmp_path, felder, masse):
    (tmp_path / "a.json").write_text(gehaeusejson(**felder), encoding="utf-8")
    g = lies_gehaeusedaten(tmp_path / "a.json").gehaeuse
    assert g is None if masse is None else g.masse_m == pytest.approx(masse)


def test_json_mit_falschen_nummern(tmp_path):
    (tmp_path / "a.json").write_text(gehaeusejson(kanten=[[0, 99]]), encoding="utf-8")
    with pytest.raises(ValueError, match="nennt Ecken"):
        lies_gehaeusedaten(tmp_path / "a.json")


def test_obj_nur_aus_linien(tmp_path):
    zeilen = ["# Einheit: Meter, Z zeigt nach oben, vorne ist -Y"]
    zeilen += [f"v {x} {y} {z}" for x, y, z in ECKEN] + [f"l {a + 1} {b + 1}" for a, b in KANTEN]
    (tmp_path / "a.obj").write_text("\n".join(zeilen))
    roh = lies_boxmodell(tmp_path / "a.obj")
    assert (roh.einheit_m, roh.vorne, roh.oben) == (1.0, "-y", "+z")
    assert forme_modell(roh, 1, roh.vorne, roh.oben).masse_m == pytest.approx(MASSE)


def test_sammelimport_weist_gehaeuse_zu(tmp_path):
    """Es zaehlt die Messdatei; ohne eindeutige Box bleibt der Lautsprecher ohne Gehaeuse."""
    db = Benutzerdatenbank(tmp_path / "db")
    lautsprecher = {
        "eins": ("Eins", "Eins-V1.csv"), "zwei": ("System B", "System_B.csv"),
        "winkel": ("System 40x60", "System_40x60.csv"), "nr": ("System C*", "System_C_2.csv"),
        "geneigt": ("Eins (um 12.5° geneigt)", "Eins-V1_geneigt12.5.csv"),
        "fremd": ("Fremd", "Fremd.csv"), "alt": ("System 40°x60°", "messung7.csv"),
        "unklar": ("System D", "System_D.csv"),
    }  # fmt: skip
    for kennung, (name, datei) in lautsprecher.items():
        db.nimm_lautsprecher(replace(box(name), originaldatei=datei), kennung)
    ordner = tmp_path / "modelle"
    for unterordner, stamm, datei, name, breite in (
        ("Eins", "Eins", "Eins-V1.gll", "Eins", 0.3), ("System", "A", "System.gll", "A", 0.4),
        ("System", "B", "System.gll", "B", 0.5), ("System", "40_x60", "System.gll", "40°x60°", 0.6),
        ("Kopie", "Eins", "eins-v1.gll", "Eins", 0.3),
        ("System", "C", "System.gll", "C", 0.7), ("System", "C_2", "System.gll", "C*", 0.8),
    ):  # fmt: skip
        (ordner / unterordner).mkdir(parents=True, exist_ok=True)
        punkte = [(x * breite / 0.3, y, z) for x, y, z in ECKEN]
        text = gehaeusejson(datei, name, punkte_m=punkte, kanten=KANTEN)
        (ordner / unterordner / f"{stamm}.json").write_text(text, encoding="utf-8")
        (ordner / unterordner / f"{stamm}.obj").write_text("v 0 0 0")
    (ordner / "abmessungen.csv").write_text("Datei;Hersteller\nx;y")
    e = importiere_sammlung(ordner, db)
    assert not e.fehler and not e.hinweise and e.beilagen == ["abmessungen.csv"]
    assert sorted(e.gehaeuse_uebrig)[1:] == ["System/A.json", "System/C.json"]
    assert set(e.gehaeuse) == {"eins", "zwei", "winkel", "nr", "geneigt", "alt"}
    breiten = {
        k: round(g.masse_m[1], 3)
        for k in lautsprecher
        if (g := db.gehaeuse(gehaeusekennung(db.lade_lautsprecher(k)))) is not None
    }
    assert breiten == {
        "eins": 0.3,
        "geneigt": 0.3,
        "zwei": 0.5,
        "winkel": 0.6,
        "alt": 0.6,
        "nr": 0.8,
    }
    assert not importiere_sammlung(ordner, db).gehaeuse  # von Hand Geaendertes bleibt
    assert len(importiere_sammlung(ordner, db, ersetzen=True).gehaeuse) == 6


def test_gleicher_name_liegend_und_stehend(tmp_path, monkeypatch):
    """Dann entscheidet die Messdatei, in der Datenbank wie im Projekt."""
    monkeypatch.setenv("AKUFORA_BENUTZERDATEN", str(tmp_path / "db"))
    db, boxen = Benutzerdatenbank(), {}
    for lage, drehen in (("liegend", (0, 1, 2)), ("stehend", (2, 1, 0))):
        boxen[lage] = replace(box("Sub"), originaldatei=f"Sub_{lage}.csv")
        db.nimm_lautsprecher(boxen[lage], lage)
        punkte = np.array(ECKEN)[:, drehen].tolist()
        text = gehaeusejson(f"Sub_{lage}.gll", "Sub", punkte_m=punkte, kanten=KANTEN)
        (tmp_path / f"{lage}.json").write_text(text, encoding="utf-8")
    e = importiere_sammlung([tmp_path / "liegend.json", tmp_path / "stehend.json"], db)
    assert len(e.gehaeuse) == 2
    p = Projekt("Neu", None, {n: b.quelle((0, 0, 0)) for n, b in boxen.items()})
    p.hole_gehaeuse()
    p.speichere(tmp_path / "p.akufora")
    p = lade_projekt(tmp_path / "p.akufora")
    hoehen = {n: p.gehaeuse_von(b).masse_m[2] for n, b in boxen.items()}
    assert hoehen == pytest.approx({"liegend": 0.6, "stehend": 0.3})
    p.setze_gehaeuse(boxen["stehend"], Gehaeuse((1, 1, 1)))
    assert p.gehaeuse_von(boxen["liegend"]).masse_m[2] == pytest.approx(0.6)
