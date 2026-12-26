# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from datetime import date
from pathlib import Path

import h5py
import numpy as np
import pytest

from akufora import Benutzerdatenbank, lade_materialien, terzpegel
from akufora.benutzerdatenbank import benutzerordner
from akufora.lautsprecher import (
    RASTERFORM,
    Ballon,
    Lautsprecher,
    lade_lautsprecher,
    rasterrichtungen,
    speichere_lautsprecher,
)

HEUTE = date.today().isoformat()


def materialtabelle(pfad, *zeilen):
    pfad.write_text("\n".join(["kennung;name;herkunft;125;1000", *zeilen]), encoding="utf-8")
    return pfad


def boxtabelle(pfad, pegel=90, name="Größe 12", hersteller="Müller & Co"):
    runden = [f"{w};0;{pegel}" for w in range(0, 360, 10)]
    runden += [f"0;{w};{pegel}" for w in range(0, 360, 10)]
    kopf = [f"name;{name}", f"hersteller;{hersteller}", "herkunft;Test", "abstand_m;1"]
    pfad.write_text("\n".join([*kopf, "azimut;elevation;1000", *runden]), encoding="utf-8")
    return pfad


def test_ordner(monkeypatch, tmp_path):
    monkeypatch.setenv("AKUFORA_BENUTZERDATEN", str(tmp_path / "eigene"))
    assert benutzerordner() == tmp_path / "eigene"
    monkeypatch.delenv("AKUFORA_BENUTZERDATEN")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for variable in ("LOCALAPPDATA", "XDG_DATA_HOME"):
        monkeypatch.setenv(variable, str(tmp_path / variable))
    for system, ort in (
        ("win32", "LOCALAPPDATA/akufora"),
        ("darwin", "Library/Application Support/akufora"),
        ("linux", "XDG_DATA_HOME/akufora"),
    ):
        monkeypatch.setattr(sys, "platform", system)
        assert benutzerordner() == tmp_path / ort
    monkeypatch.delenv("XDG_DATA_HOME")
    assert benutzerordner() == tmp_path / ".local/share/akufora"
    # Daten aus der Zeit vor der Umbenennung bleiben in Gebrauch
    (tmp_path / ".local/share/raumakustik").mkdir(parents=True)
    assert benutzerordner() == tmp_path / ".local/share/raumakustik"
    (tmp_path / ".local/share/akufora").mkdir()
    assert benutzerordner() == tmp_path / ".local/share/akufora"


def test_materialien(tmp_path):
    db = Benutzerdatenbank(tmp_path / "db")
    assert len(db.materialien()) == 0 and not db.ordner.exists()
    pfad = materialtabelle(tmp_path / "m.csv", "a;Molton;Test;0,1;0,5", "b;Samt;Test;0,2;0,6")
    assert db.importiere_materialien(pfad) == ["a", "b"]

    # Neu geoeffnet: Daten sind noch da, die mitgelieferten kommen dazu
    db = Benutzerdatenbank(tmp_path / "db")
    molton = db.materialien()["a"]
    assert molton.absorptionsgrad == {125: 0.1, 1000: 0.5}
    assert (molton.originaldatei, molton.importdatum) == ("m.csv", HEUTE)
    assert len(db.alle_materialien()) == len(lade_materialien()) + 2

    # Vorhandenes nur auf Wunsch ueberschreiben, bei Fehlern nichts davon uebernehmen
    pfad = materialtabelle(tmp_path / "n.csv", "b;Neu;Test;0,3;0,3", "c;Filz;Test;0,3;0,3")
    with pytest.raises(ValueError, match="gibt es schon"):
        db.importiere_materialien(pfad)
    assert list(db.materialien()) == ["a", "b"]
    db.importiere_materialien(pfad, ersetzen=True)
    assert [e.name for e in db.materialien().values()] == ["Molton", "Neu", "Filz"]
    db.entferne_material("a")
    assert list(db.materialien()) == ["b", "c"]

    # Mitgelieferte Kennung: ebenfalls nur auf Wunsch, dann gilt der eigene Wert
    pfad = materialtabelle(tmp_path / "o.csv", "ptb-280;Eigener Putz;Test;0,3;0,3")
    with pytest.raises(ValueError, match="ptb-280"):
        db.importiere_materialien(pfad)
    db.importiere_materialien(pfad, ersetzen=True)
    assert db.alle_materialien()["ptb-280"].name == "Eigener Putz"

    # JSON ohne Importangaben bekommt sie beim Import
    lade_materialien().speichere(tmp_path / "alle.json")
    zweite = Benutzerdatenbank(tmp_path / "db2")
    zweite.importiere_materialien(tmp_path / "alle.json", ersetzen=True)
    assert {(e.originaldatei, e.importdatum) for e in zweite.materialien().values()} == {
        ("alle.json", HEUTE)
    }
    with pytest.raises(ValueError, match="nur als"):
        db.importiere_materialien(tmp_path / "m.xls")


def test_lautsprecherdatei(tmp_path):
    x, y, _ = rasterrichtungen().T
    werte = (0.6 + 0.4 * x)[:, None] * np.exp(1j * np.outer(y, np.linspace(0, 3, 28)))
    box = Lautsprecher(
        "Größe 12", np.linspace(80, 100, 28), Ballon(werte.reshape(*RASTERFORM, 28)), (50, 16000),
        "CC0", "Test", "Müller", "box.sofa", "2", "2026-12-24",
    )  # fmt: skip
    pfad = tmp_path / "box.h5"
    speichere_lautsprecher(box, pfad)
    zurueck = lade_lautsprecher(pfad)
    for feld in ("name", "bereich_hz", "lizenz", "herkunft", "hersteller", "originaldatei"):
        assert getattr(zurueck, feld) == getattr(box, feld)
    assert (zurueck.version, zurueck.importdatum) == ("2", "2026-12-24")
    punkte = np.random.default_rng(1).normal(size=(50, 3)) * 5
    ist, soll = (terzpegel([b.quelle((0, 0, 0), azimut_grad=20)], punkte) for b in (zurueck, box))
    np.testing.assert_allclose(ist, soll, atol=1e-4)
    np.testing.assert_allclose(
        zurueck.richtcharakteristik.werte, box.richtcharakteristik.werte, atol=1e-6
    )

    with h5py.File(pfad, "a") as datei:
        datei["betrag"][3, 4, 5] = np.nan
    with pytest.raises(ValueError, match="ungueltige Zahlen"):
        lade_lautsprecher(pfad)
    with h5py.File(pfad, "a") as datei:
        del datei["betrag"]
    with pytest.raises(ValueError, match="betrag fehlt"):
        lade_lautsprecher(pfad)
    with h5py.File(pfad, "a") as datei:
        datei.attrs["formatversion"] = 2
    with pytest.raises(ValueError, match="neuer"):
        lade_lautsprecher(pfad)
    with h5py.File(pfad, "a") as datei:
        datei.attrs["format"] = "anderes"
    with pytest.raises(ValueError, match="keine Lautsprecherdatei"):
        lade_lautsprecher(pfad)


def test_lautsprecher(tmp_path):
    db = Benutzerdatenbank(tmp_path / "db")
    assert db.lautsprecher() == {}
    pfad = boxtabelle(tmp_path / "box.csv")
    assert db.importiere_lautsprecher(pfad) == "mueller-co-groesse-12"
    angaben = db.lautsprecher()["mueller-co-groesse-12"]
    assert (angaben["name"], angaben["hersteller"]) == ("Größe 12", "Müller & Co")
    assert (angaben["originaldatei"], angaben["importdatum"]) == ("box.csv", HEUTE)
    assert db.lade_lautsprecher("mueller-co-groesse-12").pegel_1m_db[17] == pytest.approx(90)

    boxtabelle(pfad, pegel=95)
    with pytest.raises(ValueError, match="gibt es schon"):
        db.importiere_lautsprecher(pfad)
    db.importiere_lautsprecher(pfad, ersetzen=True)
    assert db.lade_lautsprecher("mueller-co-groesse-12").pegel_1m_db[17] == pytest.approx(95)
    # Weitergabe an eine andere Datenbank im eigenen Format; Herkunft bleibt erhalten
    zweite = Benutzerdatenbank(tmp_path / "db2")
    zweite.importiere_lautsprecher(db.ordner / "lautsprecher/mueller-co-groesse-12.h5", "kopie")
    assert zweite.lautsprecher()["kopie"] == angaben
    # Hersteller steht nicht doppelt in der Kennung
    boxtabelle(pfad, name="Acme X8", hersteller="ACME")
    assert db.importiere_lautsprecher(pfad) == "acme-x8"

    # Fehlender Hersteller wird gemeldet und laesst sich angeben
    boxtabelle(pfad, name="Messung_7", hersteller="")
    with pytest.warns(UserWarning, match="keinen Hersteller"):
        assert db.importiere_lautsprecher(pfad) == "messung-7"
    db.entferne_lautsprecher("messung-7")
    zweite.importiere_lautsprecher(pfad, name="X9", hersteller="Acme")
    assert zweite.lautsprecher()["acme-x9"]["hersteller"] == "Acme"

    # Eine beschaedigte Datei verdeckt die anderen nicht
    (db.ordner / "lautsprecher/kaputt.h5").write_bytes(b"kein HDF5")
    with pytest.warns(UserWarning, match="kaputt.h5"):
        assert list(db.lautsprecher()) == ["acme-x8", "mueller-co-groesse-12"]
    db.entferne_lautsprecher("acme-x8")
    with pytest.raises(KeyError):
        db.lade_lautsprecher("acme-x8")
    for kennung in ("../fremd", "a/b", "", "C:x", "a."):
        with pytest.raises(ValueError, match="Kennung"):
            db.entferne_lautsprecher(kennung)
    with pytest.raises(ValueError, match="nur als"):
        db.importiere_lautsprecher(tmp_path / "box.gll")


def test_abbruch_laesst_alte_datei(tmp_path, monkeypatch):
    db = Benutzerdatenbank(tmp_path)
    pfad = boxtabelle(tmp_path / "box.csv")
    kennung = db.importiere_lautsprecher(pfad)

    def bricht_ab(box, ziel):
        Path(ziel).write_bytes(b"halb")
        raise OSError("Platte voll")

    monkeypatch.setattr("akufora.benutzerdatenbank.speichere_lautsprecher", bricht_ab)
    with pytest.raises(OSError, match="Platte voll"):
        db.importiere_lautsprecher(pfad, ersetzen=True)
    assert db.lade_lautsprecher(kennung).name == "Größe 12"
    assert [p.name for p in (tmp_path / "lautsprecher").iterdir()] == [f"{kennung}.h5"]
