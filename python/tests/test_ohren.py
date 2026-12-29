# SPDX-License-Identifier: GPL-3.0-or-later
"""Anhoeren am Hoerplatz: Laufzeiten, Pegel und Richtungen an beiden Ohren."""

import numpy as np
import pytest
from scipy.io import wavfile

from akufora import Luft, Material, Quelle, breitband_impulsantwort, niere, quader
from akufora.ohren import (
    Kugelkopf,
    falte,
    gezupft,
    klatschen,
    kopfachsen,
    lade_kopf,
    lies_klang,
    ohrantworten,
    speichere_stereo,
)

RATE = 48_000
A_C = 0.0875 / 343.2


def _energie(h, von=0, bis=None):
    return 10 * np.log10(np.sum(h[..., von:bis] ** 2, axis=-1))


@pytest.mark.parametrize("winkel", [0, 30, 60, 90])
def test_laufzeitunterschied_nach_woodworth(winkel):
    """Fernfeld, Ohren bei 90 Grad: a/c * (sin + Winkel)."""
    w = np.radians(winkel)
    kopf = Kugelkopf(ohrwinkel_grad=90)
    gang = kopf.ohrgang(np.array([np.cos(w), np.sin(w), 0]), 4800, RATE)
    f = np.fft.rfftfreq(4800, 1 / RATE)
    phase = np.unwrap(np.angle(gang * np.exp(0j)), axis=1)
    links, rechts = kopf.laufzeit_s(np.array([np.pi / 2 - w, np.pi / 2 + w]))
    assert rechts - links == pytest.approx(A_C * (np.sin(w) + w), abs=1e-9)
    assert f[0] == 0 and np.allclose(np.abs(gang[:, 0]), 1)  # im Bass stoert der Kopf nicht
    steigung = np.diff(phase, axis=1)[:, -100:].mean(axis=1) / (2 * np.pi * f[1])
    assert steigung[0] - steigung[1] == pytest.approx(rechts - links, abs=5e-6)


def test_abschattung_bei_hohen_frequenzen():
    """Grenzwert 1,05 + 0,95 cos(180/150 * Winkel): 6 dB lauter zugewandt, 0,1 bei 150 Grad."""
    kopf = Kugelkopf(ohrwinkel_grad=90)
    hoch = np.abs(kopf.ohrgang(np.array([0.0, 1, 0]), 4800, 10_000_000)[:, -1])
    assert hoch[0] == pytest.approx(2.0, abs=0.01)
    assert hoch[1] == pytest.approx(1.05 + 0.95 * np.cos(np.pi * 180 / 150), abs=0.01)


def test_kopfachsen():
    vorne, links, oben = kopfachsen((0, 2, 5))
    assert np.allclose(vorne, (0, 1, 0)) and np.allclose(links, (-1, 0, 0)) and oben[2] == 1
    assert np.allclose(kopfachsen((0, 0, 1))[0], (1, 0, 0))


@pytest.fixture(scope="module")
def saal():
    raum = quader(12, 9, 5, Material("Wand", 0.25, 0.3))
    quelle = Quelle((2, 4.5, 2), 94, verzoegerung_s=0.003)
    punkte = [(8, 4.5, 1.7), (8, 4.4, 1.7)]
    antwort = breitband_impulsantwort(
        [quelle], punkte, raum, dauer_s=0.8, strahlen=4000, f_max_hz=125
    )
    return raum, quelle, punkte, antwort


def _ohren(saal, blick, nummer=0, **angaben):
    raum, quelle, punkte, antwort = saal
    return ohrantworten(antwort, nummer, [quelle], punkte[nummer], raum, 2, blick, **angaben)


def test_direktschall_ist_vollstaendig_herausgerechnet(saal):
    """Mit einem Kopf, der nichts veraendert, bleibt vom fruehen Schall genau das Original."""

    class Nichts:
        def ohrgang(self, richtung, laenge, rate_hz):
            return np.ones((2, laenge // 2 + 1), dtype=complex)

    raum, quelle, punkte, antwort = saal
    h, ohren = antwort.druck_pa[0], _ohren(saal, (-1, 0, 0), kopf=Nichts())
    weg = np.linalg.norm(np.subtract(punkte[0], quelle.position_m))
    zeit = weg / Luft().schallgeschwindigkeit_m_s + quelle.verzoegerung_s
    n = int(zeit * RATE)
    stelle = slice(n - 5, n + 20)
    assert np.allclose(ohren[0], ohren[1])
    assert np.abs(ohren[0] - h)[stelle].max() < 0.05 * np.abs(h[stelle]).max()
    # Nachhall: gleiche Energie, trotz zufaelliger Phase
    assert _energie(ohren[0], 9600) == pytest.approx(_energie(h, 9600), abs=1.5)


def test_blick_zur_quelle_und_zur_seite(saal):
    vorne, links_davon = _ohren(saal, (-1, 0, 0)), _ohren(saal, (0, 1, 0))
    direkt = slice(850, 1100)
    e = _energie(vorne[:, direkt])
    assert e[0] == pytest.approx(e[1], abs=0.2)
    # Blick nach +y: Die Quelle bei -x liegt links
    e = _energie(links_davon[:, direkt])
    assert e[0] > e[1] + 5
    betrag = np.abs(links_davon[:, direkt])
    erste = np.argmax(betrag > 0.5 * betrag.max(axis=1, keepdims=True), axis=1)
    assert 20 <= erste[1] - erste[0] <= 45  # hoechstens rund 0,7 bis 0,9 ms


def test_nachhall_an_beiden_ohren_gleich_laut_und_verschieden(saal):
    ohren = _ohren(saal, (-1, 0, 0))[:, 9600:]
    e = _energie(ohren)
    assert e[0] == pytest.approx(e[1], abs=1.5)
    f = np.fft.rfftfreq(ohren.shape[1], 1 / RATE)
    s = np.fft.rfft(ohren, axis=1)

    def aehnlich(von, bis):
        b = (f > von) & (f < bis)
        kreuz = np.sum(s[0, b] * np.conj(s[1, b])).real
        return kreuz / np.sqrt(np.sum(np.abs(s[0, b]) ** 2) * np.sum(np.abs(s[1, b]) ** 2))

    assert aehnlich(20, 95) > 0.98
    assert abs(aehnlich(2000, 8000)) < 0.3


def test_messkopf_aus_sofa(tmp_path, saal):
    """Eine kuenstliche Messung des Kugelkopfs klingt wie der Kugelkopf selbst."""
    sofar = pytest.importorskip("sofar")
    winkel = [0, 90, 180, 270]
    kugel, vorlauf, n = Kugelkopf(), 40, 256
    f = np.fft.rfftfreq(n)
    impulse = []
    for w in np.radians(winkel):
        gang = kugel.ohrgang(np.array([np.cos(w), np.sin(w), 0]), n, RATE)
        impulse.append(np.fft.irfft(gang * np.exp(-2j * np.pi * f * vorlauf), n, axis=1))
    sofa = sofar.Sofa("SimpleFreeFieldHRIR", verify=False)
    sofa.Data_IR = 0.01 * np.array(impulse)  # Pegel der Messung ist beliebig
    sofa.Data_SamplingRate = RATE
    sofa.Data_Delay = np.zeros((1, 2))
    sofa.SourcePosition = np.array([[w, 0, 1.5] for w in winkel], dtype=float)
    sofa.ReceiverPosition = np.array([[0, 0.09, 0], [0, -0.09, 0]])
    pfad = tmp_path / "kopf.sofa"
    sofar.write_sofa(str(pfad), sofa)
    kopf = lade_kopf(pfad)
    assert kopf.vorlauf_s * RATE == pytest.approx(vorlauf + 4, abs=8)
    for blick in ((-1, 0, 0), (0, 1, 0)):
        soll = _ohren(saal, blick)[:, 850:1100]
        ist = _ohren(saal, blick, kopf=kopf)[:, 850:1100]
        assert np.allclose(_energie(ist), _energie(soll), atol=1.5)


def test_lade_kopf_lehnt_andere_dateien_ab(tmp_path):
    sofar = pytest.importorskip("sofar")
    sofa = sofar.Sofa("GeneralFIR", verify=False)
    sofa.Data_IR = np.ones((4, 1, 16))
    pfad = tmp_path / "x.sofa"
    sofar.write_sofa(str(pfad), sofa)
    with pytest.raises(ValueError, match="zwei Ohren"):
        lade_kopf(pfad)


def test_mehrere_boxen_mit_richtwirkung_und_invertierung():
    """Ein Boxenpaar symmetrisch zum Platz: beide Ohren gleich laut."""
    raum = quader(12, 9, 5, Material("Wand", 0.4, 0.3))
    paar = [Quelle((1, y, 2), 94, richtcharakteristik=niere) for y in (2, 7)]
    antwort = breitband_impulsantwort(
        paar, [(8, 4.5, 1.7)], raum, dauer_s=0.5, strahlen=2000, f_max_hz=125
    )
    ohren = ohrantworten(antwort, 0, paar, (8, 4.5, 1.7), raum, 2, (-1, 0, 0))
    e = _energie(ohren[:, 800:1300])
    assert e[0] == pytest.approx(e[1], abs=0.3)


def test_klaenge_und_dateien(tmp_path):
    for klang in (klatschen(RATE), gezupft(RATE)):
        assert np.abs(klang).max() == pytest.approx(1) and 2 < len(klang) / RATE < 6
    t = np.arange(4410) / 44_100
    sinus = np.sin(2 * np.pi * 1000 * t)
    stereo = np.round(np.stack([sinus, sinus], axis=1) * 16000).astype(np.int16)
    wavfile.write(tmp_path / "a.wav", 44_100, stereo)
    klang = lies_klang(tmp_path / "a.wav", RATE)
    assert len(klang) == 4800 and np.abs(klang).max() == pytest.approx(1)
    soll = np.sin(2 * np.pi * 1000 * np.arange(4800) / RATE)
    assert np.allclose(klang[500:4300], soll[500:4300], atol=0.03)
    (tmp_path / "b.wav").write_bytes(b"kein Ton")
    with pytest.raises(ValueError, match="WAV"):
        lies_klang(tmp_path / "b.wav")
    wavfile.write(tmp_path / "c.wav", 8000, np.zeros(80, np.int16))
    with pytest.raises(ValueError, match="Stille"):
        lies_klang(tmp_path / "c.wav")

    impuls = np.zeros((2, 10))
    impuls[0, 3], impuls[1, 5] = 0.5, -0.25
    ohren = falte(np.array([1.0, 0.5]), impuls)
    assert np.allclose(ohren[0, 3:5], [0.5, 0.25]) and np.allclose(ohren[1, 5:7], [-0.25, -0.125])
    speichere_stereo(tmp_path / "d.wav", ohren, RATE)
    rate, daten = wavfile.read(tmp_path / "d.wav")
    assert rate == RATE and daten.shape == (11, 2) and daten[3, 0] == 16384
    with pytest.raises(ValueError, match="verzerren"):
        speichere_stereo(tmp_path / "e.wav", 3 * ohren, RATE)
