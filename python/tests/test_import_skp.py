# SPDX-License-Identifier: GPL-3.0-or-later
import sys

import numpy as np
import pytest

from raumakustik import Material, lade_skp, quader

openskp = pytest.importorskip("openskp")

M, N, R = Material("Putz", 0.1), Material("Boden", 0.2), Material("Reflektor", 0.05)
STOFFE = {"Putz": M, "Boden": N, "Reflektor": R}
ZOLL_M = 0.0254


def flaechen(a, b):
    """Sechs Vierecke eines Quaders in Zoll (Einheit von openskp), Normalen nach innen."""
    raum = quader(*(np.array(b, dtype=float) - a), M)
    return [[tuple(p) for p in (np.round(f.ecken_m + a, 6) / ZOLL_M)] for f in raum.flaechen]


@pytest.fixture(params=["bis 2020", "ab 2021"])
def neu(request):
    """Beide Dateigenerationen von SketchUp."""
    return openskp.create() if request.param == "bis 2020" else openskp.create_vff()


def test_raum_mit_reflektor(tmp_path, neu):
    putz, boden, reflektor = (neu.add_material(n, (200, 200, 200)) for n in STOFFE)
    with neu.add_group("Reflektor") as gruppe:
        for f in flaechen((4, 3, 2), (6, 5, 2.1)):
            gruppe.add_face(f, material=reflektor)
    for nr, f in enumerate(flaechen((0, 0, 0), (10, 8, 4))):
        neu.add_face(f, material=boden if nr == 4 else putz)
    neu.save(str(tmp_path / "saal.skp"))

    raum = lade_skp(tmp_path / "saal.skp", STOFFE)
    assert raum.pruefe() == []
    assert len(raum.flaechen) == 12
    assert raum.volumen_m3 == pytest.approx(320 - 0.4)
    boden_flaeche = [f for f in raum.flaechen if f.material is N]
    assert len(boden_flaeche) == 1
    assert boden_flaeche[0].flaeche_m2 == pytest.approx(80)
    assert np.allclose(boden_flaeche[0].ecken_m[:, 2], 0)
    assert boden_flaeche[0].normale[2] == pytest.approx(1)
    assert sum(f.flaeche_m2 for f in raum.flaechen if f.material is R) == pytest.approx(8.8)


@pytest.mark.parametrize("innen_vorn", [True, False])
def test_material_der_seite_zur_luft(tmp_path, neu, innen_vorn):
    """Innen Putz, aussen Boden, unabhaengig davon, wohin die Vorderseite zeigt."""
    putz, boden = neu.add_material("Putz", (1, 2, 3)), neu.add_material("Boden", (9, 8, 7))
    for f in flaechen((0, 0, 0), (10, 8, 4)):
        if innen_vorn:
            neu.add_face(f, material=putz, back_material=boden)
        else:
            neu.add_face(f[::-1], material=boden, back_material=putz)
    neu.save(str(tmp_path / "s.skp"))
    raum = lade_skp(tmp_path / "s.skp", STOFFE)
    assert raum.pruefe() == []
    assert {f.material for f in raum.flaechen} == {M}


@pytest.mark.parametrize("vorn", [True, False])
def test_nur_eine_seite_bemalt(tmp_path, neu, vorn):
    putz = neu.add_material("Putz", (1, 2, 3))
    for f in flaechen((0, 0, 0), (10, 8, 4)):
        neu.add_face(f, **{"material" if vorn else "back_material": putz})
    neu.save(str(tmp_path / "s.skp"))
    raum = lade_skp(tmp_path / "s.skp", STOFFE)
    assert raum.volumen_m3 == pytest.approx(320)
    assert {f.material for f in raum.flaechen} == {M}


def test_ausgeblendetes_und_ohne_material(tmp_path, neu):
    tag = neu.add_layer("Moebel", hidden=True)
    with neu.add_group("Tisch", layer=tag) as gruppe:
        for f in flaechen((4, 3, 0.5), (6, 5, 1)):
            gruppe.add_face(f)
    with neu.add_group("Hilfe", hidden=True) as gruppe:
        for f in flaechen((1, 1, 1), (2, 2, 2)):
            gruppe.add_face(f)
    for f in flaechen((0, 0, 0), (10, 8, 4)):
        neu.add_face(f)
    neu.save(str(tmp_path / "s.skp"))
    raum = lade_skp(tmp_path / "s.skp", {"": M})
    assert len(raum.flaechen) == 6
    assert raum.volumen_m3 == pytest.approx(320)
    with pytest.raises(ValueError, match="ohne Zuordnung: ''"):
        lade_skp(tmp_path / "s.skp", STOFFE)


def test_fehlerfaelle(tmp_path, monkeypatch):
    with pytest.raises(FileNotFoundError):
        lade_skp(tmp_path / "fehlt.skp", {})
    (tmp_path / "kaputt.skp").write_bytes(b"kein SketchUp" * 50)
    with pytest.raises(ValueError, match="kaputt.skp ist nicht lesbar"):
        lade_skp(tmp_path / "kaputt.skp", {})
    monkeypatch.setitem(sys.modules, "openskp", None)
    with pytest.raises(ImportError, match=r"raumakustik\[skp\]"):
        lade_skp(tmp_path / "kaputt.skp", {})
