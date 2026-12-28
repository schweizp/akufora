# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprachpegel und Stoergeraeusch fuer den STI in der Oberflaeche."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora import (  # noqa: E402
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Sprachsituation,
    lade_projekt,
    nr_kurve,
    quader,
)
from akufora.oberflaeche import fenster  # noqa: E402
from akufora.oberflaeche.sprachdialog import (  # noqa: E402
    EIGENE,
    GRENZKURVE,
    IN_1M,
    KEINES,
    Sprachangaben,
)


@pytest.fixture(scope="module")
def gerechnet():
    p = Projekt("A", raum=quader(12, 8, 5, Material("Putz", 0.3, 0.3)))
    p.quellen["PA"] = Quelle((1, 4, 3), 100)
    p.punkte_m = {"Vorne": (4, 4, 1.2), "Hinten": (10, 3, 1.2)}
    p.publikum["Parkett"] = Publikumsflaeche([(3, 1, 0), (11, 1, 0), (11, 7, 0), (3, 7, 0)],
                                             raster_m=2)  # fmt: skip
    angaben = {"strahlen": 2000, "radius_m": 0.8}
    p.berechne("Plaetze", **angaben)
    p.berechne("Flaeche", flaeche="Parkett", **angaben)
    return p


@pytest.fixture
def p(gerechnet):
    kopie = gerechnet.variante("A")
    kopie.ergebnisse = dict(gerechnet.ergebnisse)
    return kopie


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def waehle(dialog, daten):
    zeilen = [dialog._daten(i) for i in range(dialog.ort.count())]
    dialog.ort.setCurrentIndex(zeilen.index(daten))


def test_pegel_am_platz(app, p):
    d = Sprachangaben(p, "Flaeche")
    assert d.situation() == Sprachsituation() and "zu gut" in d.hinweis.text()
    # Mit Stoergeraeusch schlaegt der Dialog den Pegel im Mittel des gezeigten Ergebnisses vor
    d.stoerung.setCurrentIndex(GRENZKURVE)
    d.nr.setValue(40)
    assert d.situation().stoerpegel_db == nr_kurve(40)
    assert d._ort == ("Flaeche", None) and d.pegel.value() == 70
    p.sprache = d.situation()
    mittel = 10 * np.log10(np.mean(10 ** (p.kartenwerte("Flaeche", "sprachpegel") / 10)))
    assert mittel == pytest.approx(70, abs=1e-6)
    # An einem anderen Ort dieselbe Sprache, nur der Pegel dort steht im Feld
    waehle(d, ("Plaetze", "Hinten"))
    hinten = p.kartenwerte("Plaetze", "sprachpegel")[1]
    assert d.pegel.value() == pytest.approx(hinten, abs=0.051)
    vorher = d.situation().sprachpegel_1m_dba
    waehle(d, IN_1M)
    assert d.pegel.value() == pytest.approx(vorher, abs=0.051)
    waehle(d, None)
    assert d.situation().sprachpegel_1m_dba is None and "Achtung" in d.hinweis.text()


def test_oeffnet_mit_dem_gespeicherten(app, p):
    p.sprache = Sprachsituation(nr_kurve(30))
    p.stelle_sprachpegel_ein("Plaetze", 65)
    d = Sprachangaben(p, "Plaetze")
    assert (d.stoerung.currentIndex(), d.nr.value(), d.pegel.value()) == (GRENZKURVE, 30, 65)
    assert d._ort == ("Plaetze", None)
    assert d.situation().sprachpegel_1m_dba == pytest.approx(p.sprache.sprachpegel_1m_dba)
    eigene = (50, 45, 40, 35, 30, 25, 20)
    p.sprache = Sprachsituation(eigene)
    d = Sprachangaben(p)
    assert d.stoerung.currentIndex() == EIGENE and d.situation() == p.sprache
    # Oktaven A-bewertet 33,9; 36,4; 36,8; 35,0; 31,2; 26,0; 18,9, zusammen 42,2 dB(A)
    assert float(d.summe.text().split()[0].replace(",", ".")) == pytest.approx(42.2, abs=0.3)
    # Ohne passendes Ergebnis bleibt nur 1 m
    leer = Projekt("leer", quellen={"PA": Quelle((0, 0, 0))})
    d = Sprachangaben(leer)
    d.stoerung.setCurrentIndex(GRENZKURVE)
    assert d._ort == IN_1M and d.situation().sprachpegel_1m_dba == 66
    d.stoerung.setCurrentIndex(KEINES)
    assert d.summe.text() == "–" and d.situation().stoerpegel_db is None


def test_im_fenster(app, p, monkeypatch, tmp_path):
    f = fenster.Fenster(p)
    f.zeige_ergebnis("Plaetze")
    assert "STI ohne Störgeräusch" in f.beschriftung.text() and f.sprachknopf.isEnabled()
    ohne = f.tafel.item(1, 7).text()
    f.lege_variante_an("B")
    b = f.projekt

    def bediene(dialog):
        dialog.stoerung.setCurrentIndex(GRENZKURVE)
        dialog.nr.setValue(50)
        dialog.pegel.setValue(60)
        assert dialog.alle.isChecked()  # beide Staende stimmten ueberein
        return 1

    monkeypatch.setattr(Sprachangaben, "exec", bediene)
    f._stelle_sprache_ein()
    assert p.sprache == b.sprache and p.sprache.stoerpegel_db == nr_kurve(50)
    f.waehle_variante(p)
    f.vergleich.setCurrentIndex(0)  # ohne Differenz zu B
    f.zeige_ergebnis("Plaetze")
    mit = f.tafel.item(1, 7).text()
    assert float(mit.replace(",", ".")) < float(ohne.replace(",", ".")) - 0.05
    assert "Störgeräusch" in f.beschriftung.text() and "ohne" not in f.beschriftung.text()
    f.zeige_ergebnis("Flaeche")
    f.groesse.setCurrentIndex(f.groesse.findData("sti"))
    f._kartentakt.timeout.emit()
    assert "dB(A) in 1 m, Störgeräusch" in f.beschriftung.text()
    # Nur dieser Stand, und beides steht in der Projektdatei
    f.setze_sprache(Sprachsituation())
    assert f.geaendert and "ohne Störgeräusch" in f.beschriftung.text()
    f.speichere(tmp_path / "a.akufora")
    neu = lade_projekt(tmp_path / "a.akufora")
    assert neu.sprache == Sprachsituation() and neu.varianten[0].sprache == b.sprache
    f.geaendert = False
    f.close()
