# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.luft import Luft

OKTAVEN = 1000.0 * 10 ** (0.3 * np.arange(-4, 4))  # exakte Mitten, 63 Hz bis 8 kHz


def test_schallgeschwindigkeit():
    assert Luft(20).schallgeschwindigkeit_m_s == pytest.approx(343.2)
    assert Luft(0).schallgeschwindigkeit_m_s == pytest.approx(331.3, abs=0.1)


@pytest.mark.parametrize(
    ("temperatur", "feuchte", "soll_db_km"),
    [  # ISO 9613-2, Tabelle 2 (berechnet nach ISO 9613-1), gerundete Werte
        (10, 70, [0.1, 0.4, 1.0, 1.9, 3.7, 9.7, 32.8, 117]),
        (20, 70, [0.1, 0.3, 1.1, 2.8, 5.0, 9.0, 22.9, 76.6]),
        (15, 20, [0.3, 0.6, 1.2, 2.7, 8.2, 28.2, 88.8, 202]),
    ],
)
def test_daempfung_iso_9613(temperatur, feuchte, soll_db_km):
    ist = 1000 * Luft(temperatur, feuchte).daempfung_db_m(OKTAVEN)
    np.testing.assert_allclose(ist, soll_db_km, rtol=0.005, atol=0.051)


def test_ungueltige_feuchte():
    with pytest.raises(ValueError):
        Luft(20, 120)
