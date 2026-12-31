# SPDX-License-Identifier: GPL-3.0-or-later
"""IACC an bekannten Faellen: gleiche, verschobene, unabhaengige Signale und Diffusfeld."""

import numpy as np
import pytest

from akufora.direktschall import Quelle
from akufora.geometrie import Material, quader
from akufora.iacc import OKTAVEN_HZ, _Raumklang, iacc_aus_anteilen
from akufora.projekt import Projekt, lade_projekt

RATE = 48_000
C = 343.2
ABSTAND_M = 0.175


class ZweiMikrofone:
    """Zwei Punkte im freien Feld statt eines Kopfs."""

    def ohrgang(self, richtung, laenge, rate_hz):
        omega = 2 * np.pi * np.fft.rfftfreq(laenge, 1 / rate_hz)
        voraus = np.array([1, -1]) * ABSTAND_M / 2 / C * richtung[1]
        return np.exp(1j * np.outer(voraus, omega))


KLANG = _Raumklang(ZweiMikrofone(), RATE)
RAUSCHEN = np.random.default_rng(3).standard_normal((3, RATE + 200))
STILLE = np.zeros(RATE + 200)


def test_gleich_verschoben_und_gegenphasig():
    r = RAUSCHEN[0]
    np.testing.assert_allclose(iacc_aus_anteilen(np.array([r, r]), STILLE, KLANG), 1, atol=1e-6)
    np.testing.assert_allclose(
        iacc_aus_anteilen(np.array([r, -2 * r]), STILLE, KLANG), 1, atol=1e-6
    )
    spaeter = np.roll(r, 24)  # 0,5 ms: noch innerhalb der Verschiebung
    np.testing.assert_allclose(
        iacc_aus_anteilen(np.array([r, spaeter]), STILLE, KLANG), 1, atol=0.03
    )
    assert np.isnan(iacc_aus_anteilen(np.array([STILLE, STILLE]), STILLE, KLANG)).all()


def test_gemeinsamer_anteil():
    """Gemeinsames und je Ohr eigenes Rauschen im Verhaeltnis a: IACC = a / (1 + a)."""
    a, b, c = RAUSCHEN
    ohren = np.array([2 * a + b, 2 * a + c])
    spaet = iacc_aus_anteilen(ohren, STILLE, KLANG)[1]
    np.testing.assert_allclose(spaet[3:], 4 / 5, atol=0.05)


@pytest.mark.parametrize("nr", range(len(OKTAVEN_HZ)))
def test_diffusfeld(nr):
    """Kohaerenz zweier Punkte im Diffusfeld: sin(kd) / kd."""
    f = np.linspace(OKTAVEN_HZ[nr] / np.sqrt(2), OKTAVEN_HZ[nr] * np.sqrt(2), 400)
    tau = np.linspace(-1e-3, 1e-3, 401)
    soll = np.abs(np.cos(2 * np.pi * np.outer(tau, f)) @ np.sinc(2 * f * ABSTAND_M / C)).max() / 400
    ist = iacc_aus_anteilen(np.array([STILLE, STILLE]), RAUSCHEN[0], KLANG)[1, nr]
    assert ist == pytest.approx(soll, abs=0.04)
    # Halb von vorn, halb von allen Seiten: Mittel aus 1 und dem Diffusfeld bei tau = 0
    ohren = np.array([RAUSCHEN[1], RAUSCHEN[1]])
    gemischt = iacc_aus_anteilen(ohren, RAUSCHEN[0], KLANG)[1, nr]
    assert gemischt == pytest.approx((1 + np.sinc(2 * f * ABSTAND_M / C).mean()) / 2, abs=0.06)


def test_im_projekt(tmp_path):
    p = Projekt("Saal", quader(12, 9, 5, Material("Wand", 0.4, 0.3)), {"L": Quelle((1, 4.5, 2))})
    p.punkte_m = {"nah": (2.2, 4.5, 2), "hinten": (10, 3, 2)}
    e = p.berechne("I", "impulsantwort", strahlen=2000, radius_m=0.8, f_max_hz=63.0)
    assert e.iacc.shape == (2, 2, 6)
    frueh, spaet = e.iacc_mittel
    assert frueh[0] > 0.7 > frueh[1]  # nah ueberwiegt der Direktschall von vorn
    assert (spaet < 0.5).all() and ((e.iacc >= 0) & (e.iacc <= 1)).all()
    p.speichere(tmp_path / "saal.akufora")
    zurueck = lade_projekt(tmp_path / "saal.akufora").ergebnisse["I"]
    np.testing.assert_allclose(zurueck.iacc, e.iacc, atol=1e-4)
    p.exportiere_csv("I", tmp_path / "a.csv")
    kopf, erste, _ = (tmp_path / "a.csv").read_text(encoding="utf-8-sig").splitlines()
    assert kopf.endswith('"IACC früh";"IACC spät"') and erste.split(";")[-2].startswith("0,")
    p.erstelle_report(tmp_path / "saal.pdf")
    p.berechne("N", strahlen=1000, radius_m=0.8)
    assert p.ergebnisse["N"].iacc is None
