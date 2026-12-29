# SPDX-License-Identifier: GPL-3.0-or-later
"""Schnittebenen im 3D-Bild sehen, anlegen und verschieben."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora import Projekt, Quelle, Raum, Schnittebene  # noqa: E402
from akufora.oberflaeche import bearbeiten  # noqa: E402
from akufora.oberflaeche.ansicht3d import Ansicht3D  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.rechnung import empfangsradius_m  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402

RAUM = bearbeiten.rechtecksaal(20, 12, 6)


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = Fenster(Projekt("P", raum=RAUM, quellen={"PA": Quelle((1, 6, 4), 100)}), Ansicht3D())
    f._ansicht.szene.blicke("schraeg")
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def schilder(szene):
    return [t.GetInput() for t in szene._teile["projekt"] if hasattr(t, "GetTextProperty")]


def ziehe(f, name, weg_m):
    """Mit der Maus vom Griff der gewaehlten Ebene um weg_m; Ereignisse wie von Qt."""
    ansicht = f._ansicht
    b, h = ansicht.width(), ansicht.height()
    griff = ansicht.szene._ziele["schnitt", name]
    orte = [
        QPointF((x + 1) * b / 2, (1 - y) * h / 2)
        for x, y in ansicht.szene.bildlage([griff, np.add(griff, weg_m)], b / h)
    ]
    links, keine = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    for art, ort, gedrueckt in (
        (QEvent.Type.MouseButtonPress, orte[0], links),
        (QEvent.Type.MouseMove, orte[1], links),
        (QEvent.Type.MouseButtonRelease, orte[1], Qt.MouseButton.NoButton),
    ):
        knopf = Qt.MouseButton.NoButton if art == QEvent.Type.MouseMove else links
        handler = {
            QEvent.Type.MouseButtonPress: ansicht.mousePressEvent,
            QEvent.Type.MouseMove: ansicht.mouseMoveEvent,
            QEvent.Type.MouseButtonRelease: ansicht.mouseReleaseEvent,
        }[art]
        handler(QMouseEvent(art, ort, ort, knopf, gedrueckt, keine))


def test_kanten_ohne_raster():
    kanten = Schnittebene(hoehe_m=1.5).kanten_m(RAUM)
    # Rechteck 20 m x 12 m auf den vier Waenden
    assert np.linalg.norm(kanten[:, 1] - kanten[:, 0], axis=1).sum() == pytest.approx(64)
    assert (kanten[..., 2] == 1.5).all()
    laengs = Schnittebene(von_m=(0, 4), bis_m=(1, 4)).kanten_m(RAUM)
    assert np.linalg.norm(laengs[:, 1] - laengs[:, 0], axis=1).sum() == pytest.approx(52)
    assert len(Schnittebene(hoehe_m=9).kanten_m(RAUM)) == 0


def test_neue_ebene_ist_sofort_im_bild_und_folgt_der_eingabe(f):
    szene = f._ansicht.szene
    f._neuer_schnitt(True)
    assert f.auswahl == szene.auswahl == ("schnitt", "Schnitt 1")
    assert "Schnitt 1" in schilder(szene) and szene._ziele["schnitt", "Schnitt 1"][
        2
    ] == pytest.approx(1.2)
    assert "Würfel" in f.statusBar().currentMessage()
    f.eigenschaften.felder["hoehe"].setValue(3.0)
    f.eigenschaften.erledige()
    assert f.projekt.schnitte["Schnitt 1"].hoehe_m == 3
    assert szene._ziele["schnitt", "Schnitt 1"][2] == 3

    f._neuer_schnitt(False)  # von Wand zu Wand, damit Von und Bis etwas aussagen
    s = f.projekt.schnitte["Schnitt 2"]
    assert s.von_m == (0, 6) and s.bis_m == (20, 6)
    assert {"Schnitt 1", "Schnitt 2", "Von", "Bis"} <= set(schilder(szene))
    f.waehle()
    assert "Von" not in schilder(szene) and "Schnitt 2" in schilder(szene)


def test_ausserhalb_des_raums_bleibt_sie_sichtbar():
    szene = Szene()
    p = Projekt("P", raum=RAUM, schnitte={
        "Oben": Schnittebene(hoehe_m=9), "Seite": Schnittebene(von_m=(0, -3), bis_m=(1, -3)),
    })  # fmt: skip
    szene.auswahl = ("schnitt", "Oben")
    szene.zeige(p)
    assert "Oben, außerhalb des Raums" in schilder(szene)
    assert szene._ziele["schnitt", "Oben"][2] == 9 and szene._ziele["schnitt", "Seite"][1] == -3
    # Ein offener Raum hat Linien, nur keine Fuellung
    p.raum, p.schnitte = Raum(RAUM.flaechen[:-1]), {"S": Schnittebene(hoehe_m=1)}
    szene.auswahl = ("schnitt", "S")
    szene.zeige(p)
    assert "S" in schilder(szene)


def test_mit_der_maus_verschieben(f):
    f._neuer_schnitt(True)
    ziehe(f, "Schnitt 1", (0, 0, 1.5))
    assert f.projekt.schnitte["Schnitt 1"].hoehe_m == pytest.approx(2.7)
    assert f.auswahl == ("schnitt", "Schnitt 1") and "2,70 m" in f.statusBar().currentMessage()
    f._zurueck()  # ein Zug ist ein Schritt
    assert f.projekt.schnitte["Schnitt 1"].hoehe_m == pytest.approx(1.2)

    f._neuer_schnitt(False)
    ziehe(f, "Schnitt 2", (0, 2, 0))
    s = f.projekt.schnitte["Schnitt 2"]
    assert s.von_m == (0, 8) and s.bis_m == (20, 8)


def test_schraege_ebene_behaelt_ihre_richtung(f):
    f.projekt.schnitte["S"] = Schnittebene(von_m=(2, 2), bis_m=(5, 6), raster_m=1)
    f.waehle("schnitt", "S")
    quer = f.projekt.schnitte["S"].normale
    ziehe(f, "S", 1.5 * quer)
    s = f.projekt.schnitte["S"]
    np.testing.assert_allclose(np.subtract(s.bis_m, s.von_m), (3, 4), atol=1e-6)
    np.testing.assert_allclose(np.subtract(s.von_m, (2, 2)), 1.5 * quer[:2], atol=0.051)


def test_ziehen_endet_am_raum_und_braucht_schraegen_blick():
    szene = Szene()
    p = Projekt("P", raum=RAUM, schnitte={"S": Schnittebene(hoehe_m=1.5)})
    szene.auswahl = ("schnitt", "S")
    szene.zeige(p)
    szene.blicke("schraeg")
    griff, achse = szene._ziele["schnitt", "S"], szene.zug_achse()
    np.testing.assert_array_equal(achse, (0, 0, 1))
    ((x, y),) = szene.bildlage([griff + (0, 0, 20)], 1.5)
    np.testing.assert_allclose(szene.zieh_laengs(griff, achse, x, y, 1.5)[2], 6)
    szene.blicke("oben")
    ((x, y),) = szene.bildlage([griff], 1.5)
    szene.bild.GetActiveCamera().SetPosition(*(griff + (0, 0, 60)))
    szene.bild.GetActiveCamera().SetFocalPoint(*griff)
    assert szene.zieh_laengs(griff, achse, 0, 0, 1.5) is None
    szene.auswahl = ("quelle", "PA")
    assert szene.zug_achse() is None


def test_verschieben_macht_nur_eigene_ergebnisse_alt(f):
    p = f.projekt
    p.schnitte = {n: Schnittebene(hoehe_m=z, raster_m=2) for n, z in (("A", 1.0), ("B", 2.0))}
    for n in "AB":
        p.berechne(n, "direktschall", schnitt=n)
    p.schnitte["A"] = replace(p.schnitte["A"], hoehe_m=1.1)
    assert not p.ist_aktuell("A") and p.ist_aktuell("B")


def test_neue_ebene_haelt_abstand_und_laesst_kennwerte_rechnen(f):
    f._neuer_schnitt(True)
    ebene = f.projekt.schnitte["Schnitt 1"]
    assert ebene.abstand_m == 0.2
    zellen = ebene.raster(RAUM).zellen_m
    np.testing.assert_allclose(zellen.min(axis=(0, 1))[:2], 0.2)
    np.testing.assert_allclose(zellen.max(axis=(0, 1))[:2], (19.8, 11.8))
    assert empfangsradius_m(f.projekt, schnitt="Schnitt 1") >= 0.2 * 0.99
    f.eigenschaften.felder["abstand"].setValue(0.5)
    f.eigenschaften.erledige()
    assert f.projekt.schnitte["Schnitt 1"].abstand_m == 0.5
    f.projekt.schnitte["Alt"] = Schnittebene(hoehe_m=1.2, raster_m=0.25)
    with pytest.raises(ValueError, match="Abstand zu Flächen"):
        empfangsradius_m(f.projekt, schnitt="Alt")
