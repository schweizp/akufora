# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik import (
    Benutzerdatenbank,
    Farbskala,
    Projekt,
    Publikumsflaeche,
    Quelle,
    lade_projekt,
    zeichne_karte,
)
from raumakustik.farbskala import VORDEFINIERT, farbzuordnung, lade_farbskalen, speichere_farbskalen

GRENZEN = np.array([80.0, 83, 86, 89])
AMPEL = Farbskala("Ampel", ["#ff0000", "#FFFF00", "#00ff00"], [80, 90, 110])
STUFEN = Farbskala("STI", ["#ff0000", "#ffff00", "#00ff00"], [0, 0.45, 0.6, 1], stufig=True)
PARKETT = [(2, 1, 0), (12, 1, 0), (12, 7, 0), (2, 7, 0)]


def farben(skala, werte, grenzen=GRENZEN, stufenlos=False):
    pytest.importorskip("matplotlib")
    werte = np.asarray(werte, dtype=float)
    tabelle, norm, _, pfeile = farbzuordnung(skala, grenzen, werte, stufenlos, "#d9d9d9")
    rgb = np.round(tabelle(norm(np.ma.masked_invalid(werte)))[:, :3] * 255).astype(int)
    return ["#{:02x}{:02x}{:02x}".format(*zeile) for zeile in rgb], pfeile


def test_eigene_skala_mit_werten():
    # Genau die Farbe am angegebenen Wert, dazwischen linear, ausserhalb die Randfarbe
    ist, pfeile = farben(AMPEL, [70, 80, 90, 110, 120, np.nan])
    assert ist == ["#ff0000", "#ff0000", "#ffff00", "#00ff00", "#00ff00", "#d9d9d9"]
    assert pfeile == "both"
    halb = int(farben(AMPEL, [85])[0][0][3:5], 16)
    assert halb == pytest.approx(127.5, abs=1)
    # Stufen: untere Grenze gehoert zur Stufe
    ist, pfeile = farben(STUFEN, [0, 0.44, 0.45, 0.59, 0.6, 0.99])
    assert ist == ["#ff0000"] * 2 + ["#ffff00"] * 2 + ["#00ff00"] * 2 and pfeile == "neither"
    assert farben(STUFEN, [-1, 2]) == (["#ff0000", "#00ff00"], "both")


@pytest.mark.parametrize("name", [*VORDEFINIERT, "eigene"])
def test_stufen_und_stufenlos(name):
    skala = Farbskala("Lila", ["#ffffff", "#800080"]) if name == "eigene" else name
    ist, pfeile = farben(skala, [80, 82.9, 83, 85.9, 86, 88.9])
    assert ist[0] == ist[1] != ist[2] == ist[3] != ist[4] == ist[5] and pfeile == "neither"
    # Werte unter der Skala bekommen eine eigene Farbe
    ist, pfeile = farben(skala, [-1e300, 80, 83, 86])
    assert len(set(ist)) == 4 and pfeile == "min"
    fliessend = farben(skala, np.linspace(80, 89, 60), stufenlos=True)[0]
    assert len(set(fliessend)) > 55


def test_helle_bis_dunkle_skalen_steigen_gleichmaessig():
    # Auch in Graustufen eindeutig; Regenbogenskalen koennen das nicht
    def helligkeit(name):
        ist = farben(name, np.linspace(80, 89, 50), stufenlos=True)[0]
        rgb = np.array([[int(f[i : i + 2], 16) for i in (1, 3, 5)] for f in ist])
        return np.diff(rgb @ [0.2126, 0.7152, 0.0722])

    assert np.all(helligkeit("blau") < 0.5)
    assert np.all(helligkeit("viridis") > -0.5) and np.all(helligkeit("cividis") > -0.5)
    for name in ("jet", "turbo"):
        assert helligkeit(name).min() < -2 and helligkeit(name).max() > 2


@pytest.mark.parametrize("angaben", [
    ("", ["#000000", "#ffffff"]), ("Jet", ["#000000", "#ffffff"]), ("a", ["#000000"]),
    ("a", ["rot", "#ffffff"]), ("a", ["#000000", "#ffffff"], [1]),
    ("a", ["#000000", "#ffffff"], [1, 1]), ("a", ["#000000", "#ffffff"], [1, np.nan]),
    ("a", ["#000000", "#ffffff"], [1, 2], True), ("a", ["#000000", "#ffffff"], None, True),
])  # fmt: skip
def test_ungueltig(angaben):
    with pytest.raises(ValueError):
        Farbskala(*angaben)


def test_datei(tmp_path):
    ohne = Farbskala("Größe", ["#000000", "#ffffff"])
    skalen = {s.name: s for s in (AMPEL, STUFEN, ohne)}
    speichere_farbskalen(skalen, tmp_path / "f.json")
    assert lade_farbskalen(tmp_path / "f.json") == skalen
    for text, meldung in (("[]", "keine Farbskalen"), (
        '{"format": "raumakustik-farbskalen", "version": 2}', "neuer"
    )):  # fmt: skip
        (tmp_path / "f.json").write_text(text)
        with pytest.raises(ValueError, match=meldung):
            lade_farbskalen(tmp_path / "f.json")


def test_benutzerdatenbank(tmp_path):
    db = Benutzerdatenbank(tmp_path / "db")
    assert db.farbskalen() == {} and db.standardfarbskala == "turbo" and not db.ordner.exists()
    db.speichere_farbskala(AMPEL)
    with pytest.raises(ValueError, match="gibt es schon"):
        db.speichere_farbskala(AMPEL)
    neu = Farbskala("Ampel", ["#000000", "#ffffff"])
    db.speichere_farbskala(neu, ersetzen=True)
    db.standardfarbskala = "Ampel"
    db = Benutzerdatenbank(tmp_path / "db")
    assert db.farbskalen() == {"Ampel": neu} and db.standardfarbskala == "Ampel"
    with pytest.raises(ValueError, match="gibt es nicht"):
        db.standardfarbskala = "Regen"
    db.entferne_farbskala("Ampel")
    assert db.farbskalen() == {} and db.standardfarbskala == "turbo"
    db.standardfarbskala = "turbo"
    assert Benutzerdatenbank(tmp_path / "db").standardfarbskala == "turbo"


def test_projekt_sieht_ueberall_gleich_aus(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    db = Benutzerdatenbank()
    db.speichere_farbskala(AMPEL)
    db.speichere_farbskala(STUFEN)
    db.standardfarbskala = "Ampel"

    parkett = {"Parkett": Publikumsflaeche(PARKETT)}
    projekt = Projekt("P", quellen={"Q": Quelle((0, 4, 3), 100)}, publikum=parkett)
    projekt.berechne("D", "direktschall", "Parkett")
    projekt.zeichne_karte("D", tmp_path / "a.png")
    assert projekt.farbskala == "Ampel" and projekt.farbskalen == {"Ampel": AMPEL}
    # Einmal gewaehlte Skala aendert den Standard des Projekts nicht
    projekt.zeichne_karte("D", tmp_path / "b.png", np.full(60, 0.5), "STI", farbskala="STI")
    assert projekt.farbskala == "Ampel" and list(projekt.farbskalen) == ["Ampel", "STI"]
    assert projekt.ist_aktuell("D")
    projekt.speichere(tmp_path / "p.raumakustik")

    # Anderer Benutzer ohne diese Skalen und mit anderem Standard
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(tmp_path / "andere"))
    Benutzerdatenbank().standardfarbskala = "jet"
    zurueck = lade_projekt(tmp_path / "p.raumakustik")
    zurueck.zeichne_karte("D", tmp_path / "c.png")
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "c.png").read_bytes()
    zurueck.zeichne_karte("D", tmp_path / "d.png", farbskala="turbo")
    assert (tmp_path / "a.png").read_bytes() != (tmp_path / "d.png").read_bytes()
    with pytest.raises(ValueError, match="gibt es nicht"):
        zurueck.zeichne_karte("D", tmp_path / "x.png", farbskala="Regen")

    # Nur eingestellt, noch nicht gezeichnet: Die Kopie kommt beim Speichern dazu
    monkeypatch.delenv("RAUMAKUSTIK_BENUTZERDATEN")
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(db.ordner))
    leer = Projekt("L", farbskala="STI")
    leer.speichere(tmp_path / "l.raumakustik")
    assert lade_projekt(tmp_path / "l.raumakustik").farbskalen == {"STI": STUFEN}
    direkt = Farbskala("Neu", ["#000000", "#ffffff"])
    zeichne_karte(parkett["Parkett"], np.arange(60), tmp_path / "e.svg", "T", farbskala=direkt)
