# SPDX-License-Identifier: GPL-3.0-or-later
"""Besetzung der Publikumsflaechen im Fenster."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from akufora.direktschall import Quelle
from akufora.geometrie import Material, quader
from akufora.oberflaeche import besetzung, fenster
from akufora.projekt import Projekt
from akufora.publikum import Publikumsflaeche

RECHTECK = [(2, 1, 0), (8, 1, 0), (8, 5, 0), (2, 5, 0)]


@pytest.fixture(autouse=True)
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def haupt():
    raum = quader(10, 6, 4, Material("Holz", 0.1))
    p = Projekt("Saal", raum, {"L": Quelle((1, 1, 2))}, publikum={"P": Publikumsflaeche(RECHTECK)})
    f = fenster.Fenster(p)
    yield f
    f.geaendert = False
    f.close()


def waehle(f, wahl):
    f.auswahl = ("flaeche", "P")
    f._zeige_projekt()
    feld = f.eigenschaften.felder["besetzung"]
    feld.setCurrentIndex(feld.findData(wahl))
    feld.activated.emit(feld.currentIndex())
    QApplication.processEvents()
    return f.eigenschaften.felder


def test_besetzung_unter_eigenschaften(haupt):
    f = haupt
    felder = waehle(f, "ptb-456")
    assert f.projekt.publikum["P"].material.eintrag.kennung == "ptb-456"
    assert felder["besetzung"].currentData() == "ptb-456"
    assert "α" in felder["besetzungstext"].text()
    f.zurueck.trigger()
    assert f.projekt.publikum["P"].material is None
    waehle(f, "ptb-457")
    waehle(f, besetzung.WIE_BODEN)
    assert f.projekt.publikum["P"].material is None


def test_anderes_material(haupt, monkeypatch):
    material = Material("Filz", 0.4)
    antwort = [None]
    monkeypatch.setattr(besetzung, "frage_material", lambda *a: antwort[0])
    felder = waehle(haupt, besetzung.ANDERES)
    assert felder["besetzung"].currentData() == besetzung.WIE_BODEN  # abgebrochen
    antwort[0] = material
    felder = waehle(haupt, besetzung.ANDERES)
    assert haupt.projekt.publikum["P"].material is material
    assert felder["besetzung"].currentText() == "Filz"
    waehle(haupt, "jetzt")
    assert haupt.projekt.publikum["P"].material is material


def test_warnung_vor_dem_rechnen(haupt, monkeypatch):
    f, fragen, gestartet, antwort = haupt, [], [], [QMessageBox.StandardButton.No]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort[0])
    monkeypatch.setattr(f, "rechne", lambda: gestartet.append(1))
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    f._rechne_oder_brich_ab()
    assert not fragen and gestartet == [1]
    f.verfahren.setCurrentIndex(f.verfahren.findData("reflexionen"))
    assert "P" in f._erklaerung.text().split("\n\n")[-1]
    f._rechne_oder_brich_ab()
    assert len(fragen) == 1 and "\n\nP\n\n" in fragen[0] and gestartet == [1]
    antwort[0] = QMessageBox.StandardButton.Yes
    f._rechne_oder_brich_ab()
    f._rechne_oder_brich_ab()
    assert len(fragen) == 2 and gestartet == [1, 1, 1]  # einmal bestaetigt genuegt


def test_neue_flaeche_fragt(haupt, monkeypatch):
    f = haupt
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: (a[3][0], True))
    wahl = [""]

    def antworte(dialog):
        if wahl[0] is None:
            return 0
        dialog.wahlen[wahl[0]].setChecked(True)
        return 1

    monkeypatch.setattr(besetzung.Besetzungsdialog, "exec", antworte)
    for wahl[0], kennung in (("", ""), ("ptb-457", "ptb-457")):
        f._neue_flaeche()
        assert besetzung.kennung(f.projekt.publikum[f.auswahl[1]].material) == kennung
    wahl[0] = None
    vorher = len(f.projekt.publikum)
    f._neue_flaeche()
    assert len(f.projekt.publikum) == vorher


def test_bestuhlter_boden_fragt_nicht():
    from akufora.benutzerdatenbank import Benutzerdatenbank

    stuhl = Benutzerdatenbank().alle_materialien()["vorlaender-chairs_wooden"].material()
    flaeche = Publikumsflaeche(RECHTECK)
    assert besetzung.auf_blankem_boden(quader(10, 6, 4, Material("Holz", 0.1)), flaeche)
    for material in (stuhl, Material("Polster", 0.6)):
        assert besetzung.frage_besetzung(quader(10, 6, 4, material), flaeche, None) == (True, None)
