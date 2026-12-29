# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenster zum Anhoeren am Hoerplatz, ohne Ton auszugeben."""

import os

import numpy as np
import pytest
from scipy.io import wavfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from akufora import Material, Projekt, Quelle, quader  # noqa: E402
from akufora.oberflaeche import fenster, hoerdialog  # noqa: E402
from akufora.oberflaeche.hoerdialog import DATEI, Abspieler, Hoerfenster  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def gerechnet():
    p = Projekt(
        "x",
        raum=quader(12, 9, 5, Material("Wand", 0.4, 0.3)),
        quellen={"Links": Quelle((1, 2, 2), 94), "Rechts": Quelle((1, 7, 2), 94)},
        punkte_m={"Nah": (3, 4.5, 1.7), "Fern": (11, 4.5, 1.7)},
    )
    p.berechne("Antwort", "impulsantwort", dauer_s=0.4, strahlen=1000, f_max_hz=80)
    return p


@pytest.fixture
def gespielt(monkeypatch):
    toene = []
    monkeypatch.setattr(Abspieler, "spiele", lambda self, pfad: toene.append(wavfile.read(pfad)))
    monkeypatch.setattr(Abspieler, "stoppe", lambda self: None)
    return toene


@pytest.fixture
def d(app, gerechnet, gespielt):
    d = Hoerfenster(gerechnet, "Antwort", "Fern")
    yield d
    d.close()
    d.deleteLater()


def pegel(ton):
    return 10 * np.log10(np.mean(ton[1].astype(float) ** 2, axis=0))


def test_spielt_platz_und_vergleich(d, gespielt):
    assert d.platz.currentText() == "Fern"
    d.im_saal.click()
    d.platz.setCurrentText("Nah")
    d.im_saal.click()
    fern, nah = gespielt
    assert fern[0] == 48_000 and fern[1].shape[1] == 2
    assert (pegel(nah) > pegel(fern) + 1).all()  # Unterschiede der Plaetze bleiben
    d.angleichen.setChecked(True)
    d.im_saal.click()
    assert np.abs(gespielt[-1][1]).max() == pytest.approx(0.9 * 32767, abs=2)
    d.trocken.click()
    assert (gespielt[-1][1][:, 0] == gespielt[-1][1][:, 1]).all()


def test_blick_auf_eine_box(d, gespielt):
    """Blick zur linken Box: Die rechte ist dann rechts, das rechte Ohr also lauter."""
    d.platz.setCurrentText("Nah")
    d.im_saal.click()
    d.blick.setCurrentText("Links")
    d.im_saal.click()
    mitte, links = (pegel(t) for t in gespielt)
    assert mitte[0] == pytest.approx(mitte[1], abs=1)
    assert links[1] > links[0] + 1


def test_eigene_aufnahme(d, gespielt, tmp_path, monkeypatch):
    def waehle(pfad):
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(pfad), ""))
        d.klang.setCurrentText(DATEI)
        d.klang.activated.emit(d.klang.currentIndex())

    wavfile.write(tmp_path / "rede.wav", 48_000, np.r_[np.zeros(9), 9, 0].astype(np.int16))
    waehle(tmp_path / "rede.wav")
    assert d.klang.currentText() == "rede.wav"
    d.trocken.click()
    assert len(gespielt[-1][1]) == 11
    (tmp_path / "kaputt.wav").write_bytes(b"x")
    waehle(tmp_path / "kaputt.wav")
    assert d.klang.currentText() == "rede.wav" and "WAV-Datei" in d.stand.text()
    waehle("")
    assert d.klang.currentText() == "rede.wav"


def test_speichern(d, tmp_path, monkeypatch):
    ziel = tmp_path / "probe"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    d.sichern.click()
    assert wavfile.read(tmp_path / "probe.wav")[1].shape[1] == 2
    assert "Gespeichert" in d.stand.text()


def test_ohne_impulsantwort_kommt_ein_hinweis(app, gerechnet, gespielt, monkeypatch):
    meldungen, offen = [], []
    f = fenster.Fenster(Projekt("leer"))
    monkeypatch.setattr(f, "_melde", meldungen.append)
    monkeypatch.setattr(hoerdialog.Hoerfenster, "exec", lambda self: offen.append(self))
    f._hoere()
    assert "Hörplätze" in meldungen[0] and not offen
    f.setze_projekt(gerechnet)
    f.waehle("platz", "Fern")
    f._hoere()
    assert offen[0].platz.currentText() == "Fern"
    f.geaendert = False
    f.close()
