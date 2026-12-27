# SPDX-License-Identifier: GPL-3.0-or-later
"""Beugung an Kanten mit der Uniform Theory of Diffraction (UTD).

Ersetzt den Direktschall an Plaetzen, die eine Quelle nicht sehen, und ergaenzt ihn knapp neben der
Schattengrenze. Dort heben sich die Spruenge beider auf. Ebenso ersetzt sie verdeckte Reflexionen:
Der Schall darf vor und nach der Beugung an je einer Flaeche reflektieren. Dafuer werden Quelle und
Platz an der Flaeche gespiegelt. Beruecksichtigt sind Wege ueber
eine Kante und ueber zwei parallele Kanten derselben Ebene, etwa eine dicke Bruestung oder ein
eckiger Pfeiler. Annahmen: Die Kante ist so gerade und lang, dass der kuerzeste Weg auf ihr liegt;
die Flaechen sind schallhart; die Quelle strahlt nahe der Kante ueberall gleich ab. Es fehlen
Beugung zwischen weiteren Reflexionen und runde Hindernisse.

Beugungskoeffizient: R. G. Kouyoumjian, P. H. Pathak, Proc. IEEE 62 (1974), 1448-1461. Fuer
schallharte Flaechen gilt der Fall der elektrischen Feldstaerke senkrecht zur Kante.
Zwei Kanten: A. D. Pierce, J. Acoust. Soc. Am. 55 (1974), 941-955.
"""

import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.special import modfresnelm

from akufora import kern
from akufora.direktschall import Quelle, _anteil
from akufora.luft import Luft

if TYPE_CHECKING:
    from akufora.geometrie import Raum

LAGE_M = 1e-3  # so weit duerfen zwei Kanten auseinander liegen, die als dieselbe gelten
KNICK_MIN = np.radians(1.0)  # flachere Kanten zaehlen als eben
ABSTAND_M = 1e-4  # so weit vor der Kante wird die Sicht geprueft, damit ihre Flaechen nicht sperren
DICK = 1.0  # Kantenabstand mal Wellenzahl, ab dem zwei Kanten getrennt wirken
# Neben dem Schatten: Umweg in halben Wellenlaengen, zwischen denen die Beugung ausgeblendet wird,
# und in m, damit tiefe Frequenzen nicht alle Kanten des Raums erfassen
AUSBLENDEN, AUSBLENDEN_M = (0.5, 2.0), (0.5, 1.0)
WEGE_MAX = 4  # je Platz und Quelle, die staerksten
REFLEXIONEN_MAX = 8  # ebenso fuer Wege, die ausser der Beugung Reflexionen enthalten
STUETZEN_M = 0.25  # Raster auf den Kanten fuer die Vorauswahl der beschallten
PLAETZE_JE_ZELLE = 64
PAARE_JE_BLOCK, WEGE_JE_BLOCK = 500_000, 50_000


@dataclass(frozen=True, eq=False)
class Kanten:
    """Kanten, die in den Raum ragen, Form (K, 3) bzw. (K,).

    Ihr Winkel zaehlt von der ersten Flaeche (Richtung `flaeche`) ueber ihre `normale` bis zur
    zweiten Flaeche bei `oeffnung` (ueber pi, im Bogenmass).
    """

    anfang_m: np.ndarray
    richtung: np.ndarray
    laenge_m: np.ndarray
    flaeche: np.ndarray
    normale: np.ndarray
    oeffnung: np.ndarray
    ebenen: np.ndarray  # (K, 2), Nummern der Ebenen beider Flaechen

    @property
    def aussen(self) -> np.ndarray:
        """Richtung mitten in den freien Raum, (K, 3)."""
        halb = self.oeffnung[:, None] / 2
        return np.cos(halb) * self.flaeche + np.sin(halb) * self.normale

    def winkel(self, nr: np.ndarray, vektor: np.ndarray) -> np.ndarray:
        """Winkel der Vektoren (N, 3) um die Kanten nr, 0 bis 2 pi."""
        x = np.einsum("ij,ij->i", vektor, self.flaeche[nr])
        y = np.einsum("ij,ij->i", vektor, self.normale[nr])
        winkel = np.arctan2(y, x)
        return np.where(winkel < -1e-9, winkel + 2 * np.pi, np.maximum(winkel, 0))


@dataclass(frozen=True, eq=False)
class Beugungswege:
    """Wege einer Quelle, je Zeile einer.

    punkt: Nummer des Hoerplatzes.
    vor, nach: Flaeche, an der der Schall vor der ersten und nach der letzten Kante reflektiert,
        sonst -1; ihr Reflexionsfaktor fehlt in `faktor`.
    orte_m: Beugungspunkte (N, 2, 3), bei einer Kante beide gleich.
    faktor: Schalldruck am Platz durch Schalldruck am ersten Beugungspunkt, ohne Luftdaempfung und
        ohne Phase der Laufzeit, (N, F).
    rest_m: Weglaenge ab dem ersten Beugungspunkt.
    """

    punkt: np.ndarray
    vor: np.ndarray
    nach: np.ndarray
    orte_m: np.ndarray
    zweifach: np.ndarray
    faktor: np.ndarray
    rest_m: np.ndarray


@dataclass(frozen=True, eq=False)
class Beugung:
    """Je Hoerplatz ein gebeugter Weg derselben Quelle ueber dieselben Flaechen.

    folge: Flaechen, an denen der Schall reflektiert; die ersten `vorher` davon vor der Beugung.
    sichtbar: ob es an diesem Platz einen solchen Weg gibt, (P,).
    """

    folge: tuple[int, ...]
    vorher: int
    sichtbar: np.ndarray
    orte_m: np.ndarray  # Beugungspunkte (P, 2, 3)
    zweifach: np.ndarray
    position_m: np.ndarray  # Orte (P, 3), von denen der Schall an den Plaetzen eintrifft

    @property
    def schluessel(self) -> tuple:
        """Wie die Reflexion ueber dieselben Flaechen: Beide wirken phasenrichtig zusammen."""
        return self.folge

    def weg_m(self, quelle: Quelle, punkte_m: np.ndarray, p: int, raum: "Raum") -> np.ndarray:
        """Eckpunkte des Wegs zum Platz p ab der Quelle, (E, 3)."""
        orte = self.orte_m[p] if self.zweifach[p] else self.orte_m[p, :1]
        start, ziel = np.asarray(quelle.position_m, dtype=float), punkte_m[p]
        vor = [_reflexionspunkt(raum, nr, start, orte[0]) for nr in self.folge[: self.vorher]]
        nach = [_reflexionspunkt(raum, nr, orte[-1], ziel) for nr in self.folge[self.vorher :]]
        return np.vstack([start, *vor, orte, *nach, ziel])


def _reflexionspunkt(raum: "Raum", nr, von: np.ndarray, nach: np.ndarray) -> np.ndarray:
    """Wo der Weg von (..., 3) nach (..., 3) die Ebene der Flaechen nr beruehrt."""
    n, versatz = raum._normalen[nr], raum._versatz[nr]
    a, b = np.sum(von * n, axis=-1) - versatz, np.sum(nach * n, axis=-1) - versatz
    return von + (a / np.maximum(a + b, 1e-30))[..., None] * (nach - von - 2 * b[..., None] * n)


def _spiegle(raum: "Raum", nr: np.ndarray, orte: np.ndarray) -> np.ndarray:
    """Orte (N, 3), gespiegelt an den Ebenen der Flaechen nr; -1 laesst sie stehen."""
    n = raum._normalen[nr]
    abstand = np.einsum("ij,ij->i", orte, n) - raum._versatz[nr]
    return orte - 2 * np.where(nr >= 0, abstand, 0)[:, None] * n


def gebeugter_schall(
    quelle: Quelle,
    punkte: np.ndarray,
    raum: "Raum",
    sicht: dict[tuple[int, ...], np.ndarray],
    f: np.ndarray,
    luft: Luft,
    reflexion: np.ndarray,
    ordnung: int = 0,
    nur_schatten: bool = False,
) -> list[tuple[Beugung, np.ndarray, np.ndarray]]:
    """Die staerksten Wege zu den Plaetzen: Weg, Amplitude (P, F), Ankunftszeit (P,).

    sicht: je Folge von Flaechen, welche Plaetze den Schall darueber ohne Beugung hoeren, (P,); die
        leere Folge ist der Direktschall. nur_schatten: diese Plaetze auslassen.
    reflexion: Reflexionsfaktor des Schalldrucks je Flaeche, (S, F). ordnung: siehe `beugungswege`.
    Amplitude wie bei `direktschall._anteil`, ohne die Filter der Quelle.
    """
    c = luft.schallgeschwindigkeit_m_s
    wege = beugungswege(
        raum, quelle.position_m, punkte, 2 * np.pi * f / c, sicht, ordnung, nur_schatten
    )
    if not len(wege.punkt):
        return []
    # Gespiegelt verlaesst der Schall die Quelle in der Richtung des Reflexionspunkts
    druck, zeit = _anteil(quelle, _spiegle(raum, wege.vor, wege.orte_m[:, 0]), f, luft)
    druck = druck * wege.faktor * 10 ** (-np.outer(wege.rest_m, luft.daempfung_db_m(f)) / 20)
    for nr in wege.vor, wege.nach:
        druck *= np.where(nr[:, None] >= 0, reflexion[nr], 1.0)
    zeit = zeit + wege.rest_m / c

    # Direkte und reflektierte Wege je Platz fuer sich begrenzen
    reflektiert = np.maximum(wege.vor, wege.nach) >= 0
    staerke = np.sum(np.abs(druck) ** 2, axis=1)
    wahl = np.zeros(len(staerke), dtype=bool)
    for art, hoechstens in (~reflektiert, WEGE_MAX), (reflektiert, REFLEXIONEN_MAX):
        art = np.flatnonzero(art & (staerke > 0))
        art = art[np.lexsort((-staerke[art], wege.punkt[art]))]
        wahl[art[_rang(wege.punkt[art]) < hoechstens]] = True
    wahl = np.flatnonzero(wahl)
    wahl = wahl[np.lexsort((zeit[wahl], wege.punkt[wahl], wege.nach[wahl], wege.vor[wahl]))]
    gruppe = np.column_stack([wege.vor, wege.nach])[wahl]
    folgen, nummer = np.unique(gruppe, axis=0, return_inverse=True)
    rang = _rang(np.ravel(nummer) * len(punkte) + wege.punkt[wahl])
    von = _spiegle(raum, wege.nach, wege.orte_m[:, 1])
    ergebnis = []
    for i, n in np.unique(np.column_stack([np.ravel(nummer), rang]), axis=0):
        teil = wahl[(np.ravel(nummer) == i) & (rang == n)]
        p = wege.punkt[teil]
        sichtbar, zweifach = np.zeros((2, len(punkte)), dtype=bool)
        orte, position = np.zeros((len(punkte), 2, 3)), np.zeros((len(punkte), 3))
        amplitude, ankunft = np.zeros((len(punkte), len(f)), dtype=complex), np.zeros(len(punkte))
        sichtbar[p], zweifach[p], orte[p] = True, wege.zweifach[teil], wege.orte_m[teil]
        position[p], amplitude[p], ankunft[p] = von[teil], druck[teil], zeit[teil]
        folge = tuple(int(nr) for nr in folgen[i] if nr >= 0)
        vorher = int(folgen[i, 0] >= 0)
        weg = Beugung(folge, vorher, sichtbar, orte, zweifach, position)
        ergebnis.append((weg, amplitude, ankunft))
    return ergebnis


def _rang(sortiert: np.ndarray) -> np.ndarray:
    """Laufende Nummer innerhalb gleicher Werte eines sortierten Felds."""
    return np.arange(len(sortiert)) - np.searchsorted(sortiert, sortiert)


def finde_kanten(raum: "Raum") -> Kanten:
    """Alle Kanten mit mehr als 180 Grad freiem Winkel; Flaechen in einer Ebene bilden keine."""
    anfang, ende, nr = [], [], []
    for i, f in enumerate(raum.flaechen):
        anfang.append(f.ecken_m)
        ende.append(np.roll(f.ecken_m, -1, axis=0))
        nr += [i] * len(f.ecken_m)
    a, b, nr = np.concatenate(anfang), np.concatenate(ende), np.array(nr)
    laenge = np.linalg.norm(b - a, axis=1)
    lang = laenge > 10 * LAGE_M
    a, b, nr, laenge = a[lang], b[lang], nr[lang], laenge[lang]
    t = (b - a) / laenge[:, None]
    normale = raum._normalen[nr]
    einwaerts = np.cross(normale, t)
    if raum._kern:
        paar, werte = kern.modul.finde_kantenpaare(a, b, normale)
        zeilen = np.column_stack([paar, werte])
    else:
        zeilen = _kantenpaare(a, b, t, laenge, normale, einwaerts)
    if not len(zeilen):
        leer = np.empty((0, 3))
        return Kanten(leer, leer, np.empty(0), leer, leer, np.empty(0), np.empty((0, 2), int))
    i, k, von, weite, w = np.array(zeilen).T
    i, k = i.astype(int), k.astype(int)
    return Kanten(
        a[i] + von[:, None] * t[i], t[i], weite, einwaerts[i], normale[i], w,
        raum._ebenen[np.column_stack([nr[i], nr[k]])],
    )  # fmt: skip


def _kantenpaare(a, b, t, laenge, normale, einwaerts) -> list[tuple]:
    """Je Paar von Strecken a bis b mit freiem Winkel ueber 180 Grad: beide Nummern, Anfang und
    Laenge des gemeinsamen Stuecks, Winkel."""
    zeilen = []
    for i in range(len(a)):
        # Kanten auf derselben Geraden in Gegenrichtung
        rel_a, rel_b = a - a[i], b - a[i]
        x_a, x_b = rel_a @ t[i], rel_b @ t[i]
        quer = np.linalg.norm(rel_a - x_a[:, None] * t[i], axis=1)
        quer = np.maximum(quer, np.linalg.norm(rel_b - x_b[:, None] * t[i], axis=1))
        von, bis = np.maximum(x_b, 0), np.minimum(x_a, laenge[i])
        j = np.flatnonzero((quer < LAGE_M) & (x_a > x_b) & (bis - von > 10 * LAGE_M))
        if not len(j):
            continue
        winkel = np.arctan2(einwaerts[j] @ normale[i], einwaerts[j] @ einwaerts[i])
        winkel = np.where(winkel <= KNICK_MIN, winkel + 2 * np.pi, winkel)
        for k, w in zip(j, winkel, strict=True):
            # Beruehren sich Koerper laengs der Kante, zaehlt der naechste Nachbar
            ueberlappt = (von[j] < bis[k] - LAGE_M) & (bis[j] > von[k] + LAGE_M)
            if i < k and w > np.pi + KNICK_MIN and w <= winkel[ueberlappt].min() + 1e-9:
                zeilen.append((i, k, von[k], bis[k] - von[k], w))
    return zeilen


def finde_ebenen(raum: "Raum") -> np.ndarray:
    """Je Flaeche eine Nummer, gleich fuer Flaechen derselben Ebene und Seite."""
    ergebnis = np.arange(len(raum.flaechen))
    for i in range(len(ergebnis)):
        if ergebnis[i] == i:
            gleich = np.abs(raum._versatz - raum._versatz[i]) < LAGE_M
            gleich &= raum._normalen @ raum._normalen[i] > 1 - 1e-9
            ergebnis[gleich & (ergebnis == np.arange(len(ergebnis)))] = i
    return ergebnis


def _uebergang(x: np.ndarray) -> np.ndarray:
    """Uebergangsfunktion F(x) von Kouyoumjian und Pathak, geht fuer grosse x gegen 1."""
    wurzel = np.sqrt(x)
    return 2j * wurzel * np.exp(1j * x) * modfresnelm(wurzel)[0]


def beugungskoeffizient(
    oeffnung: np.ndarray, ein: np.ndarray, aus: np.ndarray, laenge_m: np.ndarray,
    sinus: np.ndarray, k: np.ndarray, spiegel: np.ndarray | float = 1.0,
) -> np.ndarray:  # fmt: skip
    """UTD-Koeffizient eines schallharten Keils in sqrt(m), Form (N, F), Zeitfaktor exp(j w t).

    oeffnung, ein, aus: freier Winkel und Winkel zur Quelle und zum Platz ab der ersten Flaeche.
    laenge_m: Abstandsparameter L, bei einer Punktquelle s * s' / (s + s') * sinus^2.
    sinus: Sinus des Winkels zwischen Schallweg und Kante. k: Wellenzahlen (F,) in 1/m.
    spiegel: Gewicht der Anteile zur gespiegelten Quelle, (N,).
    """
    n = oeffnung / np.pi
    summe = 0
    for beta, gewicht in (aus - ein, np.ones(len(ein))), (aus + ein, spiegel * np.ones(len(ein))):
        for vorzeichen in (1, -1):
            umlauf = np.round((beta + vorzeichen * np.pi) / (2 * np.pi * n))
            a = 2 * np.cos((2 * np.pi * n * umlauf - beta) / 2) ** 2
            # Genau auf der Schattengrenze zaehlt der Grenzwert von der Schattenseite
            winkel = (np.pi + vorzeichen * beta) / (2 * n)
            kritisch = np.abs(np.sin(winkel)) < 1e-6
            winkel, a = winkel - 1e-6 * kritisch, np.where(kritisch, 2 * (n * 1e-6) ** 2, a)
            summe = (
                summe + _uebergang(np.outer(laenge_m * a, k)) * (gewicht / np.tan(winkel))[:, None]
            )
    vorfaktor = -np.exp(-0.25j * np.pi) / (2 * np.sqrt(2 * np.pi * k)) / (n * sinus)[:, None]
    return vorfaktor * summe


def beugungswege(
    raum: "Raum",
    quelle_m,
    punkte_m: np.ndarray,
    k: np.ndarray,
    sicht: dict[tuple[int, ...], np.ndarray] | np.ndarray | None = None,
    ordnung: int = 0,
    nur_schatten: bool = False,
) -> Beugungswege:
    """Freie Wege um Kanten zu den Punkten (P, 3).

    sicht: welche Punkte die Quelle sehen, (P,), oder dasselbe je Folge von Flaechen; ohne Angabe
        keiner. Dort zaehlen nur Kanten nahe dem ungebeugten Weg, und ihr Schall gehoert
        phasenrichtig dazu. nur_schatten: diese Punkte auslassen.
    ordnung: Zahl der Reflexionen, 0 bis 2: Ab 1 darf der Schall vor oder nach der Beugung an einer
        Flaeche reflektieren, ab 2 davor und danach.
    """
    s, kanten = np.asarray(quelle_m, dtype=float), raum._beugungskanten
    if sicht is None or isinstance(sicht, np.ndarray):
        sicht = {} if sicht is None else {(): sicht}
    # Eine Ebene kann aus vielen Flaechen bestehen, ihre Grenzen sind keine Schattengrenzen
    ebenen, zeilen = {}, [np.zeros(len(punkte_m), dtype=bool)]
    for folge, hoert in sicht.items():
        if len(folge) <= ordnung:
            nr = ebenen.setdefault(tuple(raum._ebenen[list(folge)].tolist()), len(zeilen))
            if nr == len(zeilen):
                zeilen.append(hoert)
            else:
                zeilen[nr] = zeilen[nr] | hoert
    zeilen, punkte_m = np.array(zeilen), np.asarray(punkte_m, dtype=float)
    teile = []
    if len(kanten.laenge_m) and len(punkte_m):

        def rechne(kandidaten):
            paare, punkt = kandidaten
            folgen, stelle = np.unique(paare[:, 2:], axis=0, return_inverse=True)
            nummer = [
                ebenen.get(tuple(raum._ebenen[nr] for nr in folge if nr >= 0), 0)
                for folge in folgen.tolist()
            ]
            hell = zeilen[np.array(nummer, dtype=int)[np.ravel(stelle)], punkt]
            if nur_schatten:
                paare, punkt, hell = paare[~hell], punkt[~hell], hell[~hell]
            return _faktoren(kanten, _freie_wege(raum, kanten, paare, s, punkte_m, punkt, hell), k)

        if raum._kern:
            wege = _im_kern(raum, kanten, s, punkte_m, ebenen, zeilen, ordnung, nur_schatten)
            teile = [_faktoren_im_kern(kanten, wege, k)] if len(wege.a) else []
        else:
            kandidaten = list(_kandidaten(raum, kanten, s, punkte_m, ordnung))
            with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
                teile = list(pool.map(rechne, kandidaten))
    if not teile:
        leer = np.empty(0, int)
        return Beugungswege(
            leer, leer, leer, np.empty((0, 2, 3)), np.empty(0, bool), np.empty((0, len(k))),
            np.empty(0),
        )  # fmt: skip
    return Beugungswege(*(np.concatenate(x) for x in zip(*teile, strict=True)))


@dataclass(frozen=True, eq=False)
class _FreieWege:
    """Wege, die kein Hindernis sperrt; in die Ebene abgewickelt, je Zeile einer."""

    a: np.ndarray  # erste Kante
    b: np.ndarray  # zweite Kante, sonst dieselbe
    vor: np.ndarray  # Flaeche der Reflexion davor, sonst -1
    nach: np.ndarray
    punkt: np.ndarray
    hell: np.ndarray  # ob der Platz den Schall auch ohne Beugung hoert
    orte_m: np.ndarray  # Beugungspunkte (N, 2, 3)
    quer_m: np.ndarray  # Quelle, Kante, Kante, Platz: Abstaende quer zu den Kanten (N, 3)
    laengs_m: np.ndarray  # und laengs von der Quelle zum Platz
    umweg_m: np.ndarray
    # Winkel der Quelle (ein) und des Platzes (aus) um beide Kanten. Bei zweien ist fuer ein2 und
    # aus1 der Nachbar gemeint; ein_hinten und aus_vorn gelten dann fuer Quelle und Platz selbst
    ein1: np.ndarray
    aus1: np.ndarray
    ein2: np.ndarray
    aus2: np.ndarray
    ein_hinten: np.ndarray
    aus_vorn: np.ndarray


def _im_kern(
    raum: "Raum", kanten: Kanten, s, punkte, ebenen: dict, zeilen, ordnung: int, nur_schatten: bool
) -> _FreieWege:
    """Wie `_kandidaten` und `_freie_wege` zusammen, im C++-Kern."""
    zellen = _zellen(punkte)
    nummern, werte = raum._kern.beugungswege(
        anfang_m=kanten.anfang_m, richtung=kanten.richtung, laenge_m=kanten.laenge_m,
        flaeche=kanten.flaeche, normale=kanten.normale, oeffnung=kanten.oeffnung,
        ebenen=kanten.ebenen, ebene_je_flaeche=raum._ebenen,
        paare=np.column_stack(_paare(kanten)), quelle_m=s[None], punkte_m=punkte,
        zellen=np.concatenate(zellen), zellgroesse=np.array([len(z) for z in zellen]),
        sicht_ebenen=np.array([(*e, -1, -1)[:2] for e in ebenen], dtype=int).reshape(-1, 2),
        hell=zeilen[list(ebenen.values())], ordnung=ordnung, nur_schatten=nur_schatten,
    )  # fmt: skip
    a, b, vor, nach, punkt, hell = nummern.T
    return _FreieWege(
        a, b, vor, nach, punkt, hell == 1, werte[:, :6].reshape(-1, 2, 3), werte[:, 6:9],
        *werte[:, 9:].T,
    )  # fmt: skip


def _kandidaten(raum: "Raum", kanten: Kanten, s, punkte, ordnung: int):
    """Bloecke aus (erste Kante, zweite Kante, Flaeche davor, Flaeche danach) und Platz.

    Der kuerzeste Weg liegt jeweils auf den Kanten; Hindernisse und Winkel sind noch offen.
    """
    e1, e2 = _paare(kanten)
    kante, vor = _beschallt(raum, kanten, s, ordnung)
    # Jede beschallte Kante mit allen Paaren, die mit ihr beginnen
    reihe = np.argsort(e1, kind="stable")
    von, bis = (np.searchsorted(e1[reihe], kante, side=x) for x in ("left", "right"))
    paar, nr = _reihen(von, bis)
    a, b, vor = e1[reihe[paar]], e2[reihe[paar]], vor[nr]

    # Ende der Wege: letzte Kante, Flaeche danach und Platz, nach Kante sortiert
    b2, nach, punkt = _enden(raum, kanten, np.unique(b), punkte, ordnung)
    t = kanten.richtung
    vektor = _spiegle(raum, nach, punkte[punkt]) - kanten.anfang_m[b2]
    z_ende = np.einsum("ij,ij->i", vektor, t[b2])
    r3 = np.linalg.norm(vektor - z_ende[:, None] * t[b2], axis=1)

    def abstand(vektor, t):
        laengs = np.einsum("ij,ij->i", vektor, t)
        return laengs, np.linalg.norm(vektor - laengs[:, None] * t, axis=1)

    z_s, r1 = abstand(_spiegle(raum, vor, s[None]) - kanten.anfang_m[a], t[a])
    z_2, r2 = abstand(kanten.anfang_m[b] - kanten.anfang_m[a], t[a])
    sinn = np.einsum("ij,ij->i", t[a], t[b])
    von, bis = np.searchsorted(b2, b), np.searchsorted(b2, b, side="right")
    if ordnung == 1:  # entweder davor oder danach; ohne Flaeche danach steht vorn
        ohne = np.searchsorted(b2 * 2 + (nach >= 0), b * 2, side="right")
        bis = np.where(vor >= 0, ohne, bis)
    block = np.cumsum(bis - von) // PAARE_JE_BLOCK
    for n in np.unique(block):
        teil = np.flatnonzero(block == n)
        ende, c = _reihen(von[teil], bis[teil])
        c = teil[c]
        # In die Ebene abgewickelt ist der kuerzeste Weg gerade
        weite = z_2[c] + sinn[c] * z_ende[ende] - z_s[c]
        gesamt = r1[c] + r2[c] + r3[ende]
        auf_1 = z_s[c] + weite * r1[c] / gesamt
        auf_2 = (z_s[c] + weite * (r1 + r2)[c] / gesamt - z_2[c]) * sinn[c]
        ok = (r1[c] > LAGE_M) & (r3[ende] > LAGE_M) & (auf_1 >= 0) & (auf_2 >= 0)
        ok &= (auf_1 < kanten.laenge_m[a[c]]) & (auf_2 < kanten.laenge_m[b[c]])
        c, ende = c[ok], ende[ok]
        paare = np.column_stack([a[c], b[c], vor[c], nach[ende]])
        for i in range(0, len(c), WEGE_JE_BLOCK):
            yield paare[i : i + WEGE_JE_BLOCK], punkt[ende[i : i + WEGE_JE_BLOCK]]


def _reihen(von: np.ndarray, bis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Alle Zahlen der Bereiche von..bis hintereinander, dazu die Nummer ihres Bereichs."""
    zahl = bis - von
    nr = np.repeat(np.arange(len(zahl)), zahl)
    return np.arange(len(nr)) + (von - np.cumsum(zahl) + zahl)[nr], nr


def _enden(raum: "Raum", kanten: Kanten, b, punkte, ordnung: int):
    """Kante, Flaeche danach (-1: keine) und Platz, sortiert nach Kante und Flaeche.

    Laesst Flaechen weg, auf denen der Reflexionspunkt nicht liegen kann: Zu jeder Stelle zwischen
    zwei Punkten liegt er im Quader um die Reflexionspunkte beider. Das gilt fuer Kanten ebenso wie
    fuer Quader um mehrere Plaetze.
    """
    direkt = np.full(len(punkte), -1), np.arange(len(punkte))
    if not ordnung:
        return np.repeat(b, len(punkte)), *(np.tile(x, len(b)) for x in direkt)
    normalen, versatz, unten, oben = raum._normalen, raum._versatz, raum._unten, raum._oben
    zellen = _zellen(punkte)
    groesse = np.array([len(z) for z in zellen])
    erste, reihe = np.cumsum(groesse) - groesse, np.concatenate(zellen)
    ecken = np.array(
        [
            [np.where(oben_, punkte[z].max(axis=0), punkte[z].min(axis=0)) for z in zellen]
            for oben_ in np.ndindex(2, 2, 2)
        ]
    )  # (8, Z, 3)
    h_ecken = np.einsum("fk,ezk->fez", normalen, ecken) - versatz[:, None, None]
    gespiegelt = ecken - 2 * h_ecken[..., None] * normalen[:, None, None]
    h_punkte = normalen @ punkte.T - versatz[:, None]

    def je_kante(b):
        enden = kanten.anfang_m[b] + np.outer([0, kanten.laenge_m[b]], kanten.richtung[b])
        h_enden = normalen @ enden.T - versatz[:, None]
        davor = np.flatnonzero(h_enden.max(axis=1) > LAGE_M)

        def trifft(nr, h, bild):
            """Je Zeile, bild: gespiegelte Orte (N, E, ..., 3), h: ihr Abstand von der Flaeche."""
            leer = (...,) + (None,) * (h.ndim - 1)
            kleinste, groesste = np.inf, -np.inf
            offen = np.any(h < 0, axis=1) | np.any(h_enden[nr] < 0, axis=1)[leer[:-1]]
            for ende, h_ende in zip(enden, h_enden.T, strict=True):
                h_ende = np.maximum(h_ende[nr][leer], 0)
                lage = h_ende / np.maximum(h_ende + h, 1e-30)
                ort = ende + lage[..., None] * (bild - ende)
                kleinste = np.minimum(kleinste, ort.min(axis=1))
                groesste = np.maximum(groesste, ort.max(axis=1))
            leer = (slice(None),) + (None,) * (h.ndim - 2)
            passt = np.all((kleinste <= oben[nr][leer]) & (groesste >= unten[nr][leer]), axis=-1)
            # Reicht etwas hinter die Flaeche, bleibt sie im Spiel
            return offen | passt

        i, z = np.nonzero(trifft(davor, h_ecken[davor], gespiegelt[davor]))
        i, zeile = _reihen(erste[z], erste[z] + groesse[z])[0], np.repeat(davor[i], groesse[z])
        platz = reihe[i]
        ok = h_punkte[zeile, platz] > LAGE_M
        zeile, platz = zeile[ok], platz[ok]
        h = h_punkte[zeile, platz]
        bild = punkte[platz] - 2 * h[:, None] * normalen[zeile]
        ok = trifft(zeile, h[:, None], bild[:, None])
        zeile, platz = zeile[ok], platz[ok]
        folge = np.argsort(zeile, kind="stable")
        return np.append(direkt[0], zeile[folge]), np.append(direkt[1], platz[folge])

    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        teile = list(pool.map(je_kante, b))
    if not teile:
        return (np.empty(0, int),) * 3
    zahl = [len(nr) for nr, _ in teile]
    return np.repeat(b, zahl), *(np.concatenate(x) for x in zip(*teile, strict=True))


def _zellen(punkte: np.ndarray) -> list[np.ndarray]:
    """Nummern benachbarter Punkte, je hoechstens PLAETZE_JE_ZELLE."""
    fertig, offen = [], [np.arange(len(punkte))]
    while offen:
        nr = offen.pop()
        if len(nr) <= PLAETZE_JE_ZELLE:
            fertig.append(nr)
            continue
        achse = np.ptp(punkte[nr], axis=0).argmax()
        nr = nr[np.argsort(punkte[nr, achse], kind="stable")]
        offen += [nr[: len(nr) // 2], nr[len(nr) // 2 :]]
    return fertig


def _beschallt(raum: "Raum", kanten: Kanten, s, ordnung: int) -> tuple[np.ndarray, np.ndarray]:
    """Kanten, die Schall der Quelle direkt (-1) oder ueber eine Flaeche erreicht: Kante, Flaeche.

    Geprueft an Stuetzstellen im Abstand STUETZEN_M.
    """
    zahl = np.maximum(np.ceil(kanten.laenge_m / STUETZEN_M).astype(int), 1) + 1
    kante = np.repeat(np.arange(len(zahl)), zahl)
    lage = (np.arange(len(kante)) - np.repeat(np.cumsum(zahl) - zahl, zahl)) / (zahl[kante] - 1)
    lage = 0.5 + (lage - 0.5) * (1 - 2 * LAGE_M / kanten.laenge_m[kante])
    orte = kanten.anfang_m[kante]
    orte = orte + (lage * kanten.laenge_m[kante])[:, None] * kanten.richtung[kante]
    orte = orte + ABSTAND_M * kanten.aussen[kante]
    gefunden = []
    for nr in range(-1, len(raum.flaechen) if ordnung else 0):
        if nr < 0:
            i = np.flatnonzero(raum.freie_sicht(np.broadcast_to(s, orte.shape), orte))
        else:
            if raum._normalen[nr] @ s - raum._versatz[nr] < LAGE_M:
                continue
            von = np.broadcast_to(s, orte.shape)
            i = np.flatnonzero(_reflexion_moeglich(raum, np.full(len(orte), nr), von, orte))
            i = i[_strecke_frei(raum, np.full(len(i), nr), von[i], orte[i])]
        gefunden += [(k, nr) for k in np.unique(kante[i]).tolist()]
    kante, flaeche = np.array(gefunden, dtype=int).reshape(-1, 2).T
    bild = _spiegle(raum, flaeche, s[None])
    ok = kanten.winkel(kante, bild - kanten.anfang_m[kante]) < kanten.oeffnung[kante] + 1e-6
    return kante[ok], flaeche[ok]


def _reflexion_moeglich(raum: "Raum", nr, von: np.ndarray, nach: np.ndarray) -> np.ndarray:
    """Ob der Reflexionspunkt der Wege von (N, 3) nach (N, 3) auf den Flaechen nr liegt."""
    n, versatz = raum._normalen[nr], raum._versatz[nr]
    ok = np.einsum("ij,ij->i", von, n) > versatz + LAGE_M
    ok &= np.einsum("ij,ij->i", nach, n) > versatz + LAGE_M
    ort = _reflexionspunkt(raum, nr, von, nach)
    ok &= np.all((ort >= raum._unten[nr]) & (ort <= raum._oben[nr]), axis=1)
    i = np.flatnonzero(ok)
    ok[i] = raum._tafel.enthaelt(nr[i], ort[i])
    return ok


def _paare(kanten: Kanten) -> tuple[np.ndarray, np.ndarray]:
    """Einzelne Kanten (beide Nummern gleich) und Paare paralleler Kanten in einer Ebene."""
    e = np.arange(len(kanten.laenge_m))
    e1, e2 = [e], [e]
    zu_ebene = defaultdict(list)
    for nr, ebenen in enumerate(kanten.ebenen):
        for ebene in ebenen:
            zu_ebene[ebene].append(nr)
    for nr in zu_ebene.values():
        nr = np.array(nr)
        i, j = np.nonzero(np.abs(kanten.richtung[nr] @ kanten.richtung[nr].T) > 1 - 1e-6)
        versatz = kanten.anfang_m[nr[j]] - kanten.anfang_m[nr[i]]
        t = kanten.richtung[nr[i]]
        quer = versatz - np.einsum("ij,ij->i", versatz, t)[:, None] * t
        getrennt = np.linalg.norm(quer, axis=1) > LAGE_M
        e1.append(nr[i[getrennt]])
        e2.append(nr[j[getrennt]])
    return np.concatenate(e1), np.concatenate(e2)


def _einfach(oeffnung, ein, aus, s1, s2, sinus, k, hell) -> np.ndarray:
    """Schalldruck hinter einer Kante durch Schalldruck an der Kante, (N, F).

    hell: ob der Platz fuer diese Kante auf der hellen Seite liegt. Dort entfaellt zur Grenze der
    Reflexion hin der Anteil, der deren Sprung ausgliche: Reflexionen enden im Programm an den
    Flaechen und zaehlen fuer sich.
    """
    laenge = s1 * s2 / (s1 + s2) * sinus**2
    schatten = np.abs(np.abs(aus - ein) - np.pi)
    # Streifend zu einer Flaeche fallen beide Anteile zusammen, dort bleibt er ganz
    streifend = np.minimum.reduce([ein, oeffnung - ein, aus, oeffnung - aus])
    schatten = np.minimum(schatten, np.maximum(streifend, 0))
    reflexion = np.minimum(np.abs(aus + ein - np.pi), np.abs(2 * oeffnung - np.pi - aus - ein))
    spiegel = np.where(hell, reflexion / np.maximum(reflexion + schatten, 1e-9), 1.0)
    d = beugungskoeffizient(oeffnung, ein, aus, laenge, sinus, k, spiegel)
    return d * np.sqrt(s1 / (s2 * (s1 + s2)))[:, None]


def _doppelt(
    oeffnung1, oeffnung2, ein1, aus1, ein2, aus2, s1, s2, s3, sinus, k, ein_hinten, aus_vorn, hell
) -> np.ndarray:
    """Wie `_einfach` fuer zwei Kanten im Abstand s2.

    ein_hinten: Winkel der Quelle um die zweite Kante. aus_vorn: Winkel des Platzes um die erste.
    hell: ob der Platz fuer diese Kanten auf der hellen Seite liegt.
    """
    weit = s1 + s2 + s3
    # Dick nach Pierce: Die Kante, die staerker beugt, sieht den ganzen Weg. Fuer die andere endet
    # er an der Nachbarkante. So bleibt der Schall stetig, wenn Quelle oder Platz die gemeinsame
    # Ebene durchqueren
    ganz1, ganz2 = s1 * (s2 + s3) / weit, (s1 + s2) * s3 / weit
    erste = ganz1 * np.cos((aus1 - ein1) / 2) ** 2 > ganz2 * np.cos((aus2 - ein2) / 2) ** 2
    l1 = np.where(erste, ganz1, s1 * s2 / (s1 + s2)) * sinus**2
    l2 = np.where(erste, s2 * s3 / (s2 + s3), ganz2) * sinus**2
    # Laengs der Ebene laeuft Schall mit seiner Spiegelung: einfallend ist die Haelfte
    dick = beugungskoeffizient(oeffnung1, ein1, aus1, l1, sinus, k) / 2
    dick = dick * beugungskoeffizient(oeffnung2, ein2, aus2, l2, sinus, k)
    dick *= np.sqrt(s1 / (s2 * s3 * weit))[:, None]

    # Duenn: beide Kanten wirken wie eine einzige, bei einem Quader wie eine Halbebene
    vorn = oeffnung1 - np.abs(aus1 - ein1)
    hinten = oeffnung2 - np.abs(aus2 - ein2)
    oeffnung = oeffnung1 + oeffnung2 - np.pi
    s2h = s2 / 2
    # Ohne Sicht nie ueber die Schattengrenze hinaus, mit Sicht nie dahinter
    aus = oeffnung - hinten
    aus = np.where(hell, np.minimum(aus, vorn + np.pi - 1e-5), np.maximum(aus, vorn + np.pi + 1e-5))
    duenn = _einfach(oeffnung, vorn, aus, s1 + s2h, s3 + s2h, sinus, k, hell)
    # Bezug ist der Schalldruck an der ersten Kante, nicht in der Mitte oder an der zweiten
    duenn *= (s1 / (s1 + s2h))[:, None]
    # Sieht die Quelle oder der Platz beide Kanten, zaehlt eine davon auch als einzelne Kante
    q = np.flatnonzero(np.abs(aus1 - ein1) <= np.pi)
    einzeln = _einfach(
        oeffnung2[q], ein_hinten[q], aus2[q], (s1 + s2)[q], s3[q], sinus[q], k, hell[q]
    )
    duenn[q] -= einzeln * (s1 / (s1 + s2))[q, None]
    q = np.flatnonzero(np.abs(aus2 - ein2) <= np.pi)
    duenn[q] -= _einfach(
        oeffnung1[q], ein1[q], aus_vorn[q], s1[q], (s2 + s3)[q], sinus[q], k, hell[q]
    )
    x = np.outer(s2 * sinus, k) / DICK
    anteil = x**2 / (1 + x**2)
    # Laeuft Schall nur an einer sichtbaren Flaeche hin und zurueck, gibt es keinen duennen Fall
    anteil[~hell & (vorn + hinten >= oeffnung - np.pi + 0.35)] = 1
    return anteil * dick + (1 - anteil) * duenn


def _auf_flaeche(raum, ebenen1, ebenen2, orte) -> np.ndarray:
    """Ob die Orte auf einer Flaeche der Ebene liegen, die beide Kanten (N, 2) gemeinsam haben."""
    ergebnis = np.zeros(len(orte), dtype=bool)
    gemeinsam = np.where(np.any(ebenen1[:, :1] == ebenen2, axis=1), ebenen1[:, 0], ebenen1[:, 1])
    for ebene in np.unique(gemeinsam):
        zeilen = np.flatnonzero(gemeinsam == ebene)
        for nr in np.flatnonzero(raum._ebenen == ebene):
            ergebnis[zeilen] |= raum.flaechen[nr].enthaelt(orte[zeilen])
    return ergebnis


def _freie_wege(raum, kanten: Kanten, paare, s, punkte, punkt, hell) -> _FreieWege:
    """Freie Wege aus `_kandidaten`; hell: ob der Platz den Schall auch ohne Beugung hoert."""
    a, b, vor, nach = paare.T
    # Reflexionen abgewickelt: gespiegelte Quelle und gespiegelter Platz
    r, q = _spiegle(raum, nach, punkte[punkt]), _spiegle(raum, vor, s[None])

    def zerlege(v):
        laengs = np.einsum("ij,ij->i", v, t)
        quer = v - laengs[:, None] * t
        return laengs, quer, np.linalg.norm(quer, axis=1)

    t, p1, p2 = kanten.richtung[a], kanten.anfang_m[a], kanten.anfang_m[b]
    z_s, quer_s, r1 = zerlege(q - p1)
    z_2, quer_2, r2 = zerlege(p2 - p1)
    z_r, quer_r, r3 = zerlege(r - p2)
    z_r = z_r + z_2
    gesamt = r1 + r2 + r3
    q1 = z_s + (z_r - z_s) * r1 / gesamt
    q2 = z_s + (z_r - z_s) * (r1 + r2) / gesamt
    umweg = np.hypot(gesamt, z_r - z_s) - np.linalg.norm(r - q, axis=1)
    zweifach = a != b
    # Bei freier Sicht laeuft kein Schall gegen die Luftlinie zurueck
    ok = ~hell | (umweg < AUSBLENDEN_M[1])
    ok &= ~(hell & zweifach) | (np.einsum("ij,ij->i", quer_2, r - q) > 0)
    ein1, ein2 = kanten.winkel(a, quer_s), kanten.winkel(b, -quer_2)
    aus1, aus2 = kanten.winkel(a, quer_2), kanten.winkel(b, quer_r)
    # Liegt die Kante genau auf der Luftlinie, zaehlt bei freier Sicht die helle Seite der Grenze
    grenze = hell & ~zweifach & (np.abs(np.abs(aus2 - ein1) - np.pi) < 1e-5)
    aus2 = np.where(grenze, ein1 + np.sign(aus2 - ein1) * (np.pi - 1e-5), aus2)
    aus1 = np.where(zweifach, aus1, aus2)
    schatten = hell.copy()
    for ein, aus, e in (ein1, aus1, a), (np.where(zweifach, ein2, ein1), aus2, b):
        # Quelle und Platz im freien Winkel, ohne Sicht wirft mindestens eine Kante Schatten. Ragt
        # die Quelle knapp ueber die Ebene, gleicht der Weg ueber beide Kanten den ueber die hintere
        # aus: Ohne ihn waere der Schall an der Grenze unstetig und dahinter 6 dB zu laut
        # Genau auf der Grenze kann die Kante die Sicht schon sperren
        schatten |= np.abs(aus - ein) > np.pi - 1e-7
        ok &= np.maximum(ein, aus) < kanten.oeffnung[e] + 1e-6
    ok &= schatten
    ok = np.flatnonzero(ok)
    fuss1, fuss2 = p1 + q1[:, None] * t, p2 + (q2 - z_2)[:, None] * t
    ort1 = fuss1[ok] + ABSTAND_M * kanten.aussen[a[ok]]
    ort2 = fuss2[ok] + ABSTAND_M * kanten.aussen[b[ok]]
    # Reflexionspunkte vor der Sicht pruefen, das ist billiger
    moeglich = np.ones(len(ok), dtype=bool)
    for nr, von, bis in (vor[ok], np.broadcast_to(s, ort1.shape), ort1), (
        nach[ok], ort2, punkte[punkt[ok]],
    ):  # fmt: skip
        i = np.flatnonzero(moeglich & (nr >= 0))
        moeglich[i] = _reflexion_moeglich(raum, nr[i], von[i], bis[i])
    ok, ort1, ort2 = ok[moeglich], ort1[moeglich], ort2[moeglich]
    frei = _strecke_frei(raum, vor[ok], np.broadcast_to(s, ort1.shape), ort1)
    frei[frei] = _strecke_frei(raum, nach[ok[frei]], ort2[frei], punkte[punkt[ok[frei]]])
    doppelt = np.flatnonzero(frei & zweifach[ok])
    frei[doppelt] = raum.freie_sicht(ort1[doppelt], ort2[doppelt])
    doppelt = doppelt[frei[doppelt]]
    mitte = (fuss1 + fuss2)[ok[doppelt]] / 2
    frei[doppelt] = _auf_flaeche(
        raum, kanten.ebenen[a[ok[doppelt]]], kanten.ebenen[b[ok[doppelt]]], mitte
    )
    ok, orte = ok[frei], np.stack([fuss1[ok], fuss2[ok]], axis=1)[frei]

    return _FreieWege(
        a[ok], b[ok], vor[ok], nach[ok], punkt[ok], hell[ok], orte,
        np.column_stack([r1, r2, r3])[ok], (z_r - z_s)[ok], umweg[ok],
        ein1[ok], aus1[ok], ein2[ok], aus2[ok],
        kanten.winkel(b[ok], (quer_s - quer_2)[ok]), kanten.winkel(a[ok], (quer_2 + quer_r)[ok]),
    )  # fmt: skip


def _faktoren(kanten: Kanten, w: _FreieWege, k: np.ndarray) -> tuple[np.ndarray, ...]:
    """Schalldruck am Platz je Weg; Rueckgabe wie die Felder von `Beugungswege`."""
    zweifach, hell, umweg = w.a != w.b, w.hell, w.umweg_m
    # Je Teilstueck dieselbe Neigung gegen die Kante
    sinus = 1 / np.hypot(1, w.laengs_m / w.quer_m.sum(axis=1))
    s1, s2, s3 = w.quer_m.T / sinus
    winkel = w.ein1, w.aus1, w.ein2, w.aus2
    o1, o2 = kanten.oeffnung[w.a], kanten.oeffnung[w.b]
    # Die Luftlinie kann auf einer anderen Seite am Koerper vorbeifuehren als dieser Weg. Fuer seine
    # Kanten liegt der Platz dann trotz freier Sicht im Schatten
    hinten, vorn = (w.ein_hinten, w.aus2), (w.ein1, w.aus_vorn)
    neben, davor = hell & ~zweifach, np.ones(len(hell), dtype=bool)
    for (ein, aus), oeffnung in (vorn, o1), (hinten, o2):
        beide = zweifach & (np.maximum(ein, aus) < oeffnung + 1e-6)
        schatten = np.abs(aus - ein) > np.pi
        neben |= hell & beide & ~schatten
        davor &= ~(beide & schatten)
    neben &= davor & (zweifach | (np.abs(winkel[3] - winkel[0]) <= np.pi))
    faktor = np.zeros((len(hell), len(k)), dtype=complex)
    e, z = np.flatnonzero(~zweifach), np.flatnonzero(zweifach)
    faktor[e] = _einfach(o1[e], winkel[0][e], winkel[1][e], s1[e], s3[e], sinus[e], k, neben[e])
    faktor[z] = _doppelt(
        o1[z], o2[z], *(x[z] for x in winkel), s1[z], s2[z], s3[z], sinus[z], k,
        hinten[0][z], vorn[1][z], neben[z],
    )  # fmt: skip
    faktor[neben] *= _blende(np.outer(umweg[neben], k) / np.pi, AUSBLENDEN)
    faktor[hell] *= _blende(umweg[hell], AUSBLENDEN_M)[:, None]
    return w.punkt, w.vor, w.nach, w.orte_m, zweifach, faktor, s2 + s3


def _faktoren_im_kern(kanten: Kanten, w: _FreieWege, k: np.ndarray) -> tuple[np.ndarray, ...]:
    """Wie `_faktoren`, im C++-Kern."""
    zweifach = w.a != w.b
    werte = np.column_stack(
        [w.quer_m, w.laengs_m, w.umweg_m, w.ein1, w.aus1, w.ein2, w.aus2, w.ein_hinten, w.aus_vorn,
         kanten.oeffnung[w.a], kanten.oeffnung[w.b]]
    )  # fmt: skip
    faktor = kern.modul.beugungsfaktoren(werte, zweifach, w.hell, k)
    rest = w.quer_m[:, 1:].sum(axis=1) * np.hypot(1, w.laengs_m / w.quer_m.sum(axis=1))
    return w.punkt, w.vor, w.nach, w.orte_m, zweifach, faktor, rest


def _strecke_frei(raum: "Raum", nr: np.ndarray, von: np.ndarray, nach: np.ndarray) -> np.ndarray:
    """Ob die Wege von (N, 3) nach (N, 3) frei sind, direkt (nr = -1) oder ueber die Flaeche nr.

    Der Reflexionspunkt muss auf der Flaeche liegen.
    """
    frei = np.empty(len(nr), dtype=bool)
    i, j = np.flatnonzero(nr < 0), np.flatnonzero(nr >= 0)
    frei[i] = raum.freie_sicht(von[i], nach[i])
    ort = _reflexionspunkt(raum, nr[j], von[j], nach[j])
    erste = raum.freie_sicht(von[j], ort)
    erste[erste] = raum.freie_sicht(ort[erste], nach[j[erste]])
    frei[j] = erste
    return frei


def _blende(x: np.ndarray, grenzen: tuple[float, float]) -> np.ndarray:
    """1 bis zur unteren Grenze, 0 ab der oberen, dazwischen ein weicher Uebergang."""
    lage = np.clip((x - grenzen[0]) / (grenzen[1] - grenzen[0]), 0, 1)
    return np.cos(np.pi / 2 * lage) ** 2
