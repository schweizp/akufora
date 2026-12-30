# SPDX-License-Identifier: GPL-3.0-or-later
"""Nachhallzeit aus Aufnahmen: Rauschen, das mit bekannter Zeit abklingt."""

import numpy as np
import pytest
from scipy.io import wavfile

from akufora.aufnahme import lies_aufnahme, nachhallzeit, nachhallzeit_aus_dateien, schneide

RATE = 24_000
MITTEN = slice(14, 25)  # 500 Hz bis 5 kHz: genug Schwingungen fuer eine ruhige Kurve


def knall(t60_s, dauer_s=3.0, vorher_s=0.5, grund_db=-70.0, saat=1):
    """Stille mit Grundgeraeusch, dann Rauschen mit exp(-6,91 t / T); Spitze etwa bei 0 dB."""
    zufall = np.random.default_rng(saat)
    n, v = round(dauer_s * RATE), round(vorher_s * RATE)
    klang = zufall.normal(size=n) * np.exp(-3 * np.log(10) * np.arange(n) / RATE / t60_s)
    klang[0] = 5.0
    klang = np.concatenate([np.zeros(v), klang])
    return klang + 10 ** (grund_db / 20) * zufall.normal(size=len(klang))


@pytest.mark.parametrize("t60_s", [0.6, 1.2])
@pytest.mark.parametrize("grund_db", [-90.0, -50.0])
def test_bekannte_nachhallzeit(t60_s, grund_db):
    zeiten = np.array([nachhallzeit(knall(t60_s, grund_db=grund_db, saat=s), RATE) for s in (1, 2)])
    assert np.isfinite(zeiten[:, MITTEN]).all()
    np.testing.assert_allclose(zeiten[:, MITTEN].mean(), t60_s, rtol=0.03)
    np.testing.assert_allclose(zeiten[:, MITTEN].mean(axis=0), t60_s, rtol=0.12)


def test_lautstaerke_ist_gleich():
    klang = knall(0.8)
    np.testing.assert_allclose(
        nachhallzeit(1e4 * klang, RATE)[MITTEN], nachhallzeit(1e-4 * klang, RATE)[MITTEN]
    )


def test_ohne_rauschen_und_mit_stille_am_ende():
    # So liefern Messprogramme Impulsantworten: abgeklungen, dann ausgeblendet und aufgefuellt
    klang = np.round(3000 * knall(0.8, dauer_s=1.0, grund_db=-400))
    klang = np.concatenate([klang, np.zeros(2 * RATE)])
    np.testing.assert_allclose(nachhallzeit(klang, RATE)[MITTEN].mean(), 0.8, rtol=0.03)


def test_ohne_stoerabstand_kein_wert():
    assert np.isnan(nachhallzeit(knall(1.2, grund_db=-20.0), RATE)[MITTEN]).all()


def test_zu_kurze_aufnahme_kein_wert():
    # Nach 0,5 s sind erst 10 dB abgeklungen
    assert np.isnan(nachhallzeit(knall(3.0, dauer_s=0.5), RATE)[MITTEN]).all()


def test_zweites_geraeusch_wird_abgeschnitten():
    beide, zweites = knall(0.6, dauer_s=4.0), round(2.5 * RATE)
    beide[zweites:] += 0.5 * knall(0.6, 2.0, vorher_s=0, grund_db=-200, saat=3)
    assert len(schneide(beide, RATE)) <= zweites
    np.testing.assert_allclose(nachhallzeit(beide, RATE)[MITTEN].mean(), 0.6, rtol=0.05)


def test_dateien_werden_gemittelt(tmp_path):
    pfade = []
    for nr, t60_s in enumerate((0.8, 1.0)):
        klang = knall(t60_s, saat=nr)
        pfade.append(tmp_path / f"{nr}.wav")
        wavfile.write(pfade[-1], RATE, (klang / np.abs(klang).max() * 30_000).astype(np.int16))
    mittel, streuung = nachhallzeit_aus_dateien(pfade)
    np.testing.assert_allclose(mittel[MITTEN].mean(), 0.9, rtol=0.03)
    np.testing.assert_allclose(streuung[MITTEN].mean(), 0.1, atol=0.04)


def test_unlesbare_dateien(tmp_path):
    pfad = tmp_path / "a.wav"
    pfad.write_bytes(b"kein Klang")
    with pytest.raises(ValueError, match="keine lesbare WAV-Datei"):
        lies_aufnahme(pfad)
    wavfile.write(pfad, 8000, np.zeros(800, dtype=np.int16))
    with pytest.raises(ValueError, match="nur Stille"):
        lies_aufnahme(pfad)
    wavfile.write(pfad, 1000, np.ones(61_000, dtype=np.int16))
    with pytest.raises(ValueError, match="länger als 60 Sekunden"):
        lies_aufnahme(pfad)
