# SPDX-License-Identifier: GPL-3.0-or-later
"""IACC nach ISO 3382-1, Anhang B: wie aehnlich sich der Schall an beiden Ohren ist.

Hoechster Betrag der Kreuzkorrelation beider Ohren bei Verschiebungen bis 1 ms, bezogen auf die
Energie: 1 heisst gleich, 0 heisst unabhaengig. Zerlegt wird wie beim Anhoeren, siehe `ohren`:
Direktschall und Spiegelquellen kommen aus ihrer Richtung, der Rest von allen Seiten. Fuer ihn gilt
der Erwartungswert ueber alle Richtungen statt eines Wuerfelwurfs. Mit dem Kugelkopf fehlen die
Ohrmuscheln.
"""

from collections.abc import Sequence

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import butter, sosfilt

from akufora.direktschall import Quelle
from akufora.geometrie import Raum
from akufora.impulsantwort import UEBERGANG, Impulsantwort, _blende
from akufora.luft import Luft
from akufora.ohren import Kopf, Kugelkopf, _rundum, _zerlege

OKTAVEN_HZ = (125, 250, 500, 1000, 2000, 4000)
MITTEL = slice(2, 5)  # 500 Hz bis 2 kHz, in der Fachliteratur IACC_E3 und IACC_L3
GRENZE_S = 0.08  # frueh bis hier, spaet danach
ENDE_S = 1.0
VERSCHIEBUNG_S = 1e-3
BEGINN = 0.1  # Ankunft: erster Wert 20 dB unter der Spitze
RICHTUNGEN = 96


def iacc(
    antwort: Impulsantwort,
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    spiegelordnung: int,
    blicke_m,
    kopf: Kopf | None = None,
    luft: Luft | None = None,
) -> np.ndarray:
    """IACC je Platz, frueh (0 bis 80 ms) und spaet (80 ms bis 1 s) und Oktave, Form (P, 2, 6).

    quellen, raum, spiegelordnung, luft: wie bei der Rechnung von antwort.
    blicke_m: je Platz die Richtung, in die der Kopf schaut. nan, wo es keinen Schall gibt.
    """
    kopf, rate, f_max = kopf or Kugelkopf(), antwort.abtastrate_hz, antwort.f_max_wellen_hz
    raumklang = _Raumklang(kopf, rate)
    werte = []
    for nr, (punkt, blick) in enumerate(zip(punkte_m, blicke_m, strict=True)):
        gerichtet, rest = _zerlege(
            antwort, nr, quellen, punkt, raum, spiegelordnung, blick, kopf, luft
        )
        # Im Bass ist der Rest an beiden Ohren gleich, wie beim Anhoeren
        laenge = next_fast_len(len(rest) + int(0.1 * rate), real=True)
        anteil = _blende(np.fft.rfftfreq(laenge, 1 / rate), f_max / UEBERGANG, f_max)
        spektrum = rfft(rest, laenge)
        gleich, diffus = (
            irfft(spektrum * np.sqrt(a), laenge)[: len(rest)] for a in (1 - anteil, anteil)
        )
        werte.append(iacc_aus_anteilen(gerichtet + gleich, diffus, raumklang))
    return np.array(werte)


class _Raumklang:
    """Mittel ueber alle Richtungen von |L|^2, |R|^2 und konj(L) * R eines Kopfs."""

    def __init__(self, kopf: Kopf, rate_hz: int):
        self.kopf, self.rate_hz, self._fertig = kopf, rate_hz, {}

    def spektren(self, laenge: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        if laenge not in self._fertig:
            summe = np.zeros((3, laenge // 2 + 1), dtype=complex)
            for richtung in _rundum(RICHTUNGEN):
                links, rechts = self.kopf.ohrgang(richtung, laenge, self.rate_hz)
                summe += np.abs(links) ** 2, np.abs(rechts) ** 2, np.conj(links) * rechts
            self._fertig[laenge] = summe / RICHTUNGEN
        return self._fertig[laenge]


def iacc_aus_anteilen(ohren: np.ndarray, diffus: np.ndarray, raumklang: _Raumklang) -> np.ndarray:
    """IACC frueh und spaet je Oktave (2, 6).

    ohren: Signale beider Ohren (2, T); diffus: Schall von allen Seiten am Ort des Kopfs (T,).
    """
    rate = raumklang.rate_hz
    betrag = np.maximum(np.abs(ohren).max(axis=0), np.abs(diffus))
    werte = np.full((2, len(OKTAVEN_HZ)), np.nan)
    if not betrag.any():
        return werte
    beginn = int(np.argmax(betrag >= BEGINN * betrag.max()))
    grenze, ende = beginn + round(GRENZE_S * rate), beginn + round(ENDE_S * rate)
    alle = np.vstack([ohren, diffus])
    for j, mitte in enumerate(OKTAVEN_HZ):
        kanten = mitte / np.sqrt(2), min(mitte * np.sqrt(2), 0.45 * rate)
        gefiltert = sosfilt(butter(3, kanten, "bandpass", fs=rate, output="sos"), alle)
        for i, teil in enumerate((slice(beginn, grenze), slice(grenze, ende))):
            werte[i, j] = _hoechste_korrelation(gefiltert[:, teil], raumklang)
    return werte


def _hoechste_korrelation(signale: np.ndarray, raumklang: _Raumklang) -> float:
    if not signale.any():
        return np.nan
    grenze = round(VERSCHIEBUNG_S * raumklang.rate_hz)
    laenge = next_fast_len(signale.shape[1] + 4 * grenze, real=True)
    links, rechts, diffus = rfft(signale, laenge, axis=1)
    rundum = np.abs(diffus) ** 2 * raumklang.spektren(laenge)
    eigene = np.array([np.abs(links) ** 2, np.abs(rechts) ** 2, np.conj(links) * rechts]) + rundum
    l2, r2, kreuz = irfft(eigene, laenge, axis=1)
    nahe = np.concatenate([kreuz[: grenze + 1], kreuz[-grenze:]])
    return float(np.abs(nahe).max() / np.sqrt(l2[0] * r2[0]))
