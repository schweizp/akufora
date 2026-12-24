# SPDX-License-Identifier: GPL-3.0-or-later
"""Karte eines Kennwerts ueber einer Publikumsflaeche als Bild (Pflichtenheft, "Mappings").

Braucht matplotlib (freie, PSF-aehnliche Lizenz), Extra "karte".
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Raum
from raumakustik.publikum import Publikumsflaeche, flaechenstatistik

MAX_STUFEN = 8
# Ein Farbton von hell nach dunkel, damit auch bei Farbsehschwaeche und im Graudruck lesbar
_FARBEN = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")
_TEXT, _NEBENTEXT, _LINIE, _OHNE_WERT = "#191919", "#666666", "#b0b0b0", "#d9d9d9"


def _dezimal(wert: float, stellen: int) -> str:
    return f"{wert:.{stellen}f}".replace(".", ",").replace("-", "\N{MINUS SIGN}")


def _grenzen(werte: np.ndarray, stufe: float) -> np.ndarray:
    """Stufengrenzen von oben her: Einzelne Ausloeschungen sollen die Skala nicht dehnen."""
    oben = np.floor(werte.max() / stufe + 1e-9) + 1
    unten = max(np.floor(werte.min() / stufe + 1e-9), oben - MAX_STUFEN)
    return np.arange(unten, oben + 1) * stufe


def zeichne_karte(
    flaeche: Publikumsflaeche,
    werte,
    pfad: str | Path,
    titel: str,
    einheit: str = "dB",
    stufe: float = 3.0,
    grenzen: Sequence[float] | None = None,
    stellen: int = 1,
    quellen: Mapping[str, Quelle] | None = None,
    raum: Raum | None = None,
):
    """Draufsicht mit einer Farbe je Rasterzelle, als PNG, SVG oder PDF (nach der Dateiendung).

    werte: einer je Hoerplatz, Form (P,). titel: Groesse und Frequenzbereich nennen.
    stufe: Breite einer Farbstufe. Die Skala reicht vom groessten Wert hoechstens 8 Stufen nach
        unten, kleinere Werte bekommen die hellste Farbe. grenzen: feste Skala als aufsteigende
        Stufengrenzen, zum Vergleich mehrerer Karten.
    stellen: Nachkommastellen in Legende und Statistik.
    quellen, raum: zusaetzlich einzeichnen. Plaetze ohne Wert (nan) sind grau.
    """
    try:
        from matplotlib.collections import LineCollection, PolyCollection
        from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap
        from matplotlib.figure import Figure
        from matplotlib.patches import Polygon as Umriss
        from matplotlib.ticker import MaxNLocator, MultipleLocator
    except ImportError as fehler:
        raise ImportError(
            'Karten brauchen matplotlib: pip install "raumakustik[karte]"'
        ) from fehler

    werte = np.asarray(werte, dtype=float)
    if werte.shape != (len(flaeche.punkte_m),):
        raise ValueError(
            f"Karte braucht genau einen Wert je Platz ({len(flaeche.punkte_m)}), "
            f"nicht die Form {werte.shape}"
        )
    zahlen = flaechenstatistik(werte)
    if grenzen is None:
        if stufe <= 0:
            raise ValueError("Stufe muss groesser 0 sein")
        grenzen = _grenzen(werte[np.isfinite(werte)], stufe)
    else:
        grenzen = np.asarray(grenzen, dtype=float)
        if len(grenzen) < 2 or np.any(np.diff(grenzen) <= 0):
            raise ValueError("Grenzen brauchen mindestens zwei aufsteigende Werte")
    unter, ueber = np.any(werte < grenzen[0]), np.any(werte > grenzen[-1])
    ueberlauf = {(0, 0): "neither", (1, 0): "min", (0, 1): "max", (1, 1): "both"}[unter, ueber]
    stufen = len(grenzen) - 1 + int(unter) + int(ueber)
    farben = LinearSegmentedColormap.from_list("pegel", _FARBEN, N=max(stufen, 2))
    farben = farben.with_extremes(bad=_OHNE_WERT)
    norm = BoundaryNorm(grenzen, farben.N, extend=ueberlauf)

    # Ausschnitt in m, danach die Bildgroesse; Rand fuer Achsen, Titel und Legende
    orte = [flaeche.zellen_m.reshape(-1, 3)]
    orte += [np.array([q.position_m for q in quellen.values()], dtype=float)] if quellen else []
    orte += [f.ecken_m for f in raum.flaechen] if raum else []
    orte = np.concatenate(orte)[:, :2]
    mitte, spanne = (orte.min(axis=0) + orte.max(axis=0)) / 2, np.ptp(orte, axis=0)
    spanne = np.maximum(spanne * 1.08, spanne.max() * 0.25)
    breite, hoehe = spanne * min(8 / spanne[0], 7 / spanne[1])
    bild = Figure(figsize=(max(breite, 4) + 1.9, hoehe + 1.6), dpi=150, facecolor="white")
    achse = bild.add_subplot()
    achse.set_position(
        [0.8 / bild.get_figwidth(), 0.65 / bild.get_figheight(),
         max(breite, 4) / bild.get_figwidth(), hoehe / bild.get_figheight()]
    )  # fmt: skip

    if raum:
        kanten = [np.vstack([f.ecken_m, f.ecken_m[:1]])[:, :2] for f in raum.flaechen]
        achse.add_collection(LineCollection(kanten, colors=_LINIE, linewidths=0.8, zorder=1))
    zellen = PolyCollection(
        flaeche.zellen_m[:, :, :2],
        array=np.ma.masked_invalid(np.where(np.isneginf(werte), -1e300, werte)),
        cmap=farben, norm=norm, edgecolors="face", linewidths=0.3, zorder=2,
    )  # fmt: skip
    achse.add_collection(zellen)
    umriss = Umriss(flaeche.ecken_m[:, :2], fill=False, edgecolor=_NEBENTEXT, linewidth=1, zorder=3)
    achse.add_patch(umriss)
    zellen.set_clip_path(umriss)
    for name, quelle in (quellen or {}).items():
        ort, vorne = np.asarray(quelle.position_m, dtype=float), quelle.drehmatrix()[:2, 0]
        achse.plot(*ort[:2], "o", color=_TEXT, markeredgecolor="white", markersize=8, zorder=5)
        if np.linalg.norm(vorne) > 0.1:
            ziel = ort[:2] + vorne / np.linalg.norm(vorne) * spanne.max() * 0.05
            achse.annotate(
                "", ziel, ort[:2], arrowprops=dict(arrowstyle="-|>", color=_TEXT), zorder=4
            )
        achse.annotate(
            name, ort[:2], (0, 8), textcoords="offset points", ha="center", color=_TEXT, zorder=6,
            fontsize=9, bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=1),
        )  # fmt: skip

    achse.set_aspect("equal")
    achse.set_xlim(mitte[0] - spanne[0] / 2, mitte[0] + spanne[0] / 2)
    achse.set_ylim(mitte[1] - spanne[1] / 2, mitte[1] + spanne[1] / 2)
    # Gleiche Schritte auf beiden Achsen, passend zur laengeren Seite
    teilung = MaxNLocator(8, steps=[1, 2, 5, 10]).tick_values(0, spanne.max())
    for eine in (achse.xaxis, achse.yaxis):
        eine.set_major_locator(MultipleLocator(teilung[1] - teilung[0]))
        eine.set_major_formatter(lambda x, _: f"{x:g}".replace(".", ","))
    achse.set_xlabel("x in m", color=_NEBENTEXT)
    achse.set_ylabel("y in m", color=_NEBENTEXT)
    achse.tick_params(colors=_NEBENTEXT, labelsize=8)
    for seite in achse.spines.values():
        seite.set_visible(False)

    text = [_dezimal(z, stellen) for z in (zahlen.mittel, zahlen.minimum, zahlen.maximum)]
    e = f" {einheit}" if einheit else ""
    unterzeile = f"Mittel {text[0]}{e}; Bereich {text[1]} bis {text[2]}{e}"
    if zahlen.ohne_wert:
        unterzeile += f"; {zahlen.ohne_wert} Plätze ohne Wert"
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    achse.annotate(titel, (0, 1), (0, 24), color=_TEXT, fontsize=12, fontweight="bold", **links)
    achse.annotate(unterzeile, (0, 1), (0, 8), color=_NEBENTEXT, fontsize=9, **links)
    kasten = achse.inset_axes([1.03, 0, 0.18 / max(breite, 4), 1])
    legende = bild.colorbar(zellen, cax=kasten, ticks=grenzen)
    legende.outline.set_visible(False)
    legende.ax.set_title(einheit, color=_NEBENTEXT, fontsize=9, loc="left")
    legende.ax.set_yticklabels([_dezimal(g, _stellen(grenzen)) for g in grenzen])
    legende.ax.tick_params(colors=_NEBENTEXT, labelsize=8, length=0)
    bild.savefig(pfad, bbox_inches="tight")


def _stellen(grenzen: np.ndarray) -> int:
    """Kleinste Zahl von Nachkommastellen, mit der alle Grenzen genau dastehen."""
    return next((n for n in range(4) if np.allclose(np.round(grenzen, n), grenzen, atol=1e-6)), 4)
