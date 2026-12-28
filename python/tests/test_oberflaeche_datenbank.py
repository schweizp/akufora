# SPDX-License-Identifier: GPL-3.0-or-later
"""Datenbank: Sammelimport, Baum mit Suche, Verwaltung und Wahl eines Lautsprechers."""

import os
import time
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Benutzerdatenbank, Projekt, Quelle  # noqa: E402
from akufora.oberflaeche import bearbeiten, datenbankdialog, dialoge  # noqa: E402
from akufora.oberflaeche.datenbankdialog import (  # noqa: E402
    Boxwahl,
    Datenbankfenster,
    Importdialog,
)
from akufora.oberflaeche.dialoge import Arrayangaben, Materialwahl  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.sammelimport import Sammelergebnis, importiere_sammlung  # noqa: E402

STOFFE = "\n".join([
    "kennung;name;kategorie;hersteller;herkunft;125;1000",
    "molton-x;Molton X;Vorhang;Webwerk;Test;0,1;0,5",
    "platte-x;Platte X;Decke;Plattwerk;Test;0,2;0,6",
])  # fmt: skip


def box(name, hersteller):
    runden = [f"{w};0;90" for w in range(0, 360, 10)] + [f"0;{w};90" for w in range(0, 360, 10)]
    kopf = [f"name;{name}", f"hersteller;{hersteller}", "herkunft;Test", "abstand_m;1"]
    return "\n".join([*kopf, "azimut;elevation;1000", *runden])


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def quelle(tmp_path):
    pfad = tmp_path / "sammlung.zip"
    with zipfile.ZipFile(pfad, "w") as archiv:
        for datei, name, wer in (
            ("a.csv", "K8", "Acme"), ("b.csv", "K12", "ACME"), ("c.csv", "Sub 18", "Bassbau"),
            ("d.csv", "Sub 18", "Bassbau"),
        ):  # fmt: skip
            archiv.writestr(datei, box(name, wer))
        archiv.writestr("stoffe.csv", STOFFE)
        archiv.writestr("kaputt.csv", "name;X\nazimut;elevation;1000\n0;0;x")
        archiv.writestr("liste.txt", "x")
    return pfad


@pytest.fixture
def gefuellt(app, quelle):
    importiere_sammlung(quelle)
    return Benutzerdatenbank()


def zweige(daten):
    """Sichtbare Zweige mit den Namen ihrer sichtbaren Eintraege."""
    aeste = [daten.baum.topLevelItem(i) for i in range(daten.baum.topLevelItemCount())]
    return {
        a.text(0): [a.child(i).text(0) for i in range(a.childCount()) if not a.child(i).isHidden()]
        for a in aeste
        if not a.isHidden()
    }


def test_import_im_eigenen_prozess(app, quelle):
    dialog = Importdialog([quelle])
    dialog.show()
    dialog.knopf.click()
    ende = time.monotonic() + 60
    while dialog.lauf is not None and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.02)
    assert dialog.ergebnis is not None, dialog.text.text()
    assert "4 Lautsprecher und 2 Materialien" in dialog.text.text()
    assert "Nicht lesbar: 1" in dialog.text.text()
    text = dialog.einzelheiten.toPlainText()
    assert "kaputt.csv: " in text and "liste.txt" in text
    assert len(Benutzerdatenbank().lautsprecher()) == 4
    assert dialog.ende.text() == "Schließen"
    dialog.reject()


class Lauf:
    stand = ("a.csv", 0.5)
    abgebrochen = False

    def __init__(self, *_):
        pass

    def abfrage(self):
        return None

    def brich_ab(self):
        self.abgebrochen = True


def test_import_abbrechen_und_scheitern(app, quelle):
    dialog = Importdialog([quelle], starte=Lauf)
    dialog.show()
    dialog.knopf.click()
    lauf = dialog.lauf
    dialog._frage_ab()
    assert dialog.balken.value() == 500 and "a.csv" in dialog.text.text()
    dialog.reject()  # auch das X am Fenster
    assert lauf.abgebrochen and dialog.isVisible() and "Abgebrochen" in dialog.text.text()
    dialog.reject()
    assert not dialog.isVisible()

    def scheitert(_):
        raise RuntimeError("Der Speicherplatz ist aufgebraucht")

    dialog = Importdialog([quelle], starte=type("L", (Lauf,), {"abfrage": scheitert}))
    dialog._beginne()
    dialog._frage_ab()
    assert "nicht vollständig: Der Speicherplatz" in dialog.text.text() and dialog.lauf is None


def test_zusammenfassung():
    text = datenbankdialog.zusammenfassung
    assert "keine Lautsprecher" in text(Sammelergebnis(beilagen=["a.txt"]))
    assert "Schon vorhanden und unverändert: 2" in text(Sammelergebnis(vorhanden=["a", "b"]))


def test_baum_und_suche(gefuellt):
    dialog = Boxwahl()
    daten, ok = dialog.daten, dialog.knoepfe.button(dialog.knoepfe.StandardButton.Ok)
    # Verschieden geschriebene Hersteller stehen in einem Zweig
    assert zweige(daten) == {"Acme (2)": ["K12", "K8"], "Bassbau (2)": ["Sub 18", "Sub 18"]}
    assert not ok.isEnabled()
    daten.waehle("acme-k8")
    assert dialog.kennung == "acme-k8" and ok.isEnabled()
    daten.suche.setText("bass 18")
    daten.filtere()
    assert zweige(daten) == {"Bassbau (2)": ["Sub 18", "Sub 18"]}
    assert dialog.kennung is None and not ok.isEnabled()  # der gewaehlte ist nicht mehr zu sehen
    assert daten.stand.text() == "2 von 4 passen zur Suche"
    daten.suche.setText("gibtsnicht")
    daten.filtere()
    assert "gibtsnicht" in daten.stand.text() and not zweige(daten)
    daten.suche.clear()
    daten.filtere()
    assert len(zweige(daten)) == 2


def test_leere_datenbank(app):
    assert "Noch keine Lautsprecher" in Boxwahl().daten.stand.text()


def test_verwalten_und_loeschen(gefuellt, monkeypatch):
    f = Datenbankfenster()
    assert str(gefuellt.ordner) in f.ort.text() and not f.loeschen.isEnabled()
    f.boxen.waehle("acme-k8")
    assert f.angaben.text().startswith("Quelle: Test") and f.loeschen.isEnabled()
    antwort = "Abbrechen"
    texte = []

    def exec_(frage):
        texte.append(frage.text())
        assert frage.defaultButton().text() == "Abbrechen"
        next(k for k in frage.buttons() if k.text() == antwort).click()

    monkeypatch.setattr(QMessageBox, "exec", exec_)
    f.loeschen.click()
    assert "K8" in texte[0] and "eigene Kopie" in texte[0] and len(gefuellt.lautsprecher()) == 4
    antwort = "Löschen"
    f.loeschen.click()
    assert "acme-k8" not in gefuellt.lautsprecher() and len(zweige(f.boxen)["ACME (1)"]) == 1

    f.reiter.setCurrentWidget(f.materialien)
    f.materialien.herkunft.setCurrentIndex(f.materialien.herkunft.findData(True))
    assert zweige(f.materialien) == {"Decke (1)": ["Platte X"], "Vorhang (1)": ["Molton X"]}
    f.materialien.ordnung.setCurrentIndex(1)
    assert set(zweige(f.materialien)) == {"Plattwerk (1)", "Webwerk (1)"}
    f.materialien.herkunft.setCurrentIndex(f.materialien.herkunft.findData(False))
    mitgeliefert = next(k for k, z in f.materialien._zeilen.items() if not z.eigen)
    f.materialien.waehle(mitgeliefert)
    assert not f.loeschen.isEnabled() and "Mitgeliefert" in f.angaben.text()
    f.materialien.herkunft.setCurrentIndex(0)
    f.materialien.waehle("molton-x")
    f.loeschen.click()
    assert list(gefuellt.materialien()) == ["platte-x"]


def test_gleiche_namen_sind_unterscheidbar(gefuellt):
    typen = bearbeiten.boxtypen()
    assert typen["Bassbau Sub 18 (c)"] == "bassbau-sub-18"
    assert typen["Bassbau Sub 18 (d)"] == "bassbau-sub-18-2"
    assert typen["Acme K8"] == "acme-k8"


def test_grosse_datenbank_steht_nicht_in_der_liste(gefuellt, monkeypatch):
    f = Fenster()
    f.setze_projekt(Projekt("Saal", quellen={"L": Quelle((0, 0, 3))}))
    f.waehle("quelle", "L")
    assert f.eigenschaften.felder["typ"].findText("Acme K8") >= 0
    monkeypatch.setattr(dialoge, "LISTE_MAX", 3)
    f.waehle("quelle", "L")
    assert f.eigenschaften.felder["typ"].findText("Acme K8") < 0
    monkeypatch.setattr(Boxwahl, "exec", lambda d: d.daten.waehle("acme-k8") or 1)
    f.eigenschaften.felder["datenbank"].click()
    f.eigenschaften.erledige()
    assert f.projekt.quellen["L"].lautsprecher.name == "K8"
    assert f.eigenschaften.felder["typ"].currentText() == "K8 (im Projekt)"
    f._zurueck()
    assert f.projekt.quellen["L"].lautsprecher is None
    dialog = Arrayangaben(bearbeiten.boxtypen())
    dialog.typ.frage()
    assert (dialog.typ.currentText(), dialog.typ.currentData()) == ("Acme K8", "acme-k8")
    f.geaendert = False
    f.close()


def test_materialwahl_nach_hersteller(gefuellt):
    dialog = Materialwahl("Wände")
    dialog.hersteller.setCurrentIndex(dialog.hersteller.findData("Webwerk"))
    offen = [z for z in range(dialog.liste.rowCount()) if not dialog.liste.isRowHidden(z)]
    assert [dialog.liste.item(z, 0).text() for z in offen] == ["Molton X"]
    dialog.suche.setText("Platte")
    assert "von „Webwerk“" in dialog.herkunft.text()
