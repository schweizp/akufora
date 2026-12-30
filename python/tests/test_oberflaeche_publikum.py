# SPDX-License-Identifier: GPL-3.0-or-later
"""Publikumsflaechen als Rechteck zeichnen, ziehen und nach Zahlen aendern."""

import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Material, Polygon, Projekt, Publikumsflaeche, Quelle, Raum, extrusion  # noqa: E402
from akufora.oberflaeche import publikumsbau, publikumsmodus  # noqa: E402
from akufora.oberflaeche.ansicht3d import Ansicht3D  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.publikumsbau import Rechteck  # noqa: E402

STOFF = Material("Putz", 0.1)
GRUNDRISS = [(0, 0), (20, 0), (20, 8), (12, 8), (12, 16), (0, 16)]  # L-foermig
RAUM = extrusion(GRUNDRISS, 6, [STOFF] * 8)
ECKEN = np.array([(2, 3, 0), (8, 3, 0), (8, 7, 0), (2, 7, 0)], dtype=float)


@pytest.fixture
def f(monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: None)
    monkeypatch.setattr(publikumsmodus, "frage_besetzung", lambda *a: (True, None))
    app = QApplication.instance() or QApplication([])
    f = Fenster(Projekt("P", raum=RAUM), Ansicht3D())
    f._ansicht.szene.blicke("schraeg")
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def maus(f, *schritte):
    """Folge aus (Art, Ort im Saal) als Ereignisse wie von Qt."""
    ansicht = f._ansicht
    b, h = ansicht.width(), ansicht.height()
    links, nichts = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    arten = {
        "druecke": (QEvent.Type.MouseButtonPress, links, links, ansicht.mousePressEvent),
        "ziehe": (QEvent.Type.MouseMove, nichts, links, ansicht.mouseMoveEvent),
        "zeige": (QEvent.Type.MouseMove, nichts, nichts, ansicht.mouseMoveEvent),
        "lasse los": (QEvent.Type.MouseButtonRelease, links, nichts, ansicht.mouseReleaseEvent),
    }
    for was, ort_m in schritte:
        ((x, y),) = ansicht.szene.bildlage([ort_m], b / h)
        ort = QPointF((x + 1) * b / 2, (1 - y) * h / 2)
        art, knopf, knoepfe, ziel = arten[was]
        ziel(QMouseEvent(art, ort, ort, knopf, knoepfe, Qt.KeyboardModifier.NoModifier))


def klicke(f, ort_m):
    maus(f, ("druecke", ort_m), ("lasse los", ort_m))


def ziehe(f, griff, weg_m):
    ort = f._ansicht.szene.griffe[griff].ort_m
    maus(f, ("druecke", ort), ("ziehe", ort + weg_m), ("lasse los", ort + weg_m))


def grenzen(flaeche):
    return [*flaeche.ecken_m.min(axis=0), *flaeche.ecken_m.max(axis=0)]


def test_rechteck_mit_zwei_klicks_zeichnen(f):
    f._beginne_rechteck()
    szene = f._ansicht.szene
    klicke(f, (4, 3, 0))
    assert szene.anfang is not None and not f.projekt.publikum
    maus(f, ("zeige", (10, 7, 0)))
    assert "6,0 × 4,0 m" in f.statusBar().currentMessage() and szene.umriss_m is not None
    klicke(f, (10, 7, 0))
    assert f.auswahl == ("flaeche", "Publikum 1")
    flaeche = f.projekt.publikum["Publikum 1"]
    np.testing.assert_allclose(grenzen(flaeche), [4, 3, 0, 10, 7, 0], atol=1e-6)
    assert len(flaeche.punkte_m) == 24
    assert szene.anfang is None and szene.umriss_m is None and f._ansicht.platziert is None
    f._zurueck()
    assert not f.projekt.publikum


def test_besetzung_beim_zeichnen(f, monkeypatch):
    stuhl = Material("Stuhl", 0.6)
    for antwort, flaechen in (((False, None), 0), ((True, stuhl), 1)):
        monkeypatch.setattr(publikumsmodus, "frage_besetzung", lambda *a, w=antwort: w)
        f._beginne_rechteck()
        klicke(f, (4, 3, 0))
        klicke(f, (10, 7, 0))
        assert len(f.projekt.publikum) == flaechen and not f._zeichnet_rechteck
    ziehe(f, "mitte", (1, 0, 0))
    assert f.projekt.publikum["Publikum 1"].material is stuhl


def test_zeichnen_abbrechen_und_daneben_klicken(f):
    f._beginne_rechteck()
    klicke(f, (0, 8, 3))  # Wand
    assert "kein Boden" in f.statusBar().currentMessage() and f._ansicht.szene.anfang is None
    klicke(f, (4, 3, 0))
    klicke(f, (4.2, 3.2, 0))  # zu klein
    assert "Mindestens" in f.statusBar().currentMessage() and f._zeichnet_rechteck
    f._esc.trigger()
    assert not f._zeichnet_rechteck and not f.projekt.publikum and f._ansicht.platziert is None
    f._beginne_rechteck()
    f.messen.setChecked(True)
    assert not f._zeichnet_rechteck and f._ansicht.misst
    f.setze_projekt(Projekt("ohne Raum"))
    f._beginne_rechteck()
    assert not f._zeichnet_rechteck


def test_ziehen_an_mitte_ecke_und_kante(f):
    f._fuege_ein("flaeche", "Publikum", Publikumsflaeche(ECKEN))
    name = f.auswahl[1]
    assert len(f._ansicht.szene.griffe) == 9
    ziehe(f, "mitte", (3, 1, 0))
    np.testing.assert_allclose(grenzen(f.projekt.publikum[name]), [5, 4, 0, 11, 8, 0], atol=1e-6)
    ziehe(f, "ecke 0", (1, -2, 0))
    np.testing.assert_allclose(grenzen(f.projekt.publikum[name]), [6, 2, 0, 11, 8, 0], atol=1e-6)
    ziehe(f, "kante 1", (2, 0, 0))
    np.testing.assert_allclose(grenzen(f.projekt.publikum[name]), [6, 2, 0, 13, 8, 0], atol=1e-6)
    assert f.auswahl == ("flaeche", name) and "7,0 × 6,0 m" in f.statusBar().currentMessage()
    for _ in range(3):  # jeder Zug ist ein Schritt
        f._zurueck()
    np.testing.assert_allclose(f.projekt.publikum[name].ecken_m, ECKEN)
    f.waehle()
    assert not f._ansicht.szene.griffe


def test_nach_zahlen_aendern(f):
    f._fuege_ein("flaeche", "Publikum", Publikumsflaeche(ECKEN))
    name = f.auswahl[1]
    for feld, wert in (("laenge", 4.0), ("mitte x", 6.0), ("drehung", 90.0)):
        f.eigenschaften.felder[feld].setValue(wert)
        f.eigenschaften.erledige()
    np.testing.assert_allclose(grenzen(f.projekt.publikum[name]), [4, 3, 0, 8, 7, 0], atol=1e-6)
    f._fuege_ein("flaeche", "Winkel", Publikumsflaeche([(x, y, 0) for x, y in GRUNDRISS]))
    assert "laenge" not in f.eigenschaften.felder and "ecken" in f.eigenschaften.felder
    assert len(f._ansicht.szene.griffe) == 7  # Mitte und sechs Ecken
    mitte = f._ansicht.szene.griffe["mitte"].ort_m
    assert Polygon([(x, y, 0) for x, y in GRUNDRISS], STOFF).enthaelt(mitte[None])[0]


@pytest.mark.parametrize("i", range(4))
def test_gegenueber_bleibt_stehen(i):
    flaeche = Publikumsflaeche(ECKEN)
    neu = publikumsbau.ziehe(flaeche, f"ecke {i}", (0.52, 0.31))
    np.testing.assert_allclose(neu[(i + 2) % 4], ECKEN[(i + 2) % 4], atol=1e-9)
    np.testing.assert_allclose(neu[i], ECKEN[i] + [0.5, 0.3, 0], atol=1e-9)
    neu = publikumsbau.ziehe(flaeche, f"kante {i}", (0.52,))
    fest = [(i + 2) % 4, (i + 3) % 4]
    np.testing.assert_allclose(neu[fest], ECKEN[fest], atol=1e-9)
    weg = [0, 0.5, 0] if i % 2 == 0 else [0.5, 0, 0]
    np.testing.assert_allclose(neu[i], ECKEN[i] + weg, atol=1e-9)
    klein = Rechteck.aus(publikumsbau.ziehe(flaeche, f"ecke {i}", np.multiply(
        (100, 100), np.sign(ECKEN[(i + 2) % 4] - ECKEN[i])[:2])))  # fmt: skip
    assert (klein.laenge_m, klein.breite_m) == pytest.approx((0.5, 0.5))


def test_schraeger_boden_und_schraege_wand():
    """Das Rechteck liegt im ansteigenden Boden und parallel zur naechsten Wand."""
    boden = Polygon([(0, 0, 0), (10, 0, 1), (10, 10, 1), (0, 10, 0)], STOFF)
    wand = Polygon([(0, 0, 0), (3, 4, 0.3), (3, 4, 5), (0, 0, 5)], STOFF)
    raum = Raum([boden, wand])
    anfang = publikumsbau.beginne(raum, 0, (4.03, 4.02, 0.403))
    np.testing.assert_allclose(anfang.ort_m, (4, 4, 0.4), atol=1e-9)
    x, y, _ = anfang.laengs
    assert 0.8 * x - 0.6 * y == pytest.approx(0, abs=0.01)
    ecken = publikumsbau.spanne_auf(anfang, (-2, 3))
    np.testing.assert_allclose(boden.entfernung_m(ecken), 0, atol=1e-9)
    r = Rechteck.aus(ecken)
    assert (r.laenge_m, r.breite_m) == pytest.approx((2, 3)) and not r.waagrecht
    np.testing.assert_allclose(ecken[1], anfang.ort_m, atol=1e-9)
    np.testing.assert_allclose(boden.entfernung_m(r.mit(mitte_m=(7, 7)).ecken_m), 0, atol=1e-9)
    assert publikumsbau.beginne(raum, 1, (1.5, 2, 2)) is None
    assert publikumsbau.spanne_auf(anfang, (0.3, 3)) is None


def test_was_ein_rechteck_ist():
    assert Rechteck.aus(ECKEN[:3]) is None
    assert Rechteck.aus(ECKEN + [[0, 0, 0], [1, 0, 0], [1, 0, 0], [0, 0, 0]]) is not None
    assert Rechteck.aus(ECKEN + [[0, 0, 0], [0, 0, 0], [1, 0, 0], [1, 0, 0]]) is None
    r = Rechteck.aus(ECKEN).mit(drehung_grad=30)
    assert r.drehung_grad == pytest.approx(30)
    np.testing.assert_allclose(r.mitte_m, (5, 5, 0), atol=1e-9)


def test_karte_folgt_beim_ziehen(f):
    f.projekt.quellen["PA"] = Quelle((1, 6, 4), 100)
    f._fuege_ein("flaeche", "Publikum", Publikumsflaeche(ECKEN))
    name = f.auswahl[1]
    f.projekt.berechne("K", "direktschall", name)
    f._zeige_projekt()
    f.zeige_ergebnis("K")
    f.waehle("flaeche", name)
    ziehe(f, "kante 1", (2, 0, 0))
    assert len(f.projekt.publikum[name].punkte_m) == 32
    ende = time.monotonic() + 10
    while not f.projekt.ist_aktuell("K") and time.monotonic() < ende:
        QApplication.processEvents()
    assert f.projekt.ist_aktuell("K") and f.projekt.kartenwerte("K").shape == (32,)
