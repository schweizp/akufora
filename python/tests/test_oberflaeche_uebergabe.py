# SPDX-License-Identifier: GPL-3.0-or-later
"""Grosse Ergebnisse zwischen Fenster und Rechenprozess, Verlauf und Raster im Fenster."""

import multiprocessing
import os
import threading
import time
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Material, Projekt, Quelle, quader  # noqa: E402
from akufora.oberflaeche import erklaerungen, fenster, rechnung  # noqa: E402
from akufora.oberflaeche.details import Auswertungen, Gegenstand  # noqa: E402
from akufora.oberflaeche.warten import Wartefenster, warte_mit_verlauf  # noqa: E402
from akufora.publikum import Publikumsflaeche  # noqa: E402

ECKEN = [(3, 1, 0), (9, 1, 0), (9, 5, 0), (3, 5, 0)]
SCHNELL = dict(strahlen=500, dauer_s=0.3, radius_m=0.5, mit_pendelwegen=False)


def saal():
    p = Projekt(
        "Saal",
        raum=quader(10, 6, 4, [Material("Putz", 0.2, 0.1)] * 6),
        quellen={"PA": Quelle((1, 3, 3), 95)},
        punkte_m={"A": (5, 3, 1.2)},
        publikum={"Parkett": Publikumsflaeche(ECKEN, raster_m=1.0)},
    )
    p.berechne("K", "energie_zeit_kurve", flaeche="Parkett", **SCHNELL)
    return p


@pytest.fixture
def f():
    app = QApplication.instance() or QApplication([])
    f = fenster.Fenster()
    f.setze_projekt(saal())
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def test_ergebnis_geht_in_stuecken_durchs_rohr(monkeypatch):
    """Am Stueck scheitert es unter Windows ab 4 GB."""
    monkeypatch.setattr(rechnung, "STUECK_BYTES", 1000)
    wert = {
        "feld": np.arange(5000, dtype=np.float32).reshape(50, 100),
        "quer": np.asfortranarray(np.arange(12.0).reshape(3, 4)),
        "leer": np.empty((0, 3)),
        "text": "ä",
    }
    hier, dort = multiprocessing.Pipe(duplex=False)
    faden = threading.Thread(target=rechnung._sende, args=(dort, wert))
    faden.start()
    art, inhalt = hier.recv()
    neu = rechnung._empfange(hier, *inhalt)
    faden.join()
    assert art == "fertig" and neu["text"] == "ä" and neu["leer"].shape == (0, 3)
    np.testing.assert_array_equal(neu["feld"], wert["feld"])
    np.testing.assert_array_equal(neu["quer"], wert["quer"])
    neu["feld"][0, 0] = 1  # wie zuvor beschreibbar


def test_report_bekommt_keine_rohdaten_der_flaechen(monkeypatch, tmp_path):
    p, werte = saal(), []
    p.berechne("H", "energie_zeit_kurve", **SCHNELL)
    monkeypatch.setattr(rechnung._Auftrag, "__init__", lambda s, *w: werte.extend(w))
    rechnung.Reportlauf(p, tmp_path / "r.pdf", ["K", "H"])
    kopie = werte[2]
    assert not kopie.ergebnisse["K"].mit_rohdaten and kopie.ergebnisse["H"].mit_rohdaten
    assert p.ergebnisse["K"].mit_rohdaten
    rechnung._berichte(kopie, tmp_path / "r.pdf", {})
    assert (tmp_path / "r.pdf").stat().st_size > 10_000


def test_report_meldet_scheitern_beim_start(f, monkeypatch, tmp_path):
    def scheitert(*_, **__):
        raise OSError(22, "Invalid argument")

    meldungen = []
    monkeypatch.setattr(fenster, "Reportlauf", scheitert)
    monkeypatch.setattr(fenster.Reportangaben, "exec", lambda d: True)
    monkeypatch.setattr(f, "_frage_ziel", lambda *_: tmp_path / "r.pdf")
    monkeypatch.setattr(f, "_melde", meldungen.append)
    f._erstelle_report()
    assert len(meldungen) == 1 and f.rechnung is None


def test_warten_zeigt_verlauf(f):
    gesehen = []

    def langsam(verlauf):
        for i in range(40):
            verlauf(i / 40)
            time.sleep(0.01)
        return 5

    def schau():
        if isinstance(w := QApplication.activeModalWidget(), Wartefenster):
            gesehen.append((w.balken.maximum(), w.balken.value()))

    takt = QTimer(interval=20)
    takt.timeout.connect(schau)
    takt.start()
    assert warte_mit_verlauf(f, "Laden", langsam) == 5
    assert gesehen[-1][0] == 100 and gesehen[-1][1] > gesehen[0][1]


def test_laden_und_speichern_nennen_die_groesse(f, monkeypatch, tmp_path):
    texte = []

    def merke(eltern, text, aufgabe, *werte):
        texte.append(text)
        return aufgabe(*werte)

    monkeypatch.setattr(fenster, "warte_mit_verlauf", merke)
    assert f.speichere(tmp_path / "S.akufora") and f.lade(tmp_path / "S.akufora")
    assert "S.akufora\nGröße der Rechenergebnisse in der Datei: " in texte[0]
    assert "S.akufora\nGröße der Projektdatei: " in texte[1]
    assert texte[1].split("\n")[1].endswith("B")


def test_eigenschaften_nennen_raster_und_genauigkeit(f, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *_: None)
    f.waehle()
    felder = f.eigenschaften.felder
    assert felder["raster"].text() == "1 m" and felder["genauigkeit"].text() == "500 Strahlen"
    f.ort.setCurrentText("Parkett")
    nr = f.raster.findData(0.5)
    f.raster.setCurrentIndex(nr)
    f.raster.activated.emit(nr)
    assert f.projekt.ist_aktuell("K") and not f._veraltete()
    assert "veraltet" not in f.beschriftung.text()
    f.zeige_ergebnis("K")
    f.waehle()
    text = f.eigenschaften.felder["raster"].text()
    assert text.startswith("1 m") and "0,5 m" in text
    assert Auswertungen(f.projekt, Gegenstand("flaeche", "Parkett")).ergebnisse("karte") == ["K"]

    standard = erklaerungen.STRAHLEN["Standard"]
    e = f.projekt.ergebnisse["K"]
    f.projekt.ergebnisse["K"] = replace(e, angaben={**e.angaben, "strahlen": standard})
    f.waehle()
    assert f.eigenschaften.felder["genauigkeit"].text().startswith("Standard (")
