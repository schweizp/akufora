# SPDX-License-Identifier: GPL-3.0-or-later
"""Raumgeometrie aus ebenen Polygonen mit Materialien (Pflichtenheft F02, F03).

Koordinaten in m, z zeigt nach oben. Die Eckpunkte einer Flaeche laufen vom Rauminneren aus
gesehen gegen den Uhrzeigersinn, die Normale zeigt damit nach innen.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import TYPE_CHECKING

import numpy as np
from scipy.spatial import cKDTree

from raumakustik import kern
from raumakustik.baender import TERZ_MITTENFREQUENZEN

if TYPE_CHECKING:
    from raumakustik.beugung import Kanten
    from raumakustik.materialien import Eintrag

EBENHEIT_M = 1e-3  # zulaessige Abweichung der Eckpunkte von der Ebene
FANG_M = 1e-3  # Eckpunkte in diesem Abstand gelten als identisch
EPS_EBENE_M = 1e-6  # naeher an der Ebene gilt ein Punkt als auf ihr liegend
EPS_RAND_M = 1e-7  # Polygonrand zaehlt mit dieser Toleranz zur Flaeche
PAARE_JE_BLOCK = 100_000  # Punkte mal Kanten, die auf einmal gerechnet werden
STRAHLEN_JE_BLOCK = 20_000  # begrenzt den Speicherbedarf bei der Suche im Huellbaum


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
        x = (punkte_m - self.ecken_m[0]) @ self._achsen
        if len(x) * len(self.ecken_m) > PAARE_JE_BLOCK and len(self.ecken_m) > 8:
            return self._enthaelt_viele(x)
        innen = self._innen(x)
        innen[~innen] = self._randabstand_m(x[~innen]) <= EPS_RAND_M
        return innen

    def entfernung_m(self, punkte_m: np.ndarray) -> np.ndarray:
        """Kuerzeste Entfernung der Punkte (P, 3) zum Polygon selbst (nicht zur Ebene)."""
        x = (punkte_m - self.ecken_m[0]) @ self._achsen
        aussen = ~self._innen(x)
        rand = np.zeros(len(x))
        rand[aussen] = self._randabstand_m(x[aussen])
        return np.hypot(self.abstand_m(punkte_m), rand)

    def _kanten(self) -> tuple[np.ndarray, np.ndarray]:
        """Anfang und Richtung aller Kanten (E, 2) in der Ebene."""
        a = (self.ecken_m - self.ecken_m[0]) @ self._achsen
        return a, np.roll(a, -1, axis=0) - a

    def _bloecke(self, anzahl: int) -> list[slice]:
        """Punkte in Bloecken: Zwischenwerte je Punkt und Kante brauchen sonst zu viel Speicher."""
        block = max(1, PAARE_JE_BLOCK // len(self.ecken_m))
        return [slice(i, i + block) for i in range(0, anzahl, block)]

    def _innen(self, x: np.ndarray) -> np.ndarray:
        """Ob Punkte (P, 2) der Ebene im Polygon liegen."""
        a, kante = self._kanten()
        innen = np.empty(len(x), dtype=bool)
        for teil in self._bloecke(len(x)):
            innen[teil] = np.count_nonzero(_kreuzt(x[teil, None] - a, kante), axis=1) % 2 == 1
        return innen

    def _randabstand_m(self, x: np.ndarray) -> np.ndarray:
        a, kante = self._kanten()
        abstand = np.empty(len(x))
        for teil in self._bloecke(len(x)):
            abstand[teil] = _kantenabstand_m(x[teil, None] - a, kante).min(axis=1)
        return abstand

    def _enthaelt_viele(self, x: np.ndarray) -> np.ndarray:
        """Wie `enthaelt`, aber je Kante nur mit den Punkten auf ihrer Hoehe."""
        folge = np.argsort(x[:, 1])
        x = x[folge]
        a, kante = self._kanten()
        hoehen = np.sort([a[:, 1], a[:, 1] + kante[:, 1]], axis=0) + [[-1e-6], [1e-6]]
        innen, rand = np.zeros((2, len(x)), dtype=bool)
        for nr, (von, bis) in enumerate(np.searchsorted(x[:, 1], hoehen).T):
            rel = x[von:bis] - a[nr]
            innen[von:bis] ^= _kreuzt(rel, kante[nr])
            rand[von:bis] |= _kantenabstand_m(rel, kante[nr]) <= EPS_RAND_M
        ergebnis = np.empty(len(x), dtype=bool)
        ergebnis[folge] = innen | rand
        return ergebnis


def _kreuzt(rel: np.ndarray, kante: np.ndarray) -> np.ndarray:
    """Ob der Strahl in Richtung der ersten Achse die Kante schneidet (Gerade-Ungerade-Regel).

    rel: Punkte (..., 2) relativ zum Anfang der Kante.
    """
    ueber_a, ueber_b = rel[..., 1] < 0, rel[..., 1] < kante[..., 1]
    kreuz = kante[..., 0] * rel[..., 1] - kante[..., 1] * rel[..., 0]
    return (ueber_a != ueber_b) & ((kreuz > 0) == (kante[..., 1] > 0))


def _kantenabstand_m(rel: np.ndarray, kante: np.ndarray) -> np.ndarray:
    laenge2 = np.maximum(np.sum(kante**2, axis=-1), 1e-30)
    t = np.clip(np.sum(rel * kante, axis=-1) / laenge2, 0, 1)
    return np.linalg.norm(rel - t[..., None] * kante, axis=-1)


class Huellbaum:
    """Baum aus achsparallelen Quadern: findet schnell, welche davon ein Strahl durchlaeuft."""

    BREITE = 4  # Kinder je Knoten

    def __init__(self, unten: np.ndarray, oben: np.ndarray):
        """unten, oben: Ecken der Quader, Form (F, 3)."""
        groesse = np.max(oben - unten, axis=1)
        raum = np.max(oben.max(axis=0) - unten.min(axis=0))
        # Grosse Quader (Boden, Waende) blaehen jeden Knoten auf und stehen deshalb fuer sich
        gross = groesse > raum / 4
        if np.count_nonzero(~gross) <= 4 * self.BREITE:
            gross[:] = True
        self.teile = []
        for nummern in (np.flatnonzero(gross), np.flatnonzero(~gross)):
            if not len(nummern):
                continue
            if not gross[nummern[0]]:
                nummern = nummern[self._ordne((unten + oben)[nummern])]
            stufen = [(unten[nummern].T, oben[nummern].T)]
            while not gross[nummern[0]] and stufen[-1][0].shape[1] > 2 * self.BREITE:
                erste = np.arange(0, stufen[-1][0].shape[1], self.BREITE)
                u, o = stufen[-1]
                stufen.append(
                    (np.minimum.reduceat(u, erste, axis=1), np.maximum.reduceat(o, erste, axis=1))
                )
            self.teile.append((nummern, stufen))

    def _ordne(self, orte: np.ndarray) -> np.ndarray:
        """Reihenfolge, in der je BREITE^k aufeinanderfolgende Quader nahe beieinander liegen."""
        ergebnis = []
        stapel = [np.arange(len(orte))]
        while stapel:
            teil = stapel.pop()
            if len(teil) <= self.BREITE:
                ergebnis.append(teil)
                continue
            block = self.BREITE
            while block * self.BREITE < len(teil):
                block *= self.BREITE
            links = max(1, round(len(teil) / 2 / block)) * block
            achse = np.argmax(np.ptp(orte[teil], axis=0))
            teil = teil[np.argsort(orte[teil, achse], kind="stable")]
            stapel += [teil[links:], teil[:links]]
        return np.concatenate(ergebnis)

    def kandidaten(self, ort, richtung, weite) -> tuple[np.ndarray, np.ndarray]:
        """Alle Paare (Strahl, Quader), die sich zwischen 0 und weite * richtung beruehren.

        ort, richtung: (N, 3), richtung beliebig lang. weite: Zahl oder (N,).
        """
        weite = np.broadcast_to(weite, len(ort))
        ort = ort.T
        kehrwert = 1 / np.where(np.abs(richtung) < 1e-30, 1e-30, richtung).T
        strahlen, quader = [], []
        for nummern, stufen in self.teile:
            # Oberste Stufe: alle Strahlen gegen alle Knoten, danach nur noch die Kinder der Treffer
            unten, oben = (x[:, None] for x in stufen[-1])
            strahl, knoten = np.nonzero(
                self._trifft(unten, oben, ort[..., None], kehrwert[..., None], weite[:, None])
            )
            for unten, oben in stufen[-2::-1]:
                knoten = (knoten[:, None] * self.BREITE + np.arange(self.BREITE)).ravel()
                strahl = np.repeat(strahl, self.BREITE)
                gibt_es = knoten < unten.shape[1]
                strahl, knoten = strahl[gibt_es], knoten[gibt_es]
                treffer = self._trifft(
                    unten[:, knoten], oben[:, knoten], ort[:, strahl], kehrwert[:, strahl],
                    weite[strahl],
                )  # fmt: skip
                strahl, knoten = strahl[treffer], knoten[treffer]
            strahlen.append(strahl)
            quader.append(nummern[knoten])
        return np.concatenate(strahlen), np.concatenate(quader)

    @staticmethod
    def _trifft(unten, oben, ort, kehrwert, weite) -> np.ndarray:
        """Schnitt von Strahl und Quader; erste Achse der Felder: x, y, z."""
        ein, aus = 0.0, weite
        for u, o, x, k in zip(unten, oben, ort, kehrwert, strict=True):
            a, b = (u - x) * k, (o - x) * k
            ein, aus = np.maximum(ein, np.minimum(a, b)), np.minimum(aus, np.maximum(a, b))
        return ein <= aus


class _Kantentafel:
    """Punkt-in-Polygon-Pruefung fuer beliebige Paare aus Punkt und Flaeche.

    Jede Flaeche ist laengs ihrer zweiten Achse an allen Ecken in Streifen geteilt. Geprueft werden
    nur die Kanten, die im Streifen des Punkts liegen.
    """

    RAND_M = 1e-6  # Zugabe der Streifen, groesser als EPS_RAND_M

    def __init__(self, flaechen):
        self.anfang = np.array([f.ecken_m[0] for f in flaechen])
        self.achsen = np.array([f._achsen for f in flaechen])
        kanten = [f._kanten() for f in flaechen]
        # Schluessel: Nummer der Flaeche * abstand + Lage laengs der zweiten Achse
        self.abstand = 4 * max(np.abs(a).max() for a, _ in kanten) + 1
        grenzen, je_streifen, liste, versatz = [], [], [], 0
        for nr, (a, kante) in enumerate(kanten):
            v = np.unique(a[:, 1])
            v[0], v[-1] = v[0] - self.RAND_M, v[-1] + self.RAND_M
            unten = np.minimum(a[:, 1], a[:, 1] + kante[:, 1]) - 2 * self.RAND_M
            oben = np.maximum(a[:, 1], a[:, 1] + kante[:, 1]) + 2 * self.RAND_M
            streifen, k = np.nonzero((unten < v[1:, None]) & (oben > v[:-1, None]))
            grenzen.append(nr * self.abstand + v)
            # Hinter der letzten Grenze: leerer Streifen
            je_streifen.append(np.bincount(streifen, minlength=len(v)))
            liste.append(k + versatz)
            versatz += len(a)
        self.grenzen = np.concatenate(grenzen)
        self.zahl = np.concatenate(je_streifen)
        self.erste = np.cumsum(self.zahl) - self.zahl
        liste = np.concatenate(liste)
        self.a = np.concatenate([a for a, _ in kanten])[liste]
        self.kante = np.concatenate([k for _, k in kanten])[liste]

    def enthaelt(self, nummer: np.ndarray, punkte_m: np.ndarray) -> np.ndarray:
        """Je Paar aus Flaeche und Punkt ihrer Ebene dasselbe wie `Polygon.enthaelt`."""
        ergebnis = np.empty(len(nummer), dtype=bool)
        for i in range(0, len(nummer), PAARE_JE_BLOCK):
            teil = slice(i, i + PAARE_JE_BLOCK)
            ergebnis[teil] = self._block(nummer[teil], punkte_m[teil])
        return ergebnis

    def _block(self, nummer, punkte_m) -> np.ndarray:
        rel = punkte_m - self.anfang[nummer]
        x = np.einsum("ni,nij->nj", rel, self.achsen[nummer])
        innerhalb = np.abs(x[:, 1]) < self.abstand / 2
        schluessel = nummer * self.abstand + x[:, 1]
        streifen = np.maximum(np.searchsorted(self.grenzen, schluessel, side="right") - 1, 0)
        zahl = np.where(innerhalb, self.zahl[streifen], 0)
        paar = np.repeat(np.arange(len(nummer)), zahl)
        kante = np.arange(len(paar)) + np.repeat(
            self.erste[streifen] - np.cumsum(zahl) + zahl, zahl
        )
        rel, kante = x[paar] - self.a[kante], self.kante[kante]
        innen = np.bincount(paar[_kreuzt(rel, kante)], minlength=len(nummer)) % 2 == 1
        innen[paar[_kantenabstand_m(rel, kante) <= EPS_RAND_M]] = True
        return innen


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

    @cached_property
    def _baum(self) -> Huellbaum:
        return Huellbaum(self._unten, self._oben)

    @cached_property
    def _kern(self):
        """Derselbe Raum im Rechenkern (C++), None ohne ihn."""
        return kern.modul and kern.modul.Raum([f.ecken_m for f in self.flaechen])

    @cached_property
    def _tafel(self):
        """Hat die Methode enthaelt(nummer, punkte_m), siehe `_Kantentafel`."""
        return self._kern or _Kantentafel(self.flaechen)

    def __getstate__(self) -> dict:
        # Der Kern laesst sich nicht an andere Prozesse schicken, dort entsteht er neu
        return {k: v for k, v in self.__dict__.items() if k not in ("_kern", "_tafel")}

    @cached_property
    def _ebenen(self) -> np.ndarray:
        from raumakustik.beugung import finde_ebenen

        return finde_ebenen(self)

    @cached_property
    def _beugungskanten(self) -> "Kanten":
        from raumakustik.beugung import finde_kanten

        return finde_kanten(self)

    @property
    def volumen_m3(self) -> float:
        """Volumen nach dem Gaussschen Satz; nur fuer geschlossene Huellen gueltig."""
        ursprung = self.flaechen[0].ecken_m[0]
        return -sum(f.flaeche_m2 * f.normale @ (f.ecken_m[0] - ursprung) for f in self.flaechen) / 3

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
        if self._kern:
            return self._kern.freie_sicht(von_m, nach_m)
        frei = np.ones(len(von_m), dtype=bool)
        for i in range(0, len(von_m), STRAHLEN_JE_BLOCK):
            von, nach = von_m[i : i + STRAHLEN_JE_BLOCK], nach_m[i : i + STRAHLEN_JE_BLOCK]
            paar, nr = self._baum.kandidaten(von, nach - von, 1.0)
            n, versatz = self._normalen[nr], self._versatz[nr]
            d_von = np.einsum("ij,ij->i", von[paar], n) - versatz
            d_nach = np.einsum("ij,ij->i", nach[paar], n) - versatz
            durch = np.flatnonzero(
                ((d_von > EPS_EBENE_M) & (d_nach < -EPS_EBENE_M))
                | ((d_von < -EPS_EBENE_M) & (d_nach > EPS_EBENE_M))
            )
            paar, nr, d_von, d_nach = paar[durch], nr[durch], d_von[durch], d_nach[durch]
            t = d_von / (d_von - d_nach)
            treffer = von[paar] + t[:, None] * (nach[paar] - von[paar])
            frei[i + paar[self._tafel.enthaelt(nr, treffer)]] = False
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
