# SPDX-License-Identifier: GPL-3.0-or-later
"""Detailauswertung unter dem 3D-Bild: folgt der Auswahl, laeuft mit und nennt Gruende."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "matplotlib"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten, fenster  # noqa: E402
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
    f.details.wege_neu.connect(lambda wege, gewaehlt: gemeldet.append((wege, gewaehlt)))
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
    f.waehle("quelle", "Box")
    d.zeichne()
    d._melde_wege()
    assert gemeldet[-1][0] == [] and not feld.marken


def test_wege_mit_tasten_und_ausblenden(f):
    gemeldet = []
    f.details.wege_neu.connect(lambda wege, _: gemeldet.append(wege))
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
