# SPDX-License-Identifier: GPL-3.0-or-later
"""Publikumsflaechen mit Raster aus Hoerplaetzen und deren Auswertung (Pflichtenheft F07, F08)."""

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from akufora.geometrie import Material, Polygon

HOEHE_SITZEND_M = 1.2
HOEHE_STEHEND_M = 1.7
MAX_NEIGUNG_GRAD = 60.0


@dataclass(frozen=True, eq=False)
class Publikumsflaeche:
    """Ebener Boden, waagrecht oder ansteigend, mit Hoerplaetzen in Ohrhoehe.

    ecken_m: Eckpunkte (E, 3) des Bodens, Umlaufsinn beliebig, auch konkav.
    hoehe_m: Ohrhoehe, senkrecht ueber dem Boden.
    raster_m: groesste Seitenlaenge der Rasterzellen. Das Raster liegt in der Bodenebene entlang
        der laengsten Kante. Eine Zelle zaehlt ganz, wenn ihre Mitte in der Flaeche liegt.
    material: Bestuhlung oder Publikum. In der Rechnung ersetzt es im Umriss das Material des
        Bodens (`Projekt.rechenraum`); None: Es bleibt beim Boden.

    punkte_m (P, 3): Hoerplaetze ueber den Zellmitten. zellen_m (P, 4, 3): Ecken der Zellen.
    """

    ecken_m: np.ndarray
    hoehe_m: float = HOEHE_SITZEND_M
    raster_m: float = 1.0
    material: Material | None = None
    punkte_m: np.ndarray = field(init=False, repr=False)
    zellen_m: np.ndarray = field(init=False, repr=False)
    flaeche_m2: float = field(init=False)

    def __post_init__(self):
        if not (self.raster_m > 0 and self.hoehe_m >= 0):
            raise ValueError("Rasterweite muss größer 0 sein, Ohrhöhe nicht negativ")
        boden = Polygon(self.ecken_m, Material("Publikum", 0.0))
        if abs(boden.normale[2]) < np.cos(np.radians(MAX_NEIGUNG_GRAD)):
            raise ValueError(f"Publikumsfläche ist steiler als {MAX_NEIGUNG_GRAD:g} Grad")
        ecken = boden.ecken_m
        kanten = np.roll(ecken, -1, axis=0) - ecken
        laengen = np.linalg.norm(kanten, axis=1)
        # Gleich lange Kanten: die erste, unabhaengig von Rundungsfehlern
        u = kanten[np.argmax(laengen > laengen.max() - 1e-6)]
        u = u / np.linalg.norm(u)
        achsen = np.stack([u, np.cross(boden.normale, u)])

        lage = (ecken - ecken[0]) @ achsen.T
        unten, spanne = lage.min(axis=0), np.ptp(lage, axis=0)
        anzahl = np.ceil(spanne / self.raster_m - 1e-9).astype(int)
        schritt = spanne / anzahl
        gitter = np.stack(np.meshgrid(*map(np.arange, anzahl), indexing="ij"), axis=-1)
        gitter = gitter.reshape(-1, 2)
        mitten = ecken[0] + (unten + (gitter + 0.5) * schritt) @ achsen
        innen = boden.enthaelt(mitten)
        if not innen.any():
            raise ValueError("Raster ist zu grob, keine Zellmitte liegt in der Fläche")
        umlauf = np.array([(0, 0), (1, 0), (1, 1), (0, 1)])
        zellen = ecken[0] + (unten + (gitter[innen, None] + umlauf) * schritt) @ achsen
        for name, wert in (
            ("ecken_m", ecken),
            ("punkte_m", mitten[innen] + [0, 0, self.hoehe_m]),
            ("zellen_m", zellen),
            ("flaeche_m2", boden.flaeche_m2),
        ):
            object.__setattr__(self, name, wert)

    achsennamen = ("x in m", "y in m")

    def lage_m(self, punkte_m) -> np.ndarray:
        """Zeichenkoordinaten (..., 2) von Raumpunkten (..., 3): Draufsicht."""
        return np.asarray(punkte_m, dtype=float)[..., :2]


@dataclass(frozen=True)
class Flaechenstatistik:
    """Verteilung eines Kennwerts ueber eine Flaeche oder mehrere, siehe `flaechenstatistik`.

    mittel und standardabweichung: arithmetisch, bei Pegeln also ueber die dB-Werte.
    anteil_im_ziel: Anteil aller Plaetze im Zielbereich (0..1), None ohne Zielbereich.
    ohne_wert: Plaetze ohne Kennwert (nan) oder ohne Schall (-inf); sie fehlen in den uebrigen
        Zahlen, zaehlen aber im Anteil als verfehlt.
    """

    minimum: float
    maximum: float
    mittel: float
    standardabweichung: float
    anteil_im_ziel: float | None
    ohne_wert: int


def gewichte_m2(flaeche: Publikumsflaeche) -> np.ndarray:
    """Quadratmeter je Platz, Form (P,)."""
    anzahl = len(flaeche.punkte_m)
    return np.full(anzahl, flaeche.flaeche_m2 / anzahl)


def haeufigkeit(werte, grenzen: Sequence[float], gewichte=None) -> np.ndarray:
    """Histogramm: Anteil aller Plaetze (0..1) je Stufe, Form (len(grenzen) + 1,).

    Erster und letzter Eintrag sind die Anteile unter der untersten und ueber der obersten Grenze.
    Werte auf einer Grenze zaehlen zur Stufe darueber, auf der obersten zur letzten Stufe. Plaetze
    ohne Wert oder ohne Schall fehlen, die Summe liegt dann unter 1.
    gewichte: wie bei `flaechenstatistik`.
    """
    werte, grenzen = np.asarray(werte, dtype=float), np.asarray(grenzen, dtype=float)
    if werte.ndim != 1 or len(werte) == 0:
        raise ValueError("Histogramm braucht genau einen Wert je Platz")
    if len(grenzen) < 2 or np.any(np.diff(grenzen) <= 0):
        raise ValueError("Grenzen brauchen mindestens zwei aufsteigende Werte")
    gewichte = _gewichte(werte, gewichte)
    da = np.isfinite(werte)
    gueltig = werte[da]
    stufe = np.searchsorted(grenzen, gueltig, side="right")
    stufe[gueltig == grenzen[-1]] = len(grenzen) - 1
    return np.bincount(stufe, gewichte[da], len(grenzen) + 1) / gewichte.sum()


def _gewichte(werte: np.ndarray, gewichte) -> np.ndarray:
    if gewichte is None:
        return np.ones(len(werte))
    gewichte = np.asarray(gewichte, dtype=float)
    if gewichte.shape != werte.shape or not np.all(gewichte > 0):
        raise ValueError("Statistik braucht genau ein Gewicht größer 0 je Platz")
    return gewichte


def flaechenstatistik(
    werte, ziel: Sequence[float] | None = None, gewichte=None
) -> Flaechenstatistik:
    """Statistik der Werte (P,); ziel: untere und obere Grenze, beide eingeschlossen.

    gewichte (P,): etwa die Quadratmeter je Platz, wenn die Werte von Flaechen mit verschiedenem
        Raster stammen. Ohne Angabe zaehlt jeder Platz gleich.
    """
    werte = np.asarray(werte, dtype=float)
    if werte.ndim != 1:
        raise ValueError("Statistik braucht genau einen Wert je Platz")
    gewichte = _gewichte(werte, gewichte)
    da = np.isfinite(werte)
    gueltig, zaehlt = werte[da], gewichte[da]
    if len(gueltig) == 0:
        raise ValueError("Kein Platz hat einen Wert")
    anteil = None
    if ziel is not None:
        drin = (gueltig >= ziel[0]) & (gueltig <= ziel[1])
        anteil = float(zaehlt[drin].sum() / gewichte.sum())
    mittel = float(np.average(gueltig, weights=zaehlt))
    return Flaechenstatistik(
        float(gueltig.min()),
        float(gueltig.max()),
        mittel,
        float(np.sqrt(np.average((gueltig - mittel) ** 2, weights=zaehlt))),
        anteil,
        len(werte) - len(gueltig),
    )
