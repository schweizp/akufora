# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 3: Nachhall mit Ray Tracing, kombiniert mit den Spiegelquellen aus Stufe 2.

Jeder Strahl traegt je Terzband den Energieanteil w = 4*pi*p1^2*|D|^2 / N (p1: Schalldruck in
1 m Abstand, D: Richtungsfaktor, N: Strahlenzahl). Eine Empfangskugel mit Volumen V zaehlt
w * Weglaenge / V, das ergibt im Mittel genau das Quadrat des Schalldrucks in Pa^2.

An jeder Flaeche bleibt der Anteil 1 - alpha. Mit Wahrscheinlichkeit s (Streugrad) geht der
Strahl diffus nach Lambert weiter, sonst spiegelnd. Terzbaender mit aehnlichen Streugraden teilen
sich die Strahlwege: Gewuerfelt wird mit einem gemeinsamen Streugrad q, danach wiegt jedes Band
s / q (diffus) oder (1 - s) / (1 - q) (spiegelnd). Im Mittel ist das exakt, nur das Rauschen nimmt
etwas zu. Alle Anteile werden energetisch addiert.
Quellen eines Verbunds (Line-Array, Sub-Array) wirken dagegen phasenrichtig zusammen: Spiegelquellen
mit derselben Reflexionsfolge kohaerent summiert, Strahlen mit der Richtwirkung des Verbunds in
grosser Entfernung.
Schall, der zwischen parallelen Flaechen pendelt, kommt aus exakten Spiegelquellen, siehe
`pendelwege`.
Getroffen werden Flaechen nur von innen; Strahlen auf Rueckseiten oder ins Freie gehen verloren.
"""

import os
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from scipy.spatial.transform import Rotation

from akufora import fortschritt, gpu
from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.direktschall import P_BEZUG_PA, Quelle, _bandpegel, _pruefe, in_teilen
from akufora.filter import bandenergie
from akufora.geometrie import EPS_EBENE_M, Huellbaum, Raum
from akufora.luft import Luft
from akufora.pendelwege import MINDESTORDNUNG, Pendelwege
from akufora.spiegelquellen import _anteile
from akufora.statistik import SABINE_KONSTANTE

RESTENERGIE = 1e-8  # Strahl endet, wenn er in allen Baendern 80 dB verloren hat
RUNDUNG = 1e-10  # leiser (-100 dB) ist kein Grundrauschen, sondern Rechenungenauigkeit
MAX_DAUER_S = 12.0
STRAHLEN_JE_BLOCK = 2000  # Zwischenwerte bleiben im Cache
PUFFER_WERTE = 4_000_000  # so viele Energien haelt ein Block hoechstens zurueck (32 MB)
# Groesster Exponent, mit dem die Streuung der Gewichte bis zum Ende der Kurve waechst. Bis -35 dB,
# also im Bereich der T30, sind es 40 % davon: die Varianz steigt dort hoechstens um rund 25 %
STREUUNG_MAX = 0.6
PRUEFABSTAND = 8  # Restenergie nur nach jeder achten Reflexion pruefen (teuer)


@dataclass(frozen=True, eq=False)
class EnergieZeitKurve:
    """Energie je Zeitschritt als Quadrat des Schalldrucks in Pa^2, Form (P, T, 28).

    Zeit 0 ist der Zeitpunkt des Signals; `beginn_s` ist die erste Ankunft je Punkt. Ist der
    Direktschall verdeckt, beginnt die Kurve mit dem gebeugten Schall. Findet sich auch dafuer kein
    Weg, etwa hinter runden Saeulen, steht dort die Laufzeit auf der Luftlinie.
    `verlorener_anteil` ist der Anteil der Strahlen, die den Raum verlassen haben. Bei
    geschlossener Huelle sollte er 0 sein.
    `seitlich_pa2` ist die Energie, die ein Achtermikrofon quer zur Blickrichtung aufnimmt, in
    derselben Form wie `energie_pa2`; nur mit blick_m gerechnet.
    """

    energie_pa2: np.ndarray
    aufloesung_s: float
    beginn_s: np.ndarray
    verlorener_anteil: float
    seitlich_pa2: np.ndarray | None = None

    def terzpegel_db(self) -> np.ndarray:
        """Gesamtpegel im eingeschwungenen Zustand je Terzband in dB re 20 uPa, (P, 28)."""
        with np.errstate(divide="ignore"):
            return 10 * np.log10(self.energie_pa2.sum(axis=1) / P_BEZUG_PA**2)


def _startrichtungen(anzahl: int, rng: np.random.Generator) -> np.ndarray:
    """Gleichmaessig verteilte Richtungen (Fibonacci-Kugel, zufaellig gedreht)."""
    i = np.arange(anzahl)
    z = 1 - (2 * i + 1) / anzahl
    winkel = np.pi * (3 - np.sqrt(5)) * i
    r = np.sqrt(1 - z**2)
    richtung = np.stack([r * np.cos(winkel), r * np.sin(winkel), z], axis=1)
    return richtung @ Rotation.from_quat(rng.normal(size=4)).as_matrix()


def _naechste_flaeche(ort, richtung, raum: Raum) -> tuple[np.ndarray, np.ndarray]:
    """Index der getroffenen Flaeche (-1: verloren) und Entfernung in m (inf: ins Freie)."""
    if raum._kern:
        return raum._kern.naechste_flaeche(ort, richtung)
    strahl, nr = raum._baum.kandidaten(ort, richtung, np.inf)
    n = raum._normalen[nr]
    abstand = np.einsum("ij,ij->i", ort[strahl], n) - raum._versatz[nr]
    steigung = np.einsum("ij,ij->i", richtung[strahl], n)
    vorne = (steigung < 0) & (abstand > -EPS_EBENE_M)
    hinten = (steigung > 0) & (abstand < -EPS_EBENE_M)
    wahl = np.flatnonzero(vorne | hinten)
    strahl, nr, vorne = strahl[wahl], nr[wahl], vorne[wahl]
    abstand, steigung = abstand[wahl], steigung[wahl]
    # Bei deckungsgleichen Flaechen gewinnt durch den Zuschlag die Vorderseite.
    t = np.where(vorne, np.maximum(abstand, 0) / -steigung, -abstand / steigung + EPS_EBENE_M)
    punkte = ort[strahl] + t[:, None] * richtung[strahl]
    # Vorauswahl: Der Punkt auf der Ebene muss im Huellquader der Flaeche liegen
    nahe = np.all((punkte >= raum._unten[nr]) & (punkte <= raum._oben[nr]), axis=1)
    nahe = np.flatnonzero(nahe)
    treffer = nahe[raum._tafel.enthaelt(nr[nahe], punkte[nahe])]
    # Je Strahl der naechste Treffer
    treffer = treffer[np.lexsort((nr[treffer], t[treffer], strahl[treffer]))]
    strahl, erster = np.unique(strahl[treffer], return_index=True)
    treffer = treffer[erster]
    nummer = np.full(len(ort), -1)
    weite = np.full(len(ort), np.inf)
    weite[strahl] = t[treffer]
    nummer[strahl] = np.where(vorne[treffer], nr[treffer], -1)
    return nummer, weite


class _Ablage:
    """Traegt die Treffer eines Blocks erst ein, wenn alle Bloecke davor fertig sind.

    Die Summen haengen dadurch auch in der Rundung nicht von den Threads ab. Bis ein Block an der
    Reihe ist, sammelt er; wird das zu viel, wartet er.
    """

    def __init__(self, nummer: int, reihe: threading.Condition, fertig: list[int], melde):
        """fertig: ein Eintrag, Zahl der fertigen Bloecke; geschuetzt durch reihe."""
        self.melde = melde
        self.nummer, self.reihe, self.fertig = nummer, reihe, fertig
        self.puffer, self.werte = [], 0

    def __enter__(self):
        return self

    def __exit__(self, *fehler):
        try:
            self._schreibe()
        finally:  # sonst warteten die uebrigen Bloecke ewig
            with self.reihe:
                self.fertig[0] += 1
                self.melde(self.fertig[0])
                self.reihe.notify_all()

    def addiere(self, ziel, punkt, schritt, baender, energie):
        self.puffer.append((ziel, (punkt[:, None], schritt[:, None], baender[None]), energie))
        self.werte += energie.size
        if self.fertig[0] == self.nummer or self.werte > PUFFER_WERTE:
            self._schreibe()

    def _schreibe(self):
        with self.reihe:
            self.reihe.wait_for(lambda: self.fertig[0] == self.nummer)
        for ziel, index, energie in self.puffer:
            np.add.at(ziel, index, energie)
        self.puffer, self.werte = [], 0


def _verfolge(
    ort, richtung, energie, alpha, streu, gewichte, daempfung, punkte, radius, raum, c, start_s,
    aufloesung_s, ziel, baender, spiegelordnung, rng, seitlich, querachse,
    ablage, pendel,
) -> int:  # fmt: skip
    """Verfolgt einen Block Strahlen, addiert Treffer in `ziel`; Rueckgabe: Zahl der Verluste.

    seitlich: wie ziel fuer das Achtermikrofon laengs querachse (P, 3), oder None.

    energie: (N, B) ohne Luftdaempfung; alpha: (F, B); streu: (F,); daempfung: (B,) in dB/m.
    gewichte: Faktor der Energie nach spiegelnder und nach diffuser Reflexion (2, F, B), oder None.
    ablage: schreibt in ziel und seitlich, siehe `_Ablage`.
    pendel: `Pendelwege.art`; Wege, die danach aus Spiegelquellen kommen, zaehlen nicht mit.
    """
    schritte = ziel.shape[1]
    max_weg = (schritte * aufloesung_s - start_s) * c
    volumen = 4 / 3 * np.pi * radius**3
    weg = np.zeros(len(ort))
    grenze = energie * RESTENERGIE
    spiegelungen = np.zeros(len(ort), dtype=int)  # -1, sobald einmal gestreut wurde
    ausser = np.zeros((len(ort), len(pendel)), dtype=np.int16)  # Reflexionen ausserhalb je Paar
    ab_ordnung = max(spiegelordnung + 1, MINDESTORDNUNG)
    verloren = 0
    reflexionen = 0
    kugeln = Huellbaum(punkte - radius, punkte + radius)
    while len(ort):
        nummer, weite = _naechste_flaeche(ort, richtung, raum)

        # Weglaenge in den Empfangskugeln; Anteile der Spiegelquellen auslassen
        zaehlt = (spiegelungen < 0) | (spiegelungen > spiegelordnung)
        if len(pendel):
            zaehlt &= (spiegelungen < ab_ordnung) | (ausser.min(axis=1) > 1)
        zaehlt = np.flatnonzero(zaehlt)
        o, r = ort[zaehlt], richtung[zaehlt]
        strahl, punkt = kugeln.kandidaten(o, r, weite[zaehlt])
        her = punkte[punkt] - o[strahl]
        r = r[strahl]
        mitte = np.einsum("ij,ij->i", her, r)
        halb2 = radius**2 - (np.einsum("ij,ij->i", her, her) - mitte**2)
        trifft = np.flatnonzero(halb2 > 0)
        strahl, punkt = zaehlt[strahl[trifft]], punkt[trifft]
        mitte, halb = mitte[trifft], np.sqrt(halb2[trifft])
        von, bis = np.maximum(mitte - halb, 0), np.minimum(mitte + halb, weite[strahl])
        gesamt = weg[strahl] + (von + bis) / 2
        ok = (bis > von) & (gesamt < max_weg)
        strahl, punkt, gesamt = strahl[ok], punkt[ok], gesamt[ok]
        beitrag = energie[strahl] * ((bis - von)[ok] / volumen)[:, None]
        beitrag *= 10 ** (-np.outer(gesamt, daempfung) / 10)
        schritt = np.minimum(((start_s + gesamt / c) / aufloesung_s).astype(int), schritte - 1)
        ablage.addiere(ziel, punkt, schritt, baender, beitrag)
        if seitlich is not None:
            quer = np.sum(richtung[strahl] * querachse[punkt], axis=1) ** 2
            ablage.addiere(seitlich, punkt, schritt, baender, beitrag * quer[:, None])

        # Reflexion
        verloren += np.count_nonzero(nummer < 0)
        lebt = np.flatnonzero(nummer >= 0)
        nr = nummer[lebt]
        ort = ort[lebt] + weite[lebt, None] * richtung[lebt]
        weg = weg[lebt] + weite[lebt]
        energie = energie[lebt] * (1 - alpha[nr])
        grenze = grenze[lebt]
        normale = raum._normalen[nr]
        diffus = rng.random(len(lebt)) < streu[nr]
        if gewichte is not None:
            energie *= gewichte[diffus.astype(int), nr]
        quer = np.sum(richtung[lebt] * normale, axis=1, keepdims=True)
        richtung = richtung[lebt] - 2 * quer * normale
        zufall = rng.normal(size=(np.count_nonzero(diffus), 3))
        zufall = normale[diffus] + zufall / np.linalg.norm(zufall, axis=1, keepdims=True)
        richtung[diffus] = zufall
        richtung /= np.linalg.norm(richtung, axis=1, keepdims=True)
        spiegelungen = spiegelungen[lebt]
        spiegelungen = np.where(diffus | (spiegelungen < 0), -1, spiegelungen + 1)

        if len(pendel):
            ausser = np.minimum(ausser[lebt] + pendel[:, nr].T, Pendelwege.GESPERRT)

        weiter = weg < max_weg
        reflexionen += 1
        if reflexionen % PRUEFABSTAND == 0:
            rest = energie * 10 ** (-np.outer(weg, daempfung) / 10)
            weiter &= np.any(rest > grenze, axis=1)
        ort, richtung, energie = ort[weiter], richtung[weiter], energie[weiter]
        weg, grenze, spiegelungen = weg[weiter], grenze[weiter], spiegelungen[weiter]
        if len(pendel):
            ausser = ausser[weiter]
    return verloren


def _dauer(raum: Raum, alpha: np.ndarray, daempfung: np.ndarray) -> float:
    """Simulationsdauer in s: 1,5-fache Nachhallzeit nach Sabine, begrenzt auf 0,5 bis 12 s."""
    if raum.pruefe():
        raise ValueError("Hülle nicht geschlossen (siehe Raum.pruefe), dauer_s angeben")
    flaechen = np.array([f.flaeche_m2 for f in raum.flaechen])
    volumen = raum.volumen_m3
    luft_np_m = daempfung / (10 * np.log10(np.e))
    absorption = flaechen @ alpha + 4 * luft_np_m * volumen
    return float(np.clip(1.5 * np.max(SABINE_KONSTANTE * volumen / absorption), 0.5, MAX_DAUER_S))


def restenergie(energie: np.ndarray) -> float:
    """Geschaetzte Energie hinter dem Ende einer Kurve (T,), aus ihren letzten beiden Vierteln.

    inf, wenn die Kurve am Ende nicht abklingt. In stark gedaempften Raeumen ist der Schall lange
    vor dem Ende einer Rechnung fort; was dann bleibt, sind Rundungsfehler, und die zaehlen nicht.
    """
    viertel = len(energie) // 4
    if viertel == 0:
        return np.inf
    letztes, vorletztes = energie[-viertel:].sum(), energie[-2 * viertel : -viertel].sum()
    if letztes <= 0:
        return 0.0
    if letztes < vorletztes:
        return letztes**2 / (vorletztes - letztes)
    return letztes if letztes <= RUNDUNG * energie.sum() else np.inf


def _zu_kurz(kurve: "EnergieZeitKurve") -> bool:
    """Ob in einem Band an mehr als jedem zehnten Platz das Ende fuer T30 fehlt."""
    fehlt = np.zeros(kurve.energie_pa2.shape[2])
    grenze = 10 ** (-45 / 10)  # wie bei `kennwerte.nachhallzeit_s`: 10 dB unter -35 dB
    for energie, beginn in zip(kurve.energie_pa2, kurve.beginn_s, strict=True):
        if not np.isfinite(beginn):
            continue
        for b, band in enumerate(energie[int(beginn / kurve.aufloesung_s) :].T):
            # Nur Rauschen am Ende waere mit einer laengeren Kurve nicht weg
            hoerbar = band[-(len(band) // 4) :].sum() > grenze * band.sum()
            fehlt[b] += hoerbar and restenergie(band) > grenze * band.sum()
    return bool((fehlt > len(kurve.beginn_s) / 10).any())


def _streugruppen(
    streu: np.ndarray, reflexionen: np.ndarray
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray | None]]:
    """Teilt Baender in Gruppen mit gemeinsamen Strahlwegen: Nummern, Streugrad q, Gewichte.

    streu: (F, B); reflexionen: erwartete Zahl je Flaeche bis zum Ende der Kurve, (F,). Je Reflexion
    waechst das mittlere Quadrat des Gewichts um den Faktor 1 + (s - q)^2 / (q * (1 - q)).
    """

    def gemeinsam(teil):
        s = streu[:, teil]
        q = (s.min(axis=1) + s.max(axis=1)) / 2
        abweichung = s - q[:, None]
        nenner = np.where(abweichung.any(axis=1), q * (1 - q), 1.0)
        return q, reflexionen @ (abweichung**2 / nenner[:, None])

    # Nach mittlerem Streugrad geordnet liegen aehnliche Baender nebeneinander
    folge = np.lexsort((*streu, reflexionen @ streu))
    gruppen = [folge[:1]]
    for band in folge[1:]:
        versuch = np.append(gruppen[-1], band)
        if gemeinsam(versuch)[1].max() <= STREUUNG_MAX:
            gruppen[-1] = versuch
        else:
            gruppen.append(np.array([band]))
    ergebnis = []
    for teil in map(np.sort, gruppen):
        s, q = streu[:, teil], gemeinsam(teil)[0]
        gewichte = None
        if np.any(s != q[:, None]):
            gewichte = np.ones((2, *s.shape))
            anders = np.any(s != q[:, None], axis=1)
            q_anders = q[anders, None]
            gewichte[0, anders] = (1 - s[anders]) / (1 - q_anders)
            gewichte[1, anders] = s[anders] / q_anders
        ergebnis.append((teil, q, gewichte))
    return ergebnis


def _verbuende(quellen: Sequence[Quelle], nummern) -> list[list[Quelle]]:
    """Quellen je Verbund; jede uebrige Quelle steht fuer sich, an der Stelle ihrer Nummer."""
    nummern = [sorted(n) for n in nummern or () if len(n)]
    alle = [i for n in nummern for i in n]
    if len(set(alle)) != len(alle) or not set(alle) <= set(range(len(quellen))):
        raise ValueError("Jede Quelle darf höchstens zu einem Verbund gehören")
    nummern += [[i] for i in set(range(len(quellen))) - set(alle)]
    return [[quellen[i] for i in n] for n in sorted(nummern)]


def _fernfeldenergie(verbund: Sequence[Quelle], richtung: np.ndarray, c: float) -> np.ndarray:
    """Quadrat des Schalldrucks in 1 m, aus grosser Entfernung zurueckgerechnet, in Pa^2, (N, 28).

    Bandmittel wie `direktschall.terzpegel`. richtung: Einheitsvektoren im Raum, (N, 3).
    """
    mitten = exakte_mittenfrequenzen()
    mitte = np.mean([q.position_m for q in verbund], axis=0)
    anteile = []
    for q in verbund:
        pegel = np.broadcast_to(q.pegel_1m_db, len(mitten)) + q.verstaerkung_db
        faktor = q.richtcharakteristik(richtung @ q.drehmatrix(), mitten)
        if len(verbund) == 1:
            p1_quadrat = P_BEZUG_PA**2 * 10 ** (pegel / 10) * bandenergie(q.filter)
            return p1_quadrat * np.abs(faktor) ** 2
        amplitude = P_BEZUG_PA * 10 ** (pegel / 20) * faktor * (-1 if q.invertiert else 1)
        zeit = q.verzoegerung_s - richtung @ (np.asarray(q.position_m) - mitte) / c
        anteile.append((amplitude, zeit, q.filter))
    return P_BEZUG_PA**2 * 10 ** (_bandpegel(anteile, len(richtung)) / 10)


def _spiegelenergie(verbund: Sequence[Quelle], punkte, raum: Raum, ordnung: int, luft: Luft):
    """Energie (P, 28) in Pa^2, Ankunftszeit (P,), Bildort (3,) und ob es Direktschall ist, je
    Spiegelquelle eines Verbunds.

    Bei gebeugtem Schall steht statt des Bildorts der (gespiegelte) letzte Beugungspunkt je Platz,
    (P, 3). Ohne Reflexion zaehlt er als Direktschall.

    Die Energie der kohaerenten Summe verteilt sich auf die Ankuenfte der einzelnen Quellen im
    Verhaeltnis ihrer eigenen Energien.
    """
    mitten = exakte_mittenfrequenzen()
    je_folge: dict[tuple, list] = {}
    for q in verbund:
        for sq, amplitude, zeit in _anteile(q, punkte, raum, ordnung, mitten, luft):
            je_folge.setdefault(sq.schluessel, []).append(
                (amplitude, zeit, q.filter, sq.position_m)
            )
    for folge, anteile in je_folge.items():
        einzeln = [np.abs(a) ** 2 * bandenergie(f) for a, _, f, _ in anteile]
        faktor = 1.0
        if len(anteile) > 1:
            summe = np.sum(einzeln, axis=0)
            pegel = _bandpegel([a[:3] for a in anteile], len(punkte))
            gesamt = P_BEZUG_PA**2 * 10 ** (pegel / 10)
            faktor = np.divide(gesamt, summe, out=np.zeros_like(summe), where=summe > 0)
        for energie, (_, zeit, _, bild) in zip(einzeln, anteile, strict=True):
            yield energie * faktor, zeit, bild, not folge


def _querachsen(punkte: np.ndarray, blick_m: Sequence[float]) -> np.ndarray:
    """Waagrechte Achse durch beide Ohren je Punkt (P, 3) beim Blick nach blick_m."""
    blick = np.asarray(blick_m, dtype=float)
    if blick.shape != (3,):
        raise ValueError("blick_m braucht genau 3 Koordinaten")
    x, y, _ = (blick - punkte).T
    weite = np.hypot(x, y)
    if weite.min() < 0.01:
        raise ValueError("blick_m liegt genau über oder unter einem Hörplatz")
    return np.stack([-y / weite, x / weite, np.zeros(len(punkte))], axis=1)


def energie_zeit_kurve(
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    strahlen: int = 20_000,
    spiegelordnung: int = 2,
    radius_m: float = 1.0,
    dauer_s: float | None = None,
    aufloesung_s: float = 1e-3,
    luft: Luft | None = None,
    seed: int = 0,
    baender: Sequence[int] | None = None,
    mit_spiegelquellen: bool = True,
    verbuende: Sequence[Sequence[int]] | None = None,
    blick_m: Sequence[float] | None = None,
    kerne: int | None = None,
    mit_pendelwegen: bool = True,
) -> EnergieZeitKurve:
    """Energie-Zeit-Kurven aus Spiegelquellen und Ray Tracing.

    strahlen: je Quelle (oder Verbund) und je Gruppe von Baendern mit aehnlichen Streugraden.
        Streuen alle Materialien frequenzunabhaengig, gibt es eine Gruppe, mit Publikum etwa 4.
    spiegelordnung: Bis zu dieser Ordnung kommen spiegelnde Wege aus den Spiegelquellen,
        -1 rechnet alles einschliesslich Direktschall mit Strahlen.
    radius_m: Radius der Empfangskugeln; sie duerfen keine Flaeche schneiden.
    baender: Indizes der zu rechnenden Terzbaender (0 bis 27), ohne Angabe alle; die uebrigen
        bleiben ohne Energie.
    mit_spiegelquellen: False laesst die spiegelnden Wege bis spiegelordnung ganz weg.
    verbuende: Nummern der Quellen, die phasenrichtig zusammenwirken, je Verbund eine Folge.
        Uebrige Quellen addieren sich energetisch.
    blick_m: Punkt, zu dem alle Hoerer schauen, etwa die Buehnenmitte. Nur damit entsteht der
        seitliche Anteil fuer `kennwerte.seitenschallgrad`; doppelter Speicherbedarf.
    kerne: Zahl der Threads; aendert das Ergebnis nicht. Voreingestellt nutzt der C++-Kern alle
        Prozessorkerne, Python hoechstens 4.
        Bei vielen Plaetzen rechnet die Grafikkarte, wenn es eine gibt, siehe `gpu`.
    seed: Startwert der Zufallszahlen. Streuen Flaechen, wuerfelt der C++-Kern anders als Python;
        die Ergebnisse unterscheiden sich dann im Rahmen des Rauschens. Auf der Grafikkarte
        gilt dasselbe, und zwei gleiche Rechnungen weichen in der Rundung ab.
    mit_pendelwegen: Flatterechos zwischen parallelen Flaechen aus exakten Spiegelquellen statt aus
        Strahlen (`pendelwege`); entfaellt bei spiegelordnung -1 und bei zu grossem Aufwand.
    dauer_s: Laenge der Kurve; ohne Angabe aus der Nachhallzeit nach Sabine geschaetzt. Reicht das
        an mehr als jedem zehnten Platz nicht fuer T30, folgt eine Rechnung mit doppelter Laenge.
    """
    angaben = dict(locals())  # muss die erste Zeile bleiben
    punkte = _pruefe(quellen, punkte_m)
    if strahlen < 1 or radius_m <= 0 or aufloesung_s <= 0:
        raise ValueError("Strahlenzahl, Radius und Auflösung müssen größer 0 sein")
    if min(f.entfernung_m(punkte).min() for f in raum.flaechen) < radius_m:
        raise ValueError("Empfangskugel schneidet eine Fläche, radius_m verkleinern")
    luft = luft or Luft()
    c = luft.schallgeschwindigkeit_m_s
    mitten = exakte_mittenfrequenzen()
    daempfung = luft.daempfung_db_m(mitten)
    anzahl_baender = len(TERZ_MITTENFREQUENZEN)

    def je_band(name):
        return np.array(
            [np.broadcast_to(getattr(f.material, name), anzahl_baender) for f in raum.flaechen],
            dtype=float,
        )

    alpha, streu = je_band("absorptionsgrad"), je_band("streugrad")
    auswahl = np.arange(anzahl_baender) if baender is None else np.unique(baender)
    if len(auswahl) == 0 or auswahl[0] < 0 or auswahl[-1] >= anzahl_baender:
        raise ValueError("Terzbänder müssen zwischen 0 und 27 liegen")
    if min(q.verzoegerung_s for q in quellen) < 0:
        raise ValueError("Negative Verzögerungen sind hier nicht möglich")
    if dauer_s is None:
        dauer_s = _dauer(raum, alpha[:, auswahl], daempfung[auswahl])
        dauer_s += max(q.verzoegerung_s for q in quellen)
    schritte = int(np.ceil(dauer_s / aufloesung_s))
    kurve = np.zeros((len(punkte), schritte, anzahl_baender))
    beginn, luftlinie = np.full((2, len(punkte)), np.inf)
    frei = np.zeros(len(punkte), dtype=bool)
    querachse = None if blick_m is None else _querachsen(punkte, blick_m)
    seitlich = None if blick_m is None else np.zeros_like(kurve)

    flaechen = np.array([f.flaeche_m2 for f in raum.flaechen])
    # Im diffusen Schallfeld trifft ein Strahl c * S / (4 * V) Flaechen je Sekunde
    volumen = abs(raum.volumen_m3)
    reflexionen = c * dauer_s * flaechen / (4 * volumen) if volumen > 0 else flaechen * 1e12
    gruppen = _streugruppen(streu[:, auswahl], reflexionen)
    folge = np.random.SeedSequence(seed)
    verbuende = _verbuende(quellen, verbuende)
    reihe, fertig, melde = threading.Condition(), [0], fortschritt.melder()
    pendel = None
    if mit_pendelwegen and spiegelordnung >= 0:
        pendel = Pendelwege(
            raum, alpha[:, auswahl], streu[:, auswahl], schritte * aufloesung_s * c, RESTENERGIE,
            len(quellen) * len(punkte),
        )  # fmt: skip
    art = pendel.art if pendel else np.empty((0, len(raum.flaechen)), dtype=np.int16)

    def block(nummer, auftrag):
        # Der Pool hat eigene Threads, melde gehoert zur Aufgabe des Aufrufers
        def fertige(zahl):
            melde("Strahlen", zahl / len(einzeln))

        with _Ablage(nummer, reihe, fertig, fertige) as ablage:
            return strahlen_block(ablage, *auftrag)

    def anfang(verbund, orte, verzoegerung, richtung, gruppe, zufall):
        rng = np.random.default_rng(zufall)
        energie = 4 * np.pi / strahlen * _fernfeldenergie(verbund, richtung, c)
        # Strahlen eines Verbunds starten zufaellig verteilt an seinen Quellen
        start_bei = rng.integers(len(orte), size=len(richtung)) if len(orte) > 1 else 0
        ort = np.broadcast_to(orte[start_bei], richtung.shape).copy()
        return ort, richtung, energie[:, auswahl[gruppe[0]]], rng

    def strahlen_block(ablage, *auftrag):
        _, _, verzoegerung, _, (teil, q, gewichte), _ = auftrag
        ort, richtung, energie, rng = anfang(*auftrag)
        teil = auswahl[teil]
        return _verfolge(
            ort, richtung, energie, alpha[:, teil], q, gewichte, daempfung[teil], punkte,
            radius_m, raum, c, verzoegerung, aufloesung_s, kurve, teil, spiegelordnung, rng,
            seitlich, querachse, ablage, art,
        )  # fmt: skip

    gemeinsam = dict(
        punkte_m=punkte, querachse=querachse, pendel=art, radius_m=radius_m,
        schallgeschwindigkeit_m_s=c, aufloesung_s=aufloesung_s, spiegelordnung=spiegelordnung,
        pendel_ab_ordnung=max(spiegelordnung + 1, MINDESTORDNUNG),
    )  # fmt: skip

    def strahlen_eines(pool, bloecke) -> dict:
        """Ein Auftrag fuer den Kern oder die Grafikkarte."""
        _, _, verzoegerung, _, (teil, q, gewichte), zufall = bloecke[0]
        ort, richtung, energie, _ = zip(*pool.map(lambda a: anfang(*a), bloecke), strict=True)
        teil = auswahl[teil]
        return dict(
            ort_m=np.concatenate(ort), richtung=np.concatenate(richtung),
            energie=np.concatenate(energie), absorption=alpha[:, teil], streugrad=q,
            gewichte=gewichte, daempfung_db_m=daempfung[teil], baender=teil, start_s=verzoegerung,
            startwert=int(zufall.generate_state(1, np.uint64)[0]),
        )  # fmt: skip

    def auf_der_karte(pool) -> int | None:
        """Zahl verlorener Strahlen; None, wenn der Prozessor rechnen soll."""
        if not gpu.lohnt_sich(len(punkte), strahlen):
            return None
        try:
            gpu.karte()
            alle = [gpu.Auftrag(**strahlen_eines(pool, bloecke)) for bloecke in auftraege]
            return gpu.verfolge(
                gpu.Saal.aus(raum, **gemeinsam), alle, kurve, seitlich,
                lambda anteil: fortschritt.melde("Strahlen auf der Grafikkarte", anteil),
            )  # fmt: skip
        except gpu.Fehlt as fehler:
            gpu.melde_ausfall(fehler)
            return None

    def im_kern(pool, nummer, bloecke):
        return raum._kern.verfolge(
            **gemeinsam, **strahlen_eines(pool, bloecke), kurve=kurve, seitlich=seitlich,
            threads=kerne or 0,
            fortschritt=lambda fertig: melde(  # kommt aus den Threads des Kerns
                "Strahlen", (nummer + fertig / strahlen) / len(auftraege)
            ),
        )  # fmt: skip

    auftraege = []  # je Verbund und Gruppe eine Folge von Bloecken
    for verbund in verbuende:
        orte = np.array([q.position_m for q in verbund], dtype=float)
        verzoegerung = float(np.mean([q.verzoegerung_s for q in verbund]))
        for gruppe in gruppen:
            richtungen = _startrichtungen(strahlen, np.random.default_rng(folge.spawn(1)[0]))
            auftraege.append([])
            for start in range(0, strahlen, STRAHLEN_JE_BLOCK):
                richtung = richtungen[start : start + STRAHLEN_JE_BLOCK]
                zufall = folge.spawn(1)[0]
                auftraege[-1].append((verbund, orte, verzoegerung, richtung, gruppe, zufall))
    # Vorab, sonst legen mehrere Threads sie zugleich an
    raum._kern, raum._baum, raum._tafel, raum._normalen, raum._versatz, raum._unten, raum._oben  # noqa: B018
    einzeln = [auftrag for bloecke in auftraege for auftrag in bloecke]
    with ThreadPoolExecutor(kerne or min(4, os.cpu_count() or 1)) as pool:
        verloren = auf_der_karte(pool)
        if verloren is not None:
            pass
        elif raum._kern:
            verloren = sum(im_kern(pool, nr, bloecke) for nr, bloecke in enumerate(auftraege))
        else:
            verloren = sum(pool.map(block, range(len(einzeln)), einzeln))

    fortschritt.melde("Reflexionen", 0.0)
    for verbund in verbuende if pendel else ():
        verzoegerung = float(np.mean([q.verzoegerung_s for q in verbund]))
        for q in verbund:
            wege = pendel.ankuenfte(q.position_m, punkte, spiegelordnung)
            for punkt, weg, hin, her, rest in wege:
                energie = _fernfeldenergie(verbund, hin, c)[:, auswahl] / len(verbund) * rest
                energie *= 10 ** (-np.outer(weg, daempfung[auswahl]) / 10) / weg[:, None] ** 2
                schritt = ((verzoegerung + weg / c) / aufloesung_s).astype(int)
                ok = np.flatnonzero(schritt < schritte)
                index = punkt[ok, None], schritt[ok, None], auswahl[None]
                np.add.at(kurve, index, energie[ok])
                if seitlich is not None:
                    quer = np.sum(her[ok] * querachse[punkt[ok]], axis=1) ** 2
                    np.add.at(seitlich, index, energie[ok] * quer[:, None])

    if spiegelordnung >= 0 and mit_spiegelquellen:
        for plaetze in in_teilen("Reflexionen", len(punkte)):
            orte = punkte[plaetze]
            for energie, zeit, bild, direkt in (
                anteil
                for verbund in verbuende
                for anteil in _spiegelenergie(verbund, orte, raum, spiegelordnung, luft)
            ):
                hier = np.flatnonzero(np.any(energie > 0, axis=1))
                platz = hier + plaetze.start
                if direkt:
                    frei[platz] = True
                beginn[platz] = np.minimum(beginn[platz], zeit[hier])
                schritt = (zeit[hier] / aufloesung_s).astype(int)
                ok = schritt < schritte
                index = platz[ok, None], schritt[ok, None], auswahl
                teil = energie[np.ix_(hier[ok], auswahl)]
                kurve[index] += teil
                if seitlich is not None:
                    her = (orte - bild)[hier[ok]]
                    her /= np.linalg.norm(her, axis=1, keepdims=True)
                    quer = np.sum(her * querachse[platz[ok]], axis=1) ** 2
                    seitlich[index] += teil * quer[:, None]
        for q in quellen:
            weg = np.linalg.norm(punkte - np.asarray(q.position_m, dtype=float), axis=1)
            luftlinie = np.minimum(luftlinie, q.verzoegerung_s + weg / c)
        beginn = np.where(frei, beginn, luftlinie)
    # Ohne Spiegelquellen zaehlt der erste Zeitschritt mit Energie.
    belegt = np.any(kurve > 0, axis=2)
    erster = np.where(belegt.any(axis=1), belegt.argmax(axis=1) * aufloesung_s, np.inf)
    beginn = np.where(np.isfinite(beginn) & np.isfinite(erster), beginn, erster)
    anteil = verloren / (strahlen * len(verbuende) * len(gruppen))
    ergebnis = EnergieZeitKurve(kurve, aufloesung_s, beginn, anteil, seitlich)
    if angaben["dauer_s"] is None and dauer_s < MAX_DAUER_S and _zu_kurz(ergebnis):
        return energie_zeit_kurve(**{**angaben, "dauer_s": min(2 * dauer_s, MAX_DAUER_S)})
    return ergebnis
