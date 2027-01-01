# SPDX-License-Identifier: GPL-3.0-or-later
"""Varianten im Fenster: anlegen, umschalten, rechnen, vergleichen, speichern."""

import os
import time
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle, lade_projekt  # noqa: E402
from akufora.oberflaeche import ausgabe  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.karte import karte, tabelle  # noqa: E402

ECKEN = [(2, 1, 0), (12, 1, 0), (12, 7, 0), (2, 7, 0)]
KARTE, TAFEL = "Direktschall: Parkett", "Direktschall: Hörplätze"


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _eltern, _titel, text: texte.append(text))
    ja = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *_: ja)
    return texte


@pytest.fixture
def fenster(app, meldungen):
    projekt = Projekt("Saal", quellen={"PA": Quelle((0, 4, 4), 100)})
    projekt.punkte_m = {"Mitte": (8, 4, 1.2), "Hinten": (12, 4, 1.2)}
    projekt.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    f = Fenster(projekt)
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    yield f
    if f.rechnung:
        f.brich_ab()
    if f.bilder:
        f.bilder.close()
    f.geaendert = False
    f.close()


def rechne(app, fenster, ort):
    fenster.ort.setCurrentText(ort)
    fenster.rechne()
    ende = time.monotonic() + 60
    while fenster.rechnung is not None:
        assert time.monotonic() < ende, "Rechnung wird nicht fertig"
        app.processEvents()
        time.sleep(0.02)


def lauter(fenster, db):
    q = replace(fenster.projekt.quellen["PA"], verstaerkung_db=db)
    fenster._setze_objekt("quelle", "PA", q, "gain")


def test_differenz_ohne_fenster():
    a = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)}, punkte_m={"Mitte": (8, 4, 1.2)})
    a.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    b = a.variante("B")
    b.quellen["PA"] = replace(b.quellen["PA"], verstaerkung_db=3)
    for p in (a, b):
        p.berechne("K", "direktschall", "Parkett")
        p.berechne("T", "direktschall")
    # Drei Dezibel mehr ergeben ueberall +3 dB, in der Karte und in der Tabelle
    k = karte(b, "K", "pegel", None, a)
    assert "„B“ minus „A“" in k.beschriftung and "Mittel +3,0 dB, +3,0 bis +3,0 dB" in k.statistik
    assert np.ptp(k.farben, axis=0).max() == 0
    farben = dict((text, farbe) for farbe, text in k.stufen)
    rgb = np.round(255 * k.farben[0]).astype(np.uint8)
    assert farben["2,5 bis 3,5 dB"] == "#" + rgb.tobytes().hex()
    assert "Mittel −3,0 dB" in karte(a, "K", "pegel", 1000.0, b).statistik
    assert tabelle(b, "T", a)[1][0][1].endswith("(+3,0)")
    assert "±0,0" in karte(a, "K", "pegel", None, a).statistik

    # Andere Plaetze: kein Unterschied, aber nebeneinander geht
    c = a.variante("C", publikum={"Parkett": Publikumsflaeche(ECKEN, raster_m=0.5)})
    c.punkte_m["Mitte"] = (9, 4, 1.2)
    c.berechne("K", "direktschall", "Parkett")
    c.berechne("T", "direktschall")
    with pytest.raises(ValueError, match="andere Plätze"):
        karte(c, "K", "pegel", None, a)
    assert "(" not in tabelle(c, "T", a)[1][0][1]
    assert ausgabe.vergleichbare(a, "K", [a, b, c]) == [b, c]
    assert ausgabe.vergleichbare(a, "K", [a, b, c], gleiche_plaetze=True) == [b]
    a.schalte_stumm()
    b.quellen["PA"] = replace(b.quellen["PA"], verstaerkung_db=6)
    with pytest.raises(ValueError, match="„K“ ist in „B“ veraltet"):
        karte(a, "K", "pegel", None, b)


def test_ablauf(app, fenster, meldungen, monkeypatch, tmp_path):
    f, saal = fenster, fenster.projekt
    assert not any(t.isVisible() for t in f.variantenteile)
    f.live.setChecked(False)
    rechne(app, f, "Parkett")
    monkeypatch.setattr(QInputDialog, "getText", lambda *_, **__: ("Lauter", True))
    f._neue_variante()
    lauter_ = f.projekt
    assert lauter_ is not saal and saal.varianten == [lauter_]
    assert all(t.isVisible() for t in f.variantenteile)
    assert f.gegen is saal and "in „Lauter“ noch nicht gerechnet" in f.beschriftung.text()
    f._neue_variante()
    assert meldungen.pop() == "„Lauter“ gibt es schon." and len(saal.varianten) == 1

    # Jeder Stand hat seine eigenen Werte und sein eigenes Zurueck
    lauter(f, 3)
    assert saal.quellen["PA"].verstaerkung_db == 0
    f.variante.setCurrentText("Saal")
    assert f.projekt is saal and f.gegen is lauter_ and not f.zurueck.isEnabled()
    assert "Ohne Differenz: In „Lauter“" in f.beschriftung.text()
    f.variante.setCurrentText("Lauter")
    assert f.gegen is saal and f.zurueck.isEnabled()
    f._zurueck()
    assert lauter_.quellen["PA"].verstaerkung_db == 0
    f._vor()

    # Alle rechnen: Was aktuell ist, bleibt stehen
    fertig = saal.ergebnisse[KARTE]
    f.rechenstand.setCurrentText("Alle Varianten")
    rechne(app, f, "Parkett")
    assert saal.ergebnisse[KARTE] is fertig and lauter_.ist_aktuell(KARTE)
    assert "„Lauter“ minus „Saal“" in f.beschriftung.text()
    assert "Mittel +3,0 dB" in f.beschriftung.text()
    f.rechne()
    assert f.rechnung is None and "schon gerechnet" in f.statusBar().currentMessage()
    rechne(app, f, "Hörplätze")
    assert saal.ist_aktuell(TAFEL) and lauter_.ist_aktuell(TAFEL)
    assert f.tafel.item(0, 1).text().endswith("(+3,0)")
    f.vergleich.setCurrentIndex(0)
    assert f.gegen is None and "(" not in f.tafel.item(0, 1).text()

    # Bilder und Tabelle
    f.zeige_ergebnis(KARTE)
    f._zeige_vergleich()
    assert f.bilder.art.currentData() == "vergleich" and not f.bilder.feld.bild.isNull()
    f.bilder.waehle_art("differenz")
    assert f.bilder.ort.currentText() == "Saal" and not f.bilder.feld.bild.isNull()
    ziel = tmp_path / "v.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_, **__: (str(ziel), ""))
    f._exportiere_vergleich()
    zeilen = ziel.read_text(encoding="utf-8-sig").splitlines()
    assert zeilen[1].startswith('"Saal"') and zeilen[2].startswith('"Lauter"')

    # Eine Datei fuer alles, geoeffnet ist danach der Grundstand
    assert f.speichere(tmp_path / "s.akufora") and not f.geaendert
    assert [v.name for v in lade_projekt(tmp_path / "s.akufora").varianten] == ["Lauter"]
    assert f.lade(tmp_path / "s.akufora")
    assert f.projekt.name == "Saal" and f.variante.count() == 2 and f.gegen is None
    assert not meldungen


def test_namen_und_loeschen(fenster, meldungen, monkeypatch):
    f, saal = fenster, fenster.projekt
    f._loesche_variante()
    assert "noch keine Varianten" in meldungen.pop()
    f._zeige_vergleich()
    assert "noch keine Varianten" in meldungen.pop()
    f.lege_variante_an("B")
    b = f.projekt
    monkeypatch.setattr(QInputDialog, "getText", lambda *_, **__: (" Vorhang ", True))
    f._benenne_variante_um()
    assert b.name == "Vorhang" and f.windowTitle().startswith("Saal* – Vorhang")
    # Der alte Name ist inzwischen vergeben: Zuruecknehmen darf keinen doppelten erzeugen
    f.waehle_variante(saal)
    f.lege_variante_an("B")
    f.waehle_variante(b)
    f._zurueck()
    assert b.name == "B 1" and len(f._belegt()) == 3
    f._zeige_vergleich()
    assert "mindestens zwei Varianten" in meldungen.pop()
    f._loesche_variante()
    assert f.projekt is saal and [v.name for v in saal.varianten] == ["B"]
    f._loesche_variante()
    assert "Grundlage des Projekts" in meldungen.pop() and len(saal.varianten) == 1


def test_stand_ohne_diesen_ort(app, fenster, monkeypatch):
    f, fragen = fenster, []
    nein = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or nein)
    f.lege_variante_an("Ohne Parkett")
    del f.projekt.publikum["Parkett"]
    f.waehle_variante(f.grund)
    f.rechenstand.setCurrentText("Alle Varianten")
    f.ort.setCurrentText("Parkett")
    f.rechne()
    assert f.rechnung is None and "in „Ohne Parkett“:\n„Parkett“ gibt es" in fragen.pop()


def test_wahl_beim_rechnen_folgt_der_anzeige(fenster):
    f, saal = fenster, fenster.projekt
    assert not f._rechenform.isRowVisible(f.rechenstand)
    f.lege_variante_an("B")
    assert f.rechenstand.currentText() == "B" and not f._rechnet_alle()
    f.rechenstand.setCurrentText("Saal")
    assert f.projekt is saal
    f.rechenstand.setCurrentText("Alle Varianten")
    f.variante.setCurrentText("B")
    assert f._rechnet_alle() and f.projekt.name == "B"
    f._loesche_variante()
    assert not f._rechnet_alle() and f.rechenstand.count() == 1


def test_kopie_mit_ergebnissen(fenster, monkeypatch, tmp_path):
    f, saal = fenster, fenster.projekt
    saal.berechne(KARTE, "direktschall", flaeche="Parkett")
    monkeypatch.setattr(QInputDialog, "getText", lambda *_, text, **__: (text, True))
    f._kopiere_variante()
    kopie = f.projekt
    assert kopie.name == "Saal, Kopie" and kopie.ist_aktuell(KARTE)
    del kopie.ergebnisse[KARTE]
    assert saal.ist_aktuell(KARTE)


def test_welche_varianten_nebeneinander_stehen(fenster, monkeypatch):
    f, saal = fenster, fenster.projekt
    saal.berechne(KARTE, "direktschall", flaeche="Parkett")
    for name in ("B", "C"):
        f.grund.varianten.append(saal.variante(name, ergebnisse=dict(saal.ergebnisse)))
    f.grund.varianten.append(saal.variante("Ohne Ergebnis"))
    f._zeige_projekt()
    f.zeige_ergebnis(KARTE)
    gezeigt = []
    monkeypatch.setattr(
        Projekt, "zeichne_vergleich",
        lambda p, _e, andere, ziel, **_: gezeigt.append([p.name, *(a.name for a in andere)])
        or saal.zeichne_karte(KARTE, ziel),
    )  # fmt: skip
    f._zeige_vergleich()
    assert gezeigt[-1] == ["Saal", "B", "C"]
    knopf = f.bilder.varianten
    texte = [a.text() for a in knopf.menu().actions()]
    assert texte[-1] == "Ohne Ergebnis (dieses Ergebnis fehlt oder ist veraltet)"
    knopf.auswahl.setze({"Saal"})
    assert gezeigt[-1] == ["B", "C"] and knopf.text() == "Varianten (2 von 4)"
    knopf.auswahl.setze({"Saal", "B"})
    assert f.bilder.feld.bild.isNull() and "zwei Varianten" in f.bilder.feld.text()
