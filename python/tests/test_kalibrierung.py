# SPDX-License-Identifier: GPL-3.0-or-later
"""Kalibrierung: bekannte Absorptionsgrade muessen aus der Nachhallzeit wieder herauskommen."""

import numpy as np
import pytest

from akufora import fortschritt
from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.direktschall import Quelle
from akufora.geometrie import Material, quader
from akufora.kalibrierung import (
    kalibriere,
    mit_materialien,
    nachhallzeit_gerechnet_s,
    nachhallzeit_geschaetzt_s,
)
from akufora.luft import Luft
from akufora.materialien import Eintrag
from akufora.projekt import Projekt
from akufora.statistik import SABINE_KONSTANTE, nachhallzeit_eyring

MASSE = (10.0, 8.0, 4.0)
QUELLEN = [Quelle((2.0, 3.0, 1.5))]
QUELLE_KLEIN = [Quelle((1.5, 1.2, 1.4))]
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


def test_stark_gedaempfter_raum_ist_im_bass_auswertbar():
    """Ein Zustand hallt 1,5 s, der andere kaum: Beide rechnen gleich lange."""
    raum = quader(6, 5, 3, Material("Absorber", 0.6))
    kurz, lang = (
        nachhallzeit_gerechnet_s(raum, QUELLE_KLEIN, [(4.5, 3.6, 1.2)], dauer, [6, 7, 8, 9])
        for dauer in (0.8, 3.0)
    )
    assert np.isfinite(lang[6:10]).all()
    np.testing.assert_allclose(lang[6:10], kurz[6:10], rtol=0.02)


def test_quellen_gleichzeitig_und_nacheinander_gleich():
    raum, punkte = quader(6, 5, 3, Material("Putz", 0.25, 0.3)), [(4.5, 3.6, 1.2)]
    quellen = [*QUELLE_KLEIN, Quelle((1.5, 4.0, 1.4)), Quelle((3.0, 1.0, 1.4))]
    angaben = {"dauer_s": 0.8, "baender": [8, 9, 14], "strahlen": 2000}
    zu_zweit = nachhallzeit_gerechnet_s(raum, quellen, punkte, **angaben)
    np.testing.assert_array_equal(
        zu_zweit, nachhallzeit_gerechnet_s(raum, quellen, punkte, kerne=2, **angaben)
    )
    einzeln = [nachhallzeit_gerechnet_s(raum, [q], punkte, **angaben) for q in quellen]
    np.testing.assert_allclose(zu_zweit[[8, 9, 14]], np.mean(einzeln, axis=0)[[8, 9, 14]])
    assert np.isnan(np.delete(zu_zweit, [8, 9, 14])).all()


def test_falsche_angaben():
    raum, soll = saal(0.1), np.ones(28)
    with pytest.raises(ValueError, match="heißt: Teppich"):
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


def test_schaetzung_nach_eyring_mit_luft():
    raum, luft = saal(0.2), Luft()
    soll = eyring(raum, 0, None)
    geschaetzt = nachhallzeit_geschaetzt_s(raum, luft)
    # 1/T addiert sich: Waende nach Eyring und Luft allein mit 24 ln(10) / (c m)
    m = luft.daempfung_db_m(exakte_mittenfrequenzen()) / (10 * np.log10(np.e))
    np.testing.assert_allclose(1 / geschaetzt, 1 / soll + 4 * m / SABINE_KONSTANTE)


def test_projekt_nimmt_kalibrierung_als_variante():
    p = Projekt("Saal", raum=saal(0.1), punkte_m={"A": PUNKTE[0]})
    soll = dict(zip(TERZ_MITTENFREQUENZEN, eyring(saal(0.2), 0, None), strict=True))
    schritte = []
    fortschritt.empfange(lambda schritt, _: schritte.append(schritt))
    try:
        stand = p.kalibriere(soll, QUELLEN, anpassen=["Wand"], rechne=_mit_meldung)
    finally:
        fortschritt.empfange(None)
    assert schritte[0] == "Durchgang 1 von höchstens 6: Formel"
    neu = p.mit_kalibrierung("Angepasst", stand)
    np.testing.assert_allclose(neu.raum.flaechen[0].material.absorptionsgrad, 0.2, rtol=0.03)
    assert p.raum.flaechen[0].material.absorptionsgrad == 0.1 and neu.name == "Angepasst"


def _mit_meldung(raum, dauer_s, baender):
    fortschritt.melde("Formel")
    return eyring(raum, dauer_s, baender)


def test_wo_mehr_absorption_am_vorhang_nichts_hilft():
    # Wie beim Flattern zwischen harten Waenden: Der Vorhang macht T sogar etwas laenger
    def flattern(raum, dauer_s, baender):
        stoffe = {f.material.name: f.material.absorptionsgrad for f in raum.flaechen}
        wand, vorhang = (np.broadcast_to(stoffe[n], 28) for n in ("Wand", "Vorhang"))
        return np.where(np.isin(np.arange(28), baender), 0.2 / wand * (1 + 2 * vorhang), np.nan)

    soll = flattern(saal(0.16, 0.3, 0.5), 0, range(28))
    ergebnis = kalibriere(
        [(saal(0.1, 0.3, 0.5), soll)], QUELLEN, PUNKTE, rechne=flattern, runden=10
    )
    assert np.abs(ergebnis.abweichung_prozent()).max() < 5
