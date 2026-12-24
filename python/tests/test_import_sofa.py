# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from raumakustik import Quelle, lade_sofa, niere, schalldruck, schalldruck_wellen, terzpegel
from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.fdtd import multipolanteile
from raumakustik.geometrie import Material, quader

sofar = pytest.importorskip("sofar")

TERZEN = exakte_mittenfrequenzen()
FEIN_HZ = 1000 * 2.0 ** (np.arange(-72, 45) / 12)  # 12 Stuetzstellen je Oktave
GENELEC = (
    Path(os.environ.get("RAUMAKUSTIK_DATEN", "fehlt"))
    / "referenzdaten/aalto_lautsprecher/LS_directivity_Calibrated_GENELEC_8030B.sofa"
)


def messrichtungen(schritt=10):
    """Azimut, Elevation (Grad); die Pole kommen wie in echten Dateien mehrfach vor."""
    e, a = np.meshgrid(np.arange(-90, 91, schritt), np.arange(0, 360, schritt), indexing="ij")
    return np.column_stack([a.ravel(), e.ravel()]).astype(float)


def vektoren(winkel):
    a, e = np.radians(winkel).T
    return np.column_stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


def muster(n, f):
    """Niere, nach links lauter, mit richtungsabhaengiger Phase; auf Achse 1."""
    return niere(n, f) * (1 + 0.4 * n[:, 1:2]) * np.exp(1j * (n[:, 1:2] - n[:, 2:3]))


def schreibe(pfad, winkel, spektren, frequenz, abstand=2.0, **felder):
    """Spektren (R, F) oder (M, R, F) als FreeFieldDirectivityTF."""
    sofa = sofar.Sofa("FreeFieldDirectivityTF")
    sofa.GLOBAL_Title, sofa.GLOBAL_License = "Testbox", "CC0"
    spektren = np.asarray(spektren)
    spektren = spektren if spektren.ndim == 3 else spektren[None]
    sofa.Data_Real, sofa.Data_Imag, sofa.N = spektren.real, spektren.imag, np.asarray(frequenz)
    sofa.ReceiverPosition = np.column_stack([winkel, np.full(len(winkel), abstand)])
    sofa.Description = np.full((len(spektren), 1), "Einheit")
    for name, wert in felder.items():
        setattr(sofa, name, wert)
    sofar.write_sofa(str(pfad), sofa)
    return pfad


@pytest.mark.parametrize("frequenz", [TERZEN, FEIN_HZ])
def test_spektrum(tmp_path, frequenz):
    winkel = messrichtungen()
    # Auf Achse 0,5 Pa in 2 m Abstand: 1 Pa in 1 m, also 94 dB; eigener Phasengang der Box
    phasengang = np.exp(-2j * np.pi * frequenz * 1e-4)
    spektren = 0.5 * muster(vektoren(winkel), frequenz) * phasengang
    box = lade_sofa(schreibe(tmp_path / "box.sofa", winkel, spektren, frequenz))
    np.testing.assert_allclose(box.pegel_1m_db, 94.0, atol=0.01)
    assert (box.name, box.lizenz) == ("Testbox", "CC0")
    n = vektoren(np.random.default_rng(1).uniform([0, -80], [360, 80], (200, 2)))
    f = np.array([50.0, 230.0, 1000.0, 5000.0])
    np.testing.assert_allclose(box.richtcharakteristik(n, f), muster(n, f), atol=0.02)

    # Als Quelle im Direktschall, gedreht
    q = box.quelle((0, 0, 0), azimut_grad=90, verstaerkung_db=-6)
    soll = 94 - 6 - 20 * np.log10(4)
    np.testing.assert_allclose(terzpegel([q], [0, 4, 0])[0, :15], soll, atol=0.02)
    assert np.all(terzpegel([q], [0, -4, 0])[0] < soll - 40)
    # Links der Box liegt nach der Drehung -x
    p = schalldruck([q], [[-4, 0, 0], [4, 0, 0]], [100.0])
    assert abs(p[0, 0]) / abs(p[1, 0]) == pytest.approx(1.4 / 0.6, rel=0.02)


def test_impulsantworten(tmp_path):
    # Abtastwert mit Gewicht der Richtung, dazu je Richtung ein Laufzeitunterschied, zur Haelfte
    # in Data.Delay
    winkel, rate = messrichtungen(), 48000
    n = vektoren(winkel)
    weg = np.round(6 * (1 - n[:, 0]))
    antworten = np.zeros((1, len(n), 4800))
    antworten[0, np.arange(len(n)), 100 + weg.astype(int)] = 1 + 0.5 * n[:, 0]
    sofa = sofar.Sofa("GeneralFIR")
    sofa.Data_IR, sofa.Data_SamplingRate = antworten, rate
    sofa.Data_Delay = weg[None]
    sofa.ReceiverPosition = np.column_stack([winkel, np.ones(len(n))])
    sofa.ReceiverPosition_Type, sofa.ReceiverPosition_Units = "spherical", "degree, degree, metre"
    sofa.SourcePosition, sofa.SourcePosition_Type = np.zeros((1, 3)), "cartesian"
    sofa.SourcePosition_Units = "metre"
    sofar.write_sofa(str(tmp_path / "ir.sofa"), sofa)
    box = lade_sofa(tmp_path / "ir.sofa", bezugspegel_db=100)
    np.testing.assert_allclose(box.pegel_1m_db, 100 + 20 * np.log10(1.5), atol=0.01)
    ist = box.richtcharakteristik(np.array([[0, 1.0, 0], [-1, 0, 0]]), TERZEN[:18])
    np.testing.assert_allclose(np.abs(ist), [[1 / 1.5] * 18, [0.5 / 1.5] * 18], atol=0.01)
    soll = np.exp(-2j * np.pi * TERZEN[:14] * 12 / rate)  # 90 Grad: 6 + 6 Abtastwerte
    np.testing.assert_allclose(np.angle(ist[0, :14] / soll), 0, atol=0.03)


def test_ausrichtung_aus_der_datei(tmp_path):
    # Die Box blickt in der Datei nach +y und steht auf dem Kopf
    lokal = messrichtungen()
    n = vektoren(lokal)
    global_ = n[:, :1] * [0, 1, 0] + n[:, 1:2] * [1, 0, 0] + n[:, 2:] * [0, 0, -1]
    winkel = np.column_stack(
        [np.degrees(np.arctan2(global_[:, 1], global_[:, 0])), np.degrees(np.arcsin(global_[:, 2]))]
    )
    pfad = schreibe(
        tmp_path / "a.sofa", winkel, muster(n, TERZEN), TERZEN,
        SourceView=np.array([[0, 1, 0]]), SourceUp=np.array([[0, 0, -1]]),
    )  # fmt: skip
    r = vektoren(np.array([[30.0, 10.0], [200.0, -40.0], [90.0, 0.0]]))
    ist = lade_sofa(pfad).richtcharakteristik(r, TERZEN[:5])
    np.testing.assert_allclose(ist, muster(r, TERZEN[:5]), atol=0.02)


def test_auswahl_der_messung(tmp_path):
    winkel = messrichtungen(30)
    paar = np.array([1.0, 0.1])[:, None, None] * np.ones((2, len(winkel), 28))
    pfad = schreibe(tmp_path / "m.sofa", winkel, paar, TERZEN, abstand=1.0)
    with pytest.raises(ValueError, match="2 Messungen"):
        lade_sofa(pfad)
    np.testing.assert_allclose(lade_sofa(pfad, messung=1).pegel_1m_db, 74, atol=0.01)
    with pytest.raises(ValueError, match="zwischen 0 und 1"):
        lade_sofa(pfad, messung=2)


def test_unbrauchbare_dateien(tmp_path, monkeypatch):
    winkel = messrichtungen()
    n = vektoren(winkel)
    eins = np.ones((len(winkel), 28))
    # Winkel als Meter beschriftet, im Uhrzeigersinn
    pfad = schreibe(
        tmp_path / "w.sofa", winkel, muster(n * [1, -1, 1], TERZEN), TERZEN, abstand=1.0,
        ReceiverPosition_Type="cartesian", ReceiverPosition_Units="metre",
    )  # fmt: skip
    with pytest.raises(ValueError, match="positionen"):
        lade_sofa(pfad)
    box = lade_sofa(pfad, positionen=lambda p: p * [-1, 1, 1])
    np.testing.assert_allclose(
        box.richtcharakteristik(n, TERZEN[:3]), muster(n, TERZEN[:3]), atol=0.02
    )

    oben = winkel[:, 1] >= 0
    with pytest.raises(ValueError, match="volle Kugel"):
        lade_sofa(schreibe(tmp_path / "h.sofa", winkel[oben], eins[oben], TERZEN))
    hinten = np.abs(winkel[:, 0] - 180) < 150
    with pytest.raises(ValueError, match="auf der Achse"):
        lade_sofa(schreibe(tmp_path / "v.sofa", winkel[hinten], eins[hinten], TERZEN))
    nur_real = np.cos(3 * n[:, 1:2]) * eins
    with pytest.warns(UserWarning, match="Imaginaerteil"):
        lade_sofa(schreibe(tmp_path / "r.sofa", winkel, nur_real, TERZEN))
    monkeypatch.setitem(sys.modules, "sofar", None)
    with pytest.raises(ImportError, match="sofar"):
        lade_sofa(pfad)


def test_in_der_fdtd(tmp_path):
    # Eingelesene Niere gegen die Formel
    winkel = messrichtungen()
    pfad = schreibe(
        tmp_path / "n.sofa", winkel, niere(vektoren(winkel), TERZEN), TERZEN, abstand=1.0
    )
    raum, f = quader(5, 4, 3, Material("", 0.3)), np.linspace(30, 100, 20)
    ort = {"position_m": (1.5, 1.7, 1.1), "azimut_grad": 30}
    box = lade_sofa(pfad)
    option = {"f_max_hz": 100, "dauer_s": 0.4}
    ist, soll = (
        schalldruck_wellen([q], [4, 3, 1], f, raum, **option)
        for q in (box.quelle(**ort), Quelle(richtcharakteristik=niere, **ort))
    )
    assert np.max(np.abs(ist - soll)) < 0.01 * np.max(np.abs(soll))


@pytest.mark.skipif(not GENELEC.is_file(), reason="Messdaten fehlen (RAUMAKUSTIK_DATEN)")
def test_gemessener_studiomonitor():
    # Genelec 8030B (Aalto, CC BY 4.0): Azimut steht im Uhrzeigersinn und als Meter in der Datei
    box = lade_sofa(GENELEC, positionen=lambda p: p * [-1, 1, 1])
    assert np.ptp(box.pegel_1m_db[5:]) < 6  # 63 Hz bis 10 kHz
    richtung = np.array([[0, 1.0, 0], [0, -1, 0], [-1, 0, 0]])
    links, rechts, hinten = 20 * np.log10(np.abs(box.richtcharakteristik(richtung, TERZEN)))
    np.testing.assert_allclose(links[4:], rechts[4:], atol=1.5)  # Gehaeuse ist symmetrisch
    assert np.all(np.abs(hinten[4:8]) < 4) and np.all(hinten[17:] < -10)
    # Im Bass genuegen Monopol, Dipole und Quadrupole
    rest = multipolanteile(box.quelle((0, 0, 0)), TERZEN[5:12])[1]
    assert rest.max() < 0.05
