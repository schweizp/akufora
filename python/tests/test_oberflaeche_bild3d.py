# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht, die in ein Bild zeichnet (Weg fuer macOS)."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

import numpy as np  # noqa: E402
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora.oberflaeche import merkliste  # noqa: E402
from akufora.oberflaeche.ansicht3d import Ansicht3D  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402

# Ohne brauchbares OpenGL zeichnet VTK nichts oder stuerzt ab. Auf den Mac-Rechnern der CI geht es.
OHNE_GRAFIK = {"win32": "CI" in os.environ, "linux": "DISPLAY" not in os.environ}


def _dunkle_mitte(bild) -> tuple[float, float]:
    """Schwerpunkt aller Punkte, die nicht Hintergrund sind, als Anteil von Breite und Hoehe."""
    grund, punkte = bild.pixel(0, 0), []
    for x in range(0, bild.width(), 4):
        punkte += [(x, y) for y in range(0, bild.height(), 4) if bild.pixel(x, y) != grund]
    assert punkte, "leeres Bild"
    return tuple(sum(p[i] for p in punkte) / len(punkte) / g for i, g in
                 enumerate((bild.width(), bild.height())))  # fmt: skip


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_tasten_von_vtk_aendern_blick_und_darstellung_nicht():
    app = QApplication.instance() or QApplication([])
    ansicht = Ansicht3D(ueber_bild=True)
    ansicht.szene.zeige(beispielprojekt())
    ansicht.szene.blicke("schraeg")
    ansicht.resize(400, 300)
    ansicht.show()
    app.processEvents()
    bild = ansicht.szene.bild

    def zustand():  # keine Bildpunkte: Nicht jeder Rechner zeichnet zweimal genau gleich
        kamera = bild.GetActiveCamera()
        blick = kamera.GetPosition(), kamera.GetFocalPoint(), kamera.GetViewUp()
        teile = bild.GetActors()
        arten = [teile.GetItemAsObject(i).GetProperty().GetRepresentation()
                 for i in range(teile.GetNumberOfItems())]  # fmt: skip
        return blick, arten

    bekommen = []
    for ereignis in ("KeyPressEvent", "CharEvent"):
        ansicht.GetRenderWindow().GetInteractor().AddObserver(
            ereignis, lambda *_: bekommen.append(1)
        )
    ansicht.setFocus()
    vorher = zustand()
    assert vorher[1]
    for taste in "wsrflpjeq3":
        QTest.keyClicks(ansicht, taste)
        app.processEvents()
        assert zustand() == vorher and not bekommen, taste
    assert not ansicht.focusPolicy() & Qt.FocusPolicy.TabFocus  # Tabulator haelt hier nicht an
    ansicht.schliesse()


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_ansicht_ueber_ein_bild_zeigt_dreht_und_folgt_der_groesse():
    app = QApplication.instance() or QApplication([])
    ansicht = Ansicht3D(ueber_bild=True)
    ansicht.szene.zeige(beispielprojekt())
    ansicht.szene.blicke("schraeg")
    ansicht.resize(400, 300)
    ansicht.show()
    app.processEvents()
    vorher = ansicht.grab().toImage()
    assert ansicht.angezeigt
    assert _dunkle_mitte(vorher) == pytest.approx((0.5, 0.5), abs=0.15)

    # Ein neues Bild loest genau ein Anzeigen aus und nicht wieder ein neues Bild
    bilder = []
    ansicht.GetRenderWindow().AddObserver("EndEvent", lambda *_: bilder.append(1))
    ansicht.aktualisiere()
    for _ in range(20):
        app.processEvents()
    assert len(bilder) == 1

    QTest.mousePress(ansicht, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    QTest.mouseMove(ansicht, QPoint(80, 40))
    QTest.mouseRelease(ansicht, Qt.MouseButton.LeftButton, pos=QPoint(80, 40))
    assert ansicht.grab().toImage() != vorher

    ansicht.resize(300, 200)
    app.processEvents()
    dichte = ansicht._getPixelRatio()
    assert ansicht.GetRenderWindow().GetSize() == (round(300 * dichte), round(200 * dichte))
    ansicht.schliesse()
    ansicht.close()


@pytest.fixture
def saal3d():
    app = QApplication.instance() or QApplication([])
    ansicht = Ansicht3D(ueber_bild=True)
    ansicht.szene.zeige(beispielprojekt())
    ansicht.szene.blicke("schraeg")
    ansicht.resize(400, 300)
    ansicht.show()
    app.processEvents()
    yield ansicht
    merkliste.merke_einstellungen({"maustaste": "verschiebt", "mausrad": "vor"})
    ansicht.schliesse()
    ansicht.close()


def _kamera(ansicht):
    kamera = ansicht.szene.bild.GetActiveCamera()
    return np.array(kamera.GetPosition()), np.array(kamera.GetFocalPoint())


def _rad(ansicht, x, y, winkel=120):
    ort = QPointF(x, y)
    ereignis = QWheelEvent(
        ort, ansicht.mapToGlobal(ort), QPoint(), QPoint(0, winkel), Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False,
    )  # fmt: skip
    QApplication.sendEvent(ansicht, ereignis)


def _zug(ansicht, taste, umschalt=False):
    """Was ein Zug in einer leeren Ecke tut: "dreht", "verschiebt" oder nichts."""
    mit = Qt.KeyboardModifier.ShiftModifier if umschalt else Qt.KeyboardModifier.NoModifier
    auge, ziel = _kamera(ansicht)
    QTest.mousePress(ansicht, taste, mit, QPoint(5, 5))
    QTest.mouseMove(ansicht, QPoint(60, 40))
    QTest.mouseRelease(ansicht, taste, mit, QPoint(60, 40))
    neu_auge, neu_ziel = _kamera(ansicht)
    assert np.linalg.norm(neu_auge - neu_ziel) == pytest.approx(np.linalg.norm(auge - ziel))
    if np.allclose(auge, neu_auge):
        return None
    return "dreht" if np.allclose(ziel, neu_ziel) else "verschiebt"


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_mausrad_holt_heran_was_unter_dem_zeiger_liegt(saal3d):
    def abstand():
        auge, ziel = _kamera(saal3d)
        return np.linalg.norm(auge - ziel)

    anfang, (auge, ziel) = abstand(), _kamera(saal3d)
    seite = 400 / 300
    nah, richtung = saal3d.szene.strahl(0.5, 0.5, seite)
    achse = (ziel - auge) / anfang
    fest = nah + richtung * ((ziel - nah) @ achse) / (richtung @ achse)
    _rad(saal3d, 300, 75)
    assert abstand() == pytest.approx(anfang / 1.2)
    assert saal3d.szene.bildlage([fest], seite)[0] == pytest.approx([0.5, 0.5], abs=1e-6)
    for _ in range(4):  # Trackpad: vier Viertel zurueck ergeben wieder den Anfang
        _rad(saal3d, 300, 75, -30)
    assert abstand() == pytest.approx(anfang)
    assert np.allclose(_kamera(saal3d)[1], ziel)
    merkliste.merke_einstellungen({"mausrad": "zurueck"})
    _rad(saal3d, 300, 75)
    assert abstand() == pytest.approx(anfang * 1.2)
    for _ in range(60):
        _rad(saal3d, 200, 150, -120)
    assert abstand() == pytest.approx(1.0)  # nicht durch den Blickpunkt hindurch


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_was_die_maustasten_tun(saal3d):
    links, mitte, rechts = (
        Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton,
    )  # fmt: skip
    assert _zug(saal3d, links) == "dreht" and _zug(saal3d, links, True) == "verschiebt"
    assert _zug(saal3d, rechts) == "verschiebt"
    assert _zug(saal3d, mitte) == "verschiebt" and _zug(saal3d, mitte, True) == "dreht"
    merkliste.merke_einstellungen({"maustaste": "dreht"})
    assert _zug(saal3d, mitte) == "dreht" and _zug(saal3d, mitte, True) == "verschiebt"
    saal3d.szene.blicke_vom_platz(beispielprojekt(), "Mitte")
    assert _zug(saal3d, rechts) is None and _zug(saal3d, links, True) is None
    assert _zug(saal3d, links) == "dreht"


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_zweite_taste_stoert_den_zug_nicht(saal3d):
    links, rechts = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
    geklickt = []
    saal3d.angeklickt.connect(lambda *was: geklickt.append(was))
    ziel = _kamera(saal3d)[1]
    QTest.mousePress(saal3d, links, pos=QPoint(5, 5))
    QTest.mouseMove(saal3d, QPoint(30, 20))
    QTest.mousePress(saal3d, rechts, pos=QPoint(30, 20))
    QTest.mouseRelease(saal3d, rechts, pos=QPoint(30, 20))
    QTest.mouseMove(saal3d, QPoint(60, 40))
    QTest.mouseRelease(saal3d, links, pos=QPoint(60, 40))
    assert np.allclose(_kamera(saal3d)[1], ziel) and not geklickt
    vorher = _kamera(saal3d)
    QTest.mouseMove(saal3d, QPoint(120, 90))  # losgelassen, nichts dreht nach
    assert np.allclose(_kamera(saal3d), vorher)
    QTest.mouseClick(saal3d, rechts, pos=QPoint(200, 150))
    assert not geklickt
