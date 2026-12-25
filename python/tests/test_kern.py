# SPDX-License-Identifier: GPL-3.0-or-later
"""Der Rechenkern in C++ gegen den Python-Prototyp: dieselben Raeume, dieselben Ergebnisse."""

import pickle

import numpy as np
import pytest

from raumakustik import kern
from raumakustik.direktschall import Quelle
from raumakustik.fdtd import Gitter, wellenantwort
from raumakustik.geometrie import Material, Polygon, Raum, Schwinger, extrusion, quader
from raumakustik.raytracing import _naechste_flaeche, energie_zeit_kurve
from raumakustik.spiegelquellen import terzpegel_mit_reflexionen

pytestmark = pytest.mark.skipif(kern.modul is None, reason="Rechenkern ist nicht gebaut")

M = Material("", 0.2, 0.3)
L_FORM = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]


def nur_python(raum: Raum) -> Raum:
    ohne = Raum(raum.flaechen)
    ohne.__dict__["_kern"] = None
    return ohne


def saal(ort=(0, 0, 0)) -> Raum:
    """L-Form mit 60 Bloecken und einer sternfoermigen Platte unter der Decke."""
    rng = np.random.default_rng(3)
    flaechen = list(extrusion(L_FORM, 6, M).flaechen)
    for _ in range(60):
        ecke, masse = rng.uniform([0.2, 0.2, 0], [2.8, 8.8, 4]), rng.uniform(0.05, 0.9, 3)
        flaechen += [Polygon(f.ecken_m[::-1] + ecke, M) for f in quader(*masse, M).flaechen]
    winkel = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    radius = np.where(np.arange(40) % 2, 0.8, 1.7)
    stern = np.column_stack([radius * np.cos(winkel), radius * np.sin(winkel), 0 * winkel])
    flaechen.append(Polygon(stern[::-1] + [7, 2, 5], M))
    return Raum([Polygon(f.ecken_m + ort, M) for f in flaechen])


def bloecke() -> list[Polygon]:
    """Zwoelf freie Quader im Raum von 6 x 5 x 3 m, darunter duenne Platten."""
    flaechen = []
    for i in range(12):
        ecke = np.array([0.4 + 1.4 * (i % 4), 0.5 + 1.5 * (i // 4), 0.3 + 0.1 * i])
        masse = (0.9, 0.05 + 0.07 * i, 1.1)
        flaechen += [Polygon(f.ecken_m[::-1] + ecke, M) for f in quader(*masse, M).flaechen]
    return flaechen


@pytest.mark.parametrize("ort", [(0, 0, 0), (2.6e6, 1.2e6, 400)], ids=["ursprung", "weit_weg"])
def test_geometrie_und_strahlen(ort):
    raum = saal(ort)
    ohne = nur_python(raum)
    assert raum._kern and not ohne._kern
    np.testing.assert_allclose(raum._kern.normalen, raum._normalen, atol=1e-9)
    np.testing.assert_allclose(raum._kern.flaechen_m2, [f.flaeche_m2 for f in raum.flaechen])
    assert raum._kern.volumen_m3 == pytest.approx(raum.volumen_m3)
    rng = np.random.default_rng(4)
    von, nach = rng.uniform([0, 0, 0], [10, 10, 6], (2, 20_000, 3)) + ort
    von[:50], nach[50:100] = raum.flaechen[6].ecken_m[0], raum.flaechen[6].ecken_m[1]
    sicht = raum.freie_sicht(von, nach)
    assert 0.1 < sicht.mean() < 0.9
    np.testing.assert_array_equal(sicht, ohne.freie_sicht(von, nach))
    richtung = nach - von
    richtung /= np.linalg.norm(richtung, axis=1, keepdims=True)
    richtung[-300:] = np.eye(3)[rng.integers(3, size=300)]  # achsparallel
    (nr, weite), (nr_soll, weite_soll) = (_naechste_flaeche(von, richtung, r) for r in (raum, ohne))
    assert len(np.unique(nr)) > 100 and np.any(nr < 0)
    np.testing.assert_array_equal(nr, nr_soll)
    np.testing.assert_allclose(weite, weite_soll, rtol=1e-9)


def test_spiegelquellen_wie_in_python():
    raum = saal()
    q, punkte = [Quelle((8, 2, 1.5))], np.array([[3.5, 7, 1.2], [6, 1, 1.2], [3.5, 9.5, 5]])
    np.testing.assert_allclose(
        terzpegel_mit_reflexionen(q, punkte, raum, 1),
        terzpegel_mit_reflexionen(q, punkte, nur_python(raum), 1), atol=1e-6,
    )  # fmt: skip


@pytest.mark.parametrize("spiegelordnung", [-1, 2])
def test_strahlen_wie_in_python(spiegelordnung):
    # Ohne Streuung entscheidet kein Zufall: dieselben Wege, dieselben Kurven
    alpha = tuple(np.linspace(0.05, 0.5, 28))
    raum = quader(9, 7, 4, Material("", alpha, 0.0))
    quellen = [Quelle((8, 2, 1.5)), Quelle((2, 3, 1.5), verzoegerung_s=0.01)]
    punkte = np.random.default_rng(1).uniform([0.6] * 3, [8.4, 6.4, 3.4], (12, 3))
    mit_kern, soll = (
        energie_zeit_kurve(
            quellen, punkte, r, 3000, spiegelordnung, radius_m=0.5, dauer_s=0.4, blick_m=(0, 3, 1),
            verbuende=[(0, 1)] if spiegelordnung < 0 else None, baender=range(5, 27),
        )
        for r in (raum, nur_python(raum))
    )  # fmt: skip
    assert np.count_nonzero(soll.energie_pa2) > 10_000
    np.testing.assert_allclose(mit_kern.energie_pa2, soll.energie_pa2, rtol=1e-6, atol=1e-15)
    np.testing.assert_allclose(mit_kern.seitlich_pa2, soll.seitlich_pa2, rtol=1e-6, atol=1e-15)


def test_streuung_wie_in_python():
    # Andere Zufallszahlen, im Mittel dieselbe Energie je Zeitabschnitt
    streu = Material("", 0.3, tuple(np.linspace(0.3, 0.7, 28)))
    raum = quader(12, 6, 5, [Material("", 0.1, 0.1)] * 4 + [streu] * 2)
    punkte = [[x, y, z] for x in (4, 7, 10) for y in (1.5, 4.5) for z in (1.5, 3.5)]
    mit_kern, soll = (
        energie_zeit_kurve(
            [Quelle((1.5, 2.5, 2))], punkte, r, 30_000, dauer_s=0.4, blick_m=(0, 3, 1)
        )
        for r in (raum, nur_python(raum))
    )
    for ist, ziel in (
        (mit_kern.energie_pa2, soll.energie_pa2),
        (mit_kern.seitlich_pa2, soll.seitlich_pa2),
    ):
        ist, ziel = (x.sum(axis=0).reshape(4, 100, 28).sum(axis=1) for x in (ist, ziel))
        np.testing.assert_allclose(10 * np.log10(ist / ziel), 0, atol=0.5)
    assert mit_kern.verlorener_anteil == soll.verlorener_anteil == 0


@pytest.mark.parametrize("winkel", [0.0, 0.3])
def test_gitter_wie_in_python(winkel):
    # Freie Bloecke, duenne Platte und gedrehte Waende: Zellanteile und Zuordnung der Wandflaechen
    c, s = np.cos(winkel), np.sin(winkel)
    drehung = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    raum = Raum(
        [
            Polygon(f.ecken_m @ drehung.T, Material(f"M{i}", 0.01 + 0.0015 * i))
            for i, f in enumerate(quader(6, 5, 3, M).flaechen + tuple(bloecke()))
        ]
    )
    ist, soll = (Gitter(r, 0.17, 200.0) for r in (raum, nur_python(raum)))
    np.testing.assert_allclose(ist.volumen, soll.volumen, atol=1e-9)
    np.testing.assert_array_equal(ist.mitte_frei, soll.mitte_frei)
    for achse in range(3):
        np.testing.assert_allclose(ist.offen[achse], soll.offen[achse], atol=1e-9)
        np.testing.assert_allclose(ist.kanal[achse], soll.kanal[achse], atol=1e-9)
    assert len(ist.waende) == len(soll.waende) == 6
    for (_, zellen, leitwert, anteil), (_, *erwartet) in zip(ist.waende, soll.waende, strict=True):
        np.testing.assert_array_equal(zellen, erwartet[0])
        np.testing.assert_allclose(leitwert, erwartet[1], rtol=1e-12)
        np.testing.assert_allclose(anteil, erwartet[2], atol=1e-9)


@pytest.mark.parametrize("doppelt", [False, True])
def test_wellen_wie_in_python(doppelt):
    # Schraege Waende (geschnittene Zellen), Kreise, Schwinger und Dipol, ueber mehrere Abschnitte
    materialien = [
        Material("Holz", tuple(np.linspace(0.3, 0.05, 28)), schwinger=Schwinger(12, 60)),
        Material("Teppich", tuple(np.linspace(0.02, 0.5, 28))),
        Material("Putz", 0.03),
    ]
    flaechen = extrusion([(0, 0), (8, 1), (7, 6), (1, 5)], 3, M).flaechen
    raum = Raum([Polygon(f.ecken_m, materialien[i % 3]) for i, f in enumerate(flaechen)])
    antworten = [
        wellenantwort(
            (2, 2.5, 1.2), [(5, 4, 1.5), (6, 2, 1)], r, 0.3, multipol=[1, 0.5, 0], doppelt=doppelt,
            kerne=3,
        )
        for r in (raum, nur_python(raum))
    ]  # fmt: skip
    ist, soll = (a.druck for a in antworten)
    assert soll.shape[1] > 1100 and np.abs(soll).max() > 1e-4
    np.testing.assert_allclose(ist, soll, atol=(1e-12 if doppelt else 1e-5) * np.abs(soll).max())


def test_raum_bleibt_uebertragbar():
    raum = saal()
    punkte = np.array([[1.0, 1, 1], [9, 1, 1]])
    sicht = raum.freie_sicht(punkte, punkte[::-1])
    np.testing.assert_array_equal(
        pickle.loads(pickle.dumps(raum)).freie_sicht(punkte, punkte[::-1]), sicht
    )


def test_ungueltige_felder():
    k = quader(2, 2, 2, M)._kern
    with pytest.raises(ValueError, match="Form"):
        k.freie_sicht(np.zeros((3, 2)), np.zeros((3, 2)))
    with pytest.raises(ValueError, match="verschieden lang"):
        k.freie_sicht(np.zeros((3, 3)), np.zeros((2, 3)))
    with pytest.raises(IndexError):
        k.enthaelt([6], np.zeros((1, 3)))
    assert len(k.freie_sicht(np.zeros((0, 3)), np.zeros((0, 3)))) == 0
