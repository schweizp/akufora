# SPDX-License-Identifier: GPL-3.0-or-later
"""Alle Orte und alle Verfahren auf einmal rechnen, etwa ueber Nacht."""

import os
import sys
import time
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Publikumsflaeche, Quelle, Raum, Schnittebene  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster, wachhalten  # noqa: E402
from akufora.oberflaeche.fenster import ALLE_VERFAHREN, VERFAHREN, Fenster  # noqa: E402

ORTE = ["Hörplätze", "Vorne", "Hinten", "Schnitt"]


@pytest.fixture
def f(monkeypatch):
    app = QApplication.instance() or QApplication([])
    f = Fenster()
    f._setze_raum(bearbeiten.rechtecksaal(20, 12, 6))
    p = f.projekt
    p.quellen = {"PA": Quelle((1, 6, 4), 100)}
    p.punkte_m = {"A": (6, 4, 1.2)}
    p.publikum = {
        "Vorne": Publikumsflaeche([(4, 2, 0), (10, 2, 0), (10, 10, 0), (4, 10, 0)], raster_m=2.0),
        "Hinten": Publikumsflaeche(
            [(12, 2, 0), (18, 2, 0), (18, 10, 0), (12, 10, 0)], raster_m=2.0
        ),
    }
    p.schnitte = {"Schnitt": Schnittebene(hoehe_m=1.5, raster_m=2.0)}
    f._zeige_projekt()
    monkeypatch.setattr(f, "sichere", lambda: None)
    f.meldungen, f.fragen = [], []
    ja = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: f.meldungen.append(a[2]))
    monkeypatch.setattr(QMessageBox, "question", lambda *a: f.fragen.append(a[2]) or ja)
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()
    app.processEvents()


def waehle(f, verfahren, ort):
    f.verfahren.setCurrentIndex(f.verfahren.findData(verfahren))
    f.ort.setCurrentText(ort)
    assert f.verfahren.currentData() == verfahren and f.ort.currentText() == ort


def merke_schlange(f, monkeypatch):
    schlange = []
    monkeypatch.setattr(f, "_starte", lambda s: schlange.extend(name for _, name, _ in s))
    return schlange


class Sofort:
    """Steht fuer den Rechenprozess: fertig oder gescheitert beim ersten Nachfragen."""

    scheitert, stand = {}, ("", None)

    def __init__(self, projekt, name, **angaben):
        self.projekt, self.name, self.angaben = projekt, name, angaben

    def abfrage(self):
        if grund := self.scheitert.get(self.name):
            raise grund
        return self.projekt.berechne(self.name, "direktschall", **{
            k: w for k, w in self.angaben.items() if k in ("flaeche", "schnitt")
        })  # fmt: skip

    def brich_ab(self):
        pass


def warte(f, sekunden=60):
    ende = time.monotonic() + sekunden
    while f.rechnung is not None or f._warteschlange:
        assert time.monotonic() < ende
        QApplication.processEvents()
        time.sleep(0.005)


def test_alles_auf_einmal_rechnet_jedes_verfahren_an_jedem_ort(f, monkeypatch):
    schlange = merke_schlange(f, monkeypatch)
    assert set(ALLE_VERFAHREN) == set(VERFAHREN)
    waehle(f, "alle", "Alle Orte")
    assert f.genauigkeit.isEnabled() and "über Nacht" in f._erklaerung.text()
    f.rechne()
    # Das Schnelle zuerst; Namen wie bei einzelnen Rechnungen
    assert schlange == [f"{VERFAHREN[v]}: {ort}" for v in ALLE_VERFAHREN for ort in ORTE]
    assert not f.meldungen and not f.fragen
    schlange.clear()
    waehle(f, "direktschall", "Alle Orte")
    f.rechne()
    assert schlange == [f"Direktschall: {ort}" for ort in ORTE]


def test_ergebnis_aus_der_anderen_sprache_wird_ersetzt(f, monkeypatch):
    schlange = merke_schlange(f, monkeypatch)
    f.projekt.berechne("Direct sound: Listening positions", "direktschall")
    f.projekt.berechne("Direct sound: Vorne", "direktschall", flaeche="Vorne")
    f.projekt.berechne("Eigener Name", "direktschall", flaeche="Hinten")
    for ort in ORTE[:3]:
        waehle(f, "direktschall", ort)
        f.rechne()
    assert schlange == [
        "Direct sound: Listening positions",
        "Direct sound: Vorne",
        "Direktschall: Hinten",  # selbst benannte Ergebnisse bleiben
    ]


def test_alle_orte_steht_nur_da_wo_es_mehr_ist_als_alle_flaechen(f):
    texte = [f.ort.itemText(i) for i in range(f.ort.count())]
    assert texte == [
        "Hörplätze",
        "Alle Publikumsflächen",
        "Vorne",
        "Hinten",
        "Schnitt",
        "Alle Orte",
    ]
    f.projekt.punkte_m, f.projekt.schnitte = {}, {}
    f._fuelle_orte()
    assert f.ort.findText("Alle Orte") < 0
    f.projekt.publikum = {}
    f.projekt.punkte_m = {"A": (6, 4, 1.2)}
    f._fuelle_orte()
    assert f.ort.count() == 1


def test_raster_gilt_bei_allen_orten_auch_fuer_schnitte(f):
    f.ort.setCurrentText("Alle Orte")
    # 12 je Flaeche und 60 im Schnitt; der einzelne Hoerplatz hat kein Raster
    assert f.raster.currentText() == "2 m (84 Plätze)"
    nr = f.raster.findData(1.0)
    f.raster.setCurrentIndex(nr)
    f.raster.activated.emit(nr)
    p = f.projekt
    assert {o.raster_m for o in (*p.publikum.values(), *p.schnitte.values())} == {1.0}
    assert f.ort.currentText() == "Alle Orte"


def test_aktuelles_bleibt_und_nur_der_rest_wird_gerechnet(f, monkeypatch):
    schlange = merke_schlange(f, monkeypatch)
    f.projekt.berechne("Direktschall: Vorne", "direktschall", flaeche="Vorne")
    waehle(f, "direktschall", "Alle Orte")
    f.rechne()
    assert schlange == ["Direktschall: Hörplätze", "Direktschall: Hinten", "Direktschall: Schnitt"]
    schlange.clear()
    alt = f.projekt.publikum["Vorne"]  # gilt weiter, hat aber nicht die gewuenschten Plaetze
    f.projekt.publikum["Vorne"] = replace(alt, raster_m=1.0)
    f.rechne()
    assert "Direktschall: Vorne" in schlange
    schlange.clear()
    waehle(f, "direktschall", "Vorne")  # einzeln gewaehlt heisst: noch einmal
    f.rechne()
    assert schlange == ["Direktschall: Vorne"]


def test_unmoegliches_wird_vorher_genannt_und_ausgelassen(f, monkeypatch):
    schlange = merke_schlange(f, monkeypatch)
    f._setze_raum(Raum(f.projekt.raum.flaechen[:-1]))  # nicht geschlossen
    waehle(f, "alle", "Alle Orte")
    f.rechne()
    assert len(f.fragen) == 1 and "geschlossene Raumhülle" in f.fragen[0]
    assert f.fragen[0].count("geschlossene Raumhülle") == 1  # ein Grund, nicht zwoelfmal
    assert "Übrige rechnen" in f.fragen[0]
    # Auch die Schnittebene braucht eine geschlossene Huelle
    assert schlange == [f"{VERFAHREN[v]}: {o}" for v in ALLE_VERFAHREN[:2] for o in ORTE[:3]]
    schlange.clear()
    waehle(f, "wellen", "Alle Orte")
    f.rechne()
    assert not schlange and len(f.meldungen) == 1 and len(f.fragen) == 1


def test_ein_fehler_haelt_die_uebrigen_rechnungen_nicht_auf(f, monkeypatch):
    monkeypatch.setattr(fenster, "Rechnung", Sofort)
    monkeypatch.setattr(Sofort, "scheitert", {
        "Direktschall: Hörplätze": RuntimeError("Die Rechnung ist abgestürzt (Code 1)."),
        "Direktschall: Hinten": MemoryError(),
    })  # fmt: skip
    waehle(f, "direktschall", "Alle Orte")
    f.rechne()
    f._frage_ab()
    assert not f.meldungen and f.rechnung is not None  # keine Meldung zwischendurch
    warte(f)
    assert list(f.projekt.ergebnisse) == ["Direktschall: Vorne", "Direktschall: Schnitt"]
    assert len(f.meldungen) == 1
    for was in ("2 von 4", "Hörplätze", "Code 1", "Hinten", "Arbeitsspeicher"):
        assert was in f.meldungen[0]
    assert "2 von 4 Rechnungen fertig" in f.statusBar().currentMessage()
    f.rechne()  # holt nur nach, was fehlt
    assert f._gesamt == 2


def test_auch_ein_fehler_beim_anzeigen_haelt_nichts_auf(f, monkeypatch):
    monkeypatch.setattr(fenster, "Rechnung", Sofort)
    monkeypatch.setattr(Sofort, "scheitert", {})

    def kaputt(name):
        raise ValueError("kaputt")

    monkeypatch.setattr(f, "zeige_ergebnis", kaputt)
    waehle(f, "direktschall", "Alle Orte")
    f.rechne()
    f._takt.stop()
    with pytest.raises(ValueError, match="kaputt"):
        f._frage_ab()
    assert f.rechnung.name == "Direktschall: Vorne"


def test_echte_rechnungen_laufen_nacheinander(f, monkeypatch):
    wach = []
    monkeypatch.setattr(f._wachhalter, "halte", wach.append)
    waehle(f, "direktschall", "Alle Orte")
    f.rechne()
    f._frage_ab()
    assert "von 4: Direktschall" in f._stand_text.text() or f.projekt.ergebnisse
    warte(f)
    assert len(f.projekt.ergebnisse) == 4 and not f.meldungen
    assert wach[0] and not wach[-1]


def test_wach_nur_waehrend_der_rechnung():
    assert wachhalten.befehl("win32", 7) is None
    assert wachhalten.befehl("darwin", 7) == ["caffeinate", "-i", "-w", "7"]
    linux = wachhalten.befehl("linux", 7)
    assert linux[0] == "systemd-inhibit" and "--pid=7" in linux
    w = wachhalten.Wachhalter()
    w.halte(True)
    if sys.platform == "win32":
        import ctypes

        frage = ctypes.windll.kernel32.SetThreadExecutionState
        frage.restype = ctypes.c_uint
        assert frage(ctypes.c_uint(0x80000000)) == 0x80000001  # Rueckgabe: vorheriger Zustand
    w.halte(False)
    w.halte(False)
    assert w._helfer is None
