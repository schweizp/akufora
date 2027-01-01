# SPDX-License-Identifier: GPL-3.0-or-later
"""Farben und Stufen der Karten in der Oberflaeche."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox  # noqa: E402

from akufora import (  # noqa: E402
    Benutzerdatenbank,
    Darstellung,
    Farbskala,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Toleranzband,
    lade_projekt,
)
from akufora.oberflaeche import fenster  # noqa: E402
from akufora.oberflaeche.farbdialog import Farbdialog  # noqa: E402
from akufora.oberflaeche.karte import gemeinsame_grenzen, gemeinsame_stufe, karte  # noqa: E402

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
    monkeypatch.setenv("AKUFORA_BENUTZERDATEN", str(tmp_path / "nutzer"))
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
        d.automatisch.setChecked(False)
        d.fest.setChecked(True)
        assert d.von.value() <= werte.min() and d.bis.value() > werte.max() + 12
        stufen = np.array([d.von.value(), d.bis.value()]) / d.stufe.value()
        np.testing.assert_allclose(stufen, np.round(stufen))

    bedient(monkeypatch, bediene)
    f._stelle_farben_ein()
    assert f.geaendert and a.darstellung == b.darstellung and a.darstellung["pegel"].von is not None
    ka, kb = (karte(p, "K", "pegel", None) for p in (a, b))
    assert ka.stufen == kb.stufen and np.abs(ka.farben - kb.farben).max() > 0.1
    # Neue Varianten uebernehmen die Einstellung, die Datei auch
    f.lege_variante_an("C")
    assert f.projekt.darstellung == a.darstellung
    assert f.speichere(tmp_path / "p.akufora")
    assert lade_projekt(tmp_path / "p.akufora").varianten[0].darstellung == a.darstellung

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


def test_bewertung_der_karte():
    """Frequenzgang mit einer Terz: A und Z unterscheiden sich um die A-Bewertung bei 100 Hz."""
    a = saal()
    terz = {w: karte(a, "K", "pegel", 100, bewertung=w).werte for w in ("A", "Z")}
    assert terz["A"] - terz["Z"] == pytest.approx(-19.1, abs=0.1)
    assert np.array_equal(karte(a, "K", "pegel", 100).werte, terz["Z"])
    alles = {w: karte(a, "K", "pegel", None, bewertung=w) for w in ("A", "Z", None)}
    assert np.array_equal(alles[None].werte, alles["A"].werte)
    assert np.all(alles["Z"].werte > alles["A"].werte)
    assert "dB(A)" in alles["A"].beschriftung and "unbewertet" in alles["Z"].beschriftung
    # Dieselbe Bewertung gilt fuer die Grenzen der Farbskala und den Vergleich
    z = alles["Z"].werte
    von, bis = gemeinsame_grenzen([a], "K", "pegel", None, 3.0, "Z")
    assert von <= z.min() and bis >= np.percentile(z, 98) and bis != gemeinsame_grenzen(
        [a], "K", "pegel", None, 3.0
    )[1]  # fmt: skip
    unterschied = karte(a.varianten[0], "K", "pegel", None, a, bewertung="Z")
    assert "unbewertet" in unterschied.beschriftung


def test_bewertung_im_fenster(f):
    f.zeige_ergebnis("K")
    f._zeichne_karte()
    assert f._kartenform.isRowVisible(f.bewertung) and "dB(A)" in f.beschriftung.text()
    f.bewertung.setCurrentIndex(f.bewertung.findData("Z"))
    f._zeichne_karte()
    assert "unbewertet" in f.beschriftung.text() and f.details._karte[2] == "Z"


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
        d.automatisch.setChecked(False)
        d.fest.setChecked(True)
        d.von.setValue(100)
        d.bis.setValue(90)

    bedient(monkeypatch, bediene)
    f._stelle_farben_ein()
    assert "über dem unteren" in f.meldungen[0] and not f.projekt.darstellung


def test_automatik_abschalten(f, monkeypatch):
    f.waehle_variante(f.projekt.varianten[0])  # ab hier zaehlt nur ein Stand mit Ergebnis
    b, a = f.projekt, next(p for p in f.staende() if p is not f.projekt)
    del a.ergebnisse["K"]
    vorher = karte(b, "K", "pegel", None)

    def aus(d):
        assert d.automatisch.isChecked() and not d.stufe.isEnabled() and not d.fest.isEnabled()
        d.automatisch.setChecked(False)
        assert d.stufe.isEnabled() and d.fest.isEnabled() and not d.von.isEnabled()

    # Ohne weitere Aenderung bleibt die Karte, wie sie ist, die Stufe aber fest
    bedient(monkeypatch, aus)
    f._stelle_farben_ein()
    stufe = b.darstellung["pegel"].stufe
    assert stufe is not None and karte(b, "K", "pegel", None).stufen == vorher.stufen
    b.quellen["PA"] = Quelle((-30, 4, 4), 112)  # weit weg: viel kleinere Unterschiede
    b.berechne("K", "direktschall", "Parkett")
    von, bis = karte(b, "K", "pegel", None).stufen[0][1].removesuffix(" dB").split(" bis ")
    breite = float(bis.replace(",", ".")) - float(von.replace(",", "."))
    assert breite == pytest.approx(stufe) and stufe > gemeinsame_stufe([b], "K", "pegel", None)
    # Die uebliche Stufe bleibt ebenfalls gespeichert, sonst waere es wieder die Automatik
    bedient(monkeypatch, lambda d: d.stufe.setValue(3))
    f._stelle_farben_ein()
    assert b.darstellung["pegel"] == Darstellung(stufe=3.0)
    bedient(monkeypatch, lambda d: d.automatisch.setChecked(True))
    f._stelle_farben_ein()
    assert not b.darstellung


def test_stufenzahl_und_enge_legende(f, monkeypatch):
    f.waehle_variante(f.projekt.varianten[0])

    def vierzig(d):
        vorher = d.stufe.value()
        assert d.stufenzahl.value() == 20 and d.stufenzahl.maximum() == 40
        d.stufenzahl.setValue(40)
        assert d.stufe.value() < vorher  # zeigt gleich, was die Automatik daraus macht

    bedient(monkeypatch, vierzig)
    f._stelle_farben_ein()
    assert [p.darstellung["pegel"] for p in f.staende()] == [Darstellung(stufenzahl=40)] * 2
    k = f._bild
    assert 20 < len(k.stufen) <= 40 and f._legende.count() == 1
    legende = f._legende.itemAt(0).widget()
    assert legende.height() <= 240 and not legende.grab().isNull()
    prozent = sum(int(legende.text(i).split(": ")[1].split()[0].strip("<")) for i in range(5))
    assert prozent == pytest.approx(100 * sum(k.anteile[:5]), abs=5)
    # Das Toleranzband behaelt eigene Zeilen
    f.projekt.darstellung["pegel"] = Darstellung(toleranzband=Toleranzband(0, 1, 1))
    f._zeichne_karte()
    assert f._bild.einfarbig == 1 and f._legende.count() >= 2
    bedient(monkeypatch, lambda d: d._setze_zurueck())
    f._stelle_farben_ein()
    assert not f.projekt.darstellung


def test_dialog_zeigt_das_gespeicherte(f):
    band = Toleranzband(92, 3, 1, farbe="#123456", farbe_unter="#257de0", farbe_ueber="#dc3c3d")
    gespeichert = Darstellung(2.0, 80, 96, True, band, 0.5)
    f.projekt.darstellung["pegel"] = gespeichert
    dialog = Farbdialog(f.projekt, "pegel", lambda _: None)
    assert dialog.darstellung() == gespeichert
    assert dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def test_pfeile_gehen_bei_pegeln_in_halben_db():
    """Eine ganze Farbstufe, beim Pegel 3 dB, waere zu grob."""
    app = QApplication.instance() or QApplication([])
    for groesse, schritt in (("pegel", 0.5), ("c80", 0.5), ("g", 0.5), ("t30", 0.1), ("sti", 0.05)):
        dialog = Farbdialog(saal(), groesse, lambda _: (60.0, 90.0))
        for feld in (
            dialog.stufe, dialog.von, dialog.bis, dialog.differenz, dialog.ziel_von,
            dialog.ziel_bis, dialog.ziel, dialog.unter, dialog.ueber,
        ):  # fmt: skip
            vorher = feld.value()
            feld.stepUp()
            assert feld.value() - vorher == pytest.approx(schritt), groesse
    app.processEvents()


def test_neues_toleranzband_folgt_dem_mittel():
    projekt = saal()
    dialog = Farbdialog(projekt, "pegel", lambda stufe: (80.0, 95.0))
    dialog.band.setChecked(True)
    band = dialog.darstellung().toleranzband
    assert (band.bezug, band.unter, band.ueber) == ("mittel", 3, 3) and dialog.ziel.isHidden()
    dialog.bezug.setCurrentIndex(dialog.bezug.findData("median"))
    assert dialog.darstellung().toleranzband.bezug == "median"
    dialog.bezug.setCurrentIndex(dialog.bezug.findData(None))
    band = dialog.darstellung().toleranzband
    assert band.bezug is None and band.ziel == 87.5 and not dialog.ziel.isHidden()
    projekt.darstellung["pegel"] = Darstellung(toleranzband=Toleranzband(92, 1, 2))
    band = Farbdialog(projekt, "pegel", lambda stufe: (80.0, 95.0)).darstellung().toleranzband
    assert band == Toleranzband(92, 1, 2)  # Vorhandenes bleibt
