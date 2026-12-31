# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 2: fruehe Reflexionen mit Spiegelquellen und Sichtbarkeitspruefung.

Ordnung 0 ist der Direktschall, hier mit Abschattung durch die Raumflaechen. Annahmen:
Der Reflexionsfaktor ist reell und winkelunabhaengig, sqrt((1 - alpha) * (1 - s)); der gestreute
Anteil s gehoert zu Stufe 3. Sieht ein Platz die Quelle nicht, tritt an die Stelle des Direktschalls
der an Kanten gebeugte (`beugung`), knapp neben dem Schatten kommt er dazu. Dasselbe gilt fuer
verdeckte Reflexionen, solange vor und nach der Beugung hoechstens je eine Flaeche liegt.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from akufora.baender import exakte_mittenfrequenzen, terzwerte_bei
from akufora.beugung import Beugung, gebeugter_schall
from akufora.direktschall import P_BEZUG_PA, Quelle, _anteil, _bandpegel, _in_teilen, _pruefe
from akufora.filter import bandenergie, frequenzgang
from akufora.geometrie import EBENHEIT_M, EPS_EBENE_M, Raum, gleiche_punkte
from akufora.luft import Luft

PAARE_JE_BLOCK = 300_000  # begrenzt den Speicherbedarf der Suche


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

    @property
    def schluessel(self) -> tuple:
        return self.folge


@dataclass(frozen=True, eq=False)
class Ankunft:
    """Ein Schallanteil am Hoerplatz; Pegel je Terzband in dB re 20 uPa.

    weg_m: Quelle, Reflexionspunkte in der Reihenfolge von folge und Hoerplatz, (ordnung + 2, 3).
    gebeugt: Schall um Kanten herum statt des Direktschalls (folge ist leer) oder einer Reflexion;
        weg_m enthaelt auch die Beugungspunkte.
    """

    zeit_s: float
    pegel_db: np.ndarray
    folge: tuple[int, ...]
    weg_m: np.ndarray | None = None
    gebeugt: bool = False


class _Suche:
    """Findet die gueltigen Folgen von Reflexionen einer Quelle zu allen Empfangspunkten."""

    def __init__(self, position_m, punkte: np.ndarray, raum: Raum):
        self.quelle, self.punkte = np.asarray(position_m, dtype=float), punkte
        self.raum = raum
        self.normalen, self.versatz = raum._normalen, raum._versatz
        ecken = [f.ecken_m for f in raum.flaechen]
        erste = np.cumsum([0] + [len(e) for e in ecken[:-1]])
        hoehe = np.concatenate(ecken) @ self.normalen.T - self.versatz
        # vor[i, j]: Flaeche j liegt zumindest teilweise auf der Innenseite von Flaeche i
        self.vor = np.maximum.reduceat(hoehe, erste, axis=0).T > EPS_EBENE_M
        # Kugel um jede Flaeche
        self.mitte = np.array([(e.min(axis=0) + e.max(axis=0)) / 2 for e in ecken])
        self.radius = np.array(
            [
                np.linalg.norm(e - m, axis=1).max() + 2 * EBENHEIT_M
                for e, m in zip(ecken, self.mitte, strict=True)
            ]
        )

    def ordnungen(self, hoechste: int):
        """Je Ordnung k die denkbaren Folgen (M, k) und alle Bildorte ab der Quelle (M, k+1, 3)."""
        folgen, bilder = np.zeros((1, 0), dtype=int), self.quelle[None, None]
        yield folgen, bilder
        for _ in range(hoechste):
            if not len(folgen):
                return
            block = max(1, PAARE_JE_BLOCK // len(self.normalen))
            paare = [
                self._naechste(folgen[i : i + block], bilder[i : i + block, -1], i)
                for i in range(0, len(folgen), block)
            ]
            eltern, nr, abstand = (np.concatenate(x) for x in zip(*paare, strict=True))
            bild = bilder[eltern, -1] - 2 * abstand[:, None] * self.normalen[nr]
            folgen = np.column_stack([folgen[eltern], nr])
            bilder = np.concatenate([bilder[eltern], bild[:, None]], axis=1)
            yield folgen, bilder

    def _naechste(self, folgen, bild, erster: int):
        """Paare (Vorgaenger, naechste Flaeche) und Abstand des Bildorts von ihrer Ebene."""
        abstand = bild @ self.normalen.T - self.versatz
        moeglich = abstand > EPS_EBENE_M
        if folgen.shape[1]:
            moeglich &= self.vor[folgen[:, -1]]
        eltern, nr = np.nonzero(moeglich)
        if folgen.shape[1]:
            # Schall vom Bildort verlaesst die letzte Flaeche nur in dem Kegel um ihre Kugel
            letzte = folgen[eltern, -1]
            achse, ziel = self.mitte[letzte] - bild[eltern], self.mitte[nr] - bild[eltern]
            weit_a, weit_z = np.linalg.norm(achse, axis=1), np.linalg.norm(ziel, axis=1)
            winkel = np.einsum("ij,ij->i", achse, ziel) / np.maximum(weit_a * weit_z, 1e-30)
            winkel = np.arccos(np.clip(winkel, -1, 1))
            for radius, weite in (self.radius[letzte], weit_a), (self.radius[nr], weit_z):
                oeffnung = np.arcsin(np.minimum(radius / np.maximum(weite, 1e-30), 1))
                winkel -= np.where(radius < weite, oeffnung, np.pi)
            wahl = winkel < 1e-6
            eltern, nr = eltern[wahl], nr[wahl]
        return eltern + erster, nr, abstand[eltern, nr]

    def gueltig(self, folgen, bilder) -> tuple[np.ndarray, np.ndarray]:
        """Paare (Folge, Empfangspunkt), deren Schallweg frei ist."""
        block = max(1, PAARE_JE_BLOCK // len(self.punkte))
        paare = [
            self._gueltig(folgen[i : i + block], bilder[i : i + block], i)
            for i in range(0, len(folgen), block)
        ]
        if not paare:
            return np.empty((2, 0), dtype=int)
        return tuple(np.concatenate(x) for x in zip(*paare, strict=True))

    def _gueltig(self, folgen, bilder, erster: int):
        """Verfolgt den Schallweg vom Empfaenger zurueck zur Quelle."""
        folge = np.repeat(np.arange(len(folgen)), len(self.punkte))
        punkt = np.tile(np.arange(len(self.punkte)), len(folgen))
        weg = [self.punkte[punkt]]
        for k in range(folgen.shape[1], 0, -1):
            nr, bild, ort = folgen[folge, k - 1], bilder[folge, k], weg[-1]
            n = self.normalen[nr]
            d_ort = np.einsum("ij,ij->i", ort, n) - self.versatz[nr]
            d_bild = np.einsum("ij,ij->i", bild, n) - self.versatz[nr]
            vorne = d_ort > -EPS_EBENE_M
            d_ort = np.maximum(d_ort, 0)
            treffer = ort + (d_ort / (d_ort - d_bild))[:, None] * (bild - ort)
            for achse in range(3):  # erst der Huellquader, das ist billiger
                vorne &= treffer[:, achse] >= self.raum._unten[nr, achse]
                vorne &= treffer[:, achse] <= self.raum._oben[nr, achse]
            ok = np.flatnonzero(vorne)
            ok = ok[self.raum._tafel.enthaelt(nr[ok], treffer[ok])]
            folge, punkt = folge[ok], punkt[ok]
            weg = [w[ok] for w in weg] + [treffer[ok]]
        weg.append(np.broadcast_to(self.quelle, weg[-1].shape))
        for k in range(len(weg) - 1):
            frei = self.raum.freie_sicht(weg[k], weg[k + 1])
            folge, punkt, weg = folge[frei], punkt[frei], [w[frei] for w in weg]
        return folge + erster, punkt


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


def _bilder(suche: _Suche, ordnung: int) -> list[tuple[tuple[int, ...], np.ndarray, np.ndarray]]:
    """Je hoerbarer Folge: Folge, Bildort und Nummern der Punkte, die sie hoeren."""
    ergebnis = []
    for folgen, bilder in suche.ordnungen(ordnung):
        folge, punkt = suche.gueltig(folgen, bilder)
        reihe = np.argsort(folge, kind="stable")
        hoerbar, erste = np.unique(folge[reihe], return_index=True)
        for i, hoert in zip(hoerbar, np.split(punkt[reihe], erste)[1:], strict=True):
            ergebnis.append((tuple(folgen[i].tolist()), bilder[i, -1], hoert))
    return ergebnis


def spiegelquellen(quelle: Quelle, punkte_m, raum: Raum, ordnung: int) -> list[Spiegelquelle]:
    """Alle Spiegelquellen bis zur Ordnung, die mindestens ein Empfangspunkt hoert.

    Der Aufwand waechst mit der Zahl der Flaechen, die von einer Spiegelung aus erreichbar sind.
    """
    if ordnung < 0:
        raise ValueError("Ordnung darf nicht negativ sein")
    punkte = _pruefe([quelle], punkte_m)
    if raum._kern:
        ort = np.asarray(quelle.position_m, dtype=float)[None]
        gefunden = raum._kern.spiegelbilder(ort, punkte, ordnung)
    else:
        gefunden = _bilder(_Suche(quelle.position_m, punkte, raum), ordnung)
    if not gefunden:
        return []
    sichtbar = np.zeros((len(gefunden), len(punkte)), dtype=bool)
    for zeile, (_, _, hoert) in zip(sichtbar, gefunden, strict=True):
        zeile[hoert] = True
    # Trifft ein Weg genau eine Kante, sind mehrere Folgen mit derselben Bildposition gueltig.
    # Physikalisch ist das ein einziger Weg, er zaehlt je Empfangspunkt nur einmal.
    gruppe = gleiche_punkte(np.array([bild for _, bild, _ in gefunden]), EPS_EBENE_M)
    belegt: dict[int, np.ndarray] = {}
    ergebnis = []
    for (folge, bild, _), hoert, g in zip(gefunden, sichtbar, gruppe.tolist(), strict=True):
        bisher = belegt.setdefault(g, np.zeros(len(punkte), dtype=bool))
        hoert = hoert & ~bisher
        if hoert.any():
            bisher |= hoert
            matrix = np.eye(3)
            for n in raum._normalen[list(folge)]:
                matrix = matrix - 2 * np.outer(n, n @ matrix)
            ergebnis.append(Spiegelquelle(folge, bild, matrix, hoert))
    return ergebnis


def _anteile(
    quelle: Quelle, punkte, raum: Raum, ordnung: int, f, luft: Luft, beugung: str = "alle"
):
    """Liste (Spiegelquelle, Amplitude (P, F), Ankunftszeit (P,)); unsichtbar = Amplitude 0.

    Danach folgen Eintraege mit `Beugung` statt Spiegelquelle; beugung="schatten" beschraenkt sie
    auf Plaetze, denen der ungebeugte Schall fehlt, "keine" laesst sie weg. Wie bei `_anteil` ohne
    die Filter der Quelle.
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
    ergebnis, sicht = [], {}
    for sq in spiegelquellen(quelle, punkte, raum, ordnung):
        amplitude = np.zeros((len(punkte), len(f)), dtype=complex)
        zeit = np.zeros(len(punkte))
        teil, zeit[sq.sichtbar] = _anteil(
            quelle, punkte[sq.sichtbar], f, luft, sq.position_m, sq.spiegelung
        )
        amplitude[sq.sichtbar] = teil * np.prod(faktor[list(sq.folge)], axis=0)
        ergebnis.append((sq, amplitude, zeit))
        sicht[sq.folge] = sq.sichtbar
    if beugung != "keine":
        nur_schatten = beugung == "schatten"
        ergebnis += gebeugter_schall(
            quelle, punkte, raum, sicht, f, luft, faktor, ordnung, nur_schatten
        )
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
        raise ValueError("Frequenzen müssen größer 0 sein")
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

    def rechne(teil: np.ndarray) -> np.ndarray:
        anteile = [
            (amplitude, zeit, quelle.filter)
            for quelle in quellen
            for _, amplitude, zeit in _anteile(quelle, teil, raum, ordnung, f, luft or Luft())
        ]
        return _bandpegel(anteile, len(teil))

    return _in_teilen("Reflexionen", punkte, rechne)


def reflektogramm(
    quelle: Quelle, punkt_m, raum: Raum, ordnung: int = 2, luft: Luft | None = None
) -> list[Ankunft]:
    """Alle Ankuenfte an einem Hoerplatz, zeitlich sortiert (inkl. Verzoegerung der Quelle).

    Gebeugter Schall steht nur in der Liste, wo er verdeckten Schall ersetzt.
    """
    punkte = _pruefe([quelle], punkt_m)
    if len(punkte) != 1:
        raise ValueError("Reflektogramm gilt für genau einen Punkt")
    mitten = exakte_mittenfrequenzen()
    anteile = _anteile(quelle, punkte, raum, ordnung, mitten, luft or Luft(), "schatten")
    gang = np.sqrt(bandenergie(quelle.filter))
    with np.errstate(divide="ignore"):
        ankuenfte = [
            Ankunft(
                float(zeit[0]),
                20 * np.log10(np.abs(amplitude[0]) * gang / P_BEZUG_PA),
                sq.folge,
                sq.weg_m(quelle, punkte, 0, raum)
                if isinstance(sq, Beugung)
                else schallweg_m(sq.folge, quelle.position_m, punkte[0], raum),
                isinstance(sq, Beugung),
            )
            for sq, amplitude, zeit in anteile
        ]
    return sorted(ankuenfte, key=lambda a: a.zeit_s)
