# SPDX-License-Identifier: GPL-3.0-or-later
"""Ergebnisse behalten ihr Raster, Verlauf beim Laden und Speichern."""

import json
import zipfile
from dataclasses import replace

import numpy as np
import pytest

from akufora import Material, Projekt, Quelle, lade_projekt, quader
from akufora import projekt as projektmodul
from akufora.publikum import Publikumsflaeche
from akufora.schnitt import Schnittebene

ECKEN = [(3, 1, 0), (9, 1, 0), (9, 5, 0), (3, 5, 0)]  # 6 m x 4 m


@pytest.fixture
def p():
    p = Projekt(
        "Saal",
        raum=quader(10, 6, 4, [Material("Putz", 0.2, 0.1)] * 6),
        quellen={"PA": Quelle((1, 3, 3), 95)},
        punkte_m={"A": (5, 3, 1.2)},
        publikum={"Parkett": Publikumsflaeche(ECKEN, raster_m=1.0)},
        schnitte={"Flach": Schnittebene(hoehe_m=1.5, raster_m=1.0)},
    )
    p.berechne("P", "direktschall", flaeche="Parkett")
    p.berechne("S", "direktschall", schnitt="Flach")
    p.berechne("H", "direktschall")
    return p


def setze_raster(p, weite):
    p.publikum["Parkett"] = replace(p.publikum["Parkett"], raster_m=weite)
    p.schnitte["Flach"] = replace(p.schnitte["Flach"], raster_m=weite)


def test_ergebnis_gilt_in_seinem_raster_weiter(p, tmp_path):
    assert [p.ergebnisse[n].raster_m for n in "PSH"] == [1.0, 1.0, None]
    vorher = {n: p.ergebnisort(p.ergebnisse[n]).punkte_m for n in "PS"}
    assert len(vorher["P"]) == 24 and len(vorher["S"]) == 60  # Zellen von 1 m
    setze_raster(p, 0.5)
    for n in "PS":
        assert p.ist_aktuell(n) and not p.im_jetzigen_raster(n)
        np.testing.assert_array_equal(p.ergebnisort(p.ergebnisse[n]).punkte_m, vorher[n])
        p.zeichne_karte(n, tmp_path / "k.png")
    p.exportiere_csv("P", tmp_path / "p.csv")
    assert len((tmp_path / "p.csv").read_text("utf-8-sig").splitlines()) >= 25
    p.erstelle_report(tmp_path / "r.pdf")
    p.berechne("P", "direktschall", flaeche="Parkett")
    assert p.ergebnisse["P"].platzzahl == 96 and p.im_jetzigen_raster("P")


def test_andere_aenderungen_veralten_weiter(p):
    setze_raster(p, 0.5)
    p.publikum["Parkett"] = replace(p.publikum["Parkett"], hoehe_m=1.7)
    assert not p.ist_aktuell("P") and p.ist_aktuell("S")
    p.quellen["PA"] = Quelle((1, 3, 3), 90)
    assert not p.ist_aktuell("S")


def test_varianten_mit_verschiedenem_raster_lassen_sich_nicht_abziehen(p, tmp_path):
    b = p.variante("B")
    setze_raster(b, 0.5)
    b.berechne("P", "direktschall", flaeche="Parkett")
    with pytest.raises(ValueError, match="verschiedene Plätze"):
        p.zeichne_differenz("P", b, tmp_path / "d.png")


def test_verschobener_nullpunkt_behaelt_raster(p):
    setze_raster(p, 0.5)
    p.verschiebe_nullpunkt(2.0, 1.0)
    assert p.ist_aktuell("P") and p.ist_aktuell("S")


def test_raster_bleibt_in_der_datei(p, tmp_path):
    setze_raster(p, 0.5)
    p.speichere(tmp_path / "p.akufora")
    neu = lade_projekt(tmp_path / "p.akufora")
    assert [neu.ergebnisse[n].raster_m for n in "PSH"] == [1.0, 1.0, None]
    assert all(neu.ist_aktuell(n) for n in "PSH")
    with zipfile.ZipFile(tmp_path / "p.akufora") as archiv:
        kopf = json.loads(archiv.read("projekt.json"))
    # Unbekannte Angaben beim Ergebnis selbst koennten Versionen bis 0.2.0 nicht lesen
    assert not any("raster_m" in e for e in kopf["ergebnisse"].values())


def test_raster_alter_dateien_aus_der_pruefsumme(p, tmp_path):
    setze_raster(p, 0.5)
    p.ergebnisse = {n: replace(e, raster_m=None) for n, e in p.ergebnisse.items()}
    assert not p.ist_aktuell("P")
    p.speichere(tmp_path / "alt.akufora")
    neu = lade_projekt(tmp_path / "alt.akufora")
    assert neu.ergebnisse["P"].raster_m == neu.ergebnisse["S"].raster_m == 1.0
    assert neu.ist_aktuell("P") and neu.ist_aktuell("S")

    p.publikum["Parkett"] = replace(p.publikum["Parkett"], hoehe_m=1.7)  # wirklich veraltet
    p.speichere(tmp_path / "alt.akufora")
    neu = lade_projekt(tmp_path / "alt.akufora")
    assert neu.ergebnisse["P"].raster_m is None and not neu.ist_aktuell("P")


def test_verlauf_beim_speichern_und_laden(p, tmp_path, monkeypatch):
    monkeypatch.setattr(projektmodul, "PACKEN_AB_BYTES", 1000)
    monkeypatch.setattr(projektmodul, "PACKSTUECK_BYTES", 2000)
    monkeypatch.setattr(projektmodul, "LESESTUECK_BYTES", 2000)
    b = p.variante("B")
    b.berechne("P", "direktschall", flaeche="Parkett")
    p.varianten.append(b)
    for tue in (
        lambda v: p.speichere(tmp_path / "p.akufora", verlauf=v),
        lambda v: lade_projekt(tmp_path / "p.akufora", verlauf=v),
    ):
        anteile = []
        neu = tue(anteile.append)
        assert len(anteile) > 5 and anteile == sorted(anteile)
        assert anteile[0] < 0.5 and 0.5 < anteile[-1] <= 1
    for n in "PSH":  # stueckweise gelesen ist es dasselbe
        np.testing.assert_allclose(
            neu.ergebnisse[n].daten.pegel_db, p.ergebnisse[n].daten.pegel_db, rtol=1e-3
        )
    np.testing.assert_allclose(
        neu.varianten[0].ergebnisse["P"].daten.pegel_db, b.ergebnisse["P"].daten.pegel_db, rtol=1e-3
    )
