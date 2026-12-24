# SPDX-License-Identifier: GPL-3.0-or-later
import os
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from raumakustik import Lautsprecher, lade_lautsprecher_csv, lade_sofa, schalldruck, terzpegel
from raumakustik.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from raumakustik.lautsprecher import kartesisch

TERZEN = exakte_mittenfrequenzen()
GENELEC = (
    Path(os.environ.get("RAUMAKUSTIK_DATEN", "fehlt"))
    / "referenzdaten/aalto_lautsprecher/LS_directivity_Calibrated_GENELEC_8030B.sofa"
)
KOPF = {"name": "Testbox", "herkunft": "eigene Messung", "abstand_m": "2"}
RUNDE = np.arange(0, 360, 10.0)
HORIZONTAL = np.column_stack([RUNDE, 0 * RUNDE])
VERTIKAL = np.column_stack([0 * RUNDE, RUNDE])
SCHNITTE = np.concatenate([HORIZONTAL, VERTIKAL])
KUGEL = np.array([(a, e) for a in range(0, 360, 10) for e in range(-90, 91, 10)], dtype=float)


def vektoren(winkel):
    return kartesisch(np.column_stack([winkel, np.ones(len(winkel))]))


def abfall_db(n):
    """Auf Achse 0; links staerker als rechts gedaempft, senkrecht anders als waagrecht."""
    x, y, z = n.T
    quer = np.where(y > 0, 12, 8) * y**2 + 5 * z**2
    return (5 * (x - 1) - quer)[:, None] * [1.0, 0.5, 2.0]


def schreibe(pfad, winkel, pegel, phase=None, baender=(125, 500, 2000), kopf=KOPF, zeilen=()):
    spalten = [f"{f:g}" for f in baender]
    if phase is not None:
        spalten += [f"p{f:g}" for f in baender]
        pegel = np.column_stack([pegel, phase])
    text = [f"{k};{v}" for k, v in kopf.items()] + [";".join(["Azimut", "Elevation", *spalten])]
    text += zeilen
    for w, p in zip(winkel, pegel, strict=True):
        text.append(";".join(f"{x:.6f}".replace(".", ",") for x in [*w, *p]))
    pfad.write_text("\n".join(text), encoding="utf-8")
    return pfad


ZUFALL = vektoren(np.random.default_rng(1).uniform([0, -85], [360, 85], (300, 2)))
BAENDER = [8, 14, 20]


@pytest.mark.parametrize(("winkel", "toleranz_db"), [(SCHNITTE, 0.35), (KUGEL, 0.5)])
def test_richtcharakteristik(tmp_path, winkel, toleranz_db):
    # Der Abfall ist in y^2 und z^2 linear: Zwei Schnitte bestimmen ihn vollstaendig
    pfad = schreibe(tmp_path / "box.csv", winkel, 90 + abfall_db(vektoren(winkel)))
    box = lade_lautsprecher_csv(pfad)
    # Rest: Interpolation in 10-Grad-Schritten bei bis zu 45 dB Abfall, bei der Kugel im Betrag
    ist = 20 * np.log10(np.abs(box.richtcharakteristik(ZUFALL, TERZEN[BAENDER])))
    np.testing.assert_allclose(ist, abfall_db(ZUFALL), atol=toleranz_db)
    # 90 dB in 2 m sind 96 dB in 1 m
    np.testing.assert_allclose(box.pegel_1m_db, 90 + 20 * np.log10(2), atol=1e-6)
    assert (box.name, box.bereich_hz, box.originaldatei) == ("Testbox", (125, 2000), "box.csv")
    assert box.importdatum == date.today().isoformat()

    # Als Quelle im Raum, nach +y gedreht: links der Box liegt -x
    q = box.quelle((0, 0, 0), azimut_grad=90)
    ist = terzpegel([q], [[0, 4, 0], [-4, 0, 0], [4, 0, 0]])[:, 8]
    np.testing.assert_allclose(ist, 96.02 - 12.04 - np.array([0, 17, 13]), atol=0.05)


def test_normierte_polardiagramme(tmp_path):
    # Pegel auf Achse stehen in einer eigenen Zeile, die Runden sind auf 0 dB normiert
    pfad = schreibe(
        tmp_path / "n.csv", SCHNITTE, abfall_db(vektoren(SCHNITTE)),
        kopf={"name": "Box", "herkunft": "Datenblatt", "hersteller": "Müller", "version": "3"},
        zeilen=["pegel_1m;;95;98;101"],
    )  # fmt: skip
    pfad.write_bytes(pfad.read_text(encoding="utf-8").encode("cp1252"))  # so speichert Excel
    box = lade_lautsprecher_csv(pfad)
    np.testing.assert_allclose(box.pegel_1m_db[BAENDER], [95, 98, 101])
    # Zwischen den Messfrequenzen linear ueber log(f), ausserhalb Randwert
    assert box.pegel_1m_db[11] == pytest.approx(96.5) and box.pegel_1m_db[-1] == 101
    assert (box.hersteller, box.version) == ("Müller", "3")


def test_drehsinn_und_halbe_runde(tmp_path):
    n = vektoren(SCHNITTE)
    rechts = SCHNITTE * [-1, 1]
    pfad = schreibe(
        tmp_path / "r.csv", rechts, 90 + abfall_db(n), kopf={**KOPF, "azimut_positiv": "rechts"}
    )
    ist = lade_lautsprecher_csv(pfad).richtcharakteristik(ZUFALL, TERZEN[BAENDER])
    np.testing.assert_allclose(20 * np.log10(np.abs(ist)), abfall_db(ZUFALL), atol=0.35)

    # Nur links gemessen: rechts gespiegelt, mit Hinweis
    links = SCHNITTE[:, 0] <= 180
    pfad = schreibe(tmp_path / "h.csv", SCHNITTE[links], 90 + abfall_db(n[links]))
    with pytest.warns(UserWarning, match="horizontalen Runde gemessen, gespiegelt"):
        box = lade_lautsprecher_csv(pfad)
    ist = np.abs(box.richtcharakteristik(ZUFALL * [1, -1, 1], TERZEN[BAENDER]))
    np.testing.assert_allclose(ist, np.abs(box.richtcharakteristik(ZUFALL, TERZEN[BAENDER])))


@pytest.mark.parametrize("winkel", [SCHNITTE, KUGEL])
def test_phase(tmp_path, winkel):
    # Schallzentrum 3 cm vor dem Drehpunkt: spaetere Ankunft hinten, ueber den Sprung bei 180 Grad
    f = np.array(TERZ_MITTENFREQUENZEN[8:21])
    grad = -360 * TERZEN[8:21] * 0.03 / 343 * (1 - vektoren(winkel)[:, :1]) + 170
    pfad = schreibe(
        tmp_path / "p.csv", winkel, np.full(grad.shape, 90.0), (grad + 180) % 360 - 180, f
    )
    box = lade_lautsprecher_csv(pfad)
    soll = -2 * np.pi * TERZEN[8:21] * 0.03 / 343 * (1 - ZUFALL[:, :1])
    ist = box.richtcharakteristik(ZUFALL, TERZEN[8:21])
    np.testing.assert_allclose(np.angle(ist * np.exp(-1j * soll)), 0, atol=0.04)
    # Zwei gleiche Boxen gegeneinander gerichtet: Laufzeitunterschied stimmt im Druck
    p = [
        schalldruck([box.quelle((0, 0, 0), azimut_grad=a)], [[4, 0, 0]], [TERZEN[17]])[0, 0]
        for a in (0, 180)
    ]
    ist = np.angle(p[1] / p[0])
    assert ist == pytest.approx(-2 * np.pi * TERZEN[17] * 0.06 / 343, abs=0.02)


def test_fehlerhafte_tabellen(tmp_path):
    pfad = tmp_path / "f.csv"
    eben = np.zeros((72, 3)) + 90
    ohne = {k: v for k, v in KOPF.items()}
    for kopf, winkel, meldung in (
        ({**ohne, "herkunft": ""}, SCHNITTE, "herkunft"),
        ({**ohne, "abstand_m": ""}, SCHNITTE, "abstand_m"),
        ({**ohne, "abstand_m": "-1"}, SCHNITTE, "positiv"),
        ({**ohne, "azimut_positiv": "oben"}, SCHNITTE, "links oder rechts"),
        ({**ohne, "farbe": "rot"}, SCHNITTE, "farbe"),
        (ohne, HORIZONTAL, "vertikale Runde"),
        (ohne, SCHNITTE[SCHNITTE.sum(axis=1) > 0], "auf Achse"),
        (ohne, SCHNITTE[(SCHNITTE <= 90).all(axis=1) | (SCHNITTE >= 270).any(axis=1)], "Runde"),
    ):
        with pytest.raises(ValueError, match=meldung):
            lade_lautsprecher_csv(schreibe(pfad, winkel, eben[: len(winkel)], kopf=kopf))
    for tabelle, meldung in (
        ("azimut;elevation;130\n0;0;90", "Terz-Nennfrequenz"),
        ("azimut;elevation;125;125\n0;0;90;90", "mehrfach"),
        ("azimut;elevation;125;250;p125\n0;0;90;90;0", "Phase"),
        ("azimut;elevation;125\n0;0;", "Zeile 3, Spalte '125'"),
        ("azimut;elevation;125\n0;0;nan", "Zeile 3, Spalte '125'"),
        ("azimut;elevation;125", "Tabelle fehlt"),
        ("azimut;125\n0;90", "elevation"),
    ):
        pfad.write_text("name;Box\n" + tabelle, encoding="utf-8")
        with pytest.raises(ValueError, match=meldung):
            lade_lautsprecher_csv(pfad)
    # Zwischen den Runden wurde der Pegel verstellt
    pegel = np.repeat([[90.0] * 3, [93.0] * 3], len(RUNDE), axis=0)
    with pytest.warns(UserWarning, match="Achse weichen"):
        lade_lautsprecher_csv(schreibe(pfad, SCHNITTE, pegel))
    grob = np.arange(len(SCHNITTE)) % 3 == 0
    with pytest.warns(UserWarning, match="grob"):
        lade_lautsprecher_csv(schreibe(pfad, SCHNITTE[grob], eben[grob]))


@pytest.mark.skipif(not GENELEC.is_file(), reason="Messdaten fehlen (RAUMAKUSTIK_DATEN)")
def test_zwei_runden_statt_voller_kugel(tmp_path):
    # Aus der vollen Messung nur zwei Runden in 10-Grad-Schritten verwenden
    voll = lade_sofa(GENELEC, positionen=lambda p: p * [-1, 1, 1])
    assert isinstance(voll, Lautsprecher)
    f = np.array(TERZ_MITTENFREQUENZEN)
    werte = voll.richtcharakteristik(vektoren(SCHNITTE), TERZEN)
    pegel = 20 * np.log10(np.abs(werte)) + voll.pegel_1m_db
    kopf = {**KOPF, "abstand_m": "1"}
    pfad = schreibe(tmp_path / "g.csv", SCHNITTE, pegel, np.degrees(np.angle(werte)), f, kopf)
    box = lade_lautsprecher_csv(pfad)
    np.testing.assert_allclose(box.pegel_1m_db, voll.pegel_1m_db, atol=1e-3)
    zufall = np.random.default_rng(2).normal(size=(4000, 3))
    zufall /= np.linalg.norm(zufall, axis=1, keepdims=True)
    fehler = 20 * np.log10(
        np.abs(box.richtcharakteristik(zufall, TERZEN) / voll.richtcharakteristik(zufall, TERZEN))
    )
    vorne = zufall[:, 0] > np.cos(np.radians(60))
    streuung = np.sqrt(np.mean(fehler[vorne] ** 2, axis=0))
    # Ab 40 Hz meist unter 1 dB, um die Uebernahmefrequenz der Chassis (2,5 kHz) mehr
    assert np.median(streuung[3:]) < 0.5 and np.max(streuung) < 4
    assert np.argmax(streuung) == TERZ_MITTENFREQUENZEN.index(2500)
