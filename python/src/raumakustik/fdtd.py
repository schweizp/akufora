# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 4: Bassbereich wellenbasiert mit FDTD im Zeitbereich (Pflichtenheft F14).

Loest die Wellengleichung fuer den Schalldruck auf einem Quadergitter (7-Punkte-Schema). Die
Zellen fuellen die umschliessende Box der Raumhuelle genau aus, achsparallele Aussenwaende
liegen damit exakt. Schraege Flaechen werden zu Treppen; ihre Wandadmittanz wird durch das
Verhaeltnis von Treppen- zu wahrer Flaeche geteilt, damit die Absorption stimmt.
Raummoden zwischen schraegen Waenden liegen dabei etwas zu tief: rund 2 % bei 6 m Wandabstand und
0,14 m Maschenweite, proportional zur Maschenweite.

Annahmen: Waende lokal reagierend mit reeller, frequenzunabhaengiger Admittanz, bestimmt aus dem
mittleren Absorptionsgrad der Terzbaender bis zur Grenzfrequenz. Hat das Material einen Schwinger,
liegt dessen Admittanz parallel dazu und der reelle Anteil sinkt so, dass der mittlere
Absorptionsgrad erhalten bleibt. Quellen strahlen ungerichtet.
Luftdaempfung wird vernachlaessigt (bis 250 Hz etwa 1 dB/km). Hindernisse, die duenner als eine
Zelle sind, koennen verschwinden.
"""

import os
import warnings
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen, terzwerte_bei
from raumakustik.direktschall import P_BEZUG_PA, Quelle, _pruefe, kugel
from raumakustik.geometrie import Material, Raum
from raumakustik.luft import Luft
from raumakustik.statistik import SABINE_KONSTANTE

SICHERHEIT = 0.995  # Zeitschritt relativ zur Stabilitaetsgrenze
ZELLEN_JE_BLOCK = 100_000  # Bloecke passen in den Cache und werden parallel gerechnet
IMPEDANZ_MIN = 1.567  # groesster Diffusfeld-Absorptionsgrad reeller Impedanzen (0,951)


def _alpha_diffus(impedanz: float) -> float:
    """Diffusfeld-Absorptionsgrad einer reellen, auf rho*c bezogenen Impedanz (Paris-Formel)."""
    z = impedanz
    return 8 / z * (1 + 1 / (1 + z) - 2 / z * np.log1p(z))


def admittanz_aus_absorption(alpha: float) -> float:
    """Reelle, auf 1/(rho*c) bezogene Wandadmittanz zum Hallraum-Absorptionsgrad (ISO 354).

    Werte ueber 0,951 sind mit reeller Impedanz nicht erreichbar und werden begrenzt.
    """
    if not 0 <= alpha <= 1:
        raise ValueError("Absorptionsgrad muss zwischen 0 und 1 liegen")
    if alpha < 1e-6:
        return alpha / 8
    if alpha >= _alpha_diffus(IMPEDANZ_MIN):
        return 1 / IMPEDANZ_MIN
    return 1 / brentq(lambda z: _alpha_diffus(z) - alpha, IMPEDANZ_MIN, 1e8)


def absorption_diffus(admittanz) -> np.ndarray:
    """Diffusfeld-Absorptionsgrad (Paris-Formel) zu komplexen, bezogenen Wandadmittanzen."""
    knoten, gewicht = np.polynomial.legendre.leggauss(200)
    mu, y = (knoten + 1) / 2, np.asarray(admittanz, dtype=complex)[..., None]
    return (4 * y.real * mu**2 / np.abs(mu + y) ** 2) @ gewicht


def restadmittanz(material: Material, mitten_hz, luft: Luft) -> float:
    """Reelle Admittanz neben dem Schwinger, die den mittleren Absorptionsgrad einhaelt."""
    alpha = float(np.mean(terzwerte_bei(material.absorptionsgrad, mitten_hz)))
    if material.schwinger is None:
        return admittanz_aus_absorption(alpha)
    y = luft.kennimpedanz_pa_s_m / material.schwinger.impedanz_pa_s_m(mitten_hz)

    def abweichung(rest):
        return float(np.mean(absorption_diffus(rest + y))) - alpha

    if abweichung(0.0) >= 0:
        if abweichung(0.0) > 0.01:
            warnings.warn(
                f"Schwinger von '{material.name}' absorbiert mehr als der Absorptionsgrad angibt",
                stacklevel=2,
            )
        return 0.0
    if abweichung(1 / IMPEDANZ_MIN) <= 0:
        return 1 / IMPEDANZ_MIN
    return brentq(abweichung, 0.0, 1 / IMPEDANZ_MIN)


class Gitter:
    """Raum als Zellen: `innen` (X, Y, Z), Zellmasse `h_m` (3,) und Wandverluste.

    mittelung_hz: Terzbaender mit Mittenfrequenz in diesem Bereich bestimmen die Absorption.
    """

    def __init__(
        self,
        raum: Raum,
        maschenweite_m: float,
        f_max_hz: float,
        luft: Luft | None = None,
        mittelung_hz: tuple[float, float] | None = None,
    ):
        fehler = raum.pruefe()
        if fehler:
            raise ValueError("FDTD braucht eine geschlossene Huelle: " + "; ".join(fehler))
        ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
        self.ursprung_m = ecken.min(axis=0)
        masse = ecken.max(axis=0) - self.ursprung_m
        self.form = np.maximum(np.ceil(masse / maschenweite_m - 1e-9).astype(int), 1)
        self.h_m = masse / self.form
        self.innen = self._fuelle(raum)
        self._wandadmittanz(raum, mittelung_hz or (0.0, f_max_hz), luft or Luft())

    @property
    def volumen_m3(self) -> float:
        return float(np.count_nonzero(self.innen) * np.prod(self.h_m))

    def _fuelle(self, raum: Raum) -> np.ndarray:
        """Zellmitten im Raum: ungerade Zahl von Flaechen oberhalb der Zelle."""
        x, y, z = (self.ursprung_m[i] + (np.arange(self.form[i]) + 0.5) * self.h_m[i]
                   for i in range(3))  # fmt: skip
        # Kleiner Versatz, damit keine Saeule genau durch eine Kante laeuft
        xy = np.stack(np.meshgrid(x, y, indexing="ij"), axis=-1).reshape(-1, 2)
        xy = xy + self.h_m[:2] * [1.234e-4, 2.718e-4]
        kreuzungen = np.zeros((len(xy), len(z)), dtype=np.int32)
        for flaeche in raum.flaechen:
            n = flaeche.normale
            if abs(n[2]) < 1e-9:
                continue
            unten, oben = flaeche.ecken_m[:, :2].min(axis=0), flaeche.ecken_m[:, :2].max(axis=0)
            nahe = np.flatnonzero(np.all((xy >= unten) & (xy <= oben), axis=1))
            hoehe = flaeche.ecken_m[0, 2] - (xy[nahe] - flaeche.ecken_m[0, :2]) @ n[:2] / n[2]
            treffer = flaeche.enthaelt(np.column_stack([xy[nahe], hoehe]))
            kreuzungen[nahe[treffer]] += hoehe[treffer, None] > z
        return (kreuzungen % 2 == 1).reshape(self.form)

    def _wandadmittanz(self, raum: Raum, bereich_hz: tuple[float, float], luft: Luft):
        """Je Wandseite einer Randzelle die Admittanz der naechsten Flaeche."""
        mitten = exakte_mittenfrequenzen()
        mitten = mitten[(mitten >= bereich_hz[0] / 1.01) & (mitten <= bereich_hz[1] * 1.01)]
        if not len(mitten):
            raise ValueError("mittelung_hz enthaelt keine Terzmittenfrequenz")
        stoffe = {id(f.material): f.material for f in raum.flaechen}
        rest = {i: restadmittanz(m, mitten, luft) for i, m in stoffe.items()}
        # Treppenflaeche / wahre Flaeche
        treppe = np.array([np.abs(f.normale).sum() for f in raum.flaechen])
        admittanz = np.array([rest[id(f.material)] for f in raum.flaechen]) / treppe
        rand = np.pad(self.innen, 1)
        #: Liste (Achse, Zellindizes (W, 3), Admittanz (W,)) aller Wandseiten
        self.waende = []
        #: Je Schwinger und Wandrichtung (Achse, Zellindizes (W, 3), 1 / Treppenfaktor, Schwinger)
        self.schwinger = []
        for achse in range(3):
            for seite in (-1, 1):
                nachbar = np.roll(rand, -seite, axis=achse)[1:-1, 1:-1, 1:-1]
                zellen = np.argwhere(self.innen & ~nachbar)
                punkte = self.ursprung_m + (zellen + 0.5) * self.h_m
                punkte[:, achse] += seite * self.h_m[achse] / 2
                bester = np.full(len(zellen), np.inf)
                nummer = np.full(len(zellen), -1)
                for nr, flaeche in enumerate(raum.flaechen):
                    if flaeche.normale[achse] * seite > -1e-9:
                        continue  # Flaeche zeigt nicht zu dieser Zellseite
                    entfernung = flaeche.entfernung_m(punkte)
                    naeher = entfernung < bester
                    bester[naeher], nummer[naeher] = entfernung[naeher], nr
                # Zellen ohne passende Flaeche (-1) bekommen eine harte Wand
                self.waende.append((achse, zellen, np.append(admittanz, 0.0)[nummer]))
                stoff = np.array([id(f.material) for f in raum.flaechen] + [0])[nummer]
                for i, material in stoffe.items():
                    if material.schwinger is not None and np.any(stoff == i):
                        w = stoff == i
                        self.schwinger.append(
                            (achse, zellen[w], 1 / treppe[nummer[w]], material.schwinger)
                        )

    def gewichte(self, punkt_m) -> tuple[tuple[np.ndarray, ...], np.ndarray]:
        """Interpolation am Punkt: Zellindizes und Gewichte (kubisch, an Waenden linear)."""
        lage = (np.asarray(punkt_m, dtype=float) - self.ursprung_m) / self.h_m - 0.5
        for stuetzen in (np.arange(-1, 3), np.arange(0, 2)):
            basis = np.floor(lage + 1e-9).astype(int)
            rest = lage - basis
            je_achse = [
                np.array(
                    [np.prod([(r - k) / (j - k) for k in stuetzen if k != j]) for j in stuetzen]
                )
                for r in rest
            ]
            versatz = np.stack(np.meshgrid(stuetzen, stuetzen, stuetzen, indexing="ij"), axis=-1)
            zellen = (basis + versatz).reshape(-1, 3)
            gewicht = np.einsum("i,j,k->ijk", *je_achse).ravel()
            gueltig = np.all((zellen >= 0) & (zellen < self.form), axis=1)
            gueltig[gueltig] = self.innen[tuple(zellen[gueltig].T)]
            if gueltig.all():
                break
        summe = gewicht[gueltig].sum()
        if summe < 1e-3:
            raise ValueError(f"Punkt {np.asarray(punkt_m).tolist()} liegt nicht im Raum")
        return tuple(zellen[gueltig].T), gewicht[gueltig] / summe


@dataclass(frozen=True, eq=False)
class WellenAntwort:
    """Antwort auf eine Punktquelle, deren Freifelddruck in 1 m Abstand `anregung` ist."""

    druck: np.ndarray  # (P, T)
    anregung: np.ndarray  # (T,)
    zeitschritt_s: float
    f_max_hz: float

    def uebertragung(self, frequenz_hz) -> np.ndarray:
        """Komplexe Uebertragungsfunktion (P, F); im Freifeld exp(-j*k*r) / r mit r in m."""
        f = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
        zeit = np.arange(len(self.anregung)) * self.zeitschritt_s
        zaehler = np.empty((len(self.druck), len(f)), dtype=complex)
        nenner = np.empty(len(f), dtype=complex)
        for i in range(0, len(f), 256):
            dreher = np.exp(-2j * np.pi * np.outer(zeit, f[i : i + 256]))
            zaehler[:, i : i + 256] = self.druck @ dreher
            nenner[i : i + 256] = self.anregung @ dreher
        return zaehler / nenner


def wellenantwort(
    position_m,
    punkte_m,
    raum: Raum,
    dauer_s: float | None = None,
    f_max_hz: float = 250.0,
    punkte_je_wellenlaenge: float = 10.0,
    luft: Luft | None = None,
    kerne: int | None = None,
    mittelung_hz: tuple[float, float] | None = None,
) -> WellenAntwort:
    """FDTD-Rechnung fuer eine Punktquelle; das Ergebnis gilt von 20 Hz bis f_max_hz.

    dauer_s: ohne Angabe die Nachhallzeit nach Sabine, begrenzt auf 0,5 bis 5 s. Ist der Schall
        am Ende nicht abgeklungen, sind schmale Resonanzen im Spektrum verbreitert.
    punkte_je_wellenlaenge: bei f_max_hz; mit 10 ist die Welle bei f_max_hz bis zu 1,1 % zu
        langsam, der Fehler sinkt quadratisch mit der Frequenz und der Punktzahl.
    kerne: Zahl der Threads, aendert das Ergebnis nicht.
    mittelung_hz: Bereich der Terzmittenfrequenzen, ueber die der Absorptionsgrad gemittelt wird;
        ohne Angabe alle bis f_max_hz.
    """
    if f_max_hz <= 20 or punkte_je_wellenlaenge < 4:
        raise ValueError("f_max_hz muss ueber 20 Hz liegen, mindestens 4 Punkte je Wellenlaenge")
    punkte = np.atleast_2d(np.asarray(punkte_m, dtype=float))
    luft = luft or Luft()
    c = luft.schallgeschwindigkeit_m_s
    gitter = Gitter(raum, c / (f_max_hz * punkte_je_wellenlaenge), f_max_hz, luft, mittelung_hz)
    dt = SICHERHEIT / (c * np.sqrt(np.sum(1 / gitter.h_m**2)))
    if dauer_s is None:
        dauer_s = _dauer(raum, f_max_hz)
    schritte = int(np.ceil(dauer_s / dt))

    # Ricker-Puls: kein Gleichanteil, sonst bliebe im Raum ein Ueberdruck zurueck
    f_mitte = f_max_hz / 2
    a = (np.pi * f_mitte * (np.arange(schritte) * dt - 1.5 / f_mitte)) ** 2
    anregung = (1 - 2 * a) * np.exp(-a)

    courant = c * dt / gitter.h_m
    alt, neu, rechne = _schrittfunktion(gitter, courant)
    schwinger = _schwingerfunktion(gitter, courant, dt, luft)
    quell_zellen, quell_gewicht = gitter.gewichte(position_m)
    verlust = _verlust(gitter, courant)[quell_zellen]
    # Punktquelle: Quellterm 4*pi*S(t)*delta(x), S ist der Freifelddruck in 1 m Abstand
    quell_faktor = 4 * np.pi * (c * dt) ** 2 / np.prod(gitter.h_m) * quell_gewicht / (1 + verlust)
    quell_index = tuple(i + 1 for i in quell_zellen)
    empfang = [gitter.gewichte(p) for p in punkte]
    empfang = [(tuple(i + 1 for i in zellen), g) for zellen, g in empfang]

    druck = np.zeros((len(punkte), schritte))
    kerne = kerne or min(8, os.cpu_count() or 1)
    with ThreadPoolExecutor(kerne) as pool:
        for n in range(schritte):
            for p, (index, gewicht) in enumerate(empfang):
                druck[p, n] = neu[index] @ gewicht
            rechne(pool, neu, alt)
            schwinger(neu, alt)
            alt[quell_index] += quell_faktor * anregung[n]
            alt, neu = neu, alt
    return WellenAntwort(druck, anregung, dt, f_max_hz)


def schalldruck_wellen(
    quellen: Sequence[Quelle], punkte_m, frequenz_hz, raum: Raum, **optionen
) -> np.ndarray:
    """Komplexer Schalldruck (Effektivwert, Pa), Form (P, F); eine FDTD-Rechnung je Quellenort.

    optionen: siehe `wellenantwort`.
    """
    punkte = _pruefe(quellen, punkte_m)
    f = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
    f_max = optionen.get("f_max_hz", 250.0)
    if np.any(f <= 0) or np.any(f > 1.13 * f_max):  # obere Grenze des hoechsten Terzbands
        raise ValueError("Frequenzen muessen zwischen 0 und f_max_hz liegen")
    if any(q.richtcharakteristik is not kugel for q in quellen):
        warnings.warn("FDTD rechnet alle Quellen ungerichtet", stacklevel=2)
    orte: dict[tuple, np.ndarray] = {}
    summe = np.zeros((len(punkte), len(f)), dtype=complex)
    for q in quellen:
        ort = tuple(np.asarray(q.position_m, dtype=float).tolist())
        if ort not in orte:
            orte[ort] = wellenantwort(ort, punkte, raum, **optionen).uebertragung(f)
        pegel = terzwerte_bei(q.pegel_1m_db, f) + q.verstaerkung_db
        signal = P_BEZUG_PA * 10 ** (pegel / 20) * np.exp(-2j * np.pi * f * q.verzoegerung_s)
        summe += orte[ort] * (-signal if q.invertiert else signal)
    return summe


def terzpegel_wellen(quellen: Sequence[Quelle], punkte_m, raum: Raum, **optionen) -> np.ndarray:
    """Terzpegel in dB, Form (P, 28); nan fuer Baender oberhalb von f_max_hz."""
    mitten = exakte_mittenfrequenzen()
    anzahl = np.count_nonzero(mitten <= optionen.get("f_max_hz", 250.0) * 1.01)
    unten, oben = bandgrenzen(mitten[:anzahl])
    # Je Band 64 Stuetzstellen (Mittelpunktsregel), Abstand 0,07 Hz bei 20 Hz bis 0,9 Hz bei 250 Hz
    raster = unten[:, None] + (oben - unten)[:, None] * (np.arange(64) + 0.5) / 64
    p = schalldruck_wellen(quellen, punkte_m, raster.ravel(), raum, **optionen)
    energie = np.mean(np.abs(p.reshape(len(p), anzahl, 64)) ** 2, axis=2)
    ergebnis = np.full((len(p), len(mitten)), np.nan)
    with np.errstate(divide="ignore"):
        ergebnis[:, :anzahl] = 10 * np.log10(energie / P_BEZUG_PA**2)
    return ergebnis


def _dauer(raum: Raum, f_max_hz: float) -> float:
    mitten = exakte_mittenfrequenzen()
    mitten = mitten[mitten <= f_max_hz * 1.01]
    absorption = sum(
        f.flaeche_m2 * np.mean(terzwerte_bei(f.material.absorptionsgrad, mitten))
        for f in raum.flaechen
    )
    return float(np.clip(SABINE_KONSTANTE * raum.volumen_m3 / max(absorption, 1e-9), 0.5, 5.0))


def _verlust(gitter: Gitter, courant: np.ndarray) -> np.ndarray:
    """Verlustterm je Zelle: Summe ueber ihre Wandseiten von courant * Admittanz / 2."""
    verlust = np.zeros(gitter.form)
    for achse, zellen, admittanz in gitter.waende:
        verlust[tuple(zellen.T)] += courant[achse] * admittanz / 2
    return verlust


def _schwingerfunktion(gitter: Gitter, courant: np.ndarray, dt: float, luft: Luft):
    """Zeitschritt der Schwinger: Schnelle zwischen, Auslenkung auf den Druckzeitpunkten.

    M * (v+ - v-) / dt + R * (v+ + v-) / 2 + K * s = p(n), Druck in Pa und Schnelle mal rho*c.
    Der Druck p(n+1) sinkt dadurch um courant * (v+ - v-) / (1 + g). p gilt in der Zellmitte; die
    halbe Zelle Luft bis zur Wand schwingt als Zusatzmasse mit.
    """
    verlust = _verlust(gitter, courant)
    dichte = luft.kennimpedanz_pa_s_m / luft.schallgeschwindigkeit_m_s
    gruppen = []
    for achse, zellen, anteil, s in gitter.schwinger:
        # Leichter als die Luft einer Zelle: das explizite Schema waere instabil
        luft_kg_m2 = gitter.h_m[achse] * dichte
        if s.masse_kg_m2 < 2 * luft_kg_m2:
            raise ValueError("Schwinger ist zu leicht fuer die Maschenweite")
        if 2 * np.pi * s.resonanz_hz * dt > 0.5:
            raise ValueError("Resonanz des Schwingers liegt zu hoch fuer den Zeitschritt")
        wand = s.masse_kg_m2 / luft.kennimpedanz_pa_s_m / dt
        masse = wand + anteil * luft_kg_m2 / 2 / luft.kennimpedanz_pa_s_m / dt
        reibung = s.reibung_pa_s_m / luft.kennimpedanz_pa_s_m / 2
        feder = wand * (2 * np.pi * s.resonanz_hz * dt) ** 2  # fuer Auslenkung in v * dt
        index = tuple(zellen.T)
        gruppen.append(
            (
                tuple(i + 1 for i in index),
                courant[achse] * anteil / (1 + verlust[index]),
                (masse - reibung) / (masse + reibung),
                1 / (masse + reibung),
                feder,
                np.zeros((2, len(zellen))),
            )
        )

    def rechne(p: np.ndarray, ziel: np.ndarray):
        for index, faktor, k_alt, k_druck, feder, zustand in gruppen:
            v, s = zustand
            neu = k_alt * v + k_druck * (p[index] - feder * s)
            ziel[index] -= faktor * (neu - v)
            s += neu
            v[:] = neu

    return rechne


def _schrittfunktion(gitter: Gitter, courant: np.ndarray):
    """Zwei Druckfelder mit Randzelle und die Funktion fuer einen Zeitschritt.

    Aussenzellen bleiben immer 0; harte Waende entstehen, indem ihr Nachbarbeitrag entfaellt:
    p(n+1) * (1 + g) = 2 p(n) + Summe_Nachbarn(courant^2 * (p_nb - p)) - (1 - g) * p(n-1)
    """
    quadrat = courant**2
    innen = np.pad(gitter.innen, 1)
    nachbarn = np.zeros(gitter.form)
    for achse in range(3):
        for seite in (-1, 1):
            nachbarn += quadrat[achse] * np.roll(innen, seite, axis=achse)[1:-1, 1:-1, 1:-1]
    g = _verlust(gitter, courant)
    k_nachbar = gitter.innen / (1 + g)
    k_mitte = (2 - nachbarn) * k_nachbar
    k_alt = (1 - g) * k_nachbar

    m = slice(1, -1)
    dicke = max(1, ZELLEN_JE_BLOCK // int(gitter.form[1] * gitter.form[2]))
    bloecke = [(i, min(i + dicke, gitter.form[0])) for i in range(0, gitter.form[0], dicke)]
    puffer = [np.empty((2, bis - von, *gitter.form[1:])) for von, bis in bloecke]

    def block(nr: int, p: np.ndarray, ziel: np.ndarray):
        """Rechnet in `ziel`, das vorher p(n-1) enthaelt."""
        von, bis = bloecke[nr]
        s, t = puffer[nr]
        x = slice(von + 1, bis + 1)
        np.add(p[von:bis, m, m], p[von + 2 : bis + 2, m, m], out=s)
        s *= quadrat[0]
        np.add(p[x, :-2, m], p[x, 2:, m], out=t)
        t *= quadrat[1]
        s += t
        np.add(p[x, m, :-2], p[x, m, 2:], out=t)
        t *= quadrat[2]
        s += t
        s *= k_nachbar[von:bis]
        np.multiply(p[x, m, m], k_mitte[von:bis], out=t)
        s += t
        z = ziel[x, m, m]
        z *= k_alt[von:bis]
        np.subtract(s, z, out=z)

    def rechne(pool: ThreadPoolExecutor, p: np.ndarray, ziel: np.ndarray):
        if len(bloecke) == 1:
            block(0, p, ziel)
        else:
            list(pool.map(lambda nr: block(nr, p, ziel), range(len(bloecke))))

    return np.zeros(innen.shape), np.zeros(innen.shape), rechne
