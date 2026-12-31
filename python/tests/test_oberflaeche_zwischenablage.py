# SPDX-License-Identifier: GPL-3.0-or-later
"""Kopieren, Ausschneiden, Einfuegen, Verdoppeln und die Befehle per Rechtsklick im Baum."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle, Schnittebene  # noqa: E402
from akufora.oberflaeche import bearbeiten  # noqa: E402
from akufora.oberflaeche.felder import Tafel  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster()
    f._setze_raum(bearbeiten.rechtecksaal(12, 8, 5))
    p = f.projekt
    p.quellen = {"Links & Rechts": Quelle((1, 4, 3), 100)}
    p.punkte_m = {"Platz 1": (6.0, 4.0, 1.2)}
    p.publikum = {"Parkett": Publikumsflaeche([(4, 1, 0), (9, 1, 0), (9, 5, 0), (4, 5, 0)], 2.0)}
    p.schnitte = {
        "Ohr": Schnittebene(hoehe_m=1.2),
        "Laengs": Schnittebene(von_m=(0, 4), bis_m=(12, 4)),
    }
    f._zeige_projekt()
    yield f
    f.geaendert = False
    f.close()


def eintrag(f, titel, anfang=None):
    zweige = (f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount()))
    zweig = next(z for z in zweige if z.text(0) == titel)
    if anfang is None:
        return zweig
    kinder = (zweig.child(i) for i in range(zweig.childCount()))
    # Lautsprecher und Plaetze tragen ihre Nummer vor dem Namen
    return next(e for e in kinder if e.text(0).split(" · ")[-1].startswith(anfang))


def befehle(f, titel, anfang=None):
    """Text -> Aktion, wie nach einem Rechtsklick; der waehlt den Eintrag zuerst."""
    e = eintrag(f, titel, anfang)
    if anfang is not None:
        f.baum.setCurrentItem(e)
    return {
        a.text().replace("&&", "+").replace("&", ""): a
        for gruppe in f._baummenue(eintrag(f, titel, anfang))
        for a in gruppe
    }


OBJEKTE = [
    ("Lautsprecher", "Links & Rechts", "quelle"), ("Hörplätze", "Platz 1", "platz"),
    ("Publikumsflächen", "Parkett", "flaeche"), ("Schnittebenen", "Ohr", "schnitt"),
    ("Schnittebenen", "Laengs", "schnitt"),
]  # fmt: skip


@pytest.mark.parametrize(("titel", "name", "art"), OBJEKTE)
def test_rechtsklick_bearbeitet_jedes_objekt(f, titel, name, art):
    b = befehle(f, titel, name)
    assert {"Ausschneiden", "Kopieren", "Verdoppeln", "Umbenennen", "Löschen"} <= set(b)
    assert not b["Einfügen"].isEnabled()  # noch nichts kopiert
    vorher = f._namen(art)[name]
    b["Kopieren"].trigger()
    f.einfuegen_kopie.trigger()
    b["Verdoppeln"].trigger()
    assert name in f._namen(art) and f.auswahl[1] != name
    alle = [str(vars(o)) if hasattr(o, "__dict__") else str(o) for o in f._namen(art).values()]
    assert len(alle) == len(set(alle))  # jedes liegt woanders
    f._zurueck()
    f._zurueck()
    assert f._namen(art)[name] is vorher


@pytest.mark.parametrize(("titel", "name", "art"), OBJEKTE)
def test_ausgeschnittenes_kommt_an_den_alten_ort(f, titel, name, art):
    vorher = f._namen(art)[name]
    befehle(f, titel, name)["Ausschneiden"].trigger()
    assert name not in f._namen(art)
    einfuegen = [a for t, a in befehle(f, titel).items() if t.startswith("Einfügen (")]
    einfuegen[0].trigger()  # auch auf der Ueberschrift
    assert f._namen(art)[name] is vorher and f.auswahl == (art, name)


def test_kopie_gilt_auch_in_einem_anderen_projekt(f):
    f.waehle("quelle", "Links & Rechts")
    f.kopieren.trigger()
    assert f.einfuegen_kopie.text() == "E&infügen (Links && Rechts)"
    assert not any("Einf" in t for t in befehle(f, "Hörplätze"))  # passt dort nicht hin
    f.geaendert = False
    f.setze_projekt(Projekt("Neu"))
    f.einfuegen_kopie.trigger()
    assert tuple(f.projekt.quellen["Links & Rechts"].position_m) == (1, 4, 3)


def test_daneben_haelt_abstand():
    p = Projekt("x", punkte_m={"A": (0.0, 0.0, 1.0), "B": (0.0, 1.0, 1.0)})
    assert bearbeiten.daneben(p, "platz", (0.0, 0.0, 1.0)) == (0.0, 2.0, 1.0)
    assert bearbeiten.daneben(p, "platz", (5.0, 0.0, 1.0)) == (5.0, 0.0, 1.0)
    p.raum = bearbeiten.rechtecksaal(12, 8, 5)
    p.schnitte = {"oben": Schnittebene(hoehe_m=4.8)}
    assert bearbeiten.daneben(p, "schnitt", p.schnitte["oben"]).hoehe_m == pytest.approx(4.3)
    laengs = Schnittebene(von_m=(0, 7.5), bis_m=(12, 7.5))
    p.schnitte = {"laengs": laengs}
    neu = bearbeiten.daneben(p, "schnitt", laengs)
    assert np.allclose([neu.von_m, neu.bis_m], [(0, 6.5), (12, 6.5)])


def test_befehle_sind_nur_an_wo_sie_etwas_tun(f):
    f._ergebnis = None
    f.waehle()
    objekt = (f.ausschneiden, f.kopieren, f.verdoppeln, f.umbenennen, f.loeschen)
    assert not any(a.isEnabled() for a in objekt)
    f.waehle("schicht", next(iter(bearbeiten.schichten(f.projekt.raum))))
    assert [a.isEnabled() for a in objekt] == [False, False, False, True, False]
    f.waehle("platz", "Platz 1")
    assert all(a.isEnabled() for a in objekt)


def test_rechtsklick_und_doppelklick_auf_die_luft(f, monkeypatch):
    offen = []
    monkeypatch.setattr("akufora.oberflaeche.fenster.Luftangaben.exec", lambda _: offen.append(1))
    b = befehle(f, "Raum", "Luft:")
    assert list(b) == ["Temperatur und Feuchte …"]
    b["Temperatur und Feuchte …"].trigger()
    f.baum.itemDoubleClicked.emit(eintrag(f, "Raum", "Luft:"), 0)
    f.baum.itemDoubleClicked.emit(eintrag(f, "Hörplätze", "Platz"), 0)
    assert len(offen) == 2
    assert "Saal bauen" in befehle(f, "Raum", "6 Fl")


def test_rechtsklick_auf_ein_material(f):
    name = next(iter(bearbeiten.schichten(f.projekt.raum)))
    b = befehle(f, "Materialien", name)
    assert "Löschen" not in b and "Kopieren" not in b and "Material zuweisen …" in b
    b["Im Bild ausblenden"].trigger()
    assert f.sichtbarkeit[name] == 0
    befehle(f, "Materialien", name)["Im Bild einblenden"].trigger()
    assert f.sichtbarkeit[name] == 1


def test_rechtsklick_auf_ein_ergebnis_loescht_es(f, monkeypatch):
    f.projekt.berechne("Direkt", "direktschall")
    f._zeige_projekt()
    ja = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *_: ja)
    befehle(f, "Ergebnisse", "Direkt")["Löschen"].trigger()
    assert not f.projekt.ergebnisse


def test_umbenennen_geht_in_das_namensfeld(app, f):
    f.show()
    f.activateWindow()
    f.waehle("platz", "Platz 1")
    f.umbenennen.trigger()
    app.processEvents()
    feld = f.eigenschaften.felder["name"]
    assert feld.selectedText() == "Platz 1" and QApplication.focusWidget() is feld
    # Im Textfeld gelten Kopieren und Einfuegen dem Text, auch aus dem Menue
    f.kopieren.trigger()
    assert f._kopie is None and QApplication.clipboard().text() == "Platz 1"


def test_tasten_bleiben_in_der_tabelle(app, f):
    f.show()
    f.activateWindow()
    f.waehle("platz", "Platz 1")
    tafel = Tafel(1, 1, f)
    tafel.show()
    tafel.setFocus()
    app.processEvents()
    QTest.keyClick(tafel, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    assert "Platz 1" in f.projekt.punkte_m and f._kopie is None
    f.baum.setFocus()
    QTest.keyClick(f.baum, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    assert not f.projekt.punkte_m and f._kopie[1] == "Platz 1"
