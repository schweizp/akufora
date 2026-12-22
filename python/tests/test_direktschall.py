# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen
from raumakustik.direktschall import (
    P_BEZUG_PA,
    Quelle,
    a_bewertung_db,
    niere,
    schalldruck,
    summenpegel,
    terzpegel,
)
from raumakustik.luft import Luft

LUFT = Luft()
C = LUFT.schallgeschwindigkeit_m_s
DAEMPFUNG = LUFT.daempfung_db_m(exakte_mittenfrequenzen())


def pegel(p):
    return 20 * np.log10(np.abs(p) / P_BEZUG_PA)


def test_abstandsgesetz_und_luftdaempfung():
    ist = terzpegel([Quelle((0, 0, 0), 94.0)], [[1, 0, 0], [2, 0, 0], [0, 0, 20]])
    for zeile, r in zip(ist, (1, 2, 20), strict=True):
        np.testing.assert_allclose(zeile, 94 - 20 * np.log10(r) - r * DAEMPFUNG)


def test_zwei_gleiche_quellen_plus_6_db():
    q = Quelle((0, 0, 0))
    differenz = terzpegel([q, q], [5, 0, 0]) - terzpegel([q], [5, 0, 0])
    np.testing.assert_allclose(differenz, 20 * np.log10(2))


def test_gegenphase_loescht_aus():
    quellen = [Quelle((0, 0, 0)), Quelle((0, 0, 0), invertiert=True)]
    assert np.all(terzpegel(quellen, [5, 0, 0]) < -50)


def test_verzoegerung_gleicht_laufzeit_aus():
    # Gleich weit entfernt in der Wirkung: vordere Quelle um 3 m Laufweg verzoegert.
    punkt = [10, 0, 0]
    quellen = [Quelle((0, 0, 0)), Quelle((3, 0, 0), verzoegerung_s=3 / C)]
    f = exakte_mittenfrequenzen()
    einzeln = sum(np.abs(schalldruck([q], punkt, f)) for q in quellen)
    np.testing.assert_allclose(np.abs(schalldruck(quellen, punkt, f)), einzeln)
    np.testing.assert_allclose(terzpegel(quellen, punkt), pegel(einzeln))


def test_kammfilter_einzelfrequenz():
    # Gleiche Amplitude, 1 ms Versatz: Ausloeschung bei 500 Hz, +6 dB bei 1 kHz
    quellen = [Quelle((0, 0, 0)), Quelle((0, 0, 0), verzoegerung_s=1e-3)]
    f = [500.0, 1000.0]
    ist = np.abs(schalldruck(quellen, [4, 0, 0], f))[0]
    einzeln = np.abs(schalldruck(quellen[:1], [4, 0, 0], f))[0]
    assert ist[0] < 1e-9 * einzeln[0]
    assert ist[1] == pytest.approx(2 * einzeln[1])


def test_grosser_versatz_summiert_energetisch():
    q = Quelle((0, 0, 0))
    spaet = Quelle((0, 0, 0), verzoegerung_s=0.5)
    differenz = terzpegel([q, spaet], [4, 0, 0]) - terzpegel([q], [4, 0, 0])
    # |sinc| <= 1 / (pi * B * dt); bei 1 kHz (B = 231 Hz) also hoechstens 0,02 dB
    np.testing.assert_allclose(differenz[0, 17:], 10 * np.log10(2), atol=0.02)


def test_bandmittel_gegen_numerische_integration():
    dt = np.array([0.0, 0.7e-3, 2.9e-3])
    quellen = [Quelle((0, 0, 0), 90 + 2 * i, verzoegerung_s=t) for i, t in enumerate(dt)]
    ist = terzpegel(quellen, [1, 0, 0])[0]
    amplituden = 10 ** ((90 + 2 * np.arange(3)) / 20)
    for band, (unten, oben) in enumerate(
        zip(*bandgrenzen(exakte_mittenfrequenzen()), strict=True)
    ):
        n = 20000  # Mittelpunktsregel
        f = unten + (np.arange(n) + 0.5) * (oben - unten) / n
        p = amplituden @ np.exp(-2j * np.pi * np.outer(dt, f))
        soll = 10 * np.log10(np.mean(np.abs(p) ** 2)) - DAEMPFUNG[band]
        assert ist[band] == pytest.approx(soll, abs=1e-4)


@pytest.mark.parametrize(
    ("azimut", "elevation", "vorne"),
    [(0, 0, (1, 0, 0)), (90, 0, (0, 1, 0)), (0, 90, (0, 0, 1)), (180, -90, (0, 0, -1))],
)
def test_ausrichtung_der_niere(azimut, elevation, vorne):
    q = Quelle(
        (0, 0, 0), azimut_grad=azimut, elevation_grad=elevation, richtcharakteristik=niere
    )
    vorne = np.array(vorne, dtype=float)
    seite = np.roll(vorne, 1)
    p = np.abs(schalldruck([q], [vorne, seite, -vorne], 100.0))[:, 0]
    assert p[1] / p[0] == pytest.approx(0.5)
    assert p[2] / p[0] == pytest.approx(0, abs=1e-12)


def test_drehmatrix_rollen():
    # 90 Grad um die Hauptachse: "links" zeigt danach nach oben
    np.testing.assert_allclose(
        Quelle((0, 0, 0), rollen_grad=90).drehmatrix()[:, 1], [0, 0, 1], atol=1e-12
    )


def test_pegel_je_terzband_und_verstaerkung():
    baender = np.linspace(80, 107, 28)
    ist = terzpegel([Quelle((0, 0, 0), baender, verstaerkung_db=-6)], [1, 0, 0])
    np.testing.assert_allclose(ist[0], baender - 6 - DAEMPFUNG)


def test_summenpegel_und_a_bewertung():
    assert summenpegel(np.full(28, 80.0)) == pytest.approx(80 + 10 * np.log10(28))
    # Tabellenwerte IEC 61672-1
    f = 1000 * 10 ** (np.array([-10, 0, 10]) / 10)
    np.testing.assert_allclose(a_bewertung_db(f), [-19.1, 0, -2.5], atol=0.05)
    nur_100_hz = np.full(28, -np.inf)
    nur_100_hz[7] = 80.0
    assert summenpegel(nur_100_hz, "A") == pytest.approx(60.9, abs=0.05)


def test_ungueltige_eingaben():
    with pytest.raises(ValueError):
        terzpegel([Quelle((1, 2, 3))], [1, 2, 3])
    with pytest.raises(ValueError):
        terzpegel([], [1, 2, 3])
    with pytest.raises(ValueError):
        Quelle((0, 0, 0), [90, 91])
    with pytest.raises(ValueError):
        summenpegel(np.zeros(28), "X")
