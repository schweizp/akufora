# SPDX-License-Identifier: GPL-3.0-or-later
"""Statistische Tests mit festem Seed; Toleranzen liegen ueber der Streuung der Strahlen."""

import numpy as np
import pytest

from raumakustik.direktschall import Quelle, niere, terzpegel
from raumakustik.geometrie import Material, Polygon, Raum, extrusion, quader
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.raytracing import energie_zeit_kurve
from raumakustik.statistik import nachhallzeit_eyring, nachhallzeit_sabine

WUERFEL_M = 10.0
PUNKTE = np.array([[2.5, 7, 3], [7.5, 7.5, 6], [7, 3, 7.5], [3, 2.5, 7]])
QUELLE = Quelle((4, 4.5, 5.3))
TIEF = slice(0, 10)  # 20 bis 160 Hz, Luftdaempfung vernachlaessigbar


def wuerfel(alpha, streu):
    return quader(WUERFEL_M, WUERFEL_M, WUERFEL_M, Material("", alpha, streu))


@pytest.mark.parametrize("alpha", [0.1, 0.3])
def test_nachhallzeit_diffuser_wuerfel(alpha):
    # Voll diffuse Waende: Eyring mit Kuttruffs Korrektur fuer die Streuung der freien
    # Weglaengen (gamma^2 rund 0,34 im Wuerfel mit diffusen Waenden)
    kurve = energie_zeit_kurve([QUELLE], PUNKTE, wuerfel(alpha, 1.0))
    exponent = -np.log(1 - alpha)
    soll = nachhallzeit_eyring(1000, [600], [alpha]) / (1 - 0.34 / 2 * exponent)
    t30 = kennwerte(kurve).t30_s[:, TIEF].mean()
    assert t30 == pytest.approx(soll, rel=0.03)
    assert t30 < nachhallzeit_sabine(1000, [600], [alpha])
    assert kurve.verlorener_anteil == 0


def test_nachhallzeit_mit_luftdaempfung():
    # 1/T addiert sich: Waende (tiefes Band) plus Luft, T_luft = 60 dB / (Daempfung * c)
    luft = Luft(20, 30)
    t30 = kennwerte(energie_zeit_kurve([QUELLE], PUNKTE, wuerfel(0.1, 1.0), luft=luft)).t30_s
    t30 = t30.mean(axis=0)
    luft_rate = luft.daempfung_db_m(1000 * 10 ** (np.array([6, 10]) / 10)) * 343.2 / 60
    np.testing.assert_allclose(1 / t30[[23, 27]], 1 / t30[0] + luft_rate, rtol=0.04)


def test_pegel_im_diffusfeld():
    # p^2 = p1^2 * (1/r^2 + 16*pi*(1 - alpha)/(S*alpha)), hier in tiefen Baendern
    alpha = 0.2
    kurve = energie_zeit_kurve([QUELLE], PUNKTE, wuerfel(alpha, 1.0))
    r = np.linalg.norm(PUNKTE - np.array(QUELLE.position_m), axis=1)
    soll = 94 + 10 * np.log10(1 / r**2 + 16 * np.pi * (1 - alpha) / (600 * alpha))
    ist = kurve.terzpegel_db()[:, 0]
    assert np.mean(ist - soll) == pytest.approx(0, abs=0.3)


def test_direktschall_aus_strahlen():
    # Vollabsorption, alles mit Strahlen gerechnet: Abstandsgesetz mit Richtcharakteristik
    q = Quelle((3, 5, 5), azimut_grad=60, richtcharakteristik=niere)
    raum = wuerfel(1.0, 0.0)
    kurve = energie_zeit_kurve(
        [q], PUNKTE, raum, strahlen=400_000, spiegelordnung=-1, radius_m=0.3, dauer_s=0.1
    )
    np.testing.assert_allclose(kurve.terzpegel_db(), terzpegel([q], PUNKTE), atol=0.15)
    zeit = np.linalg.norm(PUNKTE - np.array(q.position_m), axis=1) / 343.2
    np.testing.assert_allclose(kurve.beginn_s, zeit, atol=2.5e-3)


@pytest.mark.parametrize("streu", [0.0, 0.4])
def test_spiegelquellen_und_strahlen_ohne_doppelzaehlung(streu):
    # Aufteilung auf Stufe 2 und 3 darf die Gesamtenergie nicht veraendern
    raum = wuerfel(0.3, streu)
    pegel = [
        energie_zeit_kurve(
            [QUELLE], PUNKTE, raum, strahlen=60_000, spiegelordnung=ordnung, dauer_s=0.8
        ).terzpegel_db()[:, 0]
        for ordnung in (-1, 0, 2)
    ]
    np.testing.assert_allclose(pegel[1], pegel[0], atol=0.3)
    np.testing.assert_allclose(pegel[2], pegel[0], atol=0.3)


def test_streugrad_je_terzband():
    # Unterschiedliche Streuung je Band laeuft getrennt; bei gleichem alpha bleibt die Energie
    streu = np.where(np.arange(28) < 14, 0.2, 0.8)
    kurve = energie_zeit_kurve([QUELLE], PUNKTE, wuerfel(0.3, streu), strahlen=20_000)
    assert kurve.verlorener_anteil == 0
    pegel = kurve.terzpegel_db()
    np.testing.assert_allclose(pegel[:, 0], pegel[:, 14], atol=0.5)


def test_auswahl_der_terzbaender():
    # Gleiche Streuung in allen Baendern: Auswahl liefert exakt den Ausschnitt des Ganzen
    raum = wuerfel(np.linspace(0.2, 0.5, 28), 0.3)
    alle = energie_zeit_kurve([QUELLE], PUNKTE, raum, 500, dauer_s=0.3).energie_pa2
    teil = energie_zeit_kurve([QUELLE], PUNKTE, raum, 500, dauer_s=0.3, baender=[17, 5])
    np.testing.assert_allclose(teil.energie_pa2[:, :, [5, 17]], alle[:, :, [5, 17]])
    assert np.count_nonzero(teil.energie_pa2.sum(axis=(0, 1))) == 2
    with pytest.raises(ValueError, match="Terzbaender"):
        energie_zeit_kurve([QUELLE], PUNKTE, raum, 500, baender=[28])


def test_verzoegerung_und_mehrere_quellen():
    raum = wuerfel(0.3, 0.5)
    spaet = Quelle(QUELLE.position_m, verzoegerung_s=0.05)
    # Gleiche Laufzeit ab Abstrahlung, damit beide Laeufe dieselben Zufallszahlen verbrauchen
    a = energie_zeit_kurve([QUELLE], PUNKTE, raum, 2000, dauer_s=0.5)
    b = energie_zeit_kurve([spaet], PUNKTE, raum, 2000, dauer_s=0.55)
    np.testing.assert_allclose(b.beginn_s, a.beginn_s + 0.05)
    # Gleiche Strahlen, um 50 Zeitschritte verschoben (Rundung kann um einen Schritt abweichen)
    ka, kb = (np.cumsum(k.energie_pa2[:, :, 0], axis=1) for k in (a, b))
    assert np.all(kb[:, 50:] <= ka * (1 + 1e-9) + 1e-12)
    assert np.all(kb[:, 51:] >= ka[:, :-1] * (1 - 1e-9) - 1e-12)
    beide = energie_zeit_kurve([QUELLE, QUELLE], PUNKTE, raum, 5000, dauer_s=0.5)
    einzeln = energie_zeit_kurve([QUELLE], PUNKTE, raum, 5000, dauer_s=0.5)
    np.testing.assert_allclose(
        beide.terzpegel_db() - einzeln.terzpegel_db(), 10 * np.log10(2), atol=0.5
    )


def test_konkaver_raum_und_reproduzierbarkeit():
    raum = extrusion(
        [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)], 5, Material("", 0.2, 0.3)
    )
    laeufe = [
        energie_zeit_kurve([Quelle((8, 2, 2))], [2, 8, 2], raum, 5000, seed=s) for s in (1, 1, 2)
    ]
    assert laeufe[0].verlorener_anteil == 0
    assert np.array_equal(laeufe[0].energie_pa2, laeufe[1].energie_pa2)
    assert not np.array_equal(laeufe[0].energie_pa2, laeufe[2].energie_pa2)
    # Direktschall verdeckt: erste Ankunft spaeter als die Luftlinie
    assert laeufe[0].beginn_s[0] > np.sqrt(72) / 343.2


def test_offener_raum_verliert_strahlen():
    r = 1000
    boden = Raum(
        [Polygon([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], Material("", 0.0, 1.0))]
    )
    q, punkt = Quelle((0, 0, 3)), [4, 0, 3]
    assert energie_zeit_kurve([q], punkt, boden, 1000, dauer_s=10).verlorener_anteil == 1
    with pytest.raises(ValueError, match="nicht geschlossen"):
        energie_zeit_kurve([q], punkt, boden, 1000)


def test_ungueltige_eingaben():
    raum = wuerfel(0.3, 0.5)
    with pytest.raises(ValueError, match="Empfangskugel"):
        energie_zeit_kurve([QUELLE], [5, 5, 0.5], raum)
    with pytest.raises(ValueError):
        energie_zeit_kurve([QUELLE], PUNKTE, raum, strahlen=0)
