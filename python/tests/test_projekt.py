# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
import warnings
import zipfile
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest

from akufora import (
    Eintrag,
    Lautsprecher,
    Luft,
    Material,
    Projekt,
    Quelle,
    Raum,
    energie_zeit_kurve,
    kennwerte,
    lade_materialien,
    lade_projekt,
    nachhallzeit_eyring,
    niere,
    quader,
    terzpegel,
)
from akufora.direktschall import summenpegel
from akufora.geometrie import Schwinger
from akufora.lautsprecher import RASTERFORM, Ballon, rasterrichtungen
from akufora.projekt import VERSION
from akufora.publikum import Publikumsflaeche
from akufora.raytracing import EnergieZeitKurve
from akufora.sprache import Sprachsituation

SCHNELL = dict(strahlen=500, dauer_s=0.3, radius_m=0.5)


def beispielbox(name="X12", hersteller="Acme"):
    x, y, _ = rasterrichtungen().T
    werte = (0.6 + 0.4 * x)[:, None] * np.exp(1j * np.outer(y, np.linspace(0, 3, 28)))
    ballon = Ballon(werte.reshape(*RASTERFORM, 28))
    return Lautsprecher(name, np.linspace(80, 100, 28), ballon, (50, 16000), "CC0", "T", hersteller)


def beispielprojekt():
    vorhang = Eintrag(
        "v", "Vorhang", "Textil", {125: 0.1, 1000: 0.6}, "Test", hersteller="Weber",
        importdatum="2026-12-24",
    )  # fmt: skip
    putz = lade_materialien()["ptb-280"].material()
    platte = Material("Platte", 0.1, 0.2, Schwinger(12, 60, 500))
    box = beispielbox()
    return Projekt(
        "Größter Saal",
        raum=quader(10, 7, 4, [platte, vorhang.material(), putz, putz, putz, platte]),
        quellen={
            "Links": box.quelle((1, 2, 3), azimut_grad=10, verzoegerung_s=0.01, invertiert=True),
            "Rechts": box.quelle((1, 5, 3), elevation_grad=-5, verstaerkung_db=-3),
            "Redner/in": Quelle((2, 3, 1.5), 70, richtcharakteristik=niere),
        },
        punkte_m={"Reihe 1": (5, 3, 1.2), "Reihe 2": np.array([7, 4, 1.2])},
        luft=Luft(23, 40),
        beschreibung="Zeile 1\nZeile 2",
    )


def test_eingaben(tmp_path):
    projekt, pfad = beispielprojekt(), tmp_path / "saal.akufora"
    projekt.speichere(pfad)
    zurueck = lade_projekt(pfad)
    assert (zurueck.name, zurueck.beschreibung) == (projekt.name, projekt.beschreibung)
    assert zurueck.luft == projekt.luft and zurueck.ergebnisse == {}
    assert zurueck.raum.volumen_m3 == pytest.approx(10 * 7 * 4)
    for neu, alt in zip(zurueck.raum.flaechen, projekt.raum.flaechen, strict=True):
        np.testing.assert_array_equal(neu.ecken_m, alt.ecken_m)
        np.testing.assert_array_equal(neu.material.absorptionsgrad, alt.material.absorptionsgrad)
        np.testing.assert_array_equal(neu.material.streugrad, alt.material.streugrad)
        assert (neu.name, neu.material.name) == (alt.name, alt.material.name)
        assert neu.material.schwinger == alt.material.schwinger
        assert neu.material.eintrag == alt.material.eintrag
    assert list(zurueck.quellen) == list(projekt.quellen)
    assert zurueck.quellen["Links"].lautsprecher.hersteller == "Acme"
    assert zurueck.quellen["Redner/in"].richtcharakteristik is niere

    orte = np.random.default_rng(1).uniform((0, 0, 0), (10, 7, 4), (40, 3))
    ist, soll = (terzpegel(list(p.quellen.values()), orte, p.luft) for p in (zurueck, projekt))
    np.testing.assert_allclose(ist, soll, atol=1e-3)

    # Gleiche Daten stehen nur einmal in der Datei; der Kopf ist ohne das Programm lesbar
    with zipfile.ZipFile(pfad) as archiv:
        assert archiv.namelist() == ["projekt.json", "lautsprecher/0.h5"]
        daten = json.loads(archiv.read("projekt.json"))
    assert (daten["format"], daten["version"]) == ("akufora-projekt", 1)
    assert len(daten["materialien"]) == 3


def test_ergebnisse(tmp_path):
    projekt, pfad = beispielprojekt(), tmp_path / "saal.akufora"
    projekt.berechne("leer/ohne Publikum", **SCHNELL, seed=np.int64(3), baender=range(10, 13))
    projekt.speichere(pfad)
    zurueck = lade_projekt(pfad)
    ergebnis, original = (p.ergebnisse["leer/ohne Publikum"] for p in (zurueck, projekt))
    assert ergebnis.punkte == ("Reihe 1", "Reihe 2")
    assert ergebnis.datum == date.today().isoformat()
    # Auch nicht gesetzte Parameter sind festgehalten
    assert ergebnis.angaben["spiegelordnung"] == 2 and ergebnis.angaben["seed"] == 3
    # Beim Speichern gerundet, siehe `projekt.GENAUIGKEIT_BIT`
    np.testing.assert_allclose(ergebnis.daten.energie_pa2, original.daten.energie_pa2, 2.0**-11)
    np.testing.assert_allclose(
        kennwerte(ergebnis.daten).c80_db, kennwerte(original.daten).c80_db, atol=0.01
    )

    # Nachrechnen aus der Datei mit den gespeicherten Angaben
    neu = zurueck.berechne("neu", ergebnis.verfahren, **ergebnis.angaben)
    np.testing.assert_allclose(neu.daten.energie_pa2, original.daten.energie_pa2, rtol=1e-4)
    direkt = energie_zeit_kurve(
        list(projekt.quellen.values()), [(5, 3, 1.2), (7, 4, 1.2)], projekt.raum,
        luft=projekt.luft, seed=3, baender=[10, 11, 12], **SCHNELL,
    )  # fmt: skip
    np.testing.assert_array_equal(original.daten.energie_pa2, direkt.energie_pa2)


def test_nachhallzeit_aus_datei(tmp_path):
    # Diffus streuender Wuerfel: Eyring gilt, Luftdaempfung ist bei 500 Hz gering
    wuerfel = quader(6, 6, 6, Material("Putz", 0.1, 1.0))
    projekt = Projekt("Wuerfel", wuerfel, {"Q": Quelle((1, 2, 3))}, {"P": (4, 3, 2)})
    projekt.berechne("Nachhall", strahlen=4000, baender=[14])
    projekt.speichere(tmp_path / "w.akufora")
    daten = lade_projekt(tmp_path / "w.akufora").ergebnisse["Nachhall"].daten
    eyring = nachhallzeit_eyring(216, [216], [0.1])
    assert kennwerte(daten).t30_s[0, 14] == pytest.approx(eyring, rel=0.06)


def test_impulsantwort(tmp_path):
    raum = quader(3, 2.5, 2.5, Material("Molton", 0.5, 0.3))
    projekt = Projekt("Klein", raum, {"Q": Quelle((0.7, 0.8, 1))}, {"P": (2, 1.5, 1.2)})
    angaben = dict(dauer_s=0.1, f_max_hz=100, abtastrate_hz=8000, strahlen=200, radius_m=0.4)
    alt = projekt.berechne("IR", "impulsantwort", **angaben)
    projekt.speichere(tmp_path / "k.akufora")
    neu = lade_projekt(tmp_path / "k.akufora").ergebnisse["IR"]
    assert (neu.daten.abtastrate_hz, neu.daten.f_max_wellen_hz) == (8000, 100)
    assert neu.daten.druck_pa.shape == alt.daten.druck_pa.shape
    np.testing.assert_allclose(neu.daten.druck_pa, alt.daten.druck_pa, rtol=2.0**-11)


def test_veraltete_ergebnisse(tmp_path):
    projekt = beispielprojekt()
    projekt.berechne("A", **SCHNELL)
    assert projekt.ist_aktuell("A")
    # Mehrfach speichern und laden aendert nichts
    for nr in range(3):
        projekt.speichere(tmp_path / f"{nr}.akufora")
        projekt = lade_projekt(tmp_path / f"{nr}.akufora")
        assert projekt.ist_aktuell("A")
    projekt.name = "Anderer Name"
    projekt.quellen["Links"] = replace(projekt.quellen["Links"])
    assert projekt.ist_aktuell("A")

    waende = list(projekt.raum.flaechen)
    waende[0] = replace_material(waende[0], Material("Platte", 0.11, 0.2))
    stumm = replace(projekt.quellen["Links"], verstaerkung_db=-60.0)
    leiser = replace(beispielbox(), richtcharakteristik=Ballon(np.ones((*RASTERFORM, 28)) * 0.9))
    for feld, wert in (
        ("raum", Raum(waende)),
        ("quellen", {**projekt.quellen, "Links": stumm}),
        ("quellen", {**projekt.quellen, "Links": leiser.quelle((1, 2, 3))}),
        ("punkte_m", {"Reihe 1": (5, 3, 1.3)}),
        ("luft", Luft(23, 41)),
    ):
        geaendert = replace(projekt, **{feld: wert})
        assert not geaendert.ist_aktuell("A"), feld


def replace_material(flaeche, material):
    return type(flaeche)(flaeche.ecken_m, material, flaeche.name)


def test_hinweis_beim_export(tmp_path):
    projekt = beispielprojekt()
    assert projekt.importierte_daten() == [
        "Lautsprecher X12 (Hersteller: Acme, Lizenz: CC0)",
        "Material Vorhang (Hersteller: Weber)",
    ]
    with pytest.warns(UserWarning, match="Acme.*Weber"):
        projekt.exportiere(tmp_path / "a.akufora")
    # Auch nach dem Laden, also bei Weitergabe durch andere
    zurueck = lade_projekt(tmp_path / "a.akufora")
    assert zurueck.importierte_daten() == projekt.importierte_daten()

    # Nur mitgelieferte Daten: kein Hinweis
    putz = lade_materialien()["ptb-280"].material()
    frei = Projekt("Frei", quader(5, 4, 3, putz), {"Q": Quelle((1, 1, 1))})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        frei.exportiere(tmp_path / "b.akufora")
        projekt.speichere(tmp_path / "c.akufora")


def test_dateien_vor_der_umbenennung(tmp_path):
    """Projekte des Programms, als es noch raumakustik hiess, mit Variante und Lautsprecher."""
    p = Projekt("A", punkte_m={"Platz": (1, 2, 1)})
    p.varianten.append(p.variante("B"))
    p.speichere(tmp_path / "neu.akufora")

    def zurueck(inhalt):
        ziel = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(inhalt)) as neu, zipfile.ZipFile(ziel, "w") as alt:
            for datei in neu.namelist():
                teil = neu.read(datei)
                teil = zurueck(teil) if datei.endswith(".akufora") else teil
                teil = teil.replace(b"akufora-projekt", b"raumakustik-projekt")
                alt.writestr(datei.replace("akufora", "raumakustik"), teil)
        return ziel.getvalue()

    alt = tmp_path / "alt.raumakustik"
    alt.write_bytes(zurueck((tmp_path / "neu.akufora").read_bytes()))
    gelesen = lade_projekt(alt)
    assert list(gelesen.punkte_m["Platz"]) == [1, 2, 1]
    assert [v.name for v in gelesen.varianten] == ["B"]


def test_fehler(tmp_path):
    pfad = tmp_path / "p.akufora"
    leer = Projekt("Leer")
    leer.speichere(pfad)
    assert lade_projekt(pfad).raum is None
    with pytest.raises(ValueError, match="braucht einen Raum"):
        leer.berechne("A")
    with pytest.raises(ValueError, match="braucht das Projekt aktive Quellen"):
        leer.berechne("A", "direktschall")
    with pytest.raises(ValueError, match="gibt es nicht"):
        beispielprojekt().berechne("A", "orakel")

    # Nicht speicherbar: vorhandene Datei bleibt, wie sie ist
    vorher = pfad.read_bytes()
    eigene = Quelle((0, 0, 0), richtcharakteristik=lambda r, f: np.ones((len(r), len(f))))
    with pytest.raises(ValueError, match="'Q': eigene Richtcharakteristik"):
        Projekt("X", quellen={"Q": eigene}).speichere(pfad)
    with pytest.raises(ValueError):
        Projekt("X", punkte_m={"P": (0, 0, np.nan)}).speichere(pfad)
    assert pfad.read_bytes() == vorher and list(tmp_path.iterdir()) == [pfad]

    def schreibe(**dateien):
        with zipfile.ZipFile(pfad, "w") as archiv:
            for name, inhalt in dateien.items():
                archiv.writestr(f"{name}.json", json.dumps(inhalt))

    with zipfile.ZipFile(pfad) as archiv:
        gut = json.loads(archiv.read("projekt.json"))
    for inhalt, meldung in (
        ({**gut, "version": VERSION + 1}, "neuer"),
        ({**gut, "format": "anderes"}, "keine Projektdatei"),
        ({k: w for k, w in gut.items() if k != "luft"}, "beschädigt"),
        ({**gut, "flaechen": [{"name": "", "material": 0, "ecken_m": []}]}, "beschädigt"),
    ):
        schreibe(projekt=inhalt)
        with pytest.raises(ValueError, match=meldung):
            lade_projekt(pfad)
    schreibe(anderes=1)
    with pytest.raises(ValueError, match="beschädigt"):
        lade_projekt(pfad)
    pfad.write_bytes(b"kein Archiv")
    with pytest.raises(ValueError, match="beschädigt"):
        lade_projekt(pfad)
    with pytest.raises(FileNotFoundError):
        lade_projekt(tmp_path / "fehlt.akufora")


def test_grosse_felder_auf_allen_kernen_gepackt(tmp_path, monkeypatch):
    """HDF5 liest sie wie selbst gepackte zurueck, auch mit angefangenem letzten Stueck."""
    import h5py

    from akufora import projekt

    monkeypatch.setattr(projekt, "PACKEN_AB_BYTES", 1)
    monkeypatch.setattr(projekt, "PACKSTUECK_BYTES", 3000)
    rng = np.random.default_rng(1)
    felder = {
        "druck": rng.normal(size=(23, 200)).astype(np.float32),
        "kurve": rng.normal(size=(5, 40, 28)).astype(np.float32),
        "lang": rng.normal(size=(3, 5000)).astype(np.float32),
        "komplex": (rng.normal(size=(7, 21, 15)) + 1j).astype(np.complex64),
    }
    with h5py.File(tmp_path / "f.h5", "w") as datei:
        for name, wert in felder.items():
            projekt._schreibe_gepackt(datei, name, wert)
    with h5py.File(tmp_path / "f.h5") as datei:
        for name, wert in felder.items():
            assert datei[name].compression == "gzip" and datei[name].dtype == wert.dtype
            np.testing.assert_array_equal(datei[name][()], wert)


def test_weitergeben_ohne_ergebnisse(tmp_path):
    """Kleine Datei; dort ergibt die Liste der Rechnungen wieder dieselben Werte."""
    projekt, pfad = beispielprojekt(), tmp_path / "klein.akufora"
    projekt.berechne("Kurven", **SCHNELL, seed=3, blick_m=(0, 3, 1.5))
    projekt.varianten.append(projekt.variante("Zwei"))
    projekt.varianten[0].berechne("Direkt", "direktschall")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        projekt.exportiere(pfad, mit_ergebnissen=False)
    assert projekt.ergebnisse and projekt.varianten[0].ergebnisse and not projekt.offen

    with zipfile.ZipFile(pfad) as archiv:
        assert "ergebnisse.h5" not in archiv.namelist()
        assert json.loads(archiv.read("projekt.json"))["version"] == 3  # wie ohne die Liste
    zurueck = lade_projekt(pfad)
    assert not zurueck.ergebnisse and zurueck.noch_zu_rechnen() == ["Kurven"]
    assert zurueck.varianten[0].noch_zu_rechnen() == ["Direkt"]
    assert zurueck.ohne_ergebnisse().offen == zurueck.offen  # auch beim Weiterreichen
    zurueck.berechne("Kurven", **zurueck.rechenangaben("Kurven"))
    np.testing.assert_allclose(
        zurueck.ergebnisse["Kurven"].daten.terzpegel_db(),
        projekt.ergebnisse["Kurven"].daten.terzpegel_db(),
        atol=0.01,
    )
    assert not zurueck.offen
    zurueck.speichere(pfad)
    assert "offene_rechnungen" not in _kopf(pfad)


def _kopf(pfad):
    with zipfile.ZipFile(pfad) as archiv:
        return json.loads(archiv.read("projekt.json"))


def test_offene_rechnung_wandert_mit_dem_nullpunkt():
    projekt = beispielprojekt()
    projekt.offen["Kurven"] = {"verfahren": "energie_zeit_kurve", "blick_m": [1.0, 3.0, 1.5]}
    projekt.verschiebe_nullpunkt(1, 2)
    assert projekt.offen["Kurven"]["blick_m"] == [0.0, 1.0, 1.5]
    assert projekt.variante("Zwei").offen == {}


def test_nicht_wiederholbares_fehlt_in_der_liste():
    projekt = beispielprojekt()
    projekt.berechne("Direkt", "direktschall")
    e = projekt.ergebnisse["Direkt"]
    projekt.ergebnisse["Weg"] = replace(e, punkte=(), flaeche="gibt es nicht")
    assert list(projekt.ohne_ergebnisse().offen) == ["Direkt"]


def test_herkunft_waechst_mit_jeder_datei(tmp_path):
    p = Projekt("Saal")
    p.varianten = [Projekt("Anders")]
    for name in ("a", "b", "b"):
        p.speichere(tmp_path / f"{name}.akufora")
    assert len(set(p.herkunft)) == 3
    kopie = lade_projekt(tmp_path / "b.akufora")
    assert kopie.herkunft == p.herkunft and kopie.varianten[0].herkunft == []
    kopie.speichere(tmp_path / "c.akufora")
    assert kopie.herkunft[:3] == p.herkunft and len(p.herkunft) == 3
    kopie.herkunft = [f"{i:032x}" for i in range(500)]
    kopie.speichere(tmp_path / "c.akufora")
    assert len(kopie.herkunft) == 200 and kopie.herkunft[-2] == f"{499:032x}"


def test_rohdaten_werden_gerundet_und_kleiner(monkeypatch):
    """Rauschen laesst sich sonst kaum packen; der Fehler bleibt unter 2^-11 jedes Werts."""
    import h5py

    from akufora import projekt

    zufall = np.random.default_rng(1)
    abklingen = 10 ** (-np.linspace(0, 6, 5000))
    wert = (zufall.normal(size=(40, 5000)) * abklingen).astype(np.float32)
    wert[0, :5] = 0, np.inf, -np.inf, 1e-42, np.finfo(np.float32).tiny
    wert[1, 0] = np.nan
    for klein in (True, False):  # HDF5 packt oder wir auf allen Kernen
        monkeypatch.setattr(projekt, "PACKEN_AB_BYTES", 1e9 if klein else 1)
        monkeypatch.setattr(projekt, "PACKSTUECK_BYTES", 300_000)
        with h5py.File(io.BytesIO(), "w") as datei:
            projekt._schreibe_gepackt(datei, "genau", wert)
            projekt._schreibe_gepackt(datei, "rund", wert, projekt.GENAUIGKEIT_BIT)
            assert datei["rund"].id.get_storage_size() < 0.6 * datei["genau"].id.get_storage_size()
            rund = datei["rund"][()]
        assert rund.dtype == np.float32
        np.testing.assert_allclose(rund, wert, rtol=2.0**-11, atol=1e-41)
        np.testing.assert_array_equal(projekt._gerundet(rund, projekt.GENAUIGKEIT_BIT), rund)


def test_kennwerte_bleiben_nach_dem_runden():
    """Exponentieller Abfall mit 2 s, der je 60 dB um den Faktor 10^6 sinkt."""
    from akufora import projekt

    zeit = np.arange(3000) * 1e-3
    energie = np.repeat(10 ** (-6 * zeit / 2.0)[None, :, None], 28, axis=2).astype(np.float32)
    kurve = EnergieZeitKurve(energie, 1e-3, np.zeros(1), 0.0)
    rund = replace(kurve, energie_pa2=projekt._gerundet(energie, projekt.GENAUIGKEIT_BIT))
    vorher, nachher = kennwerte(kurve), kennwerte(rund)
    assert nachher.t30_s == pytest.approx(2.0, rel=2e-3)
    assert nachher.c80_db == pytest.approx(vorher.c80_db, abs=0.01)


def _mit_flaeche():
    p = Projekt(
        "Saal", raum=quader(10, 8, 4, Material("Decke", 0.4)), quellen={"Q": Quelle((2, 3, 2))},
        punkte_m={"Mitte": (6, 4, 1.2), "Seite": (8, 6, 1.2)},
        publikum={"Parkett": Publikumsflaeche([(4, 1, 0), (8, 1, 0), (8, 7, 0), (4, 7, 0)])},
    )  # fmt: skip
    angaben = {"strahlen": 2000, "dauer_s": 0.7, "radius_m": 0.8}
    p.berechne("Hall", flaeche="Parkett", **angaben)
    p.berechne("Impuls", "impulsantwort", flaeche="Parkett", f_max_hz=63, **angaben)
    p.berechne("Plätze", **angaben)
    p.berechne("Direkt", "direktschall", flaeche="Parkett")
    p.varianten = [p.variante("Leiser", quellen={"Q": Quelle((2, 3, 2), verstaerkung_db=-6)})]
    p.varianten[0].berechne("Hall", flaeche="Parkett", **angaben)
    return p


def test_ohne_rohdaten_bleiben_karten_und_kennwerte(tmp_path):
    p = _mit_flaeche()
    p.sprache = Sprachsituation(sprachpegel_1m_dba=70.0)
    klein, gross = tmp_path / "klein.akufora", tmp_path / "gross.akufora"
    p.exportiere(klein, mit_rohdaten=False)
    p.exportiere(gross)
    assert klein.stat().st_size < 0.5 * gross.stat().st_size
    assert p.ergebnisse["Hall"].mit_rohdaten  # das Projekt selbst bleibt vollstaendig

    neu = lade_projekt(klein)
    assert list(neu.ergebnisse) == list(p.ergebnisse) and not neu.offen
    assert [n for n, e in neu.ergebnisse.items() if not e.mit_rohdaten] == ["Hall", "Impuls"]
    assert not neu.varianten[0].ergebnisse["Hall"].mit_rohdaten
    for name in ("Hall", "Impuls"):
        assert neu.ist_aktuell(name) and neu.ergebnisse[name].platzzahl == 24
        for groesse in ("pegel", "t30", "edt", "c80", "d50", "sti", "sprachpegel"):
            np.testing.assert_allclose(
                neu.kartenwerte(name, groesse), p.kartenwerte(name, groesse), rtol=1e-5
            )
        soll = p.sprachpegel_gegen_1m_db(name)
        assert neu.sprachpegel_gegen_1m_db(name) == pytest.approx(soll, abs=1e-3)
        neu.zeichne_diagramm(name, tmp_path / "d.png", plaetze=3)
        neu.zeichne_diagramm(name, tmp_path / "d.png", "nachhallzeit", plaetze=3)
        for art in ("uebersicht", "terzwerte"):
            for q, datei in ((neu, "neu.csv"), (p, "alt.csv")):
                q.exportiere_csv(name, tmp_path / datei, art)
            assert _tabelle(tmp_path / "neu.csv") == _tabelle(tmp_path / "alt.csv")
        with pytest.raises(ValueError, match="ohne Rohdaten"):
            neu.zeichne_diagramm(name, tmp_path / "d.png", "energie_zeit_kurve", plaetze=3)
        with pytest.raises(ValueError, match="ohne Rohdaten"):
            neu.exportiere_wav(name, tmp_path)
    neu.zeichne_diagramm("Plätze", tmp_path / "d.png", "energie_zeit_kurve", plaetze="Mitte")
    neu.zeichne_differenz("Hall", neu.varianten[0], tmp_path / "d.png")

    neu.speichere(tmp_path / "nochmal.akufora")  # auch beim Empfaenger bleibt es dabei
    assert not lade_projekt(tmp_path / "nochmal.akufora").ergebnisse["Hall"].mit_rohdaten
    neu.berechne("Hall", **neu.rechenangaben("Hall"))
    assert neu.ergebnisse["Hall"].mit_rohdaten


def _tabelle(pfad):
    """Zellen; Zahlen auf drei Stellen, die Datei enthaelt float32."""
    zeilen = pfad.read_text("utf-8-sig").splitlines()
    zellen = [z.split(";") for z in zeilen]
    return [[c if '"' in c or not c else round(float(c.replace(",", ".")), 1) for c in z]
            for z in zellen]  # fmt: skip


def test_ohne_rohdaten_in_aelteren_versionen_noch_zu_rechnen(tmp_path):
    """Bis 0.2.0 kennt niemand den eigenen Abschnitt, die Datei muss trotzdem aufgehen."""
    p, pfad = _mit_flaeche(), tmp_path / "klein.akufora"
    p.exportiere(pfad, mit_rohdaten=False)
    kopf = _kopf(pfad)
    assert list(kopf["ergebnisse"]) == ["Plätze", "Direkt"]
    assert list(kopf["ergebnisse_ohne_rohdaten"]) == ["Hall", "Impuls"]
    assert list(kopf["offene_rechnungen"]) == ["Hall", "Impuls"]
    assert not any("rechenzeit_s" in e for e in kopf["ergebnisse"].values())


def test_jede_rechnung_bekommt_ihren_eigenen_zeitpunkt(monkeypatch):
    class Uhr(datetime):
        stunde = 0

        @classmethod
        def now(cls, tz=None):
            cls.stunde += 1
            return datetime(2026, 12, 31, cls.stunde, tzinfo=UTC)

    monkeypatch.setattr("akufora.projekt.datetime", Uhr)
    p = Projekt("Saal", raum=quader(10, 8, 4, Material("Decke", 0.4)))
    p.quellen, p.punkte_m = {"Q": Quelle((2, 3, 2))}, {"Mitte": (6, 4, 1.2)}
    zeiten = [
        datetime.fromisoformat(p.berechne(name, "direktschall").fertig_um) for name in ("A", "B")
    ]
    assert zeiten[1] - zeiten[0] == timedelta(hours=1)


def test_rechenzeit_und_groesse_je_ergebnis(tmp_path):
    p = _mit_flaeche()
    assert all(e.rechenzeit_s > 0 for e in p.ergebnisse.values())
    geschaetzt, genau = p.groesse_in_datei("Impuls")
    assert not genau
    p.speichere(tmp_path / "p.akufora")
    neu = lade_projekt(tmp_path / "p.akufora")
    for name, e in p.ergebnisse.items():
        fertig = datetime.fromisoformat(e.fertig_um)
        assert fertig.tzinfo and abs(datetime.now(UTC) - fertig) < timedelta(minutes=30)
        assert neu.ergebnisse[name].fertig_um == e.fertig_um
        assert neu.ergebnisse[name].rechenzeit_s == pytest.approx(e.rechenzeit_s, abs=0.006)
        assert p.groesse_in_datei(name)[1] and p.groesse_in_datei(name) == neu.groesse_in_datei(
            name
        )
    assert 0.3 * geschaetzt < p.groesse_in_datei("Impuls")[0] <= geschaetzt
    with zipfile.ZipFile(tmp_path / "p.akufora") as archiv:
        summe = sum(p.groesse_in_datei(n)[0] for n in p.ergebnisse)
        assert 0.8 * summe < archiv.getinfo("ergebnisse.h5").file_size < 1.5 * summe + 100_000


def test_rechenzeit_fehlt_in_alten_dateien(tmp_path):
    p, pfad = _mit_flaeche(), tmp_path / "p.akufora"
    p.ergebnisse = {n: replace(e, rechenzeit_s=None, fertig_um="") for n, e in p.ergebnisse.items()}
    p.speichere(pfad)
    assert "rechenzeiten_s" not in _kopf(pfad) and "fertig_um" not in _kopf(pfad)
    hall = lade_projekt(pfad).ergebnisse["Hall"]
    assert hall.rechenzeit_s is None and hall.fertig_um == ""


def test_pegel_gehoert_zum_gewaehlten_platz(tmp_path, monkeypatch):
    """Frueher stand bei jedem einzelnen Platz der Pegel des ersten."""
    p = _mit_flaeche()
    soll = summenpegel(p.ergebnisse["Plätze"].daten.terzpegel_db(), "A")
    assert abs(soll[0] - soll[1]) > 0.1
    p.exportiere_csv("Plätze", tmp_path / "t.csv", plaetze="Seite")
    assert float(_zellen(tmp_path / "t.csv")[1][4].replace(",", ".")) == pytest.approx(
        soll[1], abs=0.006
    )
    unterzeilen = []
    monkeypatch.setattr(
        "akufora.projekt.zeichne_frequenzgang",
        lambda *_, unterzeile: unterzeilen.append(unterzeile),
    )
    p.zeichne_diagramm("Plätze", tmp_path / "d.png", plaetze="Seite")
    assert unterzeilen[0].endswith(f"{soll[1]:.1f} dB".replace(".", ","))


def _zellen(pfad):
    return [z.split(";") for z in pfad.read_text("utf-8-sig").splitlines()]
