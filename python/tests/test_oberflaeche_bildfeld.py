# SPDX-License-Identifier: GPL-3.0-or-later
"""Heranholen und Verschieben in Diagrammen und Karten."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "matplotlib"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.bilder import Bilder  # noqa: E402
from akufora.oberflaeche.bildfeld import Achsendialog  # noqa: E402

LINKS, OHNE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


@pytest.fixture
def b():
    QApplication.instance() or QApplication([])
    projekt = beispielprojekt()
    projekt.berechne("D", "direktschall")
    flaeche = next(iter(projekt.publikum))
    projekt.berechne("F", "direktschall", flaeche=flaeche)
    fenster = Bilder()
    fenster.show()
    fenster.zeige_projekt(projekt, "D", [projekt])
    yield fenster
    fenster.close()


def drehe(feld, ort: QPointF, rasten: int = 1):
    ereignis = QWheelEvent(
        ort, feld.mapToGlobal(ort), QPoint(), QPoint(0, 120 * rasten),
        Qt.MouseButton.NoButton, OHNE, Qt.ScrollPhase.NoScrollPhase, False,
    )  # fmt: skip
    QApplication.sendEvent(feld, ereignis)


def fertig(feld):
    """Statt auf die Pause zu warten."""
    assert feld._takt.isActive()
    feld._takt.stop()
    feld.ausschnitt_neu.emit()


def test_mausrad_holt_um_den_zeiger_heran(b):
    feld = b.feld
    flaeche = feld._felder()[0]
    vorher, bild = feld.sicht, feld.pixmap().toImage()
    assert vorher.ganz and b.sichtknoepfe.ganz.isHidden()
    drehe(feld, flaeche.center(), 3)
    assert feld.pixmap().toImage() != bild  # sofort zu sehen
    fertig(feld)
    x, y = feld.sicht.x, feld.sicht.y
    assert np.ptp(y) == pytest.approx(np.ptp(vorher.y) / 1.2**3)
    assert np.mean(y) == pytest.approx(np.mean(vorher.y))  # der Zeiger stand in der Mitte
    assert np.ptp(np.log(x)) == pytest.approx(np.ptp(np.log(vorher.x)) / 1.2**3)
    assert not b.sichtknoepfe.ganz.isHidden()
    drehe(feld, flaeche.center(), -9)
    fertig(feld)
    assert feld.sicht.ganz and b.sichtknoepfe.ganz.isHidden()


def test_neben_dem_bild_nur_eine_achse(b):
    feld = b.feld
    flaeche, ganz = feld._felder()[0], (b.feld.sicht.x, b.feld.sicht.y)
    drehe(feld, QPointF(flaeche.left() - 8, flaeche.center().y()))
    assert feld._jetzt()[0] == ganz[0] and np.ptp(feld._jetzt()[1]) < np.ptp(ganz[1])
    feld.zeige_alles()
    flaeche = feld._felder()[0]
    drehe(feld, QPointF(flaeche.center().x(), flaeche.bottom() + 8))
    assert feld._jetzt()[1] == ganz[1] and feld._jetzt()[0] != ganz[0]


def test_ziehen_verschiebt_und_doppelklick_zeigt_alles(b):
    feld = b.feld
    mitte = feld._felder()[0].center()
    drehe(feld, mitte, 4)
    fertig(feld)
    (unten, oben), flaeche = feld.sicht.y, feld._felder()[0]
    start = flaeche.center().toPoint()
    weg = round(0.1 * flaeche.height())
    QTest.mousePress(feld, LINKS, OHNE, start)
    QTest.mouseMove(feld, start + QPoint(0, weg))
    QTest.mouseRelease(feld, LINKS, OHNE, start + QPoint(0, weg))
    fertig(feld)
    assert feld.sicht.y[1] - oben == pytest.approx(
        (oben - unten) * weg / flaeche.height(), rel=0.03
    )
    QTest.mouseDClick(feld, LINKS, OHNE, start)
    assert feld.sicht.ganz


def test_ausschnitt_bleibt_beim_platz_und_endet_beim_anderen_bild(b):
    b.feld.setze((100.0, 1000.0), (60.0, 90.0))
    assert b.feld.sicht.x == (100, 1000)
    b.ort.setCurrentIndex(1)
    assert b.feld.sicht.x == (100, 1000)  # so lassen sich Plaetze vergleichen
    b.waehle_art("polar")
    assert b.feld.sicht.lupe and b.feld.sicht.ganz and b.sichtknoepfe.achsen.isHidden()
    b.waehle_art("frequenzgang")
    assert b.feld.sicht.ganz


def test_gespeichert_wird_der_ausschnitt(b, tmp_path):
    assert b.speichere(tmp_path / "ganz.svg")
    b.feld.setze((100.0, 1000.0), (60.0, 90.0))
    assert b.speichere(tmp_path / "teil.svg")
    ganz, teil = ((tmp_path / f"{n}.svg").read_text("utf-8") for n in ("ganz", "teil"))
    assert ">8 k<" in ganz and ">8 k<" not in teil and ">160<" in teil


def test_karte_bleibt_im_massstab(b):
    b.ergebnis.setCurrentIndex(b.ergebnis.findData("F"))
    b.waehle_art("karte")
    feld = b.feld
    vorher = feld.sicht
    drehe(feld, feld._felder()[0].center(), 2)
    fertig(feld)
    assert np.ptp(vorher.x) / np.ptp(feld.sicht.x) == pytest.approx(1.44)
    assert np.ptp(vorher.y) / np.ptp(feld.sicht.y) == pytest.approx(1.44)
    b.feld.verschiebe(100, 100)  # weiter als bis zum Rand geht es nicht
    assert feld._jetzt()[0][1] == pytest.approx(vorher.x[1])


def test_achsendialog(b, monkeypatch):
    b.feld.setze((100.0, 1000.0), None)
    dialog = Achsendialog(b.feld.sicht)
    assert dialog.grenzen()[0] == (100, 1000)
    (von, bis), _ = dialog.felder
    gewarnt = []
    monkeypatch.setattr(
        "akufora.oberflaeche.bildfeld.Meldung.warning", lambda *t: gewarnt.append(t)
    )
    von.setValue(2000)
    dialog.accept()
    assert gewarnt and not dialog.result()
    dialog._setze_zurueck()
    dialog.accept()
    assert dialog.result() and dialog.grenzen()[0] == (18, 11500)


def test_tasten(b):
    feld = b.feld
    QTest.keyClick(feld, Qt.Key.Key_Plus)
    fertig(feld)
    oben = feld.sicht.y[1]
    QTest.keyClick(feld, Qt.Key.Key_Down)
    fertig(feld)
    assert feld.sicht.y[1] < oben
    QTest.keyClick(feld, Qt.Key.Key_0)
    assert feld.sicht.ganz


def test_werte_unter_dem_zeiger(b):
    feld = b.feld
    mitte = feld._felder()[0].center().toPoint()
    QTest.mouseRelease(feld, LINKS)  # QTest merkt sich die Taste aus frueheren Tests
    QTest.mouseMove(feld, mitte)
    assert feld.stelle is not None and "Hz" in feld.stelle.text and "dB" in feld.stelle.text
    drehe(feld, QPointF(mitte))  # die Vorschau ist noch nicht gezeichnet
    assert feld.stelle is None and feld.lies(QPointF(mitte)) is None
    fertig(feld)
    assert feld.lies(QPointF(mitte)) is not None
    b.waehle_art("polar")
    assert "°" in feld.lies(QPointF(feld.width() * 0.25, feld.height() * 0.4)).text
    QTest.mouseMove(feld, QPoint(1, 1))
    assert feld.stelle is None
