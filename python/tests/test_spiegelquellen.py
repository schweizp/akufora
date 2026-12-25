# SPDX-License-Identifier: GPL-3.0-or-later
from itertools import product

import numpy as np
import pytest

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.direktschall import P_BEZUG_PA, Quelle, niere, schalldruck, terzpegel
from raumakustik.geometrie import Material, Polygon, Raum, extrusion, quader
from raumakustik.luft import Luft
from raumakustik.spiegelquellen import (
    reflektogramm,
    schalldruck_mit_reflexionen,
    spiegelquellen,
    terzpegel_mit_reflexionen,
)

LUFT = Luft()
C = LUFT.schallgeschwindigkeit_m_s
F = np.array([50.0, 200.0, 1000.0, 4000.0])
HART = Material("hart", 0.0)
L_RAUM = extrusion([(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)], 5, HART)


def platte(material):
    """Quadratische Bodenplatte 2 km x 2 km, wirkt fuer nahe Punkte unendlich."""
    r = 1000
    return Raum([Polygon([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], material)])


def quader_analytisch(masse, alpha, quelle, punkt, ordnung):
    """Allen/Berkley: alpha je Achse als (Wand bei 0, Wand bei L); Pegel 94 dB in 1 m."""
    beta = np.sqrt(1 - np.asarray(alpha))
    summe = np.zeros(len(F), dtype=complex)
    anzahl = 0
    for n in product(range(-ordnung, ordnung + 1), repeat=3):
        for q in product((0, 1), repeat=3):
            n_a, q_a = np.array(n), np.array(q)
            treffer_0, treffer_l = np.abs(n_a - q_a), np.abs(n_a)
            if np.sum(treffer_0 + treffer_l) > ordnung:
                continue
            anzahl += 1
            bild = (1 - 2 * q_a) * quelle + 2 * n_a * masse
            r = np.linalg.norm(bild - punkt)
            faktor = np.prod(beta[:, 0] ** treffer_0 * beta[:, 1] ** treffer_l)
            daempfung = 10 ** (-LUFT.daempfung_db_m(F) * r / 20)
            summe += faktor * daempfung / r * np.exp(-2j * np.pi * F * r / C)
    return P_BEZUG_PA * 10 ** (94 / 20) * summe, anzahl


@pytest.mark.parametrize(("ordnung", "anzahl"), [(0, 1), (1, 7), (2, 25), (3, 63)])
def test_quader_gegen_analytische_loesung(ordnung, anzahl):
    masse = np.array([10.0, 8.0, 4.0])
    alpha = [(0.1, 0.2), (0.3, 0.4), (0.5, 0.6)]
    # Reihenfolge der Quaderflaechen: y=0, x=L, y=B, x=0, Boden, Decke
    raum = quader(*masse, [Material("", a) for a in (0.3, 0.2, 0.4, 0.1, 0.5, 0.6)])
    q = np.array([2.3, 3.1, 1.7])
    punkte = np.random.default_rng(1).uniform([0.1] * 3, masse - 0.1, (20, 3))
    ist = schalldruck_mit_reflexionen([Quelle(q)], punkte, F, raum, ordnung)
    for zeile, punkt in zip(ist, punkte, strict=True):
        soll, n = quader_analytisch(masse, alpha, q, punkt, ordnung)
        assert n == anzahl
        np.testing.assert_allclose(zeile, soll, rtol=1e-9)


def test_wege_genau_durch_kanten_zaehlen_einmal():
    # Quelle und Empfaenger in der Mitte: viele Wege treffen exakt Kanten und Ecken
    masse = np.array([10.0, 8.0, 4.0])
    q, punkt = masse / 2, masse / 2 + [0, 0, 1e-3]
    for ziel in (punkt, masse / 2 + [1.0, 0, 0]):
        ist = schalldruck_mit_reflexionen([Quelle(q)], ziel, F, quader(*masse, HART), 3)
        soll, _ = quader_analytisch(masse, np.zeros((3, 2)), q, ziel, 3)
        np.testing.assert_allclose(ist[0], soll, rtol=1e-9)


def test_geteilte_wand_aendert_nichts():
    # Boden in zwei Haelften; ein Weg trifft genau die gemeinsame Kante bei x = 0
    h1 = Polygon([(-50, -50, 0), (0, -50, 0), (0, 50, 0), (-50, 50, 0)], HART)
    h2 = Polygon([(0, -50, 0), (50, -50, 0), (50, 50, 0), (0, 50, 0)], HART)
    q, punkte = [Quelle((-3, 0, 2))], [[3, 0, 2], [5, 1, 1]]
    np.testing.assert_allclose(
        schalldruck_mit_reflexionen(q, punkte, F, Raum([h1, h2]), 2),
        schalldruck_mit_reflexionen(q, punkte, F, platte(HART), 2),
    )


def test_einzelne_reflexion_an_platte():
    # Wege: direkt 6 m, reflektiert 10 m (3-4-5-Dreieck); alpha + Streuung: 0,5 * 0,5
    ankuenfte = reflektogramm(
        Quelle((0, 0, 4)), [6, 0, 4], platte(Material("", 0.5, streugrad=0.5)), 3
    )
    assert [a.folge for a in ankuenfte] == [(), (0,)]
    daempfung = LUFT.daempfung_db_m(exakte_mittenfrequenzen())
    for a, r, verlust in zip(ankuenfte, (6, 10), (0, 10 * np.log10(0.25)), strict=True):
        assert a.zeit_s == pytest.approx(r / C)
        np.testing.assert_allclose(a.pegel_db, 94 - 20 * np.log10(r) + verlust - r * daempfung)


def test_vollabsorption_ist_direktschall():
    raum = quader(10, 8, 4, Material("", 1.0))
    quellen = [Quelle((2, 3, 2)), Quelle((2, 5, 2), verzoegerung_s=2e-3)]
    punkte = [[7, 3, 1], [5, 6, 2]]
    np.testing.assert_allclose(
        terzpegel_mit_reflexionen(quellen, punkte, raum, 2), terzpegel(quellen, punkte)
    )


def test_material_je_terzband():
    alpha = np.linspace(0, 0.9, 28)
    direkt, reflex = reflektogramm(Quelle((0, 0, 4)), [6, 0, 4], platte(Material("", alpha)), 1)
    ohne = reflektogramm(Quelle((0, 0, 4)), [6, 0, 4], platte(HART), 1)[1]
    np.testing.assert_allclose(reflex.pegel_db - ohne.pegel_db, 10 * np.log10(1 - alpha))


def test_richtcharakteristik_wird_gespiegelt():
    # Niere nach unten: Punkt senkrecht darueber hoert nur die Bodenreflexion, und zwar auf Achse
    q = Quelle((0, 0, 2), elevation_grad=-90, richtcharakteristik=niere)
    ist = schalldruck_mit_reflexionen([q], [0, 0, 5], F, platte(HART), 1)
    soll = schalldruck([Quelle((0, 0, 0))], [0, 0, 7], F)
    np.testing.assert_allclose(ist, soll, rtol=1e-9)


def test_unsymmetrische_richtcharakteristik():
    # Strahlt nur nach links (+y im Quellensystem); Wand y=0 liegt rechts, y=8 links
    def nur_links(richtung, f):
        return np.repeat(np.maximum(richtung[:, 1:2], 0), len(f), axis=1).astype(complex)

    q = Quelle((5, 4, 2), richtcharakteristik=nur_links)
    pegel = {a.folge: a.pegel_db[0] for a in reflektogramm(q, [6, 4, 2], quader(10, 8, 4, HART), 1)}
    assert pegel[(0,)] == -np.inf
    # Weg ueber y=8: 1 m laengs, 8 m quer; Richtungsfaktor 8 / sqrt(65)
    soll = 94 - 10 * np.log10(65) + 20 * np.log10(8 / np.sqrt(65))
    assert pegel[(2,)] == pytest.approx(soll, abs=1e-3)


def test_abschattung_im_l_raum():
    # Direktschall verdeckt; in 1. Ordnung bleibt nur die Wand x=0 (Weg sqrt(11^2 + 4^2) m)
    ankuenfte = reflektogramm(Quelle((8, 2, 2)), [3, 6, 2], L_RAUM, 1)
    assert [a.folge for a in ankuenfte if not a.gebeugt] == [(5,)]
    # Statt des Direktschalls und der Reflexionen an Boden und Decke die um die Ecke gebeugten
    assert ankuenfte[0].gebeugt and ankuenfte[0].folge == ()
    assert {(6,), (7,)} <= {a.folge for a in ankuenfte if a.gebeugt}
    # Ecke bei (4, 4): Weg sqrt(20) + sqrt(5) m
    assert ankuenfte[0].zeit_s == pytest.approx(3 * np.sqrt(5) / C)
    ungebeugt = next(a for a in ankuenfte if not a.gebeugt)
    assert ungebeugt.zeit_s == pytest.approx(np.sqrt(137) / C)
    ohne_reflexion = terzpegel_mit_reflexionen([Quelle((8, 2, 2))], [3, 6, 2], L_RAUM, 0)
    np.testing.assert_allclose(ohne_reflexion[0], ankuenfte[0].pegel_db, atol=1e-6)


def test_reziprozitaet_im_l_raum():
    rng = np.random.default_rng(2)
    a = rng.uniform([0.2, 0.2, 0.2], [3.8, 9.8, 4.8], (10, 3))
    b = rng.uniform([4.2, 0.2, 0.2], [9.8, 3.8, 4.8], (10, 3))
    for x, y in zip(a, b, strict=True):
        hin = schalldruck_mit_reflexionen([Quelle(x)], y, F, L_RAUM, 3)
        zurueck = schalldruck_mit_reflexionen([Quelle(y)], x, F, L_RAUM, 3)
        np.testing.assert_allclose(hin, zurueck, rtol=1e-9)


def test_negative_ordnung():
    with pytest.raises(ValueError):
        spiegelquellen(Quelle((0, 0, 1)), [1, 0, 1], platte(HART), -1)


def gekachelt(raum, n):
    """Derselbe Quader, jede Wand in n x n Rechtecke geteilt."""
    flaechen = []
    for f in raum.flaechen:
        a, b, _, d = f.ecken_m
        for i, j in product(range(n), repeat=2):
            ecken = [
                a + (b - a) * u / n + (d - a) * v / n
                for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            ]
            flaechen.append(Polygon(np.array(ecken), f.material))
    return Raum(flaechen)


def test_viele_flaechen_aendern_nichts():
    # 384 Flaechen: Die Vorauswahl darf keinen Weg verlieren
    ganz = quader(9, 7, 5, [Material("", a) for a in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)])
    quelle, punkte = Quelle((2.13, 3.27, 1.41)), [[6.71, 4.39, 2.23], [0.93, 6.17, 4.11]]
    soll, ist = (spiegelquellen(quelle, punkte, r, 2) for r in (ganz, gekachelt(ganz, 8)))
    orte = [
        sorted(tuple(np.round(s.position_m, 6)) for s in liste if s.sichtbar[0])
        for liste in (soll, ist)
    ]
    assert orte[0] == orte[1] and len(orte[0]) == 25
    pegel = [terzpegel_mit_reflexionen([quelle], punkte, r, 2) for r in (ganz, gekachelt(ganz, 8))]
    np.testing.assert_allclose(*pegel, atol=1e-6)
