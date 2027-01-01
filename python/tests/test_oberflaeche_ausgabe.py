# SPDX-License-Identifier: GPL-3.0-or-later
"""Ausgabe aus der Oberflaeche: Bilderfenster, Report im Hintergrund und Exporte."""

import io
import os
import time
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "sofar"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QInputDialog,
    QMessageBox,
)

from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.benutzerdatenbank import Benutzerdatenbank  # noqa: E402
from akufora.oberflaeche import ausgabe, bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.bilder import Bilder  # noqa: E402
from akufora.oberflaeche.dialoge import Reportangaben  # noqa: E402

BOX_CSV = """name;Testbox
herkunft;selbst erzeugt
abstand_m;1
azimut;elevation;1000
0;0;100
90;0;94
180;0;80
0;90;94
0;180;80
0;270;94
"""


@pytest.fixture(scope="module")
def gerechnet():
    """Kleiner Raum mit je einem Ergebnis an Plaetzen, auf einer Flaeche und als Impulsantwort."""
    p = Projekt(
        "Probe $1$", raum=bearbeiten.rechtecksaal(6, 5, 3), quellen={"Box": Quelle((1, 2, 1.5))},
        punkte_m={"A": (4, 3, 1.2), "B": (5, 1.5, 1.2)},
        publikum={"Saal": Publikumsflaeche([(3, 1, 0), (5, 1, 0), (5, 4, 0), (3, 4, 0)])},
    )  # fmt: skip
    p.berechne("Kurve", "energie_zeit_kurve", strahlen=5000, radius_m=0.5)
    p.berechne("Flaeche", "direktschall", flaeche="Saal")
    p.berechne("Antwort", "impulsantwort", strahlen=5000, radius_m=0.5)
    return p


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _eltern, _titel, text: texte.append(text))
    return texte


@pytest.fixture
def projekt(gerechnet):
    return replace(
        gerechnet, ergebnisse=dict(gerechnet.ergebnisse), quellen=dict(gerechnet.quellen)
    )


@pytest.fixture
def f(app, meldungen, projekt):
    f = fenster.Fenster(projekt)
    yield f
    if f.rechnung:
        f.brich_ab()
    f.geaendert = False
    f.close()


def test_moegliche_bilder(projekt):
    je_platz = ["frequenzgang", "nachhallzeit", "energie_zeit_kurve"]
    immer = ["reflektogramm", "wege", "ankunftszeit", "polar", "richtdiagramm", "ballon"]
    assert ausgabe.bildarten(projekt, "Kurve") == [*je_platz, *immer]
    assert ausgabe.bildarten(projekt, "Antwort") == [*je_platz, "impulsantwort", *immer]
    assert ausgabe.bildarten(projekt, "Flaeche") == ["frequenzgang", "karte", "ansicht", *immer]
    assert ausgabe.bildarten(projekt, None) == immer
    assert ausgabe.bildarten(Projekt("leer"), None) == []
    assert list(ausgabe.orte(projekt, "Kurve", "frequenzgang")) == ["Mehrere Hörplätze", "A", "B"]
    assert list(ausgabe.orte(projekt, "Kurve", "energie_zeit_kurve")) == ["A", "B"]
    assert ausgabe.orte(projekt, None, "polar") == {"Box": "Box"}
    plaetze = ausgabe.orte(projekt, "Flaeche", "frequenzgang")
    assert list(plaetze.values())[-6:] == list(range(len(plaetze) - 1))[-6:]


@pytest.mark.parametrize(
    ("ergebnis", "arten"),
    [
        ("Kurve", ["frequenzgang", "nachhallzeit", "energie_zeit_kurve"]),
        ("Antwort", ["frequenzgang", "impulsantwort"]),
        ("Flaeche", ["karte", "ansicht"]),
        (None, ["reflektogramm", "wege", "ankunftszeit", "polar", "richtdiagramm", "ballon"]),
    ],
)
def test_jedes_bild_laesst_sich_zeichnen(projekt, ergebnis, arten):
    for art in arten:
        for ort in list(ausgabe.orte(projekt, ergebnis, art).values())[:2] or [None]:
            ziel = io.BytesIO()
            ausgabe.zeichne(projekt, art, ziel, ergebnis, ort)
            assert ziel.getvalue().startswith(b"\x89PNG"), art


def waehle(wegefilter, angabe, wert):
    aktionen = wegefilter.gruppen[angabe].actions()
    next(a for a in aktionen if a.data() == wert).trigger()


def test_aufloesung_beim_speichern_und_kopieren(app, projekt, tmp_path):
    b = Bilder()
    b.zeige_projekt(projekt, "Flaeche")
    schirm = b.feld.bild.width()
    b._kopiere()
    assert QApplication.clipboard().pixmap().width() == schirm
    b.aufloesung.setCurrentIndex(b.aufloesung.findData(600))
    assert b.feld.bild.width() == schirm  # auf dem Bildschirm aendert sich nichts
    assert b.speichere(tmp_path / "bild.png")
    assert QImage(str(tmp_path / "bild.png")).width() == pytest.approx(4 * schirm, rel=0.01)
    b._kopiere()
    assert QApplication.clipboard().pixmap().width() == pytest.approx(4 * schirm, rel=0.01)


def test_bewertung_im_bilderfenster(app, projekt):
    b = Bilder()
    b.zeige_projekt(projekt, "Flaeche")
    b.art.setCurrentIndex(b.art.findData("karte"))
    assert b.bewertung.isVisibleTo(b)
    b.bewertung.setCurrentIndex(b.bewertung.findData("A"))
    vorher = b.feld.bild.toImage()
    b.bewertung.setCurrentIndex(b.bewertung.findData("Z"))
    assert b.angaben()["bewertung"] == "Z" and b.feld.bild.toImage() != vorher
    b.art.setCurrentIndex(b.art.findData("frequenzgang"))
    assert not b.bewertung.isVisibleTo(b) and b.angaben()["bewertung"] is None


def test_bilderfenster(app, projekt, meldungen, tmp_path):
    b = Bilder()
    b.zeige_projekt(projekt, "Kurve")
    assert b.art.currentText() == "Frequenzgang" and not b.feld.bild.isNull()
    b.art.setCurrentIndex(b.art.findData("energie_zeit_kurve"))
    b.ort.setCurrentIndex(b.ort.findData("B"))
    b.band.setCurrentIndex(b.band.findText("500 Hz"))
    assert b.angaben()["ort"] == "B" and b.angaben()["band_hz"] == 500
    # Die Wahl bleibt, auch wenn sich das Projekt aendert
    b.zeige_projekt(projekt)
    assert b.angaben() == {
        "art": "energie_zeit_kurve", "ergebnis": "Kurve", "ort": "B", "groesse": "pegel",
        "band_hz": 500, "box": None, "bezug": None, "relativ": False, "richtung": "beide",
        "bewertung": None, "wegefilter": None, "ohne_flaechen": None,
        "ohne_varianten": (),
    }  # fmt: skip
    for endung, anfang in {"png": b"\x89PNG", "svg": b"<?xml", "pdf": b"%PDF"}.items():
        assert b.speichere(tmp_path / f"bild.{endung}")
        assert (tmp_path / f"bild.{endung}").read_bytes().startswith(anfang)
    assert not b.speichere(tmp_path / "fehlt" / "bild.png") and "nicht speichern" in meldungen[0]
    # Veraltete Ergebnisse verschwinden, Bilder ohne Ergebnis bleiben
    projekt.quellen["Box"] = Quelle((1, 3, 1.5))
    b.zeige_projekt(projekt)
    assert b.ergebnis.currentText() == "(noch keines)"
    assert b.art.currentText() == "Reflektogramm" and not b.feld.bild.isNull()
    vorher = b.feld.bild.toImage()
    b.relativ.setChecked(True)
    assert b.angaben()["relativ"] and b.feld.bild.toImage() != vorher
    b.relativ.setChecked(False)
    waehle(b.wegefilter, "ordnung", 1)
    assert b.angaben()["wegefilter"] == {"ordnung": 1} and b.feld.bild.toImage() != vorher
    b.zeige_projekt(Projekt("leer"))
    assert "Noch kein Bild" in b.feld.text() and not b._speichern.isEnabled()


def test_report_im_hintergrund(app, f, meldungen, monkeypatch, tmp_path):
    # Eine Box mit Messdaten: Im eigenen Prozess aendert sich dadurch die Pruefsumme
    csv = tmp_path / "box.csv"
    csv.write_text(BOX_CSV, encoding="utf-8")
    datenbank = Benutzerdatenbank()
    with pytest.warns(UserWarning):
        box = datenbank.lade_lautsprecher(datenbank.importiere_lautsprecher(csv))
    f.projekt.quellen["Box"] = box.quelle((1, 2, 1.5))
    f.projekt.berechne("Neu", "direktschall")
    pfad = tmp_path / "bericht.pdf"

    def bediene(dialog):
        zustaende = [dialog.liste.item(i).checkState() for i in range(dialog.liste.count())]
        assert zustaende[:3] == [Qt.CheckState.Unchecked] * 3  # veraltet
        assert dialog.ergebnisse() == ["Neu"]
        dialog.bearbeiter.setText("Technik")
        return 1

    fragen = []
    monkeypatch.setattr(Reportangaben, "exec", bediene)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(pfad), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]))
    f._erstelle_report()
    assert f.knopf.text() == "Abbrechen"
    ende = time.monotonic() + 90
    while f.rechnung is not None:
        assert time.monotonic() < ende
        app.processEvents()
        time.sleep(0.02)
    assert not meldungen, meldungen
    assert pfad.read_bytes().startswith(b"%PDF") and "Report ist fertig" in fragen[0]
    assert set(f.projekt.ergebnisse) == {"Kurve", "Flaeche", "Antwort", "Neu"}


def test_exporte(f, meldungen, monkeypatch, tmp_path):
    def antworte(*ziele):
        folge = iter(ziele)
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(next(folge)), ""))

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path))
    # Bei mehreren Ergebnissen fragt das Fenster; hier gewinnt jeweils der letzte Eintrag
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: (a[3][-1], True))
    antworte(tmp_path / "werte", tmp_path / "antwort.sofa", tmp_path / "saal.glb")
    f._exportiere_csv()
    assert (tmp_path / "werte.csv").read_text("utf-8-sig").startswith('"Frequenz in Hz";"A, Pegel')
    f._exportiere_wav()
    (ordner,) = (p for p in tmp_path.iterdir() if p.is_dir())
    assert len(list(ordner.glob("*.wav"))) == 2
    f._exportiere_sofa()
    f.zeige_ergebnis("Flaeche")
    f._exportiere_gltf()
    assert (tmp_path / "antwort.sofa").stat().st_size > 1000
    assert (tmp_path / "saal.glb").read_bytes().startswith(b"glTF")
    assert not meldungen, meldungen

    # Ein vorhandener Ordner bleibt ohne Zustimmung unberuehrt
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    stand = {p: p.stat().st_mtime_ns for p in ordner.iterdir()}
    f._exportiere_wav()
    assert stand == {p: p.stat().st_mtime_ns for p in ordner.iterdir()}
    antworte("")  # Dialog abgebrochen
    f._exportiere_sofa()
    assert not meldungen
    f.projekt.ergebnisse.clear()
    f._exportiere_wav()
    assert "Breitband-Impulsantwort" in meldungen[0]
