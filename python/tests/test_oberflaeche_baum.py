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


@pytest.mark.parametrize("laenge_m, kante_m", [(10, 0.2), (30, 0.24), (100, 0.3)])
def test_wuerfel_am_hoerplatz_bleiben_kopfgross(monkeypatch, laenge_m, kante_m):
    QApplication.instance() or QApplication([])
    s, netze = szene.Szene(), []
    p = Projekt("Saal", quader(laenge_m, 12, 6, Material("Putz", 0.2)))
    p.punkte_m = {"P": (5, 6, 1.2)}
    netz = szene._netz
    monkeypatch.setattr(szene, "_netz", lambda e, n: netze.append(np.array(e)) or netz(e, n))
    s.zeige(p)
    mitte = [e.reshape(-1, 3) for e in netze]
    kanten = [np.ptp(e, axis=0) for e in mitte if np.allclose(e.mean(axis=0), (5, 6, 1.2))]
    assert np.allclose(kanten, kante_m) and len(kanten) == 1
