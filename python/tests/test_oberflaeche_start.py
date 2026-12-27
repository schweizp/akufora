# SPDX-License-Identifier: GPL-3.0-or-later
"""Selbsttest und Fehlerbericht des fertigen Programms."""

import os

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
from akufora.oberflaeche import selbsttest  # noqa: E402
from akufora.oberflaeche.fenster import Dateiwunsch, _melde_fehler, uebersetze_qt  # noqa: E402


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
    app = QApplication.instance() or QApplication([])
    assert uebersetze_qt(app)
    texte = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: texte.append(a[2]))
    fehler = ZeroDivisionError("Probe")
    _melde_fehler(type(fehler), fehler, None)
    _melde_fehler(type(fehler), fehler, None)
    inhalt = (benutzerordner() / "fehlerbericht.txt").read_text(encoding="utf-8")
    assert inhalt.count("ZeroDivisionError: Probe") == 2 and "fehlerbericht.txt" in texte[0]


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
