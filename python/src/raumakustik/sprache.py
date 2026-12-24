# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprachuebertragungsindex STI nach IEC 60268-16:2020 (Ausgabe 5), indirekte Methode.

Die Modulationsuebertragung folgt nach Schroeder aus der Energie-Zeit-Kurve, dazu kommen
Stoergeraeusch, Verdeckung durch das jeweils tiefere Oktavband und die Hoerschwelle. Es gilt
das maennliche Sprachspektrum; das weibliche ist seit Ausgabe 5 entfallen.
"""

from dataclasses import replace

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN, oktavenergie
from raumakustik.direktschall import P_BEZUG_PA
from raumakustik.kennwerte import kennwerte
from raumakustik.raytracing import EnergieZeitKurve

#: Oktavbaender des STI in Hz.
OKTAVEN_HZ = (125, 250, 500, 1000, 2000, 4000, 8000)
MODULATIONSFREQUENZEN_HZ = np.array([0.63, 0.8, 1, 1.25, 1.6, 2, 2.5, 3.15, 4, 5, 6.3, 8, 10, 12.5])
# Tabellen A.1, A.3 und A.4 der Norm
ALPHA = np.array([0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173])
BETA = np.array([0.085, 0.078, 0.065, 0.011, 0.047, 0.095])
HOERSCHWELLE_DB = np.array([46, 27, 12, 6.5, 7.5, 8, 12])
SPRACHSPEKTRUM_DB = np.array([-2.5, 0.5, 0, -6, -12, -18, -24])  # relativ zum A-Pegel

ERSTE_TERZ = TERZ_MITTENFREQUENZEN.index(100)  # untere Terz der 125-Hz-Oktave
STUMM_DB = -100.0  # Pegel der Terzen ohne Sprachanteil


def sprachpegel_terz_db(pegel_dba: float = 60.0) -> np.ndarray:
    """Terzpegel (28 Werte) fuer Sprache mit gegebenem A-Pegel, z. B. als `pegel_1m_db`.

    Das Normspektrum gilt je Oktave und wird gleichmaessig auf deren drei Terzen verteilt.
    Normale Sprechweise hat 60 dB(A) in 1 m, angehobene 66 dB(A).
    """
    pegel = np.full(len(TERZ_MITTENFREQUENZEN), STUMM_DB)
    pegel[ERSTE_TERZ:] = np.repeat(pegel_dba + SPRACHSPEKTRUM_DB - 10 * np.log10(3), 3)
    return pegel


def modulationsuebertragung(kurve: EnergieZeitKurve) -> np.ndarray:
    """Modulationsuebertragung ohne Stoergeraeusch, Form (P, 7, 14); nan ohne Schall."""
    oktaven = _oktavenergie(kurve)
    zeit = (np.arange(oktaven.shape[1]) + 0.5) * kurve.aufloesung_s
    dreher = np.exp(-2j * np.pi * np.outer(zeit, MODULATIONSFREQUENZEN_HZ))
    spektrum = np.abs(np.moveaxis(oktaven, 1, 2) @ dreher)
    gesamt = oktaven.sum(axis=1)[..., None]
    return np.divide(spektrum, gesamt, out=np.full_like(spektrum, np.nan), where=gesamt > 0)


def sti(
    kurve: EnergieZeitKurve, stoerpegel_db=None, gehoer: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """STI je Punkt, Form (P,), und Modulationsuebertragungsindex je Oktave, Form (P, 7).

    Der Sprachpegel stammt aus der Kurve. Die Quellen brauchen deshalb ein Sprachspektrum,
    siehe `sprachpegel_terz_db`.
    stoerpegel_db: Stoergeraeusch in dB je Oktave (7 Werte ab 125 Hz), auch je Punkt (P, 7).
    gehoer: Verdeckung und Hoerschwelle beruecksichtigen.
    """
    with np.errstate(divide="ignore"):
        sprache = 10 * np.log10(_oktavenergie(kurve).sum(axis=1) / P_BEZUG_PA**2)
    stoer = np.full(7, -np.inf) if stoerpegel_db is None else np.asarray(stoerpegel_db, float)
    if stoer.shape not in ((7,), sprache.shape):
        raise ValueError("Stoerpegel braucht 7 Oktavwerte, optional je Punkt")
    return sti_aus_modulation(modulationsuebertragung(kurve), sprache, stoer, gehoer)


def einzahlwerte(kurve: EnergieZeitKurve) -> dict[str, np.ndarray]:
    """T30, EDT (s), C80 (dB), D50 und STI je Platz als eine Zahl, Form (P,).

    Die ersten vier sind Mittel der Oktaven 500 Hz und 1 kHz (ISO 3382-1). Der STI gilt ohne
    Stoergeraeusch und ohne Hoerschwelle, also unabhaengig vom Pegel. nan, wenn dafuer noetige
    Terzen fehlen.
    """
    m = mittelwerte(kurve)
    werte = {"T30": m["t30_s"], "EDT": m["edt_s"], "C80": m["c80_db"], "D50": m["d50"]}
    return {**werte, "STI": sti_ohne_stoerung(kurve)}


def mittelwerte(kurve: EnergieZeitKurve) -> dict[str, np.ndarray]:
    """Alle `Kennwerte` als Mittel der Oktaven 500 Hz und 1 kHz, je Feld (P,)."""
    k = kennwerte(replace(kurve, energie_pa2=oktavenergie(kurve.energie_pa2)[..., 4:6]))
    mitten = (kurve.energie_pa2.sum(axis=1) > 0)[:, 13:19].all(axis=1)  # 400 Hz bis 1,25 kHz
    return {n: np.where(mitten, w.mean(axis=1), np.nan) for n, w in vars(k).items()}


def sti_ohne_stoerung(kurve: EnergieZeitKurve) -> np.ndarray:
    """STI ohne Stoergeraeusch und Hoerschwelle (P,); nan, wenn Terzen ab 100 Hz fehlen."""
    da = (kurve.energie_pa2.sum(axis=1) > 0)[:, ERSTE_TERZ:].all(axis=1)
    return np.where(da, sti(kurve, gehoer=False)[0], np.nan)


def sti_aus_modulation(
    modulation: np.ndarray, sprachpegel_db, stoerpegel_db, gehoer: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """STI und MTI aus Modulationsuebertragung (..., 7, 14) und Oktavpegeln (..., 7) in dB.

    Der Sprachpegel gilt ohne Stoergeraeusch.
    """
    i_sprache = 10 ** (np.asarray(sprachpegel_db, dtype=float) / 10)
    i_gesamt = i_sprache + 10 ** (np.asarray(stoerpegel_db, dtype=float) / 10)
    nenner = i_gesamt
    if gehoer:
        # Verdeckung durch das naechsttiefere Band; im 125-Hz-Band entfaellt sie
        with np.errstate(divide="ignore"):
            tiefer_db = 10 * np.log10(i_gesamt[..., :-1])
        verdeckung = np.zeros_like(i_gesamt)
        verdeckung[..., 1:] = i_gesamt[..., :-1] * 10 ** (_verdeckungsmass_db(tiefer_db) / 10)
        nenner = i_gesamt + verdeckung + 10 ** (HOERSCHWELLE_DB / 10)
    # Stoerung S/(S+N) und Gehoer (S+N)/(S+N+Verdeckung+Schwelle) zusammengefasst
    faktor = np.divide(i_sprache, nenner, out=np.zeros_like(nenner), where=nenner > 0)

    m = np.minimum(modulation * faktor[..., None], 1)
    with np.errstate(divide="ignore"):
        abstand_db = np.clip(10 * np.log10(m) - 10 * np.log10(1 - m), -15, 15)
    mti = np.mean((abstand_db + 15) / 30, axis=-1)
    index = mti @ ALPHA - np.sqrt(mti[..., :-1] * mti[..., 1:]) @ BETA
    return np.clip(index, 0, 1), mti


def _verdeckungsmass_db(pegel_db: np.ndarray) -> np.ndarray:
    """Pegelabhaengiges Verdeckungsmass in dB (Tabelle A.2)."""
    return np.select(
        [pegel_db < 63, pegel_db < 67, pegel_db < 100],
        [0.5 * pegel_db - 65, 1.8 * pegel_db - 146.9, 0.5 * pegel_db - 59.8],
        default=-10.0,
    )


def _oktavenergie(kurve: EnergieZeitKurve) -> np.ndarray:
    """Energie der 7 Oktaven als Summe ihrer Terzen, Form (P, T, 7)."""
    punkte, schritte, _ = kurve.energie_pa2.shape
    return kurve.energie_pa2[:, :, ERSTE_TERZ:].reshape(punkte, schritte, 7, 3).sum(axis=3)
