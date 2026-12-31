# SPDX-License-Identifier: GPL-3.0-or-later
"""Mehrere Publikumsflaechen gemeinsam in Detailauswertung, Bildern und Karte; feiner Zoom."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "matplotlib"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten, einstellungen, fenster  # noqa: E402
from akufora.oberflaeche.details import Auswertungen, Gegenstand  # noqa: E402
from akufora.oberflaeche.karte import karte  # noqa: E402

ALLE = Gegenstand("flaechen")


def rechteck(x, breite, raster_m=1.0):
    ecken = [(x, 1, 0), (x + breite, 1, 0), (x + breite, 5, 0), (x, 5, 0)]
    return Publikumsflaeche(ecken, raster_m=raster_m)


@pytest.fixture
def projekt():
    p = Projekt("Probe", raum=bearbeiten.rechtecksaal(12, 6, 3))
    p.quellen["Box"] = Quelle((1, 3, 2))
    p.publikum = {"Parkett": rechteck(3, 4, 0.5), "Rang": rechteck(8, 2), "Foyer": rechteck(10, 1)}
    p.berechne("P", "direktschall", flaeche="Parkett")
    p.berechne("R", "direktschall", flaeche="Rang")
    return p


@pytest.fixture
def f(projekt):
    app = QApplication.instance() or QApplication([])
    f = fenster.Fenster(projekt)
    f.show()
    app.processEvents()
    yield f
    if f.bilder is not None:
        f.bilder.close()
    f.geaendert = False
    f.close()


def waehle_ueberschrift(f):
    baum = f.baum
    zweige = [baum.topLevelItem(i) for i in range(baum.topLevelItemCount())]
    zweig = next(z for z in zweige if z.data(0, fenster.ZWEIGART) == "flaechen")
    baum.setCurrentItem(zweig)
    QApplication.processEvents()


def test_auswertungen(projekt):
    a = Auswertungen(projekt, ALLE)
    assert a.auswahl("verteilung") == {"Direktschall": "R"}  # eines fuer beide Flaechen
    assert a.gerechnete_flaechen("R") == {"Parkett", "Rang"}
    assert "„Alle Publikumsflächen“" in a.hindernis("flaechennachhall")
    projekt.berechne("K", "energie_zeit_kurve", flaeche="Rang", strahlen=2000)
    a = Auswertungen(projekt, ALLE, ("P",))
    assert list(a.auswahl("flaechengang").values()) == ["P", "K"]
    assert list(a.auswahl("flaechennachhall").values()) == ["K"]
    projekt.quellen["Box"] = Quelle((2, 3, 2))
    assert "veraltet" in Auswertungen(projekt, ALLE).hindernis("verteilung")
    assert "noch keine Publikumsfläche" in Auswertungen(
        replace(projekt, publikum={}, ergebnisse={}), ALLE
    ).hindernis("verteilung")


def test_gemeinsame_karte_zaehlt_quadratmeter(projekt):
    k = karte(projekt, "P", "pegel", None, mit=["R"])
    p, r = projekt.kartenwerte("P").mean(), projekt.kartenwerte("R").mean()
    soll = f"{(16 * p + 8 * r) / 24:.1f}".replace(".", ",")
    assert f"nach m² gewichtet: Mittel {soll} dB" in k.statistik
    assert sum(k.anteile) == pytest.approx(1)
    gleich = f"{np.concatenate([projekt.kartenwerte(n) for n in 'PR']).mean():.1f}"
    assert gleich.replace(".", ",") != soll  # sonst pruefte der Test nichts
    assert "gewichtet" not in karte(projekt, "P", "pegel", None).statistik


def test_detailauswertung_und_bilder_teilen_die_auswahl(f, monkeypatch):
    f.zeige_ergebnis("P")
    waehle_ueberschrift(f)
    d = f.details
    assert d.was == ALLE and not d.flaechen.isHidden()
    assert "2 von 3" in d.flaechen.text()
    for nr, art in enumerate(("karte", "flaechengang", "flaechennachhall", "verteilung")):
        d.reiter.setCurrentIndex(nr)
        d.zeichne()
        assert d.bild() == art and d.feld.bild.isNull() == (art == "flaechennachhall")
    f._zeige_bilder()
    f.bilder.waehle_art("verteilung")
    assert not f.bilder.feld.bild.isNull()
    aktionen = {a.data(): a for a in d.flaechen._aktionen()}
    assert set(aktionen) == {"Parkett", "Rang"}  # das Foyer ist nicht gerechnet
    gezeichnet = []
    monkeypatch.setattr(
        Projekt, "zeichne_flaechen", lambda _p, namen, *a, **k: gezeichnet.append(namen)
    )
    aktionen["Rang"].trigger()
    d.zeichne()
    assert gezeichnet and all(namen == ["P"] for namen in gezeichnet)
    assert "1 von 3" in d.flaechen.text() and "1 von 3" in f.bilder.flaechen.text()
    aktionen["Parkett"].trigger()
    d.zeichne()
    assert "Keine Publikumsfläche ausgewählt" in d.feld.text()
    f.waehle("flaeche", "Rang")
    assert d.flaechen.isHidden()


def test_bildarten_nur_mit_mehreren_flaechen(projekt):
    assert set(ausgabe.bildarten(projekt, "P")) >= {"flaechengang", "verteilung"}
    del projekt.ergebnisse["R"]
    assert not set(ausgabe.bildarten(projekt, "P")) & set(ausgabe.FLAECHENBILDER)


def test_karte_mehrerer_flaechen_zu_einem_ergebnis(f, monkeypatch):
    gezeichnet, echt = [], Projekt.zeichne_karte

    def zeichne(p, ergebnis, *a, **k):
        gezeichnet.append(ergebnis)
        return echt(p, ergebnis, *a, **k)

    monkeypatch.setattr(Projekt, "zeichne_karte", zeichne)
    d = f.details
    f.baum.setCurrentItem(f._suche_eintrag("ergebnis", "P"))
    f.waehle("flaeche", "Parkett")
    d.zeichne()
    knopf = d.kartenflaechen
    assert d.bild() == "karte" and gezeichnet[-1] == ["P"]
    assert not knopf.isHidden() and knopf.text() == "Nur diese Fläche"
    aktionen = {a.data(): a for a in knopf._aktionen()}
    assert set(aktionen) == {"Parkett", "Rang"}
    assert aktionen["Parkett"].isChecked() and not aktionen["Parkett"].isEnabled()
    aktionen["Rang"].trigger()
    d.zeichne()
    assert gezeichnet[-1] == ["P", "R"] and knopf.text() == "Flächen (2 von 3)"
    f._zeige_bilder()
    f.bilder.waehle_art("karte")
    assert gezeichnet[-1] == ["P", "R"] and f.bilder.kartenflaechen.text() == knopf.text()
    f.waehle("flaeche", "Rang")  # gehoert zur Auswahl, das Bild bleibt gemeinsam
    d.zeichne()
    assert gezeichnet[-1] == ["P", "R"]
    {a.data(): a for a in knopf._aktionen()}["Parkett"].trigger()
    d.zeichne()
    assert gezeichnet[-1] == ["R"]
    f.waehle("flaeche", "Parkett")
    d.zeichne()
    assert gezeichnet[-1] == ["P"]
    waehle_ueberschrift(f)
    d.reiter.setCurrentIndex(0)
    d.zeichne()
    assert gezeichnet[-1] == ["P", "R"] and knopf.isHidden()


class Rad:
    def __init__(self, x, y, umschalt):
        self._weg = QPoint(x, y)
        M = Qt.KeyboardModifier
        self._tasten = M.ShiftModifier if umschalt else M.NoModifier

    def angleDelta(self):
        return self._weg

    def modifiers(self):
        return self._tasten


def test_feiner_zoom_mit_umschalt():
    schritte = einstellungen.radschritte
    assert schritte(Rad(0, 120, False)) == 1
    assert schritte(Rad(0, 120, True)) == 0.25
    assert schritte(Rad(-120, 0, True)) == -0.25  # macOS dreht die Richtung zur Seite
    assert schritte(Rad(120, 0, False)) == 0


def test_hoerplaetze_bis_zur_hoechstzahl_waehlbar(monkeypatch):
    app = QApplication.instance() or QApplication([])
    p = Projekt("Probe", raum=bearbeiten.rechtecksaal(12, 6, 3))
    p.quellen["Box"] = Quelle((1, 3, 2))
    p.punkte_m = {f"Platz {i}": (2 + 0.4 * i, 3, 1.2) for i in range(18)}
    p.berechne("D", "direktschall")
    alle = list(p.punkte_m)
    gezeichnet, echt = [], Projekt.zeichne_diagramm

    def zeichne(projekt, ergebnis, ziel, art, ort, **k):
        gezeichnet.append(ort)
        return echt(projekt, ergebnis, ziel, art, ort, **k)

    monkeypatch.setattr(Projekt, "zeichne_diagramm", zeichne)
    f = fenster.Fenster(p)
    f.show()
    app.processEvents()
    d = f.details
    d.offen = True
    d.zeige(p, ("plaetze", ""), ("D",))
    d.zeichne()
    assert gezeichnet[-1] == tuple(alle[:16]) and not d.feld.bild.isNull()
    assert d.plaetze.text() == "Hörplätze (16 von 18)"
    aktionen = {a.data(): a for a in d.plaetze._aktionen()}
    assert not aktionen["Platz 17"].isEnabled()  # erst einen abwaehlen
    aktionen["Platz 0"].trigger()
    assert d.plaetze.plaetze() == tuple(alle[1:16]) and aktionen["Platz 17"].isEnabled()
    aktionen["Platz 17"].trigger()
    d.zeichne()
    assert gezeichnet[-1] == (*alle[1:16], "Platz 17")
    f._zeige_bilder()
    f.bilder.waehle_art("frequenzgang")
    assert gezeichnet[-1] == (*alle[1:16], "Platz 17")
    assert f.bilder.plaetze.text() == d.plaetze.text()
    f.bilder.ort.setCurrentIndex(3)
    assert gezeichnet[-1] == "Platz 2" and not f.bilder._form.isRowVisible(f.bilder.plaetze)
    d.plaetze._zeige_keine()
    d.zeichne()
    assert "Kein Hörplatz ausgewählt" in d.feld.text()
    f.bilder.close()
    f.geaendert = False
    f.close()
