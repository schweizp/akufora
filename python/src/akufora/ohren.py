# SPDX-License-Identifier: GPL-3.0-or-later
"""Anhoeren am Hoerplatz mit Kopfhoerer (Pflichtenheft F18): von der Impulsantwort zu zwei Ohren.

Die Breitband-Impulsantwort eines Platzes enthaelt keine Richtungen. Direktschall, Beugung und
Spiegelquellen werden deshalb nachgerechnet, abgezogen und je Richtung durch die
Aussenohr-Uebertragungsfunktion (HRTF) gefuehrt. Der Rest ist

- unter f_max der Wellenrechnung an beiden Ohren gleich, denn der Kopf ist dort klein gegen die
  Wellenlaenge,
- darueber Nachhall, der von allen Seiten gleich stark kommt: aufgeteilt auf RICHTUNGEN virtuelle
  Quellen mit zufaelliger Phase. Spaete einzelne Echos verlieren dadurch ihre Richtung.

Ohne HRTF-Datei gilt der Kugelkopf nach Brown und Duda (1998), "A structural model for binaural
sound synthesis": Laufzeit und Abschattung einer Kugel. Ohrmuscheln fehlen darin, vorne und hinten
sowie oben und unten sind kaum zu unterscheiden.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.io import wavfile
from scipy.signal import oaconvolve, resample_poly

from akufora.baender import exakte_mittenfrequenzen, terzwerte_bei
from akufora.direktschall import Quelle
from akufora.filter import frequenzgang
from akufora.geometrie import Raum
from akufora.hdf5 import pruefe_verweise
from akufora.impulsantwort import UEBERGANG, Impulsantwort, _blende, hochpass
from akufora.luft import Luft
from akufora.spiegelquellen import _anteile

KOPFRADIUS_M = 0.0875
OHRWINKEL_GRAD = 100.0  # Ohren sitzen etwas hinter der Mitte
RICHTUNGEN = 24
STREUDAUER_S = 0.02  # so weit verteilt die zufaellige Phase den Nachhall in der Zeit
AUSLAUF_S = 0.15
KLANG_MAX_S = 120.0
SPITZE = 0.9


class Kopf(Protocol):
    def ohrgang(self, richtung: np.ndarray, laenge: int, rate_hz: int) -> np.ndarray:
        """Komplexe Frequenzgaenge (2, laenge // 2 + 1), links und rechts, bezogen auf den Schall
        am Ort der Kopfmitte. richtung: Einheitsvektor zur Quelle, x vorne, y links, z oben."""
        ...


@dataclass(frozen=True)
class Kugelkopf:
    """Starre Kugel, gerechnet statt gemessen."""

    radius_m: float = KOPFRADIUS_M
    ohrwinkel_grad: float = OHRWINKEL_GRAD
    schallgeschwindigkeit_m_s: float = 343.2

    def laufzeit_s(self, winkel_rad: np.ndarray) -> np.ndarray:
        """Ankunft am Ohr nach der Kopfmitte; winkel zwischen Quelle und Ohr (Woodworth)."""
        weg = np.where(winkel_rad < np.pi / 2, -np.cos(winkel_rad), winkel_rad - np.pi / 2)
        return self.radius_m / self.schallgeschwindigkeit_m_s * weg

    def ohrgang(self, richtung: np.ndarray, laenge: int, rate_hz: int) -> np.ndarray:
        w = np.radians(self.ohrwinkel_grad)
        ohren = np.array([[np.cos(w), np.sin(w), 0], [np.cos(w), -np.sin(w), 0]])
        winkel = np.arccos(np.clip(ohren @ richtung, -1, 1))
        # Abschattung nach Brown und Duda: +6 dB zugewandt, am staerksten gedaempft bei 150 Grad
        alpha = 1.05 + 0.95 * np.cos(winkel / np.radians(150) * np.pi)
        omega = 2 * np.pi * np.fft.rfftfreq(laenge, 1 / rate_hz)
        x = 1j * omega * self.radius_m / self.schallgeschwindigkeit_m_s / 2
        schatten = (1 + alpha[:, None] * x) / (1 + x)
        return schatten * np.exp(-1j * np.outer(self.laufzeit_s(winkel), omega))


@dataclass(frozen=True, eq=False)
class Messkopf:
    """Gemessene Aussenohr-Impulsantworten, je Richtung die naechste Messung.

    richtungen: Einheitsvektoren (R, 3); impulse: (R, 2, N), links und rechts.
    vorlauf_s: Laufzeit bis zur Kopfmitte, die in den Messungen steckt.
    """

    name: str
    richtungen: np.ndarray
    impulse: np.ndarray
    rate_hz: int
    vorlauf_s: float

    def ohrgang(self, richtung: np.ndarray, laenge: int, rate_hz: int) -> np.ndarray:
        h = self.impulse[int(np.argmax(self.richtungen @ richtung))]
        if rate_hz != self.rate_hz:
            teiler = np.gcd(rate_hz, self.rate_hz)
            h = resample_poly(h, rate_hz // teiler, self.rate_hz // teiler, axis=1)
            h = h * self.rate_hz / rate_hz  # gleiches Spektrum
        f = np.fft.rfftfreq(laenge, 1 / rate_hz)
        return rfft(h[:, :laenge], laenge, axis=1) * np.exp(2j * np.pi * f * self.vorlauf_s)


def lade_kopf(pfad: str | Path) -> Messkopf:
    """HRTF aus einer SOFA-Datei mit Impulsantworten (SimpleFreeFieldHRIR, AES69)."""
    try:
        import sofar
    except ImportError as fehler:
        raise ImportError("Für SOFA-Dateien fehlt sofar: pip install akufora[sofa]") from fehler
    pruefe_verweise(pfad)
    sofa = sofar.read_sofa(str(pfad), verify=False, verbose=False)
    impulse = np.asarray(getattr(sofa, "Data_IR", np.empty(0)), dtype=float)
    if impulse.ndim != 3 or impulse.shape[1] != 2:
        raise ValueError(
            "Die Datei enthält keine Kopf-Messung (HRTF): Es braucht Impulsantworten für zwei Ohren"
        )
    ort = np.atleast_2d(np.asarray(sofa.SourcePosition, dtype=float))
    if len(ort) != len(impulse):
        raise ValueError("Die Datei braucht eine Richtung je Messung")
    if "spher" in str(sofa.SourcePosition_Type).lower():
        a, e = np.radians(ort[:, 0]), np.radians(ort[:, 1])
        ort = np.stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], axis=1)
    laenge = np.linalg.norm(ort, axis=1)
    if np.any(laenge == 0) or not np.all(np.isfinite(impulse)):
        raise ValueError("Die Datei enthält ungültige Richtungen oder Messwerte")
    rate = float(np.ravel(sofa.Data_SamplingRate)[0])
    if not 8000 <= rate <= 400_000:
        raise ValueError(f"Abtastrate {rate:g} Hz in der Datei ist nicht brauchbar")
    rate = round(rate)
    verzug = np.broadcast_to(np.atleast_2d(getattr(sofa, "Data_Delay", 0.0)), impulse.shape[:2])
    if np.any(verzug):  # in Abtastwerten, je Messung verschieden
        n = impulse.shape[2] + int(np.ceil(verzug.max())) + 1
        f = np.fft.rfftfreq(n)
        phase = np.exp(-2j * np.pi * f * verzug[:, :, None])
        impulse = irfft(rfft(impulse, n, axis=2) * phase, n, axis=2)
    ohren = np.asarray(getattr(sofa, "ReceiverPosition", np.empty(0)), dtype=float)
    kartesisch = "cart" in str(getattr(sofa, "ReceiverPosition_Type", "")).lower()
    if kartesisch and ohren.ndim >= 2 and ohren.shape[0] == 2 and ohren.shape[1] == 3:
        y = ohren.reshape(2, 3, -1)[:, 1, 0]
        if y[0] < y[1]:  # y zeigt nach links
            impulse = impulse[:, ::-1]
    # Messungen haben beliebigen Pegel. Im Bass stoert der Kopf nicht: dort im Mittel 1
    n = max(2048, impulse.shape[2])
    f = np.fft.rfftfreq(n, 1 / rate)
    tief = (f >= 200) & (f <= 500)
    pegel = np.sqrt(np.mean(np.abs(rfft(impulse, n, axis=2)[:, :, tief]) ** 2))
    if not pegel > 0:
        raise ValueError("Die Messungen in der Datei sind leer")
    betrag = np.abs(impulse)
    beginn = np.argmax(betrag >= 0.2 * betrag.max(axis=2, keepdims=True), axis=2)
    name = str(getattr(sofa, "GLOBAL_Title", "") or Path(pfad).stem)
    return Messkopf(name, ort / laenge[:, None], impulse / pegel, rate, float(beginn.mean()) / rate)


def kopfachsen(blick_m: Sequence[float]) -> np.ndarray:
    """Zeilen vorne, links, oben eines aufrechten Kopfs, der in Richtung blick_m schaut."""
    x, y = float(blick_m[0]), float(blick_m[1])
    if np.hypot(x, y) < 1e-6:
        x, y = 1.0, 0.0  # senkrecht nach oben oder unten hat keine Richtung im Grundriss
    x, y = np.array([x, y]) / np.hypot(x, y)
    return np.array([[x, y, 0], [-y, x, 0], [0, 0, 1]])


def _rundum(anzahl: int) -> np.ndarray:
    """Gleichmaessig verteilte Richtungen (Fibonacci-Spirale)."""
    z = 1 - (2 * np.arange(anzahl) + 1) / anzahl
    a = np.pi * (1 + np.sqrt(5)) * np.arange(anzahl)
    r = np.sqrt(1 - z**2)
    return np.stack([r * np.cos(a), r * np.sin(a), z], axis=1)


def ohrantworten(
    antwort: Impulsantwort,
    nummer: int,
    quellen: Sequence[Quelle],
    punkt_m,
    raum: Raum,
    spiegelordnung: int,
    blick_m: Sequence[float],
    kopf: Kopf | None = None,
    luft: Luft | None = None,
    seed: int = 0,
) -> np.ndarray:
    """Impulsantworten fuer linkes und rechtes Ohr (2, T) in Pa, gleiche Abtastrate.

    quellen, raum, spiegelordnung, luft: wie bei der Rechnung von antwort.
    blick_m: Richtung, in die der Kopf schaut; er bleibt aufrecht.
    """
    kopf = kopf or Kugelkopf()
    ohren, rest = _zerlege(
        antwort, nummer, quellen, punkt_m, raum, spiegelordnung, blick_m, kopf, luft
    )
    return ohren + _rundumschall(rest, antwort.abtastrate_hz, antwort.f_max_wellen_hz, kopf, seed)


def _zerlege(
    antwort, nummer, quellen, punkt_m, raum, spiegelordnung, blick_m, kopf, luft
) -> tuple[np.ndarray, np.ndarray]:
    """Schall aus bekannten Richtungen an beiden Ohren (2, T) und der Rest ohne Richtung (T,)."""
    luft = luft or Luft()
    rate, h = antwort.abtastrate_hz, antwort.druck_pa[nummer].astype(float)
    f_max = antwort.f_max_wellen_hz
    punkte, achsen = np.atleast_2d(np.asarray(punkt_m, dtype=float)), kopfachsen(blick_m)

    einzeln = []
    for quelle in quellen:
        for sq, amplitude, zeit in _anteile(
            quelle, punkte, raum, spiegelordnung, exakte_mittenfrequenzen(), luft
        ):
            if sq.sichtbar[0]:
                vektor = np.atleast_2d(sq.position_m)[0] - punkte[0]
                richtung = achsen @ (vektor / np.linalg.norm(vektor))
                einzeln.append((quelle, richtung, amplitude[0], zeit[0]))

    # Fruehe Anteile in einer kurzen FFT, der Rest in voller Laenge
    dauer = max((zeit for *_, zeit in einzeln), default=0.0) + AUSLAUF_S
    kurz = next_fast_len(int(dauer * rate) + 1, real=True)
    f = np.fft.rfftfreq(kurz, 1 / rate)
    hoerbar = np.maximum(f, 1.0)  # 0 Hz hat keine Terz und faellt durch den Hochpass weg
    grund = hochpass(f) * _blende(f, f_max / UEBERGANG, f_max)
    gaenge = {q.filter: frequenzgang(q.filter, f) for q, *_ in einzeln}
    mono, ohren = np.zeros(len(f), dtype=complex), np.zeros((2, len(f)), dtype=complex)
    for quelle, richtung, amplitude, zeit in einzeln:
        verlauf = terzwerte_bei(amplitude.real, hoerbar).astype(complex)
        if np.any(amplitude.imag):
            verlauf += 1j * terzwerte_bei(amplitude.imag, hoerbar)
        verlauf *= grund * gaenge[quelle.filter] * np.exp(-2j * np.pi * f * zeit)
        mono += verlauf
        ohren += verlauf * kopf.ohrgang(richtung, kurz, rate)

    n = min(kurz, len(h))
    rest = h.copy()
    rest[:n] -= irfft(mono, kurz)[:n]
    gerichtet = np.zeros((2, len(h)))
    gerichtet[:, :n] = irfft(ohren, kurz, axis=1)[:, :n]
    return gerichtet, rest


def _rundumschall(rest: np.ndarray, rate: int, f_max: float, kopf: Kopf, seed: int) -> np.ndarray:
    """Rest ohne bekannte Richtung: unten gleich an beiden Ohren, oben von allen Seiten."""
    streu = int(STREUDAUER_S * rate)
    laenge = next_fast_len(len(rest) + 2 * streu, real=True)
    f = np.fft.rfftfreq(laenge, 1 / rate)
    spektrum = rfft(rest, laenge)
    anteil = _blende(f, f_max / UEBERGANG, f_max)  # Energie, die von allen Seiten kommt
    rng, summe = np.random.default_rng([seed, 2]), np.zeros((2, len(f)), dtype=complex)
    for richtung in _rundum(RICHTUNGEN):
        phase = np.exp(2j * np.pi * rng.random(streu // 2 + 1))
        phase[0] = phase[-1] = 1
        folge = irfft(phase, streu)  # Betrag 1 an jeder Stuetze, Dauer STREUDAUER_S
        summe += rfft(folge, laenge) * kopf.ohrgang(richtung, laenge, rate)
    summe *= np.sqrt(anteil / RICHTUNGEN)
    ohren = spektrum * (np.sqrt(1 - anteil) + summe)
    return irfft(ohren, laenge, axis=1)[:, : len(rest)]


# Klaenge


def klatschen(rate_hz: int = 48_000) -> np.ndarray:
    """Zweimal kurz klatschen, dazwischen Zeit fuer den Nachhall."""
    rng = np.random.default_rng(1)
    n = int(0.03 * rate_hz)
    t = np.arange(n) / rate_hz
    stoss = rng.standard_normal(n) * np.exp(-t / 0.004) * np.minimum(t / 0.0003, 1)
    spektrum, f = rfft(stoss, 4 * n), np.fft.rfftfreq(4 * n, 1 / rate_hz)
    stoss = irfft(spektrum / (1 + (f / 5000) ** 4) * _blende(f, 200, 1000), 4 * n)
    klang = np.zeros(int(2.2 * rate_hz))
    for beginn in (0, 2 * rate_hz):
        klang[beginn : beginn + len(stoss)] += stoss[: len(klang) - beginn]
    return klang / np.abs(klang).max()


def gezupft(rate_hz: int = 48_000) -> np.ndarray:
    """Kurze Tonfolge auf einer berechneten Saite (Karplus und Strong), rund 5 s."""
    toene = [196.0, 246.94, 293.66, 392.0, 329.63, 293.66, 246.94, 196.0]
    klang = np.zeros(int(5 * rate_hz))
    rng = np.random.default_rng(2)
    for i, ton in enumerate(toene):
        periode = round(rate_hz / ton)
        saite, dauer = rng.uniform(-1, 1, periode), int(1.4 * rate_hz)
        stuecke = [saite]
        while sum(map(len, stuecke)) < dauer:
            saite = 0.996 * 0.5 * (saite + np.roll(saite, 1))
            stuecke.append(saite)
        n = np.concatenate(stuecke)[:dauer] * np.linspace(1, 0, dauer)
        beginn = int(0.42 * i * rate_hz)
        klang[beginn : beginn + dauer] += n[: len(klang) - beginn]
    return klang / np.abs(klang).max()


def lies_klang(pfad: str | Path, rate_hz: int = 48_000) -> np.ndarray:
    """Aufnahme aus einer WAV-Datei als Mono, auf Spitze 1, mit der gewuenschten Abtastrate."""
    try:
        rate, daten = wavfile.read(pfad)
    except ValueError as fehler:
        raise ValueError("Die Datei ist keine lesbare WAV-Datei") from fehler
    if not len(daten):
        raise ValueError("Die Aufnahme ist leer")
    if len(daten) / rate > KLANG_MAX_S:
        raise ValueError(f"Die Aufnahme ist länger als {KLANG_MAX_S / 60:g} Minuten")
    mitte = 128 if daten.dtype == np.uint8 else 0
    klang = daten.astype(float) - mitte
    if klang.ndim > 1:
        klang = klang.mean(axis=1)
    teiler = np.gcd(rate, rate_hz)
    klang = resample_poly(klang, rate_hz // teiler, rate // teiler)
    spitze = np.abs(klang).max()
    if not (np.isfinite(spitze) and spitze > 0):
        raise ValueError("Die Aufnahme enthält nur Stille oder ungültige Werte")
    return klang / spitze


def falte(klang: np.ndarray, antworten: np.ndarray) -> np.ndarray:
    """Klang (N,) mit jeder Impulsantwort (K, T), Ergebnis (K, N + T - 1)."""
    return oaconvolve(antworten, klang[None], axes=1)


def speichere_stereo(pfad: str | Path, ohren: np.ndarray, rate_hz: int):
    """WAV mit 16 Bit, das jedes Abspielprogramm versteht; Werte ueber 1 sind nicht erlaubt."""
    if np.abs(ohren).max() > 1:
        raise ValueError("Werte über 1 würden verzerren")
    wavfile.write(pfad, rate_hz, np.round(ohren.T * 32767).astype(np.int16))
