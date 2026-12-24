# SPDX-License-Identifier: GPL-3.0-or-later
"""Karte eines Kennwerts auf Publikumsflaeche oder Schnittebene (Pflichtenheft, "Mappings").

Braucht matplotlib (freie, PSF-aehnliche Lizenz), Extra "karte".
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from raumakustik.direktschall import Quelle
from raumakustik.farbskala import (
    STANDARD,
    Farbskala,
    Toleranzband,
    differenzskala,
    farbzuordnung,
)
from raumakustik.geometrie import Raum
from raumakustik.publikum import Publikumsflaeche, flaechenstatistik
from raumakustik.schnitt import Schnittraster

MAX_STUFEN = 8
ABSEITS_M = 0.5  # Quellen weiter weg von einer Schnittebene sind als Kreis gezeichnet
_TEXT, _NEBENTEXT, _LINIE, _OHNE_WERT = "#191919", "#666666", "#b0b0b0", "#d9d9d9"


def _dezimal(wert: float, stellen: int) -> str:
    return f"{wert:.{stellen}f}".replace(".", ",").replace("-", "\N{MINUS SIGN}")


def _grenzen(werte: np.ndarray, stufe: float, hoechster: float | None = None):
    """Stufengrenzen von oben her: Einzelne Ausloeschungen sollen die Skala nicht dehnen."""
    hoechster = werte.max() if hoechster is None else hoechster
    oben = np.floor(hoechster / stufe + 1e-9) + 1
    unten = max(np.floor(werte.min() / stufe + 1e-9), oben - MAX_STUFEN)
    return np.arange(unten, oben + 1) * stufe


def zeichne_karte(
    flaeche: Publikumsflaeche | Schnittraster,
    werte,
    pfad: str | Path,
    titel: str,
    einheit: str = "dB",
    stufe: float = 3.0,
    grenzen: Sequence[float] | None = None,
    stellen: int = 1,
    quellen: Mapping[str, Quelle] | None = None,
    raum: Raum | None = None,
    farbskala: Farbskala | str = STANDARD,
    stufenlos: bool = False,
    isolinien: bool | Sequence[float] = False,
    ziel: Sequence[float] | None = None,
    toleranzband: Toleranzband | None = None,
):
    """Eine Farbe je Rasterzelle, als PNG, SVG oder PDF (nach der Dateiendung).

    flaeche: Publikumsflaeche in der Draufsicht oder Schnittebene (`Schnittebene.raster`). In
        Schnittebenen endet die Skala oben am 98-%-Wert, sonst bestimmten sie die hohen Pegel
        dicht vor den Lautsprechern. Quellen abseits der Ebene sind Kreise statt Punkte.
    werte: einer je Hoerplatz, Form (P,). titel: Groesse und Frequenzbereich nennen.
    stufe: Breite einer Farbstufe. Die Skala reicht vom groessten Wert hoechstens 8 Stufen nach
        unten, kleinere Werte bekommen die unterste Farbe. grenzen: feste Skala als aufsteigende
        Stufengrenzen, zum Vergleich mehrerer Karten.
    stellen: Nachkommastellen in Legende und Statistik.
    quellen, raum: zusaetzlich einzeichnen. Plaetze ohne Wert (nan) sind grau mit Kreuzen.
    farbskala: "blau", "viridis", "cividis", "turbo", "jet" oder eine eigene. Hat die eigene feste
        Werte, bestimmt sie Bereich und Stufen; stufe, grenzen und stufenlos entfallen dann.
    stufenlos: fliessende Farben zwischen der untersten und obersten Grenze.
    isolinien: True fuer Linien an den Stufengrenzen, sonst die Werte der Linien. Sie verbinden die
        Zellmitten und enden deshalb eine halbe Zelle vor dem Rand.
    ziel: untere und obere Grenze des Zielbereichs, einseitig mit -inf oder inf. Plaetze ausserhalb
        sind schraffiert, der Anteil im Ziel steht unter dem Titel.
    toleranzband: faerbt alle Werte im Band einheitlich, mit Grenzen in der Legende und Anteil unter
        dem Titel. Auch zusammen mit ziel moeglich.
    """
    try:
        from matplotlib.collections import LineCollection, PolyCollection
        from matplotlib.figure import Figure
        from matplotlib.patches import Patch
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
    if ziel is not None and not (len(ziel) == 2 and ziel[0] < ziel[1]):
        raise ValueError("Zielbereich braucht eine untere und eine groessere obere Grenze")
    zahlen = flaechenstatistik(werte, ziel)
    if grenzen is None:
        if stufe <= 0:
            raise ValueError("Stufe muss groesser 0 sein")
        endlich = werte[np.isfinite(werte)]
        im_schnitt = isinstance(flaeche, Schnittraster)
        hoechster = np.percentile(endlich, 98) if im_schnitt else endlich.max()
        grenzen = _grenzen(endlich, stufe, hoechster)
    else:
        grenzen = np.asarray(grenzen, dtype=float)
        if len(grenzen) < 2 or np.any(np.diff(grenzen) <= 0):
            raise ValueError("Grenzen brauchen mindestens zwei aufsteigende Werte")
    e = f" {einheit}" if einheit else ""
    einfarbig = []  # (Auswahl, Farbe, Text der Legende)
    if toleranzband is not None:
        unten, oben = toleranzband.grenzen
        von, bis = (_dezimal(g, _stellen(np.array([g]))) for g in (unten, oben))
        # Rundungsfehler an den Grenzen (90 + 0,1 + ...) sollen nicht zaehlen
        klein, gross = werte < unten - 1e-9, werte > oben + 1e-9
        im_band = ~klein & ~gross & ~np.isnan(werte)
        einfarbig = [
            (im_band, toleranzband.farbe, f"{von} bis {bis}{e}"),
            (klein, toleranzband.farbe_unter, f"unter {von}{e}"),
            (gross, toleranzband.farbe_ueber, f"über {bis}{e}"),
        ]
        einfarbig = [x for x in einfarbig if x[1] is not None]
    # Werte mit eigener Farbe brauchen keinen Pfeil am Farbbalken
    skaliert = werte.copy()
    for auswahl, _, _ in einfarbig:
        skaliert[auswahl] = np.nan
    farben, norm, grenzen, pfeile = farbzuordnung(
        farbskala, grenzen, skaliert, stufenlos, _OHNE_WERT
    )

    # Ausschnitt in m, danach die Bildgroesse; Rand fuer Achsen, Titel und Legende
    lage = flaeche.lage_m
    zellecken = lage(flaeche.zellen_m)
    orte = [flaeche.zellen_m.reshape(-1, 3)]
    orte += [np.array([q.position_m for q in quellen.values()], dtype=float)] if quellen else []
    orte += [f.ecken_m for f in raum.flaechen] if raum else []
    orte = lage(np.concatenate(orte))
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
        kanten = [lage(np.vstack([f.ecken_m, f.ecken_m[:1]])) for f in raum.flaechen]
        achse.add_collection(LineCollection(kanten, colors=_LINIE, linewidths=0.8, zorder=1))
    zellen = PolyCollection(
        zellecken,
        array=np.ma.masked_invalid(np.where(np.isneginf(werte), -1e300, werte)),
        cmap=farben, norm=norm, edgecolors="face", linewidths=0.3, zorder=2,
    )  # fmt: skip
    achse.add_collection(zellen)
    flaechig = [
        PolyCollection(
            zellecken[auswahl],
            facecolors=farbe, edgecolors="face", linewidths=0.3, zorder=2.2,
        )
        for auswahl, farbe, _ in einfarbig
    ]  # fmt: skip
    muster = [(np.isnan(werte), _NEBENTEXT, "xxx")]
    if ziel is not None:
        muster.append(((werte < ziel[0]) | (werte > ziel[1]), _TEXT, "////"))
    schraffuren = [
        PolyCollection(
            zellecken[auswahl],
            facecolors="none", edgecolors=farbe, linewidths=0, hatch=strich, zorder=2.5,
        )
        for auswahl, farbe, strich in muster
    ]  # fmt: skip
    for sammlung in (*flaechig, *schraffuren):
        achse.add_collection(sammlung)
    if isolinien is not False:
        _zeichne_isolinien(achse, flaeche, werte, grenzen if isolinien is True else isolinien)
    if isinstance(flaeche, Schnittraster):
        schnitt = lage(flaeche.kanten_m)
        achse.add_collection(LineCollection(schnitt, colors=_NEBENTEXT, linewidths=1.4, zorder=3))
    else:
        umriss = Umriss(
            lage(flaeche.ecken_m), fill=False, edgecolor=_NEBENTEXT, linewidth=1, zorder=3
        )
        achse.add_patch(umriss)
        for sammlung in (zellen, *flaechig, *schraffuren):
            sammlung.set_clip_path(umriss)
    namen = {}  # Quellen am selben Ort im Bild teilen sich eine Beschriftung
    for name, quelle in (quellen or {}).items():
        ort_m = np.asarray(quelle.position_m, dtype=float)
        ort = lage(ort_m)
        vorne = lage(ort_m + quelle.drehmatrix()[:, 0]) - ort
        abseits = isinstance(flaeche, Schnittraster) and flaeche.abstand_m(ort_m) > ABSEITS_M
        farbe, rand = ("white", _TEXT) if abseits else (_TEXT, "white")
        achse.plot(
            *ort, "o", color=farbe, markeredgecolor=rand, markersize=8, zorder=5 - 0.1 * abseits
        )
        namen.setdefault(tuple(np.round(ort, 2) + 0.0), []).append(name)
        if np.linalg.norm(vorne) > 0.1:
            spitze = ort + vorne / np.linalg.norm(vorne) * spanne.max() * 0.05
            achse.annotate(
                "", spitze, ort, arrowprops=dict(arrowstyle="-|>", color=_TEXT), zorder=4
            )
    for ort, gleiche in namen.items():
        achse.annotate(
            ", ".join(gleiche), ort, (0, 8), textcoords="offset points", ha="center", color=_TEXT,
            zorder=6, fontsize=9, bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=1),
        )  # fmt: skip

    achse.set_aspect("equal")
    achse.set_xlim(mitte[0] - spanne[0] / 2, mitte[0] + spanne[0] / 2)
    achse.set_ylim(mitte[1] - spanne[1] / 2, mitte[1] + spanne[1] / 2)
    # Gleiche Schritte auf beiden Achsen, passend zur laengeren Seite
    teilung = MaxNLocator(8, steps=[1, 2, 5, 10]).tick_values(0, spanne.max())
    for eine in (achse.xaxis, achse.yaxis):
        eine.set_major_locator(MultipleLocator(teilung[1] - teilung[0]))
        eine.set_major_formatter(lambda x, _: f"{x:g}".replace(".", ","))
    achse.set_xlabel(flaeche.achsennamen[0], color=_NEBENTEXT)
    achse.set_ylabel(flaeche.achsennamen[1], color=_NEBENTEXT)
    achse.tick_params(colors=_NEBENTEXT, labelsize=8)
    for seite in achse.spines.values():
        seite.set_visible(False)

    text = [_dezimal(z, stellen) for z in (zahlen.mittel, zahlen.minimum, zahlen.maximum)]
    unterzeile = f"Mittel {text[0]}{e}; Bereich {text[1]} bis {text[2]}{e}"
    if ziel is not None:
        bereich = [_dezimal(z, _stellen(np.array([z]))) if np.isfinite(z) else "" for z in ziel]
        bereich = (
            " bis ".join(bereich)
            if all(bereich)
            else ("ab " if bereich[0] else "bis ") + (bereich[0] or bereich[1])
        )
        anteil = _dezimal(100 * zahlen.anteil_im_ziel, 0)
        unterzeile += f"; {anteil} % im Ziel ({bereich}{e}), übrige schraffiert"
    if toleranzband is not None:
        anteil = np.count_nonzero(im_band) / len(werte)
        unterzeile += f"; {_dezimal(100 * anteil, 0)} % im Toleranzband"
    if zahlen.ohne_wert:
        unterzeile += f"; {zahlen.ohne_wert} Plätze ohne Wert"
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    achse.annotate(titel, (0, 1), (0, 24), color=_TEXT, fontsize=12, fontweight="bold", **links)
    achse.annotate(unterzeile, (0, 1), (0, 8), color=_NEBENTEXT, fontsize=9, **links)
    kasten = achse.inset_axes([1.03, 0, 0.18 / max(breite, 4), 1])
    legende = bild.colorbar(zellen, cax=kasten, ticks=grenzen, extend=pfeile)
    legende.outline.set_visible(False)
    legende.ax.set_title(einheit, color=_NEBENTEXT, fontsize=9, loc="left")
    legende.ax.set_yticklabels([_dezimal(g, _stellen(grenzen)) for g in grenzen])
    legende.ax.tick_params(colors=_NEBENTEXT, labelsize=8, length=0)
    if einfarbig:
        # Auf dem Farbbalken und mit genauen Grenzen unter der Karte
        for (von, bis), farbe in (
            ((unten, oben), toleranzband.farbe),
            ((-np.inf, unten), toleranzband.farbe_unter),
            ((oben, np.inf), toleranzband.farbe_ueber),
        ):
            von, bis = max(von, grenzen[0]), min(bis, grenzen[-1])
            if farbe is not None and von < bis:
                legende.ax.axhspan(von, bis, color=farbe, linewidth=0, zorder=5)
        achse.legend(
            handles=[Patch(color=farbe, label=text) for _, farbe, text in einfarbig],
            loc="upper left", bbox_to_anchor=(0, -0.55 / hoehe), ncols=3, frameon=False,
            borderaxespad=0, fontsize=9, labelcolor=_NEBENTEXT, handlelength=1.2,
        )  # fmt: skip
    bild.savefig(pfad, bbox_inches="tight")


def zeichne_differenz(
    flaeche: Publikumsflaeche | Schnittraster,
    werte,
    vergleich,
    pfad: str | Path,
    titel: str,
    stufe: float = 1.0,
    **angaben,
):
    """Karte von werte - vergleich mit symmetrischer Farbskala, siehe `differenzskala`.

    Plaetze, an denen einer der beiden Werte fehlt, sind grau mit Kreuzen.
    angaben: wie bei `zeichne_karte`.
    """
    werte, vergleich = np.asarray(werte, dtype=float), np.asarray(vergleich, dtype=float)
    if werte.shape != vergleich.shape:
        raise ValueError("Beide Varianten brauchen gleich viele Werte")
    differenz = np.full(werte.shape, np.nan)
    beide = np.isfinite(werte) & np.isfinite(vergleich)
    differenz[beide] = werte[beide] - vergleich[beide]
    angaben = {"farbskala": differenzskala(differenz, stufe), **angaben}
    zeichne_karte(flaeche, differenz, pfad, titel, stufe=stufe, **angaben)


def _zeichne_isolinien(achse, flaeche, werte: np.ndarray, linien):
    from matplotlib.patheffects import withStroke
    from matplotlib.tri import Triangulation

    linien = np.unique(np.asarray(linien, dtype=float))
    gueltig = np.isfinite(werte)
    orte = flaeche.lage_m(flaeche.punkte_m[gueltig])
    werte = werte[gueltig]
    linien = linien[(linien > werte.min()) & (linien < werte.max())]
    # Eine einzelne Reihe von Plaetzen spannt keine Flaeche auf
    if len(linien) == 0 or len(orte) < 3 or np.linalg.matrix_rank(orte - orte[0], tol=1e-6) < 2:
        return
    netz = Triangulation(*orte.T)
    # Dreiecke ueber Luecken und Einbuchtungen hinweg weglassen: laenger als eine Zelldiagonale
    ecken = orte[netz.triangles]
    laengste = np.linalg.norm(ecken - np.roll(ecken, 1, axis=1), axis=2).max(axis=1)
    zelle = flaeche.lage_m(flaeche.zellen_m[0])
    diagonale = max(np.linalg.norm(zelle[2] - zelle[0]), np.linalg.norm(zelle[3] - zelle[1]))
    netz.set_mask(laengste > 1.01 * diagonale)
    if netz.mask.all():
        return
    kurven = achse.tricontour(netz, werte, levels=linien, colors=_TEXT, linewidths=0.9, zorder=2.8)
    rand = [withStroke(linewidth=2.2, foreground="white")]
    kurven.set_path_effects(rand)
    stellen = _stellen(linien)
    for schrift in achse.clabel(kurven, fontsize=8, fmt=lambda x: _dezimal(x, stellen)):
        schrift.set_path_effects(rand)


def _stellen(grenzen: np.ndarray) -> int:
    """Kleinste Zahl von Nachkommastellen, mit der alle Grenzen genau dastehen."""
    return next((n for n in range(4) if np.allclose(np.round(grenzen, n), grenzen, atol=1e-6)), 4)
