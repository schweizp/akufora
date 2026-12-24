# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatterechos: Pegel gegen Spiegelquellen, Umlaeufe im Keil gegen Strahlverfolgung."""

from dataclasses import replace

import numpy as np
import pytest

from raumakustik import (
    Luft,
    Material,
    Projekt,
    Quelle,
    Raum,
    extrusion,
    flatterechos,
    quader,
    reflektogramm,
)
from raumakustik import flatterecho as modul

HART = Material("Beton", 0.02, 0.0)
WEICH = Material("Vorhang", 0.6, 0.6)


def saal(laengswand=HART, gegenueber=None):
    # Reihenfolge: y=0, x=Laenge, y=Breite, x=0, Boden, Decke
    return quader(20, 12, 8, [laengswand, WEICH, gegenueber or laengswand, WEICH, WEICH, WEICH])


def test_paar_mit_abstand_periode_und_flaeche():
    luft = Luft()
    (f,) = flatterechos(saal(), luft)
    assert f.materialien == ("Beton", "Beton")
    assert f.abstand_m == pytest.approx(12)
    assert f.periode_ms == pytest.approx(24e3 / luft.schallgeschwindigkeit_m_s)
    assert f.flaeche_m2 == pytest.approx(160)
    assert f.mitte_m == pytest.approx((10, 6, 4), abs=0.5)
    # 60 dB durch 2 Reflexionen je Umlauf und die Luft
    je_umlauf = -20 * np.log10(0.98) + 24 * float(luft.daempfung_db_m(f.frequenz_hz))
    assert f.nachhallzeit_s == pytest.approx(60 / je_umlauf * f.periode_ms / 1e3, rel=1e-3)
    assert f.nachhallzeit_s > f.raum_nachhallzeit_s


def test_impulse_gegen_spiegelquellen():
    """Impulse nach 1 bis 3 Umlaeufen wie die Spiegelquellen des Programms."""
    schluckend = Material("schluckt alles", 1.0)
    hart = Material("hart", 0.03, 0.05)
    raum = quader(20, 12, 8, [hart, schluckend, hart, schluckend, schluckend, schluckend])
    luft = Luft()
    c = luft.schallgeschwindigkeit_m_s
    ankuenfte = reflektogramm(Quelle((10, 6, 4)), (10, 6.01, 4), raum, ordnung=6, luft=luft)
    formel = modul._impuls_db(
        np.arange(1, 4), 12.0, (0.97 * 0.95) ** 2, float(luft.daempfung_db_m(1000.0))
    )
    for n in (1, 2, 3):
        # Zwei Wege mit 2 n Reflexionen, praktisch 24 n m lang; Quelle 94 dB in 1 m
        pegel = [a.pegel_db[17] for a in ankuenfte if abs(a.zeit_s * c - 24 * n) < 0.1]
        pegel = [x for x in pegel if np.isfinite(x)]
        assert len(pegel) == 2
        summe = 10 * np.log10(sum(10 ** (np.array(pegel) / 10))) - 94
        assert formel[n - 1] == pytest.approx(summe, abs=0.05)


def test_nachhall_im_diffusen_raum():
    """Stark streuender, halliger Raum: Pausenpegel aus dem Ray Tracing wie nach Eyring."""
    material = Material("Diffusor", 0.1, 1.0)
    raum, luft = quader(10, 9, 8, material), Luft()
    c, periode = luft.schallgeschwindigkeit_m_s, 18 / luft.schallgeschwindigkeit_m_s
    pausen = modul._pausen_db(raum, luft, np.array([5, 4.5, 4]), 9.0, 8, 14, 30_000, 0)
    verlust = float(luft.daempfung_db_m(500.0)) * c
    nachhall = 1 / (1 / modul._nachhall_waende(raum)[14] + verlust / 60)
    theorie = modul._nachhall_db(np.arange(1, 9), periode, nachhall, raum.volumen_m3, c)
    assert pausen == pytest.approx(theorie, abs=1.0)


def test_hoerversuch_esselun():
    """Raum aus A. Esselun, HAW Hamburg 2015: Klatschen wird als weniger flatternd bewertet, je
    mehr die parallelen Waende schlucken; bei 0,3 kaum anders als ohne Flatterecho."""
    werte = []
    for alpha in (0.05, 0.15, 0.3, 0.5):  # Bewertung 3,1 / 2,3 / 1,6 / 1,5 (von 1 bis 5)
        wand = Material("Wand", alpha)
        rest = Material("Rest", 0.6 if alpha < 0.5 else 0.5)
        funde = flatterechos(quader(6, 5, 2.4, [wand, rest, wand, rest, rest, rest]), ab_db=-60)
        werte.append(next(f.hervortreten_db for f in funde if abs(f.abstand_m - 5) < 0.01))
    assert werte == sorted(werte, reverse=True)
    assert werte[1] > modul.HOERBAR_DB > werte[2]


@pytest.mark.parametrize(
    "wand",
    [Material("Vorhang 2", 0.8, 0.05), Material("Diffusor", 0.02, 0.5)],
    ids=["absorbierend", "streuend"],
)
def test_eine_behandelte_wand_beseitigt_das_echo(wand):
    assert flatterechos(saal())
    assert not flatterechos(saal(gegenueber=wand))


def test_schraege_wand():
    def keil(grad):
        versatz = 20 * np.tan(np.radians(grad))
        grundriss = [(0, 0), (20, 0), (20, 12 + versatz), (0, 12)]
        return extrusion(grundriss, 8, [HART, WEICH, HART, WEICH, WEICH, WEICH])

    def namen(grad):
        return [f.materialien for f in flatterechos(keil(grad))]

    assert ("Beton", "Beton") in namen(0)
    assert ("Beton", "Beton") not in namen(6)


@pytest.mark.parametrize("neigung_grad", [0.5, 1.0, 2.0])
def test_umlaeufe_im_keil(neigung_grad):
    """Ein Strahl im Keil bleibt etwa so viele Umlaeufe, wie die Naeherung annimmt."""
    breite, abstand, eps = 10.0, 4.0, np.radians(neigung_grad)
    meiste = 0
    for winkel in np.linspace(0, 0.8, 400):  # vom weiten Ende hinein
        x, theta, anzahl = 0.0, winkel, 0
        while 0 <= x <= breite and anzahl < 200:
            weite = abstand - eps * x
            x += weite * np.tan(theta)
            theta -= 2 * eps  # Reflexion an der geneigten Wand
            x += weite * np.tan(theta)
            anzahl += 1
        meiste = max(meiste, anzahl)
    naeherung = 2 * np.sqrt(breite / (2 * abstand * eps))
    assert meiste == pytest.approx(naeherung, rel=0.25)


def test_hindernis_verdeckt_die_wand():
    def quader_innen(x0, x1, y0, y1, h):
        block = quader(x1 - x0, y1 - y0, h, WEICH)
        return [
            replace(f, ecken_m=f.ecken_m[::-1] + np.array([x0, y0, 0.5]), name=f"Block {i}")
            for i, f in enumerate(block.flaechen)
        ]

    frei = flatterechos(saal())[0]
    verdeckt = flatterechos(Raum([*saal().flaechen, *quader_innen(5, 15, 5, 7, 4)]), ab_db=-60)
    paar = next(f for f in verdeckt if f.materialien == ("Beton", "Beton"))
    assert frei.flaeche_m2 - paar.flaeche_m2 == pytest.approx(40, abs=4)


def test_geteilte_wand_ist_ein_paar():
    def flaechen(*xy):
        return extrusion(xy, 8, [HART, HART, WEICH, HART, WEICH, WEICH, WEICH]).flaechen

    teile = flaechen((0, 0), (10, 0), (20, 0), (20, 12), (0, 12))
    teile = [replace(f, name="Wand") if f.material is HART else f for f in teile]
    (f,) = flatterechos(Raum(teile))
    assert f.flaeche_m2 == pytest.approx(160)
    assert f.hervortreten_db == pytest.approx(
        flatterechos(saal())[0].hervortreten_db, abs=2.5
    )  # Zufall des Ray Tracings


def test_projekt_und_fehler():
    projekt = Projekt("Saal", raum=saal())
    assert projekt.flatterechos() == flatterechos(saal(), projekt.luft)
    assert not projekt.flatterechos(ab_db=40)
    with pytest.raises(ValueError, match="brauchen einen Raum"):
        Projekt("Freifeld").flatterechos()
    with pytest.raises(ValueError, match="geschlossene Huelle"):
        flatterechos(Raum(saal().flaechen[:-1]))


def test_report(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from raumakustik import report

    tabellen, zeilen = [], []
    tabelle, text = report._Seiten.tabelle, report._Seiten.text
    monkeypatch.setattr(
        report._Seiten,
        "tabelle",
        lambda s, kopf, z, *a, **k: (tabellen.append((kopf, z)), tabelle(s, kopf, z, *a, **k))[1],
    )
    monkeypatch.setattr(
        report._Seiten, "text", lambda s, t, *a, **k: (zeilen.append(t), text(s, t, *a, **k))[1]
    )
    Projekt("Saal", raum=saal()).erstelle_report(tmp_path / "a.pdf", flatterechos=True)
    (z,) = next(z for kopf, z in tabellen if kopf and "Über Nachhall in dB" in kopf)
    assert z[1] == "12,0" and z[3] == "160"
    Projekt("Saal", raum=saal(WEICH)).erstelle_report(
        tmp_path / "b.pdf", sprache="en", flatterechos=True
    )
    assert "No parallel surfaces with flutter echo found." in zeilen
