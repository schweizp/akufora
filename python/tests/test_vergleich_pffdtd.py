# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigene FDTD gegen PFFDTD (MIT); laeuft nur, wenn es lokal liegt (validierung/pffdtd.py)."""

import numpy as np
import pytest

from raumakustik import fdtd
from raumakustik.geometrie import Material, quader
from raumakustik.luft import Luft

pffdtd = pytest.importorskip("pffdtd", exc_type=ImportError)

pytestmark = pytest.mark.skipif(pffdtd.ordner() is None, reason="PFFDTD fehlt")


# Bei Frequenzgang rechnen wir die Resonanzen der Wand auf den Zeitschritt um, PFFDTD nicht
@pytest.mark.parametrize(
    ("alpha", "grenze"), [(1e-6, 1e-6), (0.2, 1e-6), (np.linspace(0.35, 0.1, 28), 1e-3)]
)
def test_gleiches_gitter_gleicher_zeitverlauf(alpha, grenze, monkeypatch):
    # Zwei unabhaengige Programme loesen dieselben Gleichungen. Ausgeglichen sind nur der
    # Zeitschritt und eine Vereinfachung von PFFDTD, das an Kanten Wandflaeche weglaesst.
    monkeypatch.setattr(fdtd, "SICHERHEIT", 0.999)
    h, c = 0.125, Luft().schallgeschwindigkeit_m_s
    quelle, punkte = (0.8125, 1.3125, 1.1875), [(2.4375, 1.6875, 1.3125), (2.0625, 0.5625, 0.5625)]
    raum = quader(3, 2.5, 2, Material("Wand", alpha))
    aufloesung = c / 250 / h * 0.999999
    unser = fdtd.wellenantwort(quelle, punkte, raum, 0.5, 250.0, aufloesung, doppelt=True).druck
    fremd = pffdtd.wellenantwort_pffdtd(quelle, punkte, raum, 0.5, h, alle_seiten=True).druck
    schritte = min(unser.shape[1], fremd.shape[1])
    fehler = np.abs(unser[:, :schritte] - fremd[:, :schritte]).max() / np.abs(unser).max()
    assert fehler < grenze
