# SPDX-License-Identifier: GPL-3.0-or-later
"""Flaechen einzeln auswaehlen und in andere Schichten legen."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget  # noqa: E402

from akufora import Material, Polygon, Projekt, Raum  # noqa: E402
from akufora.oberflaeche import bearbeiten  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402

SEITE = 1.5
PUTZ, HOLZ = Material("Putz", 0.02), Material("Holz", 0.1)


class Ansicht(QWidget):
    angeklickt, losgelassen = Signal(str, str), Signal()
    gezogen, gezeigt = Signal(str, str, object), Signal(object, object)
    gerichtet, gemessen = Signal(str, str, object), Signal(bool)
    gebaut = Signal(str, object)
    stelle_gezeigt, stelle_gewaehlt = Signal(object), Signal(object)
    flaeche_angeklickt = Signal(object)

    def __init__(self):
        super().__init__()
        self.szene, self.misst, self.waehlt_flaechen = Szene(), False, False

    def aktualisiere(self):
        pass

    def schliesse(self):
        pass


def saal() -> Raum:
    """Quader 10 x 8 x 4 m, alles Putz; der Boden aus zwei Teilen, in der Wand x = 0 eine Tuer.

    Die Tuer ist 1 m breit und 2 m hoch, die Wand hat dort eine Aussparung bis zum Boden.
    """
    e = [(0, 0, 0), (10, 0, 0), (10, 8, 0), (0, 8, 0), (0, 0, 4), (10, 0, 4), (10, 8, 4), (0, 8, 4)]
    tuer = [(0, 3, 0), (0, 4, 0), (0, 4, 2), (0, 3, 2)]
    wand = [e[0], tuer[0], tuer[3], tuer[2], tuer[1], e[3], e[7], e[4]]
    flaechen = [
        [e[0], e[1], e[2]], [e[0], e[2], e[3], tuer[1], tuer[0]], [e[4], e[7], e[6], e[5]],
        wand, tuer,
        [e[1], e[5], e[6], e[2]], [e[0], e[4], e[5], e[1]], [e[3], e[2], e[6], e[7]],
    ]  # fmt: skip
    namen = ["", "", "Decke", "", "Tür", "", "", ""]
    return Raum(
        [Polygon(np.array(f, float), PUTZ, n) for f, n in zip(flaechen, namen, strict=True)]
    )


def flaeche(raum, schicht):
    return bearbeiten.schichten(raum)[schicht].flaeche_m2


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = Fenster(ansicht=Ansicht())
    f.setze_projekt(Projekt("Saal", saal()))
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def test_saal_ist_geschlossen():
    raum = saal()
    assert raum.pruefe() == [] and raum.volumen_m3 == pytest.approx(320)


def test_ebene_teile():
    raum = saal()
    teile = [sorted(t.tolist()) for t in bearbeiten.ebene_teile(raum)]
    assert sorted(teile) == [[0, 1], [2], [3, 4], [5], [6], [7]]
    # Eine andere Schicht trennt, und getrennte Flaechen derselben Ebene bleiben getrennt
    teile = [t.tolist() for t in bearbeiten.ebene_teile(bearbeiten.ordne_zu(raum, [4], "Tür"))]
    assert [3] in teile and [4] in teile
    boden = [[(x, 0, 0), (x + 1, 0, 0), (x + 1, 1, 0), (x, 1, 0)] for x in (0, 1, 3)]
    # beruehrt das zweite Quadrat nur mit einer Ecke mitten auf dessen Kante
    boden.append([(1.2, 1, 0), (1.8, 1, 0), (1.5, 2, 0)])
    raum = Raum([Polygon(np.array(b, float), PUTZ) for b in boden])
    assert sorted(sorted(t.tolist()) for t in bearbeiten.ebene_teile(raum)) == [[0, 1, 3], [2]]


def test_ordne_zu():
    raum = bearbeiten.ordne_zu(saal(), [4], " Tür ")
    assert flaeche(raum, "Tür") == pytest.approx(2) and flaeche(raum, "Putz") == pytest.approx(302)
    assert raum.flaechen[4].material.absorptionsgrad == 0.02  # behaelt das bisherige Material
    assert raum.volumen_m3 == pytest.approx(320)
    # In eine vorhandene Schicht: Es gilt deren Material
    raum = bearbeiten.mit_materialien(raum, {"Tür": Material("Tür", 0.1)})
    raum = bearbeiten.ordne_zu(raum, [2], "Tür")
    assert raum.flaechen[2].material.absorptionsgrad == 0.1
    assert flaeche(raum, "Tür") == pytest.approx(82)
    # Neue Schicht aus mehreren: noch ohne Material
    raum = bearbeiten.ordne_zu(raum, [2, 5], "Neu")
    assert not bearbeiten.schichten(raum)["Neu"].zugewiesen
    for nummern, ziel in ([], "x"), ([1], " "):
        with pytest.raises(ValueError):
            bearbeiten.ordne_zu(raum, nummern, ziel)


def test_im_bild_und_in_der_liste(f):
    f.umgruppieren.trigger()
    d, ansicht = f.flaechenwahl, f._ansicht
    assert ansicht.waehlt_flaechen and d.liste.rowCount() == 6 and not d.knopf.isEnabled()
    assert [d.liste.item(0, s).text() for s in range(5)] == [
        "Fläche 1", "Putz", "80,0", "nach oben", "0,0 m",
    ]  # fmt: skip
    # Klick auf den Boden: beide Dreiecke, im Bild und in der Liste
    ansicht.szene.blicke("schraeg")
    ((x, y),) = ansicht.szene.bildlage([(5, 2, 0)], SEITE)
    ansicht.flaeche_angeklickt.emit(ansicht.szene.flaeche(x, y, SEITE))
    assert d.nummern == {0, 1} == ansicht.szene.markiert
    assert [i.row() for i in d.liste.selectionModel().selectedRows()] == [0]
    assert d.stand.text() == "1 Fläche ausgewählt, 80,0 m²"
    ansicht.flaeche_angeklickt.emit(None)  # daneben
    assert d.nummern == {0, 1}
    ansicht.flaeche_angeklickt.emit(1)
    assert not d.nummern
    # Die Decke ist von oben nicht zu treffen, in der Liste schon
    zeile = next(z for z in range(6) if d.liste.item(z, 0).text() == "Decke")
    d.liste.selectRow(zeile)
    assert ansicht.szene.markiert == {2}
    d.ziel.setEditText("Decke")
    assert "bisherigen Material" in d.folge.text()
    d.knopf.click()
    assert flaeche(f.projekt.raum, "Decke") == pytest.approx(80)
    assert not d.nummern and d.ziel.findText("Decke") >= 0 and f.geaendert
    f._zurueck()
    assert list(bearbeiten.schichten(f.projekt.raum)) == ["Putz"]
    assert d.schicht.count() == 2
    d.close()
    assert f.flaechenwahl is None and not ansicht.waehlt_flaechen and not ansicht.szene.markiert


def test_tuer_in_der_wand(f):
    """Liegt die Tuer in derselben Ebene, trennt sie nur die Auswahl einzelner Teilflaechen."""
    f._gruppiere_um()
    d = f.flaechenwahl
    d.schalte(4)
    assert d.nummern == {3, 4}
    d.leeren.click()
    d.einzeln.setChecked(True)
    assert d.liste.rowCount() == 8
    d.schalte(4)
    assert d.nummern == {4} and d.stand.text() == "1 Fläche ausgewählt, 2,0 m²"
    d.ziel.setEditText("Holz")
    d.knopf.click()
    assert flaeche(f.projekt.raum, "Holz") == pytest.approx(2)
    # Nur eine Schicht zeigen; die Auswahl ausserhalb davon bleibt
    d.schalte(0)
    d.schicht.setCurrentIndex(d.schicht.findData("Holz"))
    assert d.liste.rowCount() == 1 and d.nummern == {0}
    d.liste.selectRow(0)
    assert d.nummern == {0, 4}
    d.ziel.setEditText("Putz")
    assert "Material der Schicht" in d.folge.text()


def test_anderer_raum_leert_die_auswahl(f):
    f._gruppiere_um()
    f.flaechenwahl.schalte(0)
    f._setze_raum(bearbeiten.rechtecksaal(20, 10, 5))
    assert not f.flaechenwahl.nummern and f.flaechenwahl.liste.rowCount() == 6
    f.messen.setChecked(True)  # Klicks setzen jetzt Messpunkte
    assert f.flaechenwahl is None and f._ansicht.misst
    f._gruppiere_um()
    assert not f.messen.isChecked() and not f._ansicht.misst
    f.setze_projekt(Projekt("leer"))
    assert f.flaechenwahl is None and not f.umgruppieren.isEnabled()


def test_schicht_umbenennen(f, monkeypatch):
    f.projekt.raum = bearbeiten.ordne_zu(f.projekt.raum, [4], "Tür")
    f.sichtbarkeit["Tür"] = 0.25
    f.waehle("schicht", "Tür")
    feld = f.eigenschaften.felder["name"]
    feld.setText("Saaltür")
    feld.editingFinished.emit()
    f.eigenschaften.erledige()
    assert f.auswahl == ("schicht", "Saaltür") and f.sichtbarkeit == {"Saaltür": 0.25}
    assert flaeche(f.projekt.raum, "Saaltür") == pytest.approx(2)
    texte = []
    monkeypatch.setattr(QMessageBox, "exec", lambda b: texte.append(b.text()))
    monkeypatch.setattr(f, "_melde", texte.append)
    f._benenne_um("schicht", "Saaltür", "Putz")
    assert "gibt es schon" in texte[0] and "Saaltür" in bearbeiten.schichten(f.projekt.raum)
