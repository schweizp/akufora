# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest
from scipy.io import wavfile

from akufora import fortschritt, gpu, impulsantwort, kern
from akufora.baender import bandgrenzen, exakte_mittenfrequenzen
from akufora.direktschall import P_BEZUG_PA, Quelle, schalldruck
from akufora.fdtd import schalldruck_wellen
from akufora.filter import Hochpass
from akufora.geometrie import Material, quader
from akufora.impulsantwort import (
    _blende,
    _Nachhall,
    _Spiegelschall,
    breitband_impulsantwort,
    hochpass,
)
from akufora.kennwerte import kennwerte
from akufora.luft import Luft
from akufora.messung import kurve_aus_impulsantworten
from akufora.raytracing import EnergieZeitKurve, energie_zeit_kurve
from akufora.spiegelquellen import schalldruck_mit_reflexionen

MASSE = (7.0, 5.0, 4.0)
QUELLE = Quelle((1.7, 1.6, 1.5))
PUNKTE = np.array([[5.2, 3.4, 1.8], [2.6, 3.7, 2.4]])
BAENDER = slice(12, 26)  # 315 Hz bis 6,3 kHz
OPTION = {"strahlen": 4000, "dauer_s": 1.2}


@pytest.fixture(scope="module")
def raum():
    return quader(*MASSE, Material("", 0.2, 0.4))


@pytest.fixture(scope="module")
def antwort(raum):
    return breitband_impulsantwort([QUELLE], PUNKTE, raum, **OPTION)


def spektrum(antwort):
    n = antwort.druck_pa.shape[1]
    return np.fft.rfftfreq(n, 1 / antwort.abtastrate_hz), np.fft.rfft(antwort.druck_pa, axis=1)


def test_nachhall_trifft_nachhallzeit_und_energie():
    # Exponentieller Abfall mit bekannter Nachhallzeit und Gesamtenergie, je Band verschieden
    fs, baender = 48_000, list(range(10, 28))
    t60 = np.linspace(2.0, 0.6, 28)
    zeit = (np.arange(2000) + 0.5) * 1e-3
    energie = 10 ** (-6 * zeit[:, None] / t60)
    gesamt = 10 ** (np.linspace(0, -3, 28))
    energie *= gesamt / energie.sum(axis=0)
    kurve = EnergieZeitKurve(np.tile(energie, (40, 1, 1)), 1e-3, np.zeros(40), 0.0)
    laenge = int(2.2 * fs)  # Reserve wie in breitband_impulsantwort
    nachhall = _Nachhall(kurve, baender, laenge, fs)
    laeufe = [np.array([nachhall.spektrum(p, i) for p in range(40)]) for i in range(4)]
    dichte = np.mean([np.mean(np.abs(h) ** 2, axis=0) for h in laeufe], axis=0)
    f = np.fft.rfftfreq(laenge, 1 / fs)
    for b in baender:
        unten, oben = bandgrenzen(exakte_mittenfrequenzen()[b])
        im_band = (f > unten * 1.06) & (f < oben / 1.06)
        assert dichte[im_band].mean() == pytest.approx(gesamt[b], rel=0.12)
    t30 = kennwerte(
        kurve_aus_impulsantworten(np.fft.irfft(laeufe[0][:8], axis=1)[:, : 2 * fs], fs)
    ).t30_s.mean(axis=0)
    np.testing.assert_allclose(t30[BAENDER], t60[BAENDER], rtol=0.05)


def test_nachhall_rechnet_tiefe_terzen_mit_weniger_abtastwerten():
    """Eine Kurve mit nur einem Zeitschritt ergibt in jeder Terz Rauschen genau in dieser Zeit."""
    fs, laenge, dt = 48_000, 48_000, 0.02
    energie = np.zeros((150, 40, 28))
    energie[:, 10] = 1
    kurve = EnergieZeitKurve(energie, dt, np.zeros(150), 0.0)
    nachhall = _Nachhall(kurve, list(range(10, 28)), laenge, fs)
    werte = [len(schritt) for _, _, schritt, _ in nachhall.gewichte]
    assert werte[0] < laenge / 40 and werte[-1] == laenge
    f = np.fft.rfftfreq(laenge, 1 / fs)
    h = np.array([nachhall.spektrum(p, 0) for p in range(150)])
    zeit = (np.arange(laenge) + 0.5) / fs
    for b in (12, 17, 22, 27):
        unten, oben = bandgrenzen(exakte_mittenfrequenzen()[b])
        im_band = np.where((f > unten) & (f < oben), h, 0)
        assert np.mean(np.abs(im_band[:, (f > unten) & (f < oben)]) ** 2) == pytest.approx(1, 0.15)
        verlauf = np.mean(np.fft.irfft(im_band, laenge, axis=1) ** 2, axis=0)
        mitte = zeit[np.searchsorted(np.cumsum(verlauf), verlauf.sum() / 2)]
        assert mitte == pytest.approx(10.5 * dt, abs=2e-3)


def test_nachhall_beginnt_ohne_knack():
    """Die Terzen duerfen ihre ersten Werte nicht gemeinsam haben, sonst steigt C80."""
    fs, laenge = 48_000, 24_000
    kurve = EnergieZeitKurve(np.ones((60, 50, 28)), 0.01, np.zeros(60), 0.0)
    nachhall = _Nachhall(kurve, list(range(10, 28)), laenge, fs)
    h = np.fft.irfft([nachhall.spektrum(p, 0) for p in range(60)], laenge, axis=1)
    leistung = np.mean(h**2, axis=0)
    assert leistung[:10].mean() < 1.5 * leistung.mean()


def test_spiegelschall_wie_schalldruck_mit_reflexionen(raum):
    """Zwei Quellen mit Filter und Verzoegerung, an den Terzmitten gegen die direkte Summe."""
    quellen = [QUELLE, Quelle((3.0, 1.0, 2.0), 85, verzoegerung_s=0.01, filter=[Hochpass(300)])]
    f = np.arange(200, 9000, 0.25)
    ist = _Spiegelschall(quellen, PUNKTE, raum, 2, f, Luft()).spektrum(slice(None))
    for mitte in exakte_mittenfrequenzen()[12:26:4]:
        k = int(np.argmin(np.abs(f - mitte)))
        soll = schalldruck_mit_reflexionen(quellen, PUNKTE, f[k], raum, 2)
        np.testing.assert_allclose(ist[:, k], soll[:, 0], rtol=2e-3)


def test_plaetze_haengen_nicht_voneinander_ab(raum, antwort, monkeypatch):
    """Die Aufteilung in Bloecke aendert nichts."""
    monkeypatch.setattr(impulsantwort, "PLAETZE_JE_BLOCK", 1)
    ist = breitband_impulsantwort([QUELLE], PUNKTE, raum, **OPTION).druck_pa
    np.testing.assert_allclose(ist, antwort.druck_pa, atol=1e-6 * np.abs(ist).max())
    assert ist.dtype == np.float32


def test_unten_gilt_die_fdtd(raum, antwort):
    f, ist = spektrum(antwort)
    wahl = (f > 20) & (f < 190)
    soll = schalldruck_wellen([QUELLE], PUNKTE, f[wahl], raum, dauer_s=1.2) * hochpass(f[wahl])
    assert np.max(np.abs(ist[:, wahl] - soll)) < 0.02 * np.max(np.abs(soll))


def test_oben_gelten_pegel_und_nachhall_der_geometrie(raum, antwort):
    kurve = energie_zeit_kurve([QUELLE], PUNKTE, raum, **OPTION)
    f, h_f = spektrum(antwort)
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    ist = [
        10 * np.log10(np.mean(np.abs(h_f[:, (f > u) & (f < o)]) ** 2, axis=1) / P_BEZUG_PA**2)
        for u, o in zip(unten[BAENDER], oben[BAENDER], strict=True)
    ]
    # Einzelne Terzen schwanken durch Interferenz der Spiegelquellen und Rauschen
    abweichung = np.array(ist).T - kurve.terzpegel_db()[:, BAENDER]
    assert abweichung.std() < 1.5
    assert np.abs(abweichung.mean()) < 0.5
    soll = kennwerte(kurve)
    werte = kennwerte(kurve_aus_impulsantworten(antwort.druck_pa, antwort.abtastrate_hz))
    for name, grenze in (("t20_s", 0.05), ("c80_db", 0.5)):
        a, b = (np.mean(getattr(w, name)[:, BAENDER]) for w in (werte, soll))
        assert abs(a - b) < grenze * (b if name == "t20_s" else 1)


def test_uebergang_erhaelt_direktschall_und_energie():
    # Kohaerent: Gewichte ergeben 1. Fast schalltoter Raum: der Direktschall laeuft glatt durch.
    f = np.linspace(100, 400, 500)
    g = _blende(f, 200, 250)
    assert g[f <= 200].max() == pytest.approx(0, abs=1e-12) and g[f >= 250].min() == 1
    raum = quader(12, 11, 10, Material("", 1.0))
    punkt = [[7.0, 5.6, 5.1]]
    q = Quelle((5.5, 5.5, 5.0), verzoegerung_s=0.004)
    antwort = breitband_impulsantwort([q], punkt, raum, 0.3, strahlen=500)
    f, ist = spektrum(antwort)
    wahl = (f > 150) & (f < 5000)
    soll = schalldruck([q], punkt, f[wahl]) * hochpass(f[wahl])
    # Wandreflexionen der FDTD: hoechstens 5 % der Energie, Wege ueber 10 m
    assert np.max(np.abs(ist[:, wahl] - soll)) < 0.12 * np.max(np.abs(soll))
    zeit = np.linalg.norm(np.subtract(punkt[0], q.position_m)) / 343.2 + 0.004
    spitze = np.argmax(np.abs(antwort.druck_pa[0])) / antwort.abtastrate_hz
    assert spitze == pytest.approx(zeit, abs=3e-5)


def test_wav_und_wiederholbarkeit(tmp_path):
    raum = quader(5, 4, 3, Material("", 0.5, 0.3))
    ruf = {"dauer_s": 0.2, "strahlen": 300, "abtastrate_hz": 44_100, "f_max_hz": 100}
    a, b = (breitband_impulsantwort([QUELLE], [[3.5, 2, 1.5]], raum, **ruf) for _ in range(2))
    assert np.array_equal(a.druck_pa, b.druck_pa)
    spitze = a.speichere_wav(tmp_path / "h.wav")
    rate, h = wavfile.read(tmp_path / "h.wav")
    assert rate == 44_100
    np.testing.assert_allclose(h * spitze, a.druck_pa[0], atol=1e-6 * spitze)


@pytest.mark.skipif(kern.modul is None, reason="C++-Kern nicht gebaut")
def test_strahlen_und_wellen_gleichzeitig(raum, antwort, monkeypatch):
    """Neben der Grafikkarte rechnet der Prozessor den Bass; am Ergebnis aendert das nichts."""
    schritte = []
    monkeypatch.setattr(gpu, "rechnet_mit", lambda plaetze, strahlen: True)
    monkeypatch.setattr(gpu, "lohnt_sich", lambda plaetze, strahlen: False)  # Zufall des Kerns
    fortschritt.empfange(lambda schritt, anteil: schritte.append(schritt))
    try:
        ist = breitband_impulsantwort([QUELLE], PUNKTE, raum, **OPTION)
        with pytest.raises(ValueError, match="Empfangskugel"):
            breitband_impulsantwort([QUELLE], PUNKTE, raum, **{**OPTION, "radius_m": 50})
    finally:
        fortschritt.empfange(None)
    np.testing.assert_array_equal(ist.druck_pa, antwort.druck_pa)
    assert "Strahlen und Wellen" in schritte and "Wellen" not in schritte


def test_ungueltige_eingaben(raum):
    with pytest.raises(ValueError, match="Spiegelordnung"):
        breitband_impulsantwort([QUELLE], PUNKTE, raum, spiegelordnung=-1)
    with pytest.raises(ValueError, match="Abtastrate"):
        breitband_impulsantwort([QUELLE], PUNKTE, raum, abtastrate_hz=800)
