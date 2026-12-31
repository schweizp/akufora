# SPDX-License-Identifier: GPL-3.0-or-later
"""Karte umschalten, Erklaerungen, Rechtsklick im Projektbaum: neu berechnen und einfuegen."""

import os
import re
import time
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QTextDocument  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Publikumsflaeche, Quelle  # noqa: E402
from akufora.geometrie import Material, Raum, quader  # noqa: E402
from akufora.groessen import GROESSEN  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten, erklaerungen, verfahrensbild  # noqa: E402
from akufora.oberflaeche.fenster import VERFAHREN, Fenster  # noqa: E402
from akufora.oberflaeche.klartext import Beschriftung  # noqa: E402
from akufora.oberflaeche.warten import Wartefenster, warte_auf  # noqa: E402


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster()
    f._setze_raum(bearbeiten.rechtecksaal(12, 8, 5))
    p = f.projekt
    p.quellen = {"PA": Quelle((1, 4, 3), 100)}
    p.punkte_m = {"A": (6, 4, 1.2), "B": (10, 2, 1.2)}
    p.publikum = {"Parkett": Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)], 2.0)}
    angaben = {"strahlen": 500, "radius_m": 1.0, "mit_pendelwegen": False}
    p.berechne("Karte", "energie_zeit_kurve", flaeche="Parkett", **angaben)
    p.berechne("Plaetze", "energie_zeit_kurve", **angaben)
    p.berechne("Direkt", "direktschall", flaeche="Parkett")
    f._zeige_projekt()
    f.zeige_ergebnis("Karte")
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()


def warte(app, f):
    ende = time.monotonic() + 60
    while f.rechnung is not None or f._warteschlange:
        assert time.monotonic() < ende, "Rechnung wird nicht fertig"
        app.processEvents()
        time.sleep(0.02)


def zweig(f, titel):
    zweige = (f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount()))
    return next(z for z in zweige if z.text(0) == titel)


def texte(gruppen):
    return [a.text().replace("&", "") for gruppe in gruppen for a in gruppe]


def test_umschalten_meldet_sich_sofort_und_zeichnet_dann_einmal(app, f, monkeypatch):
    vorher, gezeichnet = f._bild, []
    echt = f._zeichne_karte_neu
    monkeypatch.setattr(f, "_zeichne_karte_neu", lambda: gezeichnet.append(1) or echt())
    f.groesse.setCurrentIndex(f.groesse.findData("edt"))
    f.groesse.setCurrentIndex(f.groesse.findData("c80"))
    assert f.beschriftung.text() == "C80 wird berechnet …" == f.statusBar().currentMessage()
    assert f._groessentext.text() == erklaerungen.KENNGROESSEN["c80"].text
    assert "bold" in f.beschriftung.styleSheet()
    assert f._bild is vorher and not gezeichnet
    ende = time.monotonic() + 20
    while f._bild is vorher and time.monotonic() < ende:
        app.processEvents()
    assert len(gezeichnet) == 1 and f.beschriftung.text().split("\n")[1].startswith("C80")
    assert not f.statusBar().currentMessage() and QApplication.overrideCursor() is None
    assert not f.beschriftung.styleSheet()


def test_unmoegliche_groesse_wird_gar_nicht_erst_gerechnet(app, f, monkeypatch):
    from akufora import projekt

    p = f.projekt
    p.quellen["Zweite"] = Quelle((1, 2, 3), 100)
    e = p.ergebnisse["Karte"]
    eingabe = p.pruefsumme(e.flaeche or None, e.schnitt or None)
    p.ergebnisse["Karte"] = replace(e, eingabe=eingabe, auswertung=None)
    gerechnet = []
    echt = projekt.werte_aus
    monkeypatch.setattr(projekt, "werte_aus", lambda d: gerechnet.append(1) or echt(d))
    f.groesse.setCurrentIndex(f.groesse.findData("g"))
    assert "eingeschaltet sind 2" in f.beschriftung.text() and not gerechnet
    assert not f._kartentakt.isActive() and not f.beschriftung.styleSheet()
    # Ergebnis aus einer aelteren Datei: einmal nachgeholt, danach nicht mehr
    for groesse in ("c80", "sti", "t30"):
        f.groesse.setCurrentIndex(f.groesse.findData(groesse))
        f._zeichne_karte()
        assert f._bild is not None
    assert len(gerechnet) == 1


def test_zu_allem_gibt_es_eine_erklaerung(app, f):
    assert set(erklaerungen.KENNGROESSEN) == set(GROESSEN)
    assert set(erklaerungen.VERFAHREN) == set(VERFAHREN)
    for nr in range(f.groesse.count()):
        assert f.groesse.itemData(nr, Qt.ItemDataRole.ToolTipRole)
    for nr in range(f.verfahren.count()):
        f.verfahren.setCurrentIndex(nr)
        wahl = f.verfahren.currentData()
        aussage = erklaerungen.VERFAHREN[wahl][1] if wahl != "alle" else "nacheinander"
        assert aussage in f._erklaerung.text()
    f.zeige_ergebnis("Plaetze")
    kopf = f.tafel.horizontalHeaderItem
    hinweise = [kopf(j).toolTip() for j in range(f.tafel.columnCount())]
    assert not hinweise[0] and all(hinweise[1:]) and "Sprache" in hinweise[-1]
    f._zeige_kenngroessen()
    nachlesen = f._kenngroessen.text.toPlainText()
    assert all(e.titel in nachlesen for e in erklaerungen.KENNGROESSEN.values())
    assert all(name in nachlesen for name in VERFAHREN.values())
    # Jedes Verfahren hat sein Bild, und jedes Bild im Text gibt es auch
    assert set(erklaerungen.ZUM_BILD) == set(verfahrensbild.INHALT) == set(VERFAHREN)
    dokument = f._kenngroessen.text.document()
    bilder = re.findall(r'<img src="(\w+)" width="(\d+)"', dokument.toHtml())
    assert {name for name, _ in bilder} == {"saal", "legende", *VERFAHREN}
    for name, breite in bilder:
        bild = dokument.resource(QTextDocument.ResourceType.ImageResource, QUrl(name))
        assert bild.width() == pytest.approx(int(breite) * f.devicePixelRatioF(), abs=1)
    f._kenngroessen.close()


def test_rechtsklick_auf_ergebnis_rechnet_es_mit_seinen_einstellungen_neu(app, f):
    ergebnisse = zweig(f, "Ergebnisse")
    assert len(f._baummenue(ergebnisse.child(0))[0]) == 3 and len(f._baummenue(ergebnisse)[0]) == 2
    assert not f.neu_veraltete.isEnabled() and f.neu_alle.isEnabled()
    f.live.setChecked(False)
    f._setze_objekt("quelle", "PA", Quelle((1, 4, 3), 106), "pegel")
    p = f.projekt
    assert f._veraltete() == ["Karte", "Plaetze", "Direkt"] and f.neu_veraltete.isEnabled()
    assert "Rechtsklick" in zweig(f, "Ergebnisse").child(0).toolTip(0)
    f.zeige_ergebnis("Karte")
    f.neu_gezeigtes.trigger()
    assert not f.neu_alle.isEnabled()  # solange gerechnet wird
    warte(app, f)
    assert f._veraltete() == ["Plaetze", "Direkt"]
    angaben = p.ergebnisse["Karte"].angaben
    assert angaben["strahlen"] == 500 and angaben["mit_pendelwegen"] is False
    assert p.ergebnisse["Karte"].flaeche == "Parkett"
    alt = p.ergebnisse["Karte"]
    f.neu_veraltete.trigger()
    warte(app, f)
    assert not f._veraltete() and p.ergebnisse["Karte"] is alt
    f.neu_alle.trigger()
    warte(app, f)
    assert p.ergebnisse["Karte"] is not alt and not f._veraltete()


def test_nicht_mehr_rechenbares_wird_genannt_und_bleibt(app, f, monkeypatch):
    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: meldungen.append(a[2]))
    p = f.projekt
    p.publikum = {}
    f._zeige_projekt()
    alt = p.ergebnisse["Karte"]
    f._rechne_alle_neu()
    assert "„Karte“" in meldungen[0] and "„Parkett“ gibt es" in meldungen[0]
    assert "Plaetze" not in meldungen[0]
    warte(app, f)
    assert p.ergebnisse["Karte"] is alt and p.ist_aktuell("Plaetze")
    p.stumm = {"PA"}
    f._rechne_alle_neu()
    assert "stumm" in meldungen[1] and f.rechnung is None


def test_rechtsklick_auf_ueberschrift_fuegt_ein(f):
    def bietet(titel):
        return texte(f._baummenue(zweig(f, titel)))

    assert bietet("Lautsprecher")[:3] == ["Lautsprecher", "Line-Array …", "Sub-Array …"]
    assert bietet("Lautsprecher")[-3:] == [
        "Alle Lautsprecher einschalten",
        "Delays vorschlagen …",
        "Ausrichtung vorschlagen …",
    ]
    assert bietet("Hörplätze") == ["Hörplatz"] and bietet("Publikumsflächen")
    assert len(bietet("Schnittebenen")) == 2
    assert bietet("Raum")[-2:] == ["Flächen umgruppieren …", "Temperatur und Feuchte …"]
    assert bietet("Materialien") == ["Flächen umgruppieren …"] and f._baummenue(None) == []
    f._baummenue(zweig(f, "Lautsprecher"))[0][0].trigger()
    f._baummenue(zweig(f, "Hörplätze"))[0][0].trigger()
    assert len(f.projekt.quellen) == 2 and len(f.projekt.punkte_m) == 3


def test_warten_zeigt_sich_und_reicht_ergebnis_und_fehler_durch(app, f, monkeypatch):
    gesehen = []

    def langsam(wert):
        for _ in range(40):
            time.sleep(0.01)
        if wert is None:
            raise OSError("kaputt")
        return wert

    def schau():
        fenster = QApplication.activeModalWidget()
        if isinstance(fenster, Wartefenster):
            fenster.reject()  # Escape
            fenster.close()
            gesehen.append((fenster.isVisible(), fenster.text.text()))

    takt = QTimer(interval=20)
    takt.timeout.connect(schau)
    takt.start()
    assert warte_auf(f, "Box wird gelesen: a.csv", langsam, 7) == 7
    assert gesehen and all(da and "a.csv" in text for da, text in gesehen)
    assert QApplication.activeModalWidget() is None and QApplication.overrideCursor() is None
    with pytest.raises(OSError, match="kaputt"):
        warte_auf(f, "Box", langsam, None)
    gesehen.clear()
    assert warte_auf(f, "Box", abs, -3) == 3 and not gesehen  # Schnelles blitzt nicht auf


def test_kein_wartezeiger_unter_macos(f, monkeypatch):
    """Qt stuerzt dort dabei ab."""
    zeiger = []
    echt = QApplication.setOverrideCursor
    monkeypatch.setattr(QApplication, "setOverrideCursor", lambda z: zeiger.append(z) or echt(z))
    monkeypatch.setattr("akufora.oberflaeche.warten.sys.platform", "darwin")
    f._zeichne_karte()
    warte_auf(f, "Box", abs, 1)
    assert not zeiger
    monkeypatch.setattr("akufora.oberflaeche.warten.sys.platform", "win32")
    f._zeichne_karte()
    assert len(zeiger) == 1 and QApplication.overrideCursor() is None


def test_import_eines_lautsprechers_meldet_was_er_liest(f, monkeypatch):
    texte = []

    def merke(eltern, text, aufgabe, *werte, **angaben):
        texte.append(text)
        raise OSError("weiter nicht noetig")

    monkeypatch.setattr("akufora.oberflaeche.fenster.warte_auf", merke)
    monkeypatch.setattr(QMessageBox, "warning", lambda *_: None)
    f.importiere_box("ordner/Box 12.csv", "PA")
    f.importiere_modell("ordner/Saal.glb")
    assert "Lautsprecherdaten" in texte[0] and "Box 12.csv" in texte[0] and "Saal.glb" in texte[1]


def test_hinweis_auf_ungleichmaessigen_nachhall(f):
    p, hinweis = f.projekt, "Ungleichmäßiger Nachhall"

    def verfahren(name):
        f.verfahren.setCurrentIndex(f.verfahren.findData(name))
        return f._erklaerung.text()

    gleich = quader(12, 8, 5, Material("Putz", 0.2, streugrad=0.1))
    decke = Material("Akustikdecke", 0.9, streugrad=0.1)
    ungleich = Raum(
        [
            replace(x, material=decke)
            if x.normale[2] < -0.5
            else replace(x, material=Material("Beton", 0.05, streugrad=0.1))
            for x in gleich.flaechen
        ]
    )
    f._setze_raum(gleich)
    assert hinweis not in verfahren("energie_zeit_kurve")
    f._setze_raum(ungleich)
    for name in ("energie_zeit_kurve", "impulsantwort", "alle"):
        assert hinweis in verfahren(name) and "vor allem die Decke" in verfahren(name)
    for name in ("direktschall", "reflexionen", "wellen"):
        assert hinweis not in verfahren(name)

    angaben = {"strahlen": 2000, "radius_m": 1.0, "mit_pendelwegen": False}
    p.berechne("Karte", "energie_zeit_kurve", flaeche="Parkett", **angaben)
    p.berechne("Plaetze", "energie_zeit_kurve", **angaben)
    f._zeige_projekt()
    f.zeige_ergebnis("Karte")
    for groesse, erwartet in (("t30", True), ("edt", True), ("pegel", False)):
        f.groesse.setCurrentIndex(f.groesse.findData(groesse))
        f._zeichne_karte()
        assert (hinweis in f.beschriftung.text()) == erwartet
    f.zeige_ergebnis("Plaetze")
    assert "nach Eyring" in f.beschriftung.text()


def eigenschaften(f):
    return {n: feld.text() for n, feld in f.eigenschaften.felder.items()}


def test_eigenschaften_nennen_groesse_und_rechenzeit(f, tmp_path):
    f.waehle()
    zeilen = eigenschaften(f)
    assert zeilen["verfahren"] == VERFAHREN["energie_zeit_kurve"]
    assert zeilen["ort"] == "Parkett, 42 Plätze" and zeilen["genauigkeit"] == "500 Strahlen"
    assert re.fullmatch(r"weniger als 1 s|\d+ s", zeilen["rechenzeit"])
    assert "MB" in zeilen["groesse"]
    muster = r"\d\d\.\d\d\.20\d\d, \d\d:\d\d:\d\d Uhr, Version .+"
    assert re.fullmatch(muster, zeilen["gerechnet"])

    f.waehle("platz", "A")
    assert "rechenzeit" not in f.eigenschaften.felder
    f.baum.setCurrentItem(f._suche_eintrag("ergebnis", "Direkt"))
    assert eigenschaften(f)["verfahren"] == VERFAHREN["direktschall"]
    assert "strahlen" not in f.eigenschaften.felder
    assert "MB" in f._suche_eintrag("ergebnis", "Karte").toolTip(0)


def test_ueberschrift_ergebnisse_zaehlt_alle_varianten(f, tmp_path):
    p = f.projekt
    p.varianten.append(p.variante("Leiser"))
    p.varianten[0].berechne("Direkt", "direktschall", flaeche="Parkett")
    zeiten = {"Karte": 90.0, "Plaetze": 30.0, "Direkt": None}
    p.ergebnisse = {n: replace(e, rechenzeit_s=zeiten[n]) for n, e in p.ergebnisse.items()}
    f._zeige_projekt()
    f.baum.setCurrentItem(zweig(f, "Ergebnisse"))
    zeilen = eigenschaften(f)
    assert zeilen["anzahl"] == "4" and zeilen["rechenzeit"] == "2 min 0 s, 1 ohne Angabe"
    assert zeilen["datei"] == "noch nicht gespeichert"
    assert zeilen["groesste"].splitlines()[0].endswith(f": Karte ({p.name})")
    assert not f.loeschen.isEnabled()  # Entf darf hier kein Ergebnis treffen

    f.speichere(tmp_path / "saal.akufora")
    f.baum.setCurrentItem(zweig(f, "Ergebnisse"))
    assert "MB" in eigenschaften(f)["datei"] and "beim" not in eigenschaften(f)["datei"]
    f.geaendert = True
    f._zeige_auswahl()
    assert eigenschaften(f)["datei"].endswith("beim letzten Speichern")


def test_ueberschrift_ohne_ergebnisse(f):
    f.projekt.ergebnisse.clear()
    f._zeige_projekt()
    f.baum.setCurrentItem(zweig(f, "Ergebnisse"))
    assert not f.eigenschaften.felder


def test_projekt_ohne_rohdaten_im_fenster(f, monkeypatch, tmp_path):
    p = f.projekt
    p.berechne("IR", "impulsantwort", flaeche="Parkett", strahlen=500, radius_m=1.0, f_max_hz=50)
    p.exportiere(tmp_path / "klein.akufora", mit_rohdaten=False)
    assert f.lade(tmp_path / "klein.akufora")
    f.zeige_ergebnis("Karte")
    for groesse in ("pegel", "t30", "sti"):
        f.groesse.setCurrentIndex(f.groesse.findData(groesse))
        f._zeichne_karte_neu()
        assert not f.projekt.ergebnisse["Karte"].mit_rohdaten
    f.waehle()
    hinweise = [w.text() for w in f.eigenschaften.widget().findChildren(Beschriftung)]
    assert any("ohne die Rohdaten der Flächen" in t for t in hinweise)
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    f._exportiere_wav()
    assert "ohne die Rohdaten" in meldungen[0]
    assert "energie_zeit_kurve" not in ausgabe.bildarten(f.projekt, "Karte")
    assert "energie_zeit_kurve" in ausgabe.bildarten(f.projekt, "Plaetze")
