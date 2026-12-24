# SPDX-License-Identifier: GPL-3.0-or-later
import sys

import numpy as np
import pytest

from raumakustik import Dach, Material, Saal, quader, rechteck

pytest.importorskip("manifold3d")

B, W, D = Material("Boden", 0.1), Material("Wand", 0.2), Material("Decke", 0.3)
H, S = Material("Holz", 0.4), Material("Stoff", 0.6)


def saal(hoehe=6.0, grundriss=None):
    return Saal(rechteck(0, 0, 20, 12) if grundriss is None else grundriss, hoehe, B, W, D)


def inhalt(raum, text):
    """Flaeche in m^2 nach Material oder Anfang des Namens."""
    if isinstance(text, Material):
        return sum(f.flaeche_m2 for f in raum.flaechen if f.material is text)
    return sum(f.flaeche_m2 for f in raum.flaechen if f.name.startswith(text))


def test_quader_wie_bisher():
    raum, soll = saal().raum(), quader(20, 12, 6, [W, W, W, W, B, D])
    assert raum.volumen_m3 == pytest.approx(soll.volumen_m3)
    assert {
        f.name.removeprefix("Saal "): (f.material, round(f.flaeche_m2, 9)) for f in raum.flaechen
    } == {f.name: (f.material, round(f.flaeche_m2, 9)) for f in soll.flaechen}
    for f in raum.flaechen:
        g = next(g for g in soll.flaechen if f.name.endswith(g.name))
        np.testing.assert_allclose(f.normale, g.normale, atol=1e-12)


def test_material_je_wand_und_konkaver_grundriss():
    l_form = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    raum = Saal(l_form, 3, B, [W, W, W, W, W, S], D).raum()
    assert raum.volumen_m3 == pytest.approx(64 * 3)
    assert inhalt(raum, S) == pytest.approx(30)
    assert inhalt(raum, "Saal Wand 3") == pytest.approx(18)
    assert len(raum.flaechen) == 8


def test_satteldach_und_pultdach():
    raum = saal(Dach(4, 7)).raum()  # First laengs x, quer dazu 12 m
    assert raum.volumen_m3 == pytest.approx(20 * 12 * 5.5)
    assert inhalt(raum, D) == pytest.approx(2 * 20 * np.hypot(6, 3))
    assert inhalt(raum, "Saal Wand 1") == pytest.approx(80)
    assert inhalt(raum, "Saal Wand 2") == pytest.approx(12 * 5.5)
    pult = saal(Dach(4, 7, richtung_grad=0, sattel=False)).raum()
    assert pult.volumen_m3 == pytest.approx(20 * 12 * 5.5)
    assert inhalt(pult, D) == pytest.approx(12 * np.hypot(20, 3))
    assert inhalt(pult, "Saal Wand 4") == pytest.approx(48)  # x = 0: Traufe
    assert inhalt(pult, "Saal Wand 2") == pytest.approx(84)


def test_gedrehter_saal():
    plan = rechteck(3, -2, 20, 12, drehung_grad=30)
    bau = saal(Dach(4, 7, richtung_grad=120), plan)
    bau.stuetze("S", plan.mean(axis=0) + [2, 1], 0.5, H)
    raum = bau.raum()
    assert inhalt(raum, D) == pytest.approx(40 * np.hypot(6, 3) - 0.25 * np.hypot(6, 3) / 6)
    assert inhalt(raum, "Saal Wand 1") == pytest.approx(80)


def test_buehne_tribuene_und_rang():
    bau = saal()
    bau.buehne(rechteck(0, 2, 4, 8), 1.0, H)
    bau.koerper("Tribuene", rechteck(14, 0, 6, 12), 0, (0, 2), H, oben=S)
    bau.rang("Rang", rechteck(15, 0, 5, 12), (3, 4), 0.3, H, boden=B, bruestung_m=0.9)
    raum = bau.raum()
    platte = 5 * 12 * 0.3
    # Die Bruestung ragt 0,9 m ueber die Vorderkante; dahinter steigt die Platte an
    bruestung = 12 * (0.1 * 0.9 - 0.1**2 * 0.2 / 2)
    assert raum.volumen_m3 == pytest.approx(1440 - 32 - 72 - platte - bruestung)
    assert inhalt(raum, "Buehne Oberseite") == pytest.approx(32)
    assert inhalt(raum, "Buehne Seite") == pytest.approx(8 + 4 + 4)  # eine Seite an der Wand
    assert inhalt(raum, S) == pytest.approx(12 * np.hypot(6, 2))
    assert inhalt(raum, "Rang Unterseite") == pytest.approx(12 * np.hypot(5, 1))
    assert inhalt(raum, "Rang Oberseite") == pytest.approx(12 * np.hypot(5, 1) * 0.98)
    assert inhalt(raum, "Saal Boden") == pytest.approx(240 - 32 - 72)
    oben = next(f for f in raum.flaechen if f.name == "Rang Oberseite")
    assert oben.normale[2] > 0 and oben.normale[0] < 0


def test_stuetzen():
    bau = saal(Dach(4, 7))
    bau.stuetze("Eckig", (5, 6), 0.4, H)
    bau.stuetze("Rund", (10, 3), 0.6, S, rund=True)
    bau.stuetze("Stummel", (15, 6), 0.5, H, unten_m=1, oben_m=2)
    raum = bau.raum()
    eckig = 0.16 * 7 - 0.4 * 0.4 * 0.1 * 0.5  # Dach faellt bis 0,2 m neben dem First um 10 cm
    rund = np.pi * 0.09 * 5.5
    assert raum.volumen_m3 == pytest.approx(1320 - eckig - rund - 0.25)
    assert not raum.enthaelt(np.array([[5, 6, 3], [10, 3, 3], [15, 6, 1.5]])).any()


def test_buehnenhaus_hinter_portal_und_graben():
    bau = saal()
    bau.anbau("Portal", rechteck(-0.3, 2, 0.3, 8), 5)
    bau.anbau("Buehnenhaus", rechteck(-10.3, -1, 10, 14), 12, waende=S)
    bau.anbau("Graben", rechteck(1, 2, 3, 8), 2, unten_m=-2)
    raum = bau.raum()
    assert raum.volumen_m3 == pytest.approx(1440 + 0.3 * 40 + 1680 + 48)
    assert inhalt(raum, "Saal Wand 4") == pytest.approx(72 - 40)
    assert inhalt(raum, S) == pytest.approx(48 * 12 - 40)
    assert inhalt(raum, "Graben Boden") == pytest.approx(24)
    assert inhalt(raum, "Graben Decke") == 0
    assert inhalt(raum, "Saal Boden") == pytest.approx(240 - 24)
    bau.anbau("Foyer", rechteck(30, 0, 5, 5), 3)
    with pytest.raises(ValueError, match="beruehrt keinen anderen"):
        bau.raum()


def test_felder():
    bau = saal()
    bau.wandfeld("Vorhang", 1, 2, 8, 0, 4, S)
    bau.wandfeld("Tuer", 1, 3, 4, 0, 2, H)  # liegt vor dem Vorhang
    winkel = [(5, 2), (15, 2), (15, 10), (12, 10), (12, 4), (5, 4)]
    bau.bodenfeld("Publikum", winkel, S)
    bau.bodenfeld("Segel", rechteck(5, 5, 2, 2), H, seite="Decke")
    bau.buehne(rechteck(0, 2, 4, 8), 1.0, W)
    bau.bodenfeld("Teppich", rechteck(-1, 3, 3, 2), S, teil="Buehne")
    bau.wandfeld("Blende", 2, 1, 7, 0.2, 0.8, H, teil="Buehne")
    raum = bau.raum()
    soll = {"Vorhang": 22, "Tuer": 2, "Saal Wand 1": 96, "Publikum": 20 + 18,
            "Saal Boden": 240 - 38 - 32, "Segel": 4, "Saal Decke": 236, "Teppich": 4,
            "Buehne Oberseite": 28, "Blende": 3.6, "Buehne Seite 2": 4.4}  # fmt: skip
    assert {n: inhalt(raum, n) for n in soll} == pytest.approx(soll)
    assert raum.volumen_m3 == pytest.approx(1440 - 32)


def test_abgetrennter_teil():
    bau = saal()
    bau.koerper("Trennwand", rechteck(15, -1, 0.2, 14), 0, 10, W)
    with pytest.warns(UserWarning, match="trennen 345.6 m3"):
        assert bau.raum().volumen_m3 == pytest.approx(15 * 72)


def test_fehler(monkeypatch):
    bau = saal()
    plan = rechteck(1, 1, 2, 2)
    with pytest.raises(ValueError, match="gegen den Uhrzeigersinn"):
        Saal(plan[::-1], 3, B, W, D)
    with pytest.raises(ValueError, match="ueberschneidet sich"):
        bau.buehne([(0, 0), (4, 0), (1, 3), (3, 3)], 1, H)
    with pytest.raises(ValueError, match="mindestens 3 Ecken"):
        bau.buehne([(0, 0), (4, 0)], 1, H)
    with pytest.raises(ValueError, match="4 Waende, aber 2"):
        Saal(plan, 3, B, [W, W], D)
    with pytest.raises(ValueError, match="Hoehe muss"):
        Saal(plan, 0, B, W, D)
    with pytest.raises(ValueError, match="hoeher liegen"):
        Dach(5, 5)
    with pytest.raises(ValueError, match="ueber der Unterseite"):
        bau.koerper("K", plan, 2, 1, H)
    bau.buehne(plan, 1, H)
    with pytest.raises(ValueError, match="gibt es schon"):
        bau.buehne(plan, 1, H)
    with pytest.raises(ValueError, match="Waende 1 bis 4"):
        bau.wandfeld("F", 5, 0, 1, 0, 1, S)
    with pytest.raises(ValueError, match="20.00 m lange Wand"):
        bau.wandfeld("F", 1, 0, 21, 0, 1, S)
    with pytest.raises(ValueError, match="'Rang' gibt es nicht"):
        bau.bodenfeld("F", plan, S, teil="Rang")
    with pytest.raises(ValueError, match="keine Seite 'Decke'"):
        bau.bodenfeld("F", plan, S, teil="Buehne", seite="Decke")
    bau.bodenfeld("Daneben", rechteck(50, 0, 1, 1), S)
    with pytest.raises(ValueError, match="'Daneben' liegt nicht auf 'Saal Boden'"):
        bau.raum()
    voll = Saal(plan, 3, B, W, D)
    voll.koerper("Klotz", rechteck(0, 0, 9, 9), -1, 9, H)
    with pytest.raises(ValueError, match="ganz aus"):
        voll.raum()
    with pytest.raises(ValueError, match="eigene Wandmaterialien"):
        Saal(plan, 3, B, [W] * 4, D).anbau("A", rechteck(3, 1, 1, 1), 2)
    monkeypatch.setitem(sys.modules, "manifold3d", None)
    with pytest.raises(ImportError, match=r"raumakustik\[baukasten\]"):
        saal()
