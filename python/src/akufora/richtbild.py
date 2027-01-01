# SPDX-License-Identifier: GPL-3.0-or-later
"""Bilder der Richtcharakteristik, siehe "Darstellungsformen" im Pflichtenheft.

Braucht matplotlib, Extra "karte".
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from akufora.abstrahlung import (
    BEREICH_DB,
    ballonkoerper,
    grenzwinkel_grad,
    oeffnungswinkel_grad,
    richtpegel_db,
    staerkste_richtung,
)
from akufora.ansicht import _kamera, schattierung
from akufora.ausschnitt import Leser, Stelle, beschneide, lesbar, speichere
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.diagramm import _FREQUENZEN, _GROESSE_ZOLL, _STRICHE, FARBEN, _hertz
from akufora.direktschall import Quelle
from akufora.farbskala import Farbskala
from akufora.karte import _NEBENTEXT, _TEXT, STANDARD, Einfaerbung, _dezimal
from akufora.lautsprecher import Lautsprecher
from akufora.texte import uebersetze

BAENDER_HZ = (125, 500, 2000, 8000)
JE_ZEILE = 4
FLACH_ZOLL = 2.8  # niedrigere Bilder, etwa im Fenster, kommen mit weniger Rand aus
RICHTUNGEN = ("beide", "horizontal", "vertikal")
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
    speichere(bild, pfad)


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
    richtung: str = "beide",
):
    """Polardiagramme waagrecht und senkrecht durch die Achse, bis zu acht Terzen.

    Pegel relativ zur Achse; die Mitte liegt bereich_db darunter. richtung: "beide" oder nur
    "horizontal" oder "vertikal".
    """
    wahl = _schnitte(richtung)
    baender = _baender(baender_hz)
    if bereich_db <= 0:
        raise ValueError("bereich_db muss größer 0 sein")
    winkel = np.linspace(0, 360, 361)
    schnitte = (
        (uebersetze("Horizontal, von oben gesehen"), "N", (winkel, 0)),
        (uebersetze("Vertikal, von rechts gesehen"), "E", (0, winkel)),
    )
    schnitte = [schnitte[nr] for nr in wahl]
    pegel = [richtpegel_db(quelle, *lage, baender) for _, _, lage in schnitte]
    hoechster = max(p.max() for p in pegel)
    oben = 1.0 if hoechster <= 1 else np.ceil(hoechster / 5) * 5
    ringe = np.arange(0, -bereich_db, -10)
    if oben >= 10:
        ringe = np.append(ringe, np.arange(10, oben + 1, 10))
    ringe = np.sort(ringe)

    bild = _figur((4.0 * len(wahl) + 0.6, 4.2))
    for nr, ((name, norden, _), werte) in enumerate(zip(schnitte, pegel, strict=True)):
        achse = bild.add_subplot(1, len(wahl), nr + 1, projection="polar")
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
        lesbar(
            achse, _lies_polar(baender, werte, norden == "N", bereich_db, oben),
            ((-1, 1), (-1, 1)),
        )  # fmt: skip
    bild.subplots_adjust(0, 0, 1, 0.92, wspace=0.18)
    weiten = oeffnungswinkel_grad(quelle, baender)
    linien = bild.axes[-1].lines[: len(baender)]
    bild.axes[-1].legend(
        linien, [f"{_hertz(b)}Hz: {_weite(w)}" for b, w in zip(baender, weiten, strict=True)],
        title=uebersetze("Öffnungswinkel bis −6 dB\nhorizontal × vertikal"), alignment="left",
        loc="upper left", bbox_to_anchor=(1.12, 1), frameon=False, fontsize=9, title_fontsize=8.5,
        labelcolor=_TEXT, handlelength=2.6,
    )  # fmt: skip
    unterzeile = uebersetze("Pegel in dB relativ zur Achse; gepunktet: −6 dB")
    _ueberschrift(bild.axes[0], titel, unterzeile, 46)
    speichere(bild, pfad)


def zeichne_richtdiagramm(
    quelle: Quelle | Lautsprecher,
    pfad: str | Path,
    titel: str,
    richtung: str = "beide",
    bereich_db: float = BEREICH_DB,
    farbskala: Farbskala | str = STANDARD,
):
    """Pegel relativ zur Achse als Farbe ueber Terz (waagrecht) und Winkel (senkrecht).

    richtung: "horizontal" (positive Winkel nach links), "vertikal" (nach oben) oder "beide". Die
    Linie zeigt, wo der Pegel von der Achse aus zum ersten Mal 6 dB tiefer liegt.
    """
    wahl = _schnitte(richtung)
    if bereich_db <= 0:
        raise ValueError("bereich_db muss größer 0 sein")
    baender = list(TERZ_MITTENFREQUENZEN)
    winkel = np.arange(-180, 181, 2.0)
    pegel = [richtpegel_db(quelle, *((0, winkel) if nr else (winkel, 0)), baender) for nr in wahl]
    skala = ballonskala(np.stack(pegel), bereich_db, farbskala)
    # Links, rechts, oben, unten; beide Schnitte fangen mit den positiven Winkeln an
    grenzen = grenzwinkel_grad(quelle, baender, [0, 180, 90, 270], STUFE_DB)
    namen = (
        (uebersetze("Horizontal"), uebersetze("links"), uebersetze("rechts")),
        (uebersetze("Vertikal"), uebersetze("oben"), uebersetze("unten")),
    )
    kanten = np.arange(len(baender) + 1) - 0.5
    zeilen = np.concatenate([[-180], winkel[:-1] + 1, [180]])

    bild = _figur(_GROESSE_ZOLL.get() or (4.4 * len(wahl) + 1.0, 4.2))
    breite, hoehe = bild.get_size_inches()
    achsen = bild.subplots(1, len(wahl), sharey=True, squeeze=False)[0]
    flach = hoehe < FLACH_ZOLL  # dann zaehlt jede Zeile neben dem Diagramm
    unten, oben = (0.25, 0.55) if flach else (0.55, 1.0)
    bild.subplots_adjust(
        0.75 / breite, unten / hoehe, 1 - 0.85 / breite, 1 - oben / hoehe, wspace=0.08
    )
    for achse, nr, werte in zip(achsen, wahl, pegel, strict=True):
        name, plus, minus = namen[nr]
        achse.pcolormesh(
            kanten, zeilen, np.minimum(werte, skala.grenzen[-1]),
            cmap=skala.tabelle, norm=skala.norm, rasterized=True,
        )  # fmt: skip
        for werte_grad in (grenzen[2 * nr], -grenzen[2 * nr + 1]):
            # Wo der Pegel nie so weit abfaellt, gibt es keine Grenze
            grenze = np.where(np.abs(werte_grad) < 180, werte_grad, np.nan)
            for farbe, dicke in (("white", 3.2), ("black", 1.5)):
                achse.stairs(grenze, kanten, baseline=None, color=farbe, linewidth=dicke)
        achse.axhline(0, color="black", linewidth=0.7, linestyle=":")
        achse.set(xlim=(kanten[0], kanten[-1]), ylim=(-180, 180))
        beschneide(achse, namen=(False, True))
        lesbar(achse, _lies_richtdiagramm(baender, winkel, werte, plus, minus))
        (links, rechts), (unten_grad, oben_grad) = achse.get_xlim(), achse.get_ylim()
        stellen = [f for f in _FREQUENZEN if f in baender] if rechts - links > 15 else baender
        stellen = [f for f in stellen if links <= baender.index(f) <= rechts]
        achse.set_xticks([baender.index(f) for f in stellen], [_hertz(f).strip() for f in stellen])
        schritt = (90 if flach else 30) if oben_grad - unten_grad > 150 else 10
        winkelstriche = np.arange(-180, 181, schritt)
        da = (winkelstriche >= unten_grad) & (winkelstriche <= oben_grad)
        achse.set_yticks(winkelstriche[da])
        achse.yaxis.set_major_formatter(lambda w, _: _dezimal(w, 0) + "°")
        achse.tick_params(colors=_NEBENTEXT, labelsize=8, length=2)
        achse.spines[:].set_visible(False)
        if not flach:
            achse.set_xlabel(uebersetze("Frequenz in Hz"), color=_NEBENTEXT, fontsize=8.5)
        achse.set_title(
            uebersetze("{name}: + {plus}, − {minus}", name=name, plus=plus, minus=minus),
            fontsize=9, color=_NEBENTEXT, loc="left", pad=5,
        )  # fmt: skip
    skala.einheit = "dB"
    skala.zeichne_legende(achsen[-1], 0.12 / achsen[-1].get_position().width / breite, 0)
    unterzeile = uebersetze("Pegel in dB relativ zur Achse; Linie: −6 dB")
    if flach:
        _ueberschrift(achsen[0], titel, "", 3)
        achsen[-1].annotate(
            unterzeile, (1, 1), (0, 19), xycoords="axes fraction", textcoords="offset points",
            ha="right", color=_NEBENTEXT, fontsize=9,
        )  # fmt: skip
    else:
        _ueberschrift(achsen[0], titel, unterzeile, 22)
    speichere(bild, pfad)


def _seite(winkel: float, plus: str, minus: str) -> str:
    """Winkel als Text, etwa "30° links"."""
    seite = f" {plus if winkel > 0 else minus}" if 0 < abs(winkel) < 180 else ""
    return f"{_dezimal(abs(winkel), 0)}°{seite}"


def _lies_richtdiagramm(baender, winkel, werte, plus: str, minus: str) -> Leser:
    def lies(x, y, _je_x, _je_y):
        i = int(np.clip(round(x), 0, len(baender) - 1))
        j = int(np.argmin(np.abs(winkel - y)))
        pegel = _dezimal(werte[j, i], 1)
        return Stelle(f"{_hertz(baender[i])}Hz, {_seite(winkel[j], plus, minus)}: {pegel} dB")

    return lies


def _lies_polar(baender, werte, waagrecht: bool, bereich_db: float, oben: float) -> Leser:
    """x und y gehen von -1 bis 1 ueber den Kreis. werte: je Grad und Band, (361, B)."""
    plus, minus = (
        (uebersetze("links"), uebersetze("rechts"))
        if waagrecht
        else (uebersetze("oben"), uebersetze("unten"))
    )

    def lies(x, y, _je_x, _je_y):
        weite = np.hypot(x, y)
        if weite > 1 or weite < 0.02:
            return None
        grad = round(np.degrees(np.arctan2(y, x)) - 90 * waagrecht) % 360
        radien = (np.maximum(werte[grad], -bereich_db) + bereich_db) / (oben + bereich_db)
        nah = int(np.argmin(np.abs(radien - weite)))
        zeilen = [_seite(grad if grad <= 180 else grad - 360, plus, minus)]
        for i, b in enumerate(baender):
            marke = "▸ " if i == nah and len(baender) > 1 else ""
            zeilen.append(f"{marke}{_hertz(b)}Hz: {_dezimal(werte[grad, i], 1)} dB")
        richtung = np.radians(grad + 90 * waagrecht)
        ort = radien[nah] * np.cos(richtung), radien[nah] * np.sin(richtung)
        return Stelle("\n".join(zeilen), ort)

    return lies


def _schnitte(richtung: str) -> tuple[int, ...]:
    """0 fuer den waagrechten, 1 fuer den senkrechten Schnitt."""
    if richtung not in RICHTUNGEN:
        raise ValueError(f"richtung muss {', '.join(RICHTUNGEN[:-1])} oder vertikal sein")
    return {"beide": (0, 1), "horizontal": (0,), "vertikal": (1,)}[richtung]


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
