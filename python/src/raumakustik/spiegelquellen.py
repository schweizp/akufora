# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 2: fruehe Reflexionen mit Spiegelquellen und Sichtbarkeitspruefung.

Ordnung 0 ist der Direktschall, hier mit Abschattung durch die Raumflaechen. Annahmen:
Der Reflexionsfaktor ist reell und winkelunabhaengig, sqrt((1 - alpha) * (1 - s)); der gestreute
Anteil s gehoert zu Stufe 3. Beugung an Kanten wird vernachlaessigt.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from raumakustik.baender import exakte_mittenfrequenzen, terzwerte_bei
from raumakustik.direktschall import P_BEZUG_PA, Quelle, _anteil, _bandpegel, _pruefe
from raumakustik.filter import bandenergie, frequenzgang
from raumakustik.geometrie import EPS_EBENE_M, Raum, gleiche_punkte
from raumakustik.luft import Luft


@dataclass(frozen=True, eq=False)
class Spiegelquelle:
    """Gespiegelte Quelle; `folge` sind die Flaechenindizes ab der Originalquelle."""

    folge: tuple[int, ...]
    position_m: np.ndarray
    spiegelung: np.ndarray  # orthogonale Matrix (3, 3) fuer Richtungen
    sichtbar: np.ndarray  # je Empfangspunkt (P,)

    @property
    def ordnung(self) -> int:
        return len(self.folge)


@dataclass(frozen=True, eq=False)
class Ankunft:
    """Ein Schallanteil am Hoerplatz; Pegel je Terzband in dB re 20 uPa.

    weg_m: Quelle, Reflexionspunkte in der Reihenfolge von folge und Hoerplatz, (ordnung + 2, 3).
    """

    zeit_s: float
    pegel_db: np.ndarray
    folge: tuple[int, ...]
    weg_m: np.ndarray | None = None


def _kandidaten(position_m, raum: Raum, ordnung: int):
    """Liste (Folge, Positionen aller Spiegelungen, Matrix) aller denkbaren Spiegelquellen."""
    flaechen = raum.flaechen
    # vor[i][j]: Flaeche j liegt zumindest teilweise auf der Innenseite von Flaeche i
    ecken = np.concatenate([f.ecken_m for f in flaechen])
    erste = np.cumsum([0] + [len(f.ecken_m) for f in flaechen[:-1]])
    hoehe = ecken @ raum._normalen.T - raum._versatz
    vor = np.maximum.reduceat(hoehe, erste, axis=0).T > EPS_EBENE_M
    ebene = [((), [np.asarray(position_m, dtype=float)], np.eye(3))]
    alle = list(ebene)
    for _ in range(ordnung):
        naechste = []
        for folge, positionen, matrix in ebene:
            for nr, flaeche in enumerate(flaechen):
                abstand = flaeche.abstand_m(positionen[-1])
                if abstand <= EPS_EBENE_M or (folge and not vor[folge[-1], nr]):
                    continue
                n = flaeche.normale
                bild = positionen[-1] - 2 * abstand * n
                spiegel = np.eye(3) - 2 * np.outer(n, n)
                naechste.append(((*folge, nr), [*positionen, bild], spiegel @ matrix))
        alle += naechste
        ebene = naechste
    return alle


def _gueltig(folge, positionen, punkte: np.ndarray, raum: Raum) -> np.ndarray:
    """Verfolgt den Schallweg vom Empfaenger zurueck zur Quelle, Ergebnis je Punkt."""
    aktiv = np.arange(len(punkte))
    ort = punkte
    for nr, bild in zip(reversed(folge), reversed(positionen[1:]), strict=True):
        flaeche = raum.flaechen[nr]
        d_ort, d_bild = flaeche.abstand_m(ort), flaeche.abstand_m(bild)
        vorne = d_ort > -EPS_EBENE_M
        aktiv, ort, d_ort = aktiv[vorne], ort[vorne], np.maximum(d_ort[vorne], 0)
        treffer = ort + (d_ort / (d_ort - d_bild))[:, None] * (bild - ort)
        ok = flaeche.enthaelt(treffer)
        ok[ok] = raum.freie_sicht(ort[ok], treffer[ok])
        aktiv, ort = aktiv[ok], treffer[ok]
    ergebnis = np.zeros(len(punkte), dtype=bool)
    ergebnis[aktiv] = raum.freie_sicht(ort, np.broadcast_to(positionen[0], ort.shape))
    return ergebnis


def schallweg_m(folge: Sequence[int], position_m, punkt_m, raum: Raum) -> np.ndarray:
    """Eckpunkte eines gueltigen Wegs ueber die Flaechen folge, ab der Quelle, (ordnung + 2, 3)."""
    bilder = [np.asarray(position_m, dtype=float)]
    for nr in folge:
        f = raum.flaechen[nr]
        bilder.append(bilder[-1] - 2 * f.abstand_m(bilder[-1]) * f.normale)
    weg = [np.asarray(punkt_m, dtype=float).reshape(3)]
    for nr, bild in zip(reversed(folge), reversed(bilder[1:]), strict=True):
        f = raum.flaechen[nr]
        vorne, hinten = max(f.abstand_m(weg[-1]), 0.0), f.abstand_m(bild)
        weg.append(weg[-1] + vorne / (vorne - hinten) * (bild - weg[-1]))
    return np.array([*weg, bilder[0]])[::-1]


def spiegelquellen(quelle: Quelle, punkte_m, raum: Raum, ordnung: int) -> list[Spiegelquelle]:
    """Alle Spiegelquellen bis zur Ordnung, die mindestens ein Empfangspunkt hoert.

    Der Aufwand waechst mit (Flaechenzahl)^Ordnung.
    """
    if ordnung < 0:
        raise ValueError("Ordnung darf nicht negativ sein")
    punkte = _pruefe([quelle], punkte_m)
    kandidaten = _kandidaten(quelle.position_m, raum, ordnung)
    # Trifft ein Weg genau eine Kante, sind mehrere Folgen mit derselben Bildposition gueltig.
    # Physikalisch ist das ein einziger Weg, er zaehlt je Empfangspunkt nur einmal.
    gruppe = gleiche_punkte(np.array([k[1][-1] for k in kandidaten]), EPS_EBENE_M)
    belegt: dict[int, np.ndarray] = {}
    ergebnis = []
    for (folge, positionen, matrix), g in zip(kandidaten, gruppe.tolist(), strict=True):
        bisher = belegt.setdefault(g, np.zeros(len(punkte), dtype=bool))
        sichtbar = np.zeros(len(punkte), dtype=bool)
        sichtbar[~bisher] = _gueltig(folge, positionen, punkte[~bisher], raum)
        if sichtbar.any():
            bisher |= sichtbar
            ergebnis.append(Spiegelquelle(folge, positionen[-1], matrix, sichtbar))
    return ergebnis


def _anteile(quelle: Quelle, punkte, raum: Raum, ordnung: int, f, luft: Luft):
    """Liste (Spiegelquelle, Amplitude (P, F), Ankunftszeit (P,)); unsichtbar = Amplitude 0.

    Wie bei `_anteil` ohne die Filter der Quelle.
    """
    # Reflexionsfaktor des Schalldrucks je Flaeche und Frequenz
    faktor = np.array(
        [
            np.sqrt(
                (1 - terzwerte_bei(p.material.absorptionsgrad, f))
                * (1 - terzwerte_bei(p.material.streugrad, f))
            )
            for p in raum.flaechen
        ]
    )
    ergebnis = []
    for sq in spiegelquellen(quelle, punkte, raum, ordnung):
        amplitude = np.zeros((len(punkte), len(f)), dtype=complex)
        zeit = np.zeros(len(punkte))
        teil, zeit[sq.sichtbar] = _anteil(
            quelle, punkte[sq.sichtbar], f, luft, sq.position_m, sq.spiegelung
        )
        amplitude[sq.sichtbar] = teil * np.prod(faktor[list(sq.folge)], axis=0)
        ergebnis.append((sq, amplitude, zeit))
    return ergebnis


def schalldruck_mit_reflexionen(
    quellen: Sequence[Quelle],
    punkte_m,
    frequenz_hz,
    raum: Raum,
    ordnung: int = 2,
    luft: Luft | None = None,
) -> np.ndarray:
    """Komplexer Schalldruck (Effektivwert, Pa) aus Direktschall und Reflexionen, (P, F)."""
    punkte = _pruefe(quellen, punkte_m)
    f = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
    if np.any(f <= 0):
        raise ValueError("Frequenzen muessen groesser 0 sein")
    summe = np.zeros((len(punkte), len(f)), dtype=complex)
    for quelle in quellen:
        gang = frequenzgang(quelle.filter, f)
        for _, amplitude, zeit in _anteile(quelle, punkte, raum, ordnung, f, luft or Luft()):
            summe += amplitude * gang * np.exp(-2j * np.pi * np.outer(zeit, f))
    return summe


def terzpegel_mit_reflexionen(
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    ordnung: int = 2,
    luft: Luft | None = None,
) -> np.ndarray:
    """Terzpegel aus kohaerent summiertem Direktschall und Reflexionen in dB, Form (P, 28).

    Bandmittel wie `direktschall.terzpegel`; Aufwand quadratisch in der Zahl der Anteile.
    Punkte ohne jeden Schallweg erhalten -inf.
    """
    punkte = _pruefe(quellen, punkte_m)
    f = exakte_mittenfrequenzen()
    anteile = [
        (amplitude, zeit, quelle.filter)
        for quelle in quellen
        for _, amplitude, zeit in _anteile(quelle, punkte, raum, ordnung, f, luft or Luft())
    ]
    return _bandpegel(anteile, len(punkte))


def reflektogramm(
    quelle: Quelle, punkt_m, raum: Raum, ordnung: int = 2, luft: Luft | None = None
) -> list[Ankunft]:
    """Alle Ankuenfte an einem Hoerplatz, zeitlich sortiert (inkl. Verzoegerung der Quelle)."""
    punkte = _pruefe([quelle], punkt_m)
    if len(punkte) != 1:
        raise ValueError("Reflektogramm gilt fuer genau einen Punkt")
    anteile = _anteile(quelle, punkte, raum, ordnung, exakte_mittenfrequenzen(), luft or Luft())
    gang = np.sqrt(bandenergie(quelle.filter))
    with np.errstate(divide="ignore"):
        ankuenfte = [
            Ankunft(
                float(zeit[0]),
                20 * np.log10(np.abs(amplitude[0]) * gang / P_BEZUG_PA),
                sq.folge,
                schallweg_m(sq.folge, quelle.position_m, punkte[0], raum),
            )
            for sq, amplitude, zeit in anteile
        ]
    return sorted(ankuenfte, key=lambda a: a.zeit_s)
