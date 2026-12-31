# SPDX-License-Identifier: GPL-3.0-or-later
"""Hinweis auf ungleichmaessigen Nachhall."""

import dataclasses

import numpy as np
import pytest

from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum, quader
from akufora.gleichmaessigkeit import ebenenverhaeltnis, nachhallhinweis
from akufora.projekt import Projekt
from akufora.statistik import nachhallzeit_eyring
from akufora.texte import textsprache


def halle(masse, boden, decke, stirn, seite, drehung_grad=0.0) -> Raum:
    """Quader mit Absorptionsgraden; stirn: Waende quer zur Laenge x, seite: quer zu y."""
    c, s = np.cos(np.radians(drehung_grad)), np.sin(np.radians(drehung_grad))
    flaechen = []
    for f in quader(*masse, Material("x", 0.1)).flaechen:
        x, _, z = np.round(f.normale)
        a = (boden if z > 0 else decke) if z else (stirn if x else seite)
        ecken = f.ecken_m @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        neu = dataclasses.replace(f, ecken_m=ecken, material=Material(f"a{a}", a, streugrad=0.1))
        flaechen.append(neu)
    return Raum(flaechen)


def test_wuerfel_mit_gleichen_flaechen():
    """Im Raum S / (4 V) = 6 / 4a, in der Ebene U / (pi A) = 4 / (pi a), je mal -ln(1 - alpha)."""
    raum = halle((7, 7, 7), 0.3, 0.3, 0.3, 0.3)
    assert ebenenverhaeltnis(raum) == pytest.approx(3 * np.pi / 8)
    assert nachhallhinweis(raum) is None


@pytest.mark.parametrize("drehung_grad", [0, 30])
def test_nur_die_decke_daempft(drehung_grad):
    """25 x 16 x 8 m von Hand: Raum -ln(1 - 407,8/1456) 1456/(4 V), Ebene -ln(0,95) 82/(pi A)."""
    raum = halle((25, 16, 8), 0.05, 0.9, 0.05, 0.05, drehung_grad)
    mittel = (400 * 0.9 + 1056 * 0.05) / 1456
    soll = (-np.log(1 - mittel) * 1456 / 12800) / (-np.log(0.95) * 82 / (400 * np.pi))
    assert ebenenverhaeltnis(raum) == pytest.approx(soll, rel=1e-6)
    hinweis = nachhallhinweis(raum)
    assert "vor allem die Decke" in hinweis.text and "nach Eyring" not in hinweis.text
    with textsprache("en"):
        assert "Mainly the ceiling" in nachhallhinweis(raum).text


@pytest.mark.parametrize(
    "masse, alpha, grund",
    [
        ((25, 16, 8), (0.7, 0.05, 0.05, 0.05), "der Boden"),
        ((25, 16, 8), (0.7, 0.6, 0.05, 0.05), "Boden und Decke"),
        ((25, 16, 8), (0.05, 0.05, 0.05, 0.8), "gegenüberliegenden"),
        ((60, 45, 5), (0.2, 0.2, 0.2, 0.2), "sehr niedrig"),
        ((60, 4, 20), (0.2, 0.2, 0.2, 0.2), "sehr schmal"),
        ((25, 16, 8), (0.25, 0.25, 0.25, 0.25), None),
        ((25, 16, 8), (0.6, 0.4, 0.3, 0.3), None),
    ],
)
def test_grund(masse, alpha, grund):
    hinweis = nachhallhinweis(halle(masse, *alpha))
    assert hinweis is None if grund is None else grund in hinweis.grund


def test_vergleich_mit_eyring():
    raum = halle((10, 8, 5), 0.2, 0.2, 0.2, 0.2)
    trocken = nachhallzeit_eyring(400, [340], [0.2])
    assert nachhallhinweis(raum, t30_s=1.4 * trocken) is None
    hinweis = nachhallhinweis(raum, t30_s=1.6 * trocken)
    assert hinweis.eyring_s == pytest.approx(trocken, rel=0.03)  # etwas Luftdaempfung
    assert "Nebenraum" in hinweis.text and "nach Eyring" in hinweis.text
    assert nachhallhinweis(raum, t30_s=float("nan")) is None


def test_ohne_absorption_und_ohne_huelle():
    assert nachhallhinweis(halle((10, 8, 5), 0, 0, 0, 0)) is None
    offen = Projekt("offen", Raum(halle((10, 8, 5), 0.05, 0.9, 0.05, 0.05).flaechen[1:]))
    assert offen.nachhallhinweis() is None
    assert Projekt("leer").nachhallhinweis() is None


def test_im_projekt():
    raum = halle((12, 9, 4), 0.05, 0.9, 0.05, 0.05)
    p = Projekt("Saal", raum, {"L": Quelle((2, 4, 2))}, {"A": (8, 5, 1.2), "B": (9, 3, 1.2)})
    assert p.nachhallhinweis().t30_s is None
    p.berechne("N", strahlen=2000, radius_m=0.8, dauer_s=2.0)
    hinweis = p.nachhallhinweis("N")
    assert hinweis.t30_s > 1.5 * hinweis.eyring_s
    p.raum = halle((12, 9, 4), 0.05, 0.5, 0.05, 0.05)
    assert p.nachhallhinweis("N") is None  # veraltet
