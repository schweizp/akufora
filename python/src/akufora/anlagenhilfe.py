# SPDX-License-Identifier: GPL-3.0-or-later
"""Vorschlaege fuer Delays und Ausrichtung aus dem Direktschall (Pflichtenheft F19).

Gerechnet wird mit dem Pegel des Direktschalls von 1 bis 4 kHz, dem Bereich, der Verstaendlichkeit
und Ortung bestimmt, als Summe der Energien ohne Interferenz. Hinter Hindernissen zaehlt ein
Lautsprecher nicht. Die Vorschlaege ersetzen das Einmessen vor Ort nicht.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from akufora.baender import exakte_mittenfrequenzen
from akufora.direktschall import P_BEZUG_PA, Quelle, _anteil, kugel
from akufora.filter import bandenergie
from akufora.geometrie import Raum
from akufora.laufzeit import ankunftszeiten_s, erste_ankunft_s
from akufora.luft import Luft

BAENDER = slice(17, 24)  # Terzen von 1 bis 4 kHz
MITWIRKUNG_DB = -6.0  # so weit unter dem Bezug zaehlt ein Lautsprecher an einem Platz noch mit
PLAETZE_MAX = 600  # mehr aendern den Vorschlag nicht, kosten aber Zeit
#: So viel dB groesserer Unterschied zwischen den Plaetzen ist 1 dB mehr Pegel im Mittel wert
PEGEL_ZU_UNTERSCHIED = 0.3
RICHTUNGEN_GROB = 200  # erste Versuche je Lautsprecher, vor dem Verfeinern


@dataclass(frozen=True)
class Delayvorschlag:
    """Vorschlag fuer einen Lautsprecher oder ein Array.

    delay_s: ganze Verzoegerung, nicht die Aenderung; None, wenn es keinen Vorschlag gibt.
    plaetze: Zahl der Plaetze, an denen er mitwirkt.
    von_s, bis_s: Dort kommt er mit diesem Delay so viel spaeter an als der Bezug, negativ frueher.
    hinweis: was dabei zu beachten ist, sonst leer.
    """

    delay_s: float | None
    plaetze: int
    von_s: float = np.nan
    bis_s: float = np.nan
    hinweis: str = ""


@dataclass(frozen=True)
class Abdeckung:
    """Pegel des Direktschalls von 1 bis 4 kHz ueber alle Plaetze, in dB."""

    mittel_db: float
    streuung_db: float  # Standardabweichung
    spanne_db: float  # zwischen dem 5. und dem 95. Perzentil


@dataclass(frozen=True)
class Ausrichtvorschlag:
    """Neue Quellen mit geaendertem Azimut und Neigung, dazu die Wirkung."""

    quellen: dict[str, Quelle]
    vorher: Abdeckung
    nachher: Abdeckung


def _stichprobe(punkte_m) -> np.ndarray:
    punkte = np.atleast_2d(np.asarray(punkte_m, dtype=float))
    if punkte.ndim != 2 or punkte.shape[1] != 3 or not len(punkte):
        raise ValueError("Es braucht mindestens einen Platz")
    if len(punkte) > PLAETZE_MAX:
        punkte = punkte[np.linspace(0, len(punkte) - 1, PLAETZE_MAX).round().astype(int)]
    return punkte


def _energie(quelle: Quelle, punkte: np.ndarray, frei: np.ndarray, luft: Luft) -> np.ndarray:
    """Energie von 1 bis 4 kHz je Platz (P,), relativ zum Bezugsschalldruck."""
    amplitude, _ = _anteil(quelle, punkte, exakte_mittenfrequenzen()[BAENDER], luft)
    return frei * (np.abs(amplitude / P_BEZUG_PA) ** 2 @ bandenergie(quelle.filter)[BAENDER])


def _frei(quellen: Sequence[Quelle], punkte: np.ndarray, raum: Raum | None, luft: Luft):
    """Ob der Weg von jeder Quelle zu jedem Platz frei ist, (P, Q)."""
    ungerichtet = [replace(q, richtcharakteristik=kugel, filter=()) for q in quellen]
    return np.isfinite(ankunftszeiten_s(ungerichtet, punkte, raum, luft))


def schlage_delays_vor(
    bezug: Sequence[Quelle],
    andere: Mapping[str, Sequence[Quelle]],
    punkte_m,
    raum: Raum | None = None,
    luft: Luft | None = None,
    nach_s: float = 0.0,
    bisher_s: Mapping[str, float] | None = None,
) -> dict[str, Delayvorschlag]:
    """Delays, mit denen die anderen nach_s nach dem Bezug ankommen, im Mittel ihrer Plaetze.

    bezug: Quellen der Hauptanlage; je Platz zaehlt die erste Ankunft.
    andere: je Name die Quellen, die gemeinsam verzoegert werden, etwa die Elemente eines Arrays.
    bisher_s: je Name die Verzoegerung, die sich einstellen laesst, etwa die des Arrays; ohne Angabe
        die kleinste seiner Quellen.
    nach_s: Kommt die Stuetze einige ms spaeter, hoert man den Schall weiter von der Hauptanlage.

    Fuer jeden zaehlen nur Plaetze, an denen er hoechstens 6 dB leiser ist als der Bezug, und dort
    der Median. Die Laufzeit von Filtern und Weichen ist nicht enthalten.
    """
    if not bezug:
        raise ValueError("Es braucht mindestens einen Lautsprecher als Bezug")
    punkte, luft = _stichprobe(punkte_m), luft or Luft()

    def pegel_und_zeit(quellen):
        frei = _frei(quellen, punkte, raum, luft)
        energie = sum(_energie(q, punkte, frei[:, i], luft) for i, q in enumerate(quellen))
        with np.errstate(divide="ignore"):
            pegel = 10 * np.log10(energie)
        return pegel, erste_ankunft_s(ankunftszeiten_s(quellen, punkte, raum, luft))

    pegel_bezug, zeit_bezug = pegel_und_zeit(list(bezug))
    vorschlaege = {}
    for name, quellen in andere.items():
        pegel, zeit = pegel_und_zeit(list(quellen))
        mit = np.isfinite(zeit) & np.isfinite(zeit_bezug)
        mit &= pegel >= pegel_bezug + MITWIRKUNG_DB
        if not mit.any():
            allein = np.isfinite(zeit) & ~np.isfinite(zeit_bezug)
            grund = (
                "Versorgt nur Plätze, die der Bezug nicht direkt erreicht"
                if allein.any()
                else "An keinem Platz laut genug neben dem Bezug"
            )
            vorschlaege[name] = Delayvorschlag(None, 0, hinweis=grund)
            continue
        jetzt = (bisher_s or {}).get(name, min(q.verzoegerung_s for q in quellen))
        spaeter = (zeit - zeit_bezug)[mit]
        delay = round(jetzt + nach_s - float(np.median(spaeter)), 4)
        hinweis = ""
        if delay < 0:
            hinweis = (
                "Kommt schon ohne Delay zu spät: Dafür müsste der Bezug "
                f"{-1000 * delay:.1f} ms Delay bekommen".replace(".", ",")
            )
            delay = 0.0
        spaeter = spaeter + delay - jetzt
        vorschlaege[name] = Delayvorschlag(
            delay, int(mit.sum()), float(spaeter.min()), float(spaeter.max()), hinweis
        )
    return vorschlaege


def _abdeckung(energie: np.ndarray) -> Abdeckung:
    with np.errstate(divide="ignore"):
        pegel = 10 * np.log10(np.maximum(energie, 1e-3))  # -30 dB fuer unversorgte Plaetze
    unten, oben = np.percentile(pegel, (5, 95))
    return Abdeckung(float(pegel.mean()), float(pegel.std()), float(oben - unten))


def _guete(energie: np.ndarray) -> float:
    a = _abdeckung(energie)
    return a.streuung_db - PEGEL_ZU_UNTERSCHIED * a.mittel_db


def _winkel(azimut: int) -> int:
    return (azimut + 180) % 360 - 180


def _zielrichtungen(quelle: Quelle, punkte: np.ndarray) -> set[tuple[int, int]]:
    """Richtungen auf ganze Grad, die auf einen Platz zeigen oder hoechstens 2 Grad daneben."""
    weg = punkte - np.asarray(quelle.position_m)
    azimut = np.degrees(np.arctan2(weg[:, 1], weg[:, 0])).round().astype(int)
    neigung = np.degrees(np.arctan2(weg[:, 2], np.hypot(weg[:, 0], weg[:, 1]))).round().astype(int)
    return {
        (_winkel(int(a) + i), int(e) + j)
        for a, e in set(zip(azimut, neigung, strict=True))
        for i in range(-2, 3)
        for j in range(-2, 3)
        if -90 <= e + j <= 90
    }


def _verteilt(richtungen: list) -> list:
    """Hoechstens RICHTUNGEN_GROB davon, gleichmaessig verteilt."""
    if len(richtungen) <= RICHTUNGEN_GROB:
        return richtungen
    return [richtungen[i] for i in np.linspace(0, len(richtungen) - 1, RICHTUNGEN_GROB).astype(int)]


def schlage_ausrichtung_vor(
    quellen: Mapping[str, Quelle],
    uebrige: Sequence[Quelle],
    punkte_m,
    raum: Raum | None = None,
    luft: Luft | None = None,
) -> Ausrichtvorschlag:
    """Azimut und Neigung, auf ganze Grad, fuer gleichmaessigen und lauten Direktschall.

    quellen: Lautsprecher, die sich drehen lassen; Ort, Pegel und Rollen bleiben.
    uebrige: weitere, die mitspielen, aber bleiben, wie sie sind.

    Gesucht ist die kleinste Streuung des Pegels ueber die Plaetze; 1 dB mehr Pegel im Mittel zaehlt
    so viel wie 0,3 dB weniger Streuung. Die Achse zeigt dabei immer auf Plaetze, die der
    Lautsprecher direkt erreicht: Sonst waere der gleichmaessigste Schall oft der an die Decke
    gerichtete. Die Suche beginnt mit verteilten Richtungen und verfeinert reihum, bis sich nichts
    mehr bessert.
    """
    if not quellen:
        raise ValueError("Es braucht mindestens einen Lautsprecher zum Ausrichten")
    punkte, luft = _stichprobe(punkte_m), luft or Luft()
    frei = _frei([*quellen.values(), *uebrige], punkte, raum, luft)
    fest = np.zeros(len(punkte))
    for i, q in enumerate(uebrige, len(quellen)):
        fest = fest + _energie(q, punkte, frei[:, i], luft)
    namen, stand = list(quellen), dict(quellen)
    anteil = {n: _energie(stand[n], punkte, frei[:, i], luft) for i, n in enumerate(namen)}
    vorher = _abdeckung(fest + sum(anteil.values()))
    ziele = {n: _zielrichtungen(stand[n], punkte[frei[:, i]]) for i, n in enumerate(namen)}

    def versuche(name: str, richtungen) -> bool:
        """Nimmt die beste der Richtungen, wenn sie besser ist als die jetzige."""
        rest = fest + sum(e for n, e in anteil.items() if n != name)
        jetzt = _guete(rest + anteil[name])
        beste, besser = jetzt - 1e-6, False
        q = stand[name]
        if (round(q.azimut_grad), round(q.elevation_grad)) not in ziele[name]:
            beste = np.inf  # zeigt am Publikum vorbei
        for azimut, neigung in richtungen:
            neu = replace(quellen[name], azimut_grad=float(azimut), elevation_grad=float(neigung))
            energie = _energie(neu, punkte, frei[:, namen.index(name)], luft)
            guete = _guete(rest + energie)
            if guete < beste and abs(guete - jetzt) > 1e-6:  # ungerichtete bleiben, wie sie sind
                beste, besser = guete, True
                stand[name], anteil[name] = neu, energie
        return besser

    for _ in range(2):
        for name in namen:
            versuche(name, _verteilt(sorted(ziele[name])))
    for schritt in (8, 4, 2, 1):
        for _ in range(30):
            besser = False
            for name in namen:
                a, e = round(stand[name].azimut_grad), round(stand[name].elevation_grad)
                nachbarn = {
                    (_winkel(a + i * schritt), e + j * schritt)
                    for i in (-1, 0, 1)
                    for j in (-1, 0, 1)
                }
                besser |= versuche(name, sorted(nachbarn & ziele[name]))
            if not besser:
                break
    return Ausrichtvorschlag(stand, vorher, _abdeckung(fest + sum(anteil.values())))
