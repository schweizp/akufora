# SPDX-License-Identifier: GPL-3.0-or-later
"""Saal im Fenster bauen und spaeter aendern."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt  # noqa: E402
from akufora.materialien import Eintrag  # noqa: E402
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.saaldialog import ARTEN, KURZNAMEN, Saaldialog  # noqa: E402
from akufora.saalplan import TEILE, Saalplan, Teil  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(app):
    d = Saaldialog()
    yield d
    d.deleteLater()


@pytest.fixture
def f(app):
    f = fenster.Fenster(Projekt("x"))
    yield f
    f.geaendert = False
    f.close()


def ok(d):
    return d.knoepfe.button(d.knoepfe.StandardButton.Ok)


def test_masse_dach_und_trapez(dialog):
    assert dialog.raum.volumen_m3 == pytest.approx(20 * 12 * 6)
    dialog.laenge.setValue(30)
    dialog.dach.setCurrentIndex(dialog.dach.findData("sattel"))
    assert not dialog.first.isHidden() and dialog.first.value() == 8
    dialog.trapez.setChecked(True)
    assert dialog.hinten.value() == 12
    dialog.hinten.setValue(18)
    dialog.baue()
    # First quer ueber die Mitte des Rechtecks um den Grundriss, 18 m breit
    assert dialog.plan == Saalplan(30, 12, 6, 18, "sattel", 8)
    assert "Volumen" in dialog.stand.text() and ok(dialog).isEnabled()
    dialog.first.setValue(5)
    dialog.baue()
    assert "First" in dialog.stand.text() and not ok(dialog).isEnabled()


def test_jedes_teil_laesst_sich_einfuegen_und_passt_in_kleine_und_grosse_saele(dialog):
    assert set(ARTEN) == set(TEILE)
    for laenge, breite, hoehe in ((8, 6, 3), (20, 12, 6), (60, 35, 14)):
        dialog.neu.click()
        for feld, wert in ((dialog.laenge, laenge), (dialog.breite, breite), (dialog.hoehe, hoehe)):
            feld.setValue(wert)
        for art in ARTEN:
            dialog.fuege_ein(art)
            dialog.baue()
            assert dialog.raum is not None, (art, laenge, dialog.stand.text())
            assert "außerhalb" not in dialog.stand.text(), (art, laenge, dialog.stand.text())
            if laenge < 10:  # fuer alles zusammen zu klein
                dialog.weg.click()
        assert len(dialog.plan.teile) == (len(ARTEN) if laenge > 10 else 0)
        assert not dialog.grab().isNull()


def test_teile_umbenennen_aendern_und_loeschen(dialog):
    dialog.fuege_ein("rang")
    dialog.fuege_ein("rang")
    assert [t.name for t in dialog.plan.teile] == ["Rang", "Rang 2"]
    felder = dialog._felder
    assert felder["abstand_m"].isHidden()
    felder["seite"].setCurrentIndex(felder["seite"].findData("links"))
    assert not felder["abstand_m"].isHidden()
    felder["laenge_m"].setValue(2.5)
    felder["name"].setText("Empore")
    teil = dialog.plan.teile[1]
    assert (teil.name, teil.masse["seite"], teil.masse["laenge_m"]) == ("Empore", "links", 2.5)
    assert dialog.liste.item(1).text() == "Empore"
    felder["name"].setText("Rang")
    dialog.baue()
    assert "gibt es schon" in dialog.stand.text() and not ok(dialog).isEnabled()
    dialog.weg.click()
    dialog.baue()
    assert [t.name for t in dialog.plan.teile] == ["Rang"] and ok(dialog).isEnabled()


def test_teil_ausserhalb_wird_gemeldet(dialog):
    dialog.fuege_ein("buehne")
    dialog._felder["abstand_m"].setValue(50)
    dialog.baue()
    assert "„Bühne“ liegt außerhalb" in dialog.stand.text() and ok(dialog).isEnabled()


def test_bauen_aendern_und_zuruecknehmen(f, monkeypatch):
    """Beim Aendern bleiben die Materialien, und alles zusammen ist ein Schritt."""
    plan = [Saalplan(teile=[Teil("buehne", "Bühne")])]

    def fertig(dialog):
        dialog._setze(plan[0])
        return True

    monkeypatch.setattr(Saaldialog, "exec", fertig)
    assert f.saal.text() == "Saa&l bauen …"
    f.saal.trigger()
    assert f.saal.text() == "Saa&l ändern …" and f.projekt.saalplan == plan[0]
    holz = Eintrag("h", "Holz", "", {1000.0: 0.2}, "Test")
    f.projekt.raum = bearbeiten.weise_zu(f.projekt.raum, "Bühne", holz)
    vorher = f.projekt.raum
    plan[0] = Saalplan(laenge_m=25, teile=[Teil("buehne", "Bühne"), Teil("rang", "Rang")])
    f.saal.trigger()
    schichten = bearbeiten.schichten(f.projekt.raum)
    assert schichten["Bühne"].materialtext == "Holz" and not schichten["Rang"].zugewiesen
    f.zurueck.trigger()
    assert f.projekt.raum is vorher and f.projekt.saalplan.laenge_m == 20

    # Umbenannte Schichten gingen verloren: erst fragen
    f._benenne_schicht_um("Bühne", "Podest")
    fragen = []
    antwort = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort)
    f.saal.trigger()
    assert "Podest" in fragen[0] and f.projekt.saalplan.laenge_m == 20


def test_importiertes_modell_hat_keinen_bauplan(f):
    f._setze_raum(bearbeiten.rechtecksaal(8, 6, 3), plan=Saalplan(8, 6, 3))
    f._setze_raum(bearbeiten.rechtecksaal(9, 6, 3), "Modell")
    assert f.projekt.saalplan is None and "bauen" in f.saal.text()


def test_kurznamen_gehoeren_zu_arten():
    assert set(KURZNAMEN) <= set(ARTEN)
