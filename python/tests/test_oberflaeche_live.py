# SPDX-License-Identifier: GPL-3.0-or-later
"""Der angezeigte Direktschall folgt jeder Aenderung der Anlage."""

import os
import time
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle, Schnittebene  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster, nachfuehrung  # noqa: E402
from akufora.oberflaeche.nachfuehrung import (  # noqa: E402
    Direktschalllauf,
    vielfaches_fuer,
    vorschau,
)
from akufora.oberflaeche.szene import Szene  # noqa: E402

ECKEN = [(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)]


class Ansicht(QWidget):
    """Wie die 3D-Ansicht, aber ohne Grafikausgabe."""

    angeklickt, losgelassen = Signal(str, str), Signal()
    gezogen, gezeigt = Signal(str, str, object), Signal(object, object)
    gerichtet, gemessen = Signal(str, str, object), Signal(bool)
    gebaut = Signal(str, object)
    stelle_gezeigt, stelle_gewaehlt = Signal(object), Signal(object)

    def __init__(self):
        super().__init__()
        self.szene = Szene()

    def aktualisiere(self):
        pass

    def schliesse(self):
        pass


def saal(raster_m=1.0):
    p = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)}, punkte_m={"Mitte": (8, 4, 1.2)})
    p.publikum["Parkett"] = Publikumsflaeche(ECKEN, raster_m=raster_m)
    p.berechne("T", "direktschall")
    p.berechne("K", "direktschall", "Parkett")
    return p


@pytest.fixture
def f(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(fenster, "SCHRITT_S", 60)  # keine Vorschau, auch auf langsamen Rechnern
    f = fenster.Fenster(saal(), Ansicht())
    f.meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: f.meldungen.append(text))
    f.zeige_ergebnis("T")
    f.zeige_ergebnis("K")
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def neu_gerechnet(p, name, *ort):
    kopie = replace(p, ergebnisse={})
    kopie.berechne(name, "direktschall", *ort)
    return kopie.kartenwerte(name)


def farben(f):
    """Zahl der Zellen der Karte im Saal."""
    teile = f._ansicht.szene._teile["karte"]
    return teile[0].GetMapper().GetInput().GetNumberOfCells() if teile else 0


def test_lauf_in_abschnitten():
    p = saal(raster_m=0.25)  # 32 x 32 Plaetze
    vorlage = p.ergebnisse["K"]
    p.quellen["PA"] = replace(p.quellen["PA"], position_m=(1, 2, 5))
    lauf = Direktschalllauf(p, "K", vorlage)
    schritte = 1
    while not lauf.rechne(0):
        assert not p.ist_aktuell("K")
        schritte += 1
    lauf.lege_ab()
    assert schritte == 11 and lauf.platzzahl == 1024 and lauf.je_platz_s > 0
    assert p.ist_aktuell("K") and p.ergebnisse["K"].flaeche == "Parkett"
    np.testing.assert_array_equal(p.kartenwerte("K"), neu_gerechnet(p, "K", "Parkett"))


def test_vorschau_im_groberen_raster():
    p = saal(raster_m=0.25)
    grob = vorschau(p, {"K": p.ergebnisse["K"]}, 4)
    assert len(grob.kartenwerte("K")) == 64 and len(p.kartenwerte("K")) == 1024
    np.testing.assert_allclose(grob.kartenwerte("K"), saal().kartenwerte("K"))
    # Viel zu grob fuer diese L-Form, deren Mitte ausserhalb liegt: nur so grob wie moeglich
    winkel = [(4, 0, 0), (12, 0, 0), (12, 1, 0), (5, 1, 0), (5, 8, 0), (4, 8, 0)]
    p.publikum["Parkett"] = Publikumsflaeche(winkel, raster_m=0.5)
    p.berechne("K", "direktschall", "Parkett")
    assert 0 < len(vorschau(p, {"K": p.ergebnisse["K"]}, 64).kartenwerte("K")) < 60
    # 0,1 ms je Platz und 0,1 s Zeit erlauben 1000 Plaetze: 16-mal weniger, also 4-mal so grob
    assert vielfaches_fuer(16_000, 1e-4, 0.1) == 4 and vielfaches_fuer(1000, 1e-4, 0.1) == 1


def test_schnittebene():
    p = saal()
    p.raum = bearbeiten.rechtecksaal(20, 8, 6)
    p.schnitte["S"] = Schnittebene(hoehe_m=2.0, raster_m=0.5)
    e = p.berechne("S", "direktschall", schnitt="S")
    p.quellen["PA"] = Quelle((1, 4, 4), 90)
    lauf = Direktschalllauf(p, "S", e)
    assert lauf.rechne(np.inf) and len(vorschau(p, {"S": e}, 2).kartenwerte("S")) == 160
    lauf.lege_ab()
    np.testing.assert_array_equal(p.kartenwerte("S"), neu_gerechnet(p, "S", None, "S"))


def test_aenderung_rechnet_sofort_neu(f):
    vorher = f.projekt.kartenwerte("K")
    f._setze_objekt("quelle", "PA", replace(f.projekt.quellen["PA"], verstaerkung_db=6), "gain")
    np.testing.assert_allclose(f.projekt.kartenwerte("K"), vorher + 6)
    assert f.projekt.ist_aktuell("T") and "Plätze" in f.beschriftung.text()
    f._zurueck()
    np.testing.assert_allclose(f.projekt.kartenwerte("K"), vorher)

    f.projekt.stumm = {"PA"}
    f._zeige_projekt()
    assert f.beschriftung.text() == "Alle Lautsprecher sind stumm." and not farben(f)
    f.projekt.stumm = set()
    f.live.setChecked(False)
    f._setze_objekt("quelle", "PA", Quelle((1, 4, 4), 90), "x")
    assert "veraltet" in f.beschriftung.text() and not f.projekt.ist_aktuell("T")
    f.live.setChecked(True)
    assert "Plätze" in f.beschriftung.text() and f.projekt.ist_aktuell("T")
    assert not f.meldungen


def test_andere_verfahren_nur_auf_anforderung(f):
    p = f.projekt
    p.raum = bearbeiten.rechtecksaal(20, 8, 6)
    p.berechne("R", "reflexionen", "Parkett")
    f._zeige_projekt()
    f.zeige_ergebnis("R")
    assert f.live.isHidden()
    f._setze_objekt("quelle", "PA", Quelle((1, 4, 4), 90), "x")
    assert not p.ist_aktuell("R") and "veraltet" in f.beschriftung.text()
    f.zeige_ergebnis("K")
    assert p.ist_aktuell("K") and not f.live.isHidden()


def test_ziehen(f):
    p = f.projekt
    f._ziehe("quelle", "PA", np.array([2.0, 4.0, 4.0]))
    e = p.ergebnisse["K"]
    assert p.ist_aktuell("K") and p.ist_aktuell("T") and farben(f) == 64
    np.testing.assert_array_equal(p.kartenwerte("K"), neu_gerechnet(p, "K", "Parkett"))
    f._ziehe("quelle", "PA", np.array([2.0, 4.0, 4.0]))
    assert p.ergebnisse["K"] is e  # derselbe Ort, nichts zu rechnen
    # Ein Hoerplatz aendert nur die Tabelle
    vorher = f.tafel.item(0, 1).text()
    f._ziehe("platz", "Mitte", np.array([4.0, 4.0, 1.2]))
    assert f.tafel.item(0, 1).text() != vorher and farben(f) == 64 and p.ergebnisse["K"] is e
    # Genau auf dem Lautsprecher gibt es keinen Pegel
    f._ziehe("platz", "Mitte", np.array([2.0, 4.0, 4.0]))
    assert not p.ist_aktuell("T") and not f.meldungen
    f._losgelassen()
    f._zurueck()
    f._zurueck()
    assert tuple(p.quellen["PA"].position_m) == (0, 4, 4) and p.ist_aktuell("K")


def test_vorschau_beim_ziehen(f, monkeypatch):
    app, p = QApplication.instance(), f.projekt
    p.publikum["Parkett"] = Publikumsflaeche(ECKEN, raster_m=0.25)
    f._zeige_projekt()
    assert len(p.kartenwerte("K")) == 1024
    monkeypatch.setattr(fenster, "RUHE_MS", 1)
    f._je_platz_s = 1.0  # als haette es zuletzt sehr lange gedauert
    f._ziehe("quelle", "PA", np.array([2.0, 4.0, 4.0]))
    assert "wird verfeinert" in f.beschriftung.text() and 0 < farben(f) < 100
    assert not p.ist_aktuell("K")
    # Ein weiterer Zug beginnt von vorn, am Ende gilt der letzte Ort
    erster = f._laeufe
    f._ziehe("quelle", "PA", np.array([3.0, 4.0, 4.0]))
    assert f._laeufe and f._laeufe is not erster
    f._losgelassen()
    ende = time.monotonic() + 30
    while f._vorschau:
        assert time.monotonic() < ende, "Rechnung wird nicht fertig"
        app.processEvents()
        time.sleep(0.005)
    assert farben(f) == 1024 and "wird verfeinert" not in f.beschriftung.text()
    np.testing.assert_array_equal(p.kartenwerte("K"), neu_gerechnet(p, "K", "Parkett"))


def test_variante_ohne_ergebnis_bleibt_leer(f):
    a, vorher = f.projekt, f.beschriftung.text()
    assert farben(f) and f.tafel.rowCount()
    f.lege_variante_an("B")
    b = f.projekt
    # Nichts vom anderen Stand uebernehmen und nichts ungefragt rechnen, auch nicht beim Aendern
    f._setze_objekt("quelle", "PA", replace(b.quellen["PA"], verstaerkung_db=3), "gain")
    assert not b.ergebnisse and not f.tafel.rowCount() and f._bild is None
    assert "in „B“ noch nicht gerechnet" in f.beschriftung.text()
    # Zurueck: die eigene Karte, auch wenn es zum Vergleich noch nichts gibt
    f.waehle_variante(a)
    assert f._bild is not None and f.tafel.rowCount() and f.gegen is b
    assert vorher in f.beschriftung.text() and "Ohne Differenz: In „B“" in f.beschriftung.text()
    f.waehle_variante(b)
    assert f._bild is None and not f.tafel.rowCount() and not f.meldungen


def test_variante_folgt_nach_der_ersten_rechnung(f, monkeypatch):
    a = f.projekt
    f.lege_variante_an("B")
    b = f.projekt
    for name, e in a.ergebnisse.items():
        b.berechne(name, e.verfahren, flaeche=e.flaeche or None)
    f.zeige_ergebnis("K")
    assert b.ist_aktuell("K") and "Mittel ±0,0 dB" in f.beschriftung.text()
    f._setze_objekt("quelle", "PA", replace(b.quellen["PA"], verstaerkung_db=3), "gain")
    assert "Mittel +3,0 dB" in f.beschriftung.text()
    assert f.tafel.item(0, 1).text().endswith("(+3,0)")
    # Auch die Vorschau zeigt den Unterschied, beide Staende im selben groben Raster
    f._je_platz_s = 1.0
    f._setze_objekt("quelle", "PA", replace(b.quellen["PA"], verstaerkung_db=5), "gain")
    assert "Mittel +5,0 dB" in f.beschriftung.text() and f._vorschau
    f.waehle_variante(a)
    assert f._vorschau is None and "Mittel −3,0 dB" not in f.beschriftung.text()
    assert not f.meldungen and nachfuehrung.VERFAHREN == a.ergebnisse["K"].verfahren
