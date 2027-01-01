# SPDX-License-Identifier: GPL-3.0-or-later
"""Schichten ausblenden, Blick vom Hoerplatz und Abstaende messen."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.szene import DURCHSICHTIG, Szene  # noqa: E402

SEITE = 1.5
ECKEN = [(6, 2, 0), (18, 2, 0), (18, 12, 0), (6, 12, 0)]


class Ansicht(QWidget):
    """Wie die 3D-Ansicht, aber ohne Grafikausgabe."""

    angeklickt, losgelassen = Signal(str, str), Signal()
    gezogen, gezeigt = Signal(str, str, object), Signal(object, object)
    gerichtet, gemessen = Signal(str, str, object), Signal(bool)
    gebaut = Signal(str, object)
    stelle_gezeigt, stelle_gewaehlt = Signal(object), Signal(object)

    def __init__(self):
        super().__init__()
        self.szene, self.misst = Szene(), False

    def aktualisiere(self):
        pass

    def schliesse(self):
        pass


def saal():
    p = Projekt("A", raum=bearbeiten.rechtecksaal(20, 14, 8), punkte_m={"P": (15, 7, 1.2)})
    p.quellen["PA"] = Quelle((1, 7, 5.2), 100)
    p.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    return p


@pytest.fixture
def s():
    szene = Szene()
    szene.zeige(saal())
    szene.blicke("schraeg")
    return szene


def im_bild(s, ort):
    return (*s.bildlage([ort], SEITE)[0], SEITE)


def test_schichten_ausblenden(s):
    vom_boden = im_bild(s, (10, 3, 0))
    assert s.treffer(*vom_boden) == ("flaeche", "Parkett")
    s.auswahl = ("flaeche", "Parkett")  # der zweite Klick gilt dem Boden darunter
    assert s.treffer(*vom_boden) == ("schicht", "Boden")
    zellen = Publikumsflaeche(ECKEN).zellen_m - [0, 0, 3]  # Karte unter dem Boden
    s.zeige_karte(zellen, np.zeros((len(zellen), 3)))
    darunter = im_bild(s, zellen[40].mean(axis=0) + [0, 0, 0.02])
    assert s.zelle(*darunter) is None
    s.sichtbarkeit["Boden"] = DURCHSICHTIG
    s.zeichne_waende()
    # Durch die Schicht hindurch lesen, sie selbst aber noch anklicken
    assert s.zelle(*darunter) == 40 and s.treffer(*vom_boden) == ("schicht", "Boden")
    s.sichtbarkeit["Boden"] = 0.0
    s.zeichne_waende()
    assert s.zelle(*darunter) == 40 and s.treffer(*vom_boden) == ("flaeche", "Parkett")
    # Die Achse eines Lautsprechers endet trotzdem dort
    p = saal()
    p.quellen["PA"] = Quelle((5, 7, 4), elevation_grad=-90)
    s.auswahl = ("quelle", "PA")
    s.zeige(p)
    np.testing.assert_allclose(s._ziel, (5, 7, 0), atol=0.05)
    s.sichtbarkeit.update(dict.fromkeys(["Boden", "Decke", "Wände"], 0.0))
    s.zeichne_waende()
    assert s._teile["raum"] == []


def test_blick_vom_platz(s):
    p = saal()
    s.blicke_vom_platz(p, "P")
    s.zeige(p)
    kamera = s.bild.GetActiveCamera()
    np.testing.assert_allclose(kamera.GetPosition(), (15, 7, 1.2))
    # Der Lautsprecher steht in der Bildmitte, der eigene Platz nicht im Bild
    np.testing.assert_allclose(im_bild(s, (1, 7, 5.2))[:2], (0, 0), atol=1e-3)
    assert ("platz", "P") not in s._ziele and s.treffer(0, 0, SEITE) == ("quelle", "PA")
    assert np.isnan(im_bild(s, (19, 7, 1.2))[0])  # hinter dem Zuhoerer
    # Halber Bildwinkel von 35 Grad bis zum oberen Bildrand
    oben = np.arctan2(4, 14) + np.radians(35)
    np.testing.assert_allclose(im_bild(s, (1, 7, 1.2 + 14 * np.tan(oben)))[:2], (0, 1), atol=1e-3)
    s.zoome(2)
    assert kamera.GetViewAngle() == 35
    s.blicke("schraeg")
    s.zeige(p)
    assert s.platzblick is None and ("platz", "P") in s._ziele
    # Ohne Lautsprecher zur Raummitte, senkrecht darunter nicht nach oben
    p.quellen, p.punkte_m["P"] = {}, (10, 7, 1)
    s.blicke_vom_platz(p, "P")
    np.testing.assert_allclose(kamera.GetDirectionOfProjection(), (1, 0, 0), atol=1e-6)


def test_messen(s):
    assert not s.miss(-0.99, 0.99, SEITE) and s.strecke_m is None
    assert s.miss(*im_bild(s, (1, 7, 5.2))) and s.strecke_m is None
    x, y, seite = im_bild(s, (15, 7, 1.2))
    assert s.miss(x + 0.005, y, seite)  # rastet am Platz ein
    np.testing.assert_allclose(s.strecke_m, (14, 0, -4))
    assert len(s._teile["messung"]) == 4
    # Die Strecke folgt dem Lautsprecher
    p = saal()
    p.quellen["PA"] = Quelle((3, 7, 5.2))
    s.zeige(p)
    np.testing.assert_allclose(s.strecke_m, (12, 0, -4))
    del p.quellen["PA"]
    s.zeige(p)
    np.testing.assert_allclose(s.strecke_m, (12, 0, -4))
    # Neue Messung: ein Punkt auf dem Boden, dann eine Raumecke
    s.miss(*im_bild(s, (10, 3, 0)))
    assert s.strecke_m is None
    x, y, seite = im_bild(s, (0, 0, 0))
    innen = np.array(im_bild(s, (0.3, 0.3, 0))[:2])
    x, y = (x, y) + 0.01 * (innen - (x, y)) / np.linalg.norm(innen - (x, y))
    assert s.miss(x, y, seite)
    np.testing.assert_allclose(s.strecke_m, (-10, -3, 0), atol=1e-6)
    s.beende_messung()
    assert s._teile["messung"] == []


def test_im_fenster():
    app, p, ansicht = QApplication.instance() or QApplication([]), saal(), Ansicht()
    f = fenster.Fenster(p, ansicht)
    s = ansicht.szene

    def warte():
        for _ in range(3):
            app.processEvents()

    f.waehle("schicht", "Decke")
    anzeige = f.eigenschaften.felder["anzeige"]
    assert anzeige.currentText() == "sichtbar"
    anzeige.setCurrentIndex(anzeige.findText("ausgeblendet"))
    warte()
    assert s.sichtbarkeit == {"Decke": 0.0} and not f.geaendert
    assert f.eigenschaften.felder["anzeige"].currentText() == "ausgeblendet"
    baum = [f.baum.topLevelItem(1).child(i).text(0) for i in range(3)]
    assert "Decke (nicht zugewiesen) (ausgeblendet)" in baum
    f._zeige_alle_schichten()
    assert s.sichtbarkeit == {} and (s._deckkraft == 1).all()
    f.waehle("platz", "P")
    f.eigenschaften.felder["platzblick"].click()
    warte()
    assert s.platzblick == "P" and ("platz", "P") not in s._ziele
    f._blicke("oben")
    assert s.platzblick is None and ("platz", "P") in s._ziele
    f._blicke("schraeg")
    f.messen.setChecked(True)
    assert ansicht.misst
    for ort in ((1, 7, 5.2), (15, 7, 1.2)):
        ansicht.gemessen.emit(s.miss(*im_bild(s, ort)))
    erwartet = "Abstand 14,56 m, waagrecht 14,00 m, Höhenunterschied 4,00 m"
    assert f.statusBar().currentMessage().endswith(erwartet)
    f.sichtbarkeit["Decke"] = 0.0
    f.setze_projekt(saal())
    assert not ansicht.misst and s.messpunkte == [] and s.sichtbarkeit == {}
    f.geaendert = False
    f.close()
    warte()


def test_blick_ins_leere_bleibt_bedienbar():
    """Liegt alles hinter der Kamera, war der Sichtbereich fast null: Jede Bewegung schlug fehl."""
    szene = Szene()
    szene.zeige(Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2))))
    szene.blicke("schraeg")
    kamera, seite = szene.bild.GetActiveCamera(), 4 / 3
    kamera.SetPosition(40, 6, 3)
    kamera.SetFocalPoint(50, 6, 3)  # vom Saal weg
    szene.bild.ResetCameraClippingRange()
    _, richtung = szene.strahl(0.0, 0.0, seite)
    assert richtung == pytest.approx((1, 0, 0), abs=1e-6)
    assert szene.zelle(0.0, 0.0, seite) is None
    szene.bild.ResetCameraClippingRange()
    szene.hole_heran(1.2, 0.0, 0.0, seite)
    assert kamera.GetPosition() == pytest.approx((40, 6, 3))  # noch weiter weg geht es nicht
    for _ in range(30):
        szene.hole_heran(1 / 1.2, 0.0, 0.0, seite)
    assert kamera.GetPosition()[0] < 0  # zurueck geht es, bis der Saal wieder im Bild ist

    # Am Saal vorbei ins Leere gezoomt: Er bleibt vor der Kamera
    kamera.SetPosition(-30, 30, 3)
    kamera.SetFocalPoint(-29, 30, 3)
    for _ in range(400):
        szene.hole_heran(1.2, 0.0, 0.0, seite)
    assert -25 < kamera.GetPosition()[0] < 20


def test_zoomen_endet_erst_an_der_wand():
    """Frueher blieb die Kamera 1 m vor dem Blickpunkt stehen, auch mitten im Raum."""
    szene = Szene()
    szene.zeige(Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2))))
    szene.blicke("schraeg")
    kamera, seite = szene.bild.GetActiveCamera(), 4 / 3
    kamera.SetPosition(2, 6, 3)
    kamera.SetFocalPoint(4, 6, 3)  # in der Luft, 16 m vor der Wand
    for _ in range(60):
        szene.hole_heran(1.2, 0.0, 0.0, seite)
    assert kamera.GetPosition() == pytest.approx((19.7, 6, 3), abs=1e-3)
    szene.hole_heran(1 / 1.2, 0.0, 0.0, seite)  # und wieder zurueck
    assert kamera.GetPosition()[0] == pytest.approx(20 - 0.36, abs=1e-3)

    # Wo unter dem Zeiger nichts liegt, geht es trotzdem weiter
    kamera.SetPosition(-30, 30, 3)
    kamera.SetFocalPoint(-29, 30, 3)
    for _ in range(40):
        szene.hole_heran(1.2, 0.0, 0.0, seite)
    assert kamera.GetPosition()[0] > -25
