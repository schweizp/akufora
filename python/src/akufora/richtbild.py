# SPDX-License-Identifier: GPL-3.0-or-later
"""Bilder der Richtcharakteristik: Ballon und Polardiagramme (Pflichtenheft, "Darstellungsformen").

Braucht matplotlib, Extra "karte".
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from akufora.abstrahlung import (
    BEREICH_DB,
    ballonkoerper,
    oeffnungswinkel_grad,
    richtpegel_db,
    staerkste_richtung,
)
from akufora.ansicht import _kamera, schattierung
from akufora.diagramm import _STRICHE, FARBEN, _hertz
from akufora.direktschall import Quelle
from akufora.farbskala import Farbskala
from akufora.karte import _NEBENTEXT, _TEXT, STANDARD, Einfaerbung, _dezimal
from akufora.lautsprecher import Lautsprecher
from akufora.texte import uebersetze

BAENDER_HZ = (125, 500, 2000, 8000)
JE_ZEILE = 4
STUFE_DB = 6.0  # die erste Farbgrenze ist zugleich der Rand des Oeffnungswinkels
AUFFAELLIG_DB = 1.0  # so viel lauter als die Achse, dass die Richtung im Bild steht


def zeichne_ballon(
    quelle: Quelle | Lautsprecher,
    pfad: str | Path,
    titel: str,
    baender_hz: float | Sequence[float] = BAENDER_HZ,
    bereich_db: float = BEREICH_DB,
    ansicht: str | tuple[float, float] = (-60, 25),
    farbskala: Farbskala | str = STANDARD,
):
    """Abstrahlung je Terz als 3D-Koerper, bis zu acht nebeneinander, als PNG, SVG oder PDF.

    Laenge und Farbe zeigen den Pegel relativ zur Achse; die Mitte liegt bereich_db darunter.
    ansicht: wie bei `zeichne_ansicht`; vorne ist x, links y.
    """
    from matplotlib.collections import PolyCollection

    baender = _baender(baender_hz)
    kamera = _kamera(ansicht, None, None)
    koerper = [ballonkoerper(quelle, b, bereich_db) for b in baender]
    skala = ballonskala(np.concatenate([k.pegel_db for k in koerper]), bereich_db, farbskala)
    farben = np.split(skala.farben(), np.cumsum([len(k.pegel_db) for k in koerper])[:-1])
    weite = max(1.5, 1.05 * max(np.abs(k.vierecke).max() for k in koerper))

    spalten = min(len(baender), JE_ZEILE)
    zeilen = -(-len(baender) // JE_ZEILE)
    bild = _figur((2.6 * spalten + 0.9, 3.2 * zeilen))
    for nr, (b, k, farbe) in enumerate(zip(baender, koerper, farben, strict=True)):
        achse = bild.add_subplot(zeilen, spalten, nr + 1)
        vorne = np.flatnonzero(k.normalen @ kamera.blick < 0)
        lage, tiefe = kamera.bild(k.vierecke[vorne])
        folge = np.argsort(-tiefe.mean(axis=1))
        flaechen = farbe[vorne] * schattierung(k.normalen[vorne], kamera)[:, None]
        achse.add_collection(
            PolyCollection(
                lage[folge], facecolors=flaechen[folge], edgecolors=flaechen[folge],
                linewidths=0.3, zorder=3,
            )
        )  # fmt: skip
        _zeichne_richtungen(achse, kamera, quelle, b, bereich_db)
        achse.set(xlim=(-weite, weite), ylim=(-weite, weite), aspect="equal")
        achse.set_axis_off()
        achse.set_title(_hertz(b) + "Hz", fontsize=10, color=_TEXT, fontweight="bold", pad=2)
        achse.annotate(
            _beschreibe(quelle, b), (0.5, 0), (0, -2), xycoords="axes fraction",
            textcoords="offset points", ha="center", va="top", color=_NEBENTEXT, fontsize=8,
        )  # fmt: skip
        if nr == spalten - 1:
            skala.zeichne_legende(achse, 0.06, 0)
    bild.subplots_adjust(0, 0, 0.93, 1, wspace=0.02, hspace=0.3)
    unterzeile = uebersetze(
        "Pegel relativ zur Achse; Mitte des Körpers = {db} dB", db=_dezimal(-bereich_db, 0)
    )
    _ueberschrift(bild.axes[0], titel, unterzeile, 24)
    bild.savefig(pfad, bbox_inches="tight")


def ballonskala(
    pegel_db: np.ndarray, bereich_db: float = BEREICH_DB, farbskala: Farbskala | str = STANDARD
) -> Einfaerbung:
    """Farben zu Pegeln relativ zur Achse, in Stufen von `STUFE_DB`."""
    oben = max(0.0, np.ceil((pegel_db.max() - AUFFAELLIG_DB) / STUFE_DB) * STUFE_DB)
    grenzen = np.arange(oben, -bereich_db - 1e-9, -STUFE_DB)[::-1]
    return Einfaerbung(np.minimum(pegel_db, oben), grenzen=grenzen, farbskala=farbskala)


def zeichne_polar(
    quelle: Quelle | Lautsprecher,
    pfad: str | Path,
    titel: str,
    baender_hz: float | Sequence[float] = BAENDER_HZ,
    bereich_db: float = BEREICH_DB,
):
    """Polardiagramme waagrecht und senkrecht durch die Achse, bis zu acht Terzen.

    Pegel relativ zur Achse; die Mitte liegt bereich_db darunter.
    """
    baender = _baender(baender_hz)
    if bereich_db <= 0:
        raise ValueError("bereich_db muss größer 0 sein")
    winkel = np.linspace(0, 360, 361)
    schnitte = (
        (uebersetze("Horizontal, von oben gesehen"), "N", (winkel, 0)),
        (uebersetze("Vertikal, von rechts gesehen"), "E", (0, winkel)),
    )
    pegel = [richtpegel_db(quelle, *lage, baender) for _, _, lage in schnitte]
    hoechster = max(p.max() for p in pegel)
    oben = 1.0 if hoechster <= 1 else np.ceil(hoechster / 5) * 5
    ringe = np.arange(0, -bereich_db, -10)
    if oben >= 10:
        ringe = np.append(ringe, np.arange(10, oben + 1, 10))
    ringe = np.sort(ringe)

    bild = _figur((8.6, 4.2))
    for nr, ((name, norden, _), werte) in enumerate(zip(schnitte, pegel, strict=True)):
        achse = bild.add_subplot(1, 2, nr + 1, projection="polar")
        achse.set_theta_zero_location(norden)
        achse.set_axisbelow(True)
        for i, b in enumerate(baender):
            achse.plot(
                np.radians(winkel), np.maximum(werte[:, i], -bereich_db), color=FARBEN[i],
                linestyle=_STRICHE[i], linewidth=1.8, label=_hertz(b) + "Hz",
            )  # fmt: skip
        achse.plot(np.radians(winkel), np.full(361, -6.0), color=_NEBENTEXT, lw=0.8, ls=":")
        achse.set(ylim=(-bereich_db, oben), xlim=(0, 2 * np.pi))
        achse.set_yticks(ringe, [_dezimal(r, 0) for r in ringe])
        achse.set_rlabel_position(105)
        grad = np.arange(-150, 181, 30)
        achse.set_xticks(np.radians(grad % 360), [_dezimal(g, 0) + "°" for g in grad])
        achse.tick_params(colors=_NEBENTEXT, labelsize=8)
        achse.grid(color="#e6e6e6", linewidth=0.7)
        achse.spines["polar"].set_color("#c4c4c4")
        achse.set_title(name, fontsize=9, color=_NEBENTEXT, pad=10)
    bild.subplots_adjust(0, 0, 1, 0.92, wspace=0.18)
    weiten = oeffnungswinkel_grad(quelle, baender)
    linien = bild.axes[1].lines[: len(baender)]
    bild.axes[1].legend(
        linien, [f"{_hertz(b)}Hz: {_weite(w)}" for b, w in zip(baender, weiten, strict=True)],
        title=uebersetze("Öffnungswinkel bis −6 dB\nhorizontal × vertikal"), alignment="left",
        loc="upper left", bbox_to_anchor=(1.12, 1), frameon=False, fontsize=9, title_fontsize=8.5,
        labelcolor=_TEXT, handlelength=2.6,
    )  # fmt: skip
    unterzeile = uebersetze("Pegel in dB relativ zur Achse; gepunktet: −6 dB")
    _ueberschrift(bild.axes[0], titel, unterzeile, 46)
    bild.savefig(pfad, bbox_inches="tight")


def _figur(groesse):
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError(
            'Richtbilder brauchen matplotlib: pip install "akufora[karte]"'
        ) from fehler
    bild = Figure(figsize=groesse, dpi=150, facecolor="white")
    FigureCanvasAgg(bild)
    return bild


def _ueberschrift(achse, titel: str, unterzeile: str, abstand_pt: float):
    neben = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    achse.annotate(
        titel, (0, 1), (0, abstand_pt + 16), color=_TEXT, fontsize=12, fontweight="bold", **neben
    )
    achse.annotate(unterzeile, (0, 1), (0, abstand_pt), color=_NEBENTEXT, fontsize=9, **neben)


def _baender(baender_hz) -> list[float]:
    baender = [float(b) for b in np.atleast_1d(baender_hz)]
    if not 1 <= len(baender) <= len(FARBEN):
        raise ValueError(f"Möglich sind 1 bis {len(FARBEN)} Terzen")
    return baender


def _weite(winkel: np.ndarray) -> str:
    return " × ".join(_dezimal(w, 0) + "°" for w in winkel)


def _beschreibe(quelle, band_hz: float) -> str:
    text = uebersetze("−6 dB: {weite}", weite=_weite(oeffnungswinkel_grad(quelle, [band_hz])[0]))
    azimut, elevation, pegel = staerkste_richtung(quelle, band_hz)
    if pegel > AUFFAELLIG_DB:
        text += "\n" + uebersetze(
            "+{db} dB bei Azimut {azimut}°,\nElevation {elevation}°", db=_dezimal(pegel, 1),
            azimut=_dezimal(azimut, 0), elevation=_dezimal(elevation, 0),
        )  # fmt: skip
    return text


def _zeichne_richtungen(achse, kamera, quelle, band_hz: float, bereich_db: float):
    """Pfeile nach vorne, links und oben ab der Oberflaeche; was nach hinten zeigt, fehlt."""
    winkel = np.array([(0, 0), (90, 0), (0, 90)])
    laenge = np.maximum(1 + richtpegel_db(quelle, *winkel.T, [band_hz])[:, 0] / bereich_db, 0)
    namen = (uebersetze("vorne"), uebersetze("links"), uebersetze("oben"))
    for richtung, von, name in zip(np.eye(3), laenge, namen, strict=True):
        a, b = kamera.bild(np.outer([von, von + 0.4], richtung))[0]
        # Nach hinten oder genau zur Kamera
        if richtung @ kamera.blick > 1e-9 or np.linalg.norm(b - a) < 0.05:
            continue
        achse.annotate(
            "", b, a, arrowprops=dict(arrowstyle="-|>", color=_TEXT, shrinkA=0, shrinkB=0, lw=1),
            zorder=5,
        )  # fmt: skip
        achse.annotate(
            name, b + 0.13 * (b - a) / np.linalg.norm(b - a), ha="center", va="center",
            fontsize=7.5, color=_NEBENTEXT, zorder=6,
        )  # fmt: skip
