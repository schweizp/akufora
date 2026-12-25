# SPDX-License-Identifier: GPL-3.0-or-later
"""Absorptionsgrade an gemessene Nachhallzeiten anpassen.

Tabellenwerte sind vor allem im Bass oft um den Faktor 2 falsch. Hier wird die Simulation selbst so
lange wiederholt, bis ihre Nachhallzeit zur Messung passt: FDTD unter dem Uebergang, Ray Tracing
darueber. Sabine liefert nur die erste Schrittweite, nicht das Ergebnis, denn im Bass gilt die
Formel in halligen Raeumen mit parallelen Waenden nicht.

Je Terz gesucht: Faktoren exp(x) je Material, die

    Summe((ln T_gerechnet - ln T_gemessen)^2) / MESSUNSICHERHEIT^2 + Summe(x^2) / ln(spielraum)^2

klein machen. Eine Messung legt nur die gesamte Absorption fest; ihre Verteilung auf die Materialien
bleibt dann nahe an den Startwerten. Erst mehrere Zustaende desselben Saals (Vorhang auf und zu)
trennen die Materialien. Der Kennwert, auf den angepasst wurde, prueft die Simulation nicht mehr.
"""

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Executor
from dataclasses import dataclass, replace
from functools import partial

import numpy as np
from scipy.optimize import lsq_linear

from raumakustik.baender import TERZ_MITTENFREQUENZEN, bandgrenzen, exakte_mittenfrequenzen
from raumakustik.direktschall import Quelle
from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Material, Raum
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.messung import kurve_aus_impulsantworten
from raumakustik.raytracing import energie_zeit_kurve

MESSUNSICHERHEIT = 0.03  # der Nachhallzeit, relativ
ALPHA_GRENZEN = (0.005, 0.95)  # mehr kann die FDTD mit reeller Wandimpedanz nicht
SCHRITT_MAX = np.log(2.0)  # groesste Aenderung von ln(alpha) je Runde
DAUER = 2.0  # Laenge der Rechnung, Vielfaches der laengsten gemessenen Nachhallzeit
FERTIG = 0.005  # hoechste erwartete Aenderung von ln(T), ab der keine Runde mehr folgt
ANZAHL_BAENDER = len(TERZ_MITTENFREQUENZEN)


@dataclass(frozen=True, eq=False)
class Kalibrierung:
    """Ergebnis: angepasste Materialien und Nachhallzeiten T20 in s, Form (Zustaende, 28).

    nan in gemessen_s: Terz ohne Messwert. Ihr Absorptionsgrad aendert sich um den Faktor der
    naechsten gemessenen Terzen, damit kein Sprung entsteht.
    """

    materialien: dict[str, Material]
    gemessen_s: np.ndarray
    vorher_s: np.ndarray
    nachher_s: np.ndarray
    runden: int  # Zahl der gerechneten Durchgaenge

    def abweichung_prozent(self) -> np.ndarray:
        """Rest nach der Anpassung, (Zustaende, 28)."""
        return 100 * (self.nachher_s / self.gemessen_s - 1)

    def auf(self, raum: Raum) -> Raum:
        """Derselbe oder ein umgebauter Raum mit den angepassten Materialien (nach Namen)."""
        return mit_materialien(raum, self.materialien)


def mit_materialien(raum: Raum, materialien: Mapping[str, Material]) -> Raum:
    """Raum, dessen Materialien mit diesen Namen ersetzt sind."""
    return Raum(
        [replace(f, material=materialien.get(f.material.name, f.material)) for f in raum.flaechen]
    )


def nachhallzeit_gerechnet_s(
    raum: Raum,
    quellen: Sequence[Quelle],
    punkte_m,
    dauer_s: float,
    baender: Sequence[int],
    luft: Luft | None = None,
    uebergang_hz: float = 250.0,
    strahlen: int = 20_000,
    radius_m: float = 0.5,
    kerne: int | None = None,
) -> np.ndarray:
    """T20 je Terz in s, gemittelt ueber alle Quellen und Punkte, Form (28,); sonst nan.

    Terzen, die ganz unter uebergang_hz liegen, rechnet die FDTD, dort als Kugelquelle; die
    uebrigen das Ray Tracing.

    strahlen: Flattert der Schall zwischen zwei harten Waenden, waehrend alles andere schluckt,
        bestimmen wenige Strahlen das Ergebnis; dann schwankt T20 auch mit 50.000 noch.
    """
    mitten = exakte_mittenfrequenzen()
    oben = bandgrenzen(mitten)[1]
    tief = [b for b in baender if oben[b] <= uebergang_hz]
    hoch = [b for b in baender if oben[b] > uebergang_hz]
    summe = [[] for _ in range(ANZAHL_BAENDER)]
    for quelle in quellen:
        if tief:
            f_max = float(oben[max(tief)]) * 1.02
            antwort = wellenantwort(
                quelle.position_m, punkte_m, raum, dauer_s, f_max, luft=luft, kerne=kerne
            )
            kurve = kurve_aus_impulsantworten(
                antwort.druck, 1 / antwort.zeitschritt_s, rauschen=False
            )
            t = kennwerte(kurve).t20_s
            for b in tief:
                summe[b].append(t[:, b])
        if hoch:
            kurve = energie_zeit_kurve(
                [quelle], punkte_m, raum, strahlen, radius_m=radius_m, dauer_s=dauer_s,
                luft=luft, baender=hoch, kerne=kerne,
            )  # fmt: skip
            t = kennwerte(kurve).t20_s
            for b in hoch:
                summe[b].append(t[:, b])
    ergebnis = np.full(ANZAHL_BAENDER, np.nan)
    for b, werte in enumerate(summe):
        werte = np.concatenate(werte) if werte else np.array([])
        if np.isfinite(werte).any():
            ergebnis[b] = np.nanmean(werte)
    return ergebnis


def kalibriere(
    zustaende: Sequence[tuple[Raum, Sequence[float]]],
    quellen: Sequence[Quelle],
    punkte_m,
    luft: Luft | None = None,
    anpassen: Sequence[str] | None = None,
    spielraum: float = 1.5,
    runden: int = 6,
    rechne: Callable[[Raum, float, Sequence[int]], np.ndarray] | None = None,
    pool: Executor | None = None,
    **angaben,
) -> Kalibrierung:
    """Passt die Absorptionsgrade so an, dass die gerechnete Nachhallzeit die gemessene trifft.

    zustaende: je Zustand des Saals der Raum und die gemessene T20 (oder T30) in s, ein Wert je
        Terz (28), nan ohne Messwert. Gleich benannte Materialien gelten als dasselbe.
    quellen, punkte_m: moeglichst wie bei der Messung.
    anpassen: Namen der Materialien, die sich aendern duerfen; ohne Angabe alle. Gut bekannte
        weglassen.
    spielraum: Faktor, um den die Startwerte typisch falsch sein koennen. Er entscheidet, wie weit
        sich ein Material aendert, das die Messung kaum festlegt.
    runden: hoechstens so viele Durchgaenge, jeder rechnet alle Zustaende.
    rechne: eigene Funktion (Raum, Dauer in s, Terzen) -> T20 je Terz (28); ohne Angabe
        `nachhallzeit_gerechnet_s`, an die auch die weiteren angaben gehen.
    pool: etwa ein ProcessPoolExecutor, der die Zustaende gleichzeitig rechnet.
    """
    raeume = [raum for raum, _ in zustaende]
    gemessen = np.array([np.asarray(t, dtype=float) for _, t in zustaende])
    if not raeume or gemessen.shape != (len(raeume), ANZAHL_BAENDER):
        raise ValueError("Je Zustand braucht es einen Raum und 28 Nachhallzeiten")
    if np.any(gemessen <= 0) or spielraum <= 1 or runden < 1:
        raise ValueError("Nachhallzeiten muessen groesser 0 sein, spielraum > 1, runden >= 1")
    baender = np.flatnonzero(np.isfinite(gemessen).any(axis=0))
    if len(baender) == 0:
        raise ValueError("Es fehlt eine gemessene Nachhallzeit")
    stoffe = _stoffe(raeume)
    namen = list(stoffe) if anpassen is None else list(dict.fromkeys(anpassen))
    if fremd := [n for n in namen if n not in stoffe]:
        raise ValueError(f"Kein Material im Raum heisst: {', '.join(fremd)}")
    luft = luft or Luft()
    if rechne is None:
        rechne = partial(_rechne, quellen, punkte_m, {"luft": luft, **angaben})
    elif angaben:
        raise ValueError(f"Unbekannte Angaben: {', '.join(angaben)}")
    dauer_s = DAUER * float(np.nanmax(gemessen))
    start = np.array([_je_terz(stoffe[n]) for n in namen])  # (Materialien, 28)
    grenzen = np.log(ALPHA_GRENZEN)
    beginn = np.clip(np.log(np.maximum(start, 1e-9)), *grenzen)
    x = np.zeros_like(start)
    beste, vorher, ableitung = None, None, None
    x_alt, rest_alt = x, x

    for runde in range(1, runden + 1):
        neue = _angepasst(stoffe, namen, start, beginn, x, baender if runde > 1 else [])
        aktuelle = [mit_materialien(raum, neue) for raum in raeume]
        auftraege = aktuelle, [dauer_s] * len(raeume), [baender.tolist()] * len(raeume)
        t = np.array(list((pool.map if pool else map)(rechne, *auftraege)))
        fehlt = np.isfinite(gemessen) & ~np.isfinite(t)
        # Nicht auswertbar heisst: Der Schall klingt in der gerechneten Dauer nicht weit genug ab
        ersatz = np.where(fehlt, dauer_s / 0.58, t)
        rest = np.log(ersatz / gemessen)
        guete = _guete(rest, x, spielraum)
        if runde == 1:
            vorher = np.where(fehlt, np.nan, t)
            beste = [guete, x.copy(), vorher.copy()]
        else:
            besser = guete < beste[0]
            beste[0] = np.where(besser, guete, beste[0])
            beste[1][:, besser] = x[:, besser]
            beste[2][:, besser] = np.where(fehlt, np.nan, t)[:, besser]
        neu = _ableitung(aktuelle, namen, luft)
        if ableitung is None:
            ableitung = neu
        else:
            _verbessere(ableitung, x - x_alt, rest - rest_alt, baender)
        x_alt, rest_alt = x.copy(), rest.copy()
        x = _schritt(x, rest, ableitung, beginn, grenzen, spielraum, baender)
        erwartet = np.einsum("zmb,mb->zb", ableitung, x - x_alt)
        if np.abs(erwartet).max() < FERTIG:
            break

    fertig = _angepasst(stoffe, namen, start, beginn, beste[1], baender)
    return Kalibrierung({n: fertig[n] for n in namen}, gemessen, vorher, beste[2], runde)


def _rechne(quellen, punkte_m, angaben, raum, dauer_s, baender) -> np.ndarray:
    return nachhallzeit_gerechnet_s(raum, quellen, punkte_m, dauer_s, baender, **angaben)


def _stoffe(raeume: Sequence[Raum]) -> dict[str, Material]:
    stoffe: dict[str, Material] = {}
    for raum in raeume:
        for f in raum.flaechen:
            bekannt = stoffe.setdefault(f.material.name, f.material)
            if bekannt is not f.material and not np.array_equal(
                _je_terz(bekannt), _je_terz(f.material)
            ):
                raise ValueError(f"Material '{bekannt.name}' hat verschiedene Absorptionsgrade")
    return stoffe


def _je_terz(m: Material) -> np.ndarray:
    return np.broadcast_to(np.asarray(m.absorptionsgrad, dtype=float), ANZAHL_BAENDER).copy()


def _angepasst(stoffe, namen, start, beginn, x, baender) -> dict[str, Material]:
    neue = {}
    for i, name in enumerate(namen):
        alpha = start[i]
        if len(baender):
            # Ohne Messwert gilt der Faktor der Nachbarn, sonst entstuende dort ein Sprung
            faktor = np.interp(np.arange(ANZAHL_BAENDER), baender, x[i, baender])
            alpha = np.exp(np.clip(beginn[i] + faktor, *np.log(ALPHA_GRENZEN)))
        eintrag = stoffe[name].eintrag
        if eintrag is not None:  # bleibt wegen der Hinweise auf Herstellerdaten erhalten
            eintrag = replace(eintrag, herkunft=f"{eintrag.herkunft}, an Messung angepasst")
        neue[name] = replace(stoffe[name], absorptionsgrad=tuple(alpha.tolist()), eintrag=eintrag)
    return neue


def _ableitung(raeume: Sequence[Raum], namen: Sequence[str], luft: Luft) -> np.ndarray:
    """d ln(T) / d ln(alpha) nach Sabine mit Luftdaempfung, (Zustaende, Materialien, 28)."""
    daempfung = luft.daempfung_db_m(exakte_mittenfrequenzen()) / (10 * np.log10(np.e))
    ergebnis = np.zeros((len(raeume), len(namen), ANZAHL_BAENDER))
    for z, raum in enumerate(raeume):
        gesamt = 4 * abs(raum.volumen_m3) * daempfung
        for f in raum.flaechen:
            a = f.flaeche_m2 * _je_terz(f.material)
            gesamt = gesamt + a
            if f.material.name in namen:
                ergebnis[z, namen.index(f.material.name)] -= a
        ergebnis[z] /= gesamt
    return ergebnis


def _verbessere(ableitung, dx, dr, baender):
    """Broyden: Die Ableitung soll die letzte beobachtete Aenderung wiedergeben (in place)."""
    for b in baender:
        betrag = dx[:, b] @ dx[:, b]
        if betrag < 1e-6:
            continue
        for z in np.flatnonzero(np.isfinite(dr[:, b])):
            fehler = dr[z, b] - ableitung[z, :, b] @ dx[:, b]
            neu = ableitung[z, :, b] + fehler * dx[:, b] / betrag
            ableitung[z, :, b] = np.clip(neu, -3.0, 0.0)  # mehr Absorption, kuerzerer Nachhall


def _guete(rest, x, spielraum) -> np.ndarray:
    messung = np.nansum(np.square(rest), axis=0) / MESSUNSICHERHEIT**2
    return messung + np.sum(x**2, axis=0) / np.log(spielraum) ** 2


def _schritt(x, rest, ableitung, beginn, grenzen, spielraum, baender) -> np.ndarray:
    """Naechste Faktoren: lineare Ausgleichsrechnung je Band innerhalb der Grenzen."""
    neu = x.copy()
    for b in baender:
        gilt = np.isfinite(rest[:, b])
        j = ableitung[gilt, :, b] / MESSUNSICHERHEIT
        r = rest[gilt, b] / MESSUNSICHERHEIT
        vorwissen = np.eye(len(x)) / np.log(spielraum)
        matrix = np.concatenate([j, vorwissen])
        ziel = np.concatenate([j @ x[:, b] - r, np.zeros(len(x))])
        unten = np.maximum(grenzen[0] - beginn[:, b], x[:, b] - SCHRITT_MAX)
        oben = np.minimum(grenzen[1] - beginn[:, b], x[:, b] + SCHRITT_MAX)
        neu[:, b] = _ausgleich(matrix, ziel, unten, oben)
    return neu


def _ausgleich(matrix, ziel, unten, oben) -> np.ndarray:
    # Grenzen koennen zusammenfallen, wenn der Startwert auf einer liegt
    oben = np.maximum(oben, unten + 1e-9)
    return lsq_linear(matrix, ziel, (unten, oben)).x
