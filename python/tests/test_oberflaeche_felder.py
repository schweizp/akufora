# SPDX-License-Identifier: GPL-3.0-or-later
"""Eingaben verstellen nichts unbemerkt: Komma und Punkt, Mausrad, Entf, Strg+S, Doppelklick."""

import errno
import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QLocale, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox  # noqa: E402

from akufora import lade_projekt  # noqa: E402
from akufora.benutzerdatenbank import Benutzerdatenbank  # noqa: E402
from akufora.direktschall import Quelle  # noqa: E402
from akufora.gruppe import LineArray  # noqa: E402
from akufora.oberflaeche import bearbeiten, merkliste, sicherung, warten  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.dialoge import zahlenfeld  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.meldungen import fehlertext  # noqa: E402
from akufora.oberflaeche.startseite import Startseite  # noqa: E402

OBJ = """
v 0 0 0\nv 10 0 0\nv 10 8 0\nv 0 8 0\nv 0 0 5\nv 10 0 5\nv 10 8 5\nv 0 8 5
usemtl Boden\nf 4 3 2 1\nusemtl Decke\nf 5 6 7 8
usemtl Wand\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8
"""


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster(beispielprojekt())
    f.show()
    f.activateWindow()
    assert QTest.qWaitForWindowActive(f)  # sonst haben Felder keinen Fokus
    QTest.qWait(20)
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()


def rolle(feld, schritte=-1):
    mitte = QPointF(feld.rect().center())
    ereignis = QWheelEvent(
        mitte, feld.mapToGlobal(mitte), QPoint(), QPoint(0, 120 * schritte),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase,
        False,
    )  # fmt: skip
    QApplication.sendEvent(feld, ereignis)
    QTest.qWait(10)


def tippe(feld, text):
    feld.setFocus()
    feld.selectAll()
    QTest.keyClicks(feld, text)


def druecke(monkeypatch, text):
    fragen = []

    def exec_(frage):
        fragen.append(frage.text())
        next(k for k in frage.buttons() if k.text() == text).click()

    monkeypatch.setattr(QMessageBox, "exec", exec_)
    return fragen


@pytest.mark.parametrize("sprache", ["de_DE", "de_CH", "en_US"])
def test_komma_und_punkt_bedeuten_dasselbe(app, sprache):
    for text, soll in (("1,5", 1.5), ("1.5", 1.5), ("-3.5", -3.5), ("-2,25", -2.25), (".5", 0.5),
                       ("12", 12), ("4,", 4), ("1500", 1500)):  # fmt: skip
        feld = zahlenfeld(7, -1e5, 1e5, einheit="m")
        feld.setLocale(QLocale(sprache))
        tippe(feld, text)
        QTest.keyClick(feld, Qt.Key.Key_Return)
        assert feld.value() == soll, text
        feld.stepUp()  # auch der angezeigte Text wird wieder gelesen
        assert feld.value() == pytest.approx(soll + 0.1)
        assert feld.text().endswith(" m")


def test_zahlenfeld_nimmt_nur_gueltiges(app):
    feld = zahlenfeld(5, 0, 20, stellen=1, einheit="dB")
    for text, soll in (("-3", 3), ("25", 2), ("1,55", 1.5), ("1,5.2", 1.5), ("a", 5), ("", 5)):
        feld.setValue(5)
        tippe(feld, text) if text else feld.clear()
        feld.interpretText()
        assert feld.value() == soll, text
    unten = zahlenfeld(20, 10, 200)
    tippe(unten, "150")  # 1 und 15 liegen unterwegs ausserhalb oder innen
    unten.interpretText()
    assert unten.value() == 150
    pegel = zahlenfeld(94, 0, 200, stellen=1)
    pegel.setSpecialValueText("aus Messdaten")
    pegel.setValue(0)
    assert pegel.text() == "aus Messdaten"
    pegel.interpretText()
    assert pegel.value() == 0


def test_mausrad_verstellt_nur_angeklickte_felder(f):
    name = next(iter(f.projekt.quellen))
    f.waehle("quelle", name)
    QTest.qWait(10)
    f.baum.setFocus()
    vorher = f.projekt.quellen[name]
    for feld in ("x", "azimut_grad", "pegel", "typ"):
        for schritte in (-1, 1):
            rolle(f.eigenschaften.felder[feld], schritte)
    assert f.projekt.quellen[name] is vorher and not f.geaendert
    for feld in (f.verfahren, f.ort, f.genauigkeit):
        stand = feld.currentIndex()
        rolle(feld)
        rolle(feld, 1)
        assert feld.currentIndex() == stand
    f.eigenschaften.felder["x"].setFocus()
    rolle(f.eigenschaften.felder["x"])
    assert f.projekt.quellen[name].position_m[0] == pytest.approx(vorher.position_m[0] - 0.1)


def test_mausrad_blaettert_ueber_feldern_weiter(f):
    if not hasattr(QTest, "wheelEvent"):
        pytest.skip("dieses Qt stellt kein Mausrad nach")
    f.resize(1000, 600)
    f.waehle("quelle", next(iter(f.projekt.quellen)))
    QTest.qWait(50)
    f.baum.setFocus()
    balken, feld = f.eigenschaften.verticalScrollBar(), f.eigenschaften.felder["x"]
    assert balken.value() == 0 and balken.maximum() > 0
    ort = QPointF(feld.mapTo(f, feld.rect().center()))
    QTest.wheelEvent(f.windowHandle(), ort, QPoint(0, -120))
    QTest.qWait(50)
    assert balken.value() > 0 and not f.geaendert


def test_entf_in_einer_tabelle_loescht_kein_objekt(f):
    array = LineArray(Quelle((0, 0, 0)), (3.0, 3.0, 5.0), 0.28, [0.0] * 3)
    f._fuege_ein("gruppe", "Line-Array", array)
    QTest.qWait(10)
    elemente = f.eigenschaften.felder["elemente"]
    for tafel in (elemente, f.tafel):
        tafel.setFocus()
        QTest.keyClick(tafel, Qt.Key.Key_Delete)
        QTest.qWait(10)
        assert len(f.projekt.gruppen) == 1
    f.baum.setFocus()
    QTest.keyClick(f.baum, Qt.Key.Key_Delete)  # Gegenprobe
    QTest.qWait(10)
    assert not f.projekt.gruppen


def test_getippte_zahl_wird_mitgespeichert(f, tmp_path, monkeypatch):
    # Ein langsamer Rechner zeigt das Wartefenster; ohne Fenstersystem kommt der Fokus nicht zurueck
    monkeypatch.setattr(warten, "SOFORT_S", 60)
    pfad = tmp_path / "saal.akufora"
    assert f.speichere(pfad)
    name = next(iter(f.projekt.quellen))
    f.waehle("quelle", name)
    QTest.qWait(10)
    tippe(f.eigenschaften.felder["x"], "7.5")
    assert f._speichere() and not f.geaendert
    assert lade_projekt(pfad).quellen[name].position_m[0] == 7.5
    assert f.eigenschaften.felder["x"].hasFocus()  # gleich weiter tippen
    tippe(f.eigenschaften.felder["name"], "Neu")
    assert f._speichere()
    assert "Neu" in lade_projekt(pfad).quellen


def test_doppelklick_auf_rechnen_bricht_nicht_ab(f):
    f.genauigkeit.setCurrentIndex(1)
    f.knopf.click()
    f._takt.stop()
    f.knopf.click()
    assert f.rechnung is not None
    f._gedrueckt_s -= 10
    f.knopf.click()
    assert f.rechnung is None


def test_meldungen_bleiben_waehrend_der_rechnung(f, tmp_path):
    f.genauigkeit.setCurrentIndex(2)
    f._rechendock.hide()
    f.rechne()
    f._takt.stop()
    assert not f._rechendock.isHidden()  # sonst waeren Fortschritt und Abbrechen verborgen
    f._neuer_platz()
    f._sicherung_scheitert("Kein Platz")
    assert not f._sicherungswarnung.isHidden()
    assert "Kein Platz" in f._sicherungswarnung.toolTip()
    f.sichere()
    f.sicherung.warte()
    QApplication.processEvents()
    assert f._sicherungswarnung.isHidden()
    f._sicherung_scheitert("Kein Platz")
    assert f.speichere(tmp_path / "saal.akufora")
    assert f._sicherungswarnung.isHidden()
    f._sicherung_scheitert("Kein Platz")  # kommt aus dem Hintergrund erst nach dem Speichern
    assert f._sicherungswarnung.isHidden()
    if f.rechnung.abfrage() is None:
        f._frage_ab()
        assert "läuft seit" in f._stand_text.text()
    assert f.statusBar().currentMessage().startswith("Gespeichert")


def test_fremde_aenderung_wird_nicht_still_ueberschrieben(f, monkeypatch, tmp_path):
    pfad, anderswo = tmp_path / "saal.akufora", tmp_path / "zwei.akufora"
    assert f.speichere(pfad) and f.lade(pfad)

    def fremd():
        p = beispielprojekt()
        p.name = "Kollege"
        p.speichere(pfad)
        os.utime(pfad, (2e9, 2e9 + time.monotonic()))

    fragen = druecke(monkeypatch, "Abbrechen")
    assert f._speichere() and f._speichere() and not fragen  # eigene Fassungen: keine Frage
    fremd()
    assert not f._speichere() and "anderer Seite" in fragen[0]
    assert lade_projekt(pfad).name == "Kollege"
    druecke(monkeypatch, "Speichern unter …")
    monkeypatch.setattr(
        "akufora.oberflaeche.fenster.QFileDialog.getSaveFileName", lambda *_: (str(anderswo), "")
    )
    assert f._speichere() and f.pfad == anderswo
    assert lade_projekt(pfad).name == "Kollege" and lade_projekt(anderswo).name == "Beispielsaal"
    assert f.speichere(pfad)  # ein ausdruecklich gewaehlter Ort, dort fragt schon der Dateidialog
    fremd()
    druecke(monkeypatch, "Überschreiben")
    assert f._speichere() and lade_projekt(pfad).name == "Beispielsaal"


def test_sicherung_kennt_fremde_aenderung_vor_ihr(f, tmp_path):
    """Die Datei aendert sich zwischen Oeffnen und Sicherung, dann stuerzt das Programm ab."""
    pfad = tmp_path / "saal.akufora"
    assert f.speichere(pfad)
    f._neuer_platz()
    os.utime(pfad, (2e9, 2e9))
    f.sichere()
    f.sicherung.warte()
    f.sicherung._sperre.unlock()
    (fund,) = sicherung.finde()
    assert fund.original_neuer
    fund.gib_frei()


def test_erneuter_import_behaelt_materialien(f, monkeypatch, tmp_path):
    pfad = tmp_path / "saal.obj"
    pfad.write_text(OBJ, encoding="utf-8")
    fragen, antwort = [], QMessageBox.StandardButton.Yes
    monkeypatch.setattr(
        QMessageBox, "question", lambda _e, _t, text: fragen.append(text) or antwort
    )
    monkeypatch.setattr(QDialog, "exec", lambda _: 1)
    f.importiere_modell(pfad)
    assert not fragen  # im Beispielsaal heisst keine Schicht so
    eintrag = next(iter(Benutzerdatenbank().alle_materialien().suche()))
    f.projekt.raum = bearbeiten.weise_zu(f.projekt.raum, "Wand", eintrag)
    f.projekt.raum = bearbeiten.mit_streugrad(f.projekt.raum, "Wand", 0.4)
    material = bearbeiten.schichten(f.projekt.raum)["Wand"].material

    def zugewiesen():
        return {n for n, s in bearbeiten.schichten(f.projekt.raum).items() if s.zugewiesen}

    f.importiere_modell(pfad)
    assert zugewiesen() == {"Wand"} and f"Wand: {eintrag.name}" in fragen[0]
    assert bearbeiten.schichten(f.projekt.raum)["Wand"].material == material
    antwort = QMessageBox.StandardButton.No
    f.importiere_modell(pfad)
    assert zugewiesen() == set()
    f._zurueck()
    assert zugewiesen() == {"Wand"}


def test_startseite_nennt_zuletzt_geoeffnete(app, monkeypatch, tmp_path):
    pfade = [tmp_path / f"Saal & {nr}.akufora" for nr in range(5)]
    for pfad in pfade:
        beispielprojekt().speichere(pfad)
        merkliste.merke(pfad)
    monkeypatch.setattr("akufora.oberflaeche.startseite.ZULETZT", 3)
    f = Fenster()
    knoepfe = f.startseite.zuletzt
    assert [k.toolTip() for k in knoepfe] == [str(p) for p in pfade[:1:-1]]
    pfade[4].unlink()
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    knoepfe[0].click()
    assert "gibt es nicht mehr" in meldungen[0]
    assert [k.toolTip() for k in f.startseite.zuletzt] == [str(p) for p in pfade[3:0:-1]]
    f.startseite.zuletzt[0].click()
    assert f.pfad == pfade[3]
    f._vergiss()
    assert not f.startseite.zuletzt
    titel = next(w for w in f.startseite.findChildren(QLabel) if "Zuletzt" in w.text())
    assert not titel.isVisibleTo(f.startseite)
    f.close()


def test_startseite_passt_sich_dem_platz_an(app, tmp_path):
    s = Startseite()
    s.zeige_zuletzt([tmp_path / f"{nr}.akufora" for nr in range(8)])
    s.resize(1000, 700)
    s.show()
    app.processEvents()
    links, rechts = s.zuletzt[0], s.knoepfe["beispiel"]

    def ort(knopf):
        return knopf.mapTo(s, QPoint(0, 0))

    assert len(s.zuletzt) == 5 and all(k.isVisible() for k in s.zuletzt)
    assert ort(links).x() + links.width() < ort(rechts).x()  # nebeneinander
    s.resize(400, s.minimumHeight())
    app.processEvents()
    s.resize(400, s.minimumHeight())
    app.processEvents()
    assert [k.isVisible() for k in s.zuletzt] == [True] + 4 * [False]
    assert ort(links).y() + links.height() < ort(rechts).y()  # untereinander
    unten = s.knoepfe["projekt"]
    assert ort(unten).y() + unten.height() < s.height()
    s.zeige_zuletzt([])
    assert not s.zuletzt and rechts.isVisible()
    s.close()


def test_verstaendliche_importfehler(f, monkeypatch, tmp_path):
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    name = next(iter(f.projekt.quellen))
    for endung in ("h5", "akufora"):
        pfad = tmp_path / f"kaputt.{endung}"
        pfad.write_bytes(b"nichts")
        f.importiere_box(pfad, name) if endung == "h5" else f.lade(pfad)
        assert "beschädigt" in meldungen[-1] and meldungen[-1].count(str(tmp_path)) == 1
    csv = tmp_path / "box.csv"
    csv.write_text("a;b\n1;2\n", encoding="utf-8")
    f.importiere_box(csv, name)
    assert "„a“ ist unbekannt" in meldungen[-1] and "('" not in meldungen[-1]


def test_fehlertext():
    assert "Kein Zugriff" in fehlertext(PermissionError(errno.EACCES, "Permission denied", "x"))
    assert "kein Platz" in fehlertext(OSError(errno.ENOSPC, "No space left on device"))
    netcdf = OSError(-51, "NetCDF: Unknown file format", "C:\\a\\x.sofa")
    text = fehlertext(netcdf, "C:\\a\\x.sofa")
    assert text.startswith("Die Datei ist beschädigt") and "NetCDF" in text
    assert fehlertext(KeyError("name")) == "Die Angabe „name“ fehlt."
    assert fehlertext(ValueError()) == "ValueError"


def test_dxf_ohne_einheit_fragt_nach(f, monkeypatch, tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    zeichnung = ezdxf.new()
    zeichnung.header["$INSUNITS"] = 0
    e = [(x, y, z) for z in (0, 5000) for x, y in ((0, 0), (10000, 0), (10000, 8000), (0, 8000))]
    seiten = (3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)
    for seite in seiten:
        zeichnung.modelspace().add_3dface([e[i] for i in seite], dxfattribs={"layer": "Wand"})
    pfad = tmp_path / "ohne.dxf"
    zeichnung.saveas(pfad)
    meldungen, antwort = [], 0
    monkeypatch.setattr(f, "_melde", meldungen.append)

    def exec_(dialog):
        dialog.einheit.setCurrentText("Millimeter")
        return antwort

    monkeypatch.setattr(QDialog, "exec", exec_)
    vorher = f.projekt.raum
    f.importiere_modell(pfad)
    assert f.projekt.raum is vorher and not meldungen  # abgebrochen
    antwort = 1
    f.importiere_modell(pfad)
    assert f.projekt.raum.volumen_m3 == pytest.approx(400) and not meldungen
    assert "10,0 × 8,0 × 5,0 m" in f.statusBar().currentMessage()


def test_platz_genau_auf_einem_lautsprecher(f, monkeypatch):
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    p = f.projekt
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    p.punkte_m["Mitte"] = p.quellen["Links"].position_m
    f.rechne()
    assert f.rechnung is None and len(meldungen) == 1
    assert "„Mitte“" in meldungen[0] and "„Links“" in meldungen[0]
    p.quellen["Links"] = replace(
        p.quellen["Links"], position_m=tuple(map(float, p.publikum["Parkett"].punkte_m[3]))
    )
    f.ort.setCurrentText("Parkett")
    f.rechne()
    assert "Ein Platz von „Parkett“" in meldungen[1] and f.rechnung is None
    p.stumm = {"Links"}  # stumme stoeren nicht
    f.rechne()
    assert f.rechnung is not None and len(meldungen) == 2


def test_veraltet_nennt_den_knopf(f):
    p = f.projekt
    for ort in ({}, {"flaeche": "Parkett"}):
        p.berechne(f"R {len(ort)}", verfahren="reflexionen", **ort)
        f.zeige_ergebnis(f"R {len(ort)}")
    p.quellen["Links"] = replace(p.quellen["Links"], verstaerkung_db=-20.0)
    f._zeige_projekt()
    for text in (f.tafel.horizontalHeaderItem(0).text(), f.beschriftung.text()):
        assert "ist veraltet" in text and "„Rechnen“" in text


def test_fehlende_zusatzpakete():
    skp = ImportError(
        "Für SketchUp-Dateien fehlt openskp: pip install akufora[skp]. "
        "Alternativ in SketchUp als OBJ exportieren und lade_obj verwenden."
    )
    text = fehlertext(skp)
    assert "als OBJ oder glTF exportieren" in text and "lade_obj" not in text
    assert text.endswith('pip install "akufora[skp]"')
    text = fehlertext(ImportError('Karten brauchen matplotlib: pip install "akufora[karte]"'))
    assert text == 'Karten brauchen matplotlib.\n\nNachinstallieren: pip install "akufora[karte]"'
    assert fehlertext(ImportError("DLL load failed")) == "DLL load failed"


def test_auswahl_fuellt_die_breite_auch_auf_dem_mac(f):
    """Qt laesst Felder dort sonst so schmal, wie sie beim ersten Anzeigen waren."""
    from PySide6.QtWidgets import QFormLayout

    formulare = f.findChildren(QFormLayout)
    assert formulare
    for form in formulare:
        assert form.fieldGrowthPolicy() == QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
    assert abs(f.ort.width() - f.verfahren.width()) <= 2
    # Neue Dialoge sollen es ebenso halten
    ordner = Path(bearbeiten.__file__).parent
    direkt = [d.name for d in ordner.glob("*.py") if "QFormLayout(" in d.read_text("utf-8")]
    assert not direkt  # sondern felder.Formular
