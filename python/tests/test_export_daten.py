# SPDX-License-Identifier: GPL-3.0-or-later
import csv

import numpy as np
import pytest
from scipy.io import wavfile

from akufora import (
    Impulsantwort,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    kennwerte,
    quader,
)
from akufora.export_daten import _dateinamen, _schreibe, _zelle
from akufora.projekt import Ergebnis
from akufora.sprache import einzahlwerte

RATE = 16_000


def lies(pfad, sprache="de"):
    """Zeilen als Dictionary je Spalte, Zahlen umgewandelt."""
    text = pfad.read_bytes().decode("utf-8-sig")
    assert pfad.read_bytes().startswith(b"\xef\xbb\xbf")  # daran erkennt Excel UTF-8
    zeilen = list(csv.reader(text.splitlines(), delimiter=";" if sprache == "de" else ","))
    assert len({len(z) for z in zeilen}) == 1
    return zeilen


def zahl(text):
    assert "." not in text
    return float(text.replace(",", ".")) if text else np.nan


@pytest.fixture
def projekt():
    p = Projekt("Saal", raum=quader(12, 8, 5, Material("Putz", 0.1)))
    p.quellen["Links"] = Quelle((1, 2, 3), 94)
    p.punkte_m.update({"Reihe 1": (6, 4, 1.2), "=2+3; Böse": (9.25, 4, 1.2)})
    p.publikum["Parkett"] = Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)])
    return p


@pytest.fixture
def mit_antwort(projekt):
    """Zwei exponentiell abklingende Rauschsignale, das zweite 6,02 dB leiser."""
    zeit = np.arange(2 * RATE) / RATE
    rauschen = np.random.default_rng(1).standard_normal(len(zeit))
    h = np.zeros((2, len(zeit) + 160))
    h[0, 160:] = 0.02 * rauschen * 10 ** (-3 * zeit / 1.0)  # T = 1 s, ab 10 ms
    h[1] = h[0] / 2
    projekt.ergebnisse["Antwort"] = Ergebnis(
        Impulsantwort(h, RATE, 250.0), "impulsantwort", {}, tuple(projekt.punkte_m),
        projekt.pruefsumme(), "2026-12-24", "0",
    )  # fmt: skip
    return projekt


def test_uebersicht(mit_antwort, tmp_path):
    mit_antwort.exportiere_csv("Antwort", tmp_path / "a.csv")
    kopf, erste, zweite = lies(tmp_path / "a.csv")
    assert kopf == ["Platz", "x in m", "y in m", "z in m", "Summenpegel dB(A), 20 Hz bis 10 kHz",
                    "T30 in s", "EDT in s", "C80 in dB", "D50",
                    "STI ohne Störgeräusch"]  # fmt: skip
    assert erste[:4] == ["Reihe 1", "6,000", "4,000", "1,200"]
    assert zweite[:2] == ["'=2+3; Böse", "9,250"]  # keine Formel
    assert zahl(erste[4]) - zahl(zweite[4]) == pytest.approx(20 * np.log10(2), abs=0.011)
    assert zahl(erste[5]) == pytest.approx(1.0, rel=0.05)
    werte = einzahlwerte(mit_antwort.ergebnisse["Antwort"].daten.energie_zeit_kurve())
    assert [zahl(w) for w in erste[5:9]] == pytest.approx(
        [werte[g][0] for g in ("T30", "EDT", "C80", "D50")], abs=0.0051
    )
    # C80 bei exponentiellem Abklingen; ein einzelnes Rauschsignal streut um 0,7 dB
    assert zahl(erste[7]) == pytest.approx(10 * np.log10(10 ** (6 * 0.08) - 1), abs=2.1)
    # Mit 16 kHz Abtastrate fehlt die 8-kHz-Oktave und damit der STI
    assert erste[9] == ""


def test_terzwerte(projekt, tmp_path):
    projekt.berechne("Nachhall", strahlen=500)
    projekt.exportiere_csv("Nachhall", tmp_path / "t.csv", "terzwerte", plaetze="Reihe 1")
    kopf, *zeilen = lies(tmp_path / "t.csv")
    assert kopf[4:9] == ["Größe", "Einheit", "20", "25", "31,5"] and kopf[-1] == "10000"
    assert [z[4] for z in zeilen] == ["Pegel", "T20", "T30", "EDT", "C50", "C80", "D50", "Ts"]
    daten = projekt.ergebnisse["Nachhall"].daten
    k = kennwerte(daten)
    for zeile, soll in (
        (0, daten.terzpegel_db()), (2, k.t30_s), (4, k.c50_db), (6, k.d50), (7, k.ts_s),
    ):  # fmt: skip
        np.testing.assert_allclose([zahl(w) for w in zeilen[zeile][6:]], soll[0], atol=0.0051)


def test_wellen_und_flaechen(projekt, tmp_path):
    projekt.berechne("Bass", "wellen", f_max_hz=50, dauer_s=0.2)
    projekt.exportiere_csv("Bass", tmp_path / "b.csv", "terzwerte")
    zeilen = lies(tmp_path / "b.csv")
    assert len(zeilen) == 3 and all(zeilen[1][6:11]) and not any(zeilen[1][11:])  # bis 50 Hz
    projekt.berechne("Direkt", "direktschall", flaeche="Parkett")
    projekt.exportiere_csv("Direkt", tmp_path / "d.csv")
    zeilen = lies(tmp_path / "d.csv")
    orte = projekt.publikum["Parkett"].punkte_m
    assert len(zeilen) == 1 + len(orte) and zeilen[1][0] == "Parkett, Platz 0"
    np.testing.assert_allclose([zahl(w) for w in zeilen[-1][1:4]], orte[-1], atol=1e-3)
    projekt.exportiere_csv("Direkt", tmp_path / "d.csv", plaetze=[3])
    np.testing.assert_allclose(
        [zahl(w) for w in lies(tmp_path / "d.csv")[1][1:4]], orte[3], atol=1e-3
    )


def test_frequenzgang_und_englisch(mit_antwort, tmp_path):
    mit_antwort.exportiere_csv("Antwort", tmp_path / "f.csv", "frequenzgang", sprache="en")
    kopf, *zeilen = lies(tmp_path / "f.csv", "en")
    assert kopf == ["Frequency in Hz", "Reihe 1, level in dB", "'=2+3; Böse, level in dB"]
    f, pegel = mit_antwort.ergebnisse["Antwort"].daten.pegel_db()
    np.testing.assert_allclose(np.array(zeilen, dtype=float).T, [f, *pegel], atol=0.0051)


def test_name_wie_eine_zahl_bleibt(projekt, tmp_path):
    projekt.punkte_m = {"1.5": (6, 4, 1.2)}
    projekt.berechne("Direkt", "direktschall")
    projekt.exportiere_csv("Direkt", tmp_path / "d.csv")
    assert lies(tmp_path / "d.csv")[1][0] == "1.5"


def test_wav(mit_antwort, tmp_path):
    dateien = mit_antwort.exportiere_wav("Antwort", tmp_path / "wav")
    assert list(dateien) == ["Reihe 1", "=2+3; Böse"]
    kopf, *zeilen = lies(tmp_path / "wav" / "Antwort.csv")
    h = mit_antwort.ergebnisse["Antwort"].daten.druck_pa
    for nr, (zeile, datei) in enumerate(zip(zeilen, dateien.values(), strict=True)):
        assert zeile[4] == datei.name and zahl(zeile[5]) == RATE
        rate, werte = wavfile.read(datei)
        assert rate == RATE and werte.dtype == np.float32
        # Wert mal Bezug ist der Druck; der Abstand der Plaetze bleibt erhalten
        np.testing.assert_allclose(werte * zahl(zeile[6]), h[nr], atol=1e-6)
        assert np.abs(werte).max() == pytest.approx(1 / (nr + 1))
        assert zahl(zeile[7]) == pytest.approx(10, abs=1)
    einer = mit_antwort.exportiere_wav("Antwort", tmp_path / "eins", plaetze="=2+3; Böse")
    assert np.abs(wavfile.read(einer["=2+3; Böse"])[1]).max() == 1


def test_dateinamen():
    namen = _dateinamen(["Rang/1: links?", "Rang_1_ links_", "CON", "a.", "A", "", "x" * 300])
    assert namen == ["Rang_1_ links_", "Rang_1_ links_ (2)", "CON_", "a", "A (2)", "_", "x" * 100]


def test_fehler(projekt, tmp_path):
    projekt.berechne("Direkt", "direktschall")
    ziel = tmp_path / "x.csv"
    with pytest.raises(ValueError, match="gibt es nicht: uebersicht"):
        projekt.exportiere_csv("Direkt", ziel, "alles")
    with pytest.raises(ValueError, match="Ergebnis 'Fehlt' gibt es nicht"):
        projekt.exportiere_csv("Fehlt", ziel)
    with pytest.raises(ValueError, match="keine Impulsantwort"):
        projekt.exportiere_csv("Direkt", ziel, "frequenzgang")
    with pytest.raises(ValueError, match="keine Impulsantwort"):
        projekt.exportiere_wav("Direkt", tmp_path)
    with pytest.raises(ValueError, match="Sprache 'fr'"):
        projekt.exportiere_csv("Direkt", ziel, sprache="fr")
    projekt.quellen["Links"] = Quelle((1, 3, 3), 94)
    with pytest.raises(ValueError, match="veraltet"):
        projekt.exportiere_csv("Direkt", ziel)
    assert not ziel.exists()


@pytest.mark.parametrize("sprache, zahl_", [("de", "1,5"), ("en", "1.5")])
def test_nur_texte_in_anfuehrungszeichen(tmp_path, sprache, zahl_):
    zahl, leer = _zelle(1.5, None), _zelle(float("nan"), 1)
    zeilen = [['a;=1+1,"b"', "=2"], [zahl, leer]]
    _schreibe(tmp_path / "x.csv", zeilen, sprache)
    trenner = ";" if sprache == "de" else ","
    erwartet = '"a;=1+1,""b"""' + trenner + '"\'=2"\r\n' + zahl_ + trenner + "\r\n"
    assert (tmp_path / "x.csv").read_bytes().decode("utf-8-sig") == erwartet
