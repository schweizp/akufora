# SPDX-License-Identifier: GPL-3.0-or-later
"""EQ, Line-Arrays und Sub-Arrays in der Oberflaeche."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkRenderWindow  # noqa: E402

from akufora import (  # noqa: E402
    Glocke,
    Hochpass,
    LineArray,
    Luft,
    Projekt,
    Quelle,
    TerzEQ,
    kugel,
    lade_projekt,
    niere,
)
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.eigenschaften import ALLE  # noqa: E402
from akufora.oberflaeche.filterdialog import FLANKEN, Filterdialog  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402
from akufora.report import _achspegel_dba  # noqa: E402

BOX = Quelle((0, 0, 0), 100.0)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _eltern, _titel, text: texte.append(text))
    return texte


@pytest.fixture
def f(app, meldungen):
    f = fenster.Fenster(Projekt("x", raum=bearbeiten.rechtecksaal(20, 14, 10)))
    yield f
    f.geaendert = False
    f.close()


def test_sub_niere_loescht_hinten_aus():
    luft = Luft()
    p = Projekt("x", punkte_m={"vorne": (100, 0, 0), "hinten": (-101, 0, 0)}, luft=luft)
    p.gruppen["Subs"] = bearbeiten.sub_niere(BOX, 1.0, (0, 0, 0), luft)
    vorne, hinten = p.berechne("a", "direktschall").daten.terzpegel_db()
    band = 6  # 80 Hz
    assert vorne[band] - hinten[band] > 35
    # Vorne: 2 sin(k d) mal die einzelne Box
    k = 2 * np.pi * 10 ** (1.9) / luft.schallgeschwindigkeit_m_s
    allein = Projekt("y", quellen={"a": BOX}, punkte_m={"v": (100, 0, 0)}, luft=luft)
    einzeln = allein.berechne("a", "direktschall").daten.terzpegel_db()[0, band]
    assert vorne[band] - einzeln == pytest.approx(20 * np.log10(2 * np.sin(k)), abs=0.3)


def test_sub_reihe_steht_mittig():
    orte = [
        q.position_m for q in bearbeiten.sub_reihe(BOX, 3, 1.5, (4, 7, 0.5)).elemente().values()
    ]
    np.testing.assert_allclose(orte, [(4, 8.5, 0.5), (4, 7, 0.5), (4, 5.5, 0.5)])


def test_array_elemente_aendern():
    a = LineArray(BOX, (0, 0, 8), 0.3, [1, 2, 4])
    a = bearbeiten.mit_element(a, 3, gain_db=-3, filter_=[Hochpass(100)])
    assert a.gain_je_element_db == (0, 0, 0, -3) and a.filter_je_element[2:] == (
        (),
        (Hochpass(100),),
    )
    lang = bearbeiten.mit_anzahl(a, 6)
    assert lang.splay_grad == (1, 2, 4, 4, 4) and lang.gain_je_element_db == (0, 0, 0, -3, 0, 0)
    kurz = bearbeiten.mit_anzahl(a, 1)
    assert kurz.anzahl == 1 and kurz.gain_je_element_db == (0,)
    assert bearbeiten.mit_anzahl(kurz, 3).splay_grad == (0, 0)
    assert bearbeiten.mit_element(a, 2, splay_grad=3).splay_grad == (1, 3, 4)
    # Ohne Gain und Filter bleiben die Listen leer
    leer = bearbeiten.mit_element(a, 3, gain_db=0, filter_=[])
    assert leer.gain_je_element_db == () and leer.filter_je_element == ()


def test_array_im_fenster(app, f, meldungen, monkeypatch, tmp_path):
    def bediene(dialog):
        dialog.anzahl.setValue(4)
        dialog.typ.setCurrentIndex(dialog.typ.findText("Niere (einfach)"))
        return 1

    monkeypatch.setattr(QDialog, "exec", bediene)
    f._neues_array()
    assert f.auswahl == ("gruppe", "Line-Array 1")
    felder = f.eigenschaften.felder
    array = f.projekt.gruppen["Line-Array 1"]
    assert array.anzahl == 4 and array.position_m[2] == 8 and array.element.pegel_1m_db == 94
    felder["elemente"].item(2, 0).setText("2,5")
    app.processEvents()
    felder = f.eigenschaften.felder
    assert f.projekt.gruppen["Line-Array 1"].splay_grad == (0, 2.5, 0)
    assert felder["elemente"].item(3, 1).text() == "−2,5"  # Neigung, nur zu lesen
    felder["anzahl"].setValue(5)
    app.processEvents()
    assert f.projekt.gruppen["Line-Array 1"].anzahl == 5
    # Winkel, die das Flugwerk nicht zulaesst, aendern nichts
    feld = f.eigenschaften.felder["erlaubt"]
    feld.setText("0; 1; 2")
    feld.setModified(True)
    feld.editingFinished.emit()
    app.processEvents()
    assert "laesst das Flugwerk" in meldungen[0]
    assert f.projekt.gruppen["Line-Array 1"].erlaubte_splay_grad is None
    typ = f.eigenschaften.felder["typ"]
    typ.setCurrentIndex(typ.findText("Kugel (ungerichtet)"))
    app.processEvents()
    assert f.projekt.gruppen["Line-Array 1"].element.richtcharakteristik is kugel

    def filtere(dialog):
        dialog.fuege_ein(Hochpass(120.0))
        return 1

    monkeypatch.setattr(Filterdialog, "exec", filtere)
    f._aendere_filter("gruppe", "Line-Array 1", ALLE)
    f._aendere_filter("gruppe", "Line-Array 1", 4)
    array = f.projekt.gruppen["Line-Array 1"]
    assert array.filter == (Hochpass(120.0),) == array.filter_je_element[4]
    assert "Hochpass 120" in " ".join(
        w.text() for w in f.eigenschaften.widget().findChildren(fenster.QLabel)
    )
    f._verdoppele()
    assert f.projekt.gruppen["Line-Array 2"].position_m[1] == array.position_m[1] + 1
    assert f.speichere(tmp_path / "a.akufora")
    geladen = lade_projekt(tmp_path / "a.akufora").gruppen["Line-Array 1"]
    assert geladen.elemente() == array.elemente() and geladen.splay_grad == array.splay_grad


def test_subs_im_fenster(app, f, meldungen, monkeypatch):
    def bediene(dialog):
        dialog.anordnung.setCurrentIndex(1)
        return 1

    monkeypatch.setattr(QDialog, "exec", bediene)
    f._neues_subarray()
    f.eigenschaften.felder["boxen"].item(1, 5).setText("4")
    app.processEvents()
    hinten = f.projekt.gruppen["Subs 1"].quellen["hinten"]
    assert hinten.verzoegerung_s == pytest.approx(0.004) and hinten.invertiert
    f.eigenschaften.felder["boxen"].item(1, 6).setText("nein")
    app.processEvents()
    assert not f.projekt.gruppen["Subs 1"].quellen["hinten"].invertiert
    f.eigenschaften.felder["pegel"].setValue(110)
    app.processEvents()
    pegel = [_achspegel_dba(q) for q in f.projekt.gruppen["Subs 1"].quellen.values()]
    assert pegel == pytest.approx([110, 110])
    # Ein Name, den schon ein Element traegt, laesst das Projekt unveraendert
    f._fuege_ein("quelle", "Lautsprecher", BOX)
    f._benenne_um("quelle", "Lautsprecher 1", "Subs 1 vorne")
    f._setze_objekt("gruppe", "Subs", bearbeiten.sub_reihe(BOX, 2, 1, (0, 0, 0)), "x")
    f._benenne_um("quelle", "Lautsprecher 1", "PA 1")
    f._benenne_um("gruppe", "Subs", "PA")
    assert len(meldungen) == 2 and "zweimal" in meldungen[1]
    assert set(f.projekt.gruppen) == {"Subs 1", "Subs"} and "PA 1" in f.projekt.quellen
    f.projekt.alle_quellen()


def test_filterdialog(app):
    dialog = Filterdialog("Box", [Hochpass(80.0)])
    dialog.felder["frequenz_hz"].setValue(100)
    dialog.felder["flanke"].setCurrentText("Butterworth 18 dB/Okt.")
    assert dialog.filter == (Hochpass(100.0, 3, "butterworth"),)
    kurve = dialog.kurve
    assert np.interp(100, kurve.frequenz_hz, kurve.pegel_db) == pytest.approx(-3.01, abs=0.02)
    dialog.fuege_ein(Glocke(1000.0, 0.0))
    dialog.felder["verstaerkung_db"].setValue(6)
    assert np.interp(1000, kurve.frequenz_hz, kurve.pegel_db) == pytest.approx(6, abs=0.02)
    assert dialog.liste.count() == 2 and "+6" in dialog.liste.item(1).text()
    dialog.fuege_ein(TerzEQ([0.0] * 28))
    tafel = dialog.felder["terzen"]
    tafel.item(17, 0).setText("-3,5")
    tafel.item(18, 0).setText("viel")
    assert dialog.filter[2].pegel_db[16:19] == (0, -3.5, 0) and tafel.item(18, 0).text() == "0,0"
    dialog.liste.setCurrentRow(0)
    dialog.entferne()
    assert [type(x) for x in dialog.filter] == [Glocke, TerzEQ]
    dialog.show()
    app.processEvents()
    assert not dialog.grab().isNull()
    dialog.close()
    for bauart, ordnung in FLANKEN.values():
        Hochpass(100, ordnung, bauart)


def test_gruppe_in_3d_anfassen():
    szene, grafik = Szene(), vtkRenderWindow()
    grafik.AddRenderer(szene.bild)
    array = LineArray(Quelle((0, 0, 0), richtcharakteristik=niere), (3, 4, 7), 0.4, [2] * 7)
    p = Projekt("x", raum=bearbeiten.rechtecksaal(20, 14, 10), gruppen={"PA": array})
    szene.zeige(p)
    szene.blicke("schraeg")
    unten = array.elemente()["8"].position_m
    ((x, y),) = szene.bildlage([unten], 1.5)
    assert szene.treffer(x, y, 1.5) == ("gruppe", "PA")
    szene.auswahl = ("gruppe", "PA")
    ort, punkt = szene.griff(x, y, 1.5)
    np.testing.assert_allclose(ort, array.position_m)
    np.testing.assert_allclose(punkt, unten)
    bearbeiten.verschiebe(p, "gruppe", "PA", (5, 4, 7))
    assert p.gruppen["PA"].position_m == (5, 4, 7)
