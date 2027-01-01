# SPDX-License-Identifier: GPL-3.0-or-later
"""Mehrere Publikumsflaechen nebeneinander und zusammen auswerten.

Zusammen zaehlt jeder Platz mit den Quadratmetern, fuer die er steht. Sonst haette eine Flaeche mit
feinerem Raster mehr Gewicht, nur weil sie mehr Plaetze hat.
Braucht zum Zeichnen matplotlib, Extra "karte".
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from akufora.ausschnitt import Stelle, beschneide, lesbar, speichere
from akufora.diagramm import FARBEN, _beschrifte, _bild
from akufora.karte import _LINIE, _NEBENTEXT, _TEXT, _dezimal
from akufora.publikum import (
    Flaechenstatistik,
    Publikumsflaeche,
    flaechenstatistik,
    gewichte_m2,
)
from akufora.texte import uebersetze, zahlentext

ANTEILE = (0.05, 0.25, 0.5, 0.75, 0.95)
STREUUNG = (0.1, 0.9)  # Band um die Kurven je Flaeche


@dataclass(frozen=True)
class Verteilung:
    """Verteilung einer Groesse ueber eine Flaeche oder ueber alle zusammen (name leer).

    quantile: Werte, unter denen `ANTEILE` der Flaeche liegen.
    """

    name: str
    flaeche_m2: float
    statistik: Flaechenstatistik
    quantile: tuple[float, ...]


def rechenart(e) -> tuple[str, dict]:
    """Verfahren und Angaben eines Ergebnisses; nur gleich gerechnete lassen sich vergleichen.

    Der Empfangsradius zaehlt nicht: Er richtet sich nach dem Abstand der Plaetze zur Wand.
    """
    return e.verfahren, {k: w for k, w in e.angaben.items() if k != "radius_m"}


def quantile(werte, anteile: Sequence[float], gewichte=None) -> np.ndarray:
    """Werte, unter denen der jeweilige Anteil (0..1) der Gewichte liegt.

    Jeder Wert steht fuer die Mitte seines Gewichts, dazwischen linear. Mit gleichen Gewichten ist
    das `numpy.percentile` mit method="hazen". Werte ohne Zahl oder ohne Schall fehlen.
    """
    werte = np.asarray(werte, dtype=float)
    gewichte = np.ones(len(werte)) if gewichte is None else np.asarray(gewichte, dtype=float)
    gueltig = np.isfinite(werte)
    if not gueltig.any():
        return np.full(len(anteile), np.nan)
    folge = np.argsort(werte[gueltig], kind="stable")
    werte, gewichte = werte[gueltig][folge], gewichte[gueltig][folge]
    mitten = (np.cumsum(gewichte) - gewichte / 2) / gewichte.sum()
    return np.interp(anteile, mitten, werte)


def verteilung(name: str, flaeche_m2: float, werte, gewichte, ziel=None) -> Verteilung:
    """ValueError, wenn kein Platz einen Wert hat."""
    statistik = flaechenstatistik(werte, ziel, gewichte)
    return Verteilung(name, flaeche_m2, statistik, tuple(quantile(werte, ANTEILE, gewichte)))


def verteilungen(
    teile: Sequence[tuple[str, Publikumsflaeche, np.ndarray]], ziel: Sequence[float] | None = None
) -> list[Verteilung]:
    """Je Flaeche eine, ab zwei Flaechen am Ende eine fuer alle zusammen.

    teile: Name, Flaeche im Raster der Werte und ein Wert je Platz.
    """
    gewichte = [gewichte_m2(f) for _, f, _ in teile]
    alle = [
        verteilung(name, f.flaeche_m2, werte, g, ziel)
        for (name, f, werte), g in zip(teile, gewichte, strict=True)
    ]
    if len(alle) > 1:
        werte = np.concatenate([w for _, _, w in teile])
        summe = sum(v.flaeche_m2 for v in alle)
        alle.append(verteilung("", summe, werte, np.concatenate(gewichte), ziel))
    return alle


def terzkurve(werte: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Median (28,) und Band (2, 28) der Werte (P, 28) einer Flaeche, siehe `STREUUNG`."""
    je_terz = np.array([quantile(w, (0.5, *STREUUNG)) for w in np.asarray(werte).T])
    return je_terz[:, 0], je_terz[:, 1:].T


def zeichne_verteilungen(
    alle: Sequence[Verteilung],
    pfad: str | Path,
    titel: str,
    was: str,
    einheit: str = "",
    stellen: int = 1,
    ziel: Sequence[float] | None = None,
    mit_abzug: bool = False,
    zusatz: str = "",
):
    """Je Flaeche Median, Kasten und Linie der Verteilung, daneben die Zahlen.

    was: Beschriftung der Werte, ziel: schraffierter Zielbereich.
    mit_abzug: Spalte Mittel minus Standardabweichung, bei der Sprachverstaendlichkeit ein
        vorsichtigerer Wert als das Mittel.
    zusatz: weiterer Text in der Zeile unter dem Titel.
    """
    erklaerung = uebersetze("Punkt: Median, Kasten: 25 bis 75 %, Linie: 5 bis 95 % der Fläche")
    bild, achse = _bild(titel, erklaerung + zusatz)
    if ziel is not None:
        enden = [v.quantile for v in alle]
        rand = 0.05 * (np.max(enden) - np.min(enden)) or 1.0
        grenzen = np.min(enden) - rand, np.max(enden) + rand
        von, bis = (float(np.clip(z, *grenzen)) for z in ziel)
        achse.set_xlim(grenzen)
        if von < bis:
            achse.axvspan(von, bis, color="#e4f3e8", linewidth=0, zorder=0)
    for zeile, v in enumerate(alle):
        farbe = FARBEN[zeile % len(FARBEN)] if v.name else "#555555"
        unten, q1, median, q3, oben = v.quantile
        achse.plot([unten, oben], [zeile] * 2, color=farbe, linewidth=2.2, zorder=3)
        achse.barh(zeile, q3 - q1, 0.36, q1, color=farbe, alpha=0.45, linewidth=0, zorder=2)
        achse.plot(median, zeile, "o", color=farbe, markersize=8, markeredgecolor="white", zorder=4)
        if not v.name:
            achse.axhline(zeile - 0.5, color=_LINIE, linewidth=1, zorder=1)
    _beschrifte(achse, was, "", zeitachse=False)
    achse.xaxis.set_major_formatter(lambda w, _: zahlentext(f"{w:.6g}"))
    achse.grid(visible=False, axis="y")
    achse.set_ylim(len(alle) - 0.4, -1.0)
    achse.set_yticks(range(len(alle)), [v.name or uebersetze("Alle zusammen") for v in alle])
    achse.tick_params(axis="y", labelsize=9, labelcolor=_TEXT)
    beschneide(achse, fest_y=True, namen=(True, False))
    lesbar(achse, _lies_verteilungen(alle, einheit, stellen))
    _schreibe_zahlen(achse, alle, einheit, stellen, ziel, mit_abzug)
    # Rechts neben der Zeichenflaeche stehen die Zahlen
    lage = achse.get_position()
    achse.set_position([lage.x0, lage.y0, 0.45 * lage.width, lage.height])
    speichere(bild, pfad)


def _lies_verteilungen(alle: Sequence[Verteilung], einheit: str, stellen: int):
    def lies(_x, y, _je_x, _je_y):
        zeile = round(y)
        if not 0 <= zeile < len(alle):
            return None
        v = alle[zeile]
        unten, q1, median, q3, oben = (f"{_dezimal(q, stellen)} {einheit}".strip()
                                       for q in v.quantile)  # fmt: skip
        text = uebersetze(
            "{name}\nMedian: {median}\n25 bis 75 %: {q1} bis {q3}\n5 bis 95 %: {unten} bis {oben}",
            name=v.name or uebersetze("Alle zusammen"), median=median, q1=q1, q3=q3,
            unten=unten, oben=oben,
        )  # fmt: skip
        return Stelle(text, (v.quantile[2], zeile))

    return lies


def _schreibe_zahlen(achse, alle, einheit, stellen, ziel, mit_abzug):
    def zahl(wert):
        return _dezimal(wert, stellen)

    in_ = f" ({einheit})" if einheit else ""
    spalten = [
        ("m²", 34, [_dezimal(v.flaeche_m2, 0) for v in alle]),
        (uebersetze("Mittel") + in_, 66, [zahl(v.statistik.mittel) for v in alle]),
        (uebersetze("Std.-Abw."), 60, [zahl(v.statistik.standardabweichung) for v in alle]),
        ("5–95 %", 78, [f"{zahl(v.quantile[0])}–{zahl(v.quantile[-1])}" for v in alle]),
    ]
    if mit_abzug:
        abzug = [zahl(v.statistik.mittel - v.statistik.standardabweichung) for v in alle]
        spalten.append((uebersetze("Mittel − Std.-Abw."), 106, abzug))
    if ziel is not None:
        anteile = [f"{_dezimal(100 * v.statistik.anteil_im_ziel, 0)} %" for v in alle]
        spalten.append((uebersetze("im Ziel"), 52, anteile))
    rechts = 0
    for kopf, breite, texte in spalten:
        rechts += breite
        for zeile, text in enumerate([kopf, *texte], -1):
            achse.annotate(
                text, (1, zeile + (0.35 if zeile < 0 else 0)), (rechts, 0),
                xycoords=("axes fraction", "data"), textcoords="offset points", ha="right",
                va="center", fontsize=9, color=_NEBENTEXT if zeile < 0 else _TEXT,
            )  # fmt: skip
