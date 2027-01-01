# SPDX-License-Identifier: GPL-3.0-or-later
"""Bilder zum Nachschlagen: wie Akufora den Schall verfolgt und was jedes Verfahren rechnet.

Feste Zeichnungen, gerechnet wird dafuer nichts. Die Zahlen stammen aus dem Beispielsaal (2993 m³),
Lautsprecher "Links", Hoerplatz "Mitte". Wie die Diagramme bleiben sie auch im dunklen Farbschema
hell.
"""

import io

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Polygon, Rectangle

from akufora.oberflaeche.sprache import uebersetze as _t

BLAU, ORANGE, GRUEN = "#257de0", "#f47230", "#00b894"
TEXT, NEBEN, LINIE, UEBERGANG = "#191919", "#5c5c5c", "#c9c9c9", "#ececec"
ZOLL_BREIT = 5.4

# Ankunftszeiten nach dem Signal in ms
DIREKT_MS = 27.8
REFLEXIONEN_MS = (
    30.9, 34.3, 36.9, 38.4, 43.4, 54.6, 56.2, 58.2, 60.7, 61.3, 74.3, 75.6, 81.9, 85.4, 87.9, 88.7,
    89.7, 91.0, 93.9, 94.3, 96.5, 107.9, 112.4, 117.5, 129.1,
)  # fmt: skip
STRAHLEN_MS, ENDE_MS = 30, 1800
GRENZE_HZ, BLENDE_HZ = 250, 199  # dazwischen blendet die Breitband-Impulsantwort ueber
#: Verfahren -> was darin steckt
INHALT = {
    "direktschall": {"direkt"},
    "reflexionen": {"direkt", "spiegel"},
    "energie_zeit_kurve": {"direkt", "spiegel", "strahlen", "grob"},
    "wellen": {"wellen"},
    "impulsantwort": {"direkt", "spiegel", "strahlen", "wellen", "blende"},
}

# Laengsschnitt, Wege darauf projiziert: x und z in m
BOX, PLATZ, LAENGE_M, HOEHE_M = (5, 4.5), (13, 1.2), 24, 9
SPIEGELWEGE = (
    [BOX, (11.3, 0), PLATZ],
    [BOX, (7.3, 7.5), PLATZ],
    [BOX, (6.9, 7.5), (12.2, 0), PLATZ],
    [BOX, (6.9, 0), (10, 7.6), PLATZ],
)
STRAHLWEGE = (
    [(5.0, 4.5), (9.0, 7.7), (21.4, 0.0), (24.0, 1.6), (20.3, 3.9), (17.1, 0.0)],
    [(5.0, 4.5), (13.5, 0.0), (21.7, 4.1), (24.0, 3.8), (2.9, 1.0), (0.0, 1.4)],
    [(5.0, 4.5), (0.0, 6.3), (4.0, 7.8), (18.8, 3.9), (24.0, 7.4), (0.0, 6.3)],
)
WELLENLAENGE_M = 2.7  # 125 Hz


def saalschnitt(aufloesung_dpi: float) -> bytes:
    """Zweimal derselbe Saal als PNG: oben Strahlen, unten Wellen."""
    bild = _bild(4.6)
    oben, unten = (bild.add_axes((0.02, y, 0.96, 0.4)) for y in (0.54, 0.02))
    for achse, titel in (
        (oben, _t("Mittlere und hohe Töne: Schall als Strahlen")),
        (unten, _t("Bass: Schall als Wellen")),
    ):
        _saal(achse)
        achse.set_title(titel, loc="left", size=9, weight="bold", pad=4)

    for weg in STRAHLWEGE:
        oben.plot(*np.transpose(weg), color=GRUEN, lw=1.2, ls=(0, (1, 1.6)), zorder=3)
    for weg in SPIEGELWEGE:
        oben.plot(*np.transpose(weg), color=ORANGE, lw=1.5, ls="--", zorder=5)
    oben.plot(*np.transpose([BOX, PLATZ]), color=TEXT, lw=2.4, zorder=7)
    oben.add_patch(Circle(PLATZ, 1, fill=False, ec=GRUEN, lw=1.4, zorder=8))

    rahmen = Rectangle((0, 0), LAENGE_M, HOEHE_M, transform=unten.transData)
    x, z = BOX
    for hoehe, deckkraft in ((z, 1), (2 * HOEHE_M - z, 0.4), (-z, 0.4)):  # Saal, Decke, Boden
        for radius in np.arange(WELLENLAENGE_M, 30, WELLENLAENGE_M):
            welle = Circle((x, hoehe), radius, fill=False, ec=BLAU, lw=1.2, alpha=deckkraft)
            unten.add_patch(welle)
            welle.set_clip_path(rahmen)
    return _png(bild, aufloesung_dpi)


def _saal(achse):
    achse.set(xlim=(-0.2, LAENGE_M + 0.2), ylim=(-0.2, HOEHE_M + 0.2), aspect="equal")
    achse.axis("off")
    bauteil = {"fc": "#dddddd", "ec": TEXT, "lw": 0.9, "zorder": 6}
    achse.add_patch(Rectangle((0, 0), LAENGE_M, HOEHE_M, fill=False, ec=TEXT, lw=1.4, zorder=6))
    achse.add_patch(Rectangle((0, 0), 5, 1, **bauteil))
    achse.add_patch(Polygon([(18, 3.5), (24, 4.5), (24, 4.8), (18, 3.8)], **bauteil))
    achse.plot(*BOX, marker="s", ms=8, color=TEXT, zorder=10)
    achse.plot(*PLATZ, marker="o", ms=8, mfc="white", mec=TEXT, mew=1.8, zorder=10)
    frei = {"fc": "white", "ec": "none", "pad": 1}
    for x, z, text, grund in (
        (2.5, 0.5, _t("Bühne"), None),
        (22.4, 3.4, _t("Rang"), frei),
        (BOX[0], BOX[1] + 0.95, _t("Box"), frei),
        (PLATZ[0] + 1.3, PLATZ[1], _t("Hörplatz"), frei),
    ):
        lage = "left" if text == _t("Hörplatz") else "center"
        achse.text(x, z, text, ha=lage, va="center", size=7.5, bbox=grund, zorder=9)


def verfahren(name: str, aufloesung_dpi: float) -> bytes:
    """Zeit und Tonhoehe eines Verfahrens als PNG; name: Schluessel aus INHALT."""
    inhalt = INHALT[name]
    bild = _bild(1.9)
    achse = bild.add_axes((0.105, 0.14, 0.875, 0.82))
    achse.set(xscale="log", yscale="log", xlim=(20, 2000), ylim=(20, 10_000))
    achse.set_xticks([30, 100, 300, 1000], ["30 ms", "100 ms", "300 ms", "1 s"])
    achse.set_yticks([20, 63, 250, 1000, 4000], ["20 Hz", "63 Hz", "250 Hz", "1 kHz", "4 kHz"])
    achse.minorticks_off()
    achse.tick_params(length=2.5, labelsize=7.5)
    for rand in achse.spines.values():
        rand.set_color(LINIE)
    achse.axhline(GRENZE_HZ, color=NEBEN, lw=0.6, ls=(0, (3, 3)), zorder=1)
    ab_hz = BLENDE_HZ if "blende" in inhalt else 20
    if "strahlen" in inhalt:
        _strahlen(achse, (STRAHLEN_MS, ENDE_MS), (ab_hz, 10_000), 900, np.geomspace)
    if "spiegel" in inhalt:
        achse.vlines(REFLEXIONEN_MS, ab_hz, 10_000, color=ORANGE, lw=0.9)
    if "direkt" in inhalt:
        achse.vlines(DIREKT_MS, ab_hz, 10_000, color=TEXT, lw=2.4)
    if "wellen" in inhalt:
        bis_hz = BLENDE_HZ if "blende" in inhalt else GRENZE_HZ
        breite = ENDE_MS - DIREKT_MS
        achse.add_patch(Rectangle((DIREKT_MS, 20), breite, bis_hz - 20, fc=BLAU, alpha=0.13, lw=0))
        zeit = np.geomspace(DIREKT_MS, ENDE_MS, 400)
        for hoehe in np.geomspace(27, bis_hz * 0.82, 4):
            welle = np.exp(0.12 * np.sin(np.log(zeit / DIREKT_MS) * 14))
            achse.plot(zeit, hoehe * welle, color=BLAU, lw=1)
        if "blende" in inhalt:
            ecke, hoehe = (DIREKT_MS, BLENDE_HZ), GRENZE_HZ - BLENDE_HZ
            achse.add_patch(Rectangle(ecke, breite, hoehe, fc=UEBERGANG, ec=NEBEN,
                                      hatch="//////", lw=0, zorder=5))  # fmt: skip
    if "grob" in inhalt:
        rahmen = {"fc": "white", "ec": NEBEN, "lw": 0.6, "pad": 2.5}
        achse.text(230, 60, _t("hier ungenau"), ha="center", va="center", size=8, bbox=rahmen)
    return _png(bild, aufloesung_dpi)


def legende(aufloesung_dpi: float) -> bytes:
    """Die Farben und Muster beider Bilder als PNG."""
    bild = _bild(0.82)
    achse = bild.add_axes((0.02, 0, 0.96, 1))
    achse.set(xlim=(0, ZOLL_BREIT), ylim=(0, 0.82))
    achse.axis("off")
    eintraege = (
        ("direkt", _t("Direktschall")), ("spiegel", _t("Erste Reflexionen")),
        ("strahlen", _t("Nachhall aus Strahlen")), ("wellen", _t("Wellen")),
        ("blende", _t("Übergang")),
    )  # fmt: skip
    for nr, (art, text) in enumerate(eintraege):
        x, y = (nr % 3) * 1.75 + 0.02, 0.6 - (nr // 3) * 0.38
        feld = (x, y - 0.12), 0.4, 0.24
        if art == "direkt":
            achse.vlines(x + 0.2, y - 0.12, y + 0.12, color=TEXT, lw=2.4)
        elif art == "spiegel":
            achse.vlines(x + np.array([0.05, 0.14, 0.2, 0.33]), y - 0.12, y + 0.12, color=ORANGE)
        elif art == "strahlen":
            _strahlen(achse, (x, x + 0.4), (y - 0.12, y + 0.12), 45, np.linspace)
        elif art == "wellen":
            achse.add_patch(Rectangle(*feld, fc=BLAU, alpha=0.13, lw=0))
            lauf = np.linspace(0, 0.4, 60)
            for hoehe in (-0.06, 0, 0.06):
                achse.plot(x + lauf, y + hoehe + 0.02 * np.sin(lauf * 40), color=BLAU, lw=1)
        else:
            achse.add_patch(Rectangle(*feld, fc=UEBERGANG, ec=NEBEN, hatch="//////", lw=0))
        achse.text(x + 0.48, y, text, va="center", size=8)
    return _png(bild, aufloesung_dpi)


def _strahlen(achse, x, y, zahl: int, stufung):
    """Gruene Flaeche mit Punkten; stufung: linear oder logarithmisch verteilt."""
    achse.add_patch(Rectangle((x[0], y[0]), x[1] - x[0], y[1] - y[0], fc=GRUEN, alpha=0.13, lw=0))
    zufall = np.random.default_rng(2)
    orte = [stufung(*grenzen, 1000)[zufall.integers(0, 1000, zahl)] for grenzen in (x, y)]
    achse.scatter(*orte, s=2.4, c=GRUEN, lw=0, alpha=0.8)


def _bild(hoehe_zoll: float) -> Figure:
    return Figure(figsize=(ZOLL_BREIT, hoehe_zoll), facecolor="white")


def _png(bild: Figure, aufloesung_dpi: float) -> bytes:
    puffer = io.BytesIO()
    with rc_context({"text.parse_math": False, "hatch.linewidth": 0.6}):
        bild.savefig(puffer, format="png", dpi=aufloesung_dpi)
    return puffer.getvalue()
