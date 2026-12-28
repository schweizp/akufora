# SPDX-License-Identifier: GPL-3.0-or-later
"""Viele Lautsprecher und Materialien auf einmal: ZIP, Ordner, Verzeichnis der Datenbank."""

import json
import zipfile

import numpy as np
import pytest

from akufora import Benutzerdatenbank, fortschritt, lade_materialien
from akufora import benutzerdatenbank as modul
from akufora import sammelimport as si
from akufora.import_lautsprecher_csv import VIEWER_KOPF, lade_lautsprecher_csv
from akufora.sammelimport import importiere_sammlung

STOFFE = (
    "kennung;name;herkunft;125;1000\nmolton-x;Molton X;Test;0,1;0,5\nsamt-x;Samt X;Test;0,2;0,6"
)


def box(name="Box 12", hersteller="Acme", pegel=90):
    runden = [f"{w};0;{pegel}" for w in range(0, 360, 10)]
    runden += [f"0;{w};{pegel}" for w in range(0, 360, 10)]
    kopf = [f"name;{name}", f"hersteller;{hersteller}", "herkunft;Test", "abstand_m;1"]
    return "\n".join([*kopf, "azimut;elevation;1000", *runden])


def viewer(trenner=",", frequenzen=(500, 1000), luecke=None):
    """Tabelle wie aus dem GLL Viewer, der Pegel faellt mit dem Winkel zur Achse."""
    zeilen = ["name,T10", "hersteller,Acme"] if trenner == "," else ["name;T10", "hersteller;Acme"]
    zeilen.append(trenner.join(VIEWER_KOPF))
    for m in range(0, 360, 10):
        for p in range(0, 181, 10):
            for f in (*frequenzen, 12500):
                werte = (m, p, f, 90 - p / 10 + f / 1000, p / 2)
                if (m, p, f) != luecke:
                    zeilen.append(trenner.join(f"{w:g}" for w in werte))
    text = "\n".join(zeilen)
    return text if trenner == "," else text.replace(".", ",")


def packe(pfad, **dateien):
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as archiv:
        for name, inhalt in dateien.items():
            archiv.writestr(name, inhalt)
    return pfad


@pytest.fixture
def db(tmp_path):
    return Benutzerdatenbank(tmp_path / "db")


def test_gemischte_zip(db, tmp_path):
    material = {"format": "akufora-materialien", "version": 1, "materialien": []}
    vorlage = json.loads(json.dumps(material))
    quelle = packe(tmp_path / "alles.zip", **{
        "Acme/box12.csv": box(),
        "Acme/viewer.csv": viewer(),
        "Stoffe/stoffe.csv": STOFFE,
        "leer.json": json.dumps(vorlage),
        "Boxenliste.csv": "Hersteller;Box;Datei\nAcme;Box 12;Acme/box12.csv",
        "Zuerst lesen.txt": "Hallo",
        "__MACOSX/Acme/._box12.csv": "x",
        "kaputt.csv": "name;Kaputt\nherkunft;Test\nabstand_m;1\nazimut;elevation;1000\n0;0;abc",
        "kaputt.json": "{",
    })  # fmt: skip
    e = importiere_sammlung(quelle, db)
    assert e.lautsprecher == ["acme-box-12", "acme-t10"]
    assert e.materialien == ["molton-x", "samt-x"]
    assert sorted(e.beilagen) == ["Boxenliste.csv", "Zuerst lesen.txt"]
    assert "keine Zahl" in e.fehler["kaputt.csv"] and "JSON" in e.fehler["kaputt.json"]
    assert set(e.fehler) == {"kaputt.csv", "kaputt.json"} and not e.vorhanden
    angaben = db.lautsprecher()["acme-box-12"]
    assert (angaben["name"], angaben["originaldatei"]) == ("Box 12", "box12.csv")
    assert db.materialien()["samt-x"].originaldatei == "stoffe.csv"
    np.testing.assert_allclose(db.lade_lautsprecher("acme-box-12").pegel_1m_db, 90)


def test_nochmals_importieren(db, tmp_path):
    quelle = packe(tmp_path / "a.zip", **{"b.csv": box(), "s.csv": STOFFE})
    importiere_sammlung(quelle, db)
    quelle = packe(tmp_path / "a.zip", **{"b.csv": box(pegel=95), "s.csv": STOFFE})
    e = importiere_sammlung(quelle, db)
    assert not e.lautsprecher and not e.materialien
    assert sorted(e.vorhanden) == ["acme-box-12", "molton-x", "samt-x"]
    np.testing.assert_allclose(db.lade_lautsprecher("acme-box-12").pegel_1m_db, 90)
    e = importiere_sammlung(quelle, db, ersetzen=True)
    assert e.lautsprecher == ["acme-box-12"] and len(e.materialien) == 2 and not e.vorhanden
    np.testing.assert_allclose(db.lade_lautsprecher("acme-box-12").pegel_1m_db, 95)


def test_mitgelieferte_materialien_bleiben(db, tmp_path):
    kennung = next(iter(lade_materialien()))
    text = f"kennung;name;herkunft;1000\n{kennung};Anders;Test;0,9\nneu-x;Neu;Test;0,5"
    e = importiere_sammlung(packe(tmp_path / "a.zip", **{"s.csv": text}), db)
    assert (e.materialien, e.vorhanden) == (["neu-x"], [kennung])
    assert db.alle_materialien()[kennung].name != "Anders"


def test_gleicher_name_aus_verschiedenen_dateien(db, tmp_path):
    """Zwei Ausfuehrungen einer Box bleiben beide, dieselbe Datei an zwei Orten nur einmal."""
    dateien = {
        "x/hoch.csv": box(pegel=90),
        "x/quer.csv": box(pegel=92),
        "y/quer.csv": box(pegel=92),
    }
    quelle = packe(tmp_path / "a.zip", **dateien)
    e = importiere_sammlung(quelle, db)
    assert e.lautsprecher == ["acme-box-12", "acme-box-12-2"] and e.vorhanden == ["acme-box-12-2"]
    e = importiere_sammlung(quelle, db, ersetzen=True)
    assert e.lautsprecher == ["acme-box-12", "acme-box-12-2"] and len(db.lautsprecher()) == 2


def test_ordner_mit_zip_und_einzelne_datei(db, tmp_path):
    ordner = tmp_path / "daten"
    (ordner / "unter").mkdir(parents=True)
    (ordner / "unter/b.csv").write_text(box("A"), encoding="utf-8")
    packe(ordner / "c.zip", **{"d.csv": box("B")})
    staende = []
    fortschritt.empfange(lambda schritt, anteil: staende.append((schritt, anteil)))
    try:
        e = importiere_sammlung(ordner, db)
    finally:
        fortschritt.empfange(None)
    assert sorted(e.lautsprecher) == ["acme-a", "acme-b"]
    assert [s for s, _ in staende] == ["d.csv", "b.csv"]
    anteile = [a for _, a in staende]
    assert anteile == sorted(anteile) and 0 <= anteile[0] and anteile[-1] < 1
    (tmp_path / "einzeln.csv").write_text(box("C"), encoding="utf-8")
    assert importiere_sammlung(tmp_path / "einzeln.csv", db).lautsprecher == ["acme-c"]


def test_pfade_aus_dem_archiv_gelten_nicht(db, tmp_path):
    namen = ["../../boese.csv", "C:\\Windows\\auch.csv", "/etc/drei.csv"]
    quelle = packe(tmp_path / "a.zip", **{n: box(f"B{i}") for i, n in enumerate(namen)})
    ablage = tmp_path / "ablage"
    ablage.mkdir()
    e = importiere_sammlung(quelle, db, ablage=ablage)
    assert len(e.lautsprecher) == 3
    dateien = {a["originaldatei"] for a in db.lautsprecher().values()}
    assert dateien == {"boese.csv", "auch.csv", "drei.csv"}
    assert not list(ablage.iterdir()) and not list(tmp_path.rglob("boese.csv"))


def test_zu_grosse_und_unlesbare_dateien(db, tmp_path, monkeypatch):
    monkeypatch.setattr(si, "GROESSTE_DATEI", 5000)
    quelle = packe(tmp_path / "a.zip", **{"gross.csv": "0" * 6000, "s.csv": STOFFE})
    e = importiere_sammlung(quelle, db)
    assert "größer" in e.fehler["gross.csv"] and len(e.materialien) == 2
    (tmp_path / "x.zip").write_bytes(b"kein Archiv")
    with pytest.raises(ValueError, match="keine lesbare ZIP"):
        importiere_sammlung(tmp_path / "x.zip", db)
    with pytest.raises(ValueError, match="gibt es nicht"):
        importiere_sammlung(tmp_path / "fehlt.zip", db)


def test_volles_laufwerk(db, tmp_path, monkeypatch):
    monkeypatch.setattr(si, "RESERVE", 1 << 80)
    with pytest.raises(ValueError, match="Speicherplatz"):
        importiere_sammlung(packe(tmp_path / "a.zip", **{"b.csv": box()}), db)


# Verzeichnis der Lautsprecher


def test_verzeichnis_erspart_das_lesen(db, tmp_path, monkeypatch):
    importiere_sammlung(packe(tmp_path / "a.zip", **{"a.csv": box("A"), "b.csv": box("B")}), db)
    vorher = db.lautsprecher()
    gelesen, lies = [], modul.lies_angaben
    monkeypatch.setattr(modul, "lies_angaben", lambda pfad: gelesen.append(pfad.stem) or lies(pfad))
    assert db.lautsprecher() == vorher and not gelesen
    modul._verzeichnisse.clear()  # wie nach einem Neustart
    assert db.lautsprecher() == vorher and not gelesen
    # Von Hand geloescht, geaendert oder beschaedigt: Es gilt, was im Ordner liegt
    (db.ordner / "lautsprecher/acme-a.h5").unlink()
    assert list(db.lautsprecher()) == ["acme-b"] and not gelesen
    (tmp_path / "b2.csv").write_text(box("B", pegel=95) + "\n", encoding="utf-8")
    db.importiere_lautsprecher(tmp_path / "b2.csv", ersetzen=True)
    assert db.lautsprecher()["acme-b"]["originaldatei"] == "b2.csv" and gelesen == ["acme-b"]
    modul._verzeichnisse.clear()
    (db.ordner / "lautsprecher" / modul.VERZEICHNIS).write_text("{", encoding="utf-8")
    assert list(db.lautsprecher()) == ["acme-b"]


# Schnelles Lesen der Viewer-Tabelle


@pytest.mark.parametrize("trenner", [",", ";"])
def test_viewer_schnell_wie_zeilenweise(tmp_path, monkeypatch, trenner):
    from akufora import import_lautsprecher_csv as leser

    pfad = tmp_path / "v.csv"
    pfad.write_text(viewer(trenner), encoding="utf-8")
    schnell = lade_lautsprecher_csv(pfad)
    assert leser._lies_viewer_schnell(VIEWER_KOPF, viewer().splitlines()[3:], ",") is not None
    monkeypatch.setattr(leser, "_lies_viewer_schnell", lambda *_: None)
    langsam = lade_lautsprecher_csv(pfad)
    np.testing.assert_array_equal(schnell.pegel_1m_db, langsam.pegel_1m_db)
    np.testing.assert_array_equal(
        schnell.richtcharakteristik.werte, langsam.richtcharakteristik.werte
    )
    # auf Achse 90 dB + f / 1000, bei 90 Grad 9 dB weniger und 45 Grad spaeter
    np.testing.assert_allclose(schnell.pegel_1m_db[[14, 17]], [90.5, 91])
    seite = schnell.richtcharakteristik(np.array([[0.0, 1, 0]]), np.array([1000.0]))
    np.testing.assert_allclose(20 * np.log10(np.abs(seite)), -9, atol=1e-5)


def test_viewer_mit_luecke_nennt_den_fehler(tmp_path):
    pfad = tmp_path / "v.csv"
    pfad.write_text(viewer(luecke=(10, 20, 500)), encoding="utf-8")
    with pytest.raises(ValueError, match="Nicht jede Richtung"):
        lade_lautsprecher_csv(pfad)
