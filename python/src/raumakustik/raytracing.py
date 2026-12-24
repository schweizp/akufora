# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 3: Nachhall mit Ray Tracing, kombiniert mit den Spiegelquellen aus Stufe 2.

Jeder Strahl traegt je Terzband den Energieanteil w = 4*pi*p1^2*|D|^2 / N (p1: Schalldruck in
1 m Abstand, D: Richtungsfaktor, N: Strahlenzahl). Eine Empfangskugel mit Volumen V zaehlt
w * Weglaenge / V, das ergibt im Mittel genau das Quadrat des Schalldrucks in Pa^2.

An jeder Flaeche bleibt der Anteil 1 - alpha. Mit Wahrscheinlichkeit s (Streugrad) geht der
Strahl diffus nach Lambert weiter, sonst spiegelnd. Alle Anteile werden energetisch addiert.
Quellen eines Verbunds (Line-Array, Sub-Array) wirken dagegen phasenrichtig zusammen: Spiegelquellen
mit derselben Reflexionsfolge kohaerent summiert, Strahlen mit der Richtwirkung des Verbunds in
grosser Entfernung.
Getroffen werden Flaechen nur von innen; Strahlen auf Rueckseiten oder ins Freie gehen verloren.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.spatial.transform import Rotation

from raumakustik.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from raumakustik.direktschall import P_BEZUG_PA, Quelle, _bandpegel, _pruefe
from raumakustik.filter import bandenergie
from raumakustik.geometrie import EPS_EBENE_M, Raum
from raumakustik.luft import Luft
from raumakustik.spiegelquellen import _anteile
from raumakustik.statistik import SABINE_KONSTANTE

RESTENERGIE = 1e-8  # Strahl endet, wenn er in allen Baendern 80 dB verloren hat
MAX_DAUER_S = 12.0
PRUEFABSTAND = 8  # Restenergie nur nach jeder achten Reflexion pruefen (teuer)
STRAHL_PUNKT_PAARE = 2_000_000  # begrenzt den Speicherbedarf je Block


@dataclass(frozen=True, eq=False)
class EnergieZeitKurve:
    """Energie je Zeitschritt als Quadrat des Schalldrucks in Pa^2, Form (P, T, 28).

    Zeit 0 ist der Zeitpunkt des Signals; `beginn_s` ist die erste Ankunft je Punkt.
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
    abstand = ort @ raum._normalen.T - raum._versatz
    steigung = richtung @ raum._normalen.T
    vorne = (steigung < 0) & (abstand > -EPS_EBENE_M)
    hinten = (steigung > 0) & (abstand < -EPS_EBENE_M)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(vorne, np.maximum(abstand, 0) / -steigung, np.inf)
        # Bei deckungsgleichen Flaechen gewinnt durch den Zuschlag die Vorderseite.
        t = np.where(hinten, -abstand / steigung + EPS_EBENE_M, t)
        # Vorauswahl: Der Punkt auf der Ebene muss im Huellquader der Flaeche liegen
        for achse in range(3):
            x = ort[:, achse, None] + t * richtung[:, achse, None]
            t[(x < raum._unten[:, achse]) | (x > raum._oben[:, achse])] = np.inf

    nummer = np.full(len(ort), -1)
    weite = np.full(len(ort), np.inf)
    offen = np.arange(len(ort))
    while len(offen):
        kandidat = np.argmin(t[offen], axis=1)
        strecke = t[offen, kandidat]
        endlich = np.isfinite(strecke)
        offen, kandidat, strecke = offen[endlich], kandidat[endlich], strecke[endlich]
        treffer = np.zeros(len(offen), dtype=bool)
        punkte = ort[offen] + strecke[:, None] * richtung[offen]
        for nr in np.unique(kandidat):
            wahl = kandidat == nr
            treffer[wahl] = raum.flaechen[nr].enthaelt(punkte[wahl])
        weite[offen[treffer]] = strecke[treffer]
        von_vorne = treffer & vorne[offen, kandidat]
        nummer[offen[von_vorne]] = kandidat[von_vorne]
        t[offen[~treffer], kandidat[~treffer]] = np.inf
        offen = offen[~treffer]
    return nummer, weite


def _verfolge(
    ort, richtung, energie, alpha, streu, daempfung, punkte, radius, raum, c, start_s,
    aufloesung_s, ziel, baender, spiegelordnung, rng, seitlich, querachse,
) -> int:  # fmt: skip
    """Verfolgt einen Block Strahlen, addiert Treffer in `ziel`; Rueckgabe: Zahl der Verluste.

    seitlich: wie ziel fuer das Achtermikrofon laengs querachse (P, 3), oder None.

    energie: (N, B) ohne Luftdaempfung; alpha: (F, B); streu: (F,); daempfung: (B,) in dB/m.
    """
    schritte = ziel.shape[1]
    max_weg = (schritte * aufloesung_s - start_s) * c
    volumen = 4 / 3 * np.pi * radius**3
    weg = np.zeros(len(ort))
    grenze = energie * RESTENERGIE
    spiegelungen = np.zeros(len(ort), dtype=int)  # -1, sobald einmal gestreut wurde
    verloren = 0
    reflexionen = 0
    punkte_quadrat = np.sum(punkte**2, axis=1)
    while len(ort):
        nummer, weite = _naechste_flaeche(ort, richtung, raum)

        # Weglaenge in den Empfangskugeln; Anteile der Spiegelquellen auslassen
        zaehlt = np.flatnonzero((spiegelungen < 0) | (spiegelungen > spiegelordnung))
        o, r = ort[zaehlt], richtung[zaehlt]
        laengs = r @ punkte.T - np.sum(o * r, axis=1)[:, None]
        abstand2 = np.sum(o**2, axis=1)[:, None] + punkte_quadrat - 2 * (o @ punkte.T)
        halb2 = radius**2 - (abstand2 - laengs**2)
        strahl, punkt = np.nonzero(halb2 > 0)
        mitte, halb = laengs[strahl, punkt], np.sqrt(halb2[strahl, punkt])
        strahl = zaehlt[strahl]
        von, bis = np.maximum(mitte - halb, 0), np.minimum(mitte + halb, weite[strahl])
        gesamt = weg[strahl] + (von + bis) / 2
        ok = (bis > von) & (gesamt < max_weg)
        strahl, punkt, gesamt = strahl[ok], punkt[ok], gesamt[ok]
        beitrag = energie[strahl] * ((bis - von)[ok] / volumen)[:, None]
        beitrag *= 10 ** (-np.outer(gesamt, daempfung) / 10)
        schritt = np.minimum(((start_s + gesamt / c) / aufloesung_s).astype(int), schritte - 1)
        np.add.at(ziel, (punkt[:, None], schritt[:, None], baender[None]), beitrag)
        if seitlich is not None:
            quer = np.sum(richtung[strahl] * querachse[punkt], axis=1) ** 2
            beitrag *= quer[:, None]
            np.add.at(seitlich, (punkt[:, None], schritt[:, None], baender[None]), beitrag)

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
        quer = np.sum(richtung[lebt] * normale, axis=1, keepdims=True)
        richtung = richtung[lebt] - 2 * quer * normale
        zufall = rng.normal(size=(np.count_nonzero(diffus), 3))
        zufall = normale[diffus] + zufall / np.linalg.norm(zufall, axis=1, keepdims=True)
        richtung[diffus] = zufall
        richtung /= np.linalg.norm(richtung, axis=1, keepdims=True)
        spiegelungen = spiegelungen[lebt]
        spiegelungen = np.where(diffus | (spiegelungen < 0), -1, spiegelungen + 1)

        weiter = weg < max_weg
        reflexionen += 1
        if reflexionen % PRUEFABSTAND == 0:
            rest = energie * 10 ** (-np.outer(weg, daempfung) / 10)
            weiter &= np.any(rest > grenze, axis=1)
        ort, richtung, energie = ort[weiter], richtung[weiter], energie[weiter]
        weg, grenze, spiegelungen = weg[weiter], grenze[weiter], spiegelungen[weiter]
    return verloren


def _dauer(raum: Raum, alpha: np.ndarray, daempfung: np.ndarray) -> float:
    """Simulationsdauer in s: 1,5-fache Nachhallzeit nach Sabine, begrenzt auf 0,5 bis 12 s."""
    if raum.pruefe():
        raise ValueError("Huelle nicht geschlossen (siehe Raum.pruefe), dauer_s angeben")
    flaechen = np.array([f.flaeche_m2 for f in raum.flaechen])
    volumen = raum.volumen_m3
    luft_np_m = daempfung / (10 * np.log10(np.e))
    absorption = flaechen @ alpha + 4 * luft_np_m * volumen
    return float(np.clip(1.5 * np.max(SABINE_KONSTANTE * volumen / absorption), 0.5, MAX_DAUER_S))


def _verbuende(quellen: Sequence[Quelle], nummern) -> list[list[Quelle]]:
    """Quellen je Verbund; jede uebrige Quelle steht fuer sich, an der Stelle ihrer Nummer."""
    nummern = [sorted(n) for n in nummern or () if len(n)]
    alle = [i for n in nummern for i in n]
    if len(set(alle)) != len(alle) or not set(alle) <= set(range(len(quellen))):
        raise ValueError("Jede Quelle darf hoechstens zu einem Verbund gehoeren")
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
    """Energie (P, 28) in Pa^2, Ankunftszeit (P,) und Bildort (3,) je Spiegelquelle eines Verbunds.

    Die Energie der kohaerenten Summe verteilt sich auf die Ankuenfte der einzelnen Quellen im
    Verhaeltnis ihrer eigenen Energien.
    """
    mitten = exakte_mittenfrequenzen()
    je_folge: dict[tuple[int, ...], list] = {}
    for q in verbund:
        for sq, amplitude, zeit in _anteile(q, punkte, raum, ordnung, mitten, luft):
            je_folge.setdefault(sq.folge, []).append((amplitude, zeit, q.filter, sq.position_m))
    for anteile in je_folge.values():
        einzeln = [np.abs(a) ** 2 * bandenergie(f) for a, _, f, _ in anteile]
        faktor = 1.0
        if len(anteile) > 1:
            summe = np.sum(einzeln, axis=0)
            pegel = _bandpegel([a[:3] for a in anteile], len(punkte))
            gesamt = P_BEZUG_PA**2 * 10 ** (pegel / 10)
            faktor = np.divide(gesamt, summe, out=np.zeros_like(summe), where=summe > 0)
        for energie, (_, zeit, _, bild) in zip(einzeln, anteile, strict=True):
            yield energie * faktor, zeit, bild


def _querachsen(punkte: np.ndarray, blick_m: Sequence[float]) -> np.ndarray:
    """Waagrechte Achse durch beide Ohren je Punkt (P, 3) beim Blick nach blick_m."""
    blick = np.asarray(blick_m, dtype=float)
    if blick.shape != (3,):
        raise ValueError("blick_m braucht genau 3 Koordinaten")
    x, y, _ = (blick - punkte).T
    weite = np.hypot(x, y)
    if weite.min() < 0.01:
        raise ValueError("blick_m liegt genau ueber oder unter einem Hoerplatz")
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
) -> EnergieZeitKurve:
    """Energie-Zeit-Kurven aus Spiegelquellen und Ray Tracing.

    strahlen: je Quelle (oder Verbund) und je Gruppe von Baendern mit gleichen Streugraden. Streuen
        alle Materialien frequenzunabhaengig, gibt es eine Gruppe, sonst bis zu 28.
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
    dauer_s: Laenge der Kurve; ohne Angabe aus der Nachhallzeit nach Sabine geschaetzt.
    """
    punkte = _pruefe(quellen, punkte_m)
    if strahlen < 1 or radius_m <= 0 or aufloesung_s <= 0:
        raise ValueError("Strahlenzahl, Radius und Aufloesung muessen groesser 0 sein")
    if min(f.entfernung_m(punkte).min() for f in raum.flaechen) < radius_m:
        raise ValueError("Empfangskugel schneidet eine Flaeche, radius_m verkleinern")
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
        raise ValueError("Terzbaender muessen zwischen 0 und 27 liegen")
    if min(q.verzoegerung_s for q in quellen) < 0:
        raise ValueError("Negative Verzoegerungen sind hier nicht moeglich")
    if dauer_s is None:
        dauer_s = _dauer(raum, alpha[:, auswahl], daempfung[auswahl])
        dauer_s += max(q.verzoegerung_s for q in quellen)
    schritte = int(np.ceil(dauer_s / aufloesung_s))
    kurve = np.zeros((len(punkte), schritte, anzahl_baender))
    beginn = np.full(len(punkte), np.inf)
    querachse = None if blick_m is None else _querachsen(punkte, blick_m)
    seitlich = None if blick_m is None else np.zeros_like(kurve)

    # Baender mit gleichen Streugraden teilen sich die Strahlwege.
    streugruppen, zuordnung = np.unique(streu[:, auswahl], axis=1, return_inverse=True)
    zuordnung = zuordnung.ravel()
    rng = np.random.default_rng(seed)
    block = max(1, STRAHL_PUNKT_PAARE // max(len(punkte), len(raum.flaechen)))
    verloren = 0
    verbuende = _verbuende(quellen, verbuende)
    for verbund in verbuende:
        orte = np.array([q.position_m for q in verbund], dtype=float)
        verzoegerung = float(np.mean([q.verzoegerung_s for q in verbund]))
        for gruppe in range(streugruppen.shape[1]):
            teil = auswahl[zuordnung == gruppe]
            richtungen = _startrichtungen(strahlen, rng)
            for start in range(0, strahlen, block):
                richtung = richtungen[start : start + block]
                energie = 4 * np.pi / strahlen * _fernfeldenergie(verbund, richtung, c)
                # Strahlen eines Verbunds starten zufaellig verteilt an seinen Quellen
                start_bei = rng.integers(len(orte), size=len(richtung)) if len(orte) > 1 else 0
                ort = np.broadcast_to(orte[start_bei], richtung.shape).copy()
                verloren += _verfolge(
                    ort, richtung, energie[:, teil], alpha[:, teil],
                    streugruppen[:, gruppe], daempfung[teil], punkte, radius_m, raum, c,
                    verzoegerung, aufloesung_s, kurve, teil, spiegelordnung, rng,
                    seitlich, querachse,
                )  # fmt: skip

        if spiegelordnung >= 0 and mit_spiegelquellen:
            for energie, zeit, bild in _spiegelenergie(verbund, punkte, raum, spiegelordnung, luft):
                hoerbar = np.flatnonzero(np.any(energie > 0, axis=1))
                beginn[hoerbar] = np.minimum(beginn[hoerbar], zeit[hoerbar])
                schritt = (zeit[hoerbar] / aufloesung_s).astype(int)
                ok = schritt < schritte
                teil = energie[np.ix_(hoerbar[ok], auswahl)]
                kurve[hoerbar[ok, None], schritt[ok, None], auswahl] += teil
                if seitlich is not None:
                    her = punkte[hoerbar[ok]] - bild
                    her /= np.linalg.norm(her, axis=1, keepdims=True)
                    quer = np.sum(her * querachse[hoerbar[ok]], axis=1) ** 2
                    seitlich[hoerbar[ok, None], schritt[ok, None], auswahl] += teil * quer[:, None]

    # Ohne hoerbare Spiegelquelle zaehlt der erste Zeitschritt mit Energie.
    belegt = np.any(kurve > 0, axis=2)
    erster = np.where(belegt.any(axis=1), belegt.argmax(axis=1) * aufloesung_s, np.inf)
    beginn = np.where(np.isfinite(beginn), beginn, erster)
    anteil = verloren / (strahlen * len(verbuende) * streugruppen.shape[1])
    return EnergieZeitKurve(kurve, aufloesung_s, beginn, anteil, seitlich)
