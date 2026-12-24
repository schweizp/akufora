# SPDX-License-Identifier: GPL-3.0-or-later
"""Raumgeometrie aus ebenen Polygonen mit Materialien (Pflichtenheft F02, F03).

Koordinaten in m, z zeigt nach oben. Die Eckpunkte einer Flaeche laufen vom Rauminneren aus
gesehen gegen den Uhrzeigersinn, die Normale zeigt damit nach innen.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
from scipy.spatial import cKDTree

from raumakustik.baender import TERZ_MITTENFREQUENZEN

if TYPE_CHECKING:
    from raumakustik.materialien import Eintrag

EBENHEIT_M = 1e-3  # zulaessige Abweichung der Eckpunkte von der Ebene
FANG_M = 1e-3  # Eckpunkte in diesem Abstand gelten als identisch
EPS_EBENE_M = 1e-6  # naeher an der Ebene gilt ein Punkt als auf ihr liegend
EPS_RAND_M = 1e-7  # Polygonrand zaehlt mit dieser Toleranz zur Flaeche


def gleiche_punkte(punkte_m: np.ndarray, toleranz_m: float) -> np.ndarray:
    """Je Punkt der kleinste Index eines Punktes innerhalb der Toleranz."""
    nachbarn = cKDTree(punkte_m).query_ball_point(punkte_m, toleranz_m)
    return np.array([min(n) for n in nachbarn])


@dataclass(frozen=True)
class Schwinger:
    """Mitschwingende Wand (Platte, Fenster, abgehaengte Decke) als Masse, Feder und Daempfer.

    resonanz_hz: Resonanz mit der Feder dahinter (Luftpolster, Einspannung); 0 fuer eine freie
        Masse. reibung_pa_s_m: Realteil der Wandimpedanz.
    """

    masse_kg_m2: float
    resonanz_hz: float = 0.0
    reibung_pa_s_m: float = 0.0

    def __post_init__(self):
        if self.masse_kg_m2 <= 0 or self.resonanz_hz < 0 or self.reibung_pa_s_m < 0:
            raise ValueError("Masse muss groesser 0 sein, Resonanz und Reibung nicht negativ")

    def impedanz_pa_s_m(self, frequenz_hz) -> np.ndarray:
        """Wandimpedanz (Druck durch Schnelle in die Wand, Zeitfaktor exp(+j*omega*t))."""
        f = np.asarray(frequenz_hz, dtype=float)
        blind = 2 * np.pi * self.masse_kg_m2 * (f - self.resonanz_hz**2 / f)
        return self.reibung_pa_s_m + 1j * blind


@dataclass(frozen=True)
class Material:
    """Absorptions- und Streugrad (0..1), als Zahl oder als ein Wert je Terzband (28).

    schwinger: nur in der FDTD wirksam; der Absorptionsgrad gilt fuer die Wand als Ganzes.
    eintrag: Herkunft aus der Materialdatenbank, ohne Einfluss auf die Rechnung.
    """

    name: str
    absorptionsgrad: float | Sequence[float]
    streugrad: float | Sequence[float] = 0.0
    schwinger: Schwinger | None = None
    eintrag: "Eintrag | None" = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        for wert in (self.absorptionsgrad, self.streugrad):
            feld = np.asarray(wert, dtype=float)
            if feld.shape not in ((), (len(TERZ_MITTENFREQUENZEN),)):
                raise ValueError("Grad muss eine Zahl oder ein Wert je Terzband sein")
            if not np.all((feld >= 0) & (feld <= 1)):
                raise ValueError("Absorptions- und Streugrad muessen zwischen 0 und 1 liegen")


@dataclass(frozen=True, eq=False)
class Polygon:
    """Ebene Raumflaeche, auch konkav, ohne Loecher."""

    ecken_m: np.ndarray
    material: Material
    name: str = ""
    normale: np.ndarray = field(init=False)
    flaeche_m2: float = field(init=False)
    _achsen: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        ecken = np.array(self.ecken_m, dtype=float)
        if ecken.ndim != 2 or ecken.shape[0] < 3 or ecken.shape[1] != 3:
            raise ValueError("Polygon braucht mindestens 3 Eckpunkte mit je 3 Koordinaten")
        lokal = ecken - ecken[0]
        # Doppelter Flaechenvektor (Newell), gilt auch fuer konkave Polygone
        vektor = np.cross(lokal, np.roll(lokal, -1, axis=0)).sum(axis=0)
        betrag = np.linalg.norm(vektor)
        if betrag < 1e-9:
            raise ValueError(f"Polygon '{self.name}' hat keine Flaeche")
        normale = vektor / betrag
        if np.max(np.abs(lokal @ normale)) > EBENHEIT_M:
            raise ValueError(f"Polygon '{self.name}' ist nicht eben")
        u = np.cross(normale, np.eye(3)[np.argmin(np.abs(normale))])
        u /= np.linalg.norm(u)
        object.__setattr__(self, "ecken_m", ecken)
        object.__setattr__(self, "normale", normale)
        object.__setattr__(self, "flaeche_m2", float(betrag / 2))
        object.__setattr__(self, "_achsen", np.stack([u, np.cross(normale, u)], axis=1))

    def abstand_m(self, punkte_m) -> np.ndarray:
        """Abstand zur Ebene, positiv auf der Innenseite."""
        return (np.asarray(punkte_m) - self.ecken_m[0]) @ self.normale

    def enthaelt(self, punkte_m: np.ndarray) -> np.ndarray:
        """Ob Punkte der Ebene, Form (P, 3), im Polygon oder auf seinem Rand liegen."""
        innen, randabstand = self._lage(punkte_m)
        return innen | (randabstand <= EPS_RAND_M)

    def entfernung_m(self, punkte_m: np.ndarray) -> np.ndarray:
        """Kuerzeste Entfernung der Punkte (P, 3) zum Polygon selbst (nicht zur Ebene)."""
        innen, randabstand = self._lage(punkte_m)
        return np.hypot(self.abstand_m(punkte_m), np.where(innen, 0.0, randabstand))

    def _lage(self, punkte_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Ob die Projektion auf die Ebene im Polygon liegt, und ihr Abstand zum Rand in m."""
        x = ((punkte_m - self.ecken_m[0]) @ self._achsen)[:, None, :]
        a = (self.ecken_m - self.ecken_m[0]) @ self._achsen
        kante = np.roll(a, -1, axis=0) - a
        rel = x - a  # (P, E, 2)

        # Gerade-Ungerade-Regel: Strahl in Richtung der ersten Achse
        ueber_a, ueber_b = rel[..., 1] < 0, rel[..., 1] < kante[:, 1]
        kreuz = kante[:, 0] * rel[..., 1] - kante[:, 1] * rel[..., 0]
        schnitt = (ueber_a != ueber_b) & ((kreuz > 0) == (kante[:, 1] > 0))
        innen = np.count_nonzero(schnitt, axis=1) % 2 == 1

        laenge2 = np.maximum(np.sum(kante**2, axis=1), 1e-30)
        t = np.clip(np.sum(rel * kante, axis=2) / laenge2, 0, 1)
        return innen, np.linalg.norm(rel - t[..., None] * kante, axis=2).min(axis=1)


class Raum:
    """Sammlung von Polygonen; fuer Tests auch offen (z. B. eine einzelne Platte)."""

    def __init__(self, flaechen: Sequence[Polygon]):
        self.flaechen = tuple(flaechen)
        if not self.flaechen:
            raise ValueError("Raum braucht mindestens eine Flaeche")
        self._normalen = np.array([f.normale for f in self.flaechen])
        self._versatz = np.array([f.normale @ f.ecken_m[0] for f in self.flaechen])
        # Achsparallele Huellquader je Flaeche, mit Zugabe fuer Ebenheit und Rundung
        self._unten = np.array([f.ecken_m.min(axis=0) for f in self.flaechen]) - 2 * EBENHEIT_M
        self._oben = np.array([f.ecken_m.max(axis=0) for f in self.flaechen]) + 2 * EBENHEIT_M

    @property
    def volumen_m3(self) -> float:
        """Volumen nach dem Gaussschen Satz; nur fuer geschlossene Huellen gueltig."""
        ursprung = self.flaechen[0].ecken_m[0]
        return -sum(
            f.flaeche_m2 * f.normale @ (f.ecken_m[0] - ursprung) for f in self.flaechen
        ) / 3

    def pruefe(self) -> list[str]:
        """Fehler der Huelle als Klartext; leere Liste, wenn die Huelle in Ordnung ist.

        In einer geschlossenen Huelle mit einheitlichen Normalen kommt jede Kante in beiden
        Richtungen gleich oft vor: einmal, oder mehrmals, wo sich Koerper laengs einer Kante
        beruehren. Stoesst eine Ecke mitten auf eine fremde Kante, gilt das als Luecke.
        Selbstdurchdringungen werden nicht erkannt.
        """
        ecken = gleiche_punkte(np.concatenate([f.ecken_m for f in self.flaechen]), FANG_M)
        kanten: Counter = Counter()
        gesehen: dict[frozenset, int] = {}
        fehler = []
        start = 0
        for nr, f in enumerate(self.flaechen):
            folge = ecken[start : start + len(f.ecken_m)].tolist()
            start += len(f.ecken_m)
            kanten.update(zip(folge, folge[1:] + folge[:1], strict=True))
            erste = gesehen.setdefault(frozenset(folge), nr)
            if erste != nr:
                fehler.append(f"Flaechen {erste} und {nr} sind doppelt")

        offen = sum(1 for a, b in kanten if (b, a) not in kanten)
        mehrfach = sum(1 for (a, b), n in kanten.items() if n > 1 and n != kanten.get((b, a), n))
        if offen:
            fehler.append(f"{offen} Kanten ohne passende Nachbarflaeche (Luecke oder Normale)")
        if mehrfach:
            fehler.append(f"{mehrfach} Kanten mehrfach in gleicher Richtung (Normale oder doppelt)")
        if not fehler and self.volumen_m3 <= 0:
            fehler.append("Normalen zeigen nach aussen")
        return fehler

    def enthaelt(self, punkte_m: np.ndarray) -> np.ndarray:
        """Ob Punkte (P, 3) im Raum liegen; nur fuer geschlossene Huellen gueltig.

        Zaehlt die Flaechen senkrecht ueber jedem Punkt. Punkte direkt auf einer Flaeche gelten
        als darueber liegend.
        """
        punkte_m = np.asarray(punkte_m, dtype=float)
        # Kleiner Versatz, damit keine Linie genau durch eine gemeinsame Kante zweier Flaechen geht
        xy = punkte_m[:, :2] + [1.234e-6, 2.718e-6]
        innen = np.zeros(len(punkte_m), dtype=bool)
        for f in self.flaechen:
            if abs(f.normale[2]) < 1e-9:
                continue
            unten, oben = f.ecken_m[:, :2].min(axis=0), f.ecken_m[:, :2].max(axis=0)
            nahe = np.flatnonzero(np.all((xy >= unten) & (xy <= oben), axis=1))
            z = f.ecken_m[0, 2] - (xy[nahe] - f.ecken_m[0, :2]) @ f.normale[:2] / f.normale[2]
            darueber = z > punkte_m[nahe, 2] + EPS_EBENE_M
            treffer = np.column_stack([xy[nahe], z])[darueber]
            innen[nahe[darueber][f.enthaelt(treffer)]] ^= True
        return innen

    def freie_sicht(self, von_m: np.ndarray, nach_m: np.ndarray) -> np.ndarray:
        """Ob die Strecken von (P, 3) nach (P, 3) keine Flaeche durchstossen.

        Flaechen sperren von beiden Seiten. Endpunkte auf einer Flaeche sperren nicht.
        """
        d_von = von_m @ self._normalen.T - self._versatz
        d_nach = nach_m @ self._normalen.T - self._versatz
        kandidat = ((d_von > EPS_EBENE_M) & (d_nach < -EPS_EBENE_M)) | (
            (d_von < -EPS_EBENE_M) & (d_nach > EPS_EBENE_M)
        )
        frei = np.ones(len(von_m), dtype=bool)
        for nr in np.flatnonzero(kandidat.any(axis=0)):
            p = np.flatnonzero(kandidat[:, nr] & frei)
            t = d_von[p, nr] / (d_von[p, nr] - d_nach[p, nr])
            treffer = von_m[p] + t[:, None] * (nach_m[p] - von_m[p])
            frei[p[self.flaechen[nr].enthaelt(treffer)]] = False
        return frei


def extrusion(grundriss_m, hoehe_m: float, materialien: Material | Sequence[Material]) -> Raum:
    """Raum aus einem Grundriss (E, 2), von oben gesehen gegen den Uhrzeigersinn.

    Flaechen: je Grundrisskante eine Wand, dann Boden und Decke. Ein Material fuer alle
    Flaechen oder eines je Flaeche in dieser Reihenfolge.
    """
    unten = np.column_stack([np.asarray(grundriss_m, dtype=float), np.zeros(len(grundriss_m))])
    oben = unten + [0, 0, hoehe_m]
    anzahl = len(unten)
    if isinstance(materialien, Material):
        materialien = [materialien] * (anzahl + 2)
    ecken = [
        np.array([unten[j], unten[i], oben[i], oben[j]])
        for i, j in ((i, (i + 1) % anzahl) for i in range(anzahl))
    ]
    ecken += [unten, oben[::-1]]
    namen = [f"Wand {i + 1}" for i in range(anzahl)] + ["Boden", "Decke"]
    raum = Raum([Polygon(e, m, n) for e, m, n in zip(ecken, materialien, namen, strict=True)])
    if raum.volumen_m3 <= 0:
        raise ValueError("Grundriss muss gegen den Uhrzeigersinn laufen, Hoehe groesser 0 sein")
    return raum


def quader(
    laenge_m: float, breite_m: float, hoehe_m: float, materialien: Material | Sequence[Material]
) -> Raum:
    """Quaderraum ab dem Ursprung; Flaechen: y=0, x=Laenge, y=Breite, x=0, Boden, Decke."""
    grundriss = [(0, 0), (laenge_m, 0), (laenge_m, breite_m), (0, breite_m)]
    return extrusion(grundriss, hoehe_m, materialien)
