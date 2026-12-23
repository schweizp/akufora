# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.kennwerte import kennwerte
from raumakustik.raytracing import EnergieZeitKurve

DT = 1e-3


def kurve(energie, beginn_s=0.0):
    """Gleiche Kurve in allen 28 Baendern an einem Punkt."""
    feld = np.repeat(np.asarray(energie, dtype=float)[None, :, None], 28, axis=2)
    return EnergieZeitKurve(feld, DT, np.array([beginn_s]), 0.0)


def abklingen(t60_s, dauer_s):
    """Exakt integrierte Energie eines exponentiellen Abklingvorgangs je Zeitschritt."""
    raender = np.arange(round(dauer_s / DT) + 1) * DT
    return -np.diff(10 ** (-6 * raender / t60_s))


@pytest.mark.parametrize("vorlauf", [0, 37])
def test_exponentielles_abklingen(vorlauf):
    t60 = 2.0
    k = kennwerte(kurve(np.concatenate([np.zeros(vorlauf), abklingen(t60, 4.0)]), vorlauf * DT))
    for wert in (k.t20_s, k.t30_s, k.edt_s):
        np.testing.assert_allclose(wert, t60, rtol=1e-3)
    a = 6 * np.log(10) / t60  # Abklingkonstante der Energie in 1/s
    np.testing.assert_allclose(k.c80_db, 10 * np.log10(np.exp(a * 0.08) - 1), atol=1e-3)
    np.testing.assert_allclose(k.c50_db, 10 * np.log10(np.exp(a * 0.05) - 1), atol=1e-3)
    np.testing.assert_allclose(k.d50, 1 - np.exp(-a * 0.05), atol=1e-4)
    np.testing.assert_allclose(k.ts_s, 1 / a, atol=1e-4)


def test_doppelte_steigung():
    # Schnelles, lautes und langsames, leises Abklingen: EDT folgt dem schnellen Teil
    k = kennwerte(kurve(abklingen(0.5, 6) + 5e-3 * abklingen(3.0, 6)))
    assert k.edt_s[0, 0] == pytest.approx(0.5, rel=0.05)
    assert k.t30_s[0, 0] > 1.2 * k.edt_s[0, 0]


def test_zu_kurze_kurve_ist_nicht_auswertbar():
    k = kennwerte(kurve(abklingen(2.0, 1.2)))  # endet bei -36 dB
    assert np.isnan(k.t30_s).all()
    np.testing.assert_allclose(k.t20_s, 2.0, rtol=0.02)
    assert np.isnan(kennwerte(kurve(np.ones(1000))).t20_s).all()  # Rauschen


def test_ohne_schall():
    k = kennwerte(kurve(np.zeros(1000), np.inf))
    assert np.isnan(k.t30_s).all() and np.isnan(k.c80_db).all()
