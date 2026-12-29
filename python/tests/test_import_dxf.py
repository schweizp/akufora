# SPDX-License-Identifier: GPL-3.0-or-later
import sys

import numpy as np
import pytest

from akufora import Material, Saal, dxf_grundrisse, lade_dxf, lies_plan, quader

ezdxf = pytest.importorskip("ezdxf")

W, B, S = Material("Wand", 0.1), Material("Boden", 0.2), Material("Stuetze", 0.05)
STOFFE = {"Waende": W, "Boden": B, "Stuetzen": S}
ECKEN = [quader(10, 8, 4, W).flaechen[i].ecken_m for i in range(6)]  # Nr. 4 ist der Boden


@pytest.fixture
def neu():
    zeichnung = ezdxf.new(units=ezdxf.units.MM)
    for name in STOFFE:
        zeichnung.layers.add(name)
    return zeichnung


def speichere(zeichnung, pfad):
    zeichnung.saveas(pfad)
    return pfad


def zeichne_saal(ziel, faktor=1000):
    for nr, e in enumerate(ECKEN):
        ziel.add_3dface(e * faktor, dxfattribs={"layer": "Boden" if nr == 4 else "Waende"})


def pruefe_saal(raum, volumen=320.0):
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(volumen)
    boden = [f for f in raum.flaechen if f.material is B]
    assert sum(f.flaeche_m2 for f in boden) == pytest.approx(volumen / 4)
    assert boden[0].normale[2] == pytest.approx(1)


def test_3dface_und_einheit(tmp_path, neu):
    zeichne_saal(neu.modelspace())
    pfad = speichere(neu, tmp_path / "s.dxf")
    pruefe_saal(lade_dxf(pfad, STOFFE))
    assert lade_dxf(pfad, STOFFE, einheit_m=0.002).volumen_m3 == pytest.approx(320 * 8)
    with pytest.raises(ValueError, match="ohne Zuordnung: 'Boden', 'Waende'"):
        lade_dxf(pfad, {})


def test_netze_bloecke_und_objekthoehe(tmp_path, neu):
    """Huelle als Polyface, Stuetze als Linienzug mit Objekthoehe in einem Block auf Layer 0."""
    msp = neu.modelspace()
    netz = msp.add_polyface(dxfattribs={"layer": "Waende"})
    netz.append_faces([(e * 1000).tolist() for e in ECKEN[:4] + ECKEN[5:]])
    with msp.add_mesh(dxfattribs={"layer": "Boden"}).edit_data() as daten:
        daten.vertices = (ECKEN[4] * 1000).tolist()
        daten.faces = [[0, 1, 2, 3]]
    block = neu.blocks.new("Stuetze")
    quadrat = [(0, 0), (500, 0), (500, 500), (0, 500)]
    block.add_lwpolyline(quadrat, close=True, dxfattribs={"thickness": 2000})
    for z in (0, 2000):
        block.add_3dface([(*p, z) for p in quadrat])
    msp.add_blockref(
        "Stuetze", (3000, 3000, 1000), dxfattribs={"layer": "Stuetzen", "rotation": 30}
    )
    raum = lade_dxf(speichere(neu, tmp_path / "s.dxf"), STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320 - 0.5)
    assert sum(f.flaeche_m2 for f in raum.flaechen if f.material is S) == pytest.approx(4.5)


def test_ausgeblendete_und_fremde_objekte(tmp_path, neu):
    msp = neu.modelspace()
    zeichne_saal(msp)
    for name in ("Aus", "Gefroren", "Moebel"):
        neu.layers.add(name)
        msp.add_3dface([(0, 0, 0), (1, 0, 0), (0, 1, 0)], dxfattribs={"layer": name})
    neu.layers.get("Aus").off()
    neu.layers.get("Gefroren").freeze()
    msp.add_line((0, 0, 0), (9000, 0, 0), dxfattribs={"layer": "Hilfslinien"})
    msp.add_text("Saal")
    pfad = speichere(neu, tmp_path / "s.dxf")
    pruefe_saal(lade_dxf(pfad, STOFFE, ohne=["moebel"]))
    with pytest.raises(ValueError, match="gibt es nicht: stuhl"):
        lade_dxf(pfad, STOFFE, ohne=["Stuhl"])
    # Neuere Fassungen speichert ezdxf nur mit gueltigem Inhalt
    neu.dxfversion = "R2010"
    msp.add_3dsolid().sat = ["400 0 1 0"]
    with pytest.warns(UserWarning, match="fehlen im Raum: 1 x 3DSOLID"):
        lade_dxf(speichere(neu, tmp_path / "v.dxf"), STOFFE, ohne=["Moebel"])


def test_grundrisse_fuer_den_baukasten(tmp_path, neu):
    pytest.importorskip("manifold3d")
    msp = neu.modelspace()
    # Rechteck mit Halbkreis an einer Seite, im Uhrzeigersinn gezeichnet
    zug = [(0, 8000, 0), (10000, 8000, 0), (10000, 0, 0), (0, 0, -1)]
    msp.add_lwpolyline(zug, format="xyb", close=True, dxfattribs={"layer": "Waende"})
    msp.add_lwpolyline(
        [(0, 0), (1000, 0), (1000, 1000)], close=True, dxfattribs={"layer": "Waende"}
    )
    msp.add_lwpolyline([(0, 0), (5000, 0), (5000, 1000)], dxfattribs={"layer": "Boden"})  # offen
    msp.add_circle((5000, 4000), 300, dxfattribs={"layer": "Stuetzen"})
    pfad = speichere(neu, tmp_path / "plan.dxf")
    plaene = dxf_grundrisse(pfad, abweichung_m=0.005)
    assert {k: len(v) for k, v in plaene.items()} == {"Stuetzen": 1, "Waende": 2}
    plan = plaene["Waende"][0]
    assert plan.min(axis=0) == pytest.approx([-4, 0], abs=0.01)
    saal = Saal(plan, 5, B, W, W)
    saal.koerper("Stuetze", plaene["Stuetzen"][0], 0, 6, S)
    raum = saal.raum()
    soll = 80 + np.pi * 16 / 2 - np.pi * 0.09
    assert raum.volumen_m3 == pytest.approx(5 * soll, rel=0.002)
    assert len(dxf_grundrisse(pfad, abweichung_m=0.2)["Waende"][0]) < len(plan)
    with pytest.raises(ValueError, match="2D-Pläne: dxf_grundrisse"):
        lade_dxf(pfad, STOFFE)


def test_fehler(tmp_path, neu, monkeypatch):
    neu.units = 0
    zeichne_saal(neu.modelspace())
    pfad = speichere(neu, tmp_path / "s.dxf")
    with pytest.raises(ValueError, match="nennt keine Einheit"):
        lade_dxf(pfad, STOFFE)
    pruefe_saal(lade_dxf(pfad, STOFFE, einheit_m=0.001))
    with pytest.raises(FileNotFoundError):
        lade_dxf(tmp_path / "fehlt.dxf", STOFFE)
    (tmp_path / "k.dxf").write_text("kein DXF", encoding="utf-8")
    with pytest.raises(ValueError, match="k.dxf"):
        lade_dxf(tmp_path / "k.dxf", STOFFE)
    monkeypatch.setitem(sys.modules, "ezdxf", None)
    with pytest.raises(ImportError, match=r"akufora\[dxf\]"):
        lade_dxf(pfad, STOFFE)


def test_plan_mit_allen_linien(tmp_path, neu):
    msp = neu.modelspace()
    for a, b in (((0, 0), (9000, 0)), ((9000, 7000), (9000, 0)), ((9000, 7000), (0, 7000)),
                 ((0, 7000), (0, 0))):  # fmt: skip
        msp.add_line(a, b, dxfattribs={"layer": "Waende"})
    msp.add_arc((0, 0), 1000, 0, 90, dxfattribs={"layer": "Tueren"})
    msp.add_line((5, 5), (5, 5), dxfattribs={"layer": "Boden"})  # ohne Laenge
    pfad = speichere(neu, tmp_path / "p.dxf")
    plan = lies_plan(pfad)
    assert plan.einheit_m == pytest.approx(0.001)
    assert {n: len(z) for n, z in plan.linien.items()} == {"Waende": 4, "Tueren": 1}
    radien = np.linalg.norm(plan.linien["Tueren"][0], axis=1)
    assert len(radien) > 10 and radien == pytest.approx(1000, abs=1)
    (saal,) = plan.grundrisse(0.001)["Waende"]
    assert np.ptp(saal, axis=0) == pytest.approx([9000, 7000])
    assert np.ptp(dxf_grundrisse(pfad)["Waende"][0], axis=0) == pytest.approx([9, 7])
    neu.units = 0
    assert lies_plan(speichere(neu, pfad)).einheit_m is None
    with pytest.raises(ValueError, match=r"leer.dxf enthält keine Linien"):
        lies_plan(speichere(ezdxf.new(), tmp_path / "leer.dxf"))
