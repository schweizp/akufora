# SPDX-License-Identifier: GPL-3.0-or-later
"""Werte der Karte unter der Maus ablesen."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip, QWidget  # noqa: E402

from akufora import (  # noqa: E402
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    quader,
)
from akufora.darstellung import Darstellung  # noqa: E402
from akufora.oberflaeche import fenster  # noqa: E402
from akufora.oberflaeche.karte import karte  # noqa: E402
from akufora.oberflaeche.szene import Szene, _teile_in_hoehe  # noqa: E402

SEITE = 1.5
# Steigt nach hinten von 0 auf 2 m
RAMPE = [(4, 1, 0), (12, 1, 2), (12, 7, 2), (4, 7, 0)]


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
    p = Projekt("A", raum=quader(14, 8, 6, Material("Putz", 0.1)))
    p.quellen["PA"] = Quelle((1, 4, 5), 100)
    p.publikum["Rang"] = Publikumsflaeche(RAMPE)
    p.schnitte["laengs"] = Schnittebene(von_m=(0, 4), bis_m=(1, 4), raster_m=1)
    return p


@pytest.mark.parametrize("blick", ["schraeg", "oben", "vorne", "seite"])
@pytest.mark.parametrize("ort", ["Rang", "laengs"])
def test_jede_zelle_wird_getroffen(blick, ort):
    p, s = saal(), Szene()
    zellen = (p.publikum | {"laengs": p.schnitte["laengs"].raster(p.raum)})[ort].zellen_m
    s.zeige(p)
    s.zeige_karte(zellen, np.zeros((len(zellen), 3)))
    s.blicke(blick)
    if ort == "laengs" and blick in {"oben", "vorne"}:
        assert s.zelle(0, 0, SEITE) is None  # Blick laengs der Ebene
        return
    # Ein Punkt neben der Mitte, damit vertauschte Achsen auffielen
    punkte = (
        zellen[:, 0] + 0.3 * (zellen[:, 1] - zellen[:, 0]) + 0.8 * (zellen[:, 3] - zellen[:, 0])
    )
    lage = s.bildlage(punkte + [0, 0, 0.02], SEITE)
    assert [s.zelle(x, y, SEITE) for x, y in lage] == list(range(len(zellen)))
    assert s.zelle(-0.99, 0.99, SEITE) is None  # neben dem Saal
    s.zeige_karte(None)
    assert s.zelle(*lage[0], SEITE) is None


def flaeche_m2(dreiecke_m):
    a, b, c = np.moveaxis(dreiecke_m, 1, 0)
    return np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2


def test_dreiecke_an_einer_hoehe_teilen():
    ecken = np.random.default_rng(1).uniform(-1, 1, (300, 3, 3))
    ecken[:40, 0, 2] = 0.0  # Ecke genau auf der Ebene
    ecken[40:50, :, 2] = 0.0  # ganz in der Ebene
    teile, nummern = _teile_in_hoehe(ecken, 0.0)
    hoehe = teile[:, :, 2]
    assert ((hoehe.min(axis=1) > -1e-9) | (hoehe.max(axis=1) < 1e-9)).all()
    for nr in range(len(ecken)):  # jedes behaelt Flaeche und Richtung
        eigene = teile[nummern == nr]
        assert flaeche_m2(eigene) == pytest.approx(flaeche_m2(ecken[[nr]]))
        kreuz = np.cross(eigene[:, 1] - eigene[:, 0], eigene[:, 2] - eigene[:, 0])
        assert (kreuz @ np.cross(*np.diff(ecken[nr], axis=0)) > 0).all()


def test_dach_durchsichtig():
    p, s = saal(), Szene()
    p.punkte_m["Platz"] = (10, 2, 3)
    s.zeige(p)
    s.blicke("schraeg")
    ganz = flaeche_m2(s._dreiecke)
    s.dachhoehe_m, s.dachdeckkraft = 2.0, 0.1
    s.zeige(p)
    # Von 6 m Wandhoehe liegen 4 m darueber, dazu die Decke
    assert flaeche_m2(s._dreiecke) == pytest.approx(ganz)
    assert flaeche_m2(s._dreiecke[s._oberhalb]) == pytest.approx(2 * (14 + 8) * 4 + 14 * 8)
    assert set(s._deckkraft[s._oberhalb]) == {0.1} and set(s._deckkraft[~s._oberhalb]) == {1.0}
    # Der Klick geht durch den oberen Teil einer Wand, an der unteren trifft er sie
    ((oben, unten),) = [s.bildlage([(7, 8, 5), (7, 8, 1)], SEITE)]
    assert s._wand(*unten, SEITE)[1][2] == pytest.approx(1)
    assert s._wand(*oben, SEITE)[0] is None
    # Eine staerker durchsichtige Schicht bleibt es, und die Auswahl deckt nichts zu
    s.sichtbarkeit["Putz"], s.auswahl = 0.05, ("schicht", "Putz")
    s.zeichne_waende()
    s.zeige(p)
    assert set(s._deckkraft) == {0.05}
    s.sichtbarkeit.clear()
    s.blicke_vom_platz(p, "Platz")
    s.zeige(p)
    assert s.kappt is None and not s._oberhalb.any() and set(s._deckkraft) == {1.0}
    s.blicke("schraeg")
    s.zeige(p)
    assert s._oberhalb.any()


@pytest.mark.parametrize("blick", ["schraeg", "oben"])
def test_karte_in_ohrhoehe(blick):
    p, s = saal(), Szene()
    f, laengs = p.publikum["Rang"], p.schnitte["laengs"].raster(p.raum)
    zellen = np.concatenate([f.zellen_m, laengs.zellen_m])
    hoehen = np.repeat([f.hoehe_m, 0.0], [len(f.zellen_m), len(laengs.zellen_m)])
    linie = np.array([[[4.0, 1, 0], [4, 7, 0]]])
    s.ohrhoehe, s.kartendeckkraft = True, 0.4
    s.blicke(blick)
    s.zeige(p)
    s.zeige_karte(zellen, np.ones((len(zellen), 3)), None, [("80", linie)], hoehen, [f.hoehe_m])
    karte_, saum = (t.GetMapper().GetInput() for t in s._teile["karte"][:2])
    farben = karte_.GetCellData().GetScalars()
    # Nur die Publikumsflaeche ist durchsichtig und angehoben, die Schnittebene bleibt
    assert farben.GetTuple(0)[3] == 102 and farben.GetTuple(len(zellen) - 1)[3] == 255
    assert np.allclose(s._zellen - zellen, np.multiply.outer(hoehen + 0.02, [[0, 0, 1]]))
    assert saum.GetBounds()[4] == pytest.approx(f.hoehe_m + 0.02)
    teile = list(s.bild.GetViewProps())
    schilder = [nr for nr, teil in enumerate(teile) if teil.IsA("vtkBillboardTextActor3D")]
    assert min(schilder) > teile.index(s._teile["karte"][0])  # sonst scheint sie darueber
    # Ablesen und Anklicken gelten dort, wo die Flaeche zu sehen ist
    s.zeige_karte(f.zellen_m, np.ones((len(f.zellen_m), 3)), hoehen_m=hoehen[: len(f.zellen_m)])
    lage = s.bildlage(f.punkte_m + [0, 0, 0.02], SEITE)
    assert [s.zelle(x, y, SEITE) for x, y in lage] == list(range(len(lage)))
    assert s.treffer(*lage[0], SEITE) == ("flaeche", "Rang")
    s.platzblick = "A"
    assert not s.hebt


def test_lot_unter_hoerplaetzen():
    p, s = saal(), Szene()
    p.publikum.clear()
    p.schnitte.clear()
    p.quellen.clear()
    p.punkte_m.update(oben=(5, 4, 3.5), draussen=(5, 4, -2))
    s.zeige(p)
    grenzen = [
        t.GetBounds()
        for t in s._teile["projekt"]
        if t.IsA("vtkActor") and t.GetMapper().GetInput().GetNumberOfLines() == 1
    ]
    # Bis zum Boden bei 0; ausserhalb des Saals liegt keiner darunter
    assert [g for g in grenzen if g[4] != g[5]] == [pytest.approx((5, 5, 4, 4, 0, 3.5))]


def test_kartenhoehen():
    p = saal()
    p.berechne("Rang", "direktschall", "Rang")
    p.berechne("Schnitt", "direktschall", schnitt="laengs")
    p.darstellung["pegel"] = Darstellung(isolinien=True)
    k = karte(p, "Rang", "pegel", 1000)
    assert np.allclose(k.zellen_m.mean(axis=1) + np.outer(k.hoehen_m, [0, 0, 1]), k.punkte_m)
    assert len(k.linien) == len(k.linienhoehen_m) > 0
    assert set(k.linienhoehen_m) == {p.publikum["Rang"].hoehe_m}
    assert not karte(p, "Schnitt", "pegel", 1000).hoehen_m.any()


def test_verdeckte_zelle():
    p, s = saal(), Szene()
    zellen = p.publikum["Rang"].zellen_m
    s.zeige(p)
    s.blicke("oben")
    # Eine Karte unter dem Boden ist nicht zu sehen
    s.zeige_karte(zellen - [0, 0, 5], np.zeros((len(zellen), 3)))
    x, y = s.bildlage(zellen[10].mean(axis=0) - [0, 0, 5], SEITE)[0]
    assert s.zelle(x, y, SEITE) is None


def test_ablesung():
    p = saal()
    p.berechne("K", "direktschall", "Rang")
    bild = karte(p, "K", "pegel", 1000.0)
    ort = bild.punkte_m[0]
    # Freifeld: Pegel in 1 m minus 20 lg(r), Luftdaempfung ist auf 5 m unter 0,05 dB
    pegel = 100 - 20 * np.log10(np.linalg.norm(ort - [1, 4, 5]))
    assert bild.werte[0] == pytest.approx(pegel, abs=0.1)
    zahl = f"{bild.werte[0]:.1f}".replace(".", ",")
    # Erste Zelle: Mitte 0,5 m quer; Ohrhoehe ueber der Rampe
    assert bild.ablesung(0).startswith(f"{zahl} dB\n") and bild.ablesung(0).endswith(" m")
    assert "; ".join(f"{x:.2f}".replace(".", ",") for x in ort) in bild.ablesung(0)
    ohne = replace(bild, werte=np.full(len(bild.werte), np.nan))
    assert ohne.ablesung(0).startswith("nicht auswertbar\n")
    b = p.variante("B")
    b.quellen["PA"] = Quelle((1, 4, 5), 103)
    b.berechne("K", "direktschall", "Rang")
    assert karte(b, "K", "pegel", None, p).ablesung(3).startswith("+3,0 dB\n")


def test_im_fenster(monkeypatch):
    app = QApplication.instance() or QApplication([])
    texte = []
    monkeypatch.setattr(QToolTip, "showText", lambda _ort, text, _teil: texte.append(text))
    monkeypatch.setattr(fenster, "SCHRITT_S", 60)  # keine Vorschau, auch auf langsamen Rechnern
    monkeypatch.setattr(QToolTip, "hideText", lambda: texte.append("weg"))
    p = saal()
    p.berechne("K", "direktschall", "Rang")
    ansicht = Ansicht()
    f = fenster.Fenster(p, ansicht)
    ansicht.gezeigt.emit(None, QPoint(5, 5))
    assert texte[-1] == ""  # noch keine Karte
    f.zeige_ergebnis("K")
    ansicht.gezeigt.emit(7, QPoint(5, 5))
    assert texte[-1] == karte(p, "K", "pegel", None).ablesung(7)
    # Mit der Karte aendert sich auch der Wert
    f._setze_objekt("quelle", "PA", Quelle((1, 4, 5), 106), "pegel")
    assert texte[-1] == "weg"
    ansicht.gezeigt.emit(7, QPoint(5, 5))
    assert texte[-1] == karte(p, "K", "pegel", None).ablesung(7) != texte[0]
    f.geaendert = False
    f.close()
    app.processEvents()
