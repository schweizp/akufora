# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import replace

import numpy as np
import pytest
from scipy import signal
from scipy.integrate import quad

from raumakustik import (
    Glocke,
    Hochpass,
    Luft,
    Material,
    Projekt,
    Quelle,
    TerzEQ,
    Tiefpass,
    breitband_impulsantwort,
    energie_zeit_kurve,
    lade_projekt,
    quader,
    reflektogramm,
    schalldruck,
    schalldruck_mit_reflexionen,
    schalldruck_wellen,
    terzpegel,
    terzpegel_mit_reflexionen,
)
from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen
from raumakustik.filter import bandenergie, frequenzgang

F = np.geomspace(10, 20_000, 500)
MITTEN = exakte_mittenfrequenzen()


def db(h):
    return 20 * np.log10(np.abs(h))


@pytest.mark.parametrize("ordnung", range(1, 9))
def test_butterworth_wie_scipy(ordnung):
    for klasse, art in ((Tiefpass, "lowpass"), (Hochpass, "highpass")):
        zaehler, nenner = signal.butter(ordnung, 2 * np.pi * 100, art, analog=True)
        soll = signal.freqs(zaehler, nenner, 2 * np.pi * F)[1]
        ist = klasse(100, ordnung, "butterworth").frequenzgang(F)
        np.testing.assert_allclose(ist, soll, rtol=1e-6)
        assert db(klasse(100, ordnung, "butterworth").frequenzgang(100)) == pytest.approx(-3.0103)


@pytest.mark.parametrize("ordnung", [2, 4, 6, 8])
def test_linkwitz_riley(ordnung):
    tief, hoch = (k(80, ordnung).frequenzgang(F) for k in (Tiefpass, Hochpass))
    assert db(Tiefpass(80, ordnung).frequenzgang(80)) == pytest.approx(-6.0206)
    # Beide Wege zusammen sind im Betrag flach, ueberall gleichphasig (Ordnung 2, 6: gegenphasig)
    vorzeichen = 1 if ordnung % 4 == 0 else -1
    np.testing.assert_allclose(np.abs(tief + vorzeichen * hoch), 1, atol=1e-9)
    # Flankensteilheit 6 dB je Oktave und Ordnung
    steil = db(Tiefpass(80, ordnung).frequenzgang(np.array([8000, 16000])))
    assert steil[0] - steil[1] == pytest.approx(6.0206 * ordnung, abs=0.01)


def test_glocke():
    for gewinn in (6, -9):
        g = Glocke(1000, gewinn, 2)
        assert db(g.frequenzgang(1000)) == pytest.approx(gewinn)
        np.testing.assert_allclose(db(g.frequenzgang(np.array([1, 1e6]))), 0, atol=1e-3)
        # Bandbreite bei halber Verstaerkung: f0 / Guete, geometrisch symmetrisch um f0
        rand = 1000 * (np.sqrt(1 + 1 / 16) + np.array([-0.25, 0.25]))
        np.testing.assert_allclose(db(g.frequenzgang(rand)), gewinn / 2, atol=1e-9)
    # Gegenlaeufige Glocken heben sich in Betrag und Phase auf
    paar = [Glocke(1000, 6, 2), Glocke(1000, -6, 2)]
    np.testing.assert_allclose(frequenzgang(paar, F), 1, atol=1e-12)


def test_minimalphase_ist_kausal():
    # Kausale Antwort: Schwerpunkt hinter, praktisch nichts vor dem Zeitpunkt 0
    f = np.fft.rfftfreq(1 << 16, 1 / 8000)
    f[0] = 1e-6
    band = np.exp(-((f / 1500) ** 2))
    for eines in (Tiefpass(100), Hochpass(50, 3, "butterworth"), Glocke(200, 10, 5)):
        h = np.fft.irfft(eines.frequenzgang(f) * band, 1 << 16)
        vorher = h[(1 << 15) : -10]  # 10 Werte: Breite der gaussfoermigen Bandbegrenzung
        assert np.sum(vorher**2) < 1e-6 * np.sum(h**2)


@pytest.mark.parametrize("angaben", [
    (Tiefpass, 0), (Hochpass, np.nan), (Tiefpass, 100, 3), (Tiefpass, 100, 9, "butterworth"),
    (Tiefpass, 100, 4, "bessel"), (Glocke, 100, np.inf), (Glocke, 100, 3, 0), (Glocke, -1, 3),
])  # fmt: skip
def test_ungueltig(angaben):
    with pytest.raises(ValueError):
        angaben[0](*angaben[1:])


def exakter_terzpegel(quellen, punkt, **angaben):
    """Bandmittel aus 400 Einzelfrequenzen; Luft und Pegel dabei fast konstant."""
    unten, oben = bandgrenzen(MITTEN)
    f = unten[:, None] + (oben - unten)[:, None] * (np.arange(400) + 0.5) / 400
    p = schalldruck(quellen, punkt, f.ravel(), **angaben).reshape(28, 400)
    return 10 * np.log10(np.mean(np.abs(p) ** 2, axis=1) / 4e-10)


def test_terzpegel_mittelt_filter_im_band():
    trocken = Luft(20, 50)
    # Schmale Glocke, steile Flanken und Laufzeitunterschied zugleich
    sub = Quelle((0, 0, 0), 100, filter=[Tiefpass(90, 8), Glocke(50, 8, 8)])
    top = Quelle((1.5, 0, 2), 97, filter=Hochpass(90, 8), verzoegerung_s=2e-3)
    ohne = Quelle((0, 3, 1), 90)
    assert top.filter == (Hochpass(90, 8),)
    for quellen in ([sub], [sub, top], [sub, top, ohne]):
        ist = terzpegel(quellen, (6, 1, 0), trocken)[0]
        soll = exakter_terzpegel(quellen, (6, 1, 0), luft=trocken)
        belegt = soll > 40  # darunter liegt der Sub ueber 1 kHz
        assert np.count_nonzero(belegt) >= 10
        np.testing.assert_allclose(ist[belegt], soll[belegt], atol=0.15)
    # Filter ohne Wirkung aendern nichts, auch nicht an der Interferenz
    neutral = [replace(q, filter=Glocke(100, 0)) for q in (sub, top)]
    leer = [replace(q, filter=()) for q in (sub, top)]
    np.testing.assert_allclose(terzpegel(neutral, (6, 1, 0)), terzpegel(leer, (6, 1, 0)), atol=1e-9)


def test_weiche_zwischen_sub_und_topteil():
    # Beide gleich weit entfernt: mit Linkwitz-Riley 24 dB/Okt. bleibt der Pegel der Einzelbox
    punkt, eine = (0, 10, 0), Quelle((0, 0, 0), 100)
    sub, top = (replace(eine, filter=k(100)) for k in (Tiefpass, Hochpass))
    soll = terzpegel([eine], punkt)[0]
    np.testing.assert_allclose(terzpegel([sub, top], punkt)[0], soll, atol=0.02)
    # Verpolt: Ausloeschung bei der Uebernahmefrequenz, weit daneben keine Wirkung
    verpolt = terzpegel([sub, replace(top, invertiert=True)], punkt)[0] - soll
    assert verpolt[7] < -15 and abs(verpolt[0]) < 0.1 and abs(verpolt[17]) < 0.1


def test_alle_verfahren_mit_filter():
    # Ein Filter wirkt ueberall als derselbe Faktor
    raum = quader(5, 4, 3, Material("Putz", 0.3, 0.3))
    q = Quelle((1.2, 1.1, 1.3), 90)
    kette = (Hochpass(120), Glocke(400, 9, 3))
    mit, punkt = replace(q, filter=kette), (3.1, 2.4, 1.5)
    f = np.array([70.0, 111.0, 200.0])
    h = frequenzgang(kette, f)
    for funktion in (
        lambda q: schalldruck([q], punkt, f),
        lambda q: schalldruck_mit_reflexionen([q], punkt, f, raum),
        lambda q: schalldruck_wellen([q], punkt, f, raum, dauer_s=0.3),
    ):
        np.testing.assert_allclose(funktion(mit)[0], funktion(q)[0] * h, rtol=1e-6)

    energie = bandenergie(kette)
    angaben = dict(strahlen=500, radius_m=0.5, dauer_s=0.3)
    np.testing.assert_allclose(
        energie_zeit_kurve([mit], punkt, raum, **angaben).energie_pa2,
        energie_zeit_kurve([q], punkt, raum, **angaben).energie_pa2 * energie,
        rtol=1e-9,
    )
    for a, b in zip(reflektogramm(mit, punkt, raum), reflektogramm(q, punkt, raum), strict=True):
        np.testing.assert_allclose(a.pegel_db, b.pegel_db + 10 * np.log10(energie), atol=1e-9)
    ein_weg = terzpegel_mit_reflexionen([mit], punkt, raum, 0)
    np.testing.assert_allclose(ein_weg, terzpegel([mit], punkt), atol=1e-9)


def test_impulsantwort_mit_filter():
    # Nur eine schallweiche Wand: Direktschall ueberwiegt, H ist exakt je Frequenz enthalten
    raum = quader(6, 5, 4, Material("Weich", 0.999, 0.0))
    q = Quelle((2, 2, 2), 94)
    kette = (Glocke(1000, 12, 8), Tiefpass(3000, 2, "butterworth"))
    angaben = dict(dauer_s=0.3, f_max_hz=80, abtastrate_hz=16_000, strahlen=300, radius_m=0.8)
    p, p0 = (
        np.fft.rfft(
            breitband_impulsantwort([x], (3.2, 2.5, 2.2), raum, **angaben).druck_pa[0], 4800
        )
        for x in (replace(q, filter=kette), q)
    )
    f = np.fft.rfftfreq(4800, 1 / 16_000)
    bereich = (f > 200) & (f < 6000)
    fehler = p[bereich] / p0[bereich] - frequenzgang(kette, f[bereich])
    assert np.sqrt(np.mean(np.abs(fehler) ** 2)) < 0.06


def test_projektdatei(tmp_path):
    kette = [Hochpass(80, 6, "butterworth"), Glocke(1000, -3, 2), Tiefpass(8000)]
    projekt = Projekt(
        "P", quellen={"Q": Quelle((0, 0, 0), filter=kette)}, punkte_m={"A": (3, 0, 0)}
    )
    projekt.berechne("D", "direktschall")
    projekt.speichere(tmp_path / "p.raumakustik")
    zurueck = lade_projekt(tmp_path / "p.raumakustik")
    assert zurueck.quellen["Q"].filter == tuple(kette) and zurueck.ist_aktuell("D")
    kette[1] = Glocke(1000, -4, 2)
    zurueck.quellen["Q"] = replace(zurueck.quellen["Q"], filter=kette)
    assert not zurueck.ist_aktuell("D")

    class Eigener:
        def frequenzgang(self, f):
            return np.ones(np.shape(f))

    projekt.quellen["Q"] = replace(projekt.quellen["Q"], filter=Eigener())
    with pytest.raises(ValueError, match="laesst sich nicht speichern"):
        projekt.speichere(tmp_path / "p.raumakustik")


def test_terz_eq_betrag():
    pegel = np.linspace(-12, 3, 28)
    eq = TerzEQ(pegel)
    assert db(eq.frequenzgang(MITTEN)) == pytest.approx(pegel)
    assert db(eq.frequenzgang(np.array([1.0, 30_000]))) == pytest.approx([-12, 3])
    assert TerzEQ([-6.0] * 28).frequenzgang(F) == pytest.approx(10 ** (-6 / 20))


def test_terz_eq_phase_einer_geraden():
    """Eine Flanke von 6 dB je Oktave ohne Ende dreht die Phase um 90 Grad, eine von 20 dB je
    Dekade ueber die Breite B um 1/pi * Integral ln coth(|u|/2) ueber B."""
    eq = TerzEQ(20 * np.log10(MITTEN / 1000))
    f = 450.0
    grenzen = np.log(MITTEN[[0, -1]] / f)
    flaeche = sum(quad(lambda t: -np.log(np.tanh(t / 2)), 0, abs(g), limit=200)[0] for g in grenzen)
    phase = np.angle(eq.frequenzgang(np.array([f]))[0])
    assert phase == pytest.approx(flaeche / np.pi, rel=1e-6)
    assert np.degrees(phase) == pytest.approx(90, abs=5)


def test_terz_eq_phase_wie_minimalphasiges_filter():
    """Terzwerte einer breiten Glocke geben auch deren Phase, denn sie ist minimalphasig."""
    glocke = Glocke(1000, -9, 0.7)
    eq = TerzEQ(db(glocke.frequenzgang(MITTEN)))
    f = np.geomspace(50, 8000, 60)
    unterschied = np.angle(eq.frequenzgang(f) / glocke.frequenzgang(f), deg=True)
    assert np.abs(unterschied).max() < 1.5


def test_terz_eq_ist_kausal():
    """Vor dem Impuls kommt nichts: Minimalphase statt Nullphase."""
    fs, n = 48_000, 2**16
    pegel = np.where(np.arange(28) < 14, -12.0, 0.0)
    f = np.fft.rfftfreq(n, 1 / fs)
    h = np.ones(len(f), dtype=complex)
    h[1:] = TerzEQ(pegel).frequenzgang(f[1:])
    h[0], h[-1] = abs(h[1]), abs(h[-1])
    vorher, ohne_phase = (np.sum(np.fft.irfft(x)[n // 2 :] ** 2) for x in (h, np.abs(h)))
    assert vorher < 0.01 * ohne_phase  # Rest: Knick an der halben Abtastrate


def test_terz_eq_lehnt_falsche_werte_ab():
    for werte in ([0.0] * 21, [np.nan] * 28):
        with pytest.raises(ValueError, match="28 endliche"):
            TerzEQ(werte)
