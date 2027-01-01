# SPDX-License-Identifier: GPL-3.0-or-later
"""Detailauswertung unter dem 3D-Bild: folgt der Auswahl, laeuft mit und nennt Gruende."""

import os
import sys

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "matplotlib"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.ballonansicht import BLICK_GRAD, WEITE, Ballonansicht  # noqa: E402
from akufora.oberflaeche.detailfeld import Detailauswertung  # noqa: E402
from akufora.oberflaeche.details import BILDER, Auswertungen, Gegenstand, gegenstand  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402


@pytest.fixture
def projekt():
    p = Projekt(
        "Probe", raum=bearbeiten.rechtecksaal(6, 5, 3), quellen={"Box": Quelle((1, 2, 1.5))},
        punkte_m={"A": (4, 3, 1.2), "B": (5, 1.5, 1.2)},
        publikum={"Saal": Publikumsflaeche([(3, 1, 0), (5, 1, 0), (5, 4, 0), (3, 4, 0)])},
    )  # fmt: skip
    p.berechne("Direkt", "direktschall")
    return p


@pytest.fixture
def f(projekt, monkeypatch):
    app = QApplication.instance() or QApplication([])
    ja = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *a: ja)
    f = fenster.Fenster(projekt)
    f.show()
    app.processEvents()
    yield f
    f.geaendert = False
    f.close()


def zeige(f, bild):
    d = f.details
    d.reiter.setCurrentIndex([d.reiter.tabData(i) for i in range(d.reiter.count())].index(bild))
    d.zeichne()
    return d


def test_gegenstand(projekt):
    assert gegenstand(projekt, ("platz", "A"), "Direkt") == ("platz", "A")
    assert gegenstand(projekt, None, "Direkt") == ("plaetze", "")
    assert gegenstand(projekt, None, None) is None
    projekt.berechne("Karte", "direktschall", flaeche="Saal")
    assert gegenstand(projekt, None, "Karte") == ("flaeche", "Saal")


def test_gruende(projekt):
    platz = Gegenstand("platz", "A")

    def grund(bild, was=platz):
        return Auswertungen(projekt, was).hindernis(bild)

    assert not grund("frequenzgang") and not grund("reflektogramm")
    assert "„Nachhall und Kennwerte“ oder „Breitband" in grund("nachhallzeit")
    assert "als Verfahren „Breitband-Impulsantwort“" in grund("impulsantwort")
    assert "einen Hörplatz" in grund("reflektogramm", Gegenstand("plaetze"))
    flaeche = Gegenstand("flaeche", "Saal")
    assert "noch nichts gerechnet" in grund("karte", flaeche) and "„Saal“" in grund(
        "karte", flaeche
    )
    assert not grund("ankunftszeit", flaeche)
    projekt.punkte_m["A"] = (4, 3.5, 1.2)
    assert "veraltet" in grund("frequenzgang") and not grund("reflektogramm")
    raum, projekt.raum = projekt.raum, None
    assert "brauchen einen Saal" in grund("reflektogramm")
    projekt.raum = raum
    projekt.stumm.add("Box")
    assert "stumm" in grund("frequenzgang") and "stumm" in grund("ankunftszeit", flaeche)
    assert not grund("polar", Gegenstand("quelle", "Box"))
    projekt.stumm.clear()
    projekt.quellen.clear()
    assert "noch keinen Lautsprecher" in grund("frequenzgang")


def test_reihenfolge_der_ergebnisse(projekt):
    projekt.berechne("Neu", "direktschall")
    platz = Gegenstand("platz", "A")
    assert Auswertungen(projekt, platz).ergebnisse("frequenzgang") == ["Neu", "Direkt"]
    vorn = Auswertungen(projekt, platz, (None, "Direkt"))
    assert vorn.ergebnisse("frequenzgang") == ["Direkt", "Neu"]


def test_folgt_der_auswahl(f):
    d = f.details
    for art, name in (("platz", "A"), ("quelle", "Box"), ("flaeche", "Saal")):
        f.waehle(art, name)
        assert d.titel.text() == name
        assert [d.reiter.tabData(i) for i in range(d.reiter.count())] == list(BILDER[art])
        for bild in BILDER[art]:
            zeige(f, bild)
            assert d.feld.bild.isNull() == bool(d._wege.hindernis(bild)), bild
            assert d.feld.bild.isNull() == bool(d.feld.text()), bild
    f.waehle("platz", "B")  # jede Art merkt sich ihr Diagramm
    assert d.bild() == "reflektogramm" and d.angaben()["ort"] == "B"
    f.waehle("schicht", next(iter(bearbeiten.schichten(f.projekt.raum))))
    d.zeichne()
    assert not d.reiter.count() and "Materialien" in d.feld.text()


def test_alle_nachhalldiagramme(f, projekt):
    projekt.berechne("Antwort", "impulsantwort", strahlen=2000, radius_m=0.5)
    f._zeige_projekt()
    f.waehle("platz", "A")
    for bild in BILDER["platz"]:
        assert not zeige(f, bild).feld.bild.isNull(), bild
    f.waehle()
    f.zeige_ergebnis("Antwort")
    assert not zeige(f, "nachhallzeit").feld.bild.isNull()
    assert "nur einen Hörplatz" in zeige(f, "impulsantwort").feld.text()


def test_laeuft_beim_aendern_mit(f, projekt, monkeypatch):
    f.waehle("platz", "A")
    zeige(f, "frequenzgang")
    vorher = f.details.feld.bild.toImage()
    f._setze_objekt("quelle", "Box", Quelle((3, 3, 1.5)), "x")
    assert projekt.ist_aktuell("Direkt")  # auch ohne dass Karte oder Tabelle es zeigen
    f.details.zeichne()
    assert f.details.feld.bild.toImage() != vorher
    # Dasselbe noch einmal zu zeichnen kostet nichts
    monkeypatch.setattr(ausgabe, "zeichne", lambda *a, **k: pytest.fail("unnoetig"))
    f.details.zeichne()


def test_ohne_nachfuehren_steht_der_grund(f):
    f.live.setChecked(False)
    f.waehle("platz", "A")
    f._setze_objekt("quelle", "Box", Quelle((3, 3, 1.5)), "x")
    assert "veraltet" in zeige(f, "frequenzgang").feld.text()


def test_ausblenden_und_moduswechsel(f, monkeypatch):
    app, dock = QApplication.instance(), f._docks["Detailauswertung"]
    assert f.dockWidgetArea(dock) == fenster.Qt.DockWidgetArea.BottomDockWidgetArea
    assert f.details.offen and dock.toggleViewAction() in f._ansichtsmenue.actions()
    f._docks["Hörplätze"].raise_()  # verdeckt: nichts zeichnen
    app.processEvents()
    assert not f.details.offen
    dock.raise_()
    app.processEvents()
    f.setze_modus("bauen")
    app.processEvents()
    assert not f.details.offen and dock.isHidden()
    f.setze_modus("rechnen")
    app.processEvents()
    assert f.details.offen
    dock.close()
    app.processEvents()
    monkeypatch.setattr(ausgabe, "zeichne", lambda *a, **k: pytest.fail("verdeckt"))
    f.waehle("platz", "A")
    app.processEvents()
    assert not f.details.offen


def ort_im_feld(feld, marke):
    _, x, y = marke
    bild = feld.pixmap().deviceIndependentSize()
    links, oben = (feld.width() - bild.width()) / 2, (feld.height() - bild.height()) / 2
    return QPoint(round(links + x * bild.width()), round(oben + y * bild.height()))


def test_klick_im_reflektogramm_hebt_den_weg_hervor(f, projekt):
    gemeldet = []
    f.details.wege_neu.connect(lambda wege, gewaehlt, _: gemeldet.append((wege, gewaehlt)))
    f.waehle("platz", "A")
    d = zeige(f, "reflektogramm")
    feld = d.feld
    d._melde_wege()
    assert gemeldet[-1][0] == [] and not d.wege.isHidden()
    taste, ohne = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    decke = next(m for m in feld.marken if m[0].ordnung == 1 and m[0].punkte_m[1][2] > 2.99)
    QTest.mouseClick(feld, taste, ohne, ort_im_feld(feld, decke))
    wege, gewaehlt = gemeldet[-1]
    assert d.wege.isChecked() and gewaehlt == {decke[0].schluessel}
    assert {w.schluessel for w in wege} == {m[0].schluessel for m in feld.marken}
    # Spiegelquelle an der Decke: Quelle auf 1,5 m, Platz auf 1,2 m, Decke auf 3 m
    (weg,) = [w for w in wege if w.schluessel in gewaehlt]
    anteil = 1.5 / (1.5 + 1.8)
    assert weg.punkte_m[1] == pytest.approx([1 + 3 * anteil, 2 + anteil, 3])
    assert "ms" in feld.accessibleDescription()
    # Die Wahl gehoert zur Flaeche und bleibt beim Verschieben
    f._setze_objekt("platz", "A", (4.5, 3, 1.2), "x")
    d.zeichne()
    assert feld.schluessel == {decke[0].schluessel}
    QTest.mouseClick(feld, taste, ohne, QPoint(2, 2))
    assert not feld.schluessel and gemeldet[-1][0]
    f.waehle("flaeche", "Saal")
    d.zeichne()
    d._melde_wege()
    assert gemeldet[-1][0] == [] and not feld.marken


def test_wege_mit_tasten_und_ausblenden(f):
    gemeldet = []
    f.details.wege_neu.connect(lambda wege, *_: gemeldet.append(wege))
    f.waehle("platz", "A")
    d = zeige(f, "reflektogramm")
    erster, zweiter = d.feld.marken[0][0], d.feld.marken[1][0]
    QTest.keyClick(d.feld, Qt.Key.Key_Right)
    assert erster.ordnung == 0 and erster.schluessel in d.feld.schluessel
    QTest.keyClick(d.feld, Qt.Key.Key_Right)
    assert zweiter.schluessel in d.feld.schluessel
    QTest.keyClick(d.feld, Qt.Key.Key_Left)
    assert erster.schluessel in d.feld.schluessel
    QTest.keyClick(d.feld, Qt.Key.Key_Escape)
    assert not d.feld.schluessel and gemeldet[-1]
    f._docks["Detailauswertung"].close()
    QApplication.instance().processEvents()
    assert gemeldet[-1] == []


def test_wege_filtern(f):
    gemeldet = []
    f.details.wege_neu.connect(lambda *was: gemeldet.append(was[0]))
    f.waehle("platz", "A")
    d = zeige(f, "reflektogramm")
    d.wege.setChecked(True)
    d._melde_wege()
    alle, marken = gemeldet[-1], d.feld.marken
    assert d.wegefilter.text() == "Filter" and max(w.ordnung for w in alle) == 2

    def filtere(angabe, wert):
        aktionen = d.wegefilter.gruppen[angabe].actions()
        next(a for a in aktionen if a.data() == wert).trigger()
        d.zeichne()
        d._melde_wege()
        return gemeldet[-1]

    erste = filtere("ordnung", 1)
    assert d.wegefilter.text() == "Filter (1)"
    assert len(erste) == 7 and len(d.feld.marken) == 7 < len(marken)  # direkt und sechs Flaechen
    kurz = filtere("bis_ms", 10)
    beginn = min(w.zeit_ms for w in alle)
    assert 1 < len(kurz) < 7 and max(w.zeit_ms for w in kurz) <= beginn + 10
    filtere("ordnung", None)
    filtere("bis_ms", None)
    laut = filtere("leiser_db", 10)
    assert 1 < len(laut) < len(alle)
    assert min(w.pegel_db for w in laut) >= max(w.pegel_db for w in alle) - 10
    assert len(filtere("leiser_db", None)) == len(alle) and d.wegefilter.text() == "Filter"


def test_relative_pegel(f):
    f.waehle("platz", "A")
    d = zeige(f, "reflektogramm")
    assert not d.relativ.isHidden() and not d.angaben()["relativ"]
    direkt = next(w for w, _, _ in d.feld.marken if w.ordnung == 0)
    d.relativ.setChecked(True)
    d.zeichne()
    neu = {w.schluessel: w for w, _, _ in d.feld.marken}
    assert direkt.pegel_db > 0 and neu[direkt.schluessel].pegel_db == 0
    d._waehle_weg(neu[direkt.schluessel])
    assert d.feld.accessibleDescription().endswith(", 0,0 dB")
    zeige(f, "frequenzgang")
    assert d.relativ.isHidden() and not d.angaben()["relativ"]


def test_wege_in_der_szene(projekt):
    szene = Szene()
    szene.zeige(projekt)
    wege = projekt.reflexionswege("A")
    szene.zeige_wege(wege)
    ohne_wahl = len(szene._teile["wege"])
    assert ohne_wahl > sum(w.nummer > 0 for w in wege)  # Linien und je Nummer ein Schild
    zweite = next(w for w in wege if w.ordnung == 2)
    szene.zeige_wege(wege, {zweite.schluessel})
    rot = [t for t in szene._teile["wege"] if t.GetProperty().GetLineWidth() == 5]
    assert len(rot) == 1 and rot[0].GetMapper().GetInput().GetNumberOfCells() == 3
    szene.zeige(projekt)
    assert szene._teile["wege"]  # Neuzeichnen beim Ziehen laesst sie stehen
    szene.zeige_wege()
    assert not szene._teile["wege"]


def test_auswahl_wartet_nicht_auf_die_pause_beim_ziehen(f):
    f.waehle("platz", "A")
    d = zeige(f, "frequenzgang")
    d._dauer_s = 10.0
    d.reiter.setCurrentIndex(list(BILDER["platz"]).index("reflektogramm"))
    assert d._takt.isActive() and d._takt.interval() == 0
    d.zeichne()
    d._dauer_s = 10.0
    f._setze_objekt("quelle", "Box", Quelle((3, 3, 1.5)), "x")
    assert d._takt.interval() > 1000  # beim Ziehen bleibt die Zeit fuer das 3D-Bild


@pytest.fixture
def ballon(monkeypatch):
    """Ohne Grafikausgabe, die auf den Rechnern der CI fehlt."""
    app = QApplication.instance() or QApplication([])

    def leer(self):
        bild = QImage(self.width(), self.height(), QImage.Format.Format_RGB888)
        bild.fill(Qt.GlobalColor.white)
        return bild

    monkeypatch.setattr(Ballonansicht, "_lies_bild", leer)
    b = Ballonansicht()
    b.resize(600, 300)
    yield b
    b.close()
    app.processEvents()


def test_ballon_ablesen(ballon):
    def niere(r, f):
        return np.repeat((0.5 + 0.5 * r[:, :1]).astype(complex), len(f), axis=1)

    ballon.zeige(Quelle((0, 0, 0), richtcharakteristik=niere), "Niere", 1000)
    ballon.azimut_grad, ballon.hoehe_grad = 90.0, 0.0  # Blick von links auf die Seite
    text = ballon.lies(*(np.array([ballon.width(), ballon.height()]) / 2 + 2))
    assert text.startswith(("88° links", "89° links", "90° links", "91° links"))
    assert float(text.split(": ")[1][:-3].replace(",", ".").replace("−", "-")) == pytest.approx(
        -6, abs=0.4
    )
    assert ballon.lies(1, 1) == ""


def test_ballon_drehen_und_zoomen(ballon):
    ballon.zeige(Quelle((0, 0, 0)), "Kugel", 1000)
    assert "1000 Hz" in ballon.titel and "360° × 360°" in ballon.text
    # Rundstrahler: ueberall Achspegel, also Laenge 1
    assert np.linalg.norm(ballon.koerper.vierecke, axis=2) == pytest.approx(1)
    ballon.show()
    ballon.repaint()
    ballon.azimut_grad, ballon.hoehe_grad = 0.0, 0.0  # Blick von vorn
    assert np.allclose(ballon.bildachsen(), [(0, 1, 0), (0, 0, 1), (1, 0, 0)])
    links, ohne = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ballon, links, ohne, QPoint(300, 150))
    QTest.mouseMove(ballon, QPoint(480, 150))
    QTest.mouseRelease(ballon, links, ohne, QPoint(480, 150))
    # 180 Pixel nach rechts sind 90 Grad: Vorne wandert mit der Maus nach rechts
    rechts, oben, _ = ballon.bildachsen()
    assert rechts == pytest.approx([1, 0, 0]) and oben == pytest.approx([0, 0, 1])
    ballon.drehe(0, 500)
    assert ballon.hoehe_grad == 90
    QTest.keyClick(ballon, Qt.Key.Key_Plus)
    assert ballon.zoom == pytest.approx(1.2)
    QTest.mouseDClick(ballon, links, ohne, QPoint(300, 150))
    assert (ballon.azimut_grad, ballon.hoehe_grad) == BLICK_GRAD and ballon.zoom == 1


def test_ballon_in_der_detailauswertung(ballon, projekt):
    d = Detailauswertung(ballon)
    d.offen = True
    d.zeige(projekt, ("quelle", "Box"))
    d.reiter.setCurrentIndex(2)
    d.zeichne()
    assert d.richtung.isHidden()
    assert not ballon.isHidden() and d.feld.isHidden() and not d.ballonband.isHidden()
    ballon.drehe(30, 0)
    blick = ballon.azimut_grad
    d.ballonband.setCurrentIndex(d.ballonband.findData(250))
    d.zeichne()
    assert "250 Hz" in ballon.titel and ballon.azimut_grad == blick
    d.reiter.setCurrentIndex(0)
    d.zeichne()
    assert ballon.isHidden() and not d.feld.bild.isNull() and d.ballonband.isHidden()
    d.reiter.setCurrentIndex(1)
    d.zeichne()
    beide = d.feld.bild.toImage()
    assert d.bild() == "richtdiagramm" and not d.richtung.isHidden()
    d.richtung.setCurrentIndex(d.richtung.findData("vertikal"))
    d.zeichne()
    assert d.angaben()["richtung"] == "vertikal" and d.feld.bild.toImage() != beide
    ballon.setParent(None)  # gehoert der Fixture
    d.close()


OHNE_GRAFIK = {"win32": "CI" in os.environ, "linux": "DISPLAY" not in os.environ}


@pytest.mark.skipif(OHNE_GRAFIK.get(sys.platform, False), reason="kein OpenGL")
def test_ballonbild():
    QApplication.instance() or QApplication([])
    b = Ballonansicht()
    b.resize(400, 300)
    b.zeige(Quelle((0, 0, 0)), "Kugel", 1000)
    bild = b._lies_bild()
    weiss = [bild.pixelColor(x, 150).lightness() > 250 for x in range(400)]
    # Kugel mit Radius 1 bei halber Bildhoehe WEITE: Durchmesser 300 / WEITE Pixel
    assert not weiss[200] and weiss[5] and weiss[395]
    assert weiss.count(False) == pytest.approx(300 / WEITE, abs=20)  # samt Achsen
    b.schliesse()


def test_wege_aller_hoerplaetze(f, projekt):
    gemeldet = []
    f.details.wege_neu.connect(lambda *was: gemeldet.append(was))
    f.waehle("platz", "A")
    zeige(f, "reflektogramm").wege.setChecked(True)
    ueberschrift = f.baum.findItems("Hörplätze", Qt.MatchFlag.MatchExactly)[0]
    f.baum.setCurrentItem(ueberschrift)
    d = f.details
    assert f.auswahl is None and d.was == ("plaetze", "") and d.titel.text() == "Alle Hörplätze"
    assert d.bild() == "reflektogramm" and not d.wege.isHidden()
    d.zeichne()
    d._melde_wege()
    wege, gewaehlt, nummern = gemeldet[-1]
    assert not gewaehlt and not nummern and all(w.nummer for w in wege)
    ziele = {tuple(w.punkte_m[-1]) for w in wege}
    assert ziele == {tuple(map(float, o)) for o in projekt.punkte_m.values()}
    assert "aller Hörplätze" in d.feld.text()
    f._setze_objekt("platz", "A", (4.5, 3, 1.2), "x")  # der Baum entsteht neu, die Wahl bleibt
    f._fuelle_baum()
    assert f.baum.currentItem().text(0) == "Hörplätze" and d.was.art == "plaetze"
    f.waehle()
    assert d.was != ("quellen", "") and not f._alle


def test_reflektogramm_zu_lautsprechern(f, projekt):
    projekt.quellen["Zwei"] = Quelle((1, 4, 1.5))
    f._zeige_projekt()
    f.waehle("platz", "B")
    ueberschrift = f.baum.findItems("Lautsprecher", Qt.MatchFlag.MatchExactly)[0]
    f.baum.setCurrentItem(ueberschrift)
    d = f.details
    d.zeichne()
    assert d.was == ("quellen", "") and d.platz.currentData() == "B"  # der zuletzt gewaehlte
    assert {m[0].quelle for m in d.feld.marken} == {"Box", "Zwei"}
    f.waehle("quelle", "Zwei")
    zeige(f, "reflektogramm")
    assert {m[0].quelle for m in d.feld.marken} == {"Zwei"} and not d.platz.isHidden()
    ort = d.feld.marken[0][0].punkte_m[-1]
    d.platz.setCurrentIndex(d.platz.findData("A"))
    d.zeichne()
    assert tuple(ort) == (5, 1.5, 1.2) and tuple(d.feld.marken[0][0].punkte_m[-1]) == (4, 3, 1.2)
    projekt.stumm.add("Zwei")
    f._zeige_projekt()
    assert "stumm" in zeige(f, "reflektogramm").feld.text() and d.platz.isHidden()
    assert not d._wege.hindernis("polar")
