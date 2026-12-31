# SPDX-License-Identifier: GPL-3.0-or-later
"""Projektbaum und Tabelle: Sie bleiben stehen und zeigen dieselbe Auswahl wie das 3D-Bild."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem  # noqa: E402

from akufora import Projekt, Quelle  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.oberflaeche import szene  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.publikum import Publikumsflaeche  # noqa: E402
from akufora.schnitt import Schnittebene  # noqa: E402


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = Fenster()
    p = Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2)))
    p.quellen = {f"L{i:02}": Quelle((1 + i / 2, 3, 3)) for i in range(30)}
    p.punkte_m = {f"P{i:02}": (5 + i / 4, 6, 1.2) for i in range(30)}
    f.setze_projekt(p)
    f.show()
    app.processEvents()
    yield f
    f.geaendert = False
    f.close()


def sichtbar(f, art, name) -> bool:
    QApplication.processEvents()
    flaeche = f.baum.visualItemRect(f._suche_eintrag(art, name))
    return f.baum.viewport().rect().contains(flaeche)


def rolle_zu(f, art, name):
    f.baum.scrollToItem(f._suche_eintrag(art, name), f.baum.ScrollHint.PositionAtCenter)
    QApplication.processEvents()


def test_baum_bleibt_bei_eingaben_stehen(f):
    f.waehle("quelle", "L15")
    rolle_zu(f, "quelle", "L15")
    vorher = f.baum.verticalScrollBar().value()
    assert vorher > 0
    for x in (2.0, 2.5):
        with f._aenderung():
            f.projekt.quellen["L15"] = Quelle((x, 3, 3))
        assert sichtbar(f, "quelle", "L15") and f.baum.verticalScrollBar().value() == vorher


def test_baum_bleibt_beim_ausschalten_stehen(f):
    """Mit echtem Klick auf das Kaestchen; gewaehlt ist etwas, das weit weg steht."""
    f.waehle("platz", "P20")
    rolle_zu(f, "quelle", "L20")
    vorher = f.baum.verticalScrollBar().value()
    eintrag = f._suche_eintrag("quelle", "L20")
    option = QStyleOptionViewItem()
    option.initFrom(f.baum)
    option.rect = f.baum.visualItemRect(eintrag)
    option.features = QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
    kasten = f.baum.style().subElementRect(
        QStyle.SubElement.SE_ItemViewItemCheckIndicator, option, f.baum
    )
    QTest.mouseClick(f.baum.viewport(), Qt.MouseButton.LeftButton, pos=kasten.center())
    QTest.qWait(50)
    assert f.projekt.stumm == {"L20"}
    assert sichtbar(f, "quelle", "L20") and f.baum.verticalScrollBar().value() == vorher


def test_baum_zeigt_was_im_bild_gewaehlt_wird(f):
    rolle_zu(f, "quelle", "L00")
    f._waehle_im_bild("platz", "P25")
    assert sichtbar(f, "platz", "P25")
    f.setze_projekt(Projekt("Leer"))  # kuerzerer Baum
    QApplication.processEvents()
    assert f.baum.verticalScrollBar().value() == 0


def zeile(f) -> str | None:
    felder = f.tafel.selectedItems()
    return felder[0].text() if felder else None


def test_tabelle_und_bild_zeigen_denselben_hoerplatz(f):
    f.projekt.berechne("D", "direktschall")
    f._zeige_projekt()
    f.zeige_ergebnis("D")
    assert zeile(f) is None
    f._waehle_im_bild("platz", "P07")
    assert zeile(f) == "P07"
    f.tafel.setFocus()
    f.tafel.selectRow(3)
    assert f.auswahl == ("platz", "P03")
    assert sichtbar(f, "platz", "P03") and f.details.was.name == "P03"
    QTest.keyClick(f.tafel, Qt.Key.Key_Down)
    assert f.auswahl == ("platz", "P04")
    f._fuelle_tabelle()  # nach einer neuen Rechnung bleibt sie markiert
    assert zeile(f) == "P04"
    f.waehle("quelle", "L01")
    assert zeile(f) is None
    f.waehle()
    del f.projekt.punkte_m["P03"]  # steht nur noch im alten Ergebnis
    f.tafel.selectRow(3)
    assert f.auswahl is None


@pytest.mark.parametrize("laenge_m", [10, 30, 100])
def test_alle_wuerfel_sind_gleich_gross(laenge_m):
    """Plaetze, Griffe, Ziel, Schnittebenen, Messpunkte und Nullpunkt, in jedem Saal."""
    QApplication.instance() or QApplication([])
    s = szene.Szene()
    p = Projekt("Saal", quader(laenge_m, 12, 6, Material("Putz", 0.2)))
    p.punkte_m = {"P": (5, 6, 1.2)}
    p.quellen = {"L": Quelle((1, 6, 4), 100, 0, -20)}
    p.publikum = {"Parkett": Publikumsflaeche([(3, 2, 0), (9, 2, 0), (9, 10, 0), (3, 10, 0)])}
    p.schnitte = {"S": Schnittebene(von_m=(2, 1), bis_m=(2, 11))}
    s.messpunkte = [(None, np.array([4.0, 5.0, 0.0]))]
    kamera = s.bild.GetActiveCamera()
    kamera.SetViewAngle(30)
    # Ohne Auswahl Platz, Schnittebene, Messpunkt, Nullpunkt; dazu Ziel, Griffe, Von und Bis
    for auswahl, anzahl in (
        (None, 4),
        (("quelle", "L"), 5),
        (("flaeche", "Parkett"), 13),
        (("schnitt", "S"), 6),
    ):
        s.auswahl = auswahl
        s.zeige(p)
        s._zeichne_messung()
        wuerfel = sum(s._wuerfel.values(), [])
        assert len(wuerfel) == anzahl
        for hoehe_m in (12, 300):  # von oben, aus der Naehe und von weit weg
            kamera.SetPosition(5, 6, hoehe_m)
            kamera.SetFocalPoint(5, 6, 0)
            s.passe_wuerfel_an()
            for w in wuerfel:
                kante_m = np.ptp(np.reshape(w.GetBounds(), (3, 2)), axis=1)
                bildhoehe_m = 2 * np.tan(np.radians(15)) * (hoehe_m - w.GetPosition()[2])
                soll_m = 0.15 if hoehe_m == 12 else szene.WUERFEL_BILD * bildhoehe_m
                assert np.allclose(kante_m, soll_m)
