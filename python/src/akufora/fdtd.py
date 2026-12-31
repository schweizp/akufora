# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 4: Bassbereich wellenbasiert mit FDTD im Zeitbereich (Pflichtenheft F14).

Loest die Wellengleichung fuer den Schalldruck auf einem Quadergitter (7-Punkte-Schema). Die
Zellen fuellen die umschliessende Box der Raumhuelle genau aus, achsparallele Aussenwaende
liegen damit exakt. Schraege Flaechen schneiden Zellen: Diese rechnen mit ihrem Volumen im Raum
und dem offenen Anteil ihrer Seiten (Finite Volumen), Raumvolumen und Wandflaeche stimmen dadurch.
Raummoden zwischen schraegen Waenden liegen etwas zu tief: rund 0,5 % bei 6 m Wandabstand und
0,23 m Maschenweite, etwa proportional zur Maschenweite.

Annahmen: Waende lokal reagierend. Ihre Admittanz folgt dem Absorptionsgrad je Terz: ein reeller
Leitwert, parallel dazu gedaempfte Resonanzkreise im Terzabstand (`Wandadmittanz`). Der
Absorptionsgrad legt die Phase nicht fest; gewaehlt wird ein kleiner Blindanteil. Hat das Material
einen Schwinger, liegt dessen Admittanz ebenfalls parallel und die uebrigen Anteile sinken so, dass
der Absorptionsgrad erhalten bleibt.
Gerichtete Quellen sind Punktquellen aus Monopol, Dipolen und Quadrupolen, die im Fernfeld die
Richtcharakteristik ergeben; feinere Strukturen entfallen mit Warnung. Nahe der Quelle (unter etwa
einer Viertel Wellenlaenge) gilt das Nahfeld dieser Punktquelle, nicht das des Gehaeuses.
Luftdaempfung wird vernachlaessigt (bis 250 Hz etwa 1 dB/km). Hindernisse, die duenner als eine
Zelle sind, trennen die Zellen beidseits vollstaendig; ihre Raender und Oeffnungen darin sind nur
auf etwa eine halbe Zelle genau.
"""

import os
import threading
import time
import warnings
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft, rfftfreq
from scipy.optimize import brentq, least_squares
from scipy.sparse import csr_array

from akufora import fortschritt, kern
from akufora.baender import bandgrenzen, exakte_mittenfrequenzen, terzwerte_bei
from akufora.direktschall import P_BEZUG_PA, Quelle, _pruefe
from akufora.filter import frequenzgang
from akufora.geometrie import Material, Raum
from akufora.luft import Luft
from akufora.statistik import SABINE_KONSTANTE

SICHERHEIT = 0.995  # Zeitschritt relativ zur Stabilitaetsgrenze
LINIEN_JE_BLOCK = 300_000  # Abtastlinien, die auf einmal geschnitten werden
ZELLEN_JE_BLOCK = 100_000  # Bloecke passen in den Cache und werden parallel gerechnet
EINZELNE_JE_BLOCK = 20_000  # dasselbe fuer geschnittene Zellen
WANDSEITEN_JE_BLOCK = 20_000  # und fuer die Resonanzkreise der Waende
SCHRITTE_JE_AUFRUF = 512  # so viele rechnet der C++-Kern mindestens am Stueck
THREADZAHLEN = (4, 6, 8, 12, 16)  # probiert `_Threadwahl` neben allen Prozessorkernen
UNTERTEILUNG = 8  # Abtastung geschnittener Zellen in x und y
VOLUMEN_MIN = 0.02  # kleinere Zellreste entfallen
# Kleiner Versatz in Zellen, damit keine Abtastlinie genau durch eine Kante laeuft
VERSATZ = np.array([1.234e-5, 2.718e-5, 3.142e-5])
# Nur in Hindernissen, deren Dicke laengs einer Achse darunter liegt (in Zellen), kann eine Zelle
# mit der Mitte im Hindernis auf beiden Seiten Luft enthalten
DUENN = 3.0
# Kugelfunktionen vom Grad 2 als symmetrische Matrizen Q: n^T * Q * n, in der Reihenfolge
# xy, yz, zx, x^2 - y^2, 2*z^2 - x^2 - y^2
QUADRUPOLE = (
    np.sqrt(15)
    / 2
    * np.array(
        [
            [[0, 1, 0], [1, 0, 0], [0, 0, 0]],
            [[0, 0, 0], [0, 0, 1], [0, 1, 0]],
            [[0, 0, 1], [0, 0, 0], [1, 0, 0]],
            [[1, 0, 0], [0, -1, 0], [0, 0, 0]],
            np.diag([-1, -1, 2]) / np.sqrt(3),
        ]
    )
)
RUNDUNG_MAX = 3e-5  # darueber mit doppelter Genauigkeit
MULTIPOL_MIN = 1e-4  # schwaechere Anteile der Richtcharakteristik entfallen
# Gemeinsamer Lauf mehrerer Quellen: groesster Fehler der Signale je Frequenz, bezogen auf die
# ganze Anlage (0,01 entspricht 0,1 dB), und die Laengen in s, die vor und nach dem Puls infrage
# kommen
SIGNALFEHLER_MAX = 0.01
VORLAUF_S = (0.03, 0.06, 0.12, 0.25)
NACHLAUF_S = (0.03, 0.06, 0.12, 0.25, 0.5, 1.0)
GUETE = 3.0  # der Resonanzkreise; schmalere lassen den Absorptionsgrad zwischen Terzen wellen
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


def _multipole(richtung: np.ndarray) -> list[np.ndarray]:
    """Reelle Kugelfunktionen der Grade 0 bis 2 je Richtung (R, 3), quadratisches Mittel 1.

    Es sind homogene Polynome; mit d/dx, d/dy, d/dz statt x, y, z beschreiben sie Multipolquellen.
    """
    return [
        np.ones((len(richtung), 1)),
        np.sqrt(3) * richtung,
        np.einsum("ri,qij,rj->rq", richtung, QUADRUPOLE, richtung),
    ]


def multipolanteile(quelle: Quelle, frequenz_hz: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
    """Zerlegt die Richtcharakteristik im Raumsystem: Anteile (2*l+1, F) je Grad l.

    Zweites Ergebnis: relativer Rest je Frequenz (Effektivwert ueber alle Richtungen).
    """
    # Integriert Polynome bis Grad 23 exakt
    hoehe, gewicht = np.polynomial.legendre.leggauss(12)
    winkel = 2 * np.pi * (np.arange(24) + 0.5) / 24
    radius = np.sqrt(1 - hoehe**2)[:, None]
    richtung = np.stack(
        [radius * np.cos(winkel), radius * np.sin(winkel), np.repeat(hoehe[:, None], 24, axis=1)],
        axis=-1,
    ).reshape(-1, 3)
    gewicht = np.repeat(gewicht, 24) / 48
    muster = quelle.richtcharakteristik(richtung @ quelle.drehmatrix(), frequenz_hz)
    basis = _multipole(richtung)
    anteile = [(b * gewicht[:, None]).T @ muster for b in basis]
    rest = muster - sum(b @ a for b, a in zip(basis, anteile, strict=True))
    energie, rest = (gewicht @ np.abs(m) ** 2 for m in (muster, rest))
    return anteile, np.sqrt(rest / np.maximum(energie, 1e-300))


def _stuetzen(zellen: int, je_zelle: int) -> np.ndarray:
    return (np.arange(zellen * je_zelle) + 0.5) / je_zelle


@dataclass(frozen=True, eq=False)
class Wandadmittanz:
    """Bezogene Admittanz aus Leitwert und parallelen Resonanzkreisen der Guete GUETE.

    Alle Anteile sind nicht negativ, die Wand kann also keine Energie abgeben.
    """

    leitwert: float
    staerke: np.ndarray  # (K,) Admittanz jedes Kreises bei seiner Resonanz
    resonanz_hz: np.ndarray  # (K,)

    def __call__(self, frequenz_hz) -> np.ndarray:
        f = np.asarray(frequenz_hz, dtype=float)[..., None]
        kreise = 1 / (1 + 1j * GUETE * (f / self.resonanz_hz - self.resonanz_hz / f))
        return self.leitwert + kreise @ self.staerke


def wandadmittanz(material: Material, f_max_hz: float, luft: Luft) -> Wandadmittanz:
    """Admittanz neben dem Schwinger, passend zum Absorptionsgrad jeder Terz bis f_max_hz."""
    mitten = exakte_mittenfrequenzen()
    # Eine Terz ueber f_max_hz hinaus, damit auch dessen Band oben richtig endet
    kreise = mitten[: np.count_nonzero(mitten <= f_max_hz * 1.01) + 1]
    mitten = kreise[:-1]
    alpha = terzwerte_bei(material.absorptionsgrad, mitten)
    if material.schwinger is None and np.ptp(alpha) < 1e-9:
        leitwert = admittanz_aus_absorption(float(alpha[0]))
        return Wandadmittanz(leitwert, np.zeros(len(kreise)), kreise)

    # Drei Stuetzstellen je Terz, sonst wellt sich der Verlauf zwischen den Mittenfrequenzen
    f = (mitten[:, None] * 10 ** (np.array([-1, 0, 1]) / 30)).ravel()
    alpha = terzwerte_bei(material.absorptionsgrad, f)
    fest = np.zeros(len(f), dtype=complex)
    if material.schwinger is not None:
        fest += luft.kennimpedanz_pa_s_m / material.schwinger.impedanz_pa_s_m(f)
    einheit = 1 / (1 + 1j * GUETE * (f[:, None] / kreise - kreise / f[:, None]))
    matrix = np.column_stack([np.ones(len(f)), einheit])
    bezug = np.maximum(alpha, 0.01)
    blind = 0.005 * 8 / bezug  # schwache Forderung nach kleinem Blindanteil

    knoten, gewicht = np.polynomial.legendre.leggauss(200)
    mu, gewicht = (knoten + 1) / 2, gewicht * 4 * ((knoten + 1) / 2) ** 2

    def abweichung(x):
        y = matrix @ x
        return np.concatenate([(absorption_diffus(y + fest) - alpha) / bezug, blind * y.imag])

    def ableitung(x):
        y = (matrix @ x + fest)[:, None]
        nenner = np.abs(mu + y) ** 2
        nach_re = (1 / nenner - 2 * y.real * (mu + y.real) / nenner**2) @ gewicht
        nach_im = (-2 * y.real * y.imag / nenner**2) @ gewicht
        oben = nach_re[:, None] * matrix.real + nach_im[:, None] * matrix.imag
        return np.vstack([oben / bezug[:, None], blind[:, None] * matrix.imag])

    skala = max(float(alpha.mean()) / 8, 1e-3)
    start = np.full(matrix.shape[1], skala / 3)
    x = least_squares(abweichung, start, ableitung, bounds=(0, 1), x_scale=skala).x
    x[x < 1e-3 * x.max()] = 0  # auf der Schranke, bis auf Rundung
    ergebnis = Wandadmittanz(float(x[0]), x[1:], kreise)
    if np.mean(absorption_diffus(ergebnis(f) + fest) - alpha) > 0.01:
        warnings.warn(
            f"Schwinger von '{material.name}' absorbiert mehr als der Absorptionsgrad angibt",
            stacklevel=2,
        )
    return ergebnis


class Gitter:
    """Raum als Zellen: `innen` (X, Y, Z), Zellmasse `h_m` (3,) und Wandverluste.

    mittelung_hz: Mit Angabe gilt je Material ein fester Absorptionsgrad, gemittelt ueber die
        Terzbaender mit Mittenfrequenz in diesem Bereich; ohne Angabe der Wert je Terz.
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
            raise ValueError("FDTD braucht eine geschlossene Hülle: " + "; ".join(fehler))
        ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
        self.ursprung_m = ecken.min(axis=0)
        masse = ecken.max(axis=0) - self.ursprung_m
        self.form = np.maximum(np.ceil(masse / maschenweite_m - 1e-9).astype(int), 1)
        self.h_m = masse / self.form
        self.raum = raum
        self._schneide(raum)
        self._waende(raum, f_max_hz, mittelung_hz, luft or Luft())

    @property
    def volumen_m3(self) -> float:
        return float(self.volumen.sum() * np.prod(self.h_m))

    def _schneide(self, raum: Raum):
        """Volumenanteil jeder Zelle im Raum und offener Anteil jeder Zellflaeche.

        Beides folgt aus senkrechten Linien: in z exakt, in x und y durch Abtastung.
        """
        nx, ny, _ = self.form
        x, y = (_stuetzen(n, UNTERTEILUNG) for n in (nx, ny))
        anteil, unterseite = self._linien(raum, x, y, (nx, ny))
        self.volumen = np.where(anteil > VOLUMEN_MIN, anteil, 0.0)
        #: Zellen, die ganz oder teilweise im Raum liegen
        self.innen = self.volumen > 0
        fein = 4 * UNTERTEILUNG
        offen_x, _ = self._linien(raum, np.arange(1.0, nx), _stuetzen(ny, fein), (nx - 1, ny))
        offen_y, _ = self._linien(raum, _stuetzen(nx, fein), np.arange(1.0, ny), (nx, ny - 1))
        #: Je Achse der offene Anteil (n + 1 Flaechen laengs der Achse); am Rand der Box 0
        self.offen = []
        for achse, werte in enumerate((offen_x, offen_y, unterseite[:, :, 1:])):
            rand = np.moveaxis(np.pad(self.innen, 1), achse, 0)[:, 1:-1, 1:-1]
            offen = np.zeros(rand[1:].shape)
            offen[1:-1] = np.moveaxis(werte, achse, 0)
            offen *= rand[1:] & rand[:-1]
            offen[offen > 1 - 1e-6] = 1.0
            self.offen.append(np.moveaxis(offen, 0, achse))
        self.volumen[self.volumen > 1 - 1e-6] = 1.0
        self._trenne(raum)
        self.kanal = self._begrenze()

    def _trenne(self, raum: Raum):
        """Macht duenne Hindernisse dicht.

        Offen bleiben nur Verbindungen, deren Strecke zwischen den Zellmitten kein Hindernis
        kreuzt; Zellen, deren Mitte in einem duennen Hindernis liegt, entfallen. Damit fuehrt kein
        Weg durch ein geschlossenes Hindernis. Luft, die von ihrer Zellmitte aus dahinter liegt,
        geht samt den Oeffnungen laengs des Hindernisses an die Nachbarzelle ueber: Deren Volumen-
        und Seitenanteile koennen dadurch ueber 1 liegen.
        """
        gesperrt = [np.zeros(o.shape, dtype=bool) for o in self.offen]
        entfaellt = np.zeros(self.form, dtype=bool)
        #: Zellen, deren Mitte im Raum liegt
        self.mitte_frei = np.zeros(self.form, dtype=bool)
        abgabe = np.zeros((3, 2, *self.form))  # Volumenanteil je Achse und Richtung (-, +)
        for achse in range(3):
            quer = [a for a in range(3) if a != achse]
            stuetzen = [_stuetzen(self.form[a], 1) for a in quer]
            linie, ort, anteil = self._schnitte(raum, achse, *stuetzen)
            anteil = anteil**2  # verteilt schraege Hindernisse auf die Achsen
            rang = np.arange(len(linie)) - np.searchsorted(linie, linie)
            mitten = _stuetzen(self.form[achse], 1) + VERSATZ[achse]
            if achse == 2:
                zahl = np.zeros((self.form[0] * self.form[1], self.form[2] + 1), dtype=int)
                np.add.at(zahl, (linie, np.searchsorted(mitten, ort)), 1)
                self.mitte_frei[:] = (np.cumsum(zahl, axis=1)[:, :-1] % 2).reshape(self.form)
            # Hindernis: vom Austritt aus dem Raum bis zum naechsten Eintritt auf derselben Linie
            i = np.flatnonzero((rang[:-1] % 2 == 1) & (linie[1:] == linie[:-1]))
            i = i[ort[i + 1] - ort[i] < DUENN]
            von, bis, gewicht = ort[i], ort[i + 1], (anteil[i] + anteil[i + 1]) / 2
            spalte = np.unravel_index(linie[i], self.form[quer])
            erste, danach = np.searchsorted(mitten, von), np.searchsorted(mitten, bis)

            def index(nr, w, achse=achse, spalte=spalte):
                stelle = [s[w] for s in spalte]
                stelle.insert(achse, nr)
                return tuple(stelle)

            # Hindernis zwischen zwei Zellmitten
            w = np.flatnonzero((erste == danach) & (erste > 0) & (erste < self.form[achse]))
            grenze = erste[w]
            gesperrt[achse][index(grenze, w)] = True
            hinten = np.clip(grenze - bis[w], 0, 1) * gewicht[w]
            np.maximum.at(abgabe[achse, 1], index(grenze - 1, w), hinten)
            vorn = np.clip(von[w] - grenze, 0, 1) * gewicht[w]
            np.maximum.at(abgabe[achse, 0], index(grenze, w), vorn)
            # Hindernis um eine oder mehrere Zellmitten
            for k in range(int(np.max(danach - erste, initial=0))):
                w = np.flatnonzero(erste + k < danach)
                nr = erste[w] + k
                stelle = index(nr, w)
                entfaellt[stelle] = True
                abgabe[achse, 0][stelle] = np.clip(von[w] - nr, 0, 1) * gewicht[w]
                abgabe[achse, 1][stelle] = np.clip(nr + 1 - bis[w], 0, 1) * gewicht[w]
        if not entfaellt.any() and not any(g.any() for g in gesperrt):
            return

        offen = [np.moveaxis(o, a, 0) for a, o in enumerate(self.offen)]
        bleibt = self.innen & ~entfaellt
        ersatz = np.zeros_like(abgabe)
        for achse in range(3):
            ziel = np.moveaxis(np.pad(bleibt, 1), achse, 0)[:, 1:-1, 1:-1]
            for seite, nachbar, flaeche in (
                (0, ziel[:-2], offen[achse][:-1]),
                (1, ziel[2:], offen[achse][1:]),
            ):
                abgabe[achse, seite] *= np.moveaxis(nachbar, 0, achse)
                ersatz[achse, seite] = np.moveaxis(nachbar * flaeche, 0, achse)
        # Entfallende Zellen geben alles ab, notfalls durch ihre offenen Seiten
        abgabe = np.where(entfaellt & (abgabe.sum(axis=(0, 1)) <= 0), ersatz, abgabe)
        summe = abgabe.sum(axis=(0, 1))
        teiler = np.where(summe > 0, summe, 1.0)
        hoechstens = np.where(entfaellt, self.volumen, np.minimum(summe, self.volumen / 2))
        abgabe *= hoechstens / teiler

        for achse in range(3):
            offen[achse][np.moveaxis(gesperrt[achse], achse, 0)] = 0
        zuwachs = [np.zeros(o.shape) for o in offen]
        for achse, seite in np.argwhere(abgabe.any(axis=(2, 3, 4))):
            gabe = abgabe[achse, seite]
            schritt = 2 * seite - 1
            self.volumen -= gabe
            self.volumen += np.roll(gabe, schritt, axis=achse)  # am Rand der Box ist gabe 0
            for laengs in range(3):
                if laengs != achse:
                    g = np.moveaxis(gabe, laengs, 0)
                    seitlich = np.zeros(offen[laengs].shape)
                    seitlich[1:-1] = np.minimum(g[1:], g[:-1])
                    seitlich = np.minimum(seitlich, offen[laengs])
                    zuwachs[laengs] -= seitlich
                    verschoben = np.roll(np.moveaxis(seitlich, 0, laengs), schritt, axis=achse)
                    zuwachs[laengs] += np.moveaxis(verschoben, laengs, 0)
        self.volumen[entfaellt] = 0
        self.innen = self.volumen > 0
        for achse in range(3):
            da = np.moveaxis(self.innen, achse, 0)
            offen[achse][1:-1] *= da[1:] & da[:-1]
            offen[achse] += np.where(offen[achse] > 0, zuwachs[achse], 0)
            np.maximum(offen[achse], 0, out=offen[achse])
            offen[achse][np.abs(offen[achse] - 1) < 1e-6] = 1.0
        self.volumen[np.abs(self.volumen - 1) < 1e-6] = 1.0

    def _begrenze(self) -> list[np.ndarray]:
        """Offene Anteile fuer den Schallfluss, bei kleinen Zellresten verkleinert.

        Das Schema ist stabil, wenn je Zelle Summe(courant^2 * offener Anteil) <= 2 * Volumen gilt.
        Verkleinert werden nur die groessten Oeffnungen; Volumen und Wandflaeche bleiben exakt.
        """
        quadrat = (SICHERHEIT / self.h_m) ** 2 / np.sum(1 / self.h_m**2)
        flaechen = [
            np.moveaxis(np.moveaxis(offen, achse, 0)[teil], 0, achse)
            for achse, offen in enumerate(self.offen)
            for teil in (slice(None, -1), slice(1, None))
        ]
        gewicht = np.repeat(quadrat, 2)
        summe = sum(g * f for g, f in zip(gewicht, flaechen, strict=True))
        zu_klein = np.nonzero(summe > 2 * self.volumen * (1 + 1e-12))
        werte = np.array([f[zu_klein] for f in flaechen])
        ziel = 2 * self.volumen[zu_klein]
        unten, oben = np.zeros(len(ziel)), werte.max(axis=0, initial=1.0)
        for _ in range(40):  # Obergrenze je Zelle durch Halbieren
            mitte = (unten + oben) / 2
            passt = gewicht @ np.minimum(werte, mitte) <= ziel
            unten, oben = np.where(passt, mitte, unten), np.where(passt, oben, mitte)
        grenze = np.full(self.form, np.inf)
        grenze[zu_klein] = unten
        kanal = []
        for achse, offen in enumerate(self.offen):
            g = np.pad(
                np.moveaxis(grenze, achse, 0), ((1, 1), (0, 0), (0, 0)), constant_values=np.inf
            )
            kanal.append(np.minimum(offen, np.moveaxis(np.minimum(g[1:], g[:-1]), 0, achse)))
        return kanal

    def _schnitte(self, raum: Raum, achse: int, x, y) -> tuple[np.ndarray, ...]:
        """Schnittpunkte achsparalleler Linien mit den Raumflaechen.

        x, y: Lage der Linien in den beiden anderen Achsen, in Zellen. Rueckgabe, sortiert nach
        Linie und Ort: Nummer der Linie, Ort laengs der Achse in Zellen, |Normale| in Achsrichtung.
        """
        quer = [a for a in range(3) if a != achse]
        x, y = (
            self.ursprung_m[a] + (np.asarray(w) + VERSATZ[a]) * self.h_m[a]
            for a, w in zip(quer, (x, y), strict=True)
        )
        if raum._kern:
            linie, ort, normale = raum._kern.schnitte(achse, x, y)
            return linie, (ort - self.ursprung_m[achse]) / self.h_m[achse], normale
        linien, orte, normalen = [np.empty(0, dtype=int)], [np.empty(0)], [np.empty(0)]
        for flaeche in raum.flaechen:
            n, ecken = flaeche.normale, flaeche.ecken_m
            if abs(n[achse]) < 1e-9:
                continue
            unten, oben = ecken[:, quer].min(axis=0), ecken[:, quer].max(axis=0)
            i, j = (
                np.arange(np.searchsorted(w, u), np.searchsorted(w, o, side="right"))
                for w, u, o in zip((x, y), unten, oben, strict=True)
            )
            if not (len(i) and len(j)):
                continue
            nahe = np.add.outer(i * len(y), j).ravel()
            punkte = np.empty((len(nahe), 3))
            punkte[:, quer] = np.column_stack([np.repeat(x[i], len(j)), np.tile(y[j], len(i))])
            hoehe = (punkte[:, quer] - ecken[0, quer]) @ n[quer] / n[achse]
            punkte[:, achse] = ecken[0, achse] - hoehe
            treffer = flaeche.enthaelt(punkte)
            linien.append(nahe[treffer])
            orte.append(punkte[treffer, achse])
            normalen.append(np.full(np.count_nonzero(treffer), abs(n[achse])))
        linie, ort = np.concatenate(linien), np.concatenate(orte)
        ort = (ort - self.ursprung_m[achse]) / self.h_m[achse]
        folge = np.lexsort((ort, linie))
        return linie[folge], ort[folge], np.concatenate(normalen)[folge]

    def _linien(self, raum: Raum, x, y, form) -> tuple[np.ndarray, np.ndarray]:
        """Mittel ueber senkrechte Linien an x, y (in Zellen), gleich viele je Zelle in `form`.

        Rueckgabe: Anteil der Linien im Raum je Zelle und Anteil, der ihre Unterseite im Raum
        durchstoesst.
        """
        if 0 in form:
            return np.zeros((2, *form, self.form[2]))
        je_x = len(x) // form[0]
        if raum._kern:
            x, y = (
                self.ursprung_m[a] + (np.asarray(w) + VERSATZ[a]) * self.h_m[a]
                for a, w in enumerate((x, y))
            )
            return raum._kern.linienanteile(
                x, y, je_x, len(y) // form[1], self.ursprung_m[2], self.h_m[2], self.form[2]
            )
        dicke = max(1, LINIEN_JE_BLOCK // (je_x * len(y)))  # in Scheiben, spart Speicher
        teile = [
            self._linienscheibe(raum, x[i * je_x : (i + dicke) * je_x], y, je_x, form[1])
            for i in range(0, form[0], dicke)
        ]
        return tuple(np.concatenate(t) for t in zip(*teile, strict=True))

    def _linienscheibe(self, raum: Raum, x, y, je_x: int, ny: int):
        form, nz = (len(x) // je_x, ny), self.form[2]
        linie, hoehe, _ = self._schnitte(raum, 2, x, y)
        linie, hoehe = linie[::-1], hoehe[::-1]
        # Von oben gezaehlt beginnt mit jedem ungeraden Schnittpunkt der Raum und endet mit jedem
        # geraden: Laenge im Raum = Summe von +- (Stueck der Zelle unterhalb des Schnittpunkts)
        rang = np.searchsorted(-linie, -linie, side="left")
        rang = np.arange(len(linie)) - rang
        zeichen = np.where(rang % 2 == 0, 1.0, -1.0)
        zelle = np.clip(np.floor(hoehe).astype(int), 0, nz - 1)
        je_y = len(y) // ny
        saeule = linie // len(y) // je_x * form[1] + linie % len(y) // je_y
        index, anzahl = saeule * nz + zelle, form[0] * form[1] * nz
        zeichen /= je_x * je_y
        stueck = np.bincount(index, zeichen * (hoehe - zelle), anzahl).reshape(*form, nz)
        kante = np.bincount(index, zeichen, anzahl).reshape(*form, nz)
        # Alle Zellen unter dem Schnittpunkt zaehlen ganz
        unterseite = np.cumsum(kante[:, :, ::-1], axis=2)[:, :, ::-1]
        return stueck + unterseite - kante, unterseite

    def _waende(self, raum: Raum, f_max_hz: float, bereich_hz, luft: Luft):
        """Je Wandseite einer Randzelle die Admittanz der naechsten Flaeche."""
        stoffe = {id(f.material): f.material for f in raum.flaechen}
        if bereich_hz is None:
            rest = {i: wandadmittanz(m, f_max_hz, luft) for i, m in stoffe.items()}
        else:
            mitten = exakte_mittenfrequenzen()
            mitten = mitten[(mitten >= bereich_hz[0] / 1.01) & (mitten <= bereich_hz[1] * 1.01)]
            if not len(mitten):
                raise ValueError("mittelung_hz enthält keine Terzmittenfrequenz")
            rest = {
                i: Wandadmittanz(restadmittanz(m, mitten, luft), np.zeros(1), mitten[:1])
                for i, m in stoffe.items()
            }
        # Treppenflaeche / wahre Flaeche
        normalen = np.array([f.normale for f in raum.flaechen])
        treppe = np.abs(normalen).sum(axis=1)
        admittanz = np.array([rest[id(f.material)].leitwert for f in raum.flaechen]) / treppe
        #: Resonanzfrequenzen (K,) der Kreise aller Waende
        self.kreise_hz = next(iter(rest.values())).resonanz_hz
        #: Liste (Achse, Zellindizes (W, 3), Leitwert (W,), Anteil der Zellflaeche (W,))
        self.waende = []
        #: Je Wandrichtung und Material mit Kreisen (Achse, Zellindizes (W, 3), Anteil der
        #: Zellflaeche / Treppenfaktor (W,), Staerke (K,))
        self.kreise = []
        #: Je Schwinger und Wandrichtung (Achse, Zellindizes (W, 3), Anteil der Zellflaeche,
        #: 1 / Treppenfaktor, Schwinger)
        self.schwinger = []
        for achse in range(3):
            offen = np.moveaxis(self.offen[achse], achse, 0)
            beide = {-1: np.moveaxis(offen[:-1], 0, achse), 1: np.moveaxis(offen[1:], 0, achse)}
            quer = np.maximum(beide[-1], beide[1])
            quer = np.where(quer > 0, quer, self.volumen)  # beidseitig geschlossen
            for seite in (-1, 1):
                # Was der Querschnitt mehr hat als die offene Flaeche, ist Wand; ueber die Achsen
                # summiert ergibt das |nx| + |ny| + |nz| mal der wahren Wandflaeche
                wand = quer - beide[seite]
                zellen = np.argwhere(wand > 1e-6)
                flaechenanteil = wand[tuple(zellen.T)]
                punkte = self.ursprung_m + (zellen + 0.5) * self.h_m
                punkte[:, achse] += seite * self.h_m[achse] / 2
                # Nur Flaechen, die zu dieser Zellseite zeigen
                nummer = _naechste_flaeche(
                    punkte,
                    raum,
                    [nr for nr, n in enumerate(normalen) if n[achse] * seite <= -1e-9],
                    2 * self.h_m.max(),
                )
                # Zellen ohne passende Flaeche (-1) bekommen eine harte Wand
                self.waende.append(
                    (achse, zellen, np.append(admittanz, 0.0)[nummer], flaechenanteil)
                )
                stoff = np.array([id(f.material) for f in raum.flaechen] + [0])[nummer]
                for i, material in stoffe.items():
                    w = np.flatnonzero(stoff == i)
                    if not len(w):
                        continue
                    if np.any(rest[i].staerke > 0):
                        anteil = flaechenanteil[w] / treppe[nummer[w]]
                        self.kreise.append((achse, zellen[w], anteil, rest[i].staerke))
                    if material.schwinger is not None:
                        self.schwinger.append(
                            (
                                achse,
                                zellen[w],
                                flaechenanteil[w],
                                1 / treppe[nummer[w]],
                                material.schwinger,
                            )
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
            gueltig[gueltig] = self._erreichbar(punkt_m, zellen[gueltig])
            if gueltig.all():
                break
        summe = gewicht[gueltig].sum()
        if summe < 1e-3:
            raise ValueError(f"Punkt {np.asarray(punkt_m).tolist()} liegt nicht im Raum")
        return tuple(zellen[gueltig].T), gewicht[gueltig] / summe

    def multipolgewichte(self, punkt_m, multipol) -> tuple[tuple[np.ndarray, ...], np.ndarray]:
        """Zellindizes und Quellstaerken eines Dipols (3 Werte) oder Quadrupols (5 Werte).

        multipol: Anteile wie in `_multipole`. Die Staerken w erfuellen fuer jedes Polynom phi bis
        Grad 3 (ganz in Ecken: Grad 2) Summe(w * phi) = (-1)^l * q(d/dx, d/dy, d/dz) phi(Punkt).
        """
        punkt, multipol = np.asarray(punkt_m, dtype=float), np.asarray(multipol, dtype=float)
        lage = (punkt - self.ursprung_m) / self.h_m - 0.5
        bereich = [np.arange(np.ceil(m - 3), np.floor(m + 3) + 1).astype(int) for m in lage]
        zellen = np.stack(np.meshgrid(*bereich, indexing="ij"), axis=-1).reshape(-1, 3)
        zellen = zellen[np.all((zellen >= 0) & (zellen < self.form), axis=1)]
        zellen = zellen[self.innen[tuple(zellen.T)]]
        zellen = zellen[self._erreichbar(punkt, zellen)]
        u = zellen - lage
        nah = np.exp(-np.sum(u**2, axis=1) / 2)  # haelt die Quelle klein
        grad = {3: 1, 5: 2}[len(multipol)]
        # Zweite Ableitungen von n^T * Q * n: 2 * Q
        moment = np.sqrt(3) * multipol if grad == 1 else 2 * np.tensordot(multipol, QUADRUPOLE, 1)
        for hoechster in (3, 2):
            potenzen = np.array([p for p in np.ndindex(4, 4, 4) if sum(p) <= hoechster])
            matrix = np.prod(u[:, None, :] ** potenzen, axis=2).T  # Monome u^p
            ziel = np.zeros(len(potenzen))
            for nr, p in enumerate(potenzen):
                if p.sum() == grad:
                    achsen = tuple(np.repeat(np.arange(3), p))
                    ziel[nr] = (-1) ** grad * moment[achsen] / np.prod(self.h_m**p)
            y = np.linalg.lstsq(matrix * nah, ziel, rcond=1e-10)[0]
            gewicht = nah * y
            if np.max(np.abs(matrix @ gewicht - ziel)) < 1e-6 * np.max(np.abs(ziel)):
                return tuple(zellen.T), gewicht
        raise ValueError(
            f"Um die gerichtete Quelle bei {punkt.tolist()} ist zu wenig Platz für das Gitter"
        )

    def _erreichbar(self, punkt_m, zellen: np.ndarray) -> np.ndarray:
        """Ob zwischen dem Punkt und den Zellmitten kein Hindernis steht."""
        mitten = self.ursprung_m + (zellen + 0.5 + VERSATZ) * self.h_m
        von = np.broadcast_to(np.asarray(punkt_m, dtype=float), mitten.shape)
        return self.raum.freie_sicht(von, mitten) | ~self.mitte_frei[tuple(zellen.T)]


def _naechste_flaeche(punkte: np.ndarray, raum: Raum, nummern, nah_m: float) -> np.ndarray:
    """Je Punkt die Nummer der naechsten Flaeche aus `nummern`, ohne Flaechen -1."""
    if raum._kern:
        return raum._kern.naechste_zum_punkt(punkte, np.asarray(nummern, dtype=int), nah_m)
    folge = np.argsort(punkte[:, 0])
    punkte = punkte[folge]
    bester = np.full(len(punkte), np.inf)
    ergebnis = np.full(len(punkte), -1)
    # Erst nur Punkte, die hoechstens nah_m vom Huellquader entfernt liegen. Wer dort keine Flaeche
    # innerhalb von nah_m findet, wird danach mit allen verglichen.
    for abstand in (nah_m, np.inf):
        offen = bester > nah_m
        if not offen.any():
            break
        for nr in nummern:
            flaeche = raum.flaechen[nr]
            unten = flaeche.ecken_m.min(axis=0) - abstand
            oben = flaeche.ecken_m.max(axis=0) + abstand
            von = np.searchsorted(punkte[:, 0], unten[0])
            bis = np.searchsorted(punkte[:, 0], oben[0], side="right")
            p = punkte[von:bis, 1:]
            wahl = np.all((p >= unten[1:]) & (p <= oben[1:]), axis=1) & offen[von:bis]
            wahl = von + np.flatnonzero(wahl)
            entfernung = flaeche.entfernung_m(punkte[wahl])
            # Bei gleichem Abstand gilt die erste Flaeche, unabhaengig von der Rundung
            naeher = entfernung < bester[wahl] - 1e-9
            bester[wahl[naeher]], ergebnis[wahl[naeher]] = entfernung[naeher], nr
    nummer = np.empty(len(punkte), dtype=int)
    nummer[folge] = ergebnis
    return nummer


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
        bloecke = [slice(p, p + 1000) for p in range(0, len(self.druck), 1000)]
        nenner = np.empty(len(f), dtype=complex)
        for i in range(0, len(f), 256):
            dreher = np.exp(-2j * np.pi * np.outer(zeit, f[i : i + 256]))
            for p in bloecke:  # spart Speicher bei vielen Punkten
                druck = self.druck[p].astype(float)
                zaehler.real[p, i : i + 256] = druck @ dreher.real
                zaehler.imag[p, i : i + 256] = druck @ dreher.imag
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
    multipol: Sequence[float] | None = None,
    doppelt: bool | None = None,
) -> WellenAntwort:
    """FDTD-Rechnung fuer eine Punktquelle; das Ergebnis gilt von 20 Hz bis f_max_hz.

    dauer_s: ohne Angabe die Nachhallzeit nach Sabine, begrenzt auf 0,5 bis 5 s. Ist der Schall
        am Ende nicht abgeklungen, sind schmale Resonanzen im Spektrum verbreitert.
    punkte_je_wellenlaenge: bei f_max_hz; mit 10 ist die Welle bei f_max_hz bis zu 1,1 % zu
        langsam, der Fehler sinkt quadratisch mit der Frequenz und der Punktzahl.
    kerne: Zahl der Threads, aendert das Ergebnis nicht. Voreingestellt sucht der C++-Kern beim
        Rechnen die schnellste (`_Threadwahl`), Python nimmt hoechstens 4.
    mittelung_hz: ohne Angabe gilt der Absorptionsgrad je Terz; mit Angabe ein fester Wert,
        gemittelt ueber die Terzmittenfrequenzen in diesem Bereich.
    multipol: statt der Punktquelle ein Dipol (3 Werte) oder Quadrupol (5 Werte, Reihenfolge wie in
        `_multipole`). Sein Fernfeld ist (-j*k)^l * q(Richtung) mal dem der Punktquelle.
    doppelt: Zahlen mit 64 statt 32 Bit, braucht etwa doppelt so viel Speicher und Zeit. Ohne Angabe
        nur, wenn die Rundung sonst stoeren wuerde (`_rundungsfehler`), also in kleinen Raeumen.
    """
    rechnung = _Wellenrechnung(
        raum, punkte_m, dauer_s, f_max_hz, punkte_je_wellenlaenge, luft, mittelung_hz,
        doppelt=doppelt,
    )  # fmt: skip
    return rechnung.antwort(position_m, multipol, kerne)


class _Threadwahl:
    """Findet waehrend der Rechnung die schnellste Zahl der Threads fuer den C++-Kern.

    Oft bremst der Arbeitsspeicher schon bei wenigen Threads, weitere kosten dann nur Zeit. Wo das
    beginnt, haengt vom Prozessor und vom Saal ab. Verlorene Zeit gibt es kaum: Auch die Abschnitte
    zum Probieren gehoeren zur Rechnung, denn das Ergebnis haengt nicht von der Zahl ab.
    """

    def __init__(self, prozessoren: int | None = None):
        prozessoren = prozessoren or os.cpu_count() or 1
        self.zeiten = {n: [] for n in THREADZAHLEN if n < prozessoren} | {0: []}  # 0: alle
        # Der erste Abschnitt zaehlt nicht mit: Cache und Speicher sind noch kalt
        self.offen = [0, *self.zeiten]
        self.warm = self.zweite_runde = False

    def naechste(self) -> int:
        """Threads fuer den naechsten Abschnitt."""
        return self.offen[0] if self.offen else self.beste()[0]

    def beste(self) -> list[int]:
        """Schnellste zuerst, im Mittel der Messungen."""
        return sorted(self.zeiten, key=lambda n: np.mean(self.zeiten[n] or np.inf))

    def merke(self, sekunden: float):
        """Dauer des Abschnitts mit den Threads aus `naechste`; alle Abschnitte sind gleich lang."""
        if not self.offen:
            return
        threads = self.offen.pop(0)
        if self.warm:
            self.zeiten[threads].append(sekunden)
        self.warm = True
        if not self.offen and not self.zweite_runde:  # einzelne Messungen schwanken
            self.zweite_runde, self.offen = True, self.beste()[:3]


class _Wellenrechnung:
    """Gitter und Empfangspunkte, gemeinsam fuer mehrere Quellen; Angaben wie `wellenantwort`.

    abtastrate_hz: Druck und Anregung nur so dicht speichern, dass mindestens diese Rate bleibt;
        ohne Angabe jeden Zeitschritt.
    luecken: Punkte ausserhalb der Gitterzellen bekommen nan statt eines Fehlers.
    """

    def __init__(
        self, raum, punkte_m, dauer_s=None, f_max_hz=250.0, punkte_je_wellenlaenge=10.0,
        luft=None, mittelung_hz=None, abtastrate_hz=None, luecken=False, doppelt=None,
    ):  # fmt: skip
        self.doppelt, self.threadwahl = doppelt, _Threadwahl()
        if f_max_hz <= 20 or punkte_je_wellenlaenge < 4:
            raise ValueError("f_max_hz muss über 20 Hz liegen, mindestens 4 Punkte je Wellenlänge")
        punkte = np.atleast_2d(np.asarray(punkte_m, dtype=float))
        self.luft = luft or Luft()
        self.f_max_hz = f_max_hz
        c = self.luft.schallgeschwindigkeit_m_s
        self.gitter = Gitter(
            raum, c / (f_max_hz * punkte_je_wellenlaenge), f_max_hz, self.luft, mittelung_hz
        )
        self.dt = SICHERHEIT / (c * np.sqrt(np.sum(1 / self.gitter.h_m**2)))
        if dauer_s is None:
            dauer_s = _dauer(raum, f_max_hz)
        self.schritte = int(np.ceil(dauer_s / self.dt))
        self.jeder = 1
        if abtastrate_hz is not None:
            self.jeder = max(1, int(1 / (abtastrate_hz * self.dt)))
        self._empfang(punkte, luecken)

    def _empfang(self, punkte: np.ndarray, luecken: bool):
        """Interpolation an allen Punkten als duenn besetzte Matrix ueber die belegten Zellen."""
        zeilen, zellen, gewichte = [], [], []
        self.fehlt = np.zeros(len(punkte), dtype=bool)
        for nr, punkt in enumerate(punkte):
            try:
                index, gewicht = self.gitter.gewichte(punkt)
            except ValueError:
                if not luecken:
                    raise
                self.fehlt[nr] = True
                continue
            zeilen.append(np.full(len(gewicht), nr))
            zellen.append(np.ravel_multi_index([i + 1 for i in index], self.gitter.form + 2))
            gewichte.append(gewicht)
        if not zeilen:
            raise ValueError("Kein Punkt liegt im Raum")
        self.empfangszellen, spalten = np.unique(np.concatenate(zellen), return_inverse=True)
        self.empfang = csr_array(
            (np.concatenate(gewichte), (np.concatenate(zeilen), spalten)),
            shape=(len(punkte), len(self.empfangszellen)),
        )

    def puls(self, schritte: int, vorlauf: int = 0) -> np.ndarray:
        """Ricker-Puls, um `vorlauf` Zeitschritte verschoben.

        Er hat keinen Gleichanteil, sonst bliebe im Raum ein Ueberdruck zurueck.
        """
        f_mitte = self.f_max_hz / 2
        zeit_s = (np.arange(schritte) - vorlauf) * self.dt - 1.5 / f_mitte
        a = (np.pi * f_mitte * zeit_s) ** 2
        return (1 - 2 * a) * np.exp(-a)

    def antwort(
        self, position_m, multipol=None, kerne: int | None = None, lauf: tuple[int, int] = (0, 1)
    ) -> WellenAntwort:
        puls = self.puls(self.schritte)
        return self.antwort_gemeinsam([(position_m, multipol)], puls[None], puls, kerne, lauf)

    def antwort_gemeinsam(
        self,
        strahler,
        signale: np.ndarray,
        anregung: np.ndarray,
        kerne: int | None = None,
        lauf: tuple[int, int] = (0, 1),
    ) -> WellenAntwort:
        """Mehrere Strahler (Position, Multipol oder None) in einem Lauf.

        signale: Zeitsignal je Strahler, (Strahler, Zeitschritte); anregung: Bezug, durch dessen
        Spektrum `WellenAntwort.uebertragung` teilt, (Zeitschritte,). lauf: Nummer ab 0 und Zahl der
        Laeufe, nur fuer den gemeldeten Fortschritt.
        """
        gitter, dt, luft = self.gitter, self.dt, self.luft
        schritte = len(anregung)
        c = luft.schallgeschwindigkeit_m_s

        courant = c * dt / gitter.h_m
        verlust = _verlust(gitter, courant)
        doppelt = self.doppelt
        if doppelt is None:
            doppelt = _rundungsfehler(gitter, verlust, schritte) > RUNDUNG_MAX
        art = np.float64 if doppelt else np.float32
        kreise = _Kreise(gitter, courant, dt, verlust, art)
        wandverlust = kreise.verlust
        aufbau = _koeffizienten(gitter, courant, wandverlust, art)
        schwinger = _schwingergruppen(gitter, courant, dt, luft, wandverlust)
        # Punktquelle: Quellterm 4*pi*S(t)*delta(x), S ist der Freifelddruck in 1 m Abstand
        zellen, spalten, faktoren = [], [], []
        for nr, (position_m, multipol) in enumerate(strahler):
            if multipol is None:
                index, gewicht = gitter.gewichte(position_m)
            else:
                index, gewicht = gitter.multipolgewichte(position_m, multipol)
            nenner = (1 + wandverlust[index]) * gitter.volumen[index]
            faktoren.append(4 * np.pi * (c * dt) ** 2 / np.prod(gitter.h_m) * gewicht / nenner)
            zellen.append(np.ravel_multi_index([i + 1 for i in index], gitter.form + 2))
            spalten.append(np.full(len(gewicht), nr))
        quellzellen, zeilen = np.unique(np.concatenate(zellen), return_inverse=True)
        einspeisung = csr_array(
            (np.concatenate(faktoren), (zeilen, np.concatenate(spalten))),
            shape=(len(quellzellen), len(strahler)),
        )
        je_schritt = np.ascontiguousarray(signale.T)
        if gitter.raum._kern:
            rechne = _im_kern(
                aufbau, kreise, schwinger, quellzellen, self.empfangszellen, art, self.jeder, kerne,
                self.threadwahl,
            )  # fmt: skip
        else:
            rechne = _in_python(
                aufbau, kreise, schwinger, quellzellen, self.empfangszellen, art, self.jeder, kerne
            )
        del aufbau, kreise

        gespeichert = anregung[:: self.jeder]
        # Wenige Zeilen (je Zeitpunkt eine) sind schneller beschrieben als viele Spalten
        druck = np.zeros(
            (len(gespeichert), len(self.fehlt)), dtype=art if self.jeder == 1 else np.float32
        )
        # Abschnitte: Der Druck aller Empfangszellen braeuchte sonst viel Speicher
        abschnitt = self.jeder * -(-SCHRITTE_JE_AUFRUF // self.jeder)
        for von in range(0, schritte, abschnitt):
            fortschritt.melde("Wellen", (lauf[0] + von / schritte) / lauf[1])
            werte = rechne((einspeisung @ je_schritt[von : von + abschnitt].T).T)
            zeile = von // self.jeder
            druck[zeile : zeile + len(werte)] = (self.empfang @ werte.T).T
        druck[:, self.fehlt] = np.nan
        return WellenAntwort(druck.T, gespeichert, dt * self.jeder, self.f_max_hz)


def schalldruck_wellen(
    quellen: Sequence[Quelle], punkte_m, frequenz_hz, raum: Raum, **optionen
) -> np.ndarray:
    """Komplexer Schalldruck (Effektivwert, Pa), Form (P, F).

    Je Quellenort ein Strahler je unabhaengigem Multipol: Kugel 1, Niere 2, hoechstens 9. Alle
    rechnen gemeinsam in einem Lauf (`_gemeinsame_signale`); nur wenn ihre Signale dafuer zu lang
    werden, bekommt jeder einen eigenen.
    optionen: siehe `wellenantwort`; mit luecken=True bekommen Punkte ausserhalb des Raums nan
    statt eines Fehlers.
    """
    punkte = _pruefe(quellen, punkte_m)
    f = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
    f_max = optionen.setdefault("f_max_hz", 250.0)
    if np.any(f <= 0) or np.any(f > 1.13 * f_max):  # obere Grenze des hoechsten Terzbands
        raise ValueError("Frequenzen müssen zwischen 0 und f_max_hz liegen")
    orte = _anteile_je_ort(quellen, f, warnen=True)
    kerne = optionen.pop("kerne", None)
    # Oberhalb von 2,5 * f_max_hz enthaelt der Puls praktisch nichts mehr (unter 1e-9), Spiegelungen
    # der Abtastung landen deshalb erst ausserhalb des ausgewerteten Bereichs
    fortschritt.melde("Raumgitter")
    rechnung = _Wellenrechnung(raum, punkte, abtastrate_hz=4 * f_max, **optionen)
    c = rechnung.luft.schallgeschwindigkeit_m_s
    strahler = []  # Ort, Grad, Multipol
    for ort, anteile in orte.items():
        betrag = _betrag([anteile])
        for grad, anteil in enumerate(anteile):
            # Wenige reelle Multipole, deren Mischung alle Frequenzen ergibt
            bezogen = anteil / betrag
            richtungen, staerke, _ = np.linalg.svd(
                np.hstack([bezogen.real, bezogen.imag]), full_matrices=False
            )
            for multipol in richtungen.T[staerke > MULTIPOL_MIN * np.sqrt(len(f))]:
                strahler.append((ort, grad, multipol if grad else np.ones(1)))

    ergebnis = np.zeros((len(punkte), len(f)), dtype=complex)
    laeufe = [(ort, multipol if grad else None) for ort, grad, multipol in strahler]
    gemeinsam = _gemeinsame_signale(quellen, strahler, rechnung, f) if len(strahler) > 1 else None
    if gemeinsam is not None:
        signale, anregung, bezug = gemeinsam
        antwort = rechnung.antwort_gemeinsam(laeufe, signale, anregung, kerne)
        return antwort.uebertragung(f) * bezug
    for nr, ((ort, grad, multipol), lauf) in enumerate(zip(strahler, laeufe, strict=True)):
        faktor = _fernfeld(grad, f, c) * (multipol @ orte[ort][grad])
        ergebnis += rechnung.antwort(*lauf, kerne, (nr, len(laeufe))).uebertragung(f) * faktor
    return ergebnis


def _fernfeld(grad: int, frequenz_hz: np.ndarray, c_m_s: float) -> np.ndarray:
    """Staerke (j/k)^l eines Multipols, dessen Fernfeld so gross ist wie das der Punktquelle."""
    return (1j * c_m_s / (2 * np.pi * frequenz_hz)) ** grad


def _betrag(orte) -> np.ndarray:
    """Effektivwert (F,) aller Anteile, 1 statt 0."""
    betrag = np.sqrt(sum(np.sum(np.abs(a) ** 2, axis=0) for anteile in orte for a in anteile))
    return np.where(betrag > 0, betrag, 1.0)


def _anteile_je_ort(
    quellen: Sequence[Quelle], f: np.ndarray, ohne=(), frueher_s: float = 0.0, warnen=False
) -> dict[tuple, list[np.ndarray]]:
    """Je Quellenort die `multipolanteile`, mal Signal der Quellen in Pa in 1 m Abstand.

    ohne: Filter, die entfallen. frueher_s: Abzug von allen Verzoegerungen.
    """
    orte: dict[tuple, list[np.ndarray]] = {}
    for q in quellen:
        anteile, rest = multipolanteile(q, f)
        pegel = terzwerte_bei(q.pegel_1m_db, f) + q.verstaerkung_db
        signal = 10 ** (pegel / 20) * frequenzgang(_ohne(q.filter, ohne), f)
        # Bezogen auf den hoechsten Pegel: Messrauschen in leisen Baendern stoert nicht
        rest = np.max(rest * np.abs(signal)) / max(np.abs(signal).max(), 1e-300)
        if warnen and rest > 0.1:
            warnings.warn(
                f"Richtcharakteristik ist zu fein für die FDTD, Rest bis {100 * rest:.0f} % "
                "entfällt",
                stacklevel=3,
            )
        zeit_s = q.verzoegerung_s - frueher_s
        signal = signal * P_BEZUG_PA * np.exp(-2j * np.pi * f * zeit_s)
        signal = -signal if q.invertiert else signal
        ort = tuple(np.asarray(q.position_m, dtype=float).tolist())
        summe = orte.setdefault(ort, [np.zeros(a.shape, dtype=complex) for a in anteile])
        for s, a in zip(summe, anteile, strict=True):
            s += a * signal
    return orte


def _ohne(filter_: Sequence, entfernt: Sequence) -> list:
    """`filter_` ohne die Filter in `entfernt`, je Vorkommen einmal."""
    rest = list(filter_)
    for eines in entfernt:
        rest.remove(eines)
    return rest


def _gemeinsame_filter(quellen: Sequence[Quelle]) -> list:
    gemeinsam = list(quellen[0].filter)
    for q in quellen[1:]:
        uebrig = list(q.filter)
        behalten = []
        for eines in gemeinsam:
            if eines in uebrig:
                uebrig.remove(eines)
                behalten.append(eines)
        gemeinsam = behalten
    return gemeinsam


def _gemeinsame_signale(quellen, strahler, rechnung: _Wellenrechnung, f: np.ndarray):
    """Signale, mit denen alle Strahler in einem Lauf ihre Summe ergeben.

    Jeder Strahler bekommt den Puls, gefiltert mit seinem Anteil an der Anlage: Pegel, Filter,
    Verzoegerung und Richtwirkung. Was alle gemeinsam haben, wirkt erst auf das Ergebnis und macht
    die Signale nicht laenger: gleiche Filter, die kleinste Verzoegerung und der Betrag ueber die
    ganze Anlage. Der Pegel hat Knicke an den Terzmitten und keine Phase, darum klingen die Signale
    vor und nach dem Puls nur langsam ab und muessen gekuerzt werden.

    Ergebnis: Signale (Strahler, T), Puls (T,), Faktor (F,) fuer das Ergebnis; None, wenn einzelne
    Laeufe schneller sind oder die gekuerzten Signale mehr als SIGNALFEHLER_MAX abweichen.
    """
    dt, f_max, c = rechnung.dt, rechnung.f_max_hz, rechnung.luft.schallgeschwindigkeit_m_s
    filter_ = _gemeinsame_filter(quellen)
    zeiten = [q.verzoegerung_s for q in quellen]
    frueheste, spanne = min(zeiten), max(zeiten) - min(zeiten)

    # Signale mit Vorlauf und viel Platz dahinter, periodisch
    vorlauf = int(np.ceil(VORLAUF_S[-1] / dt))
    laenge = next_fast_len(int(np.ceil((4 + spanne) / dt)), real=True)
    puls = rfft(rechnung.puls(laenge, vorlauf))
    raster = rfftfreq(laenge, dt)
    belegt = np.flatnonzero((raster > 0) & (raster < 2.5 * f_max))
    raster = raster[belegt]
    orte = _anteile_je_ort(quellen, raster, filter_, frueheste)
    betrag = _betrag(orte.values())
    # Spektrum des Pulses mal Fernfeld je Grad, der Anteil je Strahler ist hoechstens etwa 1
    traeger = np.array([puls[belegt] * _fernfeld(grad, raster, c) for grad in range(3)])
    grade = np.array([grad for _, grad, _ in strahler])
    soll = np.array([m @ orte[ort][grad] for ort, grad, m in strahler]) / betrag
    spektrum = np.zeros((len(strahler), len(puls)), dtype=complex)
    spektrum[:, belegt] = soll * traeger[grade]
    # Der Puls steigt mit f^2: Nur beim Quadrupol bleibt bei 0 Hz ein Gleichanteil
    spektrum[grade == 2, 0] = spektrum[grade == 2, 1].real
    signale = irfft(spektrum, laenge)

    pruefe = (raster >= max(f.min(), 17.0)) & (raster <= f.max())
    if not pruefe.any():
        pruefe = np.arange(len(raster)) == np.argmin(np.abs(raster - f.max()))
    mitte = vorlauf + 1.5 / (f_max / 2) / dt
    zeit_s = (np.arange(laenge) - mitte) * dt
    einzeln = len(strahler) * rechnung.schritte
    laengen = sorted(((v, n) for v in VORLAUF_S for n in NACHLAUF_S), key=sum)
    for vor_s, nach_s in laengen:
        beginn = vorlauf - int(vor_s / dt)
        ende = int(np.ceil(mitte + (spanne + nach_s) / dt))
        schritte = rechnung.schritte + ende - beginn
        if schritte >= einzeln:
            continue
        # Raender als cos^2 ueber ein Drittel der Laenge
        flanke = np.minimum((zeit_s + vor_s) * 3 / vor_s, (spanne + nach_s - zeit_s) * 3 / nach_s)
        fenster = np.sin(np.pi / 2 * np.clip(flanke, 0, 1)) ** 2
        fenster[:beginn] = 0
        kurz = _ohne_ueberdruck(signale * fenster, fenster, zeit_s, grade)
        ist = rfft(kurz)[:, belegt[pruefe]] / traeger[grade][:, pruefe]
        fehler = np.sqrt(np.sum(np.abs(ist - soll[:, pruefe]) ** 2, axis=0))
        if fehler.max() <= SIGNALFEHLER_MAX:
            bezug = _betrag(_anteile_je_ort(quellen, f, filter_, frueheste).values())
            bezug = bezug * frequenzgang(filter_, f) * np.exp(-2j * np.pi * f * frueheste)
            aus = np.zeros((len(strahler), schritte))
            stueck = kurz[:, beginn : beginn + schritte]
            aus[:, : stueck.shape[1]] = stueck
            return aus, rechnung.puls(schritte, vorlauf - beginn), bezug
    return None


def _ohne_ueberdruck(signale, fenster, zeit_s, grade) -> np.ndarray:
    """Gleicht aus, was das Kuerzen an Gleichanteil hinterlaesst.

    Der Druck im Raum folgt dem zweifachen Zeitintegral der Punktquelle, darum muessen ihr Mittel
    und ihr erstes Moment 0 sein; beim Dipol genuegt das Mittel.
    """
    for grad, anzahl in ((0, 2), (1, 1)):
        potenzen = zeit_s ** np.arange(anzahl)[:, None]
        momente = signale[grade == grad] @ potenzen.T
        ausgleich = np.linalg.solve((potenzen * fenster) @ potenzen.T, momente.T)
        signale[grade == grad] -= ausgleich.T @ (potenzen * fenster)
    return signale


def terzpegel_wellen(quellen: Sequence[Quelle], punkte_m, raum: Raum, **optionen) -> np.ndarray:
    """Terzpegel in dB, Form (P, 28); nan fuer Baender oberhalb von f_max_hz."""
    return wellenfeld(quellen, punkte_m, raum, luecken=False, **optionen).pegel_db


@dataclass(frozen=True, eq=False)
class Wellenfeld:
    """Pegel aus der FDTD in dB re 20 uPa; nan an Punkten ausserhalb des Raums.

    pegel_db: je Terzband (P, 28), nan fuer Baender oberhalb der Grenzfrequenz.
    einzelpegel_db: fuer Sinustoene der Frequenzen frequenz_hz (F,), Form (P, F). Jeder Ton hat den
        Pegel, den die Quelle in seinem Terzband hat.
    """

    pegel_db: np.ndarray
    frequenz_hz: np.ndarray
    einzelpegel_db: np.ndarray

    def terzpegel_db(self) -> np.ndarray:
        """Wie `EnergieZeitKurve.terzpegel_db`."""
        return self.pegel_db

    def basspegel_db(self) -> np.ndarray:
        """Unbewerteter Summenpegel (P,) aller gerechneten Terzbaender."""
        gerechnet = ~np.all(np.isnan(self.pegel_db), axis=0)
        with np.errstate(divide="ignore"):
            return 10 * np.log10(np.sum(10 ** (self.pegel_db[:, gerechnet] / 10), axis=1))


def wellenfeld(
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    frequenz_hz: Sequence[float] = (),
    dauer_s: float | None = None,
    f_max_hz: float = 250.0,
    punkte_je_wellenlaenge: float = 10.0,
    luft: Luft | None = None,
    kerne: int | None = None,
    mittelung_hz: tuple[float, float] | None = None,
    luecken: bool = True,
) -> Wellenfeld:
    """Terzpegel und Pegel einzelner Frequenzen an vielen Punkten, etwa einer Schnittebene.

    frequenz_hz: zusaetzliche Einzelfrequenzen, etwa von Raummoden. Uebrige Angaben wie bei
    `wellenantwort` und `schalldruck_wellen`.
    """
    einzeln = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
    mitten = exakte_mittenfrequenzen()
    anzahl = np.count_nonzero(mitten <= f_max_hz * 1.01)
    unten, oben = bandgrenzen(mitten[:anzahl])
    # Je Band 64 Stuetzstellen (Mittelpunktsregel), Abstand 0,07 Hz bei 20 Hz bis 0,9 Hz bei 250 Hz
    raster = unten[:, None] + (oben - unten)[:, None] * (np.arange(64) + 0.5) / 64
    p = schalldruck_wellen(
        quellen, punkte_m, np.append(raster, einzeln), raum, dauer_s=dauer_s, f_max_hz=f_max_hz,
        punkte_je_wellenlaenge=punkte_je_wellenlaenge, luft=luft, kerne=kerne,
        mittelung_hz=mittelung_hz, luecken=luecken,
    )  # fmt: skip
    p, ton = p[:, : raster.size], p[:, raster.size :]
    energie = np.mean(np.abs(p.reshape(len(p), anzahl, 64)) ** 2, axis=2)
    ergebnis = np.full((len(p), len(mitten)), np.nan)
    with np.errstate(divide="ignore"):
        ergebnis[:, :anzahl] = 10 * np.log10(energie / P_BEZUG_PA**2)
        return Wellenfeld(ergebnis, einzeln, 20 * np.log10(np.abs(ton) / P_BEZUG_PA))


def _dauer(raum: Raum, f_max_hz: float) -> float:
    mitten = exakte_mittenfrequenzen()
    mitten = mitten[mitten <= f_max_hz * 1.01]
    absorption = sum(
        f.flaeche_m2 * np.mean(terzwerte_bei(f.material.absorptionsgrad, mitten))
        for f in raum.flaechen
    )
    return float(np.clip(SABINE_KONSTANTE * raum.volumen_m3 / max(absorption, 1e-9), 0.5, 5.0))


def _rundungsfehler(gitter: Gitter, verlust: np.ndarray, schritte: int) -> float:
    """Geschaetzter Druckversatz durch Rundung auf 32 Bit, bezogen auf das Signal am Anfang.

    Den mittleren Druck im Raum bremst nur der Leitwert der Waende (`verlust`). Zufaellige Fehler
    von rund 2^-24 je Zelle und Schritt verstellen seine Aenderung je Schritt und summieren sich
    so zweifach; ueber die Zellen mitteln sie sich.
    """
    daempfung = np.sum(verlust * gitter.volumen) / np.sum(gitter.volumen)
    gedaechtnis = min(schritte, 1 / max(2 * daempfung, 1e-30))
    return 2.0**-24 * gedaechtnis * np.sqrt(schritte / np.count_nonzero(gitter.innen))


def _verlust(gitter: Gitter, courant: np.ndarray) -> np.ndarray:
    """Verlustterm je Zelle: Summe ueber ihre Wandseiten von courant * Leitwert / 2."""
    verlust = np.zeros(gitter.form)
    for achse, zellen, admittanz, anteil in gitter.waende:
        index = tuple(zellen.T)
        verlust[index] += courant[achse] * admittanz * anteil / 2 / gitter.volumen[index]
    return verlust


class _Kreisblock:
    """Kreise mehrerer Wandseiten aus demselben Material, siehe `_Kreise`.

    faktor: Druckaenderung der Zelle je Aenderung von h; a1, a2, b1, b2: je Kreis (K,).
    """

    def __init__(self, zellen, faktor, a1, a2, b1, b2):
        self.zellen, self.faktor = zellen, faktor
        self.a1, self.a2, self.b1, self.b2 = a1[:, None], a2[:, None], b1, b2
        self.w1, self.w2, self.hilfe = np.zeros((3, len(b1), len(zellen)), dtype=faktor.dtype)
        self.h, self.aenderung = np.zeros((2, len(zellen)), dtype=faktor.dtype)

    def vor_schritt(self, p: np.ndarray, p_alt: np.ndarray):
        q = p.take(self.zellen)
        q += p_alt.take(self.zellen)
        q *= 0.5
        w1, w2 = self.w1, self.w2
        w2 *= -self.a2  # wird zu w+ = q - a1 * w- - a2 * w--
        w2 += q
        w2 -= np.multiply(self.a1, w1, out=self.hilfe)
        h = np.einsum("k,kw->w", self.b1, w2)
        h += np.einsum("k,kw->w", self.b2, w1)
        self.w1, self.w2 = w2, w1
        np.subtract(h, self.h, out=self.aenderung)
        self.h = h


class _Kreise:
    """Zeitschritt der Resonanzkreise aller Waende (bilineare Transformation, stets stabil).

    Je Kreis, Zeit in Schritten und Schnelle mal rho*c, mit t = 2 * tan(pi * f0 * dt):
    Q/t * (v+ - v-) + (v+ + v-) / 2 + Q*t * (s+ + s-) / 2 = Staerke * (q+ + q-) / 2
    v, s und q = (p(n+1) + p(n)) / 2 gelten zwischen den Druckzeitpunkten. Aufgeloest als Filter:
    w+ = q+ - a1 * w- - a2 * w--,  v+ = b * (w+ - w--) = b * q+ + h
    b wirkt wie ein Leitwert (`verlust`), h haengt nur von der Vergangenheit ab und senkt den
    Druck um courant * (h+ - h-) / (1 + g).
    """

    def __init__(self, gitter: Gitter, courant: np.ndarray, dt: float, verlust: np.ndarray, art):
        """verlust: der Leitwerte, siehe `_verlust`. art: Zahlentyp der Zustaende."""
        self.verlust = verlust.copy()
        t = 2 * np.tan(np.pi * gitter.kreise_hz * dt)
        beta = 1 / (GUETE / t + 0.5 + GUETE * t / 4)
        a1 = (GUETE * t / 2 - 2 * GUETE / t) * beta
        a2 = (GUETE / t - 0.5 + GUETE * t / 4) * beta
        seiten = []
        for achse, zellen, anteil, staerke in gitter.kreise:
            index = tuple(zellen.T)
            faktor = courant[achse] * anteil / gitter.volumen[index]
            self.verlust[index] += faktor * np.sum(staerke * beta) / 4
            seiten.append((index, faktor, staerke))
        je_stoff: dict[bytes, list] = {}
        for index, faktor, staerke in seiten:
            flach = np.ravel_multi_index([i + 1 for i in index], gitter.form + 2)
            liste = je_stoff.setdefault(staerke.tobytes(), [staerke, [], []])
            liste[1].append(flach)
            liste[2].append(faktor / (1 + self.verlust[index]))
        #: Je Material Zellen (W,), Druckaenderung je Aenderung von h (W,), Filter a1, a2, b1, b2
        #: je Kreis, mit b fuer eine voll belegte Wandseite
        self.stoffe = []
        for staerke, flach, faktor in je_stoff.values():
            an = staerke > 0
            b = staerke[an] * beta[an] / 2
            filter_ = a1[an], a2[an], -a1[an] * b, -(1 + a2[an]) * b
            werte = np.concatenate(faktor), *filter_
            self.stoffe.append((np.concatenate(flach), *(w.astype(art) for w in werte)))
        self.klein = sum(len(flach) for flach, *_ in self.stoffe) <= WANDSEITEN_JE_BLOCK

    @cached_property
    def bloecke(self) -> list[_Kreisblock]:
        return [
            _Kreisblock(flach[i : i + WANDSEITEN_JE_BLOCK], faktor[i : i + WANDSEITEN_JE_BLOCK], *f)
            for flach, faktor, *f in self.stoffe
            for i in range(0, len(flach), WANDSEITEN_JE_BLOCK)
        ]

    def vor_schritt(self, pool: ThreadPoolExecutor, p: np.ndarray, p_alt: np.ndarray):
        """Bringt die Kreise auf den Stand zwischen p_alt und p."""
        verteile = map if self.klein else pool.map
        list(verteile(lambda block: block.vor_schritt(p, p_alt), self.bloecke))

    def nach_schritt(self, ziel: np.ndarray):
        for block in self.bloecke:
            # Zellen in Ecken kommen mehrfach vor
            np.subtract.at(ziel, block.zellen, block.faktor * block.aenderung)


def _schwingergruppen(
    gitter: Gitter, courant: np.ndarray, dt: float, luft: Luft, verlust: np.ndarray
) -> list[tuple[np.ndarray, ...]]:
    """Zeitschritt der Schwinger: Schnelle zwischen, Auslenkung auf den Druckzeitpunkten.

    M * (v+ - v-) / dt + R * (v+ + v-) / 2 + K * s = p(n), Druck in Pa und Schnelle mal rho*c.
    Der Druck p(n+1) sinkt dadurch um courant * (v+ - v-) / (1 + g). p gilt in der Zellmitte; die
    halbe Zelle Luft bis zur Wand schwingt als Zusatzmasse mit.
    Rueckgabe je Gruppe, alles (W,): Zellen; Druckaenderung je Aenderung von v; Faktoren von v- und
    p(n) fuer v+; Feder.
    """
    dichte = luft.kennimpedanz_pa_s_m / luft.schallgeschwindigkeit_m_s
    gruppen = []
    for achse, zellen, flaeche, anteil, s in gitter.schwinger:
        # Leichter als die Luft einer Zelle: das explizite Schema waere instabil
        luft_kg_m2 = gitter.h_m[achse] * dichte
        if s.masse_kg_m2 < 2 * luft_kg_m2:
            raise ValueError("Schwinger ist zu leicht für die Maschenweite")
        if 2 * np.pi * s.resonanz_hz * dt > 0.5:
            raise ValueError("Resonanz des Schwingers liegt zu hoch für den Zeitschritt")
        wand = s.masse_kg_m2 / luft.kennimpedanz_pa_s_m / dt
        masse = wand + anteil * luft_kg_m2 / 2 / luft.kennimpedanz_pa_s_m / dt
        index = tuple(zellen.T)
        # Kleine Zellreste enthalten wenig Luft und viel Wand; dort haelt eine groessere Masse das
        # Schema stabil. Ihre Wandflaeche ist klein.
        faktor = flaeche / gitter.volumen[index]
        mindestens = 2 * luft_kg_m2 / luft.kennimpedanz_pa_s_m / dt * anteil * faktor
        masse = np.maximum(masse, mindestens)
        reibung = s.reibung_pa_s_m / luft.kennimpedanz_pa_s_m / 2
        feder = wand * (2 * np.pi * s.resonanz_hz * dt) ** 2  # fuer Auslenkung in v * dt
        gruppen.append(
            (
                np.ravel_multi_index([i + 1 for i in index], gitter.form + 2),
                courant[achse] * anteil * faktor / (1 + verlust[index]),
                (masse - reibung) / (masse + reibung),
                1 / (masse + reibung),
                np.full(len(zellen), feder),
            )
        )
    return gruppen


def _schwingerfunktion(gruppen):
    zustaende = [np.zeros((2, len(index))) for index, *_ in gruppen]

    def rechne(p: np.ndarray, ziel: np.ndarray):
        for (index, faktor, k_alt, k_druck, feder), (v, s) in zip(gruppen, zustaende, strict=True):
            neu = k_alt * v + k_druck * (p[index] - feder * s)
            ziel[index] -= faktor * (neu - v)
            s += neu
            v[:] = neu

    return rechne


@dataclass(eq=False)
class _Koeffizienten:
    """Angaben fuer den Zeitschritt, siehe `_koeffizienten`. Felder flach, mit Randzelle."""

    form: np.ndarray  # mit Randzellen, (3,)
    quadrat: np.ndarray  # (3,)
    k: np.ndarray  # 1 / (1 + g); 0: Zelle ausserhalb oder geschnitten
    wand: np.ndarray  # Summe(courant^2) der Seiten ohne Nachbar
    geschnitten: np.ndarray  # (G,) Nummern der Zellen
    nachbarn: np.ndarray  # (6, G) Gewichte: -x, +x, -y, +y, -z, +z
    zeit: np.ndarray  # (G,) 2 / (1 + g)


def _koeffizienten(gitter: Gitter, courant: np.ndarray, g: np.ndarray, art) -> _Koeffizienten:
    """Koeffizienten fuer einen Zeitschritt.

    Aussenzellen bleiben immer 0; harte Waende entstehen, indem ihr Nachbarbeitrag entfaellt:
    p(n+1) * (1 + g) = 2 p(n) + Summe_Nachbarn(C * (p_nb - p)) - (1 - g) * p(n-1)
    mit C = courant^2 * offener Anteil der Zellflaeche / Volumenanteil der Zelle. Gerechnet wird
    p(n+1) = p(n-1) + (Summe_Nachbarn(C * (p_nb - p(n))) + 2 * (p(n) - p(n-1))) / (1 + g)
    Bei gleichmaessigem Druck ist die Summe so exakt 0. Sonst wuerde die Rundung der Koeffizienten
    auf 32 Bit den mittleren Druck im Raum aufschaukeln.
    art: Zahlentyp der Druckfelder und Koeffizienten.
    """
    quadrat = courant**2
    form = gitter.form + 2
    fehlend = np.zeros(gitter.form)  # Summe(C) der Seiten ohne Nachbar
    # Geschnittene Zellen: Volumen oder Verbindung zu einer Nachbarzelle nur teilweise vorhanden
    geschnitten = gitter.innen & (gitter.volumen != 1)
    seiten = []
    for achse, offen in enumerate(gitter.kanal):
        offen = np.moveaxis(offen, achse, 0)
        for werte in (offen[:-1], offen[1:]):
            werte = np.moveaxis(werte, 0, achse)
            geschnitten |= (werte > 0) & (werte != 1)
            fehlend += quadrat[achse] * (werte == 0)
            seiten.append((achse, werte))
    # Ihre Nachbarn haben verschiedene Gewichte und werden einzeln addiert
    zellen = np.nonzero(geschnitten)
    volumen, nenner = gitter.volumen[zellen], 1 + g[zellen]
    nachbarn = np.array(
        [quadrat[achse] * werte[zellen] / volumen / nenner for achse, werte in seiten], dtype=art
    )

    kern = (slice(1, -1),) * 3
    k, wand = np.zeros((2, *form), dtype=art)
    k[kern] = np.where(geschnitten, 0, gitter.innen / (1 + g))
    wand[kern] = fehlend
    return _Koeffizienten(
        form, quadrat.astype(art), k.reshape(-1), wand.reshape(-1),
        np.ravel_multi_index([i + 1 for i in zellen], form), nachbarn, (2 / nenner).astype(art),
    )  # fmt: skip


def _im_kern(
    aufbau: _Koeffizienten, kreise: _Kreise, schwinger, quellzellen, empfangszellen, art,
    jeder: int, kerne: int | None, wahl: _Threadwahl | None = None,
):  # fmt: skip
    """Funktion, die im C++-Kern um die Zeilen von anregung (Schritte, Quellzellen) weiterrechnet.

    Sie gibt den Druck der Empfangszellen vor jedem jeder-ten Schritt zurueck, je Zeitpunkt eine
    Zeile. Ohne kerne bestimmt wahl die Threads, ohne beides sind es alle Prozessorkerne.
    """
    klasse = kern.modul.Wellenrechnung64 if art == np.float64 else kern.modul.Wellenrechnung32
    rechnung = klasse(
        **vars(aufbau), kreise=kreise.stoffe, schwinger=schwinger, quellzellen=quellzellen,
        empfangszellen=empfangszellen,
    )  # fmt: skip

    def rechne(anregung):
        if kerne or wahl is None:
            return rechnung.rechne(anregung, len(empfangszellen), jeder, kerne or 0)
        beginn = time.perf_counter()
        druck = rechnung.rechne(anregung, len(empfangszellen), jeder, wahl.naechste())
        if len(anregung) >= SCHRITTE_JE_AUFRUF:  # der Rest am Ende ist kuerzer
            wahl.merke(time.perf_counter() - beginn)
        return druck

    return rechne


def _in_python(
    aufbau: _Koeffizienten, kreise: _Kreise, schwinger, quellzellen, empfangszellen, art,
    jeder: int, kerne: int | None,
):  # fmt: skip
    """Wie `_im_kern`, mit NumPy."""
    schritt = _schrittfunktion(aufbau, art)
    schwinge = _schwingerfunktion(schwinger)
    felder = [np.zeros(len(aufbau.k), dtype=art) for _ in range(2)]
    kerne = kerne or min(4, os.cpu_count() or 1)  # mehr bremst der Speicher

    def rechne(anregung):
        alt, neu = felder
        druck = np.zeros((-(-len(anregung) // jeder), len(empfangszellen)), dtype=art)
        with ThreadPoolExecutor(kerne) as pool:
            for n, zeile in enumerate(anregung):
                if n % jeder == 0:
                    druck[n // jeder] = neu.take(empfangszellen)
                kreise.vor_schritt(pool, neu, alt)
                schritt(pool, neu, alt)
                kreise.nach_schritt(alt)
                schwinge(neu, alt)
                alt[quellzellen] += zeile
                alt, neu = neu, alt
        felder[:] = alt, neu
        return druck

    return rechne


def _schrittfunktion(aufbau: _Koeffizienten, art):
    """Zeitschritt der Zellen mit NumPy, blockweise in Threads."""
    k, wand, ziel_index = aufbau.k, aufbau.wand, aufbau.geschnitten
    schritt = np.array([aufbau.form[1] * aufbau.form[2], aufbau.form[2], 1])
    versatz = np.outer(schritt, [-1, 1]).ravel()
    einzeln = [(ziel_index + v, f) for v, f in zip(versatz, aufbau.nachbarn, strict=True)]
    # Zusammenhaengende Bereiche des Speichers, die Zellen im Raum enthalten
    belegt = np.flatnonzero(k)
    bloecke = [
        (belegt[i], belegt[min(i + ZELLEN_JE_BLOCK, len(belegt)) - 1] + 1)
        for i in range(0, len(belegt), ZELLEN_JE_BLOCK)
    ]
    del belegt
    qx, qy, qz = aufbau.quadrat
    sx, sy, sz = (int(s) for s in schritt)
    puffer = threading.local()

    def block(teil: tuple[int, int], p: np.ndarray, ziel: np.ndarray):
        """Rechnet in `ziel`, das vorher p(n-1) enthaelt."""
        von, bis = teil
        if not hasattr(puffer, "feld") or puffer.feld.shape[1] < bis - von:
            puffer.feld = np.empty((3, bis - von), dtype=art)
        s, t, doppelt = puffer.feld[:, : bis - von]
        z, mitte = ziel[von:bis], p[von:bis]
        np.add(mitte, mitte, out=doppelt)
        np.multiply(mitte, wand[von:bis], out=s)
        for q, versatz in ((qx, sx), (qy, sy), (qz, sz)):
            np.add(p[von - versatz : bis - versatz], p[von + versatz : bis + versatz], out=t)
            t -= doppelt
            t *= q
            s += t
        np.subtract(mitte, z, out=t)
        s += t
        s += t
        s *= k[von:bis]
        z += s

    def einzelne(teil: slice, p: np.ndarray, ziel: np.ndarray):
        hier = ziel_index[teil]
        mitte, alt = p.take(hier), ziel.take(hier)
        wert = (mitte - alt) * aufbau.zeit[teil]
        for index, faktor in einzeln:
            wert += (p.take(index[teil]) - mitte) * faktor[teil]
        ziel[hier] = alt + wert

    stuecke = [
        slice(i, i + EINZELNE_JE_BLOCK) for i in range(0, len(ziel_index), EINZELNE_JE_BLOCK)
    ]

    def rechne(pool: ThreadPoolExecutor, p: np.ndarray, ziel: np.ndarray):
        # Nacheinander: Die Bloecke schreiben auch geschnittene Zellen, unveraendert
        for funktion, teile in (block, bloecke), (einzelne, stuecke):
            verteile = map if len(teile) == 1 else pool.map
            list(verteile(lambda teil, f=funktion: f(teil, p, ziel), teile))

    return rechne
