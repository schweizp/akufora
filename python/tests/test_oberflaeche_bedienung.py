# SPDX-License-Identifier: GPL-3.0-or-later
"""Hinweise und Hilfen im Fenster: Startseite, was fehlt, was ausserhalb liegt, Pegel, Hilfe."""

import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QAction, QDesktopServices  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QDialog,
    QDockWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProxyStyle,
    QStyle,
    QTextEdit,
)

from akufora import Projekt, Publikumsflaeche, Quelle, __version__  # noqa: E402
from akufora.benutzerdatenbank import benutzerordner  # noqa: E402
from akufora.nullpunkt import raum_ab  # noqa: E402
from akufora.oberflaeche import bearbeiten, hilfe, merkliste  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.dialoge import Materialwahl  # noqa: E402
from akufora.oberflaeche.fenster import TRENNER_PX, Fenster, verbreitere_trenner  # noqa: E402
from akufora.oberflaeche.karte import tabelle  # noqa: E402


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster()
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()


def rote(f):
    zweige = [f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount())]
    texte = [z.child(i).text(0) for z in zweige for i in range(z.childCount())]
    return [t for t in texte if "außerhalb" in t]


def test_startseite_nur_bei_leerem_projekt(f, monkeypatch):
    assert f._mitte.currentWidget() is f.startseite
    monkeypatch.setattr(QDialog, "exec", lambda _: 1)
    f.startseite.knoepfe["saal"].click()
    assert f.projekt.raum is not None and f._mitte.currentWidget() is not f.startseite
    f._zurueck()
    assert f._mitte.currentWidget() is f.startseite
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Discard)
    f.startseite.knoepfe["beispiel"].click()
    assert f.projekt.name == "Beispielsaal" and f._mitte.currentWidget() is not f.startseite


def test_was_zum_rechnen_fehlt(app, f):
    def fehlt(*worte):
        text = f._erklaerung.text()
        return [w in text for w in ("ein Raum", "ein Lautsprecher", "ein Hörplatz", "stumm")] == [
            w in worte for w in ("raum", "box", "platz", "stumm")
        ]

    assert not f.knopf.isEnabled() and fehlt("raum", "box", "platz")
    f.verfahren.setCurrentIndex(f.verfahren.findData("direktschall"))
    assert not f.knopf.isEnabled() and fehlt("box", "platz")
    f._neuer_platz()
    f._neue_quelle()
    assert f.knopf.isEnabled() and fehlt()
    f.projekt.stumm = set(f.projekt.quellen)
    f._zeige_projekt()
    assert not f.knopf.isEnabled() and fehlt("box", "stumm")
    f.projekt.stumm = set()
    f.verfahren.setCurrentIndex(f.verfahren.findData("energie_zeit_kurve"))
    assert not f.knopf.isEnabled() and fehlt("raum")


def test_neue_objekte_liegen_nebeneinander(f):
    f._setze_raum(bearbeiten.rechtecksaal(20, 12, 6))
    for _ in range(4):
        f._neue_quelle()
        f._neuer_platz()
    p = f.projekt
    orte = np.array([*(q.position_m for q in p.quellen.values()), *p.punkte_m.values()])
    assert len(orte) == 8 and tuple(orte[0]) == (10, 6, 3) and p.raum.enthaelt(orte).all()
    weg = np.linalg.norm(orte[:, None, :2] - orte[None, :, :2], axis=2)
    assert weg[~np.eye(8, dtype=bool)].min() >= 1 - 1e-6
    # Ohne Raum in einer Reihe; ist alles belegt, bleibt der Ort im Raum
    assert bearbeiten.freier_ort(None, 2.0, [(0, 0, 1), (0, 1, 1)]) == (0, 2, 2)
    voll = [(x, y, 0) for x in range(3) for y in range(3)]
    assert bearbeiten.freier_ort(bearbeiten.rechtecksaal(2, 2, 2), 1.0, voll) == (1, 1, 1)


def test_zahl_ausserhalb():
    raum = bearbeiten.rechtecksaal(20, 12, 6)
    drin = [(1, 1, 1), (20, 6, 3), (0, 6, 3), (10, 12, 3), (10, 6, 6), (10, 6, 0)]  # auch Wand
    assert bearbeiten.zahl_ausserhalb(raum, drin) == 0
    assert bearbeiten.zahl_ausserhalb(raum, [*drin, (20.5, 6, 3), (10, 6, 7), (-1, 6, 3)]) == 3


def test_ausserhalb_des_raums(f, monkeypatch):
    f.setze_projekt(beispielprojekt())
    assert not rote(f) and "außerhalb" not in f._erklaerung.text()
    f.verschiebe_nullpunkt((0, -8))  # rechtecksaal beginnt bei y = 0
    f._setze_raum(raum_ab(bearbeiten.rechtecksaal(20, 12, 6), (0, 8)))
    # Parkett: 14 x 12 Plaetze ab (7,5; 2,5), davon liegen 13 x 10 im Raum
    assert "Parkett (38 von 168 Plätzen)" in f._erklaerung.text()
    assert {t.split(" (")[0] for t in rote(f)} == {"2 · Rechts", "Parkett", "Rang"}
    fragen, gerechnet = [], []
    antwort = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort)
    monkeypatch.setattr(f, "rechne", lambda: gerechnet.append(1))
    f.knopf.click()
    assert "Rechts" in fragen[0] and "Parkett (38 von 168 Plätzen)" in fragen[0] and not gerechnet
    antwort = QMessageBox.StandardButton.Yes
    f.knopf.click()
    # Der neue Saal hat blanken Boden, danach fragt das Fenster auch
    assert gerechnet and "Rechts" in fragen[1] and "blanken Boden" in fragen[2]
    # Zurueck im Raum gibt es weder Frage noch Markierung
    f._zurueck()
    f.knopf.click()
    assert len(fragen) == 3 and not rote(f)


def test_offene_huelle_und_gruppen(f):
    p = Projekt("x", raum=bearbeiten.rechtecksaal(20, 12, 6))
    p.gruppen["Subs"] = bearbeiten.sub_reihe(Quelle((0, 0, 0)), 4, 2.0, (2, 1, 0.5))
    p.publikum["Boden"] = Publikumsflaeche([(5, 1, 0), (15, 1, 0), (15, 11, 0), (5, 11, 0)])
    f.setze_projekt(p)
    assert "Subs (1 von 4 Boxen)" in f._erklaerung.text()  # y = 4, 2, 0 (Wand), -2
    p.raum = type(p.raum)(p.raum.flaechen[1:])
    f._zeige_projekt()
    assert not rote(f)


def test_pegel_ist_der_summenpegel(app, f):
    f._neue_quelle()
    feld = f.eigenschaften.felder["pegel"]
    # 94 dB je Terz; Komma oder Punkt haengt von der Systemsprache ab
    assert feld.value() == 105.7 and feld.suffix() == " dB(A)"
    feld.setValue(130)
    app.processEvents()
    name, q = next(iter(f.projekt.quellen.items()))
    assert f.eigenschaften.felder["pegel"].value() == 130
    f.projekt.punkte_m["1 m"] = tuple(np.add(q.position_m, (1, 0, 0)))
    f.projekt.berechne("d", "direktschall")
    assert tabelle(f.projekt, "d")[1][0][1] == "130,0" and name in f.projekt.quellen


def menue_mit_titel(fenster, titel):
    """Nicht ueber `QAction.menu`: PySide 6.11 gibt das Menue dann mit der Aktion frei."""
    return next(m for m in fenster.findChildren(QMenu) if m.title() == titel)


def test_hilfe(f, monkeypatch):
    adressen = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda u: adressen.append(u.toString()))
    menue = menue_mit_titel(f, "&Hilfe")
    eintraege = {a.text().replace("&", ""): a for a in menue.actions() if a.text()}
    eintraege["Anleitung (im Browser)"].trigger()
    eintraege["Praxistest und Rückmeldebogen (im Browser)"].trigger()
    assert adressen == [hilfe.dokument("oberflaeche"), hilfe.dokument("praxistest")]
    eintraege["Fehlerbericht zeigen"].trigger()
    assert len(adressen) == 2 and "keinen Fehlerbericht" in f.statusBar().currentMessage()
    benutzerordner().mkdir(parents=True, exist_ok=True)
    hilfe.fehlerbericht().write_text("x", encoding="utf-8")
    eintraege["Fehlerbericht zeigen"].trigger()
    assert adressen[2].endswith("fehlerbericht.txt")
    texte = []
    monkeypatch.setattr(QMessageBox, "exec", lambda m: texte.append(m.text()))
    eintraege["Über Akufora"].trigger()
    assert __version__ in texte[0] and "Rechenkern" in texte[0]


def test_speichern_wird_bestaetigt(f, tmp_path):
    pfad = tmp_path / "saal.akufora"
    f._neuer_platz()
    assert f.speichere(pfad)
    assert f.statusBar().currentMessage() == f"Gespeichert: {pfad}"


def test_menue_entsteht_ohne_umweg_ueber_die_aktion(app, monkeypatch):
    def geloescht(_):  # so scheiterte der Start unter macOS
        raise RuntimeError("Internal C++ object already deleted")

    with monkeypatch.context() as m:
        m.setattr(QAction, "menu", geloescht)
        fenster = Fenster()
    datei = menue_mit_titel(fenster, "&Datei")
    texte = [a.text() for a in datei.actions()]
    web, beispiel = "&Von der Web-Plattform öffnen …", "&Beispielsaal laden"
    assert texte[1:5] == ["&Öffnen …", "&Zuletzt geöffnet", web, beispiel]
    fenster.close()


def test_zuletzt_geoeffnet(f, monkeypatch, tmp_path):
    def eintraege():
        f._fuelle_zuletzt()
        return [a for a in f.zuletzt.actions() if a.text() and a.isEnabled()][:-1]

    assert eintraege() == []
    for nr in range(merkliste.HOECHSTENS + 2):
        assert f.speichere(tmp_path / f"Saal & {nr}.akufora")
    assert f.lade(tmp_path / "Saal & 5.akufora")
    assert len(eintraege()) == merkliste.HOECHSTENS
    erster, zweiter = eintraege()[:2]
    assert erster.text().startswith("Saal && 5") and zweiter.text().startswith("Saal && 9")
    zweiter.trigger()
    assert f.pfad.name == "Saal & 9.akufora"
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    fuenfter = eintraege()[1]
    (tmp_path / "Saal & 5.akufora").unlink()  # erst bei schon offenem Menue
    fuenfter.trigger()
    assert "gibt es nicht mehr" in meldungen[0] and f.pfad.name == "Saal & 9.akufora"
    assert not any("5" in a.text().split("  ")[0] for a in eintraege())
    f._fuelle_zuletzt()
    f.zuletzt.actions()[-1].trigger()
    assert eintraege() == []


def test_fehlende_dateien_stehen_nicht_unter_zuletzt(monkeypatch, tmp_path):
    pfade = [tmp_path / f"{nr}.akufora" for nr in range(merkliste.HOECHSTENS + 2)]
    for pfad in pfade:
        pfad.touch()
        merkliste.merke(pfad)
    for pfad in pfade[3:]:
        pfad.unlink()
    assert merkliste.zuletzt() == pfade[2::-1]
    pfade[5].touch()  # der Datentraeger ist wieder da
    assert merkliste.zuletzt() == [pfade[5], *pfade[2::-1]]

    def langsam(pfad):  # ein Netzlaufwerk, das nicht antwortet
        time.sleep(0.5 if pfad.name == "5.akufora" else 0)
        return True

    monkeypatch.setattr(merkliste, "WARTEZEIT_S", 0.1)
    monkeypatch.setattr(type(pfade[0]), "is_file", langsam)
    anfang = time.monotonic()
    assert pfade[5] not in merkliste.zuletzt() and time.monotonic() - anfang < 0.4


def test_grenzen_der_bereiche_sind_breit_genug_zum_anfassen(app):
    """Unter macOS sind sie 1 px breit, der Klick daneben drehte die 3D-Ansicht."""

    class Schmal(QProxyStyle):
        def pixelMetric(self, mass, option=None, teil=None):
            if mass == QStyle.PixelMetric.PM_DockWidgetSeparatorExtent:
                return 1
            return super().pixelMetric(mass, option, teil)

    fenster, schmal = QMainWindow(), Schmal()
    fenster.setStyle(schmal)
    stil = verbreitere_trenner(fenster)
    fenster.setCentralWidget(QTextEdit())
    dock = QDockWidget("Projekt")
    dock.setWidget(QTextEdit())
    fenster.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    fenster.resize(800, 500)
    fenster.show()
    app.processEvents()
    for versatz in range(TRENNER_PX):
        ort, breite = QPoint(dock.geometry().right() + 1 + versatz, 200), dock.width()
        assert fenster.childAt(ort) is None  # nichts liegt darueber
        griff, weg = fenster.windowHandle(), QPoint(30, 0)
        QTest.mousePress(griff, Qt.MouseButton.LeftButton, pos=ort)
        QTest.mouseMove(griff, ort + weg)
        QTest.mouseRelease(griff, Qt.MouseButton.LeftButton, pos=ort + weg)
        QTest.qWait(30)
        assert dock.width() == breite + 30
    assert verbreitere_trenner(fenster) is None and stil is not None  # jetzt breit genug
    fenster.close()


def test_merkliste_vertraegt_kaputte_datei():
    datei = benutzerordner() / "fenster.json"
    datei.parent.mkdir(parents=True)
    for inhalt in ("{", "[]", '{"zuletzt": 3, "lage": 4}', '{"lage": "xy", "bereiche": ""}'):
        datei.write_text(inhalt, encoding="utf-8")
        assert merkliste.zuletzt() == [] and merkliste.aufteilung() is None


def test_fensteraufteilung_bleibt(app):
    def baum(f):
        return next(d for d in f.findChildren(QDockWidget) if d.objectName() == "Projekt")

    erstes = Fenster()
    erstes.close()
    assert merkliste.aufteilung() is None  # nur im gestarteten Programm
    erstes = Fenster()
    erstes.stelle_aufteilung_her()
    erstes.resize(1111, 777)
    baum(erstes).hide()
    erstes.close()
    zweites = Fenster()
    zweites.stelle_aufteilung_her()
    breite = zweites.screen().availableGeometry().width()  # Qt begrenzt auf den Bildschirm
    assert baum(zweites).isHidden() and abs(zweites.width() - min(1111, breite)) <= 2
    zweites._setze_aufteilung_zurueck()
    assert not baum(zweites).isHidden()
    zweites.close()


def test_leere_materialsuche_gibt_hinweis(app):
    wahl = Materialwahl("Wand")
    wahl.liste.selectRow(0)
    assert wahl.eintrag is not None
    wahl.suche.setText("gibtesnicht")
    assert "Kein Material gefunden zu „gibtesnicht“" in wahl.herkunft.text()
    assert wahl.eintrag is None  # die ausgeblendete Zeile gilt nicht mehr
    wahl.suche.setText("vorhang")
    assert "Kein Material" not in wahl.herkunft.text()


def test_fortschritt_im_fenster(app, f):
    f.setze_projekt(beispielprojekt())
    f.genauigkeit.setCurrentIndex(1)
    f.rechne()
    f._takt.stop()
    gesehen, ende = [], time.monotonic() + 120
    while f.rechnung and time.monotonic() < ende:
        f._frage_ab()
        gesehen.append((f._balken.maximum(), f._balken.value(), f._stand_text.text()))
        time.sleep(0.005)
    f.sicherung.warte()
    assert f.rechnung is None and f.projekt.ergebnisse
    assert f.sicherung.datei.is_file()  # gleich nach der Rechnung gesichert
    prozent = [(w, t) for m, w, t in gesehen if m == 100]
    schritte = "Strahlen", "Reflexionen", "Kenngrößen"
    assert any("Strahlen" in t for _, t in prozent)
    assert all(any(f"{s} {w} %, läuft seit" in t for s in schritte) for w, t in prozent)
