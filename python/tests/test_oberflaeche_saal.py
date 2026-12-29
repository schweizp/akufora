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
    f.projekt.quellen["PA"] = Quelle((1, 0, 4), 100)
    f.setze_modus("bauen")
    f._neues_teil("buehne")
    raum, kinder = zeilen(f, "Raum")
    assert [k.text(0) for k in kinder[:2]] == ["Saal, 20 × 12 × 6 m", "Bühne"]
    assert not any(k.isDisabled() for k in (raum, *kinder[:2]))
    assert [k.text(0) for k in kinder[2:] if not k.isDisabled()] == ["Nullpunkt: Mittellinie"]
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
    assert bau.projekt.saalplan.ecken_m == ((0, -6), (20, -6), (15, 0), (20, 6), (0, 6))
    assert bau.projekt.raum.volumen_m3 == pytest.approx((240 - 30) * 6, rel=0.05)
    assert not bau.saalbild.grab().isNull() and not meldungen
    setze(bau, "x3", 0)  # Ecke auf der Stirnwand trennt den Saal
    assert meldungen and bau.projekt.saalplan.ecken_m[2] == (15, 0)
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
    ort = bild._punkt(GRUND, (5, -6))
    links, keine = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    bild.mouseDoubleClickEvent(
        QMouseEvent(QEvent.Type.MouseButtonDblClick, ort, ort, links, links, keine)
    )
    ecken = bau.projekt.saalplan.ecken_m
    assert len(ecken) == 5 and ecken[1] == pytest.approx((5, -6), abs=0.1)
    bild._passe_ein()
    ort, ziel = bild._punkt(GRUND, ecken[1]), bild._punkt(GRUND, (5, -3))
    maus(bild, [ort, ziel])
    assert bau.projekt.saalplan.ecken_m[1] == pytest.approx((5, -3), abs=0.051)
    bild._passe_ein()
    menue = bild.eckenmenue(bild._punkt(GRUND, bau.projekt.saalplan.ecken_m[1]))
    assert [a.text() for a in menue.actions()] == ["Ecke 2 löschen"]
    menue.actions()[0].trigger()
    assert len(bau.projekt.saalplan.ecken_m) == 4
    assert not bild.eckenmenue(bild._punkt(GRUND, (0, -6))).actions()[0].isEnabled()
    assert bild.eckenmenue(bild._punkt(GRUND, (10, 0))) is None
    # Im 3D-Bild an der Wand ziehen, die Nachbarn bleiben rechtwinklig
    griff = bau._ansicht.szene.griffe["wand 2"].ort_m
    maus(bau._ansicht, bildorte(bau, [griff, griff + [2, 0, 0]]))
    assert bau.projekt.saalplan.ecken_m == ((0, -6), (22, -6), (22, 6), (0, 6))
    bau.zurueck.trigger()
    assert bau.projekt.saalplan.ecken_m[1] == (20, -6)


def test_seite_eines_rangs(bau):
    bau._neues_teil("rang")
    assert "abstand_m" not in bau.eigenschaften.felder
    feld = bau.eigenschaften.felder["seite"]
    feld.setCurrentIndex(feld.findData("links"))
    bau.eigenschaften.erledige()
    assert "abstand_m" in bau.eigenschaften.felder and teil(bau, "Rang")["seite"] == "links"


def aktion(f, art):
    return f.teilaktionen[list(bauen.ARTEN).index(art)]


def fahre(feld, ort):
    """Bewegt die Maus ohne gedrueckte Taste."""
    keine = Qt.MouseButton.NoButton
    art, ohne = QEvent.Type.MouseMove, Qt.KeyboardModifier.NoModifier
    feld.mouseMoveEvent(QMouseEvent(art, ort, ort, keine, keine, ohne))


def test_flaeche_im_grundriss_und_im_schnitt_waehlen(bau):
    bild = bau.saalbild
    bild.resize(600, 600)
    aktion(bau, "wandfeld").trigger()
    assert not bau.projekt.saalplan.teile and "Wand anklicken" in bau.bauhinweis.text()
    bild._passe_ein()
    fahre(bild, bild._punkt(GRUND, (8, 5.9)))
    assert bild.vorschau[0] == "rechts" and bau._ansicht.szene.vorschau == bild.vorschau
    assert not bild.grab().isNull()
    maus(bild, [bild._punkt(GRUND, (8, 1))])  # mitten im Saal ist keine Wand
    assert not bau.projekt.saalplan.teile and "keine passende Wand" in (
        bau.statusBar().currentMessage()
    )
    maus(bild, [bild._punkt(GRUND, (8, 5.9))])
    feld = teil(bau, "Vorhang")
    assert (feld["seite"], feld["abstand_m"]) == ("rechts", pytest.approx(6, abs=0.11))
    assert bau.auswahl == ("teil", "Vorhang") and bild.platziert is None
    # Eine andere Wand fuer dasselbe Teil, diesmal im Laengsschnitt
    bau.eigenschaften.felder["wand_im_bild"].click()
    bau.eigenschaften.erledige()
    bild._passe_ein()
    maus(bild, [bild._punkt(RISS, (19.9, 1.5))])
    assert teil(bau, "Vorhang")["seite"] == "hinten" and len(bau.projekt.saalplan.teile) == 1
    bau.zurueck.trigger()
    assert teil(bau, "Vorhang")["seite"] == "rechts"
    bau.zurueck.trigger()
    assert not bau.projekt.saalplan.teile


def test_flaeche_im_3d_bild_waehlen(bau):
    ansicht = bau._ansicht
    aktion(bau, "bodenfeld").trigger()
    (ort,) = bildorte(bau, [[12, 1, 0]])
    fahre(ansicht, ort)
    assert ansicht.szene.vorschau[0] is None and ansicht.szene._teile["wahl"]
    maus(ansicht, [ort])
    m = teil(bau, "Bestuhlung")
    assert (m["abstand_m"] + m["laenge_m"] / 2, m["versatz_m"]) == pytest.approx((12, 1), abs=0.06)
    assert not ansicht.szene._teile["wahl"]  # ein Feld auf dem Boden liegt an keiner Wand
    aktion(bau, "wandfeld").trigger()
    maus(ansicht, bildorte(bau, [[0, 1, 3]]))
    m = teil(bau, "Vorhang")
    assert m["seite"] == "vorn" and m["unten_m"] == pytest.approx(1.5, abs=0.06)
    assert ansicht.szene._teile["wahl"]  # die Wand bleibt hervorgehoben


def test_flaechenwahl_abbrechen_oder_vorgabe_nehmen(bau):
    aktion(bau, "rang").trigger()
    bau._esc.trigger()
    assert bau.saalbild.platziert is None and not bau.projekt.saalplan.teile
    assert bau.wahlknoepfe.isHidden() and not bau._esc.isEnabled()
    aktion(bau, "rang").trigger()
    bau.ohne_wahl.click()
    assert teil(bau, "Rang")["seite"] == "hinten"
    for beende in (
        bau.zurueck.trigger,
        lambda: bau.waehle(*bauen.SAAL),
        lambda: bau.messen.setChecked(True),
        lambda: bau.setze_modus("rechnen"),
    ):
        aktion(bau, "stuetze").trigger()
        beende()
        assert bau._zu_legen is None and bau._ansicht.platziert is None
    bau.setze_modus("bauen")
    aktion(bau, "buehne").trigger()  # hat ihren Platz an der Stirnwand
    assert teil(bau)["abstand_m"] == 0


def test_wand_aus_der_liste_ist_hervorgehoben(bau):
    bau._setze_plan(bau.projekt.saalplan.mit_ecken().setze_ecke(3, 20, -4), auswahl=bauen.SAAL)
    bau._neues_teil("wandfeld")
    feld = bau.eigenschaften.felder["seite"]
    feld.setCurrentIndex(feld.findData("2"))  # nur 2 m breit, das Feld wird schmaler
    bau.eigenschaften.erledige()
    assert teil(bau, "Vorhang")["laenge_m"] == 2
    assert bauen.wand_des_gewaehlten(bau.projekt.saalplan, bau.auswahl) == "2"
    grenzen = np.array(bau._ansicht.szene._teile["wahl"][0].GetBounds()).reshape(3, 2)
    assert grenzen == pytest.approx(np.array([[20, 20], [-6, -4], [0, 6]]), abs=1e-6)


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
    ort = [2.5, -2.0, 0.8]  # auf der Buehne, neben ihren Griffen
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
    ort = bild._punkt(GRUND, (2.5, 0))
    maus(bild, [ort, ort + QPointF(2 * s, -1 * s)])  # waehlt und zieht; oben im Bild ist +y
    assert bau.auswahl == ("teil", "Bühne")
    assert (teil(bau)["abstand_m"], teil(bau)["versatz_m"]) == (2, 1)
    oben = bild._punkt(RISS, bau._ansicht.szene.griffe["oben"].ort_m[RISS])
    maus(bild, [oben, oben + QPointF(0, -0.5 * s)])
    assert teil(bau)["hoehe_m"] == pytest.approx(1.3)
    bild._passe_ein()
    maus(bild, [bild._punkt(GRUND, (15, 0))])
    assert bau.auswahl == bauen.SAAL
    maus(bild, [QPointF(2, 2)])
    assert bau.auswahl is None


def test_lautsprecher_sind_beim_bauen_nicht_waehlbar(f):
    f.projekt.quellen["PA"] = Quelle((10, 0, 0.5), 100)
    f.setze_modus("bauen")
    f._ansicht.szene.blicke("schraeg")
    maus(f._ansicht, bildorte(f, [(10, 0, 0.5)]))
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


# Nullpunkt


def spanne(f):
    """Kleinstes und groesstes x und y des Raums."""
    ecken = np.concatenate([w.ecken_m for w in f.projekt.raum.flaechen])[:, :2]
    return [*ecken.min(axis=0), *ecken.max(axis=0)]


def marke(f):
    return next(k for k in zeilen(f, "Raum")[1] if k.text(0).startswith("Nullpunkt"))


def test_nullpunkt_liegt_auf_der_mittellinie_und_bleibt_dort(bau):
    assert spanne(bau) == pytest.approx([0, -6, 20, 6])
    setze(bau, "breite", 16)
    assert spanne(bau) == pytest.approx([0, -8, 20, 8])
    bau.waehle(*bearbeiten.NULLPUNKT)
    assert marke(bau).text(0) == "Nullpunkt: Mittellinie"
    assert not bau.eigenschaften.felder["mittig"].isEnabled() and not bau.mittig.isEnabled()
    assert not bau.loeschen.isEnabled() and not bau.umbenennen.isEnabled()


@pytest.mark.parametrize("modus", ["bauen", "rechnen"])
def test_nullpunkt_in_den_eigenschaften(bau, modus):
    bau.projekt.punkte_m["A"] = (5, 1, 1.2)
    bau.setze_modus(modus)
    bau.waehle(*bearbeiten.NULLPUNKT)
    setze(bau, "laengs", 3)
    setze(bau, "quer", -2)
    assert spanne(bau) == pytest.approx([-3, -4, 17, 8])
    assert bau.projekt.punkte_m["A"] == (2, 3, 1.2)
    assert marke(bau).text(0) == "Nullpunkt: 2 m links, 3 m ab vorn"
    bau.eigenschaften.felder["mittig"].click()
    bau.eigenschaften.erledige()
    assert spanne(bau) == pytest.approx([-3, -6, 17, 6])
    for _ in range(3):  # je Angabe ein Schritt
        bau.zurueck.trigger()
    assert spanne(bau) == pytest.approx([0, -6, 20, 6])
    assert bau.projekt.punkte_m["A"] == (5, 1, 1.2)


@pytest.mark.parametrize("modus", ["bauen", "rechnen"])
def test_nullpunkt_im_3d_bild_ziehen(bau, modus):
    bau.setze_modus(modus)
    szene = bau._ansicht.szene
    szene.blicke("schraeg")
    orte = bildorte(bau, [(0, 0, 0), (2, 1.5, 0)])
    maus(bau._ansicht, orte[:1])
    assert bau.auswahl == bearbeiten.NULLPUNKT
    maus(bau._ansicht, orte)
    assert spanne(bau) == pytest.approx([-2, -7.5, 18, 4.5])
    assert not szene.nullzug_m.any()
    # Die Kamera geht mit: Die Marke steht jetzt dort, wo die Maus losliess
    (ort,) = bildorte(bau, [(0, 0, 0)])
    assert (ort - orte[1]).manhattanLength() < 2
    bau.zurueck.trigger()
    assert spanne(bau) == pytest.approx([0, -6, 20, 6]) and bau.projekt.nullpunkt_m == (0, 0)
    (ort,) = bildorte(bau, [(0, 0, 0)])
    assert (ort - orte[0]).manhattanLength() < 2


def test_nullpunkt_im_grundriss_ziehen_und_weiterbauen(bau):
    bau._neues_teil("buehne")
    bild = bau.saalbild
    bild.resize(600, 600)
    bau.waehle("saal", "Saal")
    bild._passe_ein()
    ziel = bild._punkt(GRUND, (5.04, -2.02))
    maus(bild, [bild._punkt(GRUND, (0, 0)), ziel])
    assert bau.auswahl == bearbeiten.NULLPUNKT
    assert bau.projekt.nullpunkt_m == pytest.approx((5, -2))  # auf dem Raster
    assert spanne(bau) == pytest.approx([-5, -4, 15, 8])
    # Griffe und neue Masse zaehlen richtig weiter
    bau.waehle("teil", "Bühne")
    griff = bau._ansicht.szene.griffe["hinten"].ort_m
    assert griff == pytest.approx((0, 2, 0.4))
    maus(bau._ansicht, bildorte(bau, [griff, griff + [2, 0, 0]]))
    assert teil(bau)["laenge_m"] == 7 and spanne(bau) == pytest.approx([-5, -4, 15, 8])
    bau.waehle("saal", "Saal")
    bau.eigenschaften.felder["frei"].setChecked(True)
    bau.eigenschaften.erledige()
    felder = bau.eigenschaften.felder
    assert [felder[n].value() for n in ("x1", "y1", "x2")] == pytest.approx([-5, -4, 15])
    setze(bau, "y1", -6)
    assert spanne(bau) == pytest.approx([-5, -6, 15, 8])
    # Zurueck zum Rechteck bleibt der Saal um seine jetzige Mitte
    bau.eigenschaften.felder["frei"].setChecked(False)
    bau.eigenschaften.erledige()
    assert spanne(bau) == pytest.approx([-5, -5, 15, 7])


def test_nullpunkt_gilt_fuer_alle_varianten(bau):
    bau.setze_modus("rechnen")
    p = bau.projekt
    p.quellen["PA"], p.punkte_m["A"] = Quelle((1, 0, 4), 100), (9, 1, 1.2)
    p.varianten.append(p.variante("Zwei"))
    p.varianten.append(p.variante("Drei"))
    for stand in (p, *p.varianten):
        stand.berechne("Direkt", "direktschall")
    bau.waehle_variante(p.varianten[0])
    bau.verschiebe_nullpunkt((1, 2))
    staende = [p, *p.varianten]
    assert [s.punkte_m["A"] for s in staende] == [(8, -1, 1.2)] * 3
    bau.zurueck.trigger()
    assert [s.punkte_m["A"] for s in staende] == [(9, 1, 1.2)] * 3
    bau.vor.trigger()
    assert [s.punkte_m["A"] for s in staende] == [(8, -1, 1.2)] * 3
    assert [s.nullpunkt_m for s in staende] == [(1, 2)] * 3
    assert all(s.ist_aktuell("Direkt") for s in staende)


def test_nullpunkt_eines_importierten_modells(f):
    f._setze_raum(bearbeiten.rechtecksaal(9, 6, 3), "Modell")
    assert marke(f).text(0) == "Nullpunkt: 3 m links"
    f._baummenue(marke(f))[0][0].trigger()
    assert spanne(f) == pytest.approx([0, -3, 9, 3])
    # Dieselbe Datei noch einmal importiert liegt wieder dort
    f._setze_raum(bearbeiten.rechtecksaal(9, 6, 3), "Modell")
    assert spanne(f) == pytest.approx([0, -3, 9, 3])


def test_nullpunkt_wartet_auf_die_rechnung(bau, meldungen, monkeypatch):
    monkeypatch.setattr(bau, "rechnung", object())
    bau.verschiebe_nullpunkt((1, 0))
    monkeypatch.undo()
    assert "Rechnung fertig" in meldungen[0] and spanne(bau) == pytest.approx([0, -6, 20, 6])
