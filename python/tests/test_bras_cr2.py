# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich mit gemessenen Daten (BRAS CR2); laeuft nur mit RAUMAKUSTIK_DATEN."""

import bras_cr2
import numpy as np
import pytest

ordner = bras_cr2.datenordner()
pytestmark = pytest.mark.skipif(ordner is None, reason="BRAS-Daten fehlen (RAUMAKUSTIK_DATEN)")


@pytest.fixture(scope="module")
def messung():
    return bras_cr2.messung(ordner)


def test_modell():
    raum = bras_cr2.raum(ordner, "initial")
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(145, rel=0.01)


def test_auswertung_der_messung(messung):
    # Unsere Auswertung gegen die von BRAS veroeffentlichten Kennwerte (ITA-Toolbox)
    b = bras_cr2.BAENDER
    for feld, name in (("t20_s", "T20"), ("edt_s", "EDT")):
        soll = bras_cr2.bras_auswertung(ordner, name)[b]
        np.testing.assert_allclose(getattr(messung, feld)[:, b].mean(axis=0), soll, rtol=0.025)
    soll = bras_cr2.bras_auswertung(ordner, "C80")[b]
    np.testing.assert_allclose(messung.c80_db[:, b].mean(axis=0), soll, atol=0.4)


def test_simulation(messung):
    # Regressionstest, kein Genauigkeitsnachweis: Abweichungen siehe docs/validierung.md.
    # Baender 1, 2 und 4 kHz mit den an die Messung angepassten Materialdaten
    baender = slice(17, 24, 3)
    s = bras_cr2.simulation(ordner, "fitted", 1500, baender)
    t_sim, t_mess = (k.t20_s[:, baender].mean(axis=0) for k in (s, messung))
    np.testing.assert_allclose(t_sim, t_mess, rtol=0.15)
    c_sim, c_mess = (k.c80_db[:, baender].mean(axis=0) for k in (s, messung))
    np.testing.assert_allclose(c_sim, c_mess, atol=1.5)
