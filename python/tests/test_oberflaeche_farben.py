# SPDX-License-Identifier: GPL-3.0-or-later
"""Farben und Stufen der Karten in der Oberflaeche."""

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
    Toleranzband,
    lade_projekt,
)
from raumakustik.oberflaeche import fenster  # noqa: E402
from raumakustik.oberflaeche.farbdialog import Farbdialog  # noqa: E402
from raumakustik.oberflaeche.karte import gemeinsame_grenzen, karte  # noqa: E402

ECKEN = [(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)]


def saal():
    a = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    a.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    b = a.variante("B")
    b.quellen["PA"] = Quelle((0, 4, 4), 112)
    a.varianten.append(b)
    for p in (a, b):
        p.berechne("K", "direktschall", "Parkett")
    return a


@pytest.fixture
def f(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(tmp_path / "nutzer"))
    f = fenster.Fenster(saal())
    f.meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: f.meldungen.append(text))
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def bedient(monkeypatch, aufgabe):
    def exec_(dialog):
        dialog.setResult(0)
        aufgabe(dialog)
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(Farbdialog, "exec", exec_)


def farbe_von(k, nr):
    return "#" + np.round(255 * k.farben[nr]).astype(np.uint8).tobytes().hex()


def test_feste_grenzen_fuer_alle_varianten(f, monkeypatch, tmp_path):
    a, b = f.staende()
    werte = a.kartenwerte("K")
    # 12 dB Unterschied: Ohne feste Grenzen saehen beide Karten gleich aus
    np.testing.assert_allclose(
        karte(a, "K", "pegel", None).farben, karte(b, "K", "pegel", None).farben
    )

    def bediene(d):
        d.fest.setChecked(True)
        assert d.von.value() <= werte.min() and d.bis.value() > werte.max() + 12
        assert d.von.value() % 3 == 0 == d.bis.value() % 3

    bedient(monkeypatch, bediene)
    f._stelle_farben_ein()
    assert f.geaendert and a.darstellung == b.darstellung and a.darstellung["pegel"].von is not None
    ka, kb = (karte(p, "K", "pegel", None) for p in (a, b))
    assert ka.stufen == kb.stufen and np.abs(ka.farben - kb.farben).max() > 0.1
    # Neue Varianten uebernehmen die Einstellung, die Datei auch
    f.lege_variante_an("C")
    assert f.projekt.darstellung == a.darstellung
    assert f.speichere(tmp_path / "p.raumakustik")
    assert lade_projekt(tmp_path / "p.raumakustik").varianten[0].darstellung == a.darstellung

    # Vorgaben stellt alles zurueck
    f.waehle_variante(a)
    bedient(monkeypatch, lambda d: d._setze_zurueck())
    f._stelle_farben_ein()
    assert not a.darstellung and not b.darstellung


def test_gemeinsame_grenzen():
    a = saal()
    b = a.varianten[0]
    von, bis = gemeinsame_grenzen([a, b], "K", "pegel", None, 3.0)
    assert von == np.floor(a.kartenwerte("K").min() / 3) * 3
    assert bis == np.floor(b.kartenwerte("K").max() / 3) * 3 + 3
    b.quellen["PA"] = Quelle((0, 4, 4), 90)  # veraltet zaehlt nicht mit
    assert gemeinsame_grenzen([a, b], "K", "pegel", None, 3.0)[1] < bis
    assert gemeinsame_grenzen([a, b], "fehlt", "pegel", None, 3.0) is None


def test_toleranzband():
    a = saal()
    werte = a.kartenwerte("K")
    ziel = float(np.median(werte))
    band = Toleranzband(ziel, 1, 1, farbe="#0aac23", farbe_unter="#257de0", farbe_ueber="#dc3c3d")
    a.darstellung["pegel"] = Darstellung(stufe=0.5, toleranzband=band)
    k = karte(a, "K", "pegel", None)
    im_band = np.abs(werte - ziel) <= 1
    assert {farbe_von(k, i) for i in np.flatnonzero(im_band)} == {"#0aac23"}
    assert {farbe_von(k, i) for i in np.flatnonzero(werte > ziel + 1)} == {"#dc3c3d"}
    assert f"{100 * im_band.mean():.0f} % im Toleranzband" in k.statistik
    # In der Legende bleiben nur Stufen, die es noch gibt
    texte = [text for _, text in k.stufen]
    assert [farbe for farbe, _ in k.stufen[-3:]] == ["#0aac23", "#257de0", "#dc3c3d"]
    assert len(texte) <= 5  # hoechstens zwei Stufen, durch die eine Grenze laeuft


def test_farbskala(f, monkeypatch):
    Benutzerdatenbank().speichere_farbskala(
        Farbskala("Ampel", ["#dc3c3d", "#fbb315", "#0aac23"], [60, 80, 90, 120], stufig=True)
    )

    def turbo(d):
        d.skala.setCurrentIndex(d.skala.findData("turbo"))
        d.standard.setChecked(True)

    bedient(monkeypatch, turbo)
    f._stelle_farben_ein()
    assert [p.farbskala for p in f.staende()] == ["turbo", "turbo"]
    assert Benutzerdatenbank().standardfarbskala == "turbo" and not f.projekt.darstellung

    def ampel(d):
        assert d.skala.currentData() == "turbo"
        d.skala.setCurrentIndex(d.skala.findData("Ampel"))
        assert not d.stufe.isEnabled() and not d.standard.isEnabled()

    bedient(monkeypatch, ampel)
    f._stelle_farben_ein()
    for p in f.staende():
        assert p.farbskala == "turbo" and p.darstellung["pegel"].farbskala == "Ampel"
        assert "Ampel" in p.farbskalen
    # Die Karte nimmt die Farben der Skala
    k = karte(f.projekt, "K", "pegel", None)
    werte = f.projekt.kartenwerte("K")
    erwartet = np.array(["#dc3c3d", "#fbb315", "#0aac23"])[np.digitize(werte, [80, 90])]
    assert [farbe_von(k, i) for i in range(len(werte))] == erwartet.tolist()


def test_widerspruch_haelt_den_dialog_offen(f, monkeypatch):
    def bediene(d):
        d.fest.setChecked(True)
        d.von.setValue(100)
        d.bis.setValue(90)

    bedient(monkeypatch, bediene)
    f._stelle_farben_ein()
    assert "ueber dem unteren" in f.meldungen[0] and not f.projekt.darstellung


def test_dialog_zeigt_das_gespeicherte(f):
    band = Toleranzband(92, 3, 1, farbe="#123456", farbe_unter="#257de0", farbe_ueber="#dc3c3d")
    gespeichert = Darstellung(2.0, 80, 96, True, band, 0.5)
    f.projekt.darstellung["pegel"] = gespeichert
    dialog = Farbdialog(f.projekt, "pegel", lambda _: None)
    assert dialog.darstellung() == gespeichert
    assert dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
