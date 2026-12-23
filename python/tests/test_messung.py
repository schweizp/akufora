# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.kennwerte import kennwerte
from raumakustik.messung import kurve_aus_impulsantworten

FS = 24000


@pytest.mark.parametrize("rauschen_db", [-np.inf, -45])
def test_abklingendes_rauschen(rauschen_db):
    # Rauschen mit bekannter Nachhallzeit, dazu Grundrauschen; Mittel ueber 80 Realisierungen
    t60, beginn = 1.2, 0.05
    rng = np.random.default_rng(1)
    zeit = np.arange(int(2.5 * FS)) / FS
    h = rng.normal(size=(80, len(zeit))) * 10 ** (-3 * (zeit - beginn) / t60) * (zeit >= beginn)
    h += rng.normal(size=h.shape) * 10 ** (rauschen_db / 20)
    kurve = kurve_aus_impulsantworten(h, FS)
    np.testing.assert_allclose(kurve.beginn_s, beginn, atol=1e-3)
    k = kennwerte(kurve)
    baender = slice(11, 27)  # 250 Hz bis 8 kHz
    np.testing.assert_allclose(k.t20_s[:, baender].mean(axis=0), t60, rtol=0.05)
    a = 6 * np.log(10) / t60
    c80 = 10 * np.log10(np.exp(a * 0.08) - 1)
    np.testing.assert_allclose(k.c80_db[:, baender].mean(axis=0), c80, atol=0.5)


def test_baender_oberhalb_der_abtastrate():
    kurve = kurve_aus_impulsantworten([np.eye(1, 8000)[0]], 8000)
    assert np.all(kurve.energie_pa2[:, :, -5:] == 0)
    assert np.all(kurve.energie_pa2[:, :, 17].sum(axis=1) > 0)


def test_direktschall_zaehlt_ganz():
    """Direktschall und Nachhall mit bekanntem C80.

    Das laufzeitfreie Filter verteilt den Direktschall symmetrisch um den Beginn. Wer dort
    abschneidet, verliert seine halbe Energie und erhaelt hier rund 1 dB zu wenig.
    """
    t60, beginn = 2.0, 0.03
    rng = np.random.default_rng(0)
    n0 = int(beginn * FS)
    zeit = np.arange(int(2.6 * FS)) / FS
    h = np.zeros((80, n0 + len(zeit)))
    h[:, n0:] = rng.normal(size=(80, len(zeit))) * 10 ** (-3 * zeit / t60)
    nachhall = 10 ** (-6 * zeit / t60)  # erwartete Energie je Abtastwert
    direkt = 0.3 * nachhall.sum()
    h[:, n0] = np.sqrt(direkt)
    grenze = int(0.08 * FS)
    c80 = 10 * np.log10((direkt + nachhall[:grenze].sum()) / nachhall[grenze:].sum())
    werte = kennwerte(kurve_aus_impulsantworten(h, FS)).c80_db[:, 11:27]
    np.testing.assert_allclose(werte.mean(axis=0), c80, atol=0.3)
