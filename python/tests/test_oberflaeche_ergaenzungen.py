# SPDX-License-Identifier: GPL-3.0-or-later
"""Kopie zum Weitergeben, Solo, Luft, Eyring, Terzbereiche, Ankunftszeit und Reflexionswege."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle, lade_projekt  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.gruppe import LineArray  # noqa: E402
from akufora.luft import Luft  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten  # noqa: E402
from akufora.oberflaeche.bilder import Bilder  # noqa: E402
from akufora.oberflaeche.dialoge import Luftangaben  # noqa: E402
from akufora.oberflaeche.felder import Terzwahl  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402

BODEN = Publikumsflaeche([(4, 1, 0), (16, 1, 0), (16, 11, 0), (4, 11, 0)], raster_m=2.0)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster()
    p = Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2)))
    p.quellen = {"L": Quelle((1, 3, 3)), "R": Quelle((1, 9, 3), verzoegerung_s=0.01)}
    p.punkte_m["Mitte"] = (10, 6, 1.2)
    p.publikum["Parkett"] = BODEN
    f.setze_projekt(p)
    yield f
    f.geaendert = False
    f.close()


def baumtexte(f):
    zweige = [f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount())]
    return [z.child(i).text(0) for z in zweige for i in range(z.childCount())]


# Weitergeben


@pytest.fixture
def mit_daten(f, monkeypatch):
    zeilen = ["Lautsprecher X12 (Hersteller: Acme, Lizenz: unbekannt)"]
    monkeypatch.setattr(Projekt, "importierte_daten", lambda _: zeilen)
    return f


def antworte(monkeypatch, knopf):
    texte = []

    def exec_(frage):
        texte.append(frage.text())
        assert frage.defaultButton().text() == "Abbrechen"
        next(k for k in frage.buttons() if k.text().startswith(knopf)).click()

    monkeypatch.setattr(QMessageBox, "exec", exec_)
    return texte


def test_kopie_nennt_herstellerdaten(mit_daten, monkeypatch, tmp_path):
    f, ziel = mit_daten, tmp_path / "kopie.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    f.geaendert = True
    texte = antworte(monkeypatch, "Abbrechen")
    f._gib_weiter()
    assert "X12 (Hersteller: Acme" in texte[0] and not ziel.exists()
    antworte(monkeypatch, "Kopie speichern")
    f._gib_weiter()
    assert lade_projekt(ziel).name == "Saal"
    assert f.geaendert and f.pfad is None  # die Kopie ist nicht das offene Projekt


def test_kopie_ohne_importierte_daten_fragt_nicht(f, monkeypatch, tmp_path):
    ziel = tmp_path / "kopie"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    monkeypatch.setattr(QMessageBox, "exec", lambda _: pytest.fail("unnötige Frage"))
    f._gib_weiter()
    assert (tmp_path / "kopie.akufora").exists()


def test_speichern_weist_auf_importierte_daten_hin(mit_daten, monkeypatch, tmp_path):
    mit_daten.speichere(tmp_path / "a.akufora")
    assert "Enthält importierte Daten" in mit_daten.statusBar().currentMessage()
    monkeypatch.setattr(Projekt, "importierte_daten", lambda _: [])
    mit_daten.speichere(tmp_path / "a.akufora")
    assert "importierte" not in mit_daten.statusBar().currentMessage()


# Solo


def test_solo_und_alle_an(f):
    f.projekt.gruppen["PA"] = LineArray(Quelle((0, 0, 0)), (2, 6, 4), 0.3, (2.0,))
    f._zeige_projekt()
    assert not f.solo.isEnabled() and not f.alle_an.isEnabled()
    f.waehle("platz", "Mitte")
    assert not f.solo.isEnabled()
    f.waehle("quelle", "R")
    f.solo.trigger()
    assert set(f.projekt.aktive_quellen()) == {"R"} and f.geaendert
    f.waehle("gruppe", "PA")
    f.solo.trigger()
    assert set(f.projekt.aktive_quellen()) == {"PA 1", "PA 2"}
    f._zurueck()
    assert set(f.projekt.aktive_quellen()) == {"R"}
    f.alle_an.trigger()
    assert not f.projekt.stumm and not f.alle_an.isEnabled()


# Luft und Nachhall


def test_luft_veraltet_ergebnisse_und_geht_zurueck(f):
    f.projekt.berechne("Pegel", "direktschall")
    f.lege_variante_an("Winter")
    grund, winter = f.staende()
    f.setze_luft(Luft(5, 30))
    assert winter.luft == Luft(5, 30) and grund.luft == Luft() and grund.ist_aktuell("Pegel")
    assert "Luft: 5,0 °C, 30 % Feuchte" in baumtexte(f)
    f.setze_luft(Luft(25, 60), alle_varianten=True)
    assert winter.luft == grund.luft == Luft(25, 60) and not grund.ist_aktuell("Pegel")
    f._zurueck()
    assert winter.luft == Luft(5, 30) and grund.luft == Luft(25, 60)
    f.waehle_variante(grund)
    f._zurueck()
    assert grund.luft == Luft() and grund.ist_aktuell("Pegel")


def test_luftdialog(app):
    genau = Luft(20.04, 50.3, 101.325)
    dialog = Luftangaben(genau)
    assert dialog.luft() == genau  # Runden im Feld aendert nichts
    dialog.temperatur.setValue(12.5)
    dialog.druck.setValue(950)
    assert dialog.luft() == Luft(12.5, 50.3, 95.0)
    assert dialog.alle.isHidden()


def test_eyring(f):
    # V = 1440 m^3, S = 864 m^2, alpha = 0,2
    assert bearbeiten.sabine_s(f.projekt.raum) == pytest.approx(0.161 * 1440 / (864 * 0.2))
    soll = 0.161 * 1440 / (-864 * np.log(0.8))
    assert bearbeiten.eyring_s(f.projekt.raum) == pytest.approx(soll)
    assert "Nachhall nach Eyring: 1,2 s" in baumtexte(f)
    assert bearbeiten.eyring_s(quader(5, 4, 3, Material("offen", 1.0))) is None
    assert bearbeiten.eyring_s(quader(5, 4, 3, Material("hart", 0.0))) is None


# Terzbereiche


def test_terzwahl(app):
    t = Terzwahl()
    assert t.band_hz() is None and not t.bis.isEnabled()
    t.setCurrentIndex(t.findData(63.0))
    assert t.band_hz() == 63 and t.bis.isEnabled()
    t.bis.setCurrentIndex(t.bis.findData(125.0))
    assert t.band_hz() == (63, 125)
    t.setCurrentIndex(t.findData(100.0))
    assert t.band_hz() == (100, 125)
    t.setCurrentIndex(t.findData(200.0))  # ueber der bisherigen Obergrenze
    assert t.band_hz() == 200
    t.setEnabled(False)
    assert not t.bis.isEnabled()
    t.setEnabled(True)
    assert t.bis.isEnabled()


def test_karte_eines_bereichs(f):
    f.projekt.berechne("K", "direktschall", flaeche="Parkett")
    f._zeige_projekt()
    f.zeige_ergebnis("K")
    f.band.setCurrentIndex(f.band.findData(63.0))
    f.band.bis.setCurrentIndex(f.band.bis.findData(125.0))
    f._kartentakt.timeout.emit()
    pegel = f.projekt.ergebnisse["K"].daten.terzpegel_db()[:, 5:9]  # 63, 80, 100, 125 Hz
    soll = 10 * np.log10((10 ** (pegel / 10)).sum(axis=1))
    np.testing.assert_allclose(f._bild.werte, soll)
    assert "Terzen 63 Hz bis 125 Hz" in f.beschriftung.text()


# Ankunftszeit und Reflexionswege


def test_bilder_ohne_ergebnis(f, monkeypatch):
    p = f.projekt
    assert ausgabe.bildarten(p, None) == [
        "reflektogramm", "wege", "ankunftszeit", "polar", "ballon",
    ]  # fmt: skip
    b = Bilder()
    b.zeige_projekt(p)
    b.waehle_art("ankunftszeit")
    assert not b.feld.bild.isNull() and b.ort.currentText() == "Parkett"
    assert not b.box.isHidden() and not b.bezug.isHidden() and b.band.isHidden()
    gerufen = {}
    monkeypatch.setattr(Projekt, "zeichne_ankunftszeit", lambda _, ziel, **a: gerufen.update(a))
    b.box.setCurrentIndex(b.box.findData("R"))
    b.bezug.setCurrentIndex(b.bezug.findData("L"))
    assert gerufen == {"flaeche": "Parkett", "quellen": "R", "bezug": "L"}
    # Gleich weit von beiden: R kommt genau um seine Verzoegerung spaeter
    zeiten = replace(p, punkte_m={"Mitte": (10, 6, 1.2)}).ankunftszeiten_ms("R", "L")
    assert zeiten == pytest.approx([10.0])
    b.waehle_art("wege")
    assert not b.feld.bild.isNull() and b.bezug.isHidden() and not b.box.isHidden()
    assert b.angaben()["bezug"] is None
    b.waehle_art("polar")
    assert b.box.isHidden()
    b.close()


def test_stumme_boxen_stehen_nicht_zur_wahl(f):
    p = f.projekt
    p.gruppen["PA"] = LineArray(Quelle((0, 0, 0)), (2, 6, 4), 0.3, (2.0,))
    p.stumm = {"L"}
    assert ausgabe.boxen(p) == ["R", "PA"]
    p.stumm = {"PA 1"}
    assert ausgabe.boxen(p) == ["L", "R"]
