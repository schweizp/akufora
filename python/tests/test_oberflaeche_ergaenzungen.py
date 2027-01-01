# SPDX-License-Identifier: GPL-3.0-or-later
"""Kopie zum Weitergeben, Solo, Luft, Eyring, Terzbereiche, Ankunftszeit und Reflexionswege."""

import json
import os
import time
import zipfile
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt, Signal  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QListWidget,
    QMessageBox,
    QWidget,
)

from akufora import Projekt, Publikumsflaeche, Quelle, lade_projekt  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.gruppe import LineArray  # noqa: E402
from akufora.lautsprecher import Ballon, Lautsprecher  # noqa: E402
from akufora.luft import Luft  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten  # noqa: E402
from akufora.oberflaeche import fenster as fenster_modul  # noqa: E402
from akufora.oberflaeche.bilder import Bilder  # noqa: E402
from akufora.oberflaeche.dialoge import Luftangaben, Weitergabe  # noqa: E402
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


def antworte(monkeypatch, annehmen, mit=False):
    """Beantwortet die Frage nach dem Inhalt der Kopie; Rueckgabe: die gezeigten Dialoge."""
    dialoge = []

    def exec_(dialog):
        dialoge.append(dialog)
        dialog.mit.setChecked(mit)
        return annehmen

    monkeypatch.setattr(Weitergabe, "exec", exec_)
    return dialoge


def test_kopie_nennt_herstellerdaten(mit_daten, monkeypatch, tmp_path):
    f, ziel = mit_daten, tmp_path / "kopie.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    f.geaendert = True
    dialoge = antworte(monkeypatch, False)
    f._gib_weiter()
    assert dialoge[0].findChild(QListWidget).item(0).text().startswith("Lautsprecher X12")
    assert not ziel.exists()
    dialoge[0].show()
    knoepfe = dialoge[0].knoepfe
    assert knoepfe.button(knoepfe.StandardButton.Cancel).isDefault()
    antworte(monkeypatch, True)
    f._gib_weiter()
    assert lade_projekt(ziel).name == "Saal"
    assert f.geaendert and f.pfad is None  # die Kopie ist nicht das offene Projekt


@pytest.fixture
def mit_ergebnis(f):
    f.projekt.berechne("Direktschall: Parkett", "direktschall", flaeche="Parkett")
    f.projekt.varianten.append(f.projekt.variante("Leiser"))
    f.projekt.varianten[0].berechne("Direktschall: Hörplätze", "direktschall")
    f._zeige_projekt()
    return f


def test_kopie_ohne_ergebnisse_und_dort_neu_rechnen(mit_ergebnis, monkeypatch, tmp_path):
    f, ziel = mit_ergebnis, tmp_path / "klein.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    assert f.offene_knopf.isHidden() and not f.offene.isEnabled()
    antworte(monkeypatch, True)
    f._gib_weiter()
    assert list(f.projekt.ergebnisse) == ["Direktschall: Parkett"] and not f.projekt.offen

    assert f.lade(ziel) and not f.projekt.ergebnisse
    assert "2 Rechnungen stehen noch aus" in f.statusBar().currentMessage()
    assert "Direktschall: Parkett (noch zu rechnen)" in baumtexte(f)
    assert not f.offene_knopf.isHidden() and "(2)" in f.offene_knopf.text()
    gestartet = []
    monkeypatch.setattr(f, "_starte", gestartet.extend)
    f.offene_knopf.click()
    assert [(p.name, name) for p, name, _ in gestartet] == [
        ("Saal", "Direktschall: Parkett"), ("Leiser", "Direktschall: Hörplätze"),
    ]  # fmt: skip
    for p, name, angaben in gestartet:
        p.berechne(name, **angaben)
    f._zeige_projekt()
    assert f.offene_knopf.isHidden()


def test_offene_rechnung_im_fenster_gerechnet(mit_ergebnis):
    f = mit_ergebnis
    f.setze_projekt(f.projekt.ohne_ergebnisse())
    f.rechne_offene()
    ende = time.monotonic() + 60
    while f.rechnung is not None and time.monotonic() < ende:
        QApplication.processEvents()
        time.sleep(0.01)
    assert "Direktschall: Parkett" in f.projekt.ergebnisse and not f.projekt.offen
    assert f.projekt.ist_aktuell("Direktschall: Parkett")
    assert not f.projekt.varianten[0].offen and f.offene_knopf.isHidden()


def test_kopie_mit_ergebnissen(mit_ergebnis, monkeypatch, tmp_path):
    ziel = tmp_path / "gross.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    antworte(monkeypatch, True, mit=True)
    mit_ergebnis._gib_weiter()
    assert list(lade_projekt(ziel).ergebnisse) == ["Direktschall: Parkett"]


def test_kopie_mit_webansicht(mit_ergebnis, monkeypatch, tmp_path):
    ziel = tmp_path / "web.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    gezeigt = []

    def exec_(dialog):
        assert not dialog.web.isChecked() and not dialog.karten.isEnabled()
        assert not dialog.report.isEnabled() and not dialog.mit_report
        dialog.web.setChecked(True)
        assert dialog.karten.isEnabled() and dialog.report.isEnabled()
        dialog.report.setChecked(True)
        gezeigt.extend(dialog.karten.item(i).text() for i in range(dialog.karten.count()))
        return True

    monkeypatch.setattr(Weitergabe, "exec", exec_)
    mit_ergebnis._gib_weiter()
    assert len(gezeigt) == 1 and "Direktschall: Parkett" in gezeigt[0]
    with zipfile.ZipFile(ziel) as archiv:
        staende = json.loads(archiv.read("web/ansicht.json"))["staende"]
        assert "ergebnisse.h5" not in archiv.namelist()
        assert archiv.read("web/report_0.pdf").startswith(b"%PDF-")
    assert [len(s["karten"]) for s in staende] == [1, 0]
    assert [s.get("report") for s in staende] == ["report_0.pdf", "report_1.pdf"]
    antworte(monkeypatch, True)
    mit_ergebnis._gib_weiter()  # ohne Haken auch keine Ansicht
    with zipfile.ZipFile(ziel) as archiv:
        assert not [n for n in archiv.namelist() if n.startswith("web/")]


def test_kopie_ohne_ergebnisse_ersetzt_nie_die_offene_datei(mit_ergebnis, monkeypatch, tmp_path):
    f, ziel = mit_ergebnis, tmp_path / "saal.akufora"
    f.speichere(ziel)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    antworte(monkeypatch, True)
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    f._gib_weiter()
    assert "geöffnete Projektdatei" in meldungen[0]
    assert lade_projekt(ziel).ergebnisse


def test_offene_rechnung_aus_der_liste_nehmen(mit_ergebnis, monkeypatch):
    f = mit_ergebnis
    f.setze_projekt(f.projekt.ohne_ergebnisse())
    monkeypatch.setattr(QMessageBox, "question", lambda *_: pytest.fail("unnötige Frage"))
    eintrag = f._suche_eintrag("offen", "Direktschall: Parkett")
    f.baum.setCurrentItem(eintrag)
    assert f._baummenue(eintrag) == [[f.offene], [f.loeschen]] and f.loeschen.isEnabled()
    f._loesche()
    assert not f.projekt.offen
    f._zurueck()
    assert list(f.projekt.offen) == ["Direktschall: Parkett"]


def test_offene_rechnung_folgt_der_umbenannten_flaeche(mit_ergebnis):
    f = mit_ergebnis
    f.setze_projekt(f.projekt.ohne_ergebnisse())
    f._benenne_um("flaeche", "Parkett", "Saal unten")
    assert f.projekt.offen["Direktschall: Saal unten"]["flaeche"] == "Saal unten"
    with f._aenderung():
        bearbeiten.loesche(f.projekt, "flaeche", "Saal unten")
    assert not f.projekt.offen


def test_kopie_ohne_ergebnisse_und_fremde_daten(f, monkeypatch, tmp_path):
    """Zu waehlen ist dann nur die 3D-Ansicht; ohne Raum gibt es gar keine Frage."""
    ziel = tmp_path / "kopie"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    dialoge = antworte(monkeypatch, True)
    f._gib_weiter()
    assert (tmp_path / "kopie.akufora").exists()
    dialoge[0].show()
    sichtbar = [x for x in dialoge[0].findChildren(QListWidget) if x.isVisible()]
    assert dialoge[0].web.isVisible() and not dialoge[0].ohne.isVisible() and not sichtbar
    f.setze_projekt(Projekt("Leer"))
    monkeypatch.setattr(Weitergabe, "exec", lambda _: pytest.fail("unnötige Frage"))
    f._gib_weiter()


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
        "reflektogramm", "wege", "ankunftszeit", "polar", "richtdiagramm", "ballon",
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
    for art in ("polar", "richtdiagramm"):
        b.waehle_art(art)
        assert not b.richtung.isHidden() and not b.feld.bild.isNull()
    b.richtung.setCurrentIndex(b.richtung.findData("vertikal"))
    assert b.angaben()["richtung"] == "vertikal" and not b.feld.bild.isNull()
    b.waehle_art("ballon")
    assert b.richtung.isHidden()
    b.close()


def test_stumme_boxen_stehen_nicht_zur_wahl(f):
    p = f.projekt
    p.gruppen["PA"] = LineArray(Quelle((0, 0, 0)), (2, 6, 4), 0.3, (2.0,))
    p.stumm = {"L"}
    assert ausgabe.boxen(p) == ["R", "PA"]
    p.stumm = {"PA 1"}
    assert ausgabe.boxen(p) == ["L", "R"]


def test_kopie_ohne_rohdaten_der_flaechen(f, monkeypatch, tmp_path):
    ziel = tmp_path / "mittel.akufora"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    dialoge = []

    def exec_(dialog):
        dialoge.append(dialog)
        return True

    monkeypatch.setattr(Weitergabe, "exec", exec_)
    f.projekt.berechne("Direkt", "direktschall", flaeche="Parkett")
    f._gib_weiter()
    assert dialoge[0].ohne.isChecked() and dialoge[0].knapp.parent() is None  # nichts zu sparen

    f.projekt.berechne("Hall", flaeche="Parkett", strahlen=2000, radius_m=0.9)
    f._gib_weiter()
    assert dialoge[1].ohne.isChecked() and "Rohdaten" in dialoge[1].knapp.text()

    def waehle(dialog):
        dialog.knapp.setChecked(True)
        assert dialog.mit_ergebnissen and not dialog.mit_rohdaten
        return True

    monkeypatch.setattr(Weitergabe, "exec", waehle)
    f._gib_weiter()
    assert not lade_projekt(ziel).ergebnisse["Hall"].mit_rohdaten
    assert f.projekt.ergebnisse["Hall"].mit_rohdaten

    f.speichere(ziel)  # die offene Datei verloere sonst ihre Rohdaten
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    f._gib_weiter()
    assert "geöffnete Projektdatei" in meldungen[0]
    assert lade_projekt(ziel).ergebnisse["Hall"].mit_rohdaten


@pytest.mark.parametrize("knapp, gewaehlt", [(5e6, "knapp"), (None, "mit")])
def test_vorauswahl_beim_hochladen(f, knapp, gewaehlt):
    class Ziel(QWidget):
        bereit = Signal(bool)

        def zeige(self):
            pass

    dialog = Weitergabe(1e6, 9e8, [], f, None, Ziel(), knapp)
    an = [n for n in ("ohne", "knapp", "mit") if getattr(dialog, n).isChecked()]
    assert an == [gewaehlt] and dialog.mit_ergebnissen
    ohne_ziel = Weitergabe(1e6, 9e8, [], f, None, None, knapp)
    assert ohne_ziel.ohne.isChecked() and not ohne_ziel.mit_ergebnissen


# Alle, Solo in den Eigenschaften, Ordner


def eintrag(f, art, name):
    return f._suche_eintrag(art, name)


def lautsprecherzweig(f):
    return next(e for e in f._eintraege() if e.text(0) == "Lautsprecher")


def test_alle_am_zweig_und_knoepfe_in_den_eigenschaften(app, f):
    an, aus, halb = Qt.CheckState.Checked, Qt.CheckState.Unchecked, Qt.CheckState.PartiallyChecked
    assert lautsprecherzweig(f).checkState(0) == an
    f.waehle("quelle", "R")
    f.eigenschaften.felder["solo"].click()
    app.processEvents()
    assert set(f.projekt.aktive_quellen()) == {"R"}
    assert lautsprecherzweig(f).checkState(0) == halb
    f.eigenschaften.felder["alle_an"].click()
    app.processEvents()
    assert not f.projekt.stumm
    lautsprecherzweig(f).setCheckState(0, aus)
    app.processEvents()
    assert f.projekt.stumm == {"L", "R"} and lautsprecherzweig(f).checkState(0) == aus
    f._zurueck()
    assert not f.projekt.stumm


def test_ordner_im_projektbaum(app, f, tmp_path, monkeypatch):
    p = f.projekt
    p.quellen["Delay"] = Quelle((10, 6, 4))
    pruefsumme = p.pruefsumme()
    f.waehle("quelle", "L")

    def fuelle(dialog):
        assert dialog.namen() == ["L"]  # das Gewaehlte ist schon angehakt
        dialog.name.setText("Front")
        dialog.liste.item(1).setCheckState(Qt.CheckState.Checked)
        return True

    monkeypatch.setattr(fenster_modul.Ordnerangaben, "exec", fuelle)
    f.neuer_ordner.trigger()
    assert p.lautsprecherordner() == {"Front": ["L", "R"]} and f.auswahl == ("ordner", "Front")
    assert p.pruefsumme() == pruefsumme  # Ergebnisse bleiben aktuell
    ordner = eintrag(f, "ordner", "Front")
    assert [ordner.child(i).text(0) for i in range(2)] == ["1 · L", "2 · R"]
    assert eintrag(f, "quelle", "Delay").parent() is lautsprecherzweig(f)

    f.solo.trigger()
    assert set(p.aktive_quellen()) == {"L", "R"}
    eintrag(f, "ordner", "Front").setCheckState(0, Qt.CheckState.Unchecked)
    app.processEvents()
    assert not p.aktive_quellen()
    f.alle_an.trigger()

    # Umbenennen, verdoppeln, herausnehmen, speichern
    f._benenne_um("quelle", "L", "Links")
    f.waehle("quelle", "Links")
    f._verdoppele()
    assert p.lautsprecherordner() == {"Front": ["Links", "R", "Links 1"]}
    f._benenne_um("ordner", "Front", "Vorne")
    f._lege_in_ordner("R", None)
    assert p.lautsprecherordner() == {"Vorne": ["Links", "Links 1"]}
    p.speichere(tmp_path / "o.akufora")
    assert lade_projekt(tmp_path / "o.akufora").ordner == p.ordner
    assert p.variante("B").ordner == p.ordner
    f._baummenue(eintrag(f, "quelle", "Links"))
    texte = [a.text() for a in f._ordnermenue.actions()]
    assert texte[:2] == ["Vorne", "Aus dem Ordner nehmen"]
    f.waehle("quelle", "Links 1")
    f._loesche()
    f.waehle("ordner", "Vorne")
    f.ordner_weg.trigger()
    assert not p.lautsprecherordner() and "Links" in p.quellen and f.auswahl is None
    f._zurueck()
    assert p.lautsprecherordner() == {"Vorne": ["Links"]}


def test_zugeklappter_ordner_bleibt_zu(f):
    f.projekt.ordner = {"L": "Front", "R": "Front"}
    f._zeige_projekt()
    f.baum.collapseItem(eintrag(f, "ordner", "Front"))
    f.waehle("platz", "Mitte")
    assert not eintrag(f, "ordner", "Front").isExpanded()
    f.waehle("quelle", "R")  # im 3D-Bild angeklickt: Der Eintrag soll zu sehen sein
    assert eintrag(f, "ordner", "Front").isExpanded()


def test_hersteller_in_den_eigenschaften(f):
    def box(hersteller):
        ballon = Ballon(np.ones((37, 72, 28)))
        return Lautsprecher(
            "X 12", np.full(28, 100.0), ballon, (50, 1e4), "CC0", "Test", hersteller
        )

    for hersteller, text in (("Beispiel Audio", "Beispiel Audio"), ("", "nicht angegeben")):
        f.projekt.quellen["L"] = box(hersteller).quelle((1, 3, 3))
        f.waehle("quelle", "L")
        assert f.eigenschaften.felder["hersteller"].text() == text
    f.waehle("quelle", "R")
    assert "hersteller" not in f.eigenschaften.felder
