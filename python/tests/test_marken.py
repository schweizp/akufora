# SPDX-License-Identifier: GPL-3.0-or-later
"""Nummern statt Namen in Bildern, mit Legende."""

import numpy as np
import pytest

from akufora import Projekt, Quelle, kennung
from akufora.gruppe import LineArray
from akufora.symbol import Symbol


def test_buchstaben():
    assert [kennung.buchstaben(n) for n in (1, 26, 27, 52, 53, 703)] == [
        "A", "Z", "AA", "AZ", "BA", "AAA",
    ]  # fmt: skip
    assert kennung.kennung(12) == "12" and kennung.kennung(3, platz=True) == "C"


def test_bereich():
    assert kennung.bereich([5, 3, 4, 1]) == "1, 3–5"
    assert kennung.bereich([1, 2]) == "1, 2"
    assert kennung.bereich([1, 2, 3], platz=True) == "A–C"
    assert kennung.bereich([1, 3, 5, 7], hoechstens=2) == "1, 3, …"


def test_legende_fasst_hochzaehlende_namen_zusammen():
    namen = ["Links", *(f"Sub {i} (BS30)" for i in range(1, 7)), "Fill 1", "Fill 2", "Rechts"]
    assert kennung.zeilen(dict(enumerate(namen, 1))) == [
        ("1", "Links"), ("2–7", "Sub 1–6 (BS30)"), ("8", "Fill 1"), ("9", "Fill 2"),
        ("10", "Rechts"),
    ]  # fmt: skip
    # Luecke in der Nummer (stumm), Sprung im Namen und zwei verschiedene Zahlen trennen
    assert kennung.zeilen({1: "S 1", 2: "S 2", 4: "S 4"}) == [
        ("1", "S 1"),
        ("2", "S 2"),
        ("4", "S 4"),
    ]
    assert len(kennung.zeilen({1: "S 1", 2: "S 3", 3: "S 5"})) == 3
    assert len(kennung.zeilen({1: "R1 P1", 2: "R1 P2", 3: "R2 P2"})) == 3
    assert kennung.zeilen({}) == []


def test_projekt_nummeriert_quellen_vor_gruppen():
    p = Projekt("P", quellen={n: Quelle((0, i, 3)) for i, n in enumerate("ab")})
    p.gruppen["Array"] = LineArray(Quelle((0, 0, 0)), (0, 0, 6), 0.3, [0, 0])
    p.punkte_m |= {"Mitte": (5, 0, 1), "Hinten": (9, 0, 1)}
    p.schalte_stumm("a")
    assert p.lautsprechernummern() == {"a": 1, "b": 2, "Array": 3}
    assert p.platznummern() == {"Mitte": 1, "Hinten": 2}
    symbole = p._symbole()
    assert symbole["b"].nummer == 2
    assert {symbole[e].nummer for e in p._elemente("Array")} == {3}


@pytest.fixture
def achse():
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    achse = Figure(figsize=(8, 6), dpi=100).add_axes((0.05, 0.05, 0.9, 0.9))
    achse.set_xlim(0, 50)
    achse.set_ylim(0, 38)
    achse.set_aspect("equal")
    return achse


def nummern(achse):
    """Text und Mitte in Punkt je Marke."""
    return {
        t.get_text(): achse.transData.transform(t.xy) * 72 / 100 + t.xyann
        for t in achse.texts if t.get_text()
    }  # fmt: skip


def test_enge_marken_stehen_als_reihe_hinter_den_lautsprechern(achse):
    from akufora.marken import RADIUS_PT, Marke, zeichne_marken

    eng = [
        Marke(((i, f"Sub {i}"),), (30, 10 + 0.4 * i), spitze=(33, 10 + 0.4 * i))
        for i in range(1, 9)
    ]
    allein = Marke(((9, "Delay"),), (10, 30))
    karte = np.array([(32, 0), (50, 0), (50, 38), (32, 38)])
    assert zeichne_marken(achse, [*eng, allein], [karte]) == [*eng, allein]
    mitten = nummern(achse)
    ort = achse.transData.transform((10, 30)) * 0.72
    assert mitten["9"] == pytest.approx(ort)  # die Nummer steht im Punkt
    reihe = np.array([mitten[str(i)] for i in range(1, 9)])
    assert np.ptp(reihe[:, 0]) < 1e-6  # untereinander, in der Folge der Lautsprecher
    assert (np.diff(reihe[:, 1]) >= 2 * RADIUS_PT).all()
    assert reihe[0, 0] < achse.transData.transform((30, 10))[0] * 0.72 - 2 * RADIUS_PT


def test_marken_ausserhalb_fehlen_und_teilen_sich_einen_ort(achse):
    from akufora.marken import Marke, legendenspalten, zeichne_marken

    weg = Marke(((1, "weg"),), (90, 20))
    doppelt = Marke(((2, "Top"), (3, "Fill")), (20, 20))
    platz = Marke(((1, "Reihe 5"),), (40, 20), platz=True)
    da = zeichne_marken(achse, [weg, doppelt, platz])
    assert da == [doppelt, platz] and set(nummern(achse)) == {"2, 3", "A"}
    zeilen = [z for spalte in legendenspalten(da, 400) for z in spalte]
    assert zeilen == [("2", "Top"), ("3", "Fill"), ("A", "Reihe 5")]


def test_legende_kuerzt_und_verteilt_auf_spalten():
    from akufora.marken import NAMENSLAENGE, Marke, legendenspalten

    marken = [Marke(((i, f"{'x' * i} Box"),), (0, 0)) for i in range(1, 60, 3)]
    schmal, breit = legendenspalten(marken, 100), legendenspalten(marken, 900)
    assert len(schmal) == 1 and 2 <= len(breit) <= 5
    assert max(len(name) for s in breit for _, name in s) == NAMENSLAENGE
    assert legendenspalten([], 300) == []


def test_ohne_projekt_zaehlt_die_reihenfolge():
    from akufora.marken import nummern as zaehle

    assert zaehle(["a", "b"], {}) == {"a": 1, "b": 2}
    symbole = {"b": Symbol("Array", nummer=4), "c": Symbol("Array", nummer=4)}
    assert zaehle(["a", "b", "c"], symbole) == {"a": 5, "Array": 4}
