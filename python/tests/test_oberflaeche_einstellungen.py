# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog Einstellungen: merken, anwenden und wo die Werte wirken."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox  # noqa: E402
from test_oberflaeche_abfrage import Ansicht  # noqa: E402

from akufora import gpu  # noqa: E402
from akufora.oberflaeche import einstellungen, fenster, merkliste  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.sprache import uebersetze as _t  # noqa: E402


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(einstellungen, "_VON_AUSSEN", False)
    monkeypatch.setenv(einstellungen.UMGEBUNG, "auto")  # stellt den alten Wert wieder her
    app = QApplication.instance() or QApplication([])
    yield app
    merkliste.merke_einstellungen({"farbschema": "system"})
    einstellungen.wende_an()


def waehle(dialog, **werte):
    for name, wert in werte.items():
        feld = dialog.felder[name]
        feld.setCurrentIndex(feld.findData(wert))


def test_merkt_und_wendet_an(app):
    assert [einstellungen.lies(n) for n in einstellungen.MOEGLICH] == [
        "system", "de", "system", "boden", "70", "fest", "10", "verschiebt", "vor", "auto",
    ]  # fmt: skip
    dialog = einstellungen.Einstellungen()
    waehle(dialog, ausgabesprache="en", grafikkarte="aus", farbschema="dunkel")
    dialog.reject()
    assert einstellungen.lies("ausgabesprache") == "de" and gpu.wahl() == "auto"
    dialog.accept()
    assert gpu.wahl() == "aus" and not gpu.lohnt_sich(10_000, 1_000_000)
    dialog = einstellungen.Einstellungen()
    assert [f.currentData() for f in dialog.felder.values()] == [
        "system", "en", "dunkel", "boden", "70", "fest", "10", "verschiebt", "vor", "aus",
    ]  # fmt: skip
    merkliste.merke("projekt.akufora")  # anderes in derselben Datei laesst sie stehen
    assert einstellungen.lies("grafikkarte") == "aus"


def test_unbekannte_werte_in_der_datei(app):
    merkliste.merke_einstellungen({"grafikkarte": "turbo", "farbschema": 3})
    assert (
        einstellungen.lies("grafikkarte") == "auto" and einstellungen.lies("farbschema") == "system"
    )
    merkliste._schreibe(einstellungen=[1])
    assert einstellungen.lies("ausgabesprache") == "de"


def test_variable_von_aussen_geht_vor(app, monkeypatch):
    monkeypatch.setattr(einstellungen, "_VON_AUSSEN", True)
    monkeypatch.setenv(einstellungen.UMGEBUNG, "aus")
    dialog = einstellungen.Einstellungen()
    feld = dialog.felder["grafikkarte"]
    assert not feld.isEnabled() and feld.currentData() == "aus"
    dialog.accept()
    assert gpu.wahl() == "aus" and "grafikkarte" not in merkliste.einstellungen()


def test_grafikkarte_pruefen(app, monkeypatch):
    dialog = einstellungen.Einstellungen()
    monkeypatch.setattr(gpu, "pruefe", lambda alle: f"Karte {alle}")
    dialog._pruefe()
    assert "„Karte False“ rechnet richtig" in dialog.befund.text()

    def ohne(alle):
        raise gpu.Fehlt("Keine passende Grafikkarte gefunden")

    monkeypatch.setattr(gpu, "pruefe", ohne)
    dialog._pruefe()
    assert "Prozessor. Keine passende" in dialog.befund.text()


def test_sprache_gilt_fuer_tabellen_und_report(app, monkeypatch, tmp_path):
    projekt = beispielprojekt()
    projekt.berechne("D", "direktschall")
    f = fenster.Fenster(projekt)
    merkliste.merke_einstellungen({"ausgabesprache": "en"})
    pfad = tmp_path / "tabelle.csv"
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: (a[3][0], True))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(pfad), a[-1]))
    f._exportiere_csv()
    kopf = pfad.read_text(encoding="utf-8-sig").splitlines()[0]
    assert "Position" in kopf and "Platz" not in kopf
    gezeigt = []
    monkeypatch.setattr(
        fenster.Reportangaben, "exec", lambda self: gezeigt.append(self.sprache.currentData())
    )
    f._erstelle_report()
    assert gezeigt == ["en"]
    f.geaendert = False
    f.close()


def test_publikumsflaechen_in_ohrhoehe(app, monkeypatch):
    fenster_ = fenster.Fenster(beispielprojekt(), Ansicht())
    szene = fenster_._ansicht.szene
    assert not szene.hebt
    dialog = einstellungen.Einstellungen()
    deckkraft = dialog.felder["kartendeckkraft"]
    assert not deckkraft.isEnabled() and deckkraft.itemText(0) == "20 %"
    waehle(dialog, publikumshoehe="ohr", kartendeckkraft="40")
    assert deckkraft.isEnabled()

    def bestaetige(dialog):
        waehle(dialog, publikumshoehe="ohr", kartendeckkraft="40")
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(einstellungen.Einstellungen, "exec", bestaetige)
    fenster_._stelle_ein()
    assert szene.hebt and szene.kartendeckkraft == 0.4
    fenster_.close()
    neu = fenster.Fenster(beispielprojekt(), Ansicht())  # gilt auch nach dem Neustart
    assert neu._ansicht.szene.hebt
    neu._blicke_vom_platz(next(iter(neu.projekt.punkte_m)))
    assert not neu._ansicht.szene.hebt  # der Blick ginge genau laengs der Karte
    neu._blicke("oben")
    assert neu._ansicht.szene.hebt
    neu.close()
    merkliste.merke_einstellungen({"publikumshoehe": "boden", "kartendeckkraft": "70"})


def test_ohrhoehe_aus_der_werkzeugleiste(app):
    fenster_ = fenster.Fenster(beispielprojekt(), Ansicht())
    szene, schalter, deckkraft = fenster_._ansicht.szene, fenster_.ohrhoehe, fenster_.deckkraft
    assert not schalter.isChecked() and not deckkraft.isEnabled()
    assert deckkraft.currentText() == _t("Karte {prozent} %", prozent=70)
    ((_, (feld,)), _) = fenster_._schalterteile
    assert not feld.isVisible()
    schalter.trigger()
    assert feld.isVisible()
    assert szene.hebt and szene.kartendeckkraft == 0.7 and deckkraft.isEnabled()
    deckkraft.setCurrentIndex(deckkraft.findData("30"))
    assert szene.kartendeckkraft == 0.3
    # Dieselbe Wahl wie im Dialog, auch nach dem Neustart
    dialog = einstellungen.Einstellungen()
    assert dialog.felder["publikumshoehe"].currentData() == "ohr"
    assert dialog.felder["kartendeckkraft"].currentData() == "30"
    fenster_._blicke_vom_platz(next(iter(fenster_.projekt.punkte_m)))
    schalter.trigger()
    schalter.trigger()
    hinweis = _t("Beim Blick vom Hörplatz liegen Publikumsflächen auf dem Boden")
    assert fenster_.statusBar().currentMessage() == hinweis
    fenster_.close()
    neu = fenster.Fenster(beispielprojekt(), Ansicht())
    assert neu.ohrhoehe.isChecked() and neu.deckkraft.currentData() == "30"
    neu.ohrhoehe.trigger()
    assert not neu._ansicht.szene.hebt and einstellungen.lies("publikumshoehe") == "boden"
    neu.close()
    merkliste.merke_einstellungen({"publikumshoehe": "boden", "kartendeckkraft": "70"})


def test_dach_aus_werkzeugleiste_und_einstellungen(app, monkeypatch):
    ja = QMessageBox.StandardButton.Yes  # im Baumodus ein neuer Saal statt des Beispiels
    monkeypatch.setattr(QMessageBox, "question", lambda *a: ja)
    fenster_ = fenster.Fenster(beispielprojekt(), Ansicht())
    szene, hoehe, deckkraft = fenster_._ansicht.szene, fenster_.dachhoehe, fenster_.dachdeckkraft
    felder = fenster_._schalterteile[1][1]
    assert szene.kappt is None and not any(a.isVisible() for a in felder)
    assert (hoehe.value(), deckkraft.currentData()) == (3.0, "10")
    fenster_.dach.trigger()
    assert szene.kappt == szene._gekappt == (3.0, 0.1) and all(a.isVisible() for a in felder)
    hoehe.setValue(4.5)
    deckkraft.setCurrentIndex(deckkraft.findData("0"))
    assert szene._gekappt == (4.5, 0.0) and szene._oberhalb.any()
    hoehe.setValue(20.0)  # der Saal ist 9 m hoch
    assert "9,00 m" in fenster_.statusBar().currentMessage()
    fenster_.setze_modus("bauen")
    assert szene.kappt is None and not any(a.isVisible() for a in felder)
    fenster_.setze_modus("rechnen")
    assert szene.kappt == (20.0, 0.0) and all(a.isVisible() for a in felder)
    fenster_.close()

    def bestaetige(dialog):
        assert dialog.dachhoehe.value() == 20.0 and dialog.dachhoehe.isEnabled()
        waehle(dialog, dachdeckkraft="30")
        dialog.dachhoehe.setValue(5.0)
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(einstellungen.Einstellungen, "exec", bestaetige)
    neu = fenster.Fenster(beispielprojekt(), Ansicht())  # gilt auch nach dem Neustart
    assert neu.dach.isChecked() and neu._ansicht.szene._gekappt == (20.0, 0.0)
    neu._stelle_ein()
    assert neu._ansicht.szene._gekappt == (5.0, 0.3) and neu.dachhoehe.value() == 5.0
    neu.dach.trigger()
    assert neu._ansicht.szene._gekappt is None and einstellungen.lies("dach") == "fest"
    neu.close()
    merkliste.merke_einstellungen({"dachhoehe_m": "hoch"})  # Unsinn in der Datei
    assert einstellungen.dachhoehe_m() == 3.0
    merkliste.merke_einstellungen({"dachdeckkraft": "10", "dachhoehe_m": 3.0})


def test_rahmen_um_schalter_und_felder(app):
    fenster_ = fenster.Fenster(beispielprojekt(), Ansicht())
    fenster_.resize(3000, 700)  # die Schrift ohne Bildschirm ist breit
    fenster_.show()
    leiste = fenster_.leiste
    assert not leiste.rahmen()
    fenster_.ohrhoehe.trigger()
    fenster_.dach.trigger()
    app.processEvents()
    karte, dach = leiste.rahmen()
    assert not karte.intersects(dach)
    ort = [w.geometry() for w in (fenster_.deckkraft, fenster_.dachhoehe, fenster_.dachdeckkraft)]
    assert [karte.contains(o) for o in ort] == [True, False, False]
    assert [dach.contains(o) for o in ort] == [False, True, True]
    assert dach.contains(leiste.widgetForAction(fenster_.dach).geometry())
    # Ueberall gleich breit und mit Luft zum Rand der Leiste und zueinander
    assert {o.height() for o in ort} == {karte.height() - 2 * leiste.LUFT}
    assert leiste.rect().adjusted(0, 1, 0, -1).contains(dach) and karte.right() + 3 < dach.left()
    # Der ganze Rahmen ist gezeichnet, nicht nur der Teil mit dem neuen Feld
    assert leiste._gemalt == [karte, dach]
    fenster_.resize(900, 700)  # die Felder rutschen in den Ueberlauf
    app.processEvents()
    assert len(leiste.rahmen()) < 2
    fenster_.close()
    merkliste.merke_einstellungen({"publikumshoehe": "boden", "dach": "fest"})
