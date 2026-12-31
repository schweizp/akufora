# SPDX-License-Identifier: GPL-3.0-or-later
"""Raster der Karten im Bereich Rechnen waehlen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Publikumsflaeche, Quelle, Schnittebene  # noqa: E402
from akufora.oberflaeche import bearbeiten  # noqa: E402
from akufora.oberflaeche.fenster import RASTER_M, Fenster  # noqa: E402
from akufora.oberflaeche.rechnung import bytes_je_platz  # noqa: E402
from akufora.texte import zahlentext  # noqa: E402


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = Fenster()
    f._setze_raum(bearbeiten.rechtecksaal(20, 12, 6))
    p = f.projekt
    p.quellen = {"PA": Quelle((1, 6, 4), 100)}
    p.punkte_m = {"A": (6, 4, 1.2)}
    p.publikum = {
        "Vorne": Publikumsflaeche([(4, 2, 0), (10, 2, 0), (10, 10, 0), (4, 10, 0)], raster_m=1.0),
        "Hinten": Publikumsflaeche(
            [(12, 2, 0), (18, 2, 0), (18, 10, 0), (12, 10, 0)], raster_m=2.0
        ),
    }
    p.schnitte = {"Schnitt": Schnittebene(hoehe_m=1.5, raster_m=0.5)}
    f._zeige_projekt()
    f.verlauf, f.geaendert = bearbeiten.Verlauf(), False
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()
    app.processEvents()


def waehle(f, weite):
    nr = f.raster.findData(weite)
    f.raster.setCurrentIndex(nr)
    f.raster.activated.emit(nr)


def weiten(f):
    p = f.projekt
    return [p.publikum[n].raster_m for n in ("Vorne", "Hinten")] + [p.schnitte["Schnitt"].raster_m]


def test_auswahl_zeigt_raster_und_plaetze_der_gewaehlten_orte(f):
    f.ort.setCurrentText("Vorne")
    assert f.raster.currentData() == 1.0 and f.raster.currentText() == "1 m (48 Plätze)"
    assert [f.raster.itemData(i) for i in range(f.raster.count())] == list(RASTER_M)
    texte = [f.raster.itemText(i) for i in range(f.raster.count())]
    # 6 m x 8 m: 12 Plaetze bei 2 m, 4.800 bei 0,1 m
    assert texte[0] == "2 m (rund 12 Plätze)"
    assert texte[-1] == zahlentext("0.1 m (rund 4,800 Plätze)")
    f.ort.setCurrentText("Schnitt")
    assert f.raster.currentText() == "0,5 m (960 Plätze)"
    f.ort.setCurrentText("Hörplätze")
    assert not f._rechenform.isRowVisible(f.raster)
    f.ort.setCurrentText("Alle Publikumsflächen")
    assert f._rechenform.isRowVisible(f.raster)
    assert f.raster.currentData() is None and "verschieden" in f.raster.currentText()
    assert "rund 60" not in f.raster.itemText(1) and "(rund 24 Plätze)" in f.raster.itemText(1)


def test_wahl_gilt_fuer_alle_gewaehlten_orte_und_laesst_sich_zuruecknehmen(f):
    p = f.projekt
    p.berechne("Karte", "direktschall", flaeche="Vorne")
    f.live.setChecked(False)
    f.ort.setCurrentText("Alle Publikumsflächen")
    waehle(f, None)
    assert weiten(f) == [1, 2, 0.5] and not f.verlauf.kann_zurueck and not f.geaendert
    waehle(f, 0.5)
    assert weiten(f) == [0.5, 0.5, 0.5] and f.geaendert
    assert p.ist_aktuell("Karte") and not p.im_jetzigen_raster("Karte")
    assert f.ort.currentText() == "Alle Publikumsflächen"
    assert (
        f.raster.currentText() == "0,5 m (384 Plätze)" and len(p.publikum["Vorne"].punkte_m) == 192
    )
    waehle(f, 0.25)  # weiteres Durchblaettern gehoert zum selben Schritt
    f._zurueck()
    assert weiten(f) == [1, 2, 0.5] and p.im_jetzigen_raster("Karte")
    f.ort.setCurrentText("Schnitt")
    waehle(f, 1.0)
    assert weiten(f) == [1, 2, 1.0]


def test_zwischenwerte_aus_den_eigenschaften_bleiben(f):
    neu = Publikumsflaeche(f.projekt.publikum["Vorne"].ecken_m, raster_m=0.8)
    f._setze_objekt("flaeche", "Vorne", neu, "raster")
    f.ort.setCurrentText("Vorne")
    assert f.raster.currentText() == "wie eingestellt: 0,8 m" and f.raster.count() == 6
    waehle(f, 1.0)
    assert f.raster.count() == 5 and weiten(f)[0] == 1


def test_zu_grobes_raster_wird_genannt_und_aendert_nichts(f, monkeypatch):
    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: meldungen.append(a[2]))
    # Schmaler Winkel: Bei 2 m liegt keine Zellmitte in der Flaeche
    winkel = [(4, 2, 0), (6, 2, 0), (6, 2.2, 0), (4.2, 2.2, 0), (4.2, 4, 0), (4, 4, 0)]
    f.projekt.publikum["Winkel"] = Publikumsflaeche(winkel, raster_m=0.1)
    f._zeige_projekt()
    f.ort.setCurrentText("Alle Publikumsflächen")
    waehle(f, 2.0)
    assert "„Winkel“" in meldungen[0] and "zu grob" in meldungen[0]
    assert weiten(f) == [1, 2, 0.5] and not f.verlauf.kann_zurueck


def test_vor_riesigen_ergebnissen_fragt_das_programm(f, monkeypatch):
    fragen, gestartet = [], []
    antwort = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort)
    monkeypatch.setattr(f, "_starte_naechste", lambda: gestartet.append(1))
    f.ort.setCurrentText("Vorne")
    f.rechne()
    assert not fragen and gestartet == [1]
    f.ort.setCurrentText("Alle Publikumsflächen")
    waehle(f, 0.1)
    je_platz = bytes_je_platz(f.projekt, "energie_zeit_kurve")
    assert je_platz == pytest.approx(1.5 * bearbeiten.sabine_s(f.projekt.raum) * 112_000)
    f.rechne()
    assert zahlentext("9,600 Plätze") in fragen[0] and "GB" in fragen[0] and gestartet == [1]
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    f.rechne()  # reine Pegel sind klein
    assert len(fragen) == 1 and gestartet == [1, 1]
