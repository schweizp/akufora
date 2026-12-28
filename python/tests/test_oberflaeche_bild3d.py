# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht, die in ein Bild zeichnet (Weg fuer macOS)."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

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
