# SPDX-License-Identifier: GPL-3.0-or-later
"""Anpassen an gemessene Nachhallzeiten im Fenster."""

import time

import numpy as np
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from scipy.io import wavfile

from akufora.direktschall import Quelle
from akufora.geometrie import Material, quader
from akufora.gruppe import LineArray
from akufora.kalibrierung import Kalibrierung
from akufora.oberflaeche import anpassdialog
from akufora.oberflaeche.anpassdialog import Anpassung, Einfluss, Messung, befund, messorte
from akufora.oberflaeche.fenster import Fenster
from akufora.oberflaeche.filmfenster import Film, Filmwahl  # noqa: E402
from akufora.oberflaeche.rechnung import Einflusslauf, Filmlauf
from akufora.projekt import Projekt, lade_projekt
from akufora.schnitt import Schnittebene  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def projekt():
    wand, boden = Material("Wand", 0.1), Material("Boden", 0.3)
    return Projekt(
        "Saal",
        raum=quader(5, 4, 3, [wand] * 4 + [boden] * 2),
        quellen={"PA": Quelle((1.2, 1.1, 1.5), azimut_grad=30)},
        punkte_m={"Mitte": (3.4, 2.7, 1.2)},
    )


def test_eingabe(app):
    d = Messung(projekt())
    assert not d.ok.isEnabled() and d.werte.rowCount() == 8
    d.werte.item(4, 1).setText("1,5 s")  # 1 kHz: gilt fuer drei Terzen
    assert d.messwerte() == {800: 1.5, 1000: 1.5, 1250: 1.5} and d.ok.isEnabled()
    d.werte.item(4, 1).setText("lang")
    assert d.werte.item(4, 1).text() == "1,50" and "0,05 und 30" in d.stand.text()
    d.schritt.setCurrentIndex(1)
    assert d.werte.rowCount() == 24
    assert [d.werte.item(z, 1).text() for z in (11, 12, 13, 14, 15)] == ["", *["1,50"] * 3, ""]
    assert d.anpassen() == ["Wand", "Boden"]
    for zeile in range(2):
        d.stoffe.item(zeile, 0).setCheckState(Qt.CheckState.Unchecked)
    assert not d.ok.isEnabled()
    d.stoffe.item(0, 0).setCheckState(Qt.CheckState.Checked)
    angaben = d.angaben()
    assert angaben["anpassen"] == ["Wand"] and angaben["uebergang_hz"] == 250
    # Die Messquelle strahlt rundum, wohin auch immer der Lautsprecher zeigt
    assert angaben["quellen"][0].azimut_grad == 0
    d._leere()
    assert not d.messwerte()


def test_aufnahme(app, tmp_path):
    rate, zufall = 24_000, np.random.default_rng(1)
    t = np.arange(3 * rate) / rate
    klang = zufall.normal(size=len(t)) * 10 ** (-3 * t / 0.8)
    klang[0] = 5
    wavfile.write(tmp_path / "a.wav", rate, (klang * 6000).astype(np.int16))
    d = Messung(projekt())
    d.lies_aufnahmen([str(tmp_path / "a.wav")])
    assert d.messwerte()[1000] == pytest.approx(0.8, rel=0.15) and "Terzen" in d.stand.text()
    (tmp_path / "b.wav").write_bytes(b"nichts")
    d.lies_aufnahmen([str(tmp_path / "b.wav")])
    assert "WAV" in d.stand.text() and d.messwerte()


def test_gruppe_zaehlt_mit_ihrer_mitte(app):
    p = projekt()
    p.gruppen["Array"] = LineArray(Quelle((0, 0, 0)), (1, 2, 2.8), 0.3, (0, 0))
    orte = messorte(p)
    assert orte["Array"].position_m == p._elemente("Array")["Array 2"].position_m


def test_befund():
    p = projekt()
    gemessen, nachher = np.full((1, 28), np.nan), np.full((1, 28), np.nan)
    gemessen[0, 14:20], nachher[0, 14:20] = 1.0, 1.02
    stoffe = {"Wand": Material("Wand", 0.15), "Boden": Material("Boden", 0.3)}
    texte = befund(p, Kalibrierung(stoffe, gemessen, nachher, nachher, 2))
    assert "auf 5 % genau" in texte[0] and len(texte) == 2
    nachher[0, 14] = 1.2
    stoffe = {"Wand": Material("Wand", 0.25), "Boden": Material("Boden", 0.95)}
    texte = befund(p, Kalibrierung(stoffe, gemessen, nachher, nachher, 2))
    assert "500 Hz." in texte[0] and "Boden" in texte[1] and "Wand" in texte[2]


def test_ablauf(app, monkeypatch, tmp_path):
    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: meldungen.append(text))
    f = Fenster(projekt())
    saal = f.projekt

    def fuelle(dialog):
        dialog.werte.item(4, 1).setText("0,3")
        dialog.stoffe.item(1, 0).setCheckState(Qt.CheckState.Unchecked)
        return True

    monkeypatch.setattr(anpassdialog.Messung, "exec", fuelle)
    monkeypatch.setattr(anpassdialog.Anpassung, "exec", lambda _: True)
    f._passe_an_messung_an()
    ende = time.monotonic() + 60
    while f.rechnung is not None:
        assert time.monotonic() < ende
        app.processEvents()
        time.sleep(0.02)
    assert not meldungen
    neu = f.projekt
    assert neu.name == "Saal, angepasst" and saal.varianten == [neu] and f.gegen is saal
    alpha = {x.material.name: x.material.absorptionsgrad for x in neu.raum.flaechen}
    assert alpha["Wand"][17] > 0.15 and alpha["Boden"] == 0.3
    assert saal.raum.flaechen[0].material.absorptionsgrad == 0.1
    # Die Messwerte bleiben fuer das naechste Mal, auch in der Datei
    f.grund.speichere(tmp_path / "a.akufora")
    geladen = lade_projekt(tmp_path / "a.akufora")
    assert geladen.nachhall_gemessen_s == {800: 0.3, 1000: 0.3, 1250: 0.3}
    assert geladen.varianten[0].nachhall_gemessen_s == geladen.nachhall_gemessen_s

    f.projekt.quellen.clear()
    f._passe_an_messung_an()
    assert "Schallquelle" in meldungen.pop()
    f.projekt.raum = None
    f._passe_an_messung_an()
    assert "braucht einen Raum" in meldungen.pop()
    f.geaendert = False
    f.close()


def test_einfluss_der_materialwerte(app, monkeypatch):
    f, meldungen, gezeigt = Fenster(projekt()), [], []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    monkeypatch.setattr(Einfluss, "exec", lambda dialog: gezeigt.append(dialog))
    f._zeige_einfluss()
    assert isinstance(f.rechnung, Einflusslauf)
    ende = time.monotonic() + 90
    while f.rechnung is not None and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.02)
    assert f.rechnung is None and not meldungen and f.geaendert
    (dialog,) = gezeigt
    assert dialog.werte.rowCount() == len(f.projekt.punkte_m)
    von, bis = dialog.werte.item(0, 2).text().split(" bis ")
    assert float(von.replace(",", ".")) < float(bis.replace(",", "."))
    f._zeige_einfluss()  # fertig: zeigt ihn gleich noch einmal
    assert len(gezeigt) == 2 and f.rechnung is None
    f.projekt.stumm.update(f.projekt.alle_quellen())
    f._zeige_einfluss()
    assert "stumm" in meldungen.pop()
    f.geaendert = False
    f.close()


def test_wellenausbreitung(app, monkeypatch, tmp_path):
    f, meldungen, gezeigt = Fenster(projekt()), [], []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    f.projekt.schnitte["Eigene"] = Schnittebene(hoehe_m=1.0)

    def bestaetige(dialog):
        assert dialog.ebene.count() == 4 and dialog.ebene.currentText() == "Eigene"
        dialog.dauer.setValue(50)
        dialog.grenze.setCurrentIndex(0)
        return True

    monkeypatch.setattr(Filmwahl, "exec", bestaetige)
    monkeypatch.setattr(Film, "exec", lambda dialog: gezeigt.append(dialog))
    f._zeige_film()
    assert isinstance(f.rechnung, Filmlauf)
    ende = time.monotonic() + 90
    while f.rechnung is not None and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.02)
    assert f.rechnung is None and not meldungen and not f.geaendert
    (dialog,) = gezeigt
    assert dialog.film.titel == "Eigene" and dialog.film.f_max_hz == 63
    assert dialog.laeuft() and not dialog.feld.bild.isNull()
    dialog.regler.setValue(dialog.regler.maximum())
    dialog.spiele()  # am Ende: wieder von vorn
    dialog._weiter()
    assert dialog.regler.value() < 5
    dialog.knopf.click()
    assert not dialog.laeuft()
    assert dialog.speichere(tmp_path / "film.gif") and (tmp_path / "film.gif").stat().st_size
    dialog.spiele()
    dialog.reject()
    assert not dialog.laeuft()

    f.projekt.stumm.update(f.projekt.alle_quellen())
    f._zeige_film()
    assert "stumm" in meldungen.pop()
    f.projekt.raum = None
    f._zeige_film()
    assert "braucht einen Raum" in meldungen.pop()
    f.geaendert = False
    f.close()


def test_ergebnis_verwerfen_aendert_nichts(app, monkeypatch):
    f = Fenster(projekt())
    monkeypatch.setattr(Anpassung, "exec", lambda _: False)
    werte = np.full((1, 28), 1.0)
    lauf = type("Lauf", (), {"projekt": f.projekt})
    f._zeige_anpassung(lauf, Kalibrierung({"Wand": Material("Wand", 0.2)}, werte, werte, werte, 1))
    assert not f.projekt.varianten
    f.close()
