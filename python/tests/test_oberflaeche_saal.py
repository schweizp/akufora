# SPDX-License-Identifier: GPL-3.0-or-later
"""Baumodus: Saal im Hauptfenster bauen und mit der Maus aendern."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt, Quelle  # noqa: E402
from akufora.materialien import Eintrag  # noqa: E402
from akufora.oberflaeche import bauen, bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.ansicht3d import Ansicht3D  # noqa: E402
from akufora.oberflaeche.saalbild import GRUND, RISS  # noqa: E402
from akufora.saalplan import TEILE, Saalplan, Teil  # noqa: E402

HOLZ = Eintrag("h", "Holz", "", {1000.0: 0.2}, "Test")


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = fenster.Fenster(Projekt("x"), Ansicht3D())
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


@pytest.fixture
def bau(f):
    f.setze_modus("bauen")
    f._ansicht.szene.blicke("schraeg")
    return f


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: texte.append(a[2]))
    return texte


def antworte(monkeypatch, antwort):
    fragen = []
    knopf = QMessageBox.StandardButton
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: fragen.append(a[2]) or getattr(knopf, antwort)
    )
    return fragen


def setze(f, feld, wert):
    f.eigenschaften.felder[feld].setValue(wert)
    f.eigenschaften.erledige()


def zeilen(f, titel):
    for i in range(f.baum.topLevelItemCount()):
        zweig = f.baum.topLevelItem(i)
        if zweig.text(0) == titel:
            return zweig, [zweig.child(j) for j in range(zweig.childCount())]
    raise KeyError(titel)


def maus(feld, orte):
    """Druecken am ersten Ort, ueber die uebrigen ziehen, am letzten loslassen."""
    links, keine = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    arten, ohne = QEvent.Type, Qt.KeyboardModifier.NoModifier

    def ereignis(art, ort, knopf, knoepfe):
        return QMouseEvent(art, ort, ort, knopf, knoepfe, ohne)

    feld.mousePressEvent(ereignis(arten.MouseButtonPress, orte[0], links, links))
    for ort in orte[1:]:
        feld.mouseMoveEvent(ereignis(arten.MouseMove, ort, keine, links))
    feld.mouseReleaseEvent(ereignis(arten.MouseButtonRelease, orte[-1], links, keine))


def bildorte(f, punkte_m):
    a = f._ansicht
    b, h = a.width(), a.height()
    lage = a.szene.bildlage(punkte_m, b / h)
    return [QPointF((x + 1) * b / 2, (1 - y) * h / 2) for x, y in lage]


def teil(f, name="Bühne"):
    return bauen.finde(f.projekt.saalplan, name).masse


# Wechsel


def test_modus_wechselt_bereiche_und_werkzeuge(f):
    assert f.modus == "rechnen" and f.modi["rechnen"].isChecked()
    f._docks["Hörplätze"].hide()
    f.saal.trigger()  # Datei, wie bisher
    assert f.baut and f.modi["bauen"].isChecked() and f.auswahl == bauen.SAAL
    offen = {t for t, d in f._docks.items() if not d.isHidden()}
    assert offen == {"Projekt", "Eigenschaften", "Grundriss"}
    assert f.mit_raster.isVisible() and f.teilmenue.isEnabled()
    f.modi["rechnen"].trigger()
    offen = {t for t, d in f._docks.items() if not d.isHidden()}
    assert offen == {"Projekt", "Eigenschaften", "Rechnen", "Karte"}  # Hoerplaetze bleibt zu
    assert not f.mit_raster.isVisible() and f._ansicht.szene.bau is None
    assert f.saal.text() == "Saa&l ändern"


def test_neuer_saal_laesst_sich_zuruecknehmen(f):
    f.setze_modus("bauen")
    assert f.projekt.raum.volumen_m3 == pytest.approx(20 * 12 * 6)
    f.zurueck.trigger()
    assert f.projekt.raum is None and f.modus == "rechnen" and f.modi["rechnen"].isChecked()


def test_importiertes_modell_wird_nur_auf_wunsch_ersetzt(f, monkeypatch):
    f._setze_raum(bearbeiten.rechtecksaal(9, 6, 3), "Modell")
    modell = f.projekt.raum
    fragen = antworte(monkeypatch, "No")
    f.modi["bauen"].trigger()
    assert "3D-Modell" in fragen[0] and f.projekt.raum is modell
    assert f.modus == "rechnen" and f.modi["rechnen"].isChecked()
    antworte(monkeypatch, "Yes")
    f.modi["bauen"].trigger()
    assert f.baut and f.projekt.saalplan == Saalplan()


def test_umbenannte_schichten_werden_vorher_genannt(bau, monkeypatch):
    bau._neues_teil("buehne")
    bau.setze_modus("rechnen")
    bau._benenne_schicht_um("Bühne", "Podest")
    fragen = antworte(monkeypatch, "No")
    bau.setze_modus("bauen")
    assert "Podest" in fragen[0] and bau.modus == "rechnen"


def test_neues_projekt_verlaesst_den_baumodus(bau):
    bau.setze_projekt(Projekt("Leer"))
    assert bau.modus == "rechnen" and not bau._docks["Rechnen"].isHidden()


# Projektbaum


def test_teile_stehen_im_projektbaum_der_rest_ist_grau(f):
    f.projekt.quellen["PA"] = Quelle((1, 6, 4), 100)
    f.setze_modus("bauen")
    f._neues_teil("buehne")
    raum, kinder = zeilen(f, "Raum")
    assert [k.text(0) for k in kinder[:2]] == ["Saal, 20 × 12 × 6 m", "Bühne"]
    assert not any(k.isDisabled() for k in (raum, *kinder[:2]))
    assert all(k.isDisabled() for k in kinder[2:])
    for titel in ("Materialien", "Lautsprecher", "Hörplätze", "Ergebnisse"):
        zweig, unten = zeilen(f, titel)
        assert zweig.isDisabled() and all(k.isDisabled() for k in unten)
        assert f._baummenue(zweig) == []
    assert zeilen(f, "Lautsprecher")[1][0].text(0) == "PA"

    texte = [a.text() for gruppe in f._baummenue(raum) for a in gruppe]
    assert texte[: len(bauen.ARTEN)] == [text for text, _ in bauen.ARTEN.values()]
    texte = [a.text() for gruppe in f._baummenue(kinder[1]) for a in gruppe]
    assert "&Löschen" in texte and "&Verdoppeln" in texte and "U&mbenennen" in texte
    f.setze_modus("rechnen")
    assert "Flächen" in zeilen(f, "Raum")[1][0].text(0)
    assert not zeilen(f, "Lautsprecher")[0].isDisabled()


def test_kopieren_einfuegen_verdoppeln_loeschen_umbenennen(bau, meldungen):
    bau._neues_teil("stuetze")
    bau.kopieren.trigger()
    bau.einfuegen_kopie.trigger()
    bau.verdoppeln.trigger()
    namen = [t.name for t in bau.projekt.saalplan.teile]
    assert namen == ["Stütze", "Stütze 2", "Stütze 3"] and bau.auswahl == ("teil", "Stütze 3")
    assert len({t.masse["versatz_m"] for t in bau.projekt.saalplan.teile}) == 3
    bau._benenne_um("teil", "Stütze 3", "Pfeiler")
    assert bau.auswahl == ("teil", "Pfeiler")
    bau._benenne_um("teil", "Pfeiler", "Stütze")
    assert "gibt es schon" in meldungen[0] and bau.projekt.saalplan.teile[2].name == "Pfeiler"
    bau.loeschen.trigger()
    assert [t.name for t in bau.projekt.saalplan.teile] == namen[:2] and bau.auswahl == bauen.SAAL
    assert not bau.loeschen.isEnabled()
    bau.setze_modus("rechnen")  # dort gibt es keine Teile
    assert not bau.einfuegen_kopie.isEnabled()


# Masse eingeben


def test_masse_dach_und_trapez(bau, meldungen):
    setze(bau, "laenge", 30)
    felder = bau.eigenschaften.felder
    felder["dach"].setCurrentIndex(felder["dach"].findData("sattel"))
    bau.eigenschaften.erledige()
    bau.eigenschaften.felder["trapez"].setChecked(True)
    bau.eigenschaften.erledige()
    setze(bau, "hinten", 18)
    assert bau.projekt.saalplan == Saalplan(30, 12, 6, 18, "sattel", 8)
    vorher = bau.projekt.raum
    setze(bau, "first", 5)
    assert "First" in meldungen[0] and bau.projekt.raum is vorher
    assert bau.eigenschaften.felder["first"].value() == 8


def test_jedes_teil_passt_in_kleine_und_grosse_saele(bau, meldungen):
    assert set(bauen.ARTEN) == set(TEILE)
    for laenge, breite, hoehe in ((8, 6, 3), (20, 12, 6), (60, 35, 14)):
        bau._setze_plan(Saalplan(laenge, breite, hoehe), auswahl=bauen.SAAL)
        for art in bauen.ARTEN:
            bau._neues_teil(art)
            assert not meldungen and bau.auswahl[0] == "teil", (art, laenge, meldungen)
            assert "Achtung" not in bau.saalstand.text(), (art, laenge, bau.saalstand.text())
            assert not bau.saalbild.grab().isNull()
            if laenge < 10:  # fuer alles zusammen zu klein
                bau.loeschen.trigger()


def test_freier_grundriss_im_fenster(bau, meldungen):
    bau._neues_teil("rang")
    bau.waehle("saal", "Saal")
    felder = bau.eigenschaften.felder
    felder["frei"].setChecked(True)
    bau.eigenschaften.erledige()
    assert "laenge" not in bau.eigenschaften.felder and len(bau.projekt.saalplan.ecken_m) == 4
    assert not bau.eigenschaften.felder["x1"].isEnabled()
    bau.eigenschaften.felder["+2"].click()
    bau.eigenschaften.erledige()
    setze(bau, "x3", 15)
    assert bau.projekt.saalplan.ecken_m == ((0, 0), (20, 0), (15, 6), (20, 12), (0, 12))
    assert bau.projekt.raum.volumen_m3 == pytest.approx((240 - 30) * 6, rel=0.05)
    assert not bau.saalbild.grab().isNull() and not meldungen
    setze(bau, "x3", 0)  # Ecke auf der Stirnwand trennt den Saal
    assert meldungen and bau.projekt.saalplan.ecken_m[2] == (15, 6)
    bau.waehle("teil", "Rang")
    seite = bau.eigenschaften.felder["seite"]
    assert [seite.itemData(i) for i in range(seite.count())] == ["1", "2", "3", "4"]
    seite.setCurrentIndex(0)
    bau.eigenschaften.erledige()
    assert {"abstand_m", "ende_m"} <= set(bau.eigenschaften.felder)
    bau.waehle("saal", "Saal")
    bau.eigenschaften.felder["−3"].click()
    bau.eigenschaften.erledige()
    assert len(bau.projekt.saalplan.ecken_m) == 4
    bau.eigenschaften.felder["frei"].setChecked(False)
    bau.eigenschaften.erledige()
    assert not bau.projekt.saalplan.ecken_m and teil(bau, "Rang")["seite"] == "links"


def test_ecken_mit_der_maus(bau):
    bau._setze_plan(bau.projekt.saalplan.mit_ecken(), auswahl=bauen.SAAL)
    bild = bau.saalbild
    bild.resize(600, 600)
    bild._passe_ein()
    ort = bild._punkt(GRUND, (5, 0))
    links, keine = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    bild.mouseDoubleClickEvent(
        QMouseEvent(QEvent.Type.MouseButtonDblClick, ort, ort, links, links, keine)
    )
    ecken = bau.projekt.saalplan.ecken_m
    assert len(ecken) == 5 and ecken[1] == pytest.approx((5, 0), abs=0.1)
    bild._passe_ein()
    ort, ziel = bild._punkt(GRUND, ecken[1]), bild._punkt(GRUND, (5, 3))
    maus(bild, [ort, ziel])
    assert bau.projekt.saalplan.ecken_m[1] == pytest.approx((5, 3), abs=0.051)
    bild._passe_ein()
    menue = bild.eckenmenue(bild._punkt(GRUND, bau.projekt.saalplan.ecken_m[1]))
    assert [a.text() for a in menue.actions()] == ["Ecke 2 löschen"]
    menue.actions()[0].trigger()
    assert len(bau.projekt.saalplan.ecken_m) == 4
    assert not bild.eckenmenue(bild._punkt(GRUND, (0, 0))).actions()[0].isEnabled()
    assert bild.eckenmenue(bild._punkt(GRUND, (10, 6))) is None
    # Im 3D-Bild an der Wand ziehen, die Nachbarn bleiben rechtwinklig
    griff = bau._ansicht.szene.griffe["wand 2"].ort_m
    maus(bau._ansicht, bildorte(bau, [griff, griff + [2, 0, 0]]))
    assert bau.projekt.saalplan.ecken_m == ((0, 0), (22, 0), (22, 12), (0, 12))
    bau.zurueck.trigger()
    assert bau.projekt.saalplan.ecken_m[1] == (20, 0)


def test_seite_eines_rangs(bau):
    bau._neues_teil("rang")
    assert "abstand_m" not in bau.eigenschaften.felder
    feld = bau.eigenschaften.felder["seite"]
    feld.setCurrentIndex(feld.findData("links"))
    bau.eigenschaften.erledige()
    assert "abstand_m" in bau.eigenschaften.felder and teil(bau, "Rang")["seite"] == "links"


def test_teil_ausserhalb_wird_gemeldet(bau):
    bau._neues_teil("buehne")
    setze(bau, "abstand_m", 50)
    assert "„Bühne“ liegt außerhalb" in bau.saalstand.text()
    assert "außerhalb" in zeilen(bau, "Raum")[1][1].text(0)
    bau.zurueck.trigger()
    assert "Achtung" not in bau.saalstand.text() and teil(bau)["abstand_m"] == 0


def test_materialien_bleiben(bau):
    bau._neues_teil("rang")
    for schicht in ("Rang", "Rang Oberseite", "Wände"):
        bau.projekt.raum = bearbeiten.weise_zu(bau.projekt.raum, schicht, HOLZ)
    setze(bau, "vorn_m", 50)  # ragt aus dem Saal
    setze(bau, "vorn_m", 3)
    bau._benenne_um("teil", "Rang", "Empore")
    schichten = bearbeiten.schichten(bau.projekt.raum)
    for schicht in ("Empore", "Empore Oberseite", "Wände"):
        assert schichten[schicht].materialtext == "Holz", schicht
    assert not schichten["Boden"].zugewiesen
    bau.verdoppeln.trigger()
    assert bearbeiten.schichten(bau.projekt.raum)["Empore 2"].materialtext == "Holz"
    # Ein neues Teil erbt nichts von einem geloeschten
    bau._loesche_teil("Empore")
    bau._neues_teil("rang")
    bau._benenne_um("teil", "Rang", "R")
    assert not bearbeiten.schichten(bau.projekt.raum)["R"].zugewiesen


# Maus


def test_im_bild_waehlen_ziehen_und_zuruecknehmen(bau):
    bau._neues_teil("buehne")
    bau.waehle()
    ort = [2.5, 4.0, 0.8]  # auf der Buehne, neben ihren Griffen
    orte = bildorte(bau, [ort, np.add(ort, [2, 1, 0])])
    maus(bau._ansicht, orte[:1])
    assert bau.auswahl == ("teil", "Bühne")
    maus(bau._ansicht, orte)
    assert (teil(bau)["abstand_m"], teil(bau)["versatz_m"]) == (2, 1)
    assert "Abstand" in bau.statusBar().currentMessage()
    # Der Raum ist mitgegangen, und der ganze Zug ist ein Schritt
    buehne = [f for f in bau.projekt.raum.flaechen if f.material.name == "Bühne"]
    assert np.min([f.ecken_m[:, 0].min() for f in buehne]) == pytest.approx(2)
    bau.zurueck.trigger()
    assert teil(bau)["abstand_m"] == 0 and len(bau.projekt.saalplan.teile) == 1


def test_griffe_im_bild_mit_und_ohne_raster(bau):
    bau._neues_teil("buehne")
    griff = bau._ansicht.szene.griffe["oben"].ort_m
    maus(bau._ansicht, bildorte(bau, [griff, griff + [0, 0, 1.13]]))
    assert teil(bau)["hoehe_m"] == 1.9
    bau.rasterweite.setValue(0.5)
    griff = bau._ansicht.szene.griffe["hinten"].ort_m
    maus(bau._ansicht, bildorte(bau, [griff, griff + [1.2, 0, 0]]))
    assert teil(bau)["laenge_m"] == 6
    bau.mit_raster.setChecked(False)
    assert bau.raster_m is None and not bau.rasterweite.isEnabled()
    griff = bau._ansicht.szene.griffe["hinten"].ort_m
    maus(bau._ansicht, bildorte(bau, [griff, griff + [0.33, 0, 0]]))
    assert teil(bau)["laenge_m"] == pytest.approx(6.33, abs=0.011)


def test_grundriss_und_schnitt_bearbeiten(bau):
    bau._neues_teil("buehne")
    bau.waehle()
    bild = bau.saalbild
    bild.resize(600, 600)
    bild._passe_ein()
    s = bild._massstab
    ort = bild._punkt(GRUND, (2.5, 6))
    maus(bild, [ort, ort + QPointF(2 * s, -1 * s)])  # waehlt und zieht; oben im Bild ist +y
    assert bau.auswahl == ("teil", "Bühne")
    assert (teil(bau)["abstand_m"], teil(bau)["versatz_m"]) == (2, 1)
    oben = bild._punkt(RISS, bau._ansicht.szene.griffe["oben"].ort_m[RISS])
    maus(bild, [oben, oben + QPointF(0, -0.5 * s)])
    assert teil(bau)["hoehe_m"] == pytest.approx(1.3)
    bild._passe_ein()
    maus(bild, [bild._punkt(GRUND, (15, 6))])
    assert bau.auswahl == bauen.SAAL
    maus(bild, [QPointF(2, 2)])
    assert bau.auswahl is None


def test_lautsprecher_sind_beim_bauen_nicht_waehlbar(f):
    f.projekt.quellen["PA"] = Quelle((10, 6, 0.5), 100)
    f.setze_modus("bauen")
    f._ansicht.szene.blicke("schraeg")
    maus(f._ansicht, bildorte(f, [(10, 6, 0.5)]))
    assert f.auswahl == bauen.SAAL
    assert not any(a.isEnabled() for a in f.einfuegen["Lautsprecher"])


def test_plan_ueberlebt_speichern(bau, tmp_path):
    bau._neues_teil("rang")
    bau.geaendert = False
    bau.projekt.speichere(tmp_path / "s.akufora")
    plan = bau.projekt.saalplan
    assert bau.lade(tmp_path / "s.akufora") and bau.modus == "rechnen"
    bau.setze_modus("bauen")
    assert bau.projekt.saalplan == plan and not bau.geaendert
    assert plan.teile == (Teil("rang", "Rang", plan.teile[0].masse),)
