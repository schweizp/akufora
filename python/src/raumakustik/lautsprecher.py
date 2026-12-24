# SPDX-License-Identifier: GPL-3.0-or-later
"""Lautsprecher aus Messdaten: Richtcharakteristik auf einem Winkelraster, Pegel und Herkunft.

Betrag und Phase werden getrennt interpoliert, damit Phasendrehungen zwischen den Messpunkten den
Pegel nicht senken. Die Phase gilt relativ zur Achse.
"""

import warnings
from dataclasses import dataclass

import numpy as np
from scipy.spatial import ConvexHull, QhullError

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.direktschall import Quelle
from raumakustik.geometrie import gleiche_punkte

RASTER_GRAD = 2.5
RASTERFORM = (round(180 / RASTER_GRAD) + 1, round(360 / RASTER_GRAD))
LUECKE_GRAD = 45.0  # groessere Luecken zwischen den Messpunkten geben eine Warnung
ACHSE_GRAD = 5.0  # so weit darf die Messung "auf Achse" daneben liegen


def einheitlich(komplex: np.ndarray) -> np.ndarray:
    betrag = np.abs(komplex)
    return np.where(betrag > 0, komplex / np.where(betrag > 0, betrag, 1), 1)


class Ballon:
    """Richtcharakteristik auf einem Winkelraster, als Funktion wie `niere` verwendbar.

    werte: komplex, Form (Elevation, Azimut, 28 Terzen), Elevation von -90 bis 90 Grad, Azimut ab 0
        gegen den Uhrzeigersinn ohne den Wert 360, jeweils im Abstand RASTER_GRAD.
    """

    def __init__(self, werte: np.ndarray):
        # Azimut 360 = 0 angehaengt; Betrag und Phasenfaktor (cos, sin) getrennt
        werte = np.concatenate([werte, werte[:, :1]], axis=1).astype(np.complex64)
        self._betrag, self._phase = np.abs(werte), einheitlich(werte)

    def __call__(self, richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
        x, y, z = np.asarray(richtung, dtype=float).T
        zeile = (np.degrees(np.arcsin(np.clip(z, -1, 1))) + 90) / RASTER_GRAD
        spalte = np.degrees(np.arctan2(y, x)) % 360 / RASTER_GRAD
        band = np.interp(np.log(frequenz_hz), np.log(exakte_mittenfrequenzen()), np.arange(28))
        i, j, b = (
            np.minimum(lage.astype(int), anzahl - 2)
            for lage, anzahl in zip((zeile, spalte, band), self._betrag.shape, strict=True)
        )
        betrag, phase = 0.0, 0.0
        for di in (0, 1):
            for dj in (0, 1):
                winkel = np.abs(1 - di - (zeile - i)) * np.abs(1 - dj - (spalte - j))
                for db in (0, 1):
                    gewicht = winkel[:, None] * np.abs(1 - db - (band - b))
                    index = (i + di)[:, None], (j + dj)[:, None], b + db
                    betrag = betrag + gewicht * self._betrag[index]
                    phase = phase + gewicht * self._phase[index]
        return betrag * einheitlich(phase)


@dataclass(frozen=True, eq=False)
class Lautsprecher:
    """Messdaten eines Lautsprechers.

    pegel_1m_db: Pegel auf Achse je Terz, auf 1 m umgerechnet; siehe `bezugspegel_db` in
        `lade_sofa`. bereich_hz: gemessener Bereich, ausserhalb gilt der Randwert.
    hersteller, originaldatei, version, importdatum (JJJJ-MM-TT): Herkunft des Datensatzes.
    """

    name: str
    pegel_1m_db: np.ndarray
    richtcharakteristik: Ballon
    bereich_hz: tuple[float, float]
    lizenz: str
    herkunft: str
    hersteller: str = ""
    originaldatei: str = ""
    version: str = ""
    importdatum: str = ""

    def quelle(self, position_m, **angaben) -> Quelle:
        """Quelle an einem Ort; angaben: Ausrichtung, Verstaerkung usw. wie bei `Quelle`."""
        angaben = {"pegel_1m_db": self.pegel_1m_db, **angaben}
        return Quelle(position_m, richtcharakteristik=self.richtcharakteristik, **angaben)


def kartesisch(kugel: np.ndarray) -> np.ndarray:
    azimut, elevation = np.radians(kugel[:, 0]), np.radians(kugel[:, 1])
    return kugel[:, 2:3] * np.column_stack(
        [np.cos(elevation) * np.cos(azimut), np.cos(elevation) * np.sin(azimut), np.sin(elevation)]
    )


def rasterrichtungen() -> np.ndarray:
    """Einheitsvektoren (R, 3) des Winkelrasters; Werte dazu passen in RASTERFORM."""
    elevation = np.arange(-90, 90 + RASTER_GRAD / 2, RASTER_GRAD)
    azimut = np.arange(0, 360, RASTER_GRAD)
    e, a = (x.ravel() for x in np.meshgrid(elevation, azimut, indexing="ij"))
    return kartesisch(np.column_stack([a, e, np.ones(len(a))]))


def raster(richtung: np.ndarray, werte: np.ndarray) -> np.ndarray:
    """Interpoliert Messrichtungen (R, 3) auf das Winkelraster, linear auf Dreiecken."""
    # Mehrfach gemessene Richtungen (oft der Pol) mitteln
    erste, gruppe = np.unique(gleiche_punkte(richtung, 1e-4), return_inverse=True)
    anzahl = np.bincount(gruppe)[:, None]
    richtung = richtung[erste]
    betrag, phase = (np.zeros((len(erste), werte.shape[1]), dtype=complex) for _ in range(2))
    np.add.at(betrag, gruppe, np.abs(werte))
    np.add.at(phase, gruppe, einheitlich(werte))
    betrag, phase = betrag.real / anzahl, einheitlich(phase)

    fehlt = "Messrichtungen umschliessen den Lautsprecher nicht, eine volle Kugel ist noetig"
    try:
        huelle = ConvexHull(richtung)
    except QhullError as fehler:
        raise ValueError(fehlt) from fehler
    tiefe = -huelle.equations[:, 3]  # Abstand der Dreiecke vom Mittelpunkt
    if tiefe.min() < 0.05:
        raise ValueError(fehlt)
    luecke = 2 * np.degrees(np.arccos(np.clip(tiefe.min(), 0, 1)))
    if luecke > LUECKE_GRAD:
        warnings.warn(f"Messrichtungen haben Luecken bis {luecke:.0f} Grad", stacklevel=3)

    ziel = rasterrichtungen()
    # Richtung als Mischung der drei Ecken: nur im getroffenen Dreieck sind alle Anteile positiv.
    # Der Vergleich der Ebenen genuegt nicht, weil oft mehrere Dreiecke in einer Ebene liegen.
    umkehr = np.linalg.inv(np.swapaxes(richtung[huelle.simplices], 1, 2)).transpose(1, 0, 2)
    block = max(1, 10_000_000 // len(huelle.simplices))
    ecken, gewicht = [], []
    for i in range(0, len(ziel), block):
        anteile = np.stack([ziel[i : i + block] @ u.T for u in umkehr])  # (3, P, Dreiecke)
        # Der Strahl in Gegenrichtung ergibt lauter negative Anteile
        bezogen = anteile.min(axis=0) / np.abs(anteile).sum(axis=0)
        bestes = np.argmax(bezogen, axis=1)
        ecken.append(huelle.simplices[bestes])
        gewicht.append(anteile[:, np.arange(len(bestes)), bestes].T)
    ecken, gewicht = np.concatenate(ecken), np.maximum(np.concatenate(gewicht), 0)
    gewicht /= gewicht.sum(axis=1, keepdims=True)
    b = np.einsum("pe,pef->pf", gewicht, betrag[ecken])
    p = np.einsum("pe,pef->pf", gewicht, phase[ecken])
    return (b * einheitlich(p)).reshape(*RASTERFORM, -1)
