# SPDX-License-Identifier: GPL-3.0-or-later
"""Wie viel geschaetzte Materialwerte und der Zufall der Strahlen an T30 aendern.

Gerechnet wird mit halbem, eingestelltem und doppeltem Streugrad, jedes Mal mit mehreren
Startwerten, dazu an den vier Ecken aus Streugrad und Absorptionsgrad +-20 %. Kleinster und
groesster Wert ergeben den Bereich. Eine Genauigkeit ist das nicht: Fehlen im Modell Flaechen
oder passen Materialien nicht, liegt der wahre Wert auch ausserhalb, siehe
validierung/materialeinfluss.py.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from akufora import fortschritt
from akufora.auswertung import werte_aus
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum
from akufora.luft import Luft
from akufora.raytracing import energie_zeit_kurve
from akufora.texte import uebersetze as _t
from akufora.texte import zahlentext

STREUUNG = (0.5, 1.0, 2.0)
ABSORPTION = (0.8, 1.2)
STARTWERTE = 3
STREUGRAD_MAX = 0.95
ALPHA_MAX = 0.99
_TERZEN = range(TERZ_MITTENFREQUENZEN.index(400), TERZ_MITTENFREQUENZEN.index(1250) + 1)


@dataclass(frozen=True, eq=False)
class Materialeinfluss:
    """T30 aller Laeufe (L, P) in s, Mittel der Oktaven 500 Hz und 1 kHz; nan ohne Wert.

    laeufe: je Lauf Faktor auf den Absorptionsgrad, Faktor auf den Streugrad und Startwert.
    punkte: Namen der Hoerplaetze; eingabe: Pruefsumme des Modells, siehe `Projekt.pruefsumme`.
    """

    t30_s: np.ndarray
    laeufe: tuple[tuple[float, float, int], ...]
    punkte: tuple[str, ...] = ()
    eingabe: str = ""

    def grenzen_s(self, nur_zufall: bool = False) -> np.ndarray:
        """Kleinster und groesster Wert je Platz (2, P).

        nur_zufall: nur die Laeufe mit den eingestellten Materialwerten.
        """
        wahl = [not nur_zufall or lauf[:2] == (1.0, 1.0) for lauf in self.laeufe]
        werte = np.ma.masked_invalid(self.t30_s[wahl])
        return np.array([w.filled(np.nan) for w in (werte.min(axis=0), werte.max(axis=0))])

    @property
    def mittel_s(self) -> tuple[float, float]:
        """Grenzen des Mittels ueber die Plaetze; nan, wenn es keine Werte gibt."""
        mittel = np.ma.masked_invalid(self.t30_s).mean(axis=1)
        if np.ma.count(mittel) == 0:
            return np.nan, np.nan
        return float(mittel.min()), float(mittel.max())

    @property
    def text(self) -> str:
        von, bis = self.mittel_s
        if not np.isfinite(von):
            return _t("Einfluss geschätzter Materialwerte: T30 ist nicht auswertbar.")
        return _t(
            "Einfluss geschätzter Materialwerte: T30 liegt im Mittel der Hörplätze zwischen "
            "{von} und {bis} s, wenn der Absorptionsgrad um 20 % abweicht und der Streugrad halb "
            "oder doppelt so groß ist. Andere Fehler im Modell kommen dazu.",
            von=zahlentext(f"{von:.2f}"),
            bis=zahlentext(f"{bis:.2f}"),
        )

    def als_json(self) -> dict:
        t30_s = [[round(t, 4) if np.isfinite(t) else None for t in z] for z in self.t30_s.tolist()]
        laeufe = [list(lauf) for lauf in self.laeufe]
        return {
            "t30_s": t30_s, "laeufe": laeufe, "punkte": list(self.punkte), "eingabe": self.eingabe
        }  # fmt: skip


def aus_json(daten: dict) -> Materialeinfluss:
    return Materialeinfluss(
        np.array(daten["t30_s"], dtype=float),
        tuple((float(a), float(s), int(w)) for a, s, w in daten["laeufe"]),
        tuple(daten["punkte"]),
        daten["eingabe"],
    )


def mit_faktoren(raum: Raum, absorption: float, streuung: float) -> Raum:
    """Raum mit allen Absorptions- und Streugraden mal Faktor, hoechstens 0,99 bzw. 0,95.

    Was schon hoeher eingestellt ist, wird nicht kleiner.
    """

    def mal(wert, faktor: float, hoechstens: float):
        wert = np.asarray(wert, dtype=float)
        return np.minimum(wert * faktor, np.maximum(wert, hoechstens)).tolist()

    neue: dict[int, Material] = {}
    for f in raum.flaechen:
        if id(f.material) not in neue:
            neue[id(f.material)] = replace(
                f.material,
                absorptionsgrad=mal(f.material.absorptionsgrad, absorption, ALPHA_MAX),
                streugrad=mal(f.material.streugrad, streuung, STREUGRAD_MAX),
            )
    return Raum([replace(f, material=neue[id(f.material)]) for f in raum.flaechen])


def materialeinfluss(
    quellen: Sequence[Quelle],
    punkte_m,
    raum: Raum,
    luft: Luft | None = None,
    startwerte: int = STARTWERTE,
    strahlen: int = 20_000,
    **angaben,
) -> Materialeinfluss:
    """Rechnet T30 um 500 Hz und 1 kHz `3 * startwerte + 4` Mal.

    angaben: weitere Parameter von `energie_zeit_kurve`, etwa radius_m und verbuende.
    """
    if startwerte < 1:
        raise ValueError("Der Einfluss der Materialwerte braucht mindestens einen Startwert")
    laeufe = [(1.0, s, w) for s in STREUUNG for w in range(startwerte)]
    laeufe += [(a, s, 0) for a in ABSORPTION for s in (STREUUNG[0], STREUUNG[-1])]
    t30_s = []
    for nr, (absorption, streuung, startwert) in enumerate(laeufe, 1):
        with (
            fortschritt.abschnitt(f"Lauf {nr} von {len(laeufe)}: "),
            fortschritt.anteilig((nr - 1) / len(laeufe), nr / len(laeufe)),
        ):
            kurve = energie_zeit_kurve(
                quellen, punkte_m, mit_faktoren(raum, absorption, streuung), strahlen, luft=luft,
                seed=startwert, baender=_TERZEN, **angaben,
            )  # fmt: skip
            t30_s.append(werte_aus(kurve).groesse("t30", None, ()))
    return Materialeinfluss(np.array(t30_s, dtype=float), tuple(laeufe))
