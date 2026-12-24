# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich mit gemessenen Daten (BRAS CR2 bis CR4); laeuft nur mit RAUMAKUSTIK_DATEN."""

import re

import bras
import numpy as np
import pytest

from raumakustik import Impulsantwort, echo_kriterium, lade_skp
from raumakustik.echo import ARTEN

ordner = bras.datenordner()
pytestmark = pytest.mark.skipif(
    ordner is None or not all(bras.modellpfad(ordner, s).exists() for s in bras.SZENEN.values()),
    reason="BRAS-Daten fehlen (RAUMAKUSTIK_DATEN)",
)
VOLUMEN_M3 = {"CR2": 146.1, "CR3": 3330.6, "CR4": 8656.5}  # laut mat_CR*.txt


@pytest.fixture(scope="module", params=list(bras.SZENEN))
def szene(request):
    return bras.SZENEN[request.param]


@pytest.fixture(scope="module")
def messung(szene):
    return bras.messung(ordner, szene)


@pytest.mark.parametrize("format_", ["obj", "skp"])
def test_modell(szene, format_):
    raum = bras.raum(ordner, szene, "initial")
    if format_ == "skp":
        pytest.importorskip("openskp")
        pfad = ordner / "konvertierung" / "skp" / f"{szene.name}.skp"
        raum = lade_skp(pfad, {f.material.name: f.material for f in raum.flaechen})
    assert raum.volumen_m3 == pytest.approx(VOLUMEN_M3[szene.name], rel=5e-4)
    if szene is bras.CR2:  # CR3 und CR4 haben im Original einzelne Splitter mit offenen Kanten
        assert raum.pruefe() == []
    # Flaeche je Material laut BRAS: schuetzt vor falsch zugeordneten Materialien
    text = (ordner / "materialien" / "beschreibung" / f"mat_{szene.name}.txt").read_text("utf-8")
    soll = {name: float(m2) for name, m2 in re.findall(r"(mat_\w+)\s+([\d.]+) m²", text)}
    ist = dict.fromkeys(soll, 0.0)
    for f in raum.flaechen:
        ist[f.material.name] += f.flaeche_m2
    assert len(soll) >= 5
    assert ist == pytest.approx(soll, abs=0.01)


def test_auswertung_der_messung(szene, messung):
    # Unsere Auswertung gegen die von BRAS veroeffentlichten Kennwerte (ITA-Toolbox)
    b = bras.BAENDER
    for feld, name in (("t20_s", "T20"), ("edt_s", "EDT")):
        soll = bras.bras_auswertung(ordner, szene, name)[b]
        np.testing.assert_allclose(getattr(messung, feld)[:, b].mean(axis=0), soll, rtol=0.025)
    # BRAS liegt in CR3 und CR4 meist tiefer: vermutlich geht dort ein Teil des Direktschalls
    # beim Abschneiden am Beginn verloren (siehe test_direktschall_zaehlt_ganz)
    soll = bras.bras_auswertung(ordner, szene, "C80")[b]
    toleranz = {"CR2": 0.4, "CR3": 0.7, "CR4": 1.2}[szene.name]
    np.testing.assert_allclose(messung.c80_db[:, b].mean(axis=0), soll, atol=toleranz)


def test_echo_kriterium(szene):
    # In den gemessenen Saelen ist kein Echo zu erwarten: Das Kriterium darf nicht anschlagen
    rate, h = bras.impulsantworten(ordner, szene)
    antwort = Impulsantwort(h[:, : 3 * rate], rate, 250.0)
    for art, a in ARTEN.items():
        wert = echo_kriterium(antwort, art)[0]
        assert np.all((wert > 0.4) & (wert < a.grenze))


def test_simulation():
    # Regressionstest, kein Genauigkeitsnachweis: Abweichungen siehe docs/validierung.md.
    # Baender 1, 2 und 4 kHz mit den an die Messung angepassten Materialdaten
    baender = slice(17, 24, 3)
    s = bras.simulation(ordner, bras.CR2, "fitted", 1500, baender)
    m = bras.messung(ordner, bras.CR2)
    t_sim, t_mess = (k.t20_s[:, baender].mean(axis=0) for k in (s, m))
    np.testing.assert_allclose(t_sim, t_mess, rtol=0.15)
    c_sim, c_mess = (k.c80_db[:, baender].mean(axis=0) for k in (s, m))
    np.testing.assert_allclose(c_sim, c_mess, atol=1.5)


def test_gegenrechnung_mit_pyroomacoustics():
    # Gleiche Geometrie und Materialien in CR2: beide Programme liegen gemeinsam ueber Eyring.
    # pyroomacoustics ist nicht reproduzierbar, erst ab 8000 Strahlen streut es unter 1 %.
    pytest.importorskip("pyroomacoustics")
    import gegenrechnung

    wir, fremd, eyring = gegenrechnung.vergleiche(ordner, bras.CR2, "fitted", 8000)
    assert wir == pytest.approx(fremd, rel=0.03)
    assert wir > 1.03 * eyring


def test_fdtd_im_bass():
    # Regressionstest bei 50 und 63 Hz: Die Pegelverteilung im Raum folgt den gemessenen Moden
    import bras_bass

    baender = range(4, 6)
    t_mess, h_mess = bras_bass.messung(ordner, baender)
    t_sim, h_sim = bras_bass.simulation(ordner, "fitted", 10, baender, prozesse=4)
    mess, sim = (bras_bass.pegelabweichung_db(h) for h in (h_mess, h_sim))
    for i in range(len(baender)):
        assert np.corrcoef(mess[:, i], sim[:, i])[0, 1] > 0.85
    np.testing.assert_allclose(t_sim.mean(axis=0), t_mess.mean(axis=0), rtol=0.35)


def test_direktschallweg():
    # Bekannte Ankunft mit staerkerer Reflexion 1 ms danach
    import bras_masse

    fs, c, wege = 44100, 343.0, np.array([2.0, 4.4])
    h = np.zeros((2, 8192))
    for zeile, weg in zip(h, wege, strict=True):
        zeile[round(weg / c * fs)] = 1.0
        zeile[round((weg / c + 1e-3) * fs)] = 1.5
    ist = bras_masse.direktschallweg_m(h, fs, wege + [0.2, -0.2], c)
    np.testing.assert_allclose(ist, wege, atol=0.01)
