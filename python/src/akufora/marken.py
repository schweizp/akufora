# SPDX-License-Identifier: GPL-3.0-or-later
"""Lautsprecher und Hoerplaetze im Bild mit Nummern statt Namen, dazu die Legende.

Braucht matplotlib, Extra "karte".
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import ceil

import numpy as np

from akufora import kennung
from akufora.symbol import Symbol

_TEXT, _LEGENDENTEXT = "#191919", "#444444"
RADIUS_PT = 5.6  # der Kreise
_LUECKE_PT = 0.8  # zwischen Marken in einer Reihe
_VERSCHOBEN_PT = 2.5  # ab hier fuehrt eine Linie zum Ort
ZEILE_PT = 12.5  # der Legende
NAMENSLAENGE = 38  # laengere Namen kuerzt die Legende
_ZEICHEN_PT, _SPALTE_PT, _MAX_SPALTEN = 4.7, 40.0, 5


@dataclass(frozen=True)
class Marke:
    """eintraege: Nummer und Name, mehrere bei Lautsprechern am selben Ort im Bild.

    ort: in Koordinaten der Achse. platz: Hoerplatz, also Buchstabe im Quadrat.
    offen: heller Kreis, fuer Lautsprecher abseits einer Schnittebene.
    spitze: Ende des Pfeils, der am Ort beginnt.
    """

    eintraege: tuple[tuple[int, str], ...]
    ort: tuple[float, float]
    platz: bool = False
    offen: bool = False
    spitze: tuple[float, float] | None = None

    @property
    def text(self) -> str:
        return kennung.bereich([nr for nr, _ in self.eintraege], self.platz, 2)


def nummern(namen: Sequence[str], symbole: Mapping[str, Symbol]) -> dict[str, int]:
    """Je Beschriftung die Nummer: aus dem Symbol, sonst der Reihe nach."""
    ergebnis: dict[str, int] = {}
    naechste = max((s.nummer or 0 for s in symbole.values()), default=0) + 1
    for name in namen:
        symbol = symbole.get(name, Symbol(name))
        if symbol.beschriftung in ergebnis:
            continue
        ergebnis[symbol.beschriftung] = symbol.nummer or naechste
        naechste += not symbol.nummer
    return ergebnis


def zeichne_marken(
    achse, marken: Sequence[Marke], karten: Sequence[np.ndarray] = (), groesse: float = 1.0,
    versatz_pt: float = 0.0,
) -> list[Marke]:  # fmt: skip
    """Setzt die Marken; erst aufrufen, wenn Lage und Grenzen der Achse feststehen.

    Beruehren sich welche, stehen sie als Reihe daneben, moeglichst hinter den Lautsprechern, und
    Linien fuehren zu den Orten. karten: Umrisse (N, 2) farbiger Flaechen, bleiben moeglichst frei.
    groesse: Faktor fuer kleine Bilder. versatz_pt: so weit stehen Kreise ueber ihrem Ort.
    Rueckgabe: die gezeichneten. Weit ausserhalb der Achse bleiben sie weg.
    """
    achse.apply_aspect()  # sonst verschoebe es die Achse erst beim Zeichnen
    rahmen = achse.get_window_extent()
    rand = 0.1 * min(rahmen.width, rahmen.height)  # Boxen duerfen oben hinausragen
    da = []
    for marke in marken:
        x, y = achse.transData.transform(marke.ort)
        hier = rahmen.x0 - rand <= x <= rahmen.x1 + rand
        if hier and rahmen.y0 - rand <= y <= rahmen.y1 + rand:
            da.append(marke)
    if not da:
        return []
    pt, radius = achse.figure.dpi / 72, RADIUS_PT * groesse
    orte = achse.transData.transform([m.ort for m in da]) / pt
    ueblich = orte + [[0, 0 if m.platz else versatz_pt * groesse] for m in da]
    halb = np.array([(_halbe_breite(m.text, radius), radius) for m in da])
    spitzen = [None if m.spitze is None else achse.transData.transform(m.spitze) / pt for m in da]
    umrisse = [achse.transData.transform(np.asarray(u, dtype=float)) / pt for u in karten]
    ziele = _verteile(orte, ueblich, halb, spitzen, umrisse)
    for nr, (marke, ort, ziel, h) in enumerate(zip(da, orte, ziele, halb, strict=True)):
        _zeichne(achse, marke, ziel - ort, h, groesse, 6 + 0.001 * nr)
    return da


def _halbe_breite(text: str, radius: float) -> float:
    return radius * (1.0 if len(text) < 3 else 0.55 + 0.31 * len(text))


def _verteile(orte, ueblich, halb, spitzen, umrisse) -> np.ndarray:
    """Mitten der Marken in pt; nur Gruppen, die sich beruehren, ruecken zur Seite."""
    from matplotlib.path import Path as Linienzug

    ziele, anzahl = ueblich.copy(), len(orte)
    abstand = np.abs(ueblich[:, None] - ueblich)
    nah = np.all(abstand < halb[:, None] + halb - 0.1 * halb[0, 1], axis=2)
    gruppe = np.arange(anzahl)
    while True:
        neu = np.array([gruppe[nah[i]].min() for i in range(anzahl)])
        if (neu == gruppe).all():
            break
        gruppe = neu
    gruppen = [np.flatnonzero(gruppe == g) for g in np.unique(gruppe)]
    fest = np.array([len(gruppen[np.searchsorted(np.unique(gruppe), g)]) == 1 for g in gruppe])
    pfeile = [np.linspace(o, s, 6) for o, s in zip(orte, spitzen, strict=True) if s is not None]
    pfeile = np.concatenate(pfeile) if pfeile else np.empty((0, 2))
    for wer in sorted((g for g in gruppen if len(g) > 1), key=len, reverse=True):
        richtung = sum(
            ((spitzen[i] - orte[i]) / max(np.linalg.norm(spitzen[i] - orte[i]), 1e-9))
            for i in wer if spitzen[i] is not None
        )  # fmt: skip
        richtung = np.broadcast_to(richtung, 2)
        bester = None
        for weg in np.array([(-1.0, 0.0), (1.0, 0.0), (0.0, -1.0), (0.0, 1.0)]):
            for reihe in range(4):
                lage = _reihe(orte[wer], halb[wer], weg, reihe)
                kosten = 0.6 * reihe + (0.8 if weg @ richtung > 0.1 * len(wer) else 0.0)
                kosten += 0.4 if abs(weg @ richtung) <= 0.1 * len(wer) else 0.0
                andere = np.flatnonzero(fest)
                kosten += 10 * _beruehrt(lage, halb[wer], ziele[andere], halb[andere])
                kosten += 2 * _beruehrt(lage, halb[wer], orte, np.full((anzahl, 2), 1.5))
                kosten += 0.3 * _beruehrt(lage, halb[wer], pfeile, np.ones((len(pfeile), 2)))
                if umrisse:
                    drin = np.zeros(len(lage), dtype=bool)
                    for umriss in umrisse:
                        drin |= Linienzug(umriss).contains_points(lage)
                    kosten += 1.5 * drin.mean()
                if bester is None or kosten < bester[0]:
                    bester = kosten, lage
        ziele[wer], fest[wer] = bester[1], True
    return ziele


def _reihe(orte, halb, weg, reihe: int) -> np.ndarray:
    """Marken nebeneinander quer zu weg, die reihe-te hinter den Orten; Linien ohne Kreuzung."""
    achse = 1 if weg[0] else 0  # laengs der Reihe
    folge = np.lexsort((orte @ weg, orte[:, achse]))
    breiten = 2 * halb[folge, achse] + _LUECKE_PT
    laengs = np.cumsum(breiten) - breiten / 2
    laengs += orte[:, achse].mean() - breiten.sum() / 2
    tief = halb[:, 1 - achse].max()
    lage = np.empty_like(orte)
    lage[folge, achse] = laengs
    lage[:, 1 - achse] = weg[1 - achse] * ((orte @ weg).max() + (2.0 + 2.2 * reihe) * tief + 3)
    return lage


def _beruehrt(a, halb_a, b, halb_b) -> int:
    if not len(b):
        return 0
    return int(np.all(np.abs(a[:, None] - b) < halb_a[:, None] + halb_b, axis=2).sum())


def _zeichne(achse, marke: Marke, weg_pt, halb, groesse: float, zorder: float):
    from matplotlib.offsetbox import AnnotationBbox, DrawingArea
    from matplotlib.patches import Circle, FancyBboxPatch

    if np.linalg.norm(weg_pt) > _VERSCHOBEN_PT + (halb[1] if marke.spitze is None else 0):
        achse.annotate(
            "", marke.ort, tuple(weg_pt), textcoords="offset points", zorder=5.8,
            annotation_clip=False,
            arrowprops=dict(arrowstyle="-", color=_TEXT, linewidth=0.8, shrinkA=0, shrinkB=0),
        )  # fmt: skip
    hell = marke.platz or marke.offen
    eckig = 0.15 if marke.platz else 0.98
    if marke.platz or halb[0] > halb[1]:
        form = f"round,pad=0,rounding_size={eckig * halb[1]}"
        umriss = FancyBboxPatch((0, 0), *(2 * halb), boxstyle=form)
    else:
        umriss = Circle((halb[0], halb[1]), halb[1])
    umriss.set(facecolor="white" if hell else _TEXT, edgecolor=_TEXT if hell else "white")
    umriss.set_linewidth(0.9)
    flaeche = DrawingArea(*(2 * halb))
    flaeche.add_artist(umriss)
    lage = dict(xybox=tuple(weg_pt), boxcoords="offset points", annotation_clip=False)
    achse.add_artist(
        AnnotationBbox(flaeche, marke.ort, frameon=False, pad=0, zorder=zorder, **lage)
    )
    text = marke.text
    achse.annotate(
        text, marke.ort, tuple(weg_pt), textcoords="offset points", ha="center",
        va="center_baseline", fontsize=(7.5 if len(text) == 1 else 6.6) * groesse,
        fontweight="bold", color=_TEXT if hell else "white", zorder=zorder + 0.0005,
        annotation_clip=False,
    )  # fmt: skip


def legendenspalten(marken: Sequence[Marke], breite_pt: float) -> list[list[tuple[str, str]]]:
    """Kennung und Name je Zeile, auf Spalten verteilt; Lautsprecher vor Hoerplaetzen."""
    zeilen = []
    for platz in (False, True):
        eintraege = {nr: name for m in marken if m.platz == platz for nr, name in m.eintraege}
        zeilen += kennung.zeilen(eintraege, platz)
    if not zeilen:
        return []
    zeilen = [(nr, n if len(n) <= NAMENSLAENGE else n[: NAMENSLAENGE - 1] + "…")
              for nr, n in zeilen]  # fmt: skip
    laengste = max(len(name) for _, name in zeilen)
    spalten = int((breite_pt + 60) // (laengste * _ZEICHEN_PT + _SPALTE_PT))
    je_spalte = ceil(len(zeilen) / min(max(spalten, 1), _MAX_SPALTEN))
    return [zeilen[i : i + je_spalte] for i in range(0, len(zeilen), je_spalte)]


def zeichne_legende(achse, spalten: Sequence[Sequence[tuple[str, str]]], abstand_pt: float):
    """Legende linksbuendig unter der Achse, abstand_pt unter ihrem Rand."""
    from matplotlib.offsetbox import AnchoredOffsetbox, HPacker, TextArea, VPacker
    from matplotlib.transforms import ScaledTranslation

    if not spalten:
        return

    def stapel(texte, ausrichtung, **schrift):
        kinder = [TextArea(t, textprops={"fontsize": 8, **schrift}) for t in texte]
        return VPacker(children=kinder, pad=0, sep=3, align=ausrichtung)

    paare = [
        HPacker(
            children=[
                stapel([nr for nr, _ in spalte], "right", fontweight="bold", color=_TEXT),
                stapel([n for _, n in spalte], "left", color=_LEGENDENTEXT, parse_math=False),
            ],
            pad=0, sep=6, align="baseline",
        )
        for spalte in spalten
    ]  # fmt: skip
    unten = ScaledTranslation(0, -abstand_pt / 72, achse.figure.dpi_scale_trans)
    kasten = AnchoredOffsetbox(
        "upper left", child=HPacker(children=paare, pad=0, sep=16, align="top"), frameon=False,
        pad=0, borderpad=0, bbox_to_anchor=(0, 0), bbox_transform=achse.transAxes + unten,
    )  # fmt: skip
    kasten.set_clip_on(False)
    achse.add_artist(kasten)
