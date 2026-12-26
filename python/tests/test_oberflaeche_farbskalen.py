# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigene Farbskalen in der Oberflaeche anlegen, aendern und loeschen."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox  # noqa: E402

from raumakustik import (  # noqa: E402
    Benutzerdatenbank,
    Darstellung,
    Farbskala,
    Projekt,
    Publikumsflaeche,
    Quelle,
    lade_projekt,
)
from raumakustik.oberflaeche import fenster  # noqa: E402
from raumakustik.oberflaeche.farbdialog import Farbdialog  # noqa: E402
from raumakustik.oberflaeche.karte import karte  # noqa: E402
from raumakustik.oberflaeche.skalendialog import (  # noqa: E402
    BEREICH,
    STUFEN,
    WERTE,
    Skalendialog,
    einzelfarben,
)

ROT, GELB, GRUEN = "#dc3c3d", "#fbb315", "#0aac23"


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(tmp_path / "nutzer"))
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app, monkeypatch):
    a = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    a.publikum["Parkett"] = Publikumsflaeche([(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)])
    a.varianten.append(a.variante("B"))
    for p in (a, *a.varianten):
        p.berechne("K", "direktschall", "Parkett")
    f = fenster.Fenster(a)
    f.meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: f.meldungen.append(text))
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def bediene(monkeypatch, klasse, aufgabe):
    def exec_(dialog):
        aufgabe(dialog)
        dialog.setResult(0)
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(klasse, "exec", exec_)


def waehle(feld, wert):
    assert feld.findData(wert) >= 0
    feld.setCurrentIndex(feld.findData(wert))


def dialog(vorlage, bereich=(80.0, 95.0), vergeben=()):
    return Skalendialog("X", vorlage, vergeben, lambda: bereich, "dB")


@pytest.mark.parametrize(
    "skala",
    [
        Farbskala("X", [ROT, GELB, GRUEN]),
        Farbskala("X", [ROT, GELB, GRUEN], [-3.25, 0, 1234.5678]),
        Farbskala("X", [ROT, GELB, GRUEN], [0, 0.45, 0.6, 1], stufig=True),
        Farbskala("X", [ROT], [0, 1], stufig=True),
    ],
)
def test_vorhandene_skala_bleibt_unveraendert(app, skala):
    assert dialog(skala).skala() == skala


def test_art_wechseln_und_werte_verteilen(app):
    d = dialog(Farbskala("Y", [ROT, GELB, GRUEN]))
    assert d.skala().werte is None and not d.wertfelder and not d.verteilen.isEnabled()
    waehle(d.art, STUFEN)
    assert d.skala() == Farbskala("X", [ROT, GELB, GRUEN], [80, 85, 90, 95], stufig=True)
    waehle(d.art, WERTE)
    d.verteilen.click()
    assert d.skala() == Farbskala("X", [ROT, GELB, GRUEN], [80, 87.5, 95])
    d._kehre_um()
    assert d.skala() == Farbskala("X", [GRUEN, GELB, ROT], [80, 87.5, 95])
    waehle(d.art, BEREICH)
    assert d.skala() == Farbskala("X", [GRUEN, GELB, ROT])


def test_farben_einfuegen_und_entfernen(app):
    d = dialog(Farbskala("X", ["#000000", "#204060"], [0, 10, 30], stufig=True))
    d._fuege_ein(0)
    assert d.skala() == Farbskala("X", ["#000000", "#102030", "#204060"], [0, 5, 10, 30], True)
    d._fuege_ein(2)  # ueber der obersten: teilt deren Stufe
    assert d.skala().werte == (0, 5, 10, 20, 30) and d.skala().farben[-2:] == ("#204060",) * 2
    d._entferne(1)
    assert d.skala().werte == (0, 10, 20, 30) and len(d.skala().farben) == 3
    d.farbknoepfe[0].geaendert.emit(ROT)
    d.wertfelder[3].setText("40,5")
    assert d.skala().farben[0] == ROT and d.skala().werte[-1] == 40.5


def test_ungueltige_angaben(app):
    d = dialog(Farbskala("X", [ROT, GELB], [0, 1]), vergeben=["Bühne"])
    ok = d.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
    assert ok.isEnabled() and not d.hinweis.text()
    for name, text in (("", "Namen"), ("bühne", "gibt es schon"), ("Turbo", "gibt es schon")):
        d.name.setText(name)
        assert text in d.hinweis.text() and not ok.isEnabled()
    d.name.setText("X")
    d.wertfelder[1].setText("0")
    assert "größer werden" in d.hinweis.text() and not ok.isEnabled()
    d.wertfelder[1].setText("viel")
    assert "keine Zahl" in d.hinweis.text()
    d._fuege_ein(0)  # Mitte unbekannt: leeres Feld statt Absturz
    assert d.wertfelder[1].text() == "" and not ok.isEnabled()


def test_vordefinierte_als_vorlage(app):
    assert len(einzelfarben("turbo")) == 7 and einzelfarben("blau")[0] == "#cce3fd"
    d = dialog("viridis")
    assert (d.skala().farben[0], d.skala().farben[-1]) == ("#440154", "#fde725")


def test_neue_skala_mit_festen_werten(f, monkeypatch, tmp_path):
    a, b = f.staende()
    werte = a.kartenwerte("K")
    grenze = round(float(np.median(werte)), 2)

    def baue(d):
        assert d.name.text() == "Eigene Skala"
        d.name.setText("Ampel")
        waehle(d.art, STUFEN)
        while len(d.farbknoepfe) > 2:
            d._entferne(0)
        d._faerbe(0, ROT)
        d._faerbe(1, GRUEN)
        for feld, wert in zip((0, 1, 2), (0, grenze, 200), strict=True):
            d.wertfelder[feld].setText(str(wert))

    def lege_an(d):
        assert not d.aendern.isEnabled() and not d.loeschen.isEnabled()  # vordefiniert
        d._bearbeite(neu=True)
        assert d.skala.currentData() == "Ampel" and d.aendern.isEnabled()

    bediene(monkeypatch, Skalendialog, baue)
    bediene(monkeypatch, Farbdialog, lege_an)
    f._stelle_farben_ein()
    skala = Farbskala("Ampel", [ROT, GRUEN], [0, grenze, 200], stufig=True)
    assert Benutzerdatenbank().farbskalen() == {"Ampel": skala}
    for p in (a, b):
        assert p.farbskalen["Ampel"] == skala and p.farbskala == "turbo"
        assert p.darstellung == {"pegel": Darstellung(farbskala="Ampel")}
    k = karte(a, "K", "pegel", None)
    gruen = np.isclose(k.farben, [0x0A / 255, 0xAC / 255, 0x23 / 255], atol=1e-3).all(axis=1)
    np.testing.assert_array_equal(gruen, werte >= grenze)
    # Die Projektdatei bringt die Skala mit
    assert f.speichere(tmp_path / "p.raumakustik")
    assert lade_projekt(tmp_path / "p.raumakustik").farbskalen["Ampel"] == skala
    assert not f.meldungen


def test_aendern_wirkt_in_allen_varianten(f, monkeypatch):
    skala = Farbskala("Haus", [ROT, GRUEN])
    Benutzerdatenbank().speichere_farbskala(skala)
    Benutzerdatenbank().standardfarbskala = "Haus"
    bediene(monkeypatch, Farbdialog, lambda d: waehle(d.skala, "Haus"))
    f._stelle_farben_ein()
    assert [p.farbskala for p in f.staende()] == ["Haus", "Haus"]

    bediene(monkeypatch, Skalendialog, lambda d: d._kehre_um())
    bediene(monkeypatch, Farbdialog, lambda d: d._bearbeite(neu=False))
    f._stelle_farben_ein()
    neu = Farbskala("Haus", [GRUEN, ROT])
    assert Benutzerdatenbank().farbskalen() == {"Haus": neu}
    assert all(p.farbskalen["Haus"] == neu and p.farbskala == "Haus" for p in f.staende())

    # Mit festen Werten taugt sie nicht mehr fuer alle Groessen und nicht als Standard
    bediene(monkeypatch, Skalendialog, lambda d: waehle(d.art, WERTE))
    f._stelle_farben_ein()
    assert Benutzerdatenbank().standardfarbskala == "turbo"
    for p in f.staende():
        assert p.farbskala == "turbo" and p.darstellung["pegel"].farbskala == "Haus"


def test_loeschen(f, monkeypatch):
    skala = Farbskala("Haus", [ROT, GRUEN], [80, 100])
    Benutzerdatenbank().speichere_farbskala(skala)
    b = f.staende()[1]
    b.farbskalen["Haus"] = skala
    b.darstellung["c80"] = Darstellung(farbskala="Haus")

    def loesche(d):
        waehle(d.skala, "Haus")
        d._loesche()

    bediene(monkeypatch, Farbdialog, loesche)
    f._stelle_farben_ein()
    assert "C80" in f.meldungen[0] and "Haus" in Benutzerdatenbank().farbskalen()

    del b.darstellung["c80"]
    f._stelle_farben_ein()
    assert not Benutzerdatenbank().farbskalen()
    for p in f.staende():
        assert "Haus" not in p.farbskalen and p.farbskala == "turbo" and not p.darstellung


def test_abbrechen_aendert_nichts(f, monkeypatch):
    def lege_an(d):
        d._bearbeite(neu=True)
        assert d.skala.currentData() == "Eigene Skala"
        return 0

    bediene(monkeypatch, Skalendialog, lambda d: None)
    monkeypatch.setattr(Farbdialog, "exec", lege_an)
    f._stelle_farben_ein()
    assert not Benutzerdatenbank().farbskalen() and "Eigene Skala" not in f.projekt.farbskalen


def test_skala_nur_im_projekt_als_standard(f, monkeypatch):
    """Aus einer fremden Projektdatei: Sie muss erst in die Benutzerdatenbank."""
    skala = Farbskala("Fremd", [ROT, GRUEN])
    f.projekt.farbskalen["Fremd"] = skala

    def nimm(d):
        waehle(d.skala, "Fremd")
        d.standard.setChecked(True)

    bediene(monkeypatch, Farbdialog, nimm)
    f._stelle_farben_ein()
    assert Benutzerdatenbank().standardfarbskala == "Fremd" and not f.meldungen
