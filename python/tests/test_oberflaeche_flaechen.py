# SPDX-License-Identifier: GPL-3.0-or-later
"""Parkett und Rang gemeinsam: rechnen, Karte, Ablesen und Nachfuehren."""

import os
import time
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkRenderWindow  # noqa: E402

from raumakustik.oberflaeche import fenster  # noqa: E402
from raumakustik.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from raumakustik.oberflaeche.karte import gemeinsame_grenzen, karte, zugehoerige  # noqa: E402
from raumakustik.oberflaeche.rechnung import empfangsradius_m  # noqa: E402
from raumakustik.oberflaeche.szene import Szene  # noqa: E402


def gerechnet():
    p = beispielprojekt()
    for name in p.publikum:
        p.berechne(f"D: {name}", "direktschall", name)
    return p


def test_rang_liegt_auf_der_platte():
    p = beispielprojekt()
    rang = p.publikum["Rang"]
    boden = [f for f in p.raum.flaechen if f.material.name == "Publikum" and f.ecken_m[0][2] > 1]
    abstand = np.min([f.entfernung_m(rang.zellen_m.mean(axis=1)) for f in boden], axis=0)
    np.testing.assert_allclose(abstand, 0, atol=1e-9)
    assert p.raum.enthaelt(rang.punkte_m).all() and empfangsradius_m(p, "Rang") > 0.5


def test_gemeinsame_karte():
    p = gerechnet()
    assert zugehoerige(p, "D: Rang") == ["D: Rang", "D: Parkett"]
    a, b = p.kartenwerte("D: Parkett"), p.kartenwerte("D: Rang")
    k = karte(p, "D: Parkett", "pegel", None, mit=["D: Rang"])
    np.testing.assert_array_equal(k.werte, np.concatenate([a, b]))
    assert len(k.zellen_m) == len(k.farben) == len(k.punkte_m) == len(a) + len(b)
    assert sum(k.anteile) == pytest.approx(1)
    assert "\nParkett: Mittel" in k.statistik and "\nRang: Mittel" in k.statistik
    von, bis = gemeinsame_grenzen([p], "D: Parkett", "pegel", None, 1.0)
    assert von <= k.werte.min() and bis >= k.werte.max()
    # Andere Verfahren und Veraltetes gehoeren nicht dazu
    p.berechne("R", "reflexionen", "Rang")
    assert zugehoerige(p, "R") == ["R"]
    p.publikum["Rang"] = p.publikum["Parkett"]
    assert zugehoerige(p, "D: Parkett") == ["D: Parkett"]
    assert zugehoerige(p, "D: Parkett", auch_veraltete=True)[1:] == ["D: Rang"]


def test_ablesen_auf_beiden_flaechen():
    p, szene, grafik = beispielprojekt(), Szene(), vtkRenderWindow()
    grafik.SetSize(800, 600)
    grafik.AddRenderer(szene.bild)
    p.raum = None  # freie Sicht
    for name in p.publikum:
        p.berechne(f"D: {name}", "direktschall", name)
    szene.zeige(p)
    k = karte(p, "D: Parkett", "pegel", None, mit=["D: Rang"])
    szene.zeige_karte(k.zellen_m, k.farben, np.ones(len(k.werte), dtype=bool))
    n = len(p.publikum["Parkett"].punkte_m)

    def nummer(nr):
        """Zelle unter der Mitte der Zelle nr, senkrecht von oben gesehen."""
        ort = szene._zellen[nr].mean(axis=0)
        szene.strahl = lambda *_: (ort + [0, 0, 10], np.array([0.0, 0.0, -1.0]))
        return szene.zelle(0, 0, 4 / 3)

    assert [nummer(i) for i in (0, 50, n, n + 20)] == [
        0,
        50,
        n,
        n + 20,
    ]
    # Unter dem Rang verdeckt er das Parkett
    unter = int(np.argmax(szene._zellen[:n].mean(axis=1)[:, 0]))
    assert nummer(unter) >= n


@pytest.fixture
def f(monkeypatch):
    app = QApplication.instance() or QApplication([])
    f = fenster.Fenster(beispielprojekt())
    f.meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: f.meldungen.append(text))
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def warte(solange):
    ende = time.monotonic() + 60
    while solange():
        assert time.monotonic() < ende
        QApplication.instance().processEvents()
        time.sleep(0.005)


def test_alle_flaechen_rechnen_und_nachfuehren(f, monkeypatch):
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    f.ort.setCurrentText("Alle Publikumsflächen")
    f.rechne()
    warte(lambda: f.rechnung is not None)
    p, namen = f.projekt, ["Direktschall: Parkett", "Direktschall: Rang"]
    assert list(p.ergebnisse) == namen and not f.meldungen
    anzahl = sum(len(p.kartenwerte(n)) for n in namen)
    assert len(f._bild.werte) == anzahl and "Rang: Mittel" in f.beschriftung.text()
    # Beim Ziehen folgen beide, auch als Vorschau
    monkeypatch.setattr(fenster, "RUHE_MS", 1)
    f._je_platz_s = 1.0
    neu = replace(p.quellen["Links"], position_m=(5, 3, 4.5))
    f._setze_objekt("quelle", "Links", neu, "x")
    assert f._vorschau and "Rang: Mittel" in f.beschriftung.text()
    assert 0 < len(f._bild.werte) < anzahl
    warte(lambda: f._vorschau)
    assert all(p.ist_aktuell(n) for n in namen) and len(f._bild.werte) == anzahl
