# SPDX-License-Identifier: GPL-3.0-or-later
"""Exakte Spiegelquellen hoher Ordnung fuer Schall, der zwischen parallelen Flaechen pendelt.

Nach vielen Reflexionen treffen nur noch wenige Strahlen des Ray Tracings eine Empfangskugel, bei
einem Flatterecho aber tragen gerade sie den Nachhall: Das Ergebnis wird zum Zufall. Deshalb kommen
diese Wege aus Spiegelquellen und zaehlen bei den Strahlen nicht mit. Dazu gehoeren spiegelnde Wege
ab MINDESTORDNUNG Reflexionen, die nur ein Ebenenpaar treffen, dazu hoechstens einmal eine dazu
senkrechte Ebene (Boden, Decke, Seitenwand).

Flaechen in derselben Ebene bilden eine gemeinsame Ebene. Bei genau parallelen Ebenen liegen alle
Spiegelquellen auf einer Geraden, die Suche nach Folgen entfaellt. Ob ein Weg frei ist und welche
Materialien er trifft, zeigt ein Strahl von der Quelle genau in Richtung der Spiegelquelle.
"""

from dataclasses import dataclass

import numpy as np

from raumakustik.geometrie import EPS_EBENE_M, FANG_M, Raum

MINDESTORDNUNG = 3  # darunter liesse sich ein Weg nicht eindeutig einem Paar zuordnen
PARALLEL = 1e-5  # Abweichung der Normalen
FLAECHE_MIN_M2 = 1.0  # die sich gegenueberstehen, und einer senkrechten Ebene
SPIEGELND_MIN = 0.25  # nach einem Umlauf uebrige Energie, im guenstigsten Band
PAARE_MAX = 6
SENKRECHTE_MAX = 8
STRECKEN_MAX = 2_000_000  # Aufwand: Strecken zwischen zwei Reflexionen, wie rund 30.000 Strahlen
STRAHLEN_JE_BLOCK = 20_000


@dataclass(frozen=True, eq=False)
class Pendelpaar:
    """Zwei parallele Ebenen; normale zeigt von der unteren zur oberen Lage."""

    ebenen: tuple[int, int]
    normale: np.ndarray
    unten_m: float
    oben_m: float
    senkrechte: tuple[int, ...]
    umlauf: float  # uebrige Energie je Umlauf im guenstigsten Band
    grundflaeche_m2: float

    @property
    def abstand_m(self) -> float:
        return self.oben_m - self.unten_m

    def reflexionen(self, laenge_m: float, rest: float) -> int:
        """Groesste Zahl von Reflexionen am Paar bis zu Weglaenge und Restenergie."""
        weit = laenge_m / self.abstand_m + 2
        laut = np.inf if self.umlauf >= 1 else 2 * np.log(rest) / np.log(self.umlauf)
        return int(min(weit, laut)) + 1


class Pendelwege:
    """Paare eines Raums und die Zuordnung `art` (Paare, Flaechen) fuer das Ray Tracing.

    art: 0 fuer die Ebenen des Paars, 1 fuer die beruecksichtigten senkrechten, sonst GESPERRT.
    Ein spiegelnder Weg gehoert dazu, solange die Summe fuer ein Paar hoechstens 1 ist.
    """

    GESPERRT = 100

    def __init__(
        self,
        raum: Raum,
        alpha: np.ndarray,
        streu: np.ndarray,
        laenge_m: float,
        rest: float,
        punkte: int,
    ):
        """alpha, streu: (Flaechen, Baender); laenge_m: laengster Weg; punkte: Quellen * Plaetze."""
        self.raum, self.laenge_m, self.rest = raum, laenge_m, rest
        self.spiegelnd = (1 - alpha) * (1 - streu)
        self.ebene, self.normalen, self.lagen = _ebenen(raum)
        self.paare = self._waehle(punkte)
        self.art = np.full((len(self.paare), len(self.ebene)), self.GESPERRT, dtype=np.int16)
        for p, paar in enumerate(self.paare):
            self.art[p, np.isin(self.ebene, paar.senkrechte)] = 1
            self.art[p, np.isin(self.ebene, paar.ebenen)] = 0

    def _waehle(self, punkte: int) -> list[Pendelpaar]:
        """Die Paare mit dem laengsten Flattern, soweit der Aufwand vertretbar ist."""
        flaeche = np.array([f.flaeche_m2 for f in self.raum.flaechen])
        gesamt = np.bincount(self.ebene, flaeche)
        # Je Ebene die haerteste Flaeche: Auch auf einer teils schluckenden Wand kann es flattern
        r = np.zeros((len(gesamt), self.spiegelnd.shape[1]))
        np.maximum.at(r, self.ebene, self.spiegelnd)
        gross = np.flatnonzero(gesamt >= FLAECHE_MIN_M2)
        paare = []
        for i, a in enumerate(gross):
            for b in gross[i + 1 :]:
                if np.linalg.norm(self.normalen[a] + self.normalen[b]) > PARALLEL:
                    continue
                n = self.normalen[a]
                unten, oben = self.lagen[a], -self.lagen[b]  # a schaut nach oben, b nach unten
                umlauf = float((r[a] * r[b]).max())
                if oben - unten < 10 * EPS_EBENE_M or umlauf < SPIEGELND_MIN:
                    continue
                if (gegenueber := self._gegenueber(a, b, n)) < FLAECHE_MIN_M2:
                    continue
                quer = gross[np.abs(self.normalen[gross] @ n) < PARALLEL]
                quer = quer[np.argsort(-gesamt[quer], kind="stable")][:SENKRECHTE_MAX]
                paare.append(
                    Pendelpaar((int(a), int(b)), n, unten, oben, tuple(quer.tolist()), umlauf,
                               gegenueber)
                )  # fmt: skip
        # Abnahme je Meter Weg
        paare.sort(key=lambda p: -np.log(max(p.umlauf, 1e-9)) / p.abstand_m)
        paare = paare[:PAARE_MAX]
        while paare:
            for mit in (True, False):
                aufwand = sum(self._strecken(p, mit) for p in paare) * punkte
                if aufwand <= STRECKEN_MAX:
                    if mit:
                        return paare
                    return [Pendelpaar(**{**vars(p), "senkrechte": ()}) for p in paare]
            paare.pop()
        return []

    def _strecken(self, paar: Pendelpaar, mit_senkrechten: bool) -> int:
        n = paar.reflexionen(self.laenge_m, self.rest)
        return n * (n + 1) * (1 + mit_senkrechten * len(paar.senkrechte))

    def _gegenueber(self, a: int, b: int, normale) -> float:
        """Ueberlappung der Huellrechtecke beider Ebenen in m^2 (obere Schranke)."""
        achsen = np.linalg.svd(normale[None])[2][1:]
        grenzen = []
        for ebene in (a, b):
            ecken = [
                f.ecken_m for f, e in zip(self.raum.flaechen, self.ebene, strict=True) if e == ebene
            ]
            lage = np.concatenate(ecken) @ achsen.T
            grenzen.append((lage.min(axis=0), lage.max(axis=0)))
        (u1, o1), (u2, o2) = grenzen
        return float(np.prod(np.maximum(np.minimum(o1, o2) - np.maximum(u1, u2), 0)))

    def ankuenfte(self, quelle_m, punkte: np.ndarray, ordnung: int):
        """Bloecke hoerbarer Wege mit mehr als `ordnung` Reflexionen.

        Je Block: Nummer des Punkts (W,), Weglaenge in m (W,), Startrichtung und Ankunftsrichtung
        (W, 3), uebrige Energie je Band (W, B) nach Absorption und Streuung.
        """
        quelle = np.asarray(quelle_m, dtype=float)
        ordnung = max(ordnung, MINDESTORDNUNG - 1)
        for p, paar in enumerate(self.paare):
            n_max = paar.reflexionen(self.laenge_m, self.rest)
            for quer in (None, *paar.senkrechte):
                am_paar = np.arange(max(ordnung + 1 - (quer is not None), 1), n_max + 1)
                ziele, gesamt, wer = self._ziele(paar, quer, punkte, am_paar)
                weg = np.linalg.norm(ziele - quelle, axis=1)
                nah = np.flatnonzero(weg < self.laenge_m)
                for i in range(0, len(nah), STRAHLEN_JE_BLOCK):
                    teil = nah[i : i + STRAHLEN_JE_BLOCK]
                    richtung = (ziele[teil] - quelle) / weg[teil, None]
                    da, ende, energie = self._verfolge(
                        quelle, richtung, weg[teil], gesamt[teil], p, quer is not None
                    )
                    yield wer[teil[da]], weg[teil[da]], richtung[da], ende, energie

    def _ziele(self, paar: Pendelpaar, quer: int | None, punkte, am_paar):
        """Gespiegelte Plaetze (W, 3), Zahl aller Reflexionen (W,) und Nummer des Platzes (W,)."""
        if quer is not None:
            hoehe = punkte @ self.normalen[quer] - self.lagen[quer]
            punkte = punkte - 2 * hoehe[:, None] * self.normalen[quer]
        lage = punkte @ paar.normale
        d, k = paar.abstand_m, am_paar[:, None]
        gerade = k % 2 == 0
        # Entfaltete Lage: erste Reflexion oben oder unten
        hinauf = np.where(gerade, lage + k * d, 2 * paar.oben_m - lage + (k - 1) * d)
        hinab = np.where(gerade, lage - k * d, 2 * paar.unten_m - lage - (k - 1) * d)
        versatz = np.concatenate([hinauf - lage, hinab - lage])  # (2 K, P)
        ziele = punkte + versatz[..., None] * paar.normale
        gesamt = np.broadcast_to(np.concatenate([k, k]) + (quer is not None), versatz.shape)
        wer = np.broadcast_to(np.arange(len(punkte)), versatz.shape)
        return ziele.reshape(-1, 3), gesamt.reshape(-1), wer.reshape(-1)

    def _verfolge(self, quelle, richtung, weg, gesamt, p: int, mit_quer: bool):
        """Welche Strahlen kommen nach genau `gesamt` erlaubten Reflexionen am Platz an?"""
        from raumakustik.raytracing import _naechste_flaeche  # sonst Ringbezug

        art = self.art[p]
        strahl = np.arange(len(weg))
        ort = np.broadcast_to(quelle, richtung.shape).copy()
        richtung, uebrig = richtung.copy(), weg.copy()
        summe = np.zeros(len(weg), dtype=int)
        energie = np.ones((len(weg), self.spiegelnd.shape[1]))
        fertig, ende, rest = [], [], []
        for schritt in range(int(gesamt.max(initial=0)) + 1):
            if not len(strahl):
                break
            nummer, weite = _naechste_flaeche(ort, richtung, self.raum)
            letzte = gesamt[strahl] == schritt
            # Am Ende muss die Sicht bis zum Platz frei sein, vorher muss eine Flaeche kommen
            da = letzte & (weite > uebrig - EPS_EBENE_M) & (summe == mit_quer)
            fertig.append(strahl[da])
            ende.append(richtung[da])
            rest.append(energie[da])
            weiter = ~letzte & (nummer >= 0) & (weite < uebrig)
            weiter[weiter] = art[nummer[weiter]] + summe[weiter] <= mit_quer
            nr, weite = nummer[weiter], weite[weiter, None]
            strahl, uebrig = strahl[weiter], uebrig[weiter] - weite[:, 0]
            summe = summe[weiter] + art[nr]
            energie = energie[weiter] * self.spiegelnd[nr]
            normale = self.raum._normalen[nr]
            ort = ort[weiter] + weite * richtung[weiter]
            richtung = richtung[weiter]
            richtung = richtung - 2 * np.sum(richtung * normale, axis=1, keepdims=True) * normale
        return np.concatenate(fertig), np.concatenate(ende), np.concatenate(rest)


def _ebenen(raum: Raum) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Nummer der Ebene je Flaeche, Normalen (E, 3) und Lagen normale @ x (E,) der Ebenen."""
    nummern = np.empty(len(raum.flaechen), dtype=int)
    normalen, lagen = np.empty((0, 3)), np.empty(0)
    # Die groessten Flaechen legen die Ebenen fest
    for i in np.argsort([-f.flaeche_m2 for f in raum.flaechen], kind="stable"):
        n, lage = raum._normalen[i], raum._versatz[i]
        gleich = np.linalg.norm(normalen - n, axis=1) < PARALLEL
        gleich &= np.abs(lagen - lage) < FANG_M
        if gleich.any():
            nummern[i] = np.argmax(gleich)
        else:
            nummern[i] = len(lagen)
            normalen, lagen = np.vstack([normalen, n]), np.append(lagen, lage)
    return nummern, normalen, lagen
