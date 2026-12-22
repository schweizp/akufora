# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest

from raumakustik import (
    TERZ_MITTENFREQUENZEN,
    absorptionsflaeche,
    nachhallzeit_eyring,
    nachhallzeit_sabine,
    schroeder_frequenz,
)
from raumakustik.baender import exakte_mittenfrequenzen

# Quaderraum 10 x 8 x 4 m, alle Flaechen alpha = 0.2 (gleiche Werte wie im C++-Test)
V = 320.0
S = 304.0


def test_absorptionsflaeche():
    assert absorptionsflaeche([S], [0.2]) == pytest.approx(60.8)


def test_sabine():
    assert nachhallzeit_sabine(V, [S], [0.2]) == pytest.approx(0.161 * 320 / 60.8)


def test_eyring_kuerzer_als_sabine():
    t_eyring = nachhallzeit_eyring(V, [S], [0.2])
    assert t_eyring == pytest.approx(0.161 * 320 / (-304 * math.log(0.8)))
    assert t_eyring < nachhallzeit_sabine(V, [S], [0.2])


def test_schroeder_groesster_saal():
    # Pflichtenheft: 12.000 m^3, 2 s -> rund 26 Hz
    assert schroeder_frequenz(2.0, 12000.0) == pytest.approx(25.82, abs=0.01)


def test_ungueltiger_absorptionsgrad():
    with pytest.raises(ValueError):
        absorptionsflaeche([10.0], [1.2])


def test_terzbaender_passen_zu_nennwerten():
    exakt = exakte_mittenfrequenzen()
    assert len(exakt) == len(TERZ_MITTENFREQUENZEN)
    for e, n in zip(exakt, TERZ_MITTENFREQUENZEN, strict=True):
        assert abs(e - n) / n < 0.03
