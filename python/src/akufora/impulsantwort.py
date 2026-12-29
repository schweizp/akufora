# SPDX-License-Identifier: GPL-3.0-or-later
"""Breitband-Impulsantwort aus FDTD (Bass) und geometrischer Akustik (Pflichtenheft F09).

Drei Anteile, im Frequenzbereich addiert:
- FDTD bis f_max_hz, mit exakter Phase.
- Direktschall und Spiegelquellen darueber, mit exakter Phase. Beide Verfahren beschreiben
  dieselben Wellen, deshalb ergaenzen sich ihre Gewichte in der Amplitude zu 1.
- Nachhall aus dem Ray Tracing als Rauschen mit der berechneten Energie je Terz und Zeitschritt.
  Seine Phase ist zufaellig, deshalb ergaenzen sich die Gewichte in der Energie zu 1.

Der Uebergang laeuft ueber eine Terz und endet bei f_max_hz. Bezug: Die Fouriertransformierte der
Impulsantwort ist der Schalldruck (Effektivwert, Pa) wie in `schalldruck`, je Frequenz. Ein
kausaler Hochpass (`hochpass`) entfernt den Gleichanteil, den die FDTD unter 20 Hz liefert.

Grenze: Die FDTD bildet Richtcharakteristiken bis zum Quadrupol ab, siehe `schalldruck_wellen`.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.io import wavfile

from akufora.baender import bandgrenzen, exakte_mittenfrequenzen, terzwerte_bei
from akufora.direktschall import P_BEZUG_PA, Quelle, _pruefe
from akufora.fdtd import schalldruck_wellen
from akufora.filter import frequenzgang
from akufora.geometrie import Raum
from akufora.luft import Luft
from akufora.messung import kurve_aus_impulsantworten
from akufora.raytracing import EnergieZeitKurve, _dauer, energie_zeit_kurve
from akufora.spiegelquellen import _anteile

HOCHPASS_HZ = 10.0  # Butterworth 2. Ordnung: -0,3 dB bei 20 Hz, unter -0,1 dB ab 26 Hz
UEBERGANG = 10.0 ** (0.1)  # Breite des Uebergangs zur Geometrie: eine Terz
DYNAMIK_DB = 90.0  # leisere Zeitschritte der Energie-Zeit-Kurve gelten als leer
AUSLAUF_S = 0.2  # Reserve hinter dem Ende gegen Ueberlappung in der FFT


@dataclass(frozen=True, eq=False)
class Impulsantwort:
    """Abtastwerte (P, T) in Pa, Zeit 0 ist der Zeitpunkt des Signals; rfft ergibt Pa."""

    druck_pa: np.ndarray
    abtastrate_hz: int
    f_max_wellen_hz: float

    def terzpegel_db(self) -> np.ndarray:
        """Wie `EnergieZeitKurve.terzpegel_db`; -inf fuer Terzen ueber der halben Abtastrate."""
        with np.errstate(divide="ignore"):
            energie = self._bandmittel(*bandgrenzen(exakte_mittenfrequenzen()))
            return 10 * np.log10(energie / P_BEZUG_PA**2)

    def pegel_db(self, breite_oktaven: float = 1 / 12) -> tuple[np.ndarray, np.ndarray]:
        """Frequenzgang: Frequenzen in Hz (F,) und Pegel in dB re 20 uPa (P, F), 20 Hz bis 10 kHz.

        Energetisch gemittelt ueber breite_oktaven, vier Werte je Breite. Je schmaler, desto
        deutlicher erscheinen Kammfilter und Raummoden.
        """
        if breite_oktaven <= 0:
            raise ValueError("breite_oktaven muss größer 0 sein")
        rand = 2 ** (breite_oktaven / 2)
        bis = min(10_000.0, self.abtastrate_hz / 2 / rand)
        f = np.geomspace(20, bis, int(np.ceil(np.log2(bis / 20) * 4 / breite_oktaven)) + 1)
        with np.errstate(divide="ignore"):
            energie = self._bandmittel(f / rand, f * rand)
            return f, 10 * np.log10(energie / P_BEZUG_PA**2)

    def energie_zeit_kurve(
        self, aufloesung_s: float = 1e-3, terzpegel_db: np.ndarray | None = None
    ) -> EnergieZeitKurve:
        """Energie je Terz und Zeitschritt, etwa fuer `kennwerte`; Summe wie `terzpegel_db`.

        terzpegel_db: deren Werte, wenn sie schon vorliegen.
        """
        if terzpegel_db is None:
            terzpegel_db = self.terzpegel_db()
        kurve = kurve_aus_impulsantworten(
            self.druck_pa, self.abtastrate_hz, aufloesung_s, rauschen=False
        )
        energie = kurve.energie_pa2
        # Numerischer Restschall klingt nicht ab und machte die Nachhallzeit unauswertbar
        energie[energie < energie.max(axis=1, keepdims=True) * 10 ** (-DYNAMIK_DB / 10)] = 0
        gesamt = energie.sum(axis=1)
        soll = P_BEZUG_PA**2 * 10 ** (terzpegel_db / 10)
        faktor = np.divide(soll, gesamt, out=np.zeros_like(soll), where=gesamt > 0)
        return replace(kurve, energie_pa2=energie * faktor[:, None])

    def _bandmittel(self, unten_hz: np.ndarray, oben_hz: np.ndarray) -> np.ndarray:
        """Mittel von |p(f)|^2 in Pa^2 je Band, (P, Baender); 0 ueber der halben Abtastrate."""
        # Mit Nullen auf mindestens 4 s verlaengert: auch schmale Baender im Bass sind aufgeloest
        laenge = next_fast_len(max(self.druck_pa.shape[1], 4 * self.abtastrate_hz), real=True)
        abstand = self.abtastrate_hz / laenge
        raender = (np.arange(laenge // 2 + 2) - 0.5) * abstand
        ergebnis = np.empty((len(self.druck_pa), len(unten_hz)))
        for zeile, h in zip(ergebnis, self.druck_pa, strict=True):  # spart Speicher
            summe = np.cumsum(np.abs(rfft(h.astype(float), laenge)) ** 2) * abstand
            summe = np.append(0, summe)
            zeile[:] = np.interp(oben_hz, raender, summe) - np.interp(unten_hz, raender, summe)
        ergebnis /= oben_hz - unten_hz
        ergebnis[:, oben_hz > self.abtastrate_hz / 2 * (1 + 1e-9)] = 0
        return ergebnis

    def speichere_wav(self, pfad: str | Path, punkt: int = 0) -> float:
        """Schreibt einen Punkt als WAV (32 Bit Gleitkomma), auf Spitze 1 normiert.

        Rueckgabe: Druck in Pa, der dem Wert 1 entspricht.
        """
        h = self.druck_pa[punkt]
        spitze = float(np.abs(h).max())
        if spitze == 0:
            raise ValueError("Impulsantwort ist leer")
        wavfile.write(pfad, self.abtastrate_hz, (h / spitze).astype(np.float32))
        return spitze


def _blende(frequenz_hz: np.ndarray, von_hz: float, bis_hz: float) -> np.ndarray:
    """Steigt von 0 auf 1 als sin^2 ueber log(f)."""
    f = np.maximum(frequenz_hz, 1e-9)
    lage = np.clip(np.log(f / von_hz) / np.log(bis_hz / von_hz), 0, 1)
    return np.sin(np.pi / 2 * lage) ** 2


def hochpass(frequenz_hz) -> np.ndarray:
    """Komplexer Frequenzgang des Hochpasses, der in jeder Impulsantwort enthalten ist."""
    s = 1j * np.asarray(frequenz_hz, dtype=float) / HOCHPASS_HZ
    return s**2 / (s**2 + np.sqrt(2) * s + 1)


def _nachhall(
    kurve: EnergieZeitKurve, baender: Sequence[int], laenge: int, abtastrate_hz: int, rng
) -> np.ndarray:
    """Spektrum (P, F) von Rauschen, dessen Energie je Terz und Zeitschritt der Kurve folgt."""
    f = np.fft.rfftfreq(laenge, 1 / abtastrate_hz)
    punkte, schritte, _ = kurve.energie_pa2.shape
    schritt = (np.arange(laenge) / abtastrate_hz / kurve.aufloesung_s).astype(int)
    schritt = np.minimum(schritt, schritte)  # hinter dem Ende: Energie 0
    je_schritt = np.maximum(np.bincount(schritt, minlength=schritte + 1), 1)
    # Bandflanken eine halbe Terz breit (steilere schwingen laenger); die Summe der Quadrate
    # benachbarter Baender ist 1
    breite = 10 ** (1 / 40)
    unten, oben = bandgrenzen(exakte_mittenfrequenzen()[list(baender)])
    spektrum = np.zeros((punkte, len(f)), dtype=complex)
    # Zwei unabhaengige Folgen, damit sich Nachbarbaender in den Flanken energetisch addieren
    folgen = rng.choice([-1.0, 1.0], size=(2, punkte, laenge))
    for i, b in enumerate(baender):
        gewicht = np.ones(len(f))
        if i > 0:
            gewicht *= np.sqrt(_blende(f, unten[i] / breite, unten[i] * breite))
        if i < len(baender) - 1:
            gewicht *= np.sqrt(1 - _blende(f, oben[i] / breite, oben[i] * breite))
        energie = np.pad(kurve.energie_pa2[:, :, b], ((0, 0), (0, 1)))
        huelle = np.sqrt(energie / je_schritt)[:, schritt]
        belegt = gewicht > 0
        spektrum[:, belegt] += rfft(huelle * folgen[i % 2], axis=1)[:, belegt] * gewicht[belegt]
    return spektrum


def _spiegelschall(quellen, punkte, raum, ordnung, frequenz_hz, luft) -> np.ndarray:
    """Wie `schalldruck_mit_reflexionen`, sparsam fuer viele Frequenzen."""
    mitten = exakte_mittenfrequenzen()
    summe = np.zeros((len(punkte), len(frequenz_hz)), dtype=complex)
    for quelle in quellen:
        gang = frequenzgang(quelle.filter, frequenz_hz)
        for sq, amplitude, zeit in _anteile(quelle, punkte, raum, ordnung, mitten, luft):
            for p in np.flatnonzero(sq.sichtbar):
                verlauf = terzwerte_bei(amplitude[p].real, frequenz_hz).astype(complex)
                if np.any(amplitude[p].imag):
                    verlauf += 1j * terzwerte_bei(amplitude[p].imag, frequenz_hz)
                summe[p] += gang * verlauf * np.exp(-2j * np.pi * frequenz_hz * zeit[p])
    return summe


def breitband_impulsantwort(
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    dauer_s: float | None = None,
    f_max_hz: float = 250.0,
    abtastrate_hz: int = 48_000,
    strahlen: int = 20_000,
    spiegelordnung: int = 2,
    radius_m: float = 1.0,
    punkte_je_wellenlaenge: float = 10.0,
    luft: Luft | None = None,
    kerne: int | None = None,
    seed: int = 0,
    verbuende: Sequence[Sequence[int]] | None = None,
) -> Impulsantwort:
    """Impulsantworten je Punkt von 20 Hz bis zur halben Abtastrate (ueber 10 kHz Randwerte).

    dauer_s: ohne Angabe das 1,5-Fache der laengsten Nachhallzeit nach Sabine (0,5 bis 12 s).
    f_max_hz: bis eine Terz darunter gilt nur die FDTD, darueber nur die Geometrie. Sinnvoll ist
        ein Wert ueber der Schroeder-Frequenz des Raums.
    strahlen, spiegelordnung, radius_m, verbuende: siehe `energie_zeit_kurve`.
    punkte_je_wellenlaenge, kerne: siehe `wellenantwort`.
    """
    punkte = _pruefe(quellen, punkte_m)
    if spiegelordnung < 0:
        raise ValueError("Der Direktschall braucht mindestens Spiegelordnung 0")
    if abtastrate_hz < 4 * f_max_hz or f_max_hz < 40:
        raise ValueError(
            "f_max_hz muss mindestens 40 Hz und unter einem Viertel der Abtastrate liegen"
        )
    luft = luft or Luft()
    mitten = exakte_mittenfrequenzen()
    if dauer_s is None:
        alpha = np.array(
            [np.broadcast_to(f.material.absorptionsgrad, len(mitten)) for f in raum.flaechen]
        )
        dauer_s = _dauer(raum, alpha, luft.daempfung_db_m(mitten))
        dauer_s += max(q.verzoegerung_s for q in quellen)

    f_unten = f_max_hz / UEBERGANG
    unten, oben = bandgrenzen(mitten)
    baender = np.flatnonzero((oben * 1.06 > f_unten) & (unten < abtastrate_hz / 2))
    kurve = energie_zeit_kurve(
        quellen, punkte, raum, strahlen, spiegelordnung, radius_m, dauer_s,
        luft=luft, seed=seed, baender=baender, mit_spiegelquellen=False,
        verbuende=verbuende, kerne=kerne,
    )  # fmt: skip

    abtastwerte = int(np.ceil(dauer_s * abtastrate_hz))
    laenge = next_fast_len(abtastwerte + int(AUSLAUF_S * abtastrate_hz), real=True)
    f = np.fft.rfftfreq(laenge, 1 / abtastrate_hz)
    geometrie = _blende(f, f_unten, f_max_hz)
    spektrum = np.zeros((len(punkte), len(f)), dtype=complex)

    hoch = geometrie > 0
    rng = np.random.default_rng([seed, 1])
    rauschen = _nachhall(kurve, baender.tolist(), laenge, abtastrate_hz, rng)
    spektrum += rauschen * np.sqrt(1 - (1 - geometrie) ** 2)
    spektrum[:, hoch] += geometrie[hoch] * _spiegelschall(
        quellen, punkte, raum, spiegelordnung, f[hoch], luft
    )
    tief = (geometrie < 1) & (f > 0)  # den Gleichanteil entfernt der Hochpass
    spektrum[:, tief] += (1 - geometrie[tief]) * schalldruck_wellen(
        quellen, punkte, f[tief], raum, dauer_s=dauer_s, f_max_hz=f_max_hz,
        punkte_je_wellenlaenge=punkte_je_wellenlaenge, luft=luft, kerne=kerne,
    )  # fmt: skip
    druck = irfft(spektrum * hochpass(f), laenge, axis=1)[:, :abtastwerte]
    return Impulsantwort(druck, abtastrate_hz, f_max_hz)
