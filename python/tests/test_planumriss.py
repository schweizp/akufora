# SPDX-License-Identifier: GPL-3.0-or-later
"""Vom Umriss im Plan zum Grundriss des Saals: Lage, Richtung, Vereinfachen, Fehler."""

import numpy as np
import pytest

from akufora import Planzeichnung, planumriss
from akufora.oberflaeche import bearbeiten

SAAL = np.array([(0, 0), (12, 0), (12, 20), (7, 20), (7, 15), (0, 15)], dtype=float)  # L-Form


def gedreht(ecken, grad, weg=(0, 0)):
    c, s = np.cos(np.radians(grad)), np.sin(np.radians(grad))
    return ecken @ np.array([(c, s), (-s, c)]) + weg


@pytest.mark.parametrize("grad", [0, 37, 90, 200])
@pytest.mark.parametrize("anfang", [0, 4])
def test_lage_und_richtung(grad, anfang):
    """Von oben gesehen gedreht, aber nie gespiegelt; Nullpunkt in der Mitte der Stirnwand."""
    ecken = np.roll(gedreht(SAAL, grad, (3.5e6, 5.6e6)), -anfang, axis=0)
    plan = planumriss.saalplan_aus(ecken, -anfang % 6, 5)
    # Stirnwand ist die Seite von (0, 0) nach (12, 0), im Saal liegt (12, 0) links vom Publikum
    soll = [(0, -6), (20, -6), (20, -1), (15, -1), (15, 6), (0, 6)]
    assert np.array(plan.ecken_m) == pytest.approx(np.array(soll), abs=1e-3)
    assert plan.mitte_m == pytest.approx(0)
    raum = plan.baue(bearbeiten.platzhalter)
    assert raum.pruefe() == [] and raum.volumen_m3 == pytest.approx(5 * 205, rel=1e-4)


def test_stirnwand():
    assert planumriss.stirnwaende(SAAL) == [0, 1, 2, 5]  # nicht die beiden in der Nische
    assert planumriss.rate_stirnwand(SAAL) == 0
    with pytest.raises(ValueError, match="ganze Saal dahinter"):
        planumriss.saalplan_aus(SAAL, 3, 5)


def test_vereinfache():
    winkel = np.linspace(0, np.pi, 200)
    bogen = np.column_stack([10 * np.cos(winkel), 10 * np.sin(winkel)])
    nische = [(-10, -5), (-1, -5), (-1, -5.04), (1, -5.04), (1, -5), (10, -5)]
    ecken = np.concatenate([bogen, nische])
    grob = planumriss.vereinfache(ecken, 0.05)
    assert 10 < len(grob) < 25 and not np.any(np.isclose(grob[:, 1], -5.04))
    assert planumriss.flaeche(grob) == pytest.approx(planumriss.flaeche(ecken), rel=0.01)
    # Punkte mitten auf geraden Waenden fallen immer weg, Ecken nie
    dicht = np.concatenate(
        [np.linspace(a, b, 5)[:-1] for a, b in zip(SAAL, np.roll(SAAL, -1, 0), strict=True)]
    )
    fein = planumriss.vereinfache(np.roll(dicht, 3, axis=0), 0.01)
    assert {tuple(e) for e in fein} == {tuple(e) for e in SAAL}


def test_fehler():
    with pytest.raises(ValueError, match="12.000 × 20.000 m groß"):
        planumriss.saalplan_aus(SAAL * 1000, 0, 5)
    with pytest.raises(ValueError, match="überschneidet sich"):
        planumriss.saalplan_aus(np.array([(0, 0), (9, 9), (9, 0), (0, 5)]), 0, 5)


def test_raten():
    umrisse = [SAAL, SAAL * 0.1, SAAL * 100]
    assert planumriss.rate_umriss(umrisse) == 0
    assert planumriss.rate_umriss([]) is None
    for weite, einheit in ((42_000, 0.001), (42, 1.0), (4200, 0.01)):
        assert planumriss.rate_einheit_m(weite) == einheit


def test_ringe_aus_einzelnen_linien():
    """Durcheinander, teils rueckwaerts und doppelt; eine Abzweigung macht einen Ring unklar."""
    ring = [np.array([a, b]) for a, b in zip(SAAL, np.roll(SAAL, -1, axis=0), strict=True)]
    ring = [ring[i][::-1] if i % 2 else ring[i] for i in (3, 0, 5, 1, 4, 2)]
    zeichnung = Planzeichnung({"A": [*ring, ring[2]], "B": ring[:-1]})
    gefunden = zeichnung.grundrisse(1.0)
    assert set(gefunden) == {"A"} and len(gefunden["A"]) == 1
    assert planumriss.flaeche(gefunden["A"][0]) == pytest.approx(205)
    assert {tuple(e) for e in gefunden["A"][0]} == {tuple(e) for e in SAAL}
    abzweigung = np.array([(12.0, 0), (30, 0)])
    assert Planzeichnung({"A": [*ring, abzweigung]}).grundrisse(1.0) == {}
