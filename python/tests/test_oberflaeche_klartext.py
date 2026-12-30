# SPDX-License-Identifier: GPL-3.0-or-later
"""Namen aus fremden Projektdateien duerfen nirgends als HTML wirken, siehe `klartext`."""

import ast
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import Qt as QtText  # noqa: E402
from PySide6.QtGui import QTextDocumentFragment  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox  # noqa: E402

import akufora.oberflaeche  # noqa: E402
from akufora import Projekt, Publikumsflaeche, Quelle  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.klartext import Meldung, klar  # noqa: E402

BOESE = '<img src="file:///gibt/es/nicht.png"><a href="file:///x.exe">Hinweis</a>'
QUELLTEXTE = sorted(Path(akufora.oberflaeche.__file__).parent.glob("*.py"))


def _fest(knoten) -> bool:
    """Ob ein Text nur aus dem Programm selbst kommt."""
    if isinstance(knoten, ast.Constant):
        return True
    if isinstance(knoten, ast.Name | ast.Attribute):
        return getattr(knoten, "id", getattr(knoten, "attr", "")).isupper()
    if isinstance(knoten, ast.IfExp):
        return _fest(knoten.body) and _fest(knoten.orelse)
    if isinstance(knoten, ast.BinOp):
        return _fest(knoten.left) and _fest(knoten.right)
    if isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name):
        einfach = len(knoten.args) == 1 and not knoten.keywords
        return knoten.func.id == "klar" or (
            knoten.func.id == "_t" and einfach and isinstance(knoten.args[0], ast.Constant)
        )
    return False


@pytest.mark.parametrize("datei", QUELLTEXTE, ids=lambda d: d.stem)
def test_nur_sichere_bausteine(datei):
    if datei.name == "klartext.py":
        return
    for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
        ort = f"{datei.name}:{getattr(knoten, 'lineno', 0)}"
        if isinstance(knoten, ast.Name):
            assert knoten.id not in ("QLabel", "QMessageBox"), f"{ort}: siehe klartext.py"
        if isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute):
            if knoten.func.attr == "setToolTip":
                assert _fest(knoten.args[-1]), f"{ort}: Text in klar(…) einschließen"
            if knoten.func.attr == "showText":
                assert _fest(knoten.args[1]), f"{ort}: Text in klar(…) einschließen"


def test_klar():
    assert klar("Säle & Bühne < 3 m\nzweite Zeile") == "Säle & Bühne < 3 m\nzweite Zeile"
    assert QTextDocumentFragment.fromHtml(klar(BOESE)).toPlainText() == BOESE


def test_fremde_namen_im_fenster(monkeypatch, tmp_path):
    QApplication.instance() or QApplication([])
    p = Projekt(BOESE, quader(12, 8, 5, Material(BOESE, 0.2)))
    p.quellen = {BOESE: Quelle((1, 4, 3))}
    p.punkte_m[BOESE] = (8, 4, 1.2)
    p.publikum[BOESE] = Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)], 2.0)
    p.berechne(BOESE, "direktschall", flaeche=BOESE)
    p.speichere(tmp_path / "x.akufora")
    f = Fenster()
    gefragt = []
    knopf = QMessageBox.StandardButton
    monkeypatch.setattr(QMessageBox, "question", lambda *a: gefragt.append(a[2]) or knopf.Discard)
    try:
        f.lade(tmp_path / "x.akufora")
        assert BOESE in f.beschriftung.text()
        zweige = [f.baum.topLevelItem(i) for i in range(f.baum.topLevelItemCount())]
        eintraege = [z.child(i) for z in zweige for i in range(z.childCount())]
        boese = [e for e in eintraege if BOESE in e.text(0)]
        assert len(boese) >= 4
        for eintrag in boese:
            f.baum.setCurrentItem(eintrag)
            assert "<img" not in eintrag.toolTip(0)
            for feld in f.findChildren(QLabel):
                rein = feld.textFormat() == Qt.TextFormat.PlainText
                assert rein or not QtText.mightBeRichText(feld.text()), feld.text()
        f.geaendert = True
        assert f._darf_verwerfen()
        assert gefragt and "<a href" not in gefragt[-1]
    finally:
        f.geaendert = False
        f.close()


def test_eigene_meldung():
    QApplication.instance() or QApplication([])
    m = Meldung(text=BOESE)
    m.setInformativeText(BOESE)
    assert "<img" not in m.text() + m.informativeText()
