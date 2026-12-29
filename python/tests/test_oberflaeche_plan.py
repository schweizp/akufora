# SPDX-License-Identifier: GPL-3.0-or-later
"""Grundriss aus einem DXF-Plan: Umriss und Stirnwand waehlen, nachzeichnen, uebernehmen."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "ezdxf"):
    pytest.importorskip(paket, exc_type=ImportError)

import ezdxf  # noqa: E402
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox  # noqa: E402

from akufora import Projekt, lies_plan  # noqa: E402
from akufora.materialien import Eintrag  # noqa: E402
from akufora.oberflaeche import bauen, baumodus, bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.plandialog import KEIN_UMRISS, NACHGEZEICHNET, Plandialog  # noqa: E402

HOLZ = Eintrag("h", "Holz", "", {1000.0: 0.2}, "Test")
FERN = np.array([4000.0, 2000.0])  # Lage im Plan, m


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pfad(tmp_path):
    """Saal 12 x 20 m, ein kleiner Nebenraum und ein Saal aus Linien mit Tuerluecke."""
    return zeichne(tmp_path / "Halle.dxf")


def zeichne(pfad, einheit=ezdxf.units.MM):
    zeichnung = ezdxf.new(units=einheit)
    msp = zeichnung.modelspace()

    def zug(ecken, layer, **angaben):
        punkte = [tuple((np.array(e) + FERN) * 1000) for e in ecken]
        msp.add_lwpolyline(punkte, dxfattribs={"layer": layer}, **angaben)

    zug([(0, 0), (12, 0), (12, 20), (0, 20)], "Saal", close=True)
    zug([(15, 0), (20, 0), (20, 4), (15, 4)], "Neben", close=True)
    zug([(30, 9), (30, 0), (40, 0), (40, 15), (30, 15), (30, 10)], "Offen")
    zeichnung.saveas(pfad)
    return pfad


@pytest.fixture
def dialog(app, pfad):
    d = Plandialog(lies_plan(pfad), pfad.name)
    d.show()
    app.processEvents()
    yield d
    d.close()


def klicke(dialog, ort_m):
    bild, arten = dialog.bild, QEvent.Type
    ort = bild.bildort((np.array(ort_m) + FERN) * 1000)
    links, keine, ohne = (
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    bild.mousePressEvent(QMouseEvent(arten.MouseButtonPress, ort, ort, links, links, ohne))
    bild.mouseReleaseEvent(QMouseEvent(arten.MouseButtonRelease, ort, ort, links, keine, ohne))


def taste(dialog, nummer):
    ohne = Qt.KeyboardModifier.NoModifier
    QApplication.sendEvent(dialog.bild, QKeyEvent(QEvent.Type.KeyPress, nummer, ohne))


def masse(dialog):
    return bauen.grundmasse(dialog.plan)


def ok(dialog):
    return dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok)


def test_umriss_und_stirnwand_waehlen(dialog):
    assert masse(dialog) == (20, 12)  # der groesste, mit einer schmalen Seite vorn
    assert dialog.umriss.currentText() == "Saal, 240 m²"
    klicke(dialog, (12, 10))
    assert masse(dialog) == (12, 20)
    dialog.genauigkeit.setValue(0.2)
    assert masse(dialog) == (12, 20)  # die gewaehlte Stirnwand bleibt
    klicke(dialog, (17, 2))
    assert dialog.umriss.currentText() == "Neben, 20 m²" and masse(dialog) == (5, 4)
    dialog.stirnwand.setCurrentIndex(0)
    assert masse(dialog) == (4, 5)
    klicke(dialog, (25, 10))
    assert dialog.hinweis.text() == KEIN_UMRISS
    dialog.layer.item(0).setCheckState(Qt.CheckState.Unchecked)  # Neben
    assert dialog.bild.sichtbar == {"Saal", "Offen"}


def test_nachzeichnen(dialog):
    dialog.nachzeichnen.click()
    assert not ok(dialog).isEnabled()
    for ort in ((30.05, 0.05), (39.9, 0), (35, 7)):  # gegen die Luecke hilft nur zeichnen
        klicke(dialog, ort)
    assert dialog.bild.zug[1] == pytest.approx((np.array([40, 0]) + FERN) * 1000)
    taste(dialog, Qt.Key.Key_Backspace)
    klicke(dialog, (40, 15))
    klicke(dialog, (30, 15))
    klicke(dialog, (30, 0))  # wieder die erste
    assert dialog.bild.zug is None and not dialog.nachzeichnen.isChecked()
    assert dialog.umriss.currentText() == f"{NACHGEZEICHNET}, 150 m²"
    assert masse(dialog) == pytest.approx((15, 10)) and ok(dialog).isEnabled()
    dialog.nachzeichnen.click()
    klicke(dialog, (0, 0))
    taste(dialog, Qt.Key.Key_Escape)
    assert dialog.isVisible() and masse(dialog) == pytest.approx((15, 10))


def test_einheit(app, tmp_path, dialog):
    dialog.einheit.setCurrentText("Meter")
    assert dialog.plan is None and not ok(dialog).isEnabled()
    assert "vielleicht stimmt die Einheit nicht" in dialog.stand.text()
    ohne = Plandialog(lies_plan(zeichne(tmp_path / "ohne.dxf", 0)), "ohne.dxf")
    assert ohne.einheit.currentText() == "Millimeter" and masse(ohne) == (20, 12)
    assert "geschätzt" in ohne.einheitstext.text()


@pytest.fixture
def f(app):
    f = fenster.Fenster(Projekt(fenster.OHNE_NAMEN))
    yield f
    f.geaendert = False
    f.close()


def stimme_zu(monkeypatch, hoehe=7.0):
    hinweise = []

    def exec_(dialog):
        dialog.hoehe.setValue(hoehe)
        hinweise.append(dialog)
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(baumodus.Plandialog, "exec", exec_)
    return hinweise


def test_uebernehmen(f, pfad, monkeypatch):
    fragen = []
    ja = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or ja)
    dialoge = stimme_zu(monkeypatch)
    f.importiere_modell(pfad)  # ein 2D-Plan statt eines Modells
    assert len(fragen) == 1 and "2D-Plan" in fragen[0]
    p = f.projekt
    assert f.baut and f.auswahl == bauen.SAAL and p.name == "Halle"
    assert p.raum.volumen_m3 == pytest.approx(12 * 20 * 7) and p.raum.pruefe() == []
    assert p.saalplan.ecken_m == ((0, -6), (20, -6), (20, 6), (0, 6))
    # Der zweite Plan ersetzt den Saal, die Materialien bleiben
    f._neues_teil("buehne")
    p.raum = bearbeiten.weise_zu(p.raum, "Decke", HOLZ)
    p.nullpunkt_m, decke = (1.0, 0.0), bearbeiten.schichten(p.raum)["Decke"].material
    f.lade_plan(pfad)
    assert len(fragen) == 1 and dialoge[-1].hoehe.value() == 7
    assert p.saalplan.teile == () and p.nullpunkt_m == (0, 0)
    assert bearbeiten.schichten(p.raum)["Decke"].material == decke
    f._zurueck()
    assert [t.name for t in f.projekt.saalplan.teile] == ["Bühne"]


def test_unlesbar(f, tmp_path, monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: texte.append(a[2]))
    (tmp_path / "k.dxf").write_text("kein DXF", encoding="utf-8")
    f.lade_plan(tmp_path / "k.dxf")
    assert len(texte) == 1 and "Der Plan lässt sich nicht lesen" in texte[0]
    assert f.projekt.raum is None
