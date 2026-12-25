# SPDX-License-Identifier: GPL-3.0-or-later
"""Beugung an Kanten mit der Uniform Theory of Diffraction (UTD).

Ersetzt den Direktschall an Plaetzen, die eine Quelle nicht sehen, und ergaenzt ihn knapp neben der
Schattengrenze. Dort heben sich die Spruenge beider auf. Beruecksichtigt sind Wege ueber
eine Kante und ueber zwei parallele Kanten derselben Ebene, etwa eine dicke Bruestung oder ein
eckiger Pfeiler. Annahmen: Die Kante ist so gerade und lang, dass der kuerzeste Weg auf ihr liegt;
die Flaechen sind schallhart; die Quelle strahlt nahe der Kante ueberall gleich ab. Es fehlen
Reflexionen, die gebeugt werden, und runde Hindernisse.

Beugungskoeffizient: R. G. Kouyoumjian, P. H. Pathak, Proc. IEEE 62 (1974), 1448-1461. Fuer
schallharte Flaechen gilt der Fall der elektrischen Feldstaerke senkrecht zur Kante.
Zwei Kanten: A. D. Pierce, J. Acoust. Soc. Am. 55 (1974), 941-955.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.special import modfresnelm

from raumakustik.direktschall import Quelle, _anteil
from raumakustik.luft import Luft

if TYPE_CHECKING:
    from raumakustik.geometrie import Raum

LAGE_M = 1e-3  # so weit duerfen zwei Kanten auseinander liegen, die als dieselbe gelten
KNICK_MIN = np.radians(1.0)  # flachere Kanten zaehlen als eben
ABSTAND_M = 1e-4  # so weit vor der Kante wird die Sicht geprueft, damit ihre Flaechen nicht sperren
DICK = 1.0  # Kantenabstand mal Wellenzahl, ab dem zwei Kanten getrennt wirken
# Neben dem Schatten: Umweg in halben Wellenlaengen, zwischen denen die Beugung ausgeblendet wird,
# und in m, damit tiefe Frequenzen nicht alle Kanten des Raums erfassen
AUSBLENDEN, AUSBLENDEN_M = (0.5, 2.0), (0.5, 1.0)
WEGE_MAX = 4  # je Platz und Quelle, die staerksten
PAARE_JE_BLOCK = 500_000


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

    def winkel(self, nr: np.ndarray, vektor: np.ndarray) -> np.ndarray:
        """Winkel der Vektoren (N, 3) um die Kanten nr, 0 bis 2 pi."""
        x = np.einsum("ij,ij->i", vektor, self.flaeche[nr])
        y = np.einsum("ij,ij->i", vektor, self.normale[nr])
        winkel = np.arctan2(y, x)
        return np.where(winkel < -1e-9, winkel + 2 * np.pi, np.maximum(winkel, 0))


@dataclass(frozen=True, eq=False)
class Beugungswege:
    """Wege einer Quelle, je Zeile einer.

    punkt: Nummer des Hoerplatzes. orte_m: Beugungspunkte (N, 2, 3), bei einer Kante beide gleich.
    faktor: Schalldruck am Platz durch Schalldruck am ersten Beugungspunkt, ohne Luftdaempfung und
        ohne Phase der Laufzeit, (N, F).
    rest_m: Weglaenge ab dem ersten Beugungspunkt.
    """

    punkt: np.ndarray
    orte_m: np.ndarray
    zweifach: np.ndarray
    faktor: np.ndarray
    rest_m: np.ndarray


@dataclass(frozen=True, eq=False)
class Beugung:
    """Je Hoerplatz ein gebeugter Weg derselben Quelle, nach der Laufzeit nummeriert.

    sichtbar: ob es an diesem Platz einen Weg mit dieser Nummer gibt, (P,).
    """

    nummer: int
    sichtbar: np.ndarray
    orte_m: np.ndarray  # (P, 2, 3)
    zweifach: np.ndarray
    folge: tuple[int, ...] = ()

    @property
    def schluessel(self) -> tuple:
        """Wie der Direktschall: Beide Anteile wirken phasenrichtig zusammen."""
        return self.folge

    @property
    def position_m(self) -> np.ndarray:
        """Orte (P, 3), von denen der Schall an den Plaetzen eintrifft."""
        return self.orte_m[:, 1]

    def weg_m(self, quelle: Quelle, punkte_m: np.ndarray, p: int) -> np.ndarray:
        """Eckpunkte des Wegs zum Platz p ab der Quelle, (3 oder 4, 3)."""
        orte = self.orte_m[p] if self.zweifach[p] else self.orte_m[p, :1]
        return np.vstack([quelle.position_m, orte, punkte_m[p]])


def gebeugter_schall(
    quelle: Quelle,
    punkte: np.ndarray,
    raum: "Raum",
    sicht: np.ndarray,
    f: np.ndarray,
    luft: Luft,
    nur_schatten: bool = False,
) -> list[tuple[Beugung, np.ndarray, np.ndarray]]:
    """Die staerksten Wege zu den Plaetzen: Weg, Amplitude (P, F), Ankunftszeit (P,).

    sicht: welche Plaetze die Quelle sehen, (P,). nur_schatten: diese Plaetze auslassen.
    Amplitude wie bei `direktschall._anteil`, ohne die Filter der Quelle.
    """
    ziele, c = np.flatnonzero(~sicht | (not nur_schatten)), luft.schallgeschwindigkeit_m_s
    if not len(ziele) or not len(raum._beugungskanten.laenge_m):
        return []
    wege = beugungswege(raum, quelle.position_m, punkte[ziele], 2 * np.pi * f / c, sicht[ziele])
    if not len(wege.punkt):
        return []
    druck, zeit = _anteil(quelle, wege.orte_m[:, 0], f, luft)
    druck = druck * wege.faktor * 10 ** (-np.outer(wege.rest_m, luft.daempfung_db_m(f)) / 20)
    zeit = zeit + wege.rest_m / c

    def nummeriere(*schluessel):
        """Reihenfolge nach Platz und Schluessel, dazu die laufende Nummer am Platz."""
        reihe = np.lexsort((*schluessel, wege.punkt))
        platz = wege.punkt[reihe]
        return reihe, np.arange(len(reihe)) - np.searchsorted(platz, platz)

    reihe, rang = nummeriere(-np.sum(np.abs(druck) ** 2, axis=1))
    schwach = np.zeros(len(reihe), dtype=bool)
    schwach[reihe] = rang >= WEGE_MAX
    reihe, nummer = nummeriere(zeit, schwach)
    ergebnis = []
    for n in range(min(WEGE_MAX, nummer.max() + 1)):
        wahl = reihe[nummer == n]
        wahl = wahl[~schwach[wahl]]
        p = ziele[wege.punkt[wahl]]
        sichtbar, zweifach = np.zeros((2, len(punkte)), dtype=bool)
        orte = np.zeros((len(punkte), 2, 3))
        amplitude, ankunft = np.zeros((len(punkte), len(f)), dtype=complex), np.zeros(len(punkte))
        sichtbar[p], zweifach[p], orte[p] = True, wege.zweifach[wahl], wege.orte_m[wahl]
        amplitude[p], ankunft[p] = druck[wahl], zeit[wahl]
        ergebnis.append((Beugung(n, sichtbar, orte, zweifach), amplitude, ankunft))
    return ergebnis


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
    if not zeilen:
        leer = np.empty((0, 3))
        return Kanten(leer, leer, np.empty(0), leer, leer, np.empty(0), np.empty((0, 2), int))
    i, k, von, weite, w = (np.array(x) for x in zip(*zeilen, strict=True))
    return Kanten(
        a[i] + von[:, None] * t[i], t[i], weite, einwaerts[i], normale[i], w,
        raum._ebenen[np.column_stack([nr[i], nr[k]])],
    )  # fmt: skip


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
    raum: "Raum", quelle_m, punkte_m: np.ndarray, k: np.ndarray, sicht: np.ndarray | None = None
) -> Beugungswege:
    """Freie Wege um Kanten zu den Punkten (P, 3).

    sicht: welche Punkte die Quelle sehen, (P,); ohne Angabe keiner. Dort zaehlen nur Kanten nahe
        der Luftlinie, und ihr Schall gehoert phasenrichtig zum Direktschall.
    """
    sicht = np.zeros(len(punkte_m), dtype=bool) if sicht is None else sicht
    s = np.asarray(quelle_m, dtype=float)
    kanten = raum._beugungskanten
    e1, e2 = _paare(kanten)
    teile = []
    block = max(1, PAARE_JE_BLOCK // max(1, len(punkte_m)))
    for i in range(0, len(e1), block):
        paare = e1[i : i + block], e2[i : i + block]
        teile.append(_wege(raum, kanten, *paare, s, punkte_m, k, sicht))
    if not teile:
        return Beugungswege(
            np.empty(0, int), np.empty((0, 2, 3)), np.empty(0, bool), np.empty((0, len(k))),
            np.empty(0),
        )  # fmt: skip
    return Beugungswege(*(np.concatenate(x) for x in zip(*teile, strict=True)))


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

    hell: ob der Platz die Quelle sieht. Dort entfaellt zur Grenze der Reflexion hin der Anteil, der
    deren Sprung ausgliche: Reflexionen enden im Programm an den Flaechen und zaehlen fuer sich.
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
    hell: ob der Platz die Quelle sieht.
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


def _wege(raum, kanten: Kanten, e1, e2, s, punkte, k, sicht):
    paar = np.repeat(np.arange(len(e1)), len(punkte))
    punkt = np.tile(np.arange(len(punkte)), len(e1))
    a, b, r = e1[paar], e2[paar], punkte[punkt]
    t, p1, p2 = kanten.richtung[a], kanten.anfang_m[a], kanten.anfang_m[b]

    def zerlege(v):
        laengs = np.einsum("ij,ij->i", v, t)
        quer = v - laengs[:, None] * t
        return laengs, quer, np.linalg.norm(quer, axis=1)

    z_s, quer_s, r1 = zerlege(s - p1)
    z_2, quer_2, r2 = zerlege(p2 - p1)
    z_r, quer_r, r3 = zerlege(r - p2)
    z_r = z_r + z_2
    # In die Ebene abgewickelt ist der kuerzeste Weg gerade
    gesamt = r1 + r2 + r3
    q1 = z_s + (z_r - z_s) * r1 / gesamt
    q2 = z_s + (z_r - z_s) * (r1 + r2) / gesamt
    auf_2 = (q2 - z_2) * np.einsum("ij,ij->i", kanten.richtung[b], t)
    hell = sicht[punkt]
    umweg = np.hypot(gesamt, z_r - z_s) - np.linalg.norm(r - s, axis=1)
    ok = (r1 > LAGE_M) & (r3 > LAGE_M) & (~hell | (umweg < AUSBLENDEN_M[1]))
    ok &= (q1 >= 0) & (q1 < kanten.laenge_m[a]) & (auf_2 >= 0) & (auf_2 < kanten.laenge_m[b])
    zweifach = a != b
    # Bei freier Sicht laeuft kein Schall gegen die Luftlinie zurueck
    ok &= ~(hell & zweifach) | (np.einsum("ij,ij->i", quer_2, r - s) > 0)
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
        schatten |= np.abs(aus - ein) > np.pi
        ok &= np.maximum(ein, aus) < kanten.oeffnung[e] + 1e-6
    ok &= schatten
    ok = np.flatnonzero(ok)
    fuss1, fuss2 = p1 + q1[:, None] * t, p2 + (q2 - z_2)[:, None] * t

    def beugungspunkt(e, fuss):
        halb = kanten.oeffnung[e] / 2
        aussen = np.cos(halb)[:, None] * kanten.flaeche[e]
        aussen = aussen + np.sin(halb)[:, None] * kanten.normale[e]
        return fuss[ok] + ABSTAND_M * aussen

    ort1, ort2 = beugungspunkt(a[ok], fuss1), beugungspunkt(b[ok], fuss2)
    frei = raum.freie_sicht(np.broadcast_to(s, ort1.shape), ort1)
    frei[frei] = raum.freie_sicht(ort2[frei], r[ok[frei]])
    doppelt = np.flatnonzero(frei & zweifach[ok])
    frei[doppelt] = raum.freie_sicht(ort1[doppelt], ort2[doppelt])
    doppelt = doppelt[frei[doppelt]]
    mitte = (fuss1 + fuss2)[ok[doppelt]] / 2
    frei[doppelt] = _auf_flaeche(
        raum, kanten.ebenen[a[ok[doppelt]]], kanten.ebenen[b[ok[doppelt]]], mitte
    )
    ok, orte = ok[frei], np.stack([fuss1[ok], fuss2[ok]], axis=1)[frei]

    zweifach = zweifach[ok]
    # Je Teilstueck dieselbe Neigung gegen die Kante
    sinus = 1 / np.hypot(1, (z_r - z_s)[ok] / gesamt[ok])
    s1, s2, s3 = r1[ok] / sinus, r2[ok] / sinus, r3[ok] / sinus
    winkel = ein1[ok], aus1[ok], ein2[ok], aus2[ok]
    o1, o2 = kanten.oeffnung[a[ok]], kanten.oeffnung[b[ok]]
    faktor = np.zeros((len(ok), len(k)), dtype=complex)
    e, z = np.flatnonzero(~zweifach), np.flatnonzero(zweifach)
    faktor[e] = _einfach(o1[e], winkel[0][e], winkel[1][e], s1[e], s3[e], sinus[e], k, hell[ok[e]])
    faktor[z] = _doppelt(
        o1[z], o2[z], *(w[z] for w in winkel), s1[z], s2[z], s3[z], sinus[z], k,
        kanten.winkel(b[ok[z]], (quer_s - quer_2)[ok[z]]),
        kanten.winkel(a[ok[z]], (quer_2 + quer_r)[ok[z]]), hell[ok[z]],
    )  # fmt: skip
    hell, umweg = hell[ok], umweg[ok]
    faktor[hell] *= _blende(np.outer(umweg[hell], k) / np.pi, AUSBLENDEN)
    faktor[hell] *= _blende(umweg[hell], AUSBLENDEN_M)[:, None]
    return punkt[ok], orte, zweifach, faktor, s2 + s3


def _blende(x: np.ndarray, grenzen: tuple[float, float]) -> np.ndarray:
    """1 bis zur unteren Grenze, 0 ab der oberen, dazwischen ein weicher Uebergang."""
    lage = np.clip((x - grenzen[0]) / (grenzen[1] - grenzen[0]), 0, 1)
    return np.cos(np.pi / 2 * lage) ** 2
