# SPDX-License-Identifier: GPL-3.0-or-later
"""Delays und Ausrichtung im Fenster vorschlagen lassen und uebernehmen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from akufora import LineArray, Projekt, Publikumsflaeche, Quelle, niere  # noqa: E402
from akufora.oberflaeche import fenster, vorschlagdialog  # noqa: E402
from akufora.oberflaeche.vorschlagdialog import (  # noqa: E402
    ANPASSEN,
    BEZUG,
    HOERPLAETZE,
    LASSEN,
    Ausrichtung,
    Delays,
)

FLAECHE = [(24, -3, 0), (34, -3, 0), (34, 3, 0), (24, 3, 0)]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def projekt():
    return Projekt(
        "x",
        quellen={
            "Haupt": Quelle((0, 0, 1), 100, 30, 20, richtcharakteristik=niere),
            "Delay": Quelle((20, 0, 1), 94, richtcharakteristik=niere),
        },
        punkte_m={"P1": (30, 0, 1)},
        publikum={"Hinten": Publikumsflaeche(FLAECHE, 1.0)},
    )


@pytest.fixture
def f(app, projekt):
    f = fenster.Fenster(projekt)
    yield f
    f.geaendert = False
    f.close()


def text(dialog, zeile, spalte):
    return dialog.tafel.item(zeile, spalte).text()


def test_delays(app, projekt):
    d = Delays(projekt)
    assert [w.currentText() for w in d.aufgaben] == [BEZUG, ANPASSEN]
    d.plaetze.setCurrentText(HOERPLAETZE)  # genau hinter der Stuetze, 20 m Unterschied
    d.nach.setValue(0)
    laufzeit = 20 / projekt.luft.schallgeschwindigkeit_m_s
    assert d.neue["Delay"].verzoegerung_s == pytest.approx(laufzeit, abs=5e-5)
    assert text(d, 1, 3) == "58,3 ms" and text(d, 1, 4).endswith("an 1 Platz")
    d.nach.setValue(10)
    assert d.neue["Delay"].verzoegerung_s == pytest.approx(laufzeit + 0.01, abs=5e-5)
    d.aufgaben[1].setCurrentText(LASSEN)
    assert not d.neue and not d.ok.isEnabled() and "Delay anpassen" in d.stand.text()
    assert not text(d, 1, 3)
    d.aufgaben[0].setCurrentText(ANPASSEN)
    assert "Bezug" in d.stand.text()


def test_line_array_bekommt_ein_delay_fuer_alle(app, projekt):
    element = Quelle((0, 0, 0), 94, verzoegerung_s=0.004)
    projekt.gruppen["Array"] = LineArray(element, (20, 0, 1.2), 0.2, (0, 0), verzoegerung_s=0.002)
    d = Delays(projekt)
    # Das Array ist schon verzoegert, die beiden anderen gelten deshalb als Bezug
    assert [w.currentText() for w in d.aufgaben] == [BEZUG, BEZUG, ANPASSEN]
    d.aufgaben[1].setCurrentText(LASSEN)
    d.plaetze.setCurrentText(HOERPLAETZE)
    d.nach.setValue(0)
    neu = 20 / projekt.luft.schallgeschwindigkeit_m_s - 0.004
    assert d.neue["Array"].verzoegerung_s == pytest.approx(neu, abs=1e-4)


def test_ausrichtung(app, projekt):
    d = Ausrichtung(projekt)
    d.tafel.item(1, 0).setCheckState(Qt.CheckState.Unchecked)
    assert set(d.neue) == {"Haupt"} and "Mit dem Vorschlag" in d.stand.text()
    assert abs(d.neue["Haupt"].azimut_grad) <= 10
    assert text(d, 0, 1) == "30,0°" and text(d, 1, 2) == ""
    d.tafel.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert not d.neue and not d.ok.isEnabled() and "anhaken" in d.stand.text()


def test_uebernehmen_ist_ein_schritt(f, monkeypatch):
    monkeypatch.setattr(vorschlagdialog.Ausrichtung, "exec", lambda self: True)
    vorher = dict(f.projekt.quellen)
    f.ausrichten.trigger()
    assert f.projekt.quellen["Haupt"] != vorher["Haupt"]
    f._zurueck()
    assert f.projekt.quellen == vorher
    monkeypatch.setattr(vorschlagdialog.Delays, "exec", lambda self: True)
    f.delays.trigger()
    assert f.projekt.quellen["Delay"].verzoegerung_s > 0.05


def test_menue_nur_wenn_es_etwas_vorzuschlagen_gibt(f):
    assert f.delays.isEnabled() and f.ausrichten.isEnabled()
    f.projekt.stumm = {"Delay"}
    f._zeige_projekt()
    assert not f.delays.isEnabled() and f.ausrichten.isEnabled()
    f.setze_projekt(Projekt("leer"))
    assert not f.delays.isEnabled() and not f.ausrichten.isEnabled()
