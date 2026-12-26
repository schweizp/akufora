# SPDX-License-Identifier: GPL-3.0-or-later
"""Im Projekt gespeicherte Farbeinstellungen."""

from dataclasses import replace

import numpy as np
import pytest

from raumakustik import (
    Benutzerdatenbank,
    Darstellung,
    Farbskala,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Toleranzband,
    lade_projekt,
)
from raumakustik import ansicht as ansichtsmodul
from raumakustik import karte as kartenmodul
from raumakustik import vergleich as vergleichsmodul
from raumakustik.darstellung import aus_json

ECKEN = [(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)]


@pytest.fixture
def projekt(monkeypatch, tmp_path):
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(tmp_path / "nutzer"))
    p = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    p.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    p.berechne("K", "direktschall", "Parkett")
    return p


@pytest.fixture
def skalen(monkeypatch):
    """Alle Einfaerbungen, die beim Zeichnen entstehen."""
    alle = []

    class Merker(kartenmodul.Einfaerbung):
        def __init__(self, *werte, **angaben):
            super().__init__(*werte, **angaben)
            alle.append(self)

    for modul in (kartenmodul, vergleichsmodul, ansichtsmodul):
        monkeypatch.setattr(modul, "Einfaerbung", Merker)
    return alle


def test_grenzen():
    assert Darstellung(von=80, bis=92).grenzen("pegel").tolist() == [80, 83, 86, 89, 92]
    assert Darstellung(stufe=5, von=80, bis=92).grenzen("pegel").tolist() == [80, 85, 90, 92]
    # Dezimalstufen ergeben keine Stufe zu viel
    np.testing.assert_allclose(
        Darstellung(von=0.3, bis=0.6).grenzen("sti"), [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6]
    )
    assert len(Darstellung(von=1.1, bis=1.4).grenzen("t30")) == 4


@pytest.mark.parametrize(
    ("angaben", "meldung"),
    [
        ({"stufe": 0}, "groesser 0"),
        ({"differenzstufe": -1}, "groesser 0"),
        ({"von": 80}, "unteres und ein oberes"),
        ({"von": 80, "bis": 80}, "ueber dem unteren"),
    ],
)
def test_ungueltig(angaben, meldung):
    with pytest.raises(ValueError, match=meldung):
        Darstellung(**angaben)


def test_zu_viele_stufen():
    with pytest.raises(ValueError, match="60 Farbstufen"):
        Darstellung(stufe=1, von=40, bis=100).vorgaben("pegel")


def test_gilt_fuer_karten_und_vergleich(projekt, skalen, tmp_path):
    projekt.darstellung["pegel"] = Darstellung(von=80, bis=92)
    b = projekt.variante("B")
    b.quellen["PA"] = replace(b.quellen["PA"], verstaerkung_db=6)
    b.berechne("K", "direktschall", "Parkett")
    for p in (projekt, b):
        p.zeichne_karte("K", tmp_path / "k.png")
    projekt.zeichne_vergleich("K", b, tmp_path / "v.png")
    assert [s.grenzen.tolist() for s in skalen] == 3 * [[80, 83, 86, 89, 92]]
    # Angaben beim Zeichnen gehen vor, auch eine Stufe gegen feste Grenzen
    projekt.zeichne_karte("K", tmp_path / "k.png", stufe=1.0)
    assert np.diff(skalen[-1].grenzen).tolist() == [1.0] * (len(skalen[-1].grenzen) - 1)
    projekt.zeichne_karte("K", tmp_path / "k.png", grenzen=[70, 90])
    assert skalen[-1].grenzen.tolist() == [70, 90]
    # Andere Groessen und Differenzen bleiben unberuehrt
    b.zeichne_differenz("K", projekt, tmp_path / "d.png")
    assert np.diff(skalen[-1].grenzen)[0] == 1
    b.darstellung["pegel"] = Darstellung(von=80, bis=92, differenzstufe=3)
    b.zeichne_differenz("K", projekt, tmp_path / "d.png")
    assert np.diff(skalen[-1].grenzen)[0] == 3


def test_farbskala_je_groesse(projekt, skalen, tmp_path):
    db = Benutzerdatenbank()
    db.speichere_farbskala(Farbskala("SPL", ["#0e3d7e", "#dc3c3d"], [80, 100]))
    projekt.farbskala = "turbo"
    projekt.darstellung["pegel"] = Darstellung(farbskala="SPL")
    projekt.zeichne_karte("K", tmp_path / "k.png")
    assert skalen[-1].grenzen.tolist() == [80, 100]
    assert projekt.farbskala == "turbo" and projekt._farbskala(None, "t30") == "turbo"
    # Die Kopie im Projekt genuegt, auch wenn die Skala auf dem Rechner fehlt
    projekt.speichere(tmp_path / "p.raumakustik")
    db.entferne_farbskala("SPL")
    neu = lade_projekt(tmp_path / "p.raumakustik")
    assert neu._farbskala(None, "pegel").werte == (80, 100)


def test_speichern(projekt, tmp_path):
    band = Toleranzband(92, 3, 1, farbe_unter="#257de0")
    projekt.darstellung = {
        "pegel": Darstellung(stufe=2, von=80, bis=96, toleranzband=band),
        "t30": Darstellung(stufenlos=True, differenzstufe=0.05),
        "c80": Darstellung(),
    }
    vorher = projekt.pruefsumme("Parkett")
    projekt.speichere(tmp_path / "p.raumakustik")
    neu = lade_projekt(tmp_path / "p.raumakustik")
    assert neu.darstellung == {n: projekt.darstellung[n] for n in ("pegel", "t30")}
    assert neu.ist_aktuell("K") and neu.pruefsumme("Parkett") == vorher
    kopie = neu.variante("B")
    del kopie.darstellung["pegel"]
    assert "pegel" in neu.darstellung


def test_report(projekt, skalen, tmp_path):
    projekt.berechne("Nachhall", "direktschall", "Parkett")  # vergleichbar mit K: gemeinsame Skala
    projekt.darstellung["pegel"] = Darstellung(stufe=2)
    projekt.erstelle_report(tmp_path / "r.pdf")
    assert {np.diff(s.grenzen)[0] for s in skalen} == {2.0}
    skalen.clear()
    projekt.darstellung["pegel"] = Darstellung(von=80, bis=92)
    projekt.erstelle_report(tmp_path / "r.pdf", karten={"K": {"stufe": 1}})
    assert {tuple(s.grenzen) for s in skalen} >= {(80, 83, 86, 89, 92)}
    assert 1.0 in {np.diff(s.grenzen)[0] for s in skalen}


@pytest.mark.parametrize(("von", "bis"), [(0.0, 1.0), (-10.0, 0.0)])
def test_grenze_null_bleibt_erhalten(von, bis):
    d = Darstellung(stufe=0.5, von=von, bis=bis)
    assert aus_json(d.als_json()) == d
    ohne_null = {n: w for n, w in d.als_json().items() if w != 0}  # so schrieb es Version 0.1.0
    assert "stufe" in ohne_null and aus_json(ohne_null) == d
