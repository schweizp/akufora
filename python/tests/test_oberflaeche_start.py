# SPDX-License-Identifier: GPL-3.0-or-later
"""Selbsttest und Fehlerbericht des fertigen Programms."""

import os
import subprocess
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in (
    "PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d", "ezdxf", "ifcopenshell",
    "sofar",
):  # fmt: skip
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import kern, oberflaeche  # noqa: E402
from akufora.benutzerdatenbank import benutzerordner  # noqa: E402
from akufora.oberflaeche import fenster, merkliste, selbsttest  # noqa: E402
from akufora.oberflaeche.fenster import _melde_fehler, uebersetze_qt  # noqa: E402
from akufora_start.programm import Dateiwunsch  # noqa: E402
from akufora_start.startbild import DUNKEL, HELL, LAEDT, Startbild  # noqa: E402


def test_selbsttest_benennt_was_fehlt(monkeypatch, tmp_path):
    bericht = tmp_path / "bericht.txt"
    monkeypatch.setattr("sys.argv", ["akufora", "--selbsttest", str(bericht)])
    monkeypatch.setattr(kern, "modul", None)
    monkeypatch.setattr(selbsttest, "TEILE", {"Kern": selbsttest._kern, "Leer": lambda: None})
    assert oberflaeche.starte() == 1
    text = bericht.read_text(encoding="utf-8")
    assert "FEHLER  Kern" in text and "C++ fehlt" in text and "ok      Leer" in text


def test_ausgaben_und_importe():
    pytest.importorskip("openskp")
    selbsttest._importe()
    selbsttest._rechnen_und_ausgeben()


def test_fehlerbericht(monkeypatch):
    monkeypatch.setattr(fenster, "_gemeldet", {})
    app = QApplication.instance() or QApplication([])
    assert uebersetze_qt(app)
    texte = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: texte.append(a[2]))
    fehler = ZeroDivisionError("Probe")
    _melde_fehler(type(fehler), fehler, None)
    _melde_fehler(type(fehler), fehler, None)
    inhalt = (benutzerordner() / "fehlerbericht.txt").read_text(encoding="utf-8")
    assert inhalt.count("ZeroDivisionError: Probe") == 1 and "fehlerbericht.txt" in texte[0]
    assert len(texte) == 1  # derselbe Fehler bei jeder Mausbewegung: eine Meldung genuegt
    anderer = ValueError("Probe")

    def waehrend_der_meldung(*a):
        texte.append(a[2])
        _melde_fehler(KeyError, KeyError("darunter"), None)

    monkeypatch.setattr(QMessageBox, "critical", waehrend_der_meldung)
    _melde_fehler(ValueError, anderer, None)
    assert len(texte) == 2  # keine zweite Meldung ueber der ersten, aber im Bericht steht beides
    inhalt = (benutzerordner() / "fehlerbericht.txt").read_text(encoding="utf-8")
    assert "ValueError: Probe" in inhalt and "darunter" in inhalt
    monkeypatch.setattr(fenster, "MELDEPAUSE_S", 0)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: texte.append(a[2]))
    _melde_fehler(ValueError, anderer, None)
    assert len(texte) == 3


def test_gewuenschte_datei_wartet_auf_das_fenster():
    """macOS meldet einen Doppelklick auch schon, bevor das Fenster da ist."""

    class Fensterersatz:
        def __init__(self):
            self.geladen, self.frei, self.geaendert, self.pfad = [], True, False, None

        def _darf_verwerfen(self):
            return self.frei

        def lade(self, pfad):
            self.geladen.append(pfad)

    wunsch = Dateiwunsch()
    wunsch.pfad = "a.akufora"
    wunsch.oeffne()
    wunsch.fenster = Fensterersatz()
    wunsch.oeffne()
    wunsch.oeffne()
    assert wunsch.fenster.geladen == ["a.akufora"]
    wunsch.fenster.frei = False  # nicht gespeichert, Nutzer bricht ab
    wunsch.pfad = "b.akufora"
    wunsch.oeffne()
    assert wunsch.fenster.geladen == ["a.akufora"]


def test_startbild_laedt_nur_qt():
    """Sonst erschiene es erst mit dem Fenster."""
    befehl = (
        "import sys, akufora_start.programm, akufora_start.startbild; "
        "print(sorted({m.split('.')[0] for m in sys.modules} & "
        "{'akufora', 'numpy', 'scipy', 'vtkmodules', 'matplotlib', 'h5py'}))"
    )
    lauf = subprocess.run(
        [sys.executable, "-c", befehl], capture_output=True, text=True, check=True
    )  # fmt: skip
    assert lauf.stdout.strip() == "[]"


@pytest.mark.parametrize("schema, farben", [("hell", HELL), ("dunkel", DUNKEL)])
def test_startbild_folgt_den_einstellungen(monkeypatch, schema, farben):
    app = QApplication.instance() or QApplication([])
    monkeypatch.delenv("AKUFORA_SPRACHE", raising=False)
    merkliste.merke_einstellungen({"sprache": "en", "farbschema": schema})
    bild = Startbild()
    try:
        bild.erscheine()
        assert bild.accessibleDescription() == LAEDT["en"]
        foto = bild.grab().toImage()
        assert foto.pixelColor(foto.width() // 2, 5).name() == farben[0]
        bild.melde("Gleich fertig")
        assert bild.grab().toImage() != foto
    finally:
        bild.close()
        merkliste.merke_einstellungen({"sprache": "system", "farbschema": "system"})
    app.processEvents()


def test_startbild_verschwindet_auch_wenn_der_start_scheitert(monkeypatch):
    import akufora_start

    QApplication.instance() or QApplication([])
    bilder = []

    def scheitert(app, bild):
        bilder.append(bild)
        assert bild.isVisible()
        raise RuntimeError("Probe")

    monkeypatch.setattr("sys.argv", ["akufora"])
    monkeypatch.setattr("akufora_start.programm.Programm", lambda _: None)
    monkeypatch.setattr(oberflaeche, "starte", scheitert)
    with pytest.raises(RuntimeError, match="Probe"):
        akufora_start.starte()
    assert not bilder[0].isVisible()
