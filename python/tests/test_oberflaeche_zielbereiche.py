# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolinien, Zielbereich und Statistik der Karten in der Oberflaeche."""

import json
import os
import zipfile

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import (  # noqa: E402
    Darstellung,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Toleranzband,
    lade_projekt,
    quader,
)
from akufora import karte as modul  # noqa: E402
from akufora.karte import isolinien_m, schraffurlinien  # noqa: E402
from akufora.oberflaeche import fenster  # noqa: E402
from akufora.oberflaeche.farbdialog import Farbdialog  # noqa: E402
from akufora.oberflaeche.karte import karte  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402

# Steigt nach hinten von 0 auf 2 m
RAMPE = [(4, 0, 0), (12, 0, 2), (12, 8, 2), (4, 8, 0)]
VOLL = Darstellung(isolinien=(85.0, 88.0), ziel_von=84.0, ziel_bis=90.0, histogramm=True)


def saal():
    a = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    a.publikum["Parkett"] = Publikumsflaeche(RAMPE)
    a.berechne("K", "direktschall", "Parkett")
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


def test_isolinie_einer_ebenen_verteilung():
    flaeche = Publikumsflaeche(RAMPE)
    x, y, _ = flaeche.zellen_m.mean(axis=1).T
    linien = isolinien_m(flaeche, 2 * x + 10, [27, 25.5, 100])
    assert list(linien) == [25.5, 27]  # 100 kommt nicht vor
    for wert, strecken in linien.items():
        # Gerade bei x = (wert - 10) / 2, auf der Rampe, ueber die ganze Breite der Zellmitten
        ort = (wert - 10) / 2
        np.testing.assert_allclose(strecken[..., 0], ort)
        np.testing.assert_allclose(strecken[..., 2], (ort - 4) / 4, atol=1e-9)
        laenge = np.linalg.norm(strecken[:, 1] - strecken[:, 0], axis=1).sum()
        np.testing.assert_allclose(laenge, np.ptp(y))


def test_isolinie_laesst_luecken_frei():
    flaeche = Publikumsflaeche(RAMPE)
    x, y, _ = flaeche.zellen_m.mean(axis=1).T
    werte = np.where((y > 3) & (y < 5), np.nan, x)
    strecken = isolinien_m(flaeche, werte, [8.1])[8.1]
    assert not np.any((strecken[..., 1] > 3) & (strecken[..., 1] < 5))
    assert strecken[..., 1].min() < 3 and strecken[..., 1].max() > 5
    assert isolinien_m(flaeche, np.full(len(x), np.nan), [1]) == {}


def test_statistik_und_anteile():
    p = saal()
    werte = p.kartenwerte("K")
    grenze = float(np.median(werte))
    p.darstellung["pegel"] = Darstellung(ziel_von=grenze, isolinien=(grenze,))
    k = karte(p, "K", "pegel", None)
    np.testing.assert_array_equal(k.verfehlt, werte < grenze)
    im_ziel = 100 * np.mean(werte >= grenze)
    assert f"{im_ziel:.0f} % im Ziel (ab " in k.statistik
    assert f"Standardabweichung {werte.std():.1f}".replace(".", ",") in k.statistik
    assert len(k.linien) == 1
    # Der Anteil jeder Stufe ist der Anteil der Zellen mit ihrer Farbe
    farben = ["#" + np.round(255 * z).astype(np.uint8).tobytes().hex() for z in k.farben]
    assert k.anteile == pytest.approx([np.mean(np.array(farben) == s) for s, _ in k.stufen])
    assert sum(k.anteile) == pytest.approx(1)


def test_anteile_mit_toleranzband():
    p = saal()
    werte = p.kartenwerte("K")
    ziel = float(np.median(werte))
    p.darstellung["pegel"] = Darstellung(stufe=0.5, toleranzband=Toleranzband(ziel, 0.7, 0.7))
    k = karte(p, "K", "pegel", None)
    assert k.anteile[-1] == pytest.approx(np.mean(np.abs(werte - ziel) <= 0.7))
    assert sum(k.anteile) == pytest.approx(1)


def test_differenzkarte_ohne_ziel_und_linien():
    p = saal()
    b = p.variante("B")
    b.quellen["PA"] = Quelle((0, 4, 4), 103)
    b.berechne("K", "direktschall", "Parkett")
    p.darstellung["pegel"] = VOLL
    k = karte(p, "K", "pegel", None, b)
    assert k.verfehlt is None and k.linien == [] and "im Ziel" not in k.statistik


@pytest.mark.parametrize("abstand_m", [0.15, 0.5, 1.0, 2.3])
def test_schraffur_gleich_dicht_in_jedem_raster(abstand_m):
    """Laenge aller Linien = Flaeche / Abstand quer dazu, bei feinem wie bei grobem Raster."""
    for kante in (0.25, 1.0):
        x, y = np.meshgrid(*2 * [np.arange(0, 20, kante)], indexing="ij")
        unten = np.column_stack([x.ravel(), y.ravel()])
        ecken = unten[:, None] + kante * np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
        strecken = schraffurlinien(ecken, np.ones(len(ecken), bool), abstand_m)
        richtung = strecken[:, 1] - strecken[:, 0]
        np.testing.assert_allclose(richtung[:, 0], richtung[:, 1])  # alle unter 45 Grad
        dicht = np.linalg.norm(richtung, axis=1).sum() * abstand_m / np.sqrt(2) / 400
        # Bei grobem Raster gilt die naechste Teilung, die ueber die Zellgrenze durchlaeuft
        assert dicht == pytest.approx(1, abs=0.08 if 4 * kante <= abstand_m else 0.35)
        halb = strecken[:, :, 0].max() > 10 and schraffurlinien(ecken, x.ravel() > 10, abstand_m)
        assert halb[..., 0].min() >= 10


def test_schraffur_und_linien_in_der_szene():
    p, s = saal(), Szene()
    s.zeige(p)
    zellen = p.publikum["Parkett"].zellen_m
    farben = np.zeros((len(zellen), 3))
    s.zeige_karte(zellen, farben)
    ohne = len(s._teile["karte"])
    s.zeige_karte(zellen, farben, np.zeros(len(zellen), bool))
    assert len(s._teile["karte"]) == ohne
    verfehlt = zellen[..., 0].mean(axis=1) > 8
    strecken = s._schraffur(verfehlt)
    # Nur Zellen ausserhalb des Ziels
    assert len(strecken) and np.all(strecken.mean(axis=1)[:, 0] > 8)
    linie = np.array([[[8.0, 0, 1], [8, 8, 1]]])
    s.zeige_karte(zellen, farben, verfehlt, [("85", linie)])
    assert len(s._teile["karte"]) >= ohne + 3  # Schraffur, Linie, Beschriftung
    s.zeige_karte(None)
    assert not s._teile.get("karte")


def test_dialog_und_projektdatei(f, monkeypatch, tmp_path):
    def bediene(d):
        assert not d.linienwerte.isEnabled()
        d.linien.setChecked(True)
        d.linienwerte.setText("88; 85")
        d.zielbereich.setChecked(True)
        d.ziel_von.setValue(84)
        d.hoechstens.setChecked(True)
        d.ziel_bis.setValue(90)
        d.histogramm.setChecked(True)

    def exec_(dialog):
        exec_.aufgabe(dialog)
        dialog.setResult(0)
        dialog.accept()
        return dialog.result()

    exec_.aufgabe = bediene
    monkeypatch.setattr(Farbdialog, "exec", exec_)
    f._stelle_farben_ein()
    assert f.projekt.darstellung == {"pegel": VOLL}
    assert Farbdialog(f.projekt, "pegel", lambda _: None).darstellung() == VOLL
    assert "im Ziel (84 bis 90 dB" in f.beschriftung.text()
    zeile = f._legende.itemAt(0).widget()
    assert " % der Plätze" in zeile.text(0)

    # Aeltere Programme koennen die neuen Angaben nicht lesen und muessen die Datei ablehnen
    pfad = tmp_path / "p.akufora"
    assert f.speichere(pfad) and lade_projekt(pfad).darstellung == {"pegel": VOLL}
    with zipfile.ZipFile(pfad) as archiv:
        assert json.loads(archiv.read("projekt.json"))["version"] == 4

    exec_.aufgabe = lambda d: d._setze_zurueck()
    f._stelle_farben_ein()
    assert not f.projekt.darstellung


@pytest.mark.parametrize(
    ("aendere", "text"),
    [
        (lambda d: (d.linien.setChecked(True), d.linienwerte.setText("85; laut")), "keine Zahl"),
        (lambda d: (d.linien.setChecked(True), d.linienwerte.setText(";")), "mindestens einen"),
        (lambda d: (d.zielbereich.setChecked(True), d.mindestens.setChecked(False)), "obere"),
        (
            lambda d: (
                d.zielbereich.setChecked(True), d.hoechstens.setChecked(True),
                d.ziel_von.setValue(90), d.ziel_bis.setValue(80),
            ),
            "über dem unteren",
        ),
    ],
)  # fmt: skip
def test_ungueltige_angaben(f, aendere, text):
    dialog = Farbdialog(f.projekt, "pegel", lambda _: None)
    aendere(dialog)
    dialog.accept()
    assert text in f.meldungen[0] and dialog.result() == 0


def test_bilder_report_und_3d(tmp_path, monkeypatch):
    """Karten in 2D bekommen die Angaben, 3D-Ansicht und glTF kommen ohne sie aus."""
    p = saal()
    p.raum = quader(14, 8, 6, Material("Putz", 0.1))
    p.berechne("K", "direktschall", "Parkett")
    p.darstellung["pegel"] = VOLL
    gesehen, male = [], modul._male_karte
    monkeypatch.setattr(modul, "_male_karte", lambda *a: gesehen.append(a[8:10]) or male(*a))
    p.zeichne_karte("K", tmp_path / "k.png")
    assert gesehen == [((85.0, 88.0), (84.0, 90.0))]
    p.zeichne_karte("K", tmp_path / "k.png", isolinien=False, ziel=None)
    assert gesehen[-1] == (False, None)
    p.zeichne_ansicht(tmp_path / "a.png", "K")
    p.exportiere_gltf(tmp_path / "s.glb", "K")
    p.erstelle_report(tmp_path / "r.pdf")
    assert gesehen[-1] == ((85.0, 88.0), (84.0, 90.0))
