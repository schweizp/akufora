# SPDX-License-Identifier: GPL-3.0-or-later
"""Symbole: vollstaendig, einheitlich gezeichnet und in den Farben des Farbschemas."""

import re

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QSize
from PySide6.QtGui import QAction, QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from akufora.oberflaeche import bauen, startseite, symbole
from akufora.oberflaeche.beispiel import beispielprojekt
from akufora.oberflaeche.fenster import Fenster

DATEIEN = sorted(symbole.ORDNER.glob("*.svg"))


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app):
    f = Fenster(beispielprojekt())
    yield f
    f.geaendert = False
    f.close()


def _farbe(bild: QIcon, modus=QIcon.Mode.Normal, stand=QIcon.State.Off) -> str:
    """Farbe des deckendsten Bildpunkts."""
    b = bild.pixmap(QSize(32, 32), 1.0, modus, stand).toImage()
    punkte = (b.pixelColor(x, y) for x in range(b.width()) for y in range(b.height()))
    return max(punkte, key=QColor.alpha).name()


@pytest.mark.parametrize("datei", DATEIEN, ids=lambda d: d.stem)
def test_einheitlich_gezeichnet(app, datei):
    svg = datei.read_text(encoding="utf-8")
    assert "GPL-3.0-or-later" in svg
    assert 'viewBox="0 0 24 24"' in svg and 'stroke-width="1.5"' in svg
    assert set(re.findall(r'(?:fill|stroke)="([^"]*)"', svg)) <= {"none", "currentColor"}
    assert _farbe(symbole._symbol(datei.stem, "#123456", "#777777", "#ffffff")) == "#123456"


def test_jede_zeichnung_wird_benutzt(fenster):
    benutzt = {*symbole.BEFEHLE.values(), *symbole.ZWEIGE.values(), *bauen.ARTEN}
    benutzt |= {*startseite.SYMBOLE.values(), *(name for _, name in fenster._bebildert)}
    benutzt |= {"rechnen", "abbrechen", "warnung"}
    assert benutzt == {d.stem for d in DATEIEN}


def test_befehle_heissen_wie_im_fenster(fenster):
    """Wer einen Befehl umbenennt, verliert sonst unbemerkt sein Symbol."""
    texte = {
        a.text().replace("&", "").removesuffix(" …")
        for a in fenster.findChildren(QAction)
        if not a.icon().isNull()
    }
    assert set(symbole.BEFEHLE) <= texte
    assert all(a.icon().isNull() for a in fenster.menuBar().actions())  # verdeckte dort den Text


def test_farben_folgen_dem_farbschema(app, fenster):
    vorher = app.palette()
    dunkel = QPalette(vorher)
    dunkel.setColor(QPalette.ColorRole.WindowText, QColor("#f0f0f0"))
    try:
        app.setPalette(dunkel)
        app.processEvents()
        for bild in (fenster.speichern, fenster.knopf, fenster.startseite.knoepfe["saal"]):
            assert _farbe(bild.icon()) == "#f0f0f0"
        assert _farbe(fenster.baum.topLevelItem(0).icon(0)) == "#f0f0f0"
    finally:
        app.setPalette(vorher)


def test_eingeschaltet_nur_am_schalter_anders(app, monkeypatch):
    """Aufgeklappte Zweige und angehakte Eintraege behalten die Schriftfarbe."""
    monkeypatch.setattr(symbole, "_stil", lambda: "windows11")
    schrift = app.palette().color(QPalette.ColorRole.WindowText)
    assert schrift.lightnessF() < 0.5  # ohne Bildschirm immer das helle Schema
    modus, stand = QIcon.Mode, QIcon.State
    normal, schalter = symbole.symbol("raster"), symbole.symbol("raster", schalter=True)
    for bild, m, s, farbe in (
        (normal, modus.Normal, stand.On, schrift.name()),
        (normal, modus.Selected, stand.Off, schrift.name()),
        (schalter, modus.Normal, stand.Off, schrift.name()),
        (schalter, modus.Normal, stand.On, "#ffffff"),
    ):
        assert _farbe(bild, m, s) == farbe


def test_schalter_behaelt_sein_symbol(fenster):
    fenster.projekt.raum = None  # sonst fragt der Baumodus, ob er das Modell ersetzen soll
    for modus in ("bauen", "rechnen"):
        fenster.setze_modus(modus)
        for name, bild in (("bauen", "baumodus"), ("rechnen", "akustikmodus")):
            knopf = fenster.leiste.widgetForAction(fenster.modi[name])
            assert knopf.icon().cacheKey() == symbole.symbol(bild, schalter=True).cacheKey()


def test_projektbaum_warnt_nicht_nur_mit_farbe(fenster):
    fenster.projekt.punkte_m["Draussen"] = (99.0, 0.0, 1.2)
    fenster._fuelle_baum()
    eintrag = fenster._suche_eintrag("platz", "Draussen")
    warnung, platz = symbole.symbol("warnung"), symbole.symbol("hoerplatz")
    assert eintrag.icon(0).cacheKey() == warnung.cacheKey() != platz.cacheKey()


def test_knopf_wechselt_beim_rechnen(fenster):
    for laeuft, name in ((True, "abbrechen"), (False, "rechnen")):
        fenster._zeige_lauf(laeuft)
        assert fenster.knopf.icon().cacheKey() == symbole.symbol(name).cacheKey()
