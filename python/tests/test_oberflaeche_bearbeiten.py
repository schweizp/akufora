# SPDX-License-Identifier: GPL-3.0-or-later
"""Bearbeiten in der Oberflaeche: Import, Materialien, Objekte, Rueckgaengig, Klicken und Ziehen."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QMessageBox  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkRenderWindow  # noqa: E402

from akufora import Projekt, Quelle, kugel, lade_materialien, lade_projekt  # noqa: E402
from akufora.oberflaeche import bearbeiten, besetzung, fenster  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.dialoge import Materialwahl  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402

BOX_CSV = """name;Testbox
herkunft;selbst erzeugt
hersteller;Test
abstand_m;1
azimut;elevation;1000
0;0;100
90;0;94
180;0;80
0;90;94
0;180;80
0;270;94
"""


def wuerfel_obj(kante: float) -> str:
    ecken = [(x, y, z) for z in (0, 1) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    zeilen = [f"v {x * kante} {y * kante} {z * kante}" for x, y, z in ecken]
    zeilen += ["usemtl Boden", "f 1 2 3 4", "f 5 8 7 6", "usemtl Putz"]
    return "\n".join([*zeilen, "f 1 5 6 2", "f 2 6 7 3", "f 3 7 8 4", "f 4 8 5 1"]) + "\n"


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _eltern, _titel, text: texte.append(text))
    return texte


@pytest.fixture
def f(app, meldungen):
    f = fenster.Fenster(beispielprojekt())
    yield f
    f.geaendert = False
    f.close()


def baumtexte(f):
    zweige = [f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount())]
    return [z.child(i).text(0) for z in zweige for i in range(z.childCount())]


def test_neuer_saal_mit_material(app, f, meldungen, tmp_path):
    f.setze_projekt(Projekt(fenster.OHNE_NAMEN))
    f._setze_raum(bearbeiten.rechtecksaal(20, 12, 6))
    assert f.projekt.raum.volumen_m3 == pytest.approx(1440) and not f.projekt.raum.pruefe()
    assert "Wände (nicht zugewiesen)" in baumtexte(f)
    # Dasselbe Material auf zwei Schichten laesst sie getrennt
    putz = next(e for e in lade_materialien().suche("plaster") if len(e.absorptionsgrad) > 5)
    for schicht in ("Wände", "Decke"):
        f.projekt.raum = bearbeiten.weise_zu(f.projekt.raum, schicht, putz)
    stand = bearbeiten.schichten(f.projekt.raum)
    assert {n: s.zugewiesen for n, s in stand.items()} == {
        "Wände": True, "Decke": True, "Boden": False
    }  # fmt: skip
    assert stand["Decke"].materialtext == putz.name
    assert stand["Decke"].flaeche_m2 == pytest.approx(240)
    np.testing.assert_allclose(
        stand["Wände"].material.absorptionsgrad, putz.material().absorptionsgrad
    )
    f._setze_streugrad("Decke", 0.4)
    assert bearbeiten.schichten(f.projekt.raum)["Decke"].material.streugrad == 0.4
    # Zuweisung und Herkunft stehen auch in der Projektdatei, der Name kommt von ihr
    assert f.speichere(tmp_path / "Stadthalle.akufora")
    geladen = lade_projekt(tmp_path / "Stadthalle.akufora")
    assert geladen.name == "Stadthalle"
    stand = bearbeiten.schichten(geladen.raum)
    assert not stand["Boden"].zugewiesen and stand["Wände"].material.eintrag.herkunft
    assert not meldungen


def test_sabine():
    # 0,1 auf 624 m2 in 1440 m3
    t = bearbeiten.sabine_s(bearbeiten.rechtecksaal(20, 12, 6))
    assert t == pytest.approx(0.161 * 1440 / (0.1 * (2 * 240 + 2 * 6 * 32)), rel=2e-3)


def test_modell_importieren(f, monkeypatch, meldungen, tmp_path):
    pfad = tmp_path / "saal.obj"
    pfad.write_text(wuerfel_obj(500))  # Zentimeter
    monkeypatch.setattr(QDialog, "exec", lambda dialog: dialog.einheit.setCurrentIndex(1) or 1)
    f.setze_projekt(Projekt(fenster.OHNE_NAMEN))
    f.importiere_modell(pfad)
    assert f.projekt.raum.volumen_m3 == pytest.approx(125) and f.projekt.name == "saal"
    assert set(bearbeiten.schichten(f.projekt.raum)) == {"Boden", "Putz"} and not meldungen
    f._zurueck()
    assert f.projekt.raum is None and f.projekt.name == fenster.OHNE_NAMEN
    # Eine offene Huelle wird uebernommen, gemeldet und nicht gerechnet
    pfad.write_text(wuerfel_obj(500).replace("f 5 8 7 6\n", ""))
    f.importiere_modell(pfad)
    assert "Kanten ohne passende" in meldungen[0]
    assert any("Hülle offen" in t for t in baumtexte(f))
    f._neuer_platz()
    f._neue_quelle()
    f.rechne()
    assert "geschlossene Raumhülle" in meldungen[1] and f.rechnung is None
    pfad.write_text("kein Modell")
    f.importiere_modell(pfad)
    assert "nicht importieren" in meldungen[2]


def test_materialwahl(app):
    dialog = Materialwahl("Wand")
    gesamt = dialog.liste.rowCount()
    dialog.suche.setText("vorhang")
    sichtbar = [i for i in range(gesamt) if not dialog.liste.isRowHidden(i)]
    assert 0 < len(sichtbar) < gesamt and dialog.eintrag is None
    dialog.liste.selectRow(sichtbar[0])
    name = dialog.liste.item(sichtbar[0], 0).text()
    assert dialog.eintrag.name == name and dialog.eintrag.herkunft in dialog.herkunft.text()


def test_objekte_einfuegen_aendern_loeschen(app, f, meldungen):
    f._neue_quelle()
    assert f.auswahl == ("quelle", "Lautsprecher 1") and f.geaendert
    ort = np.array([f.projekt.quellen["Lautsprecher 1"].position_m])
    assert f.projekt.raum.enthaelt(ort).all()
    # Felder aendern das Projekt, mehrere Aenderungen desselben Felds sind ein Schritt
    for x in (3.0, 4.0):
        f.eigenschaften.felder["x"].setValue(x)
        app.processEvents()
    f.eigenschaften.felder["verzoegerung"].setValue(12.5)
    app.processEvents()
    q = f.projekt.quellen["Lautsprecher 1"]
    assert q.position_m[0] == 4.0 and q.verzoegerung_s == pytest.approx(0.0125)
    f._zurueck()
    f._zurueck()
    assert tuple(f.projekt.quellen["Lautsprecher 1"].position_m) == tuple(ort[0])
    f._vor()
    assert f.projekt.quellen["Lautsprecher 1"].position_m[0] == 4.0

    f.projekt.stumm = {"Lautsprecher 1"}
    f.eigenschaften.felder["name"].setText("Center")
    f.eigenschaften.felder["name"].editingFinished.emit()
    app.processEvents()
    assert list(f.projekt.quellen) == ["Links", "Rechts", "Center"]
    assert f.projekt.stumm == {"Center"} and f.auswahl == ("quelle", "Center")
    f._benenne_um("quelle", "Center", "Links")
    assert "gibt es schon" in meldungen[0] and "Center" in f.projekt.quellen

    f._verdoppele()
    assert f.auswahl == ("quelle", "Center 1")
    f._loesche()
    f.waehle("quelle", "Center")
    f._loesche()
    assert list(f.projekt.quellen) == ["Links", "Rechts"] and not f.projekt.stumm
    assert f.auswahl is None


def test_publikum_auf_bodenflaeche(app, f, meldungen, monkeypatch):
    f.setze_projekt(Projekt("x", raum=bearbeiten.rechtecksaal(10, 8, 4)))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: (a[3][0], True))
    monkeypatch.setattr(besetzung, "frage_besetzung", lambda *a: (True, None))
    f._neue_flaeche()
    assert f.auswahl == ("flaeche", "Boden") and len(f.projekt.publikum["Boden"].punkte_m) == 80
    assert f.ort.currentText() == "Boden" and "ein Lautsprecher" in f._erklaerung.text()
    f.eigenschaften.felder["raster"].setValue(2.0)
    app.processEvents()
    assert len(f.projekt.publikum["Boden"].punkte_m) == 20
    ecken = f.eigenschaften.felder["ecken"]
    nr = next(i for i in range(4) if ecken.item(i, 0).text() == ecken.item(i, 1).text() == "0,00")
    ecken.item(nr, 2).setText("abc")
    app.processEvents()
    assert "keine Zahl" in meldungen[0]
    f._neuer_schnitt(False)
    assert f.projekt.schnitte["Schnitt 1"].raster(f.projekt.raum).punkte_m.shape[1] == 3


def test_lautsprecherdaten(app, f, meldungen, tmp_path):
    pfad = tmp_path / "box.csv"
    pfad.write_text(BOX_CSV, encoding="utf-8")
    f.importiere_box(pfad, "Links")
    assert "Der Lautsprecher ist importiert" in meldungen[0] and "grob" in meldungen[0]
    q = f.projekt.quellen["Links"]
    assert q.lautsprecher.name == "Testbox" and tuple(q.position_m) == (5, -6, 4.5)
    f.waehle("quelle", "Rechts")
    typ = f.eigenschaften.felder["typ"]
    typ.setCurrentIndex(typ.findText("Test Testbox"))
    app.processEvents()
    assert f.projekt.quellen["Rechts"].lautsprecher.name == "Testbox"
    typ = f.eigenschaften.felder["typ"]
    typ.setCurrentIndex(typ.findText("Kugel (ungerichtet)"))
    app.processEvents()
    rechts = f.projekt.quellen["Rechts"]
    assert rechts.richtcharakteristik is kugel and rechts.lautsprecher is None


def test_klicken_und_ziehen_in_der_szene():
    szene, grafik = Szene(), vtkRenderWindow()
    grafik.AddRenderer(szene.bild)
    raum = bearbeiten.rechtecksaal(10, 8, 4)
    p = Projekt("x", raum=raum, quellen={"Box": Quelle((2, 3, 1.5))}, punkte_m={"P": (8, 6, 1)})
    szene.zeige(p)
    szene.blicke("schraeg")
    for ziel, ort in {("quelle", "Box"): (2, 3, 1.5), ("platz", "P"): (8, 6, 1)}.items():
        ((x, y),) = szene.bildlage([ort], 1.5)
        assert szene.treffer(x, y, 1.5) == ziel
    # Waende sieht man nur von innen: Von schraeg oben trifft der Strahl den Boden, nicht die Decke
    ((x, y),) = szene.bildlage([(5, 1.5, 0)], 1.5)
    assert szene.treffer(x, y, 1.5) == ("schicht", "Boden")
    assert szene.treffer(0.99, 0.99, 1.5) is None
    # Ziehen auf gleicher Hoehe und senkrecht
    ((x, y),) = szene.bildlage([(6, 5, 1.5)], 1.5)
    np.testing.assert_allclose(
        szene.zieh_ort((2, 3, 1.5), x, y, 1.5, False), (6, 5, 1.5), atol=1e-6
    )
    ((x, y),) = szene.bildlage([(2, 3, 2.7)], 1.5)
    np.testing.assert_allclose(szene.zieh_ort((2, 3, 1.5), x, y, 1.5, True), (2, 3, 2.7), atol=1e-6)
    szene.blicke("oben")
    assert szene.zieh_ort((2, 3, 1.5), 0, 0, 1.5, True) is None


def test_verlauf_ist_begrenzt():
    p, verlauf = Projekt("0"), bearbeiten.Verlauf()
    for i in range(150):
        verlauf.merke(p)
        p.name = str(i + 1)
    schritte = 0
    while verlauf.kann_zurueck:
        verlauf.zurueck(p)
        schritte += 1
    assert schritte == 100 and p.name == "50"


def test_aenderung_macht_ergebnis_veraltet(f, meldungen):
    f.live.setChecked(False)
    f.projekt.berechne("Pegel", verfahren="direktschall", flaeche="Parkett")
    f._zeige_projekt()
    f.zeige_ergebnis("Pegel")
    assert "168 Plätze" in f.beschriftung.text()
    f._setze_objekt("quelle", "Links", Quelle((6, 2, 4)), "x")
    assert "Pegel (veraltet)" in baumtexte(f) and "veraltet" in f.beschriftung.text()
    f._zurueck()
    assert "Pegel" in baumtexte(f) and "168 Plätze" in f.beschriftung.text()
    f.waehle("flaeche", "Parkett")
    f._loesche()
    assert "Pegel (veraltet)" in baumtexte(f) and not meldungen
