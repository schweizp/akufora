# SPDX-License-Identifier: GPL-3.0-or-later
"""Abstrahlung eines Lautsprechers je Terz: Pegel relativ zur Achse, Ballon, Oeffnungswinkel.

Winkel im System des Lautsprechers: Azimut positiv nach links, Elevation positiv nach oben.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.direktschall import Quelle
from raumakustik.filter import bandenergie
from raumakustik.lautsprecher import Lautsprecher, kartesisch
from raumakustik.wege import band

BEREICH_DB = 30.0  # so weit unter dem Achspegel liegt die Mitte des Ballons
STILL_DB = -200.0  # ersetzt -inf


def richtpegel_db(
    quelle: Quelle | Lautsprecher, azimut_grad, elevation_grad, baender_hz: Sequence[float]
) -> np.ndarray:
    """Pegel relativ zur Achse, Form (..., F); baender_hz: Nennfrequenzen von Terzen."""
    a, e = np.broadcast_arrays(np.asarray(azimut_grad, float), np.asarray(elevation_grad, float))
    richtung = kartesisch(np.column_stack([a.ravel(), e.ravel(), np.ones(a.size)]))
    richtung = np.concatenate([[[1.0, 0.0, 0.0]], richtung])
    f = exakte_mittenfrequenzen()[[band(b) for b in baender_hz]]
    betrag = np.abs(quelle.richtcharakteristik(richtung, f))
    if np.any(betrag[0] == 0):
        raise ValueError("Der Lautsprecher strahlt auf seiner Achse nicht ab")
    with np.errstate(divide="ignore"):
        pegel = 20 * np.log10(betrag[1:] / betrag[0])
    return np.maximum(pegel, STILL_DB).reshape(*a.shape, len(f))


def grenzwinkel_grad(
    quelle: Quelle | Lautsprecher,
    baender_hz: Sequence[float],
    lage_grad,
    abfall_db: float = 6.0,
    schritt_grad: float = 0.5,
) -> np.ndarray:
    """Winkel zur Achse, bei dem der Pegel zum ersten Mal um abfall_db faellt, Form (L, F).

    lage_grad (L,): Drehung um die Achse, 0 nach links, 90 nach oben. 180, wo er nie so weit
    abfaellt.
    """
    if abfall_db <= 0:
        raise ValueError("abfall_db muss groesser 0 sein")
    lage = np.radians(np.asarray(lage_grad, dtype=float))[:, None]
    winkel = np.linspace(0, 180, round(180 / schritt_grad) + 1)
    w = np.radians(winkel)
    y, z = np.sin(w) * np.cos(lage), np.sin(w) * np.sin(lage)
    azimut = np.degrees(np.arctan2(y, np.broadcast_to(np.cos(w), y.shape)))
    ueber = richtpegel_db(quelle, azimut, np.degrees(np.arcsin(z)), baender_hz) + abfall_db
    ergebnis = np.full((len(lage), len(baender_hz)), 180.0)
    for nr, f in np.argwhere((ueber < 0).any(axis=1)):
        p = ueber[nr, :, f]
        i = int(np.argmax(p < 0))
        ergebnis[nr, f] = winkel[i - 1] + p[i - 1] / (p[i - 1] - p[i]) * winkel[1]
    return ergebnis


def oeffnungswinkel_grad(
    quelle: Quelle | Lautsprecher, baender_hz: Sequence[float], abfall_db: float = 6.0
) -> np.ndarray:
    """Voller Winkel um die Achse bis zum ersten Abfall um abfall_db, Form (F, 2).

    Spalten: waagrecht und senkrecht. 360, wo der Pegel ringsum nie so weit abfaellt.
    """
    links, oben, rechts, unten = grenzwinkel_grad(quelle, baender_hz, [0, 90, 180, 270], abfall_db)
    return np.column_stack([links + rechts, oben + unten])


@dataclass(frozen=True, eq=False)
class Ballonkoerper:
    """Oberflaeche um den Lautsprecher; Laenge 1 bedeutet Achspegel, 0 bereich_db darunter.

    vierecke: Form (V, 4, 3), von aussen gegen den Uhrzeigersinn. normalen: nach aussen, (V, 3).
    pegel_db: relativ zur Achse, in der Mitte jedes Vierecks.
    """

    vierecke: np.ndarray
    normalen: np.ndarray
    pegel_db: np.ndarray


def ballonkoerper(
    quelle: Quelle | Lautsprecher,
    band_hz: float,
    bereich_db: float = BEREICH_DB,
    schritt_grad: float = 2.5,
) -> Ballonkoerper:
    """Koerper im System des Lautsprechers: x vorne, y links, z oben."""
    if bereich_db <= 0:
        raise ValueError("bereich_db muss groesser 0 sein")
    elevation = np.linspace(-90, 90, round(180 / schritt_grad) + 1)
    azimut = np.linspace(0, 360, round(360 / schritt_grad) + 1)
    e, a = np.meshgrid(elevation, azimut, indexing="ij")
    laenge = np.maximum(1 + richtpegel_db(quelle, a, e, [band_hz])[..., 0] / bereich_db, 0)
    p = kartesisch(np.column_stack([a.ravel(), e.ravel(), laenge.ravel()])).reshape(*a.shape, 3)
    vier = np.stack([p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]], axis=2).reshape(-1, 4, 3)
    mitte = [(x[:-1, :-1] + x[1:, 1:]).ravel() / 2 for x in (a, e)]
    pegel = richtpegel_db(quelle, *mitte, [band_hz])[:, 0]
    normalen = np.cross(vier[:, 2] - vier[:, 0], vier[:, 3] - vier[:, 1])
    betrag = np.linalg.norm(normalen, axis=1)
    voll = betrag > 1e-10  # wo nichts abgestrahlt wird, faellt die Oberflaeche in die Mitte
    return Ballonkoerper(vier[voll], normalen[voll] / betrag[voll, None], pegel[voll])


def staerkste_richtung(quelle: Quelle | Lautsprecher, band_hz: float) -> tuple[float, float, float]:
    """Azimut, Elevation und Pegel relativ zur Achse, auf 2,5 Grad genau."""
    e, a = np.meshgrid(np.arange(-90, 91, 2.5), np.arange(-177.5, 181, 2.5), indexing="ij")
    pegel = richtpegel_db(quelle, a, e, [band_hz])[..., 0]
    i = np.unravel_index(np.argmax(pegel), pegel.shape)
    return float(a[i]), float(e[i]), float(pegel[i])


def freifeldpegel_10m_db(quelle: Quelle) -> np.ndarray:
    """Terzpegel (28,) in 10 m Abstand im Freifeld, wenn die Quelle ihre Leistung rundum abgaebe.

    Einschliesslich Gain und Filter, ohne Luftdaempfung.
    """
    mitten = np.arange(-88.75, 90, 2.5)
    e, a = np.meshgrid(mitten, np.arange(0, 360, 2.5), indexing="ij")
    richtung = kartesisch(np.column_stack([a.ravel(), e.ravel(), np.ones(a.size)]))
    muster = np.abs(quelle.richtcharakteristik(richtung, exakte_mittenfrequenzen())) ** 2
    gewicht = np.cos(np.radians(e.ravel()))
    with np.errstate(divide="ignore"):
        mittel = 10 * np.log10(gewicht @ muster / gewicht.sum() * bandenergie(quelle.filter))
    return np.asarray(quelle.pegel_1m_db, dtype=float) + quelle.verstaerkung_db + mittel - 20
