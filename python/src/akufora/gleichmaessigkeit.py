# SPDX-License-Identifier: GPL-3.0-or-later
"""Hinweis auf ungleichmaessigen Nachhall, bei dem T30 stark vom Streugrad abhaengt.

Daempfen nur Boden und Decke, haelt sich Schall lange, der waagrecht zwischen den Waenden laeuft.
Wie lange, bestimmt dann der Streugrad, und der ist meist geschaetzt. Zwei Kennzeichen, je Mittel
der Oktaven 500 Hz und 1 kHz:

- Vor der Rechnung: Wie viel schneller der Schall nach Eyring im ganzen Raum abklingt als in der
  Ebene, in der er am laengsten bleibt. Ein Wuerfel mit gleichen Flaechen hat 3 pi / 8 = 1,18.
- Nach der Rechnung: T30 der Simulation im Verhaeltnis zu Eyring.

Die Grenzen stammen aus validierung/ungleichmaessig.py, siehe docs/validierung.md: Darueber aendert
sich T30 zwischen halbem und doppeltem Streugrad meist um den Faktor 1,4 bis 2,5.
"""

from dataclasses import dataclass

import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.geometrie import Raum
from akufora.luft import Luft
from akufora.statistik import nachhallzeit_eyring
from akufora.texte import uebersetze as _t
from akufora.texte import zahlentext

EBENE_AB = 3.0
T30_AB = 1.5
_TERZEN = slice(TERZ_MITTENFREQUENZEN.index(400), TERZ_MITTENFREQUENZEN.index(1250) + 1)
_FORM = 1.5  # daempft die Richtung weniger als so viel mehr, liegt es an der Form des Raums
_ALLEIN = 0.75  # ab diesem Anteil heisst es "die Decke" statt "Boden und Decke"


@dataclass(frozen=True)
class Nachhallhinweis:
    """ebene: Verhaeltnis der Abklingraten, siehe oben; grund: Satz in der Textsprache.

    t30_s: Mittel der Plaetze, None vor der Rechnung.
    """

    ebene: float
    eyring_s: float
    grund: str
    t30_s: float | None = None

    @property
    def text(self) -> str:
        teile = [_t("Ungleichmäßiger Nachhall: {grund}", grund=self.grund)]
        if self.t30_s is not None:
            teile.append(
                _t(
                    "T30 ist im Mittel {t30} s, nach Eyring wären es {eyring} s.",
                    t30=zahlentext(f"{self.t30_s:.1f}"),
                    eyring=zahlentext(f"{self.eyring_s:.1f}"),
                )
            )
        teile.append(
            _t(
                "T30 hängt hier stark vom Streugrad der Materialien ab und ist nur ein "
                "Anhaltspunkt."
            )
        )
        return " ".join(teile)


def nachhallhinweis(
    raum: Raum, luft: Luft | None = None, t30_s: float | None = None
) -> Nachhallhinweis | None:
    """Hinweis oder None, wenn der Nachhall gleichmaessig genug ist.

    raum: mit geschlossener Huelle; t30_s: Mittel der gerechneten Plaetze bei 500 Hz und 1 kHz.
    """
    s = np.array([f.flaeche_m2 for f in raum.flaechen])
    normalen = np.array([f.normale for f in raum.flaechen])  # zeigen nach innen
    alpha = np.array([_je_terz(f.material.absorptionsgrad)[_TERZEN].mean() for f in raum.flaechen])
    volumen = raum.volumen_m3
    if volumen <= 0 or not 0 < (s @ alpha) / s.sum() < 1:
        return None
    eyring_s = _eyring_s(raum, s, luft or Luft())
    if t30_s is not None and not np.isfinite(t30_s):
        t30_s = None
    ebene, richtung = _langsamste_ebene(s, normalen, alpha, volumen)
    if ebene >= EBENE_AB:
        return Nachhallhinweis(ebene, eyring_s, _grund(s, normalen, alpha, richtung), t30_s)
    if t30_s is not None and t30_s >= T30_AB * eyring_s:
        grund = _t(
            "Der Schall hält sich länger als bei gleichmäßiger Verteilung, etwa zwischen zwei "
            "harten Wänden oder in einem halligen Nebenraum."
        )
        return Nachhallhinweis(ebene, eyring_s, grund, t30_s)
    return None


def ebenenverhaeltnis(raum: Raum) -> float:
    """Abklingrate im ganzen Raum im Verhaeltnis zur Ebene mit der kleinsten, nach Eyring."""
    s = np.array([f.flaeche_m2 for f in raum.flaechen])
    alpha = np.array([_je_terz(f.material.absorptionsgrad)[_TERZEN].mean() for f in raum.flaechen])
    normalen = np.array([f.normale for f in raum.flaechen])
    return _langsamste_ebene(s, normalen, alpha, raum.volumen_m3)[0]


def _langsamste_ebene(s, normalen, alpha, volumen_m3: float) -> tuple[float, np.ndarray]:
    """Verhaeltnis und Normale der Ebene: waagrecht oder senkrecht, alle 5 Grad.

    Mittlere freie Weglaenge im Raum 4 V / S, in einer Ebene pi A / U. U mal Hoehe ist die Flaeche
    aller Waende, gewichtet mit dem Sinus zwischen ihrer Normalen und der der Ebene.
    """
    winkel = np.radians(np.arange(0, 180, 5))
    richtungen = np.vstack(
        [[0, 0, 1], np.column_stack([np.cos(winkel), np.sin(winkel), np.zeros(len(winkel))])]
    )
    gewicht = s[:, None] * np.sqrt(np.clip(1 - (normalen @ richtungen.T) ** 2, 0, 1))
    mantel = gewicht.sum(axis=0)
    eben = _abfall(alpha @ gewicht / mantel) * mantel / (np.pi * volumen_m3)
    im_raum = _abfall(s @ alpha / s.sum()) * s.sum() / (4 * volumen_m3)
    nr = int(np.argmin(eben))
    return float(im_raum / max(eben[nr], 1e-12)), richtungen[nr]


def _abfall(alpha):
    return -np.log(1 - np.clip(alpha, 1e-6, 1 - 1e-6))


def _grund(s, normalen, alpha, richtung) -> str:
    laengs = normalen @ richtung
    entlang, quer = s * np.abs(laengs), s * np.sqrt(np.clip(1 - laengs**2, 0, 1))
    waagrecht = richtung[2] == 1
    if (entlang @ alpha) / entlang.sum() < _FORM * (quer @ alpha) / quer.sum():
        if waagrecht:
            return _t("Der Raum ist für seine Fläche sehr niedrig.")
        return _t("Der Raum ist für seine Länge und Höhe sehr schmal.")
    if not waagrecht:
        return _t(
            "Es dämpfen vor allem Wände an zwei gegenüberliegenden Seiten, "
            "längs davon klingt der Schall lange nach."
        )
    unten = (entlang * alpha)[laengs > 0].sum() / (entlang @ alpha)
    if unten > _ALLEIN:
        return _t(
            "Es dämpft vor allem der Boden, zwischen den Wänden klingt der Schall lange nach."
        )
    if unten < 1 - _ALLEIN:
        return _t(
            "Es dämpft vor allem die Decke, zwischen den Wänden klingt der Schall lange nach."
        )
    return _t(
        "Es dämpfen vor allem Boden und Decke, zwischen den Wänden klingt der Schall lange nach."
    )


def _eyring_s(raum: Raum, s, luft: Luft) -> float:
    """Mittel der Terzen, mit Luftdaempfung."""
    alpha = np.array([_je_terz(f.material.absorptionsgrad)[_TERZEN] for f in raum.flaechen])
    alpha = np.clip(alpha, 1e-6, 1 - 1e-6)
    waende = np.array([nachhallzeit_eyring(raum.volumen_m3, s, a) for a in alpha.T])
    hz = np.array(TERZ_MITTENFREQUENZEN[_TERZEN], dtype=float)
    je_s = luft.daempfung_db_m(hz) * luft.schallgeschwindigkeit_m_s
    return float(np.mean(1 / (1 / waende + je_s / 60)))


def _je_terz(wert) -> np.ndarray:
    return np.broadcast_to(np.asarray(wert, dtype=float), (len(TERZ_MITTENFREQUENZEN),))
