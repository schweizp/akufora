# SPDX-License-Identifier: GPL-3.0-or-later
"""FDTD gegen die exakte Loesung im Quader mit absorbierenden Waenden."""

import numpy as np
import pytest
import quadermoden

from raumakustik import Luft, wellenantwort
from raumakustik.fdtd import admittanz_aus_absorption


def test_exakte_loesung_im_grenzfall_harter_waende():
    # Lehrbuch: Moden (n*pi/L)^2, Eigenfunktionen cos, Norm L bzw. L/2
    k = np.array([1.3])
    kappa2, produkt = quadermoden._eine_richtung(4.0, (0.7, 3.1), k, (1e-9, 1e-9), 4)
    n = np.arange(4)
    np.testing.assert_allclose(kappa2[:, 0], (n * np.pi / 4) ** 2, atol=1e-8)
    soll = np.cos(n * np.pi * 0.7 / 4) * np.cos(n * np.pi * 3.1 / 4) / np.array([4, 2, 2, 2])
    np.testing.assert_allclose(produkt[:, 0], soll, atol=1e-7)


def test_streifende_moden_klingen_langsamer_ab():
    # Schwache Daempfung: Energie einer Mode faellt mit 2*c*y*Summe(e/L), je Wandpaar e = 1, wenn
    # die Welle daran entlanglaeuft, sonst 2. Nur Moden mit e = 2 ueberall folgen Sabine.
    y = admittanz_aus_absorption(0.02)
    k = np.array([2.0])
    kappa2, _ = quadermoden._eine_richtung(5.0, (1.0, 2.0), k, (y, y), 3)
    daempfung = kappa2[:, 0].imag / (2 * k[0] * y / 5.0)
    np.testing.assert_allclose(daempfung, [1, 2, 2], rtol=2e-3)


@pytest.mark.parametrize("alpha", [(0.12, 0.12, 0.12, 0.12), (0.05, 0.3, 0.6, 0.02)])
def test_fdtd_mit_absorbierenden_waenden(alpha):
    masse, quelle = (6.0, 4.5, 3.0), (0.9, 1.1, 0.8)
    punkte = [(4.7, 3.2, 1.3), (2.6, 1.9, 2.1)]
    luft = Luft()
    f = np.arange(25, 100, 0.5)
    antwort = wellenantwort(quelle, punkte, quadermoden.raum(masse, alpha), 3.0, 150.0, 20, luft)
    ist = antwort.uebertragung(f)
    for h, punkt in zip(ist, punkte, strict=True):
        soll = quadermoden.uebertragung(masse, quelle, punkt, f, alpha, luft, reichweite=8)
        assert np.linalg.norm(h - soll) < 0.04 * np.linalg.norm(soll)
