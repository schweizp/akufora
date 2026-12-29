# SPDX-License-Identifier: GPL-3.0-or-later
"""Nachbau der Nikolauskapelle ohne die Messdaten: Masse, Orte und Sichtverbindungen."""

import nikolauskapelle as nk
import numpy as np
import pytest
import sti_messung

from akufora.direktschall import Quelle
from akufora.geometrie import Material
from akufora.laufzeit import ankunftszeiten_s
from akufora.sprache import sti

# Zerwas/Kayku, CC BY 4.0
S1, S2, S3 = (-8.14, 12.19, 1.5), (-0.22, 10.42, 1.5), (-0.22, 10.42, 7.44)
R13 = (-7.98, 7.58, 1.7)


@pytest.fixture(scope="module")
def kapelle():
    namen = (nk.STEIN, nk.GLAS, nk.HOLZBANK, nk.HOLZTUER, nk.METALLTUER, nk.BILD)
    return nk.raum({name: Material(name, 0.05, 0.1) for name in namen})


def test_volumen_und_flaechen(kapelle):
    assert kapelle.volumen_m3 == pytest.approx(nk.VOLUMEN_M3, rel=1e-6)
    # Modell der Autoren: 1.933 m2 mit Gewoelben, der Nachbau hat ebene Decken
    assert 1933 * 0.9 < sum(f.flaeche_m2 for f in kapelle.flaechen) < 1933
    metall = sum(f.flaeche_m2 for f in kapelle.flaechen if f.material.name == nk.METALLTUER)
    assert metall == pytest.approx(16.2, abs=0.5)


def test_empore_verdeckt_die_obere_quelle(kapelle):
    assert np.all(kapelle.enthaelt(np.array([S1, S2, S3, R13])))
    zeit = ankunftszeiten_s([Quelle(s) for s in (S1, S2, S3)], [R13], kapelle)[0]
    assert np.isfinite(zeit).tolist() == [True, True, False]


@pytest.mark.skipif(
    not (nk.ordner() and (nk.ordner() / "impulse_responses.zip").exists()),
    reason="Messdaten der Nikolauskapelle fehlen (AKUFORA_DATEN)",
)
def test_sti_der_messung_wie_bei_den_autoren():
    wege = [("S1", "R1"), ("S2", "R4"), ("S3", "R9")]
    iris = sti_messung.iris_sti(nk.ordner())  # 0,57, 0,37 und 0,29
    assert set(iris) == set(nk.WEGE)
    for weg, kurve in nk.messung(nk.ordner(), wege).items():
        assert sti(kurve, gehoer=False)[0][0] == pytest.approx(iris[weg], abs=0.006), weg
