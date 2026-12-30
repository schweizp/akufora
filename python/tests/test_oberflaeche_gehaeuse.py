# SPDX-License-Identifier: GPL-3.0-or-later
"""Gehaeuse im Fenster: Dialog, Datenbank, Eigenschaften und 3D-Bild."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox  # noqa: E402
from test_gehaeuse import MASSE, beispielmodell, box, schreibe_obj  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkActor  # noqa: E402

from akufora import Benutzerdatenbank, Material, Projekt, quader  # noqa: E402
from akufora.gehaeuse import Gehaeuse, gehaeusekennung  # noqa: E402
from akufora.oberflaeche import datenbankdialog, fenster  # noqa: E402
from akufora.oberflaeche.gehaeusedialog import Gehaeusedialog, masstext  # noqa: E402
from akufora.oberflaeche.szene import BOX, GEWAEHLT, Szene, _rgb  # noqa: E402


@pytest.fixture(autouse=True)
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def haupt():
    b = box()
    p = Projekt("Saal", quader(40, 20, 8, Material("Wand", 0.2)), {
        "L": b.quelle((1, 5, 4)), "R": b.quelle((1, 15, 4)),
    })  # fmt: skip
    p.varianten.append(p.variante("Zwei"))
    f = fenster.Fenster(p)
    yield f
    f.geaendert = False
    f.close()


def ok(dialog):
    return dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok)


def test_masse_eingeben():
    d = Gehaeusedialog(["Box 1"])
    assert ok(d).isEnabled() and d.gehaeuse is None  # nichts angegeben ist erlaubt
    d.breite.setValue(300)
    assert not ok(d).isEnabled()
    d.hoehe.setValue(600)
    d.tiefe.setValue(400)
    d.hinten.setValue(100)
    d.ueber.setValue(50)
    assert ok(d).isEnabled()
    assert d.gehaeuse.masse_m == pytest.approx(MASSE)
    assert d.gehaeuse.bezug_m == pytest.approx((-0.1, 0, 0.05))
    assert masstext(d.gehaeuse) == "300 × 600 × 400 mm"


def test_modell_laden(tmp_path):
    datei = tmp_path / "box.obj"
    schreibe_obj(datei)
    d = Gehaeusedialog(["Box 1"], Gehaeuse(MASSE, (-0.1, 0, 0)))
    assert d.lade(datei)
    assert d.einheit.currentData() == 0.001
    assert (d.breite.value(), d.hoehe.value(), d.tiefe.value()) == (300, 600, 400)
    assert not d.breite.isEnabled() and not d.hinweis.text()
    d.vorne.setCurrentIndex(d.vorne.findData("+x"))  # passt nicht mehr zum Datenblatt
    assert "300 × 600 × 400" in d.hinweis.text() and ok(d).isEnabled()
    d.vorne.setCurrentIndex(d.vorne.findData("+y"))  # dieselbe Achse wie oben
    assert d.hinweis.text() and not ok(d).isEnabled()
    d.vorne.setCurrentIndex(d.vorne.findData("+z"))
    d.einheit.setCurrentIndex(d.einheit.findData(1.0))
    assert "600 m" in d.hinweis.text() and not ok(d).isEnabled()
    d.einheit.setCurrentIndex(d.einheit.findData(0.001))
    g = d.gehaeuse
    assert g.herkunft == "box.obj" and len(g.modell.dreiecke) == 12
    assert g.bezug_m == pytest.approx((-0.1, 0, 0))
    d.entfernen.click()
    assert d.gehaeuse.modell is None and d.gehaeuse.masse_m == pytest.approx(MASSE)


def test_unlesbares_modell(tmp_path, monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: texte.append(a[2]))
    (tmp_path / "x.glb").write_bytes(b"kaputt")
    d = Gehaeusedialog(["Box 1"], Gehaeuse(MASSE))
    assert not d.lade(tmp_path / "x.glb")
    assert "x.glb" in texte[0] and d.gehaeuse.masse_m == pytest.approx(MASSE)


def test_aus_den_eigenschaften(haupt, monkeypatch):
    """Gilt fuer alle Boxen des Typs, alle Varianten und neue Projekte."""
    neu = Gehaeuse(MASSE, modell=beispielmodell(), herkunft="box.glb")
    monkeypatch.setattr(fenster, "frage_gehaeuse", lambda *_: (True, neu))
    haupt.waehle("quelle", "L")
    assert "unbekannt" in haupt.eigenschaften.felder["masse"].text()
    haupt.eigenschaften.felder["gehaeuse"].click()
    haupt.eigenschaften.erledige()
    assert haupt.eigenschaften.felder["masse"].text() == "300 × 600 × 400 mm, mit 3D-Modell"
    assert haupt.geaendert
    b = haupt.projekt.quellen["R"].lautsprecher
    assert haupt.projekt.varianten[0].gehaeuse_von(b) is neu
    zweites = Projekt("Neu", None, {"X": box().quelle((0, 0, 0))})
    haupt.geaendert = False
    haupt.setze_projekt(zweites)
    assert zweites.gehaeuse_von(b).masse_m == MASSE and not haupt.geaendert
    monkeypatch.setattr(fenster, "frage_gehaeuse", lambda *_: (True, None))
    haupt._aendere_gehaeuse("quelle", "X")
    assert zweites.gehaeuse_von(b) is None
    assert Benutzerdatenbank().gehaeuse(gehaeusekennung(b)) is None


def test_aus_der_datenbank(haupt, monkeypatch):
    db = Benutzerdatenbank()
    db.nimm_lautsprecher(box(), "eins")
    db.nimm_lautsprecher(box("Box 1 90 Grad"), "zwei")
    f = datenbankdialog.Datenbankfenster(haupt, mit_bild=False)
    assert not f.gehaeuseknopf.isEnabled()
    f.boxen.baum.expandAll()
    f.boxen.baum.selectAll()
    monkeypatch.setattr(datenbankdialog, "frage_gehaeuse", lambda *_: (True, Gehaeuse(MASSE)))
    f.gehaeuseknopf.click()
    assert db.gehaeusekennungen() == {"muster-box-1", "muster-box-1-90-grad"}
    f.boxen.waehle("eins")
    assert "300 × 600 × 400 mm" in f.angaben.text()
    haupt.uebernimm_gehaeuse(f.gehaeuse)
    assert set(haupt.projekt.gehaeuse) == {"muster-box-1"}
    f.close()


@pytest.mark.parametrize("modell", [None, beispielmodell()])
def test_szene_zeichnet_in_echter_groesse(haupt, modell):
    """Auch im 40-m-Saal ist die Box 0,6 m hoch; vorne liegt 0,1 m vor dem Ort."""
    p = haupt.projekt
    p.setze_gehaeuse(p.quellen["L"].lautsprecher, Gehaeuse(MASSE, (-0.1, 0, 0), modell))
    del p.quellen["R"]
    p.quellen["L"] = box().quelle((1, 5, 4), azimut_grad=90)
    szene = Szene()

    def koerper():
        """Grenzen der Koerper am Lautsprecher ohne den Pfeil, der schmaler ist."""
        szene.zeige(p)
        alle = [np.reshape(k.GetBounds(), (3, 2)) for k in szene._teile["projekt"]
                if isinstance(k, vtkActor)]  # fmt: skip
        grenzen = [
            g
            for g in alle
            if np.ptp(g, axis=1)[2] > 0.2 and np.linalg.norm(g.mean(axis=1) - (1, 5, 4)) < 1
        ]
        return np.min(grenzen, axis=0)[:, 0], np.max(grenzen, axis=0)[:, 1]

    unten, oben = koerper()
    assert oben - unten == pytest.approx((0.3, 0.4, 0.6), abs=0.003)
    assert oben[1] == pytest.approx(5.1, abs=0.003)
    farben = {tuple(np.round(k.GetProperty().GetColor(), 3)) for k in szene._teile["projekt"]
              if isinstance(k, vtkActor)}  # fmt: skip
    if modell is None:
        assert tuple(np.round(_rgb(BOX), 3)) in farben
    szene.auswahl = ("quelle", "L")
    szene.zeige(p)
    farben = {tuple(np.round(k.GetProperty().GetColor(), 3)) for k in szene._teile["projekt"]
              if isinstance(k, vtkActor)}  # fmt: skip
    assert tuple(np.round(_rgb(GEWAEHLT), 3)) in farben
