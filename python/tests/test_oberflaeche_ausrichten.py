# SPDX-License-Identifier: GPL-3.0-or-later
"""Lautsprecher im Modell ausrichten, Achsen und Abstrahlkegel."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle, kugel, niere  # noqa: E402
from akufora.gruppe import Gruppe, LineArray  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.ausrichtung import achsen, kegel, winkel_zu  # noqa: E402
from akufora.oberflaeche.szene import Szene, _erste_dreiecke  # noqa: E402

SEITE = 1.5


def keule(richtung, frequenz_hz):
    """cos(theta) nach vorne, sonst still: 6 dB weniger bei 60 Grad (0,501 = -6 dB)."""
    faktor = np.maximum(richtung[:, :1], 0)
    return np.repeat(faktor, len(frequenz_hz), axis=1).astype(complex)


class Ansicht(QWidget):
    """Wie die 3D-Ansicht, aber ohne Grafikausgabe."""

    angeklickt, losgelassen = Signal(str, str), Signal()
    gezogen, gezeigt = Signal(str, str, object), Signal(object, object)
    gerichtet, gemessen = Signal(str, str, object), Signal(bool)
    gebaut = Signal(str, object)
    stelle_gezeigt, stelle_gewaehlt = Signal(object), Signal(object)

    def __init__(self):
        super().__init__()
        self.szene = Szene()

    def aktualisiere(self):
        pass

    def schliesse(self):
        pass


def saal():
    p = Projekt("A", raum=bearbeiten.rechtecksaal(20, 14, 8))
    p.quellen["PA"] = Quelle((1, 7, 6), 100, richtcharakteristik=niere)
    p.publikum["Parkett"] = Publikumsflaeche([(6, 2, 0), (18, 2, 0), (18, 12, 0), (6, 12, 0)])
    return p


def abstand_zur_achse(ort, richtung, punkt):
    return np.linalg.norm(np.cross(np.subtract(punkt, ort), richtung))


@pytest.mark.parametrize("ziel", [(15, 3, 1.2), (-4, 9, 0), (2, 2, 12), (3, 4, -5)])
def test_achse_laeuft_durch_das_ziel(ziel):
    array = LineArray(Quelle((0, 0, 0)), (3, 4, 7), 0.4, (2.0,) * 5, neigung_grad=3)
    for objekt in (Quelle((3, 4, 7), rollen_grad=30), array):
        neu = replace(objekt, **winkel_zu(objekt, ziel))
        ort, richtung = achsen(neu)[0]
        weite = np.linalg.norm(np.subtract(ziel, ort))
        assert np.subtract(ziel, ort) @ richtung > 0
        # Beide Winkel sind auf 0,1 Grad gerundet
        assert abstand_zur_achse(ort, richtung, ziel) < weite * np.radians(0.05) * 1.5
    assert neu.splay_grad == array.splay_grad and len(achsen(neu)) == 6


def test_senkrecht_und_gruppe():
    q = Quelle((3, 4, 7), azimut_grad=25)
    assert winkel_zu(q, (3, 4, 0)) == {"azimut_grad": 25.0, "elevation_grad": -90.0}
    g = Gruppe({"1": Quelle((0, 1, 0)), "2": Quelle((0, -1, 0))}, (2, 2, 0.5))
    assert winkel_zu(g, (2, 9, 5)) == {"azimut_grad": 90.0}
    ((ort, richtung),) = achsen(replace(g, azimut_grad=90))
    np.testing.assert_allclose(ort, (2, 2, 0.5))
    np.testing.assert_allclose(richtung, (0, 1, 0), atol=1e-12)


def test_kegel():
    # cos(theta) = 10^(-6/20): bei 59,9 Grad rundum, wohin die Box auch zeigt
    q = Quelle((3, 4, 7), 100, 40, -20, 15, richtcharakteristik=keule)
    ((orte, richtungen),) = kegel(q, 1000)
    np.testing.assert_allclose(orte, np.broadcast_to((3, 4, 7), orte.shape))
    np.testing.assert_allclose(richtungen @ q.drehmatrix()[:, 0], 10 ** (-6 / 20), atol=2e-3)
    assert kegel(replace(q, richtcharakteristik=kugel), 1000) == []
    # In einer Gruppe hat jede Box ihren Kegel, gedreht um 90 Grad
    vorne = Quelle((0, 1, 0), richtcharakteristik=keule)
    g = Gruppe({"1": vorne, "2": replace(vorne, position_m=(0, -1, 0))}, (5, 5, 1), 90)
    (o1, r1), (o2, _) = kegel(g, 1000)
    np.testing.assert_allclose((o1[0], o2[0]), [(4, 5, 1), (6, 5, 1)], atol=1e-6)
    np.testing.assert_allclose(r1 @ [0, 1, 0], 10 ** (-6 / 20), atol=2e-3)


def test_faecher_eines_arrays():
    box = Quelle((0, 0, 0), richtcharakteristik=keule)
    array = LineArray(box, (0, 0, 9), 0.4, (2, 4, 6), azimut_grad=90, neigung_grad=-5)
    ((orte, richtungen),) = kegel(array, 1000)
    axial = np.array([r for _, r in achsen(array)])
    # Oben und unten die Achsen der aeusseren Elemente, dazwischen je Element beide Seiten
    assert len(orte) == 25 + 2 + 25 + 2
    np.testing.assert_allclose(richtungen[12], axial[0], atol=1e-9)
    np.testing.assert_allclose(richtungen[39], axial[3], atol=1e-9)
    elemente = np.array([q.position_m for q in array.elemente().values()])
    for i, nr in ((0, 0), (24, 0), (25, 1), (26, 2), (27, 3), (51, 3), (52, 2), (53, 1)):
        np.testing.assert_allclose(orte[i], elemente[nr])
        assert richtungen[i] @ axial[nr] == pytest.approx(10 ** (-6 / 20), abs=2e-3)
        links = -1 if i in {0, 51, 52, 53} else 1  # das Array zeigt nach +y, links ist -x
        assert np.sign(richtungen[i, 0]) == links
    assert kegel(replace(array, element=Quelle((0, 0, 0))), 1000) == []
    einzeln = replace(array, splay_grad=())
    assert len(kegel(einzeln, 1000)[0][0]) == 50


def test_erste_dreiecke():
    s, p = Szene(), saal()
    s.zeige(p)
    richtungen = np.array([(1, 0, 0), (0, 0, -1), (0, -1, 0), (3, 0, -4), (0, 0, 1)], dtype=float)
    richtungen /= np.linalg.norm(richtungen, axis=1, keepdims=True)
    nr, weite = _erste_dreiecke(s._dreiecke, np.array([1.0, 7, 6]), richtungen)
    np.testing.assert_allclose(weite, [19, 6, 7, 7.5, 2])
    assert list(s._schicht[nr]) == ["Wände", "Boden", "Wände", "Boden", "Decke"]
    assert np.isinf(_erste_dreiecke(np.empty((0, 3, 3)), np.zeros(3), richtungen)[1]).all()


def test_zielpunkt_im_bild():
    s, p = Szene(), saal()
    s.auswahl = ("quelle", "PA")
    s.zeige(p)
    s.blicke("schraeg")
    np.testing.assert_allclose(s._ziel, (20, 7, 6), atol=0.05)  # Wand gegenueber
    ((x, y),) = s.bildlage([s._ziel], SEITE)
    assert s.treffer(x, y, SEITE) == ("ziel", "PA")
    ((x, y),) = s.bildlage([(14, 5, 0)], SEITE)
    np.testing.assert_allclose(s.zielort(x, y, SEITE), (14, 5, 0), atol=1e-6)
    assert s.zielort(-0.99, 0.99, SEITE) is None
    # Ohne Auswahl kein Zielpunkt
    s.auswahl = None
    s.zeige(p)
    assert ("ziel", "PA") not in s._ziele
    # Ohne Raum bleibt das Ziel auf seiner Hoehe
    p.raum, s.auswahl = None, ("quelle", "PA")
    s.zeige(p)
    ((x, y),) = s.bildlage([(8, 9, 6)], SEITE)
    np.testing.assert_allclose(s.zielort(x, y, SEITE), (8, 9, 6), atol=1e-6)


def test_im_fenster(monkeypatch):
    app, p = QApplication.instance() or QApplication([]), saal()
    monkeypatch.setattr(fenster, "SCHRITT_S", 60)  # keine Vorschau, auch auf langsamen Rechnern
    p.gruppen["Subs"] = Gruppe({"1": Quelle((0, 0, 0))}, (1, 3, 0.5))
    ansicht = Ansicht()
    f = fenster.Fenster(p, ansicht)
    p.berechne("K", "direktschall", "Parkett")
    f.zeige_ergebnis("K")
    f.waehle("quelle", "PA")
    vorher = p.kartenwerte("K").copy()
    for ziel in ((14, 8, 0), (14, 5, 0)):
        ansicht.gerichtet.emit("quelle", "PA", np.array(ziel, dtype=float))
    q = p.quellen["PA"]
    assert (q.azimut_grad, q.elevation_grad) == (-8.7, -24.5)
    assert f.statusBar().currentMessage() == "PA: Drehung −8,7°, Neigung −24,5°"
    assert p.ist_aktuell("K") and not np.allclose(p.kartenwerte("K"), vorher)
    np.testing.assert_allclose(ansicht.szene._ziel, (14, 5, 0), atol=0.1)
    ansicht.losgelassen.emit()
    f._zurueck()  # der ganze Zug ist ein Schritt
    assert p.quellen["PA"].azimut_grad == 0
    ansicht.gerichtet.emit("gruppe", "Subs", np.array([1.0, 9, 0]))
    assert p.gruppen["Subs"].azimut_grad == 90
    # Kegel: ohne Auswahl fuer alle, sonst nur fuer den gewaehlten Lautsprecher
    f.waehle()
    teile = len(ansicht.szene._teile["projekt"])
    f.kegel.actions()[2].trigger()
    assert ansicht.szene.kegel_hz == 1000 and ansicht.szene.ohne_kegel == ["Subs"]
    assert "Subs" in f.statusBar().currentMessage()
    assert len(ansicht.szene._teile["projekt"]) == teile + 2
    f.waehle("quelle", "PA")
    assert ansicht.szene.ohne_kegel == []
    f.kegel.actions()[0].trigger()
    assert ansicht.szene.kegel_hz is None
    f.geaendert = False
    f.close()
    app.processEvents()
