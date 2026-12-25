# SPDX-License-Identifier: GPL-3.0-or-later
"""Beugung gegen die exakte Loesung der Halbebene und auf Stetigkeit und Umkehrbarkeit."""

import numpy as np
import pytest
from scipy.special import modfresnelm

from raumakustik.beugung import beugungskoeffizient, beugungswege
from raumakustik.direktschall import Quelle, terzpegel
from raumakustik.geometrie import Material, Polygon, Raum, quader
from raumakustik.laufzeit import ankunftszeiten_s
from raumakustik.luft import Luft
from raumakustik.raytracing import _spiegelenergie, energie_zeit_kurve
from raumakustik.spiegelquellen import (
    _anteile,
    reflektogramm,
    schalldruck_mit_reflexionen,
    terzpegel_mit_reflexionen,
)

HART = Material("", 0.0)
K = np.array([2.0, 10.0, 60.0])  # Wellenzahlen, rund 110 Hz, 550 Hz und 3,3 kHz


def block(x, y, z, stoff=HART):
    """Quader im freien Feld, von aussen beschallt; je Achse von und bis."""
    unten, oben = np.array([x, y, z], dtype=float).T
    innen = quader(*(oben - unten), stoff)
    return Raum([Polygon(f.ecken_m[::-1] + unten, f.material) for f in innen.flaechen])


def druck(raum, s, r, k=K):
    """Betrag der phasenrichtigen Summe aller gebeugten Wege; Punktquelle mit Druck 1 in 1 m."""
    w = beugungswege(raum, s, np.array([r], dtype=float), k)
    erster = np.linalg.norm(w.orte_m[:, 0] - s, axis=1)
    phase = np.exp(-1j * np.outer(erster + w.rest_m, k))
    return np.sum(w.faktor * phase / erster[:, None], axis=0)


@pytest.mark.parametrize("winkel", [10, 100, 200, 239, 241, 300, 359])
def test_halbebene_exakt(winkel):
    # Sommerfeld: ebene Welle unter 60 Grad, Schattengrenze bei 240 Grad
    def fresnel(x):
        ganz = np.sqrt(np.pi) * np.exp(-0.25j * np.pi)
        return modfresnelm(x)[0] if x >= 0 else ganz - modfresnelm(-x)[0]

    k, r, ein, aus = 5.0, 3.0, np.radians(60), np.radians(winkel)
    exakt = geometrisch = 0
    for beta in (aus - ein, aus + ein):
        welle = np.exp(1j * k * r * np.cos(beta))
        exakt += np.exp(0.25j * np.pi) / np.sqrt(np.pi) * welle
        exakt += (fresnel(-np.sqrt(2 * k * r) * np.cos(beta / 2)) - 1) * (
            np.exp(0.25j * np.pi) / np.sqrt(np.pi) * welle
        )
        geometrisch += welle * (beta < np.pi)
    d = beugungskoeffizient(*np.array([[2 * np.pi], [ein], [aus], [r], [1.0]]), np.array([k]))
    ist = geometrisch + d[0, 0] * np.exp(-1j * k * r) / np.sqrt(r)
    assert ist == pytest.approx(exakt, abs=1e-6)


def test_schattengrenze_minus_6_db():
    # Genau auf der Grenze kommt an einer Halbebene der halbe Schalldruck an
    werte = np.array([[2 * np.pi], [np.pi / 2], [1.5 * np.pi], [1.0], [1.0]])
    k = np.array([1e6])  # der reflektierte Anteil ist dann vernachlaessigbar
    d = beugungskoeffizient(*werte, k)[0, 0] / np.sqrt(1.0)
    assert abs(d) == pytest.approx(0.5, abs=1e-3)


def test_wege_um_einen_langen_quader():
    raum = block((-0.5, 0.5), (-50, 50), (-50, 0))
    assert len(raum._beugungskanten.laenge_m) == 12
    s, r = np.array([-4.0, 1, -1]), np.array([[3.0, 3, -2], [3, 3, 9]])
    w = beugungswege(raum, s, r, K)
    assert w.punkt.tolist().count(0) >= 1
    oben = np.flatnonzero((w.punkt == 0) & np.all(np.abs(w.orte_m[:, :, 2]) < 1e-3, axis=1))
    assert len(oben) == 1 and w.zweifach[oben[0]]
    # In die Ebene abgewickelt ist der Weg gerade
    quer = np.hypot(3.5, 1) + 1 + np.hypot(2.5, 2)
    weit = np.linalg.norm(w.orte_m[oben[0], 0] - s) + w.rest_m[oben[0]]
    assert weit == pytest.approx(np.hypot(quer, 2), abs=1e-3)


@pytest.mark.parametrize("dicke", [0.02, 0.3, 2.0])
def test_umkehrbar_und_stetig(dicke):
    raum = block((-dicke / 2, dicke / 2), (-200, 200), (-200, 0))
    s, r = np.array([-4.0, 0, -1]), np.array([3.0, 1, -0.7])
    np.testing.assert_allclose(druck(raum, s, r), druck(raum, r, s), rtol=1e-3)
    # Quelle knapp unter und knapp ueber der Oberseite: gleicher Schalldruck
    unter, ueber = (druck(raum, np.array([-4.0, 0, z]), r) for z in (-1e-3, 1e-3))
    np.testing.assert_allclose(np.abs(unter), np.abs(ueber), rtol=0.02)


def test_duenne_wand_wie_halbebene():
    raum = block((-1e-3, 1e-3), (-200, 200), (-200, 0))
    s, r = np.array([-3.0, 0, -1]), np.array([4.0, 0, -2])
    weit_s, weit_r = np.hypot(3, 1), np.hypot(4, 2)
    ein, aus = np.arctan2(3, 1), 2 * np.pi - np.arctan2(4, 2)
    laenge = weit_s * weit_r / (weit_s + weit_r)
    d = beugungskoeffizient(*np.array([[2 * np.pi], [ein], [aus], [laenge], [1.0]]), K)[0]
    soll = np.abs(d) / np.sqrt(weit_s * weit_r * (weit_s + weit_r))
    np.testing.assert_allclose(np.abs(druck(raum, s, r)), soll, rtol=0.03)


def test_nur_an_verdeckten_plaetzen():
    raum, luft = block((-0.1, 0.1), (-50, 50), (-50, 0)), Luft()
    c = luft.schallgeschwindigkeit_m_s
    q, sicht, schatten = Quelle((-4, 0, -1), verzoegerung_s=0.01), [4, 0, 3], [4, 0, -1]
    frei, um_die_kante = (reflektogramm(q, p, raum, 0) for p in (sicht, schatten))
    assert [a.gebeugt for a in frei] == [False]
    np.testing.assert_allclose(frei[0].pegel_db, terzpegel([q], [sicht])[0], atol=1e-6)
    erste = um_die_kante[0]
    assert erste.gebeugt and erste.folge == () and erste.weg_m.shape == (4, 3)
    laenge = np.linalg.norm(np.diff(erste.weg_m, axis=0), axis=1).sum()
    assert erste.zeit_s == pytest.approx(0.01 + laenge / c)
    # Hinter der Wand leiser als ohne sie, bei hohen Frequenzen staerker
    fehlt = terzpegel([q], [schatten])[0] - erste.pegel_db
    assert np.all(fehlt > 4) and fehlt[26] > fehlt[17] + 6 > fehlt[8] + 9
    # Der Direktschall im Sinn der Delays bleibt verdeckt
    assert np.isnan(ankunftszeiten_s([q], [schatten], raum)[0, 0])
    p = schalldruck_mit_reflexionen([q], [sicht, schatten], 1000.0, raum, 0)
    assert np.all(np.abs(p) > 0)


def test_ray_tracing_enthaelt_die_beugung():
    stoff = Material("", 0.9, 0.0)
    saal = quader(12, 10, 6, stoff)
    wand = block((5.9, 6.1), (0, 10), (0, 3), stoff)
    raum = Raum([*saal.flaechen, *wand.flaechen])
    q, p = Quelle((2, 5, 1.5)), [[10, 5, 1.5]]
    kurve = energie_zeit_kurve([q], p, raum, 500, spiegelordnung=0, dauer_s=0.2)
    wege = reflektogramm(q, p[0], raum, 0)
    assert wege and all(a.gebeugt for a in wege)
    assert kurve.beginn_s[0] == pytest.approx(wege[0].zeit_s)
    schritt = int(wege[0].zeit_s / kurve.aufloesung_s)
    pegel = 10 * np.log10(kurve.energie_pa2[0, schritt] / 4e-10)
    np.testing.assert_allclose(pegel, wege[0].pegel_db, atol=0.2)


@pytest.mark.parametrize("dicke", [0.02, 0.3, 2.0])
@pytest.mark.parametrize("hoehe", [-0.5, 0.3, 1.0])
def test_stetig_ueber_die_schattengrenze(dicke, hoehe):
    raum = block((-dicke / 2, dicke / 2), (-200, 200), (-200, 0))
    z = np.arange(-2, 3, 0.02) + 0.0033
    punkte = np.column_stack([np.full(len(z), 4.0), np.zeros(len(z)), z])
    q = Quelle((-4, 0, hoehe))
    ohne_wand = terzpegel([q], punkte)
    mit_wand = terzpegel_mit_reflexionen([q], punkte, raum, 0) - ohne_wand
    sicht = np.isfinite(ankunftszeiten_s([q], punkte, raum)[:, 0])
    assert 0 < sicht.argmax() < len(z) and np.all(np.diff(sicht.astype(int)) >= 0)
    # Vorher sprang der Pegel an der Grenze um 5 bis 8 dB
    assert np.abs(np.diff(mit_wand[:, 5:27], axis=0)).max() < 1.0
    assert np.all((mit_wand[sicht.argmax(), 14:27] > -8) & (mit_wand[sicht.argmax(), 14:27] < -2.5))
    # Hoeher schwankt er wie an jeder Kante um rund 1 dB, dann bleibt der Direktschall allein
    np.testing.assert_allclose(mit_wand[-1, 14:], 0, atol=1.5)
    np.testing.assert_allclose(mit_wand[-1, 23:], 0, atol=0.05)
    # Das Ray Tracing rechnet Direktschall und Beugung ebenso phasenrichtig zusammen
    energie = sum(e for e, *_ in _spiegelenergie([q], punkte, raum, 0, Luft()))
    np.testing.assert_allclose(10 * np.log10(energie / 4e-10), mit_wand + ohne_wand, atol=1e-6)


def boden(alpha=0.0):
    return Polygon(
        [(-60, -300, 0), (60, -300, 0), (60, 300, 0), (-60, 300, 0)], Material("", alpha), "Boden"
    )


def test_reflexion_am_boden_wie_spiegelbild():
    # Harter Boden wirkt wie das Spiegelbild von Wand, Quelle und Platz unter dem Boden
    wand = block((-0.4, 0.4), (-200, 200), (0, 2))
    flaechen = [f for f in wand.flaechen if f.normale[2] > -0.5]
    raum = Raum([*flaechen, boden()])
    gespiegelt = block((-0.4, 0.4), (-200, 200), (-2, 2))
    s, r = np.array([-4.0, 1, 0.7]), np.array([[3.0, 3, 1.2]])
    w = beugungswege(raum, s, r, K, ordnung=2)
    b = len(flaechen)
    assert {(-1, -1), (b, -1), (-1, b), (b, b)} == set(zip(w.vor, w.nach, strict=True))
    unten = np.where(w.vor[:, None] == b, w.orte_m[:, 0] * [1, 1, -1], w.orte_m[:, 0])
    erster = np.linalg.norm(unten - s, axis=1)
    phase = np.exp(-1j * np.outer(erster + w.rest_m, K))
    ist = np.sum(w.faktor * phase / erster[:, None], axis=0)
    soll = druck(gespiegelt, s, r[0]) + druck(gespiegelt, s * [1, 1, -1], r[0])
    np.testing.assert_allclose(ist, soll, rtol=1e-9)
    # Ohne und mit einer Reflexion ist es die Teilmenge der Wege
    einmal = beugungswege(raum, s, r, K, ordnung=1)
    assert {(-1, -1), (b, -1), (-1, b)} == set(zip(einmal.vor, einmal.nach, strict=True))
    assert np.all(beugungswege(raum, s, r, K).vor == -1)


def test_gebeugte_reflexion_absorption_und_weg():
    wand = block((-0.4, 0.4), (-200, 200), (0, 2))
    flaechen = [f for f in wand.flaechen if f.normale[2] > -0.5]
    q, platz = Quelle((-4, 1, 0.7)), [3, 3, 1.2]
    # Die ersten vier laufen ueber die Wand, die uebrigen weit um ihre Enden
    hart, weich = (reflektogramm(q, platz, Raum([*flaechen, boden(a)]), 2)[:4] for a in (0.0, 0.75))
    assert len(hart) == len(weich) == 4 and all(a.gebeugt for a in hart)
    for a, w in zip(hart, weich, strict=True):
        # 75 % Absorption halbieren den Schalldruck je Reflexion
        halb = 20 * np.log10(0.5) * len(a.folge)
        np.testing.assert_allclose(w.pegel_db - a.pegel_db, halb, atol=1e-9)
        laenge = np.sum(np.linalg.norm(np.diff(a.weg_m, axis=0), axis=1))
        assert laenge / Luft().schallgeschwindigkeit_m_s == pytest.approx(a.zeit_s)
        am_boden = np.abs(a.weg_m[:, 2]) < 1e-9
        assert am_boden.sum() == len(a.folge)


def test_stetig_an_schwebender_wand():
    # Knapp ueber der Wand liegt der Platz fuer ihre Unterkanten weiter im Schatten
    raum = block((4, 4.2), (-20, 20), (1, 2))
    z = np.arange(0.3, 6, 0.02)
    assert np.any(np.abs(z - 5) < 1e-9)  # genau auf der Schattengrenze der Oberkante
    punkte = np.column_stack([np.full(len(z), 8.0), np.zeros(len(z)), z])
    p = np.abs(schalldruck_mit_reflexionen([Quelle((0, 0, -1))], punkte, [125, 500, 2000], raum, 0))
    assert np.abs(np.diff(20 * np.log10(p), axis=0)).max() < 2.0


def test_verdeckte_reflexion_ist_stetig():
    # Dieselbe Wand, aber der Schall kommt ueber den Boden
    raum = Raum([*block((4, 4.2), (-20, 20), (1, 2)).flaechen, boden()])
    z = np.arange(4.5, 5.5, 0.02) + 0.003
    punkte = np.column_stack([np.full(len(z), 8.0), np.zeros(len(z)), z])
    f = np.array([125.0, 500, 2000])
    faelle = _anteile(Quelle((0, 0, 1)), punkte, raum, 1, f, Luft())
    # Wege, die erst nach der Beugung am Boden reflektieren, haben hier ueber 1 m Umweg und zaehlen
    # nur im Schatten
    unten = [(a, t) for w, a, t in faelle if w.folge == (6,) and getattr(w, "vorher", 1)]
    p = np.abs(sum(a * np.exp(-2j * np.pi * np.outer(t, f)) for a, t in unten))
    assert np.abs(np.diff(20 * np.log10(p), axis=0)).max() < 1.0
