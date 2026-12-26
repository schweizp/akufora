# SPDX-License-Identifier: GPL-3.0-or-later
"""Automatische Farbstufen: ganzer Farbbereich fuer kleine wie grosse Unterschiede."""

import numpy as np
import pytest

from raumakustik import Darstellung, Projekt, Publikumsflaeche, Quelle, lade_projekt
from raumakustik.karte import MAX_STUFEN, Einfaerbung, passende_stufe, runde_grenzen


@pytest.mark.parametrize(
    "von, bis, ueblich, erwartet",
    [
        (90.0, 99.9, 3.0, 0.5),  # 20 Stufen von 90 bis 100
        (90.0, 100.0, 3.0, 0.6),  # mit 0,5 waeren es 21
        (60.0, 89.9, 3.0, 1.5),
        (60.0, 99.0, 3.0, 2.0),
        (20.0, 99.0, 3.0, 4.0),
        (0.541, 0.649, 0.05, 0.006),
        (0.31, 0.69, 0.05, 0.02),
        (1.01, 1.15, 0.1, 0.008),
        (91.0, 91.01, 3.0, 0.2),  # feiner wird es nicht
        (91.0, 91.0, 3.0, 0.2),
    ],
)
def test_passende_stufe(von, bis, ueblich, erwartet):
    assert passende_stufe(np.array([von, bis] * 100), ueblich) == erwartet


def test_einzelne_ausloeschung_dehnt_die_skala_nicht():
    werte = np.append(np.linspace(90, 99.9, 200), 20.0)
    assert passende_stufe(werte, 3.0) == 0.5


@pytest.mark.parametrize("spanne", [5, 9, 15, 40, 70])
def test_jede_spanne_nutzt_den_ganzen_farbbereich(spanne):
    werte = np.linspace(95 - spanne, 95, 500)
    skala = Einfaerbung(werte, automatisch=True)
    farben = np.unique(skala.farben(), axis=0)
    assert 13 <= len(farben) <= MAX_STUFEN + 1
    # Hellste und dunkelste Farbe der Skala kommen beide vor
    grenzen = np.linspace(0, 1, 5)
    voll = Einfaerbung(np.linspace(0, 1, 50), grenzen=grenzen).farben()
    np.testing.assert_allclose(skala.farben()[[0, -1]], voll[[0, -1]], atol=1e-9)


def test_stufenzahl_und_beschriftung():
    werte = np.linspace(80, 95, 500)
    for zahl in (5, 12, 40):
        n = len(Einfaerbung(werte, automatisch=True, stufenzahl=zahl).grenzen) - 1
        assert 0.6 * zahl < n <= zahl
    # 0,3-dB-Stufen: hoechstens 8 Zahlen, gleich weit auseinander und Vielfache von 1,5
    np.testing.assert_allclose(runde_grenzen(np.arange(300, 334) * 0.3, 8), np.arange(60, 67) * 1.5)
    np.testing.assert_allclose(runde_grenzen(np.array([0, 1, 5, 6]), 2), [0, 5])
    for zahl in (1, 41):
        with pytest.raises(ValueError, match="2 bis 40"):
            Darstellung(stufenzahl=zahl)


def test_projekt_automatisch_und_abgeschaltet(tmp_path, monkeypatch):
    gerufen = []

    def merke(_ort, werte, _pfad, _titel, einheit="dB", stufe=3.0, grenzen=None,
              automatisch=False, stufenzahl=20, **_):  # fmt: skip
        gerufen.append(
            Einfaerbung(
                werte, einheit, stufe, grenzen, automatisch=automatisch, stufenzahl=stufenzahl
            )
        )

    monkeypatch.setattr("raumakustik.projekt.zeichne_karte", merke)
    p = Projekt("P", quellen={"PA": Quelle((-20, 4, 4), 100)})
    p.publikum["Parkett"] = Publikumsflaeche([(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)])
    p.berechne("K", "direktschall", "Parkett")
    assert np.ptp(p.kartenwerte("K")) < 3.5

    def stufe(**angaben):
        p.zeichne_karte("K", "nie.png", **angaben)
        return np.diff(gerufen[-1].grenzen)[0]

    assert stufe() == pytest.approx(0.2)
    assert stufe(stufe=2) == 2  # Angaben beim Zeichnen gehen vor
    assert stufe(automatisch=False) == 3
    p.darstellung["pegel"] = Darstellung(stufenzahl=6)
    p.speichere(tmp_path / "p.h5")
    p = lade_projekt(tmp_path / "p.h5")
    assert p.darstellung["pegel"].stufenzahl == 6
    assert stufe() > 0.2 and len(gerufen[-1].grenzen) <= 7
    p.darstellung["pegel"] = Darstellung(stufe=3.0)  # abgeschaltet, auch in der Datei
    p.speichere(tmp_path / "p.h5")
    p = lade_projekt(tmp_path / "p.h5")
    assert not p.darstellung["pegel"].automatisch and stufe() == 3
