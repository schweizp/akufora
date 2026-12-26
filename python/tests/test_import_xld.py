# SPDX-License-Identifier: GPL-3.0-or-later
"""XLD-Import: Achsen, Winkel, Delay, EQ; Beispieldatei von AFMG, falls vorhanden."""

import os
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from raumakustik import (
    Glocke,
    LineArray,
    Projekt,
    Quelle,
    TerzEQ,
    lade_projekt,
    lade_xld,
    lies_xld,
    niere,
    terzpegel,
)

# https://www.afmg.eu/sites/default/files/2024-09/Example%20files.zip
THEATER = Path(os.environ.get("RAUMAKUSTIK_DATEN", "fehlt")) / "xld/Theater.xld"
KOPF = '; Kommentar\n"FileType","Loudspeakers"\n"Format",4.1\n"LengthUnit","m"\n;\n'
FLACH = ",".join(["-12"] * 21)


def eintrag(
    name="Links", ort="3,-5,9", winkel="-10,90,0", modell="box", delay="0,0", pegel=FLACH, mehr=""
):
    return (
        f'"Label","{name}"\n"Position",{ort}\n"Ver/Hor/Rot",{winkel}\n"Speaker","{modell}"\n'
        f'"Delay/Align",{delay}\n"dB 1m",{pegel}\n"Watts",0\n"Phase",0\n{mehr};\n'
    )


@pytest.fixture
def datei(tmp_path):
    def schreibe(*eintraege, kopf=KOPF, zeilenende="\r\n"):
        pfad = tmp_path / "anlage.xld"
        text = (kopf + "".join(eintraege)).replace("\n", zeilenende)
        pfad.write_bytes(text.encode("cp1252"))
        return pfad

    return schreibe


@pytest.mark.parametrize("zeilenende", ["\r\n", "\n", "\r"])
def test_alle_angaben(datei, zeilenende):
    (e,) = lies_xld(datei(eintrag("Bühne, links", delay="12,250"), zeilenende=zeilenende))
    assert (e.name, e.modell, e.position_m) == ("Bühne, links", "box", (3, -5, 9))
    assert (e.azimut_grad, e.elevation_grad, e.rollen_grad) == (0, -10, 0)
    assert e.verzoegerung_s == pytest.approx(0.01225)
    assert e.pegel_db == (-12,) * 21


@pytest.mark.parametrize(
    ("waagrecht", "senkrecht", "richtung"),
    [
        (0, 0, (0, -1, 0)),  # EASE-5-Handbuch 4.1.1: -y ist 0 Grad
        (90, 0, (1, 0, 0)),  # +x ist 90 Grad
        (180, 0, (0, 1, 0)),
        (270, 0, (-1, 0, 0)),
        (-90, 0, (-1, 0, 0)),
        (90, 90, (0, 0, 1)),  # positiv nach oben
    ],
)
def test_hauptachse(datei, waagrecht, senkrecht, richtung):
    pfad = datei(eintrag(winkel=f"{senkrecht},{waagrecht},0"))
    q = lade_xld(pfad, {"box": Quelle((0, 0, 0))})["Links"]
    assert q.drehmatrix()[:, 0] == pytest.approx(richtung, abs=1e-12)


def test_ursprung_und_drehung(datei):
    pfad = datei(eintrag(ort="4,1,2", winkel="0,90,0"))
    (e,) = lies_xld(pfad, ursprung_m=(1, 1, 0), drehung_grad=90)
    # 3 m vor dem Nullpunkt, Blick nach vorne: nach der Drehung beides in +y
    assert e.position_m == pytest.approx((0, 3, 2))
    assert e.azimut_grad == pytest.approx(90)


def test_eq_wirkt_im_pegel(datei):
    werte = [-20.0] * 3 + [-15.0] * 10 + [-18.0] * 8
    pfad = datei(eintrag(pegel=",".join(map(str, werte)), winkel="0,90,0", ort="0,0,0"))
    q = lade_xld(pfad, {"box": Quelle((0, 0, 0), 100.0)})["Links"]
    assert q.verstaerkung_db == -15
    ohne = terzpegel([replace(q, filter=(), verstaerkung_db=0)], [5, 0, 0])[0]
    dazu = terzpegel([q], [5, 0, 0])[0] - ohne
    soll = np.array([-20.0] * 7 + werte)  # unter 100 Hz gilt der Wert bei 100 Hz
    eben = [k for k in range(1, 27) if soll[k - 1] == soll[k] == soll[k + 1]]
    assert dazu[eben] == pytest.approx(soll[eben], abs=1e-6)
    assert np.abs(dazu - soll).max() < 1.0  # an den Stufen mittelt die Terz ueber den Uebergang


def test_flacher_eq_braucht_kein_filter(datei):
    q = lade_xld(datei(eintrag()), {"box": Quelle((0, 0, 0))})["Links"]
    assert q.filter == () and q.verstaerkung_db == -12


def test_vorlagen(datei):
    vorlage = Quelle(
        (9, 9, 9), 120.0, richtcharakteristik=niere, filter=Glocke(1000, -3), verstaerkung_db=2,
        verzoegerung_s=0.001,
    )  # fmt: skip
    array = LineArray(Quelle((0, 0, 0)), (0, 0, 0), 0.3, [2, 4], verstaerkung_db=1)
    pfad = datei(
        eintrag("Fill", modell="box", delay="5,0"),
        eintrag("Main", modell="array", winkel="-3,80,0"),
    )
    anlage = lade_xld(pfad, {"box": vorlage, "array": array})
    fill, main = anlage["Fill"], anlage["Main"]
    assert fill.richtcharakteristik is niere and fill.filter == (Glocke(1000, -3),)
    assert fill.verstaerkung_db == -10 and fill.verzoegerung_s == pytest.approx(0.006)
    assert fill.position_m == (3, -5, 9)
    assert isinstance(main, LineArray) and main.splay_grad == (2, 4)
    assert (main.azimut_grad, main.neigung_grad, main.verstaerkung_db) == (-10, -3, -11)


def test_gleiche_und_leere_namen(datei):
    pfad = datei(eintrag("Sub"), eintrag("Sub"), eintrag(""))
    assert [e.name for e in lies_xld(pfad)] == ["Sub", "Sub (2)", "box"]


def test_fehlende_boxen(datei):
    pfad = datei(eintrag("A", modell="x"), eintrag("B", modell="y"))
    with pytest.raises(ValueError, match="angegeben fuer: x, y"):
        lade_xld(pfad, {})
    assert list(lade_xld(pfad, {"x": None, "y": Quelle((0, 0, 0))})) == ["B"]


@pytest.mark.parametrize(
    ("inhalt", "kopf", "meldung"),
    [
        (eintrag(), "", "keine XLD-Datei"),
        ("", "", "keine XLD-Datei"),
        ("", KOPF, "keine Lautsprecher"),
        (eintrag(), KOPF.replace('"m"', '"ft"'), "Laengeneinheit 'ft'"),
        (eintrag(ort="1,2"), KOPF, "'Position' braucht 3 "),
        (eintrag(ort="1,2,x"), KOPF, "Dezimalpunkt"),
        (eintrag(ort="1,2,nan"), KOPF, "endliche"),
        (eintrag(pegel="-1,-2"), KOPF, "1 oder 21"),
        (eintrag(mehr='"Phase",0\n'), KOPF, "zweimal"),
        ('"Label","A"\n"Speaker","x"\n', KOPF, "'Position' fehlt"),
        ('"Position",1,2,3\n', KOPF, "vor dem ersten"),
    ],
)
def test_fehlerhafte_dateien(datei, inhalt, kopf, meldung):
    with pytest.raises(ValueError, match=meldung):
        lies_xld(datei(inhalt, kopf=kopf))


@pytest.mark.parametrize(
    ("inhalt", "kopf", "meldung"),
    [
        (eintrag(winkel="0,90,15"), KOPF, "Drehsinn"),
        (eintrag(mehr='"Neu",1\n'), KOPF, "unbekannt"),
        (eintrag(), KOPF.replace("4.1", "5"), "nicht geprueft"),
        (eintrag().replace('"Phase",0', '"Phase",90'), KOPF, "Phasenwerte"),
    ],
)
def test_warnungen(datei, inhalt, kopf, meldung):
    with pytest.warns(UserWarning, match=meldung):
        lies_xld(datei(inhalt, kopf=kopf))


def test_projekt(datei, tmp_path):
    schraeg = ",".join(str(-k / 2) for k in range(21))
    pfad = datei(eintrag("L", pegel=schraeg), eintrag("PA", modell="array"))
    array = LineArray(Quelle((0, 0, 0)), (0, 0, 0), 0.3, [2, 4])
    boxen = {"box": Quelle((0, 0, 0)), "array": array}
    projekt = Projekt("Saal", quellen={"L": Quelle((1, 1, 1))}, punkte_m={"A": (10, 0, 1)})
    with pytest.raises(ValueError, match="Schon im Projekt: L"):
        projekt.importiere_xld(pfad, boxen)
    assert not projekt.gruppen and projekt.quellen["L"].position_m == (1, 1, 1)
    assert projekt.importiere_xld(pfad, boxen, ersetzen=True, ursprung_m=(1, 0, 0)) == ["L", "PA"]
    assert projekt.quellen["L"].position_m == (2, -5, 9)
    projekt.berechne("Direkt", "direktschall")
    projekt.speichere(tmp_path / "p.raum")
    neu = lade_projekt(tmp_path / "p.raum")
    assert neu.quellen["L"].filter == projekt.quellen["L"].filter
    assert neu.ist_aktuell("Direkt")


@pytest.mark.skipif(not THEATER.exists(), reason="Beispieldatei von AFMG fehlt")
def test_beispiel_von_afmg():
    """Export aus EASE Focus 3: Buehne bei x = 0, Publikum in +x, links bei -y."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        anlage = lade_xld(THEATER, {"al-4": Quelle((0, 0, 0)), "Dual-18": Quelle((0, 0, 0))})
    assert len(anlage) == 8
    for q in anlage.values():
        vorne = q.drehmatrix()[:, 0]
        assert vorne[0] > 0.7 and vorne[2] <= 0  # alle strahlen ins Publikum, keine nach oben
    links, rechts = (anlage[f"Side Fill {s}"] for s in "LR")
    assert links.position_m[1] < 0 < rechts.position_m[1]
    assert links.drehmatrix()[1, 0] < 0 < rechts.drehmatrix()[1, 0]  # beide nach aussen
    assert not any(isinstance(f, TerzEQ) for q in anlage.values() for f in q.filter)
