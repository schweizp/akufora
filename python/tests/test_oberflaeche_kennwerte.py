# SPDX-License-Identifier: GPL-3.0-or-later
"""Kennwerte und Boden einer Publikumsflaeche nach einem Klick."""

import os
from dataclasses import replace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.karte import flaechenwerte  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402

ECKEN = [(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)]


def zahl(wert, stellen):
    return f"{wert:.{stellen}f}".replace(".", ",").replace("-", "−")


def saal():
    p = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    p.publikum["Parkett"] = Publikumsflaeche(ECKEN)
    p.berechne("K", "direktschall", "Parkett")
    return p


def test_werte_je_ergebnis():
    p = beispielprojekt()
    p.berechne("Direkt", "direktschall", "Rang")
    p.berechne("Parkett", "direktschall", "Parkett")
    p.berechne("Hall", flaeche="Rang", strahlen=2000)
    alle = flaechenwerte(p, "Rang")
    assert list(alle) == ["Direkt", "Hall"] and len(alle["Direkt"]) == 1
    w = p.kartenwerte("Direkt")
    assert alle["Direkt"][0][1:] == (
        zahl(w.mean(), 1),
        f"{zahl(w.min(), 1)} bis {zahl(w.max(), 1)}",
    )
    zeilen = {name.split()[0]: mittel for name, mittel, _ in alle["Hall"]}
    assert list(zeilen) == ["Summenpegel", "T30", "EDT", "C80", "D50", "STI"]
    for name, groesse, stellen in (("C80", "c80", 1), ("STI", "sti", 2)):
        assert zeilen[name] == zahl(np.nanmean(p.kartenwerte("Hall", groesse)), stellen)
    p.quellen["Links"] = Quelle((5, 2, 4), 90)
    assert flaechenwerte(p, "Rang") == {"Direkt": None, "Hall": None}


def test_unterschied_zur_variante():
    a = saal()
    b = a.variante("B")
    assert "(" not in flaechenwerte(a, "Parkett", b)["K"][0][1]  # dort nicht gerechnet
    b.quellen["PA"] = replace(b.quellen["PA"], verstaerkung_db=3)
    b.berechne("K", "direktschall", "Parkett")
    assert flaechenwerte(b, "Parkett", a)["K"][0][1].endswith(" (+3,0)")


def test_boden_unter_dem_publikum():
    p = beispielprojekt()
    for flaeche in p.publikum.values():
        assert bearbeiten.boden_unter(p.raum, flaeche) == ["Publikum"]
    halb = Publikumsflaeche([(5.5, 3, 0), (9.5, 3, 0), (9.5, 13, 0), (5.5, 13, 0)])
    assert bearbeiten.boden_unter(p.raum, halb) == ["Publikum", "Parkett"]
    schwebt = Publikumsflaeche([(7, 3, 2), (9, 3, 2), (9, 13, 2), (7, 13, 2)])
    assert bearbeiten.boden_unter(p.raum, schwebt) == [] == bearbeiten.boden_unter(None, halb)


def test_klick_auf_parkett_und_rang():
    p, s = beispielprojekt(), Szene()
    s.zeige(p)
    s.blicke("schraeg")

    def klick(ort):
        return s.treffer(*s.bildlage([ort], 1.5)[0], 1.5)

    auf_dem_rang = (20.5, 0, 3.8 + 2.5 / 6)
    assert klick((8, -3.5, 0)) == ("flaeche", "Parkett")
    assert klick(auf_dem_rang) == ("flaeche", "Rang")
    s.auswahl = ("flaeche", "Rang")
    assert klick(auf_dem_rang) == ("schicht", "Publikum")
    assert klick((8, -3.5, 0)) == ("flaeche", "Parkett")
    assert klick((6, -7, 0)) == ("schicht", "Parkett")  # neben dem Publikum


def test_im_fenster(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(fenster, "SCHRITT_S", 60)  # keine Vorschau, auch auf langsamen Rechnern
    p = saal()
    p.raum = bearbeiten.rechtecksaal(14, 8, 6)
    p.berechne("K", "direktschall", "Parkett")
    f = fenster.Fenster(p)

    def texte():
        return [t.text() for t in f.eigenschaften.widget().findChildren(QLabel)]

    f.waehle("flaeche", "Parkett")
    mittel = p.kartenwerte("K").mean()
    assert "Boden (α = 0,10)" in texte()  # Platzhalter
    assert "K" in texte() and zahl(mittel, 1) in texte()
    # Der Direktschall folgt, die Anzeige auch
    f._setze_objekt("quelle", "PA", Quelle((0, 4, 4), 106), "pegel")
    assert zahl(mittel + 6, 1) in texte()
    f.lege_variante_an("B")
    f.projekt.berechne("K", "direktschall", "Parkett")
    f._setze_objekt("quelle", "PA", Quelle((0, 4, 4), 104), "pegel")
    assert f"{zahl(mittel + 4, 1)} (−2,0)" in texte()
    f.vergleich.setCurrentIndex(f.vergleich.findData(None))
    assert zahl(mittel + 4, 1) in texte()
    f.live.setChecked(False)
    f._setze_objekt("quelle", "PA", Quelle((0, 4, 4), 100), "pegel")
    assert any("Veraltet" in t for t in texte())
    f.projekt.ergebnisse.clear()
    f._zeige_projekt()
    assert any("Noch keine Kennwerte" in t for t in texte())
    f.geaendert = False
    f.close()
    app.processEvents()
