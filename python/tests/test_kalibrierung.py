# SPDX-License-Identifier: GPL-3.0-or-later
"""Kalibrierung: bekannte Absorptionsgrade muessen aus der Nachhallzeit wieder herauskommen."""

import numpy as np
import pytest

from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, quader
from raumakustik.kalibrierung import kalibriere, mit_materialien, nachhallzeit_gerechnet_s
from raumakustik.materialien import Eintrag
from raumakustik.projekt import Projekt
from raumakustik.statistik import nachhallzeit_eyring

MASSE = (10.0, 8.0, 4.0)
QUELLEN = [Quelle((2.0, 3.0, 1.5))]
PUNKTE = [(7.0, 5.0, 1.2), (5.0, 2.5, 1.2)]


def eyring(raum, dauer_s, baender):
    """T je Terz in s; Formel statt Simulation, damit das Ergebnis genau bekannt ist."""
    alpha = np.array([np.broadcast_to(f.material.absorptionsgrad, 28) for f in raum.flaechen])
    flaechen = [f.flaeche_m2 for f in raum.flaechen]
    return np.array([nachhallzeit_eyring(raum.volumen_m3, flaechen, a) for a in alpha.T])


def saal(wand, vorhang=None, boden=0.1):
    """Waende, davon eine mit Vorhang, wenn angegeben; Boden und Decke gleich."""
    w, b = Material("Wand", wand), Material("Boden", boden)
    v = w if vorhang is None else Material("Vorhang", vorhang)
    return quader(*MASSE, [v, w, w, w, b, b])


def test_ein_zustand_trifft_die_nachhallzeit():
    soll = eyring(saal(0.2, 0.6, 0.1), 0, None)
    ergebnis = kalibriere([(saal(0.1, 0.3, 0.05), soll)], QUELLEN, PUNKTE, rechne=eyring)
    np.testing.assert_allclose(ergebnis.nachher_s, [soll], rtol=0.01)
    assert np.all(ergebnis.vorher_s > 1.8 * soll)
    assert np.abs(ergebnis.abweichung_prozent()).max() < 1


def test_zwei_zustaende_trennen_die_materialien():
    # Vorhang zu und auf: zwei Gleichungen fuer zwei unbekannte Absorptionsgrade
    zu, auf = eyring(saal(0.12, 0.6), 0, None), eyring(saal(0.12), 0, None)
    start = [(saal(0.08, 0.35), zu), (saal(0.08), auf)]
    ergebnis = kalibriere(start, QUELLEN, PUNKTE, anpassen=["Wand", "Vorhang"], rechne=eyring)
    np.testing.assert_allclose(ergebnis.materialien["Wand"].absorptionsgrad, 0.12, rtol=0.03)
    np.testing.assert_allclose(ergebnis.materialien["Vorhang"].absorptionsgrad, 0.6, rtol=0.03)
    # Vorhersage fuer einen dritten, nicht gemessenen Zustand: Vorhang an zwei Waenden
    v, w, b = (Material(n, 0.3) for n in ("Vorhang", "Wand", "Boden"))
    b = Material("Boden", 0.1)
    wahr = {"Vorhang": Material("Vorhang", 0.6), "Wand": Material("Wand", 0.12)}
    umbau = quader(*MASSE, [v, w, v, w, b, b])
    np.testing.assert_allclose(
        eyring(ergebnis.auf(umbau), 0, None), eyring(mit_materialien(umbau, wahr), 0, None),
        rtol=0.02,
    )  # fmt: skip


def test_nur_genannte_materialien_aendern_sich_und_ohne_messwert_gilt_der_nachbar():
    soll = np.full(28, np.nan)
    soll[10:14] = eyring(saal(0.2, 0.3), 0, None)[10:14]
    ergebnis = kalibriere(
        [(saal(0.1, 0.3), soll)], QUELLEN, PUNKTE, anpassen=["Wand"], rechne=eyring
    )
    assert list(ergebnis.materialien) == ["Wand"]
    # Der Startwert zieht das Ergebnis etwas zu sich, deshalb nicht genauer
    np.testing.assert_allclose(ergebnis.materialien["Wand"].absorptionsgrad, 0.2, rtol=0.03)
    assert np.isnan(ergebnis.abweichung_prozent()[0, 0])


def test_unerreichbare_nachhallzeit_bleibt_in_den_grenzen():
    soll = np.full(28, 0.05)  # kuerzer als mit voller Absorption an der einen Wand
    ergebnis = kalibriere(
        [(saal(0.1, 0.3), soll)], QUELLEN, PUNKTE, anpassen=["Vorhang"], rechne=eyring
    )
    alpha = np.array(ergebnis.materialien["Vorhang"].absorptionsgrad)
    np.testing.assert_allclose(alpha, 0.95)
    assert ergebnis.abweichung_prozent().min() > 100


@pytest.mark.parametrize(("baender", "streu"), [((8, 9), 0.0), ((14, 17), 0.3)])
def test_simulation_findet_den_absorptionsgrad(baender, streu):
    """FDTD (125 und 160 Hz) und Ray Tracing (500 Hz und 1 kHz) mit sich selbst als Messung."""

    def raum(alpha):
        return quader(6.0, 5.0, 3.0, Material("Putz", alpha, streu))

    punkte = [(4.5, 3.5, 1.2), (2.0, 3.8, 1.4)]
    soll = np.full(28, np.nan)
    gerechnet = nachhallzeit_gerechnet_s(raum(0.25), QUELLEN, punkte, 1.5, baender, strahlen=5000)
    soll[list(baender)] = gerechnet[list(baender)]
    assert np.all(np.isfinite(soll[list(baender)]))
    ergebnis = kalibriere([(raum(0.12), soll)], QUELLEN, punkte, runden=5, strahlen=5000)
    alpha = np.array(ergebnis.materialien["Putz"].absorptionsgrad)[list(baender)]
    np.testing.assert_allclose(alpha, 0.25, rtol=0.05)


def test_falsche_angaben():
    raum, soll = saal(0.1), np.ones(28)
    with pytest.raises(ValueError, match="heisst: Teppich"):
        kalibriere([(raum, soll)], QUELLEN, PUNKTE, anpassen=["Teppich"], rechne=eyring)
    with pytest.raises(ValueError, match="28"):
        kalibriere([(raum, [1.0, 2.0])], QUELLEN, PUNKTE, rechne=eyring)
    with pytest.raises(ValueError, match="fehlt"):
        kalibriere([(raum, np.full(28, np.nan))], QUELLEN, PUNKTE, rechne=eyring)
    with pytest.raises(ValueError, match="verschiedene"):
        kalibriere([(raum, soll), (saal(0.2), soll)], QUELLEN, PUNKTE, rechne=eyring)


def test_im_projekt():
    def boden(alpha):
        werte = {125: alpha, 1000: alpha}
        return Eintrag("b", "Boden", "Boden", werte, "Datenblatt", hersteller="Acme").material()

    projekt = Projekt(
        "Saal",
        raum=quader(*MASSE, [Material("Wand", 0.1)] * 4 + [boden(0.1)] * 2),
        quellen={"Links": QUELLEN[0]},
        punkte_m={"Reihe 1": PUNKTE[0]},
    )
    neu, stand = projekt.kalibriert("Kalibriert", {500: 0.6, 1000: 0.6}, rechne=eyring)
    np.testing.assert_allclose(stand.nachher_s[0, [14, 17]], 0.6, rtol=0.01)
    np.testing.assert_allclose(eyring(neu.raum, 0, None)[[14, 17]], stand.nachher_s[0, [14, 17]])
    assert neu.name == "Kalibriert" and projekt.raum.flaechen[0].material.absorptionsgrad == 0.1
    # Der Hinweis auf Herstellerdaten bleibt, die Quelle nennt die Anpassung
    assert neu.importierte_daten() == ["Material Boden (Hersteller: Acme)"]
    assert "an Messung angepasst" in neu.raum.flaechen[4].material.eintrag.herkunft
    with pytest.raises(ValueError, match="Terzmittenfrequenzen: 440"):
        projekt.kalibriert("x", {440: 1.0})
    with pytest.raises(ValueError, match="Raum"):
        Projekt("leer").kalibriert("x", {500: 1.0})
