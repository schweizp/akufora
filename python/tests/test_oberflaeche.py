# SPDX-License-Identifier: GPL-3.0-or-later
"""Oberflaeche ohne Bildschirm: Fenster, Rechnung im eigenen Prozess und Inhalt der 3D-Szene."""

import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkRenderWindow  # noqa: E402

from akufora import Projekt, Quelle, Schnittebene, lade_projekt  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.farben import Textfeld  # noqa: E402
from akufora.oberflaeche.fenster import VERFAHREN, Fenster  # noqa: E402
from akufora.oberflaeche.karte import karte, tabelle  # noqa: E402
from akufora.oberflaeche.rechnung import Rechnung, empfangsradius_m  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _eltern, _titel, text: texte.append(text))
    return texte


@pytest.fixture
def fenster(app, meldungen):
    f = Fenster(beispielprojekt())
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()


def warte(app, fenster, hoechstens_s=60):
    ende = time.monotonic() + hoechstens_s
    while fenster.rechnung is not None:
        assert time.monotonic() < ende, "Rechnung wird nicht fertig"
        app.processEvents()
        time.sleep(0.02)


def waehle(fenster, verfahren, ort):
    fenster.verfahren.setCurrentIndex(fenster.verfahren.findData(verfahren))
    fenster.ort.setCurrentText(ort)


def eintrag(fenster, text):
    (gefunden,) = fenster.baum.findItems(text, Qt.MatchFlag.MatchRecursive)
    return gefunden


def test_beispielprojekt():
    p = beispielprojekt()
    assert not p.raum.pruefe()
    # 24 x 16 m mit Satteldach von 7 auf 9 m, abzueglich Buehne und Rang
    assert p.raum.volumen_m3 == pytest.approx(24 * 16 * 8 - 5 * 10 * 1.0 - 6 * 16 * 0.3)
    assert p.raum.enthaelt(np.array(list(p.punkte_m.values()))).all()


def test_rechnen_karte_und_tabelle(app, fenster, meldungen):
    waehle(fenster, "direktschall", "Parkett")
    fenster.rechne()
    assert fenster.knopf.text() == "Abbrechen" and not fenster.ort.isEnabled()
    warte(app, fenster)
    name = f"{VERFAHREN['direktschall']}: Parkett"
    assert fenster.projekt.ist_aktuell(name) and fenster.geaendert
    # Dieselben Werte wie ohne Oberflaeche
    soll = beispielprojekt()
    soll.berechne("a", "direktschall", flaeche="Parkett")
    np.testing.assert_array_equal(fenster.projekt.kartenwerte(name), soll.kartenwerte("a"))
    assert "168 Plätze" in fenster.beschriftung.text() and fenster._legende.count() == 1

    waehle(fenster, "direktschall", "Hörplätze")
    fenster.rechne()
    warte(app, fenster)
    assert fenster.tafel.rowCount() == 3 and fenster.tafel.item(0, 0).text() == "Reihe 3"
    assert not meldungen


def test_stumm_macht_ergebnis_veraltet(app, fenster):
    fenster.live.setChecked(False)
    fenster.projekt.berechne("Karte", "direktschall", flaeche="Parkett")
    fenster.setze_projekt(fenster.projekt)
    assert "Plätze" in fenster.beschriftung.text()
    eintrag(fenster, "1 · Links").setCheckState(0, Qt.CheckState.Unchecked)
    app.processEvents()
    assert fenster.projekt.stumm == {"Links"}
    assert "veraltet" in fenster.beschriftung.text() and eintrag(fenster, "Karte (veraltet)")
    eintrag(fenster, "1 · Links").setCheckState(0, Qt.CheckState.Checked)
    app.processEvents()
    assert not fenster.projekt.stumm and "Plätze" in fenster.beschriftung.text()


def test_abbrechen_und_fehler(app, fenster, meldungen):
    waehle(fenster, "wellen", "Parkett")
    fenster.rechne()
    prozess = fenster.rechnung._prozess
    fenster.knopf.click()
    assert not prozess.is_alive() and fenster.rechnung is None and not fenster.projekt.ergebnisse
    fenster.projekt.stumm = {"Links", "Rechts"}
    waehle(fenster, "direktschall", "Parkett")
    fenster.rechne()
    warte(app, fenster)
    assert "aktive Quellen" in meldungen[0] and fenster.knopf.text() == "Rechnen"


def test_abgestuerzter_prozess():
    rechnung = Rechnung(beispielprojekt(), "x", verfahren="wellen", flaeche="Parkett")
    rechnung._prozess.kill()
    with pytest.raises(RuntimeError, match="abgestürzt"):
        for _ in range(500):
            rechnung.abfrage()
            time.sleep(0.02)


def test_empfangsradius():
    p = beispielprojekt()
    assert empfangsradius_m(p) == 1.0
    p.punkte_m["Wand"] = (12, -7.5, 1.2)
    assert empfangsradius_m(p) == pytest.approx(0.495)
    p.punkte_m["Wand"] = (12, -7.9, 1.2)
    with pytest.raises(ValueError, match="0,10 m"):
        empfangsradius_m(p)


def test_oeffnen_und_speichern(fenster, meldungen, tmp_path):
    fenster.projekt.berechne("Karte", "direktschall", flaeche="Parkett")
    fenster.geaendert = True
    pfad = tmp_path / "saal.akufora"
    assert fenster.speichere(pfad) and not fenster.geaendert
    assert lade_projekt(pfad).ist_aktuell("Karte")
    fenster.setze_projekt(Projekt("Leer"))
    assert not fenster.knopf.isEnabled()
    assert fenster.lade(pfad) and fenster.windowTitle().startswith("Beispielsaal")
    assert "Plätze" in fenster.beschriftung.text()  # das letzte Ergebnis ist zu sehen
    pfad.write_bytes(b"kaputt")
    assert not fenster.lade(pfad) and "nicht öffnen" in meldungen[0]
    assert fenster.projekt.name == "Beispielsaal"


def test_ungespeichert_schliessen(fenster, monkeypatch):
    fenster.geaendert = True
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Cancel)
    assert not fenster.close()
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Discard)
    assert fenster.close()


def test_karte_und_tabelle_der_kennwerte():
    p = beispielprojekt()
    p.schnitte["Mitte"] = Schnittebene(hoehe_m=1.2, raster_m=2.0)
    p.berechne("Plaetze", strahlen=2000)
    koepfe, zeilen = tabelle(p, "Plaetze")
    assert koepfe[1] == "Pegel in dB(A)" and len(zeilen) == 3
    c80 = p.kartenwerte("Plaetze", "c80")
    assert zeilen[0][koepfe.index("C80 in dB")].replace("−", "-") == f"{c80[0]:.1f}".replace(
        ".", ","
    )
    p.berechne("Schnitt", "direktschall", schnitt="Mitte")
    k = karte(p, "Schnitt", "pegel", 1000)
    assert k.zellen_m.shape == (len(k.farben), 4, 3) and "Terz 1 kHz" in k.beschriftung
    # Jede Farbe der Karte steht in der Legende
    farben = {"#" + "".join(f"{round(255 * x):02x}" for x in f) for f in k.farben}
    assert farben <= {farbe for farbe, _ in k.stufen}


def test_szene():
    p, szene, grafik = beispielprojekt(), Szene(), vtkRenderWindow()
    grafik.AddRenderer(szene.bild)  # ohne Bild: Die CI hat keine Grafikkarte
    szene.zeige(p)
    grenzen = np.reshape(szene._teile["raum"][0].GetBounds(), (3, 2))
    np.testing.assert_allclose(grenzen, [[0, 24], [-8, 8], [0, 9]], atol=1e-9)
    zellen = p.publikum["Parkett"].zellen_m
    szene.zeige_karte(zellen, np.ones((len(zellen), 3)))
    netz = szene._teile["karte"][0].GetMapper().GetInput()
    assert netz.GetNumberOfCells() == 168 and netz.GetCellData().GetScalars().GetTuple(0)[0] == 255
    szene.zeige(Projekt("Freifeld", quellen={"Box": Quelle((3, 0, 2))}))
    assert szene.groesse_m == pytest.approx(2)


def test_erklaerung_des_verfahrens_ist_in_einem_vollen_feld_ganz_zu_lesen(app, fenster):
    fenster.resize(700, 420)  # fuer alle Felder rechts zu niedrig
    fenster.show()
    text = fenster._erklaerung
    for nr in range(fenster.verfahren.count()):
        fenster.verfahren.setCurrentIndex(nr)
        app.processEvents()
        assert text.height() >= text.heightForWidth(text.width()), text.text()


def test_textfeld_gibt_platz_wieder_frei(app):
    feld, massstab = Textfeld(), QLabel(wordWrap=True)
    lang = "Verfolgt den Schall mit seinen Reflexionen durch den Saal. " * 6
    for breite, text in ((100, lang), (300, lang), (300, "kurz"), (300, lang)):
        feld.resize(breite, 1000)
        feld.setText(text)
        massstab.setText(text)
        assert feld.minimumHeight() == massstab.heightForWidth(breite), (breite, text)
