# SPDX-License-Identifier: GPL-3.0-or-later
"""XLD-Import in der Oberflaeche."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QMessageBox,
)

from akufora import (  # noqa: E402
    Hochpass,
    LineArray,
    Projekt,
    Quelle,
    kugel,
    lade_projekt,
    niere,
)
from akufora.oberflaeche import bearbeiten, fenster  # noqa: E402
from akufora.oberflaeche.anlagendialog import AUSLASSEN, Anlagenangaben  # noqa: E402
from akufora.report import _achspegel_dba  # noqa: E402

KOPF = '"FileType","Loudspeakers"\n"Format",4.1\n"LengthUnit","m"\n'


def eintrag(name, ort, modell, winkel="-10,90,0", pegel="-6", delay="0,0"):
    return (
        f'"Label","{name}"\n"Position",{ort}\n"Ver/Hor/Rot",{winkel}\n"Speaker","{modell}"\n'
        f'"Delay/Align",{delay}\n"dB 1m",{pegel}\n'
    )


ANLAGE = (
    eintrag("Main L", "0,-4,7", "LA-8")
    + eintrag("Main R", "0,4,7", "LA-8")
    + eintrag("Fill", "0,0,1", "Punkt 8", delay="5,0")
)


@pytest.fixture
def f(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("AKUFORA_BENUTZERDATEN", str(tmp_path / "nutzer"))
    f = fenster.Fenster(Projekt("x", raum=bearbeiten.rechtecksaal(20, 14, 10)))
    f.meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _e, _t, text: f.meldungen.append(text))
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


@pytest.fixture
def datei(tmp_path):
    def schreibe(inhalt=ANLAGE):
        pfad = tmp_path / "saal.xld"
        pfad.write_text(KOPF + inhalt, encoding="utf-8")
        return pfad

    return schreibe


def bedient(monkeypatch, aufgabe):
    """Statt den Dialog zu zeigen, fuehrt der Test aufgabe aus und klickt OK, falls moeglich."""

    def exec_(dialog):
        aufgabe(dialog)
        return int(dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok).isEnabled())

    monkeypatch.setattr(Anlagenangaben, "exec", exec_)


def test_anlage_ins_projekt(f, datei, monkeypatch, tmp_path):
    def bediene(d):
        assert d.modelle == ["LA-8", "Punkt 8"] and d.tafel.item(0, 1).text() == "2"
        d.ursprung[0].setValue(1)
        assert "Außerhalb des Raums (3 von 3): Main L, Main R, Fill" in d.lage.text()
        d.elemente[0].setValue(4)
        d.hoehe[0].setValue(0.25)
        d.pegel[0].setValue(130)
        d.typ[1].setCurrentText("Niere (einfach)")
        # 2 m hinter die Vorderwand, Mittelachse auf y = 7
        for feld, wert in zip(d.ursprung, (-2, -7, 0), strict=True):
            feld.setValue(wert)
        assert "Anlage: x 2,0 bis 2,0, y 3,0 bis 11,0, z 1,0 bis 7,0 m" in d.lage.text()
        assert "Alle 3 Lautsprecher liegen im Raum" in d.lage.text()

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei())
    assert not f.meldungen
    links, rechts = f.projekt.gruppen["Main L"], f.projekt.gruppen["Main R"]
    assert links.anzahl == 4 and links.hoehe_m == 0.25
    # Im Dialog steht der Summenpegel, wie ihn auch der Report nennt
    assert _achspegel_dba(links.element) == pytest.approx(130)
    assert (links.position_m, rechts.position_m) == ((2, 3, 7), (2, 11, 7))
    assert (links.azimut_grad, links.neigung_grad, links.verstaerkung_db) == (0, -10, -6)
    fill = f.projekt.quellen["Fill"]
    assert fill.richtcharakteristik is niere
    assert fill.pegel_1m_db == pytest.approx(94, abs=0.05)
    assert fill.verzoegerung_s == pytest.approx(0.005)
    assert f.speichere(tmp_path / "a.akufora")
    geladen = lade_projekt(tmp_path / "a.akufora")
    assert geladen.gruppen["Main R"].elemente() == rechts.elemente()
    f._zurueck()
    assert not f.projekt.quellen and not f.projekt.gruppen
    f._vor()
    assert set(f.projekt.gruppen) == {"Main L", "Main R"}


def test_vorhandene_nur_auf_wunsch_ersetzen(f, datei, monkeypatch):
    f.projekt.quellen["Fill"] = Quelle((1, 1, 1))
    haken = False

    def bediene(d):
        assert d.ersetzen.text().endswith(": Fill")
        d.ersetzen.setChecked(haken)

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei())
    assert list(f.projekt.quellen) == ["Fill"] and f.projekt.quellen["Fill"].position_m == (1, 1, 1)
    haken = True
    f.importiere_anlage(datei())
    assert len(f.projekt.quellen) == 3 and f.projekt.quellen["Fill"].position_m == (0, 0, 1)


def test_auslassen(f, datei, monkeypatch):
    f.projekt.quellen["Fill"] = Quelle((1, 1, 1))

    def bediene(d):
        d.typ[1].setCurrentText(AUSLASSEN)
        assert d.ersetzen.isHidden() and not d.pegel[1].isEnabled()

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei())
    assert set(f.projekt.quellen) == {"Fill", "Main L", "Main R"}
    assert f.projekt.quellen["Fill"].position_m == (1, 1, 1)

    def alles_aus(d):
        for typ in d.typ:
            typ.setCurrentText(AUSLASSEN)
        assert "Kein Lautsprecher" in d.lage.text()

    bedient(monkeypatch, alles_aus)
    f.importiere_anlage(datei())
    assert len(f.projekt.quellen) == 3


def test_array_als_vorlage(f, datei, monkeypatch):
    f.projekt.gruppen["PA"] = LineArray(
        Quelle((0, 0, 0)), (5, 5, 8), 0.3, [1, 3], verstaerkung_db=-9, verzoegerung_s=0.02,
        filter=Hochpass(80), gain_je_element_db=(0, 0, -2),
    )  # fmt: skip

    def bediene(d):
        d.typ[0].setCurrentText("wie „PA“")
        assert not d.elemente[0].isEnabled() and not d.pegel[0].isEnabled()

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei())
    links = f.projekt.gruppen["Main L"]
    assert links.splay_grad == (1, 3) and links.gain_je_element_db == (0, 0, -2)
    # Gain, Delay und EQ stehen in der Datei und zaehlen nicht doppelt
    assert (links.verstaerkung_db, links.verzoegerung_s, links.filter) == (-6, 0, ())
    assert f.projekt.gruppen["PA"].verstaerkung_db == -9


def test_gekippt(f, datei, monkeypatch):
    def bediene(d):
        d.elemente[0].setValue(2)
        assert "nicht seitlich kippen: Main L" in d.lage.text()

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei(eintrag("Main L", "3,3,3", "LA-8", winkel="0,90,90")))
    assert not f.projekt.gruppen and not f.meldungen
    bedient(monkeypatch, lambda d: None)
    f.importiere_anlage(datei())
    assert f.projekt.quellen["Main L"].rollen_grad == 0


def test_hinweise_erscheinen_nach_dem_import(f, datei, monkeypatch):
    bedient(monkeypatch, lambda d: None)
    f.importiere_anlage(datei(eintrag("Fill", "3,3,3", "x", winkel="0,90,90")))
    assert f.projekt.quellen["Fill"].rollen_grad == 90
    assert len(f.meldungen) == 1 and "Drehsinn" in f.meldungen[0]


@pytest.mark.parametrize("inhalt", ["", eintrag("A", "1,2", "x"), "Unsinn\n"])
def test_kaputte_datei(f, datei, inhalt):
    f.importiere_anlage(datei(inhalt))
    assert "lässt sich nicht importieren" in f.meldungen[0] and not f.projekt.quellen


def test_messdaten_aus_datei(f, datei, monkeypatch, tmp_path):
    csv = tmp_path / "la8.csv"
    zeilen = ["name;ohne", "herkunft;Test", "abstand_m;1", "Azimut;Elevation;1000"]
    zeilen += [f"{a};{e};90" for a in range(0, 360, 30) for e in range(-90, 91, 30)]
    csv.write_text("\n".join(zeilen), encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(csv), ""))
    vorschlaege = []

    def benenne(dialog):
        vorschlaege.append(dialog.name.text())
        return 1

    monkeypatch.setattr(QDialog, "exec", benenne)

    def bediene(d):
        d._hole_box(0)
        assert d.typ[0].currentText() == "LA-8" and not d.pegel[0].isEnabled()
        assert d.pegel[0].text() == "aus Messdaten"

    bedient(monkeypatch, bediene)
    f.importiere_anlage(datei())
    assert vorschlaege == ["LA-8"]
    assert f.projekt.quellen["Main L"].lautsprecher.name == "LA-8"
    # Beim naechsten Mal ist die Box schon gewaehlt
    namen = []
    bedient(monkeypatch, lambda d: namen.extend(t.currentText() for t in d.typ))
    f.importiere_anlage(datei())
    assert namen == ["LA-8", "Kugel (ungerichtet)"]


def test_passender_typ():
    typen = {**bearbeiten.EINFACH, "Muster x-14": "a", "Firma AL 4": "b", "Dual18": "c"}
    assert bearbeiten.passender_typ("Dual-18", typen) == "Dual18"
    assert bearbeiten.passender_typ("X-14", typen) == "Muster x-14"
    for fremd in ("4", "14", "", "Kugel"):
        erwartet = "Firma AL 4" if fremd == "4" else "Kugel (ungerichtet)"
        assert bearbeiten.passender_typ(fremd, typen) == erwartet
    assert bearbeiten.xld_vorlage(kugel, 120, 1, 0.3).pegel_1m_db == 120
