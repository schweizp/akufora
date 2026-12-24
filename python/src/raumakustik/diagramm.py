# SPDX-License-Identifier: GPL-3.0-or-later
"""Diagramme je Hoerplatz (Pflichtenheft, "Darstellungsformen").

Frequenzgang, Nachhallzeit je Terz, Impulsantwort, Energie-Zeit-Kurve und Reflektogramm, als PNG,
SVG oder PDF (nach der Dateiendung). Zeiten zaehlen ab der ersten Ankunft am Platz.
Braucht matplotlib, Extra "karte".
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from raumakustik.direktschall import summenpegel
from raumakustik.geometrie import Raum
from raumakustik.impulsantwort import Impulsantwort
from raumakustik.karte import _LINIE, _NEBENTEXT, _TEXT, _dezimal
from raumakustik.kennwerte import abklingkurve_db, kennwerte
from raumakustik.messung import ankunft_s
from raumakustik.raytracing import EnergieZeitKurve
from raumakustik.spiegelquellen import Ankunft
from raumakustik.texte import uebersetze, zahlentext

# Reihenfolge so gewaehlt, dass Nachbarn auch bei Farbenfehlsichtigkeit unterscheidbar sind
FARBEN = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
)  # fmt: skip
_ZEICHEN = "osD^vPX*"
_STRICHE = ("-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), (0, (1, 1)), (0, (8, 3)))
_FREQUENZEN = (31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000)
VORLAUF_MS = 5.0
BENANNTE_QUELLEN, BENANNTE_REFLEXIONEN = 4, 4  # im Reflektogramm


def zeichne_frequenzgang(
    kurven: Mapping[str, object],
    pfad: str | Path,
    titel: str,
    unterzeile: str = "",
    grenzen_db: tuple[float, float] | None = None,
):
    """Pegel ueber der Frequenz, bis zu acht Kurven (Plaetze, Varianten, ...).

    kurven: je Name 28 Terzpegel in dB oder ein Paar (Frequenzen in Hz, Pegel in dB), etwa von
        `Impulsantwort.pegel_db`.
    grenzen_db: Bereich der Pegelachse; ohne Angabe hoechstens 60 dB, damit tiefe Ausloeschungen
        den Rest nicht stauchen.
    """
    kurven = _frequenzkurven(kurven)
    werte = np.concatenate([w for _, w in kurven.values()])
    if grenzen_db is None:
        unten, oben = _pegelbereich(werte[np.isfinite(werte)], 60)
        grenzen_db = min(unten, oben - 30), oben
    _zeichne_ueber_frequenz(
        kurven, pfad, titel, unterzeile, uebersetze("Pegel in dB re 20 µPa"), grenzen_db
    )


def zeichne_nachhallzeit(
    kurven: Mapping[str, object], pfad: str | Path, titel: str, unterzeile: str = ""
):
    """Nachhallzeit in s ueber der Frequenz, bis zu acht Kurven wie bei `zeichne_frequenzgang`.

    Baender ohne auswertbare Nachhallzeit (nan) bleiben leer.
    """
    kurven = _frequenzkurven(kurven)
    werte = np.concatenate([w for _, w in kurven.values()])
    oben = werte[np.isfinite(werte)].max() * 1.1
    _zeichne_ueber_frequenz(
        kurven, pfad, titel, unterzeile, uebersetze("Nachhallzeit in s"), (0, oben)
    )


def zeichne_impulsantwort(
    antwort: Impulsantwort,
    pfad: str | Path,
    titel: str,
    punkt: int = 0,
    bis_ms: float = 200.0,
):
    """Schalldruck eines Platzes bis bis_ms nach der ersten Ankunft."""
    h = antwort.druck_pa[punkt]
    if not np.any(h):
        raise ValueError("Impulsantwort ist leer")
    beginn = float(ankunft_s(h[None], antwort.abtastrate_hz)[0])
    zeit = _zeit_ms(np.arange(len(h)) / antwort.abtastrate_hz, beginn, bis_ms)
    wahl = (zeit >= -VORLAUF_MS) & (zeit <= bis_ms)
    spitze = int(np.argmax(np.abs(h)))
    bild, achse = _bild(
        titel,
        uebersetze("Erste Ankunft nach {beginn} ms", beginn=_dezimal(beginn * 1e3, 1))
        + uebersetze("; Spitze {spitze} ms danach", spitze=_dezimal(zeit[spitze], 1)),
    )
    achse.axhline(0, color=_LINIE, linewidth=0.8, zorder=1)
    achse.plot(zeit[wahl], h[wahl], color=FARBEN[0], linewidth=0.9)
    achse.set_xlim(zeit[wahl][0], zeit[wahl][-1])
    _beschrifte(
        achse, uebersetze("Zeit nach der ersten Ankunft in ms"), uebersetze("Schalldruck in Pa")
    )
    bild.savefig(pfad, bbox_inches="tight")


def zeichne_energie_zeit_kurve(
    kurve: EnergieZeitKurve,
    pfad: str | Path,
    titel: str,
    punkt: int = 0,
    band_hz: float | None = 1000,
    bis_ms: float | None = None,
    bereich_db: float = 70.0,
):
    """Energie je Zeitschritt und Abklingkurve (Rueckwaertsintegration) eines Platzes.

    Beide sind auf ihren eigenen Hoechstwert bezogen.
    band_hz: Nennfrequenz der Terz; None summiert alle Terzen.
    bis_ms: Ende der Zeitachse; ohne Angabe dort, wo die Abklingkurve den Bereich verlaesst.
    """
    energie = kurve.energie_pa2[punkt]
    energie = energie.sum(axis=1) if band_hz is None else energie[:, _band(band_hz)]
    if not energie.sum() > 0:
        raise ValueError("Die Energie-Zeit-Kurve ist in diesem Band leer")
    beginn = float(kurve.beginn_s[punkt])
    dt = kurve.aufloesung_s
    raender = _zeit_ms(np.arange(len(energie) + 1) * dt, beginn, bis_ms)
    abklingen = np.append(abklingkurve_db(energie), -np.inf)
    if bis_ms is None:
        bis_ms = raender[np.argmax(abklingen < -bereich_db)]
    with np.errstate(divide="ignore"):
        pegel = 10 * np.log10(energie / energie.max())

    unterzeile = uebersetze("Alle Terzen, unbewertet")
    if band_hz is not None:
        unterzeile = uebersetze("Terz {band}Hz", band=_hertz(band_hz))
        k = kennwerte(EnergieZeitKurve(energie[None, :, None], dt, np.array([beginn]), 0.0))
        for name, wert, stellen, einheit in (
            ("T30", k.t30_s, 2, "s"), ("EDT", k.edt_s, 2, "s"), ("C80", k.c80_db, 1, "dB"),
        ):  # fmt: skip
            wert = wert[0, 0]
            text = (
                f"{_dezimal(wert, stellen)} {einheit}"
                if np.isfinite(wert)
                else uebersetze("ohne Wert")
            )
            unterzeile += f"; {name} {text}"
    bild, achse = _bild(titel, unterzeile)
    achse.stairs(
        np.maximum(pegel, -2 * bereich_db), raender, baseline=-2 * bereich_db, fill=True,
        color="#c4c4c4", linewidth=0, label=uebersetze("Energie je Zeitschritt"),
    )  # fmt: skip
    achse.plot(
        raender, np.maximum(abklingen, -2 * bereich_db),
        color=FARBEN[0], linewidth=2, label=uebersetze("Abklingkurve"),
    )  # fmt: skip
    achse.set_xlim(-VORLAUF_MS, bis_ms)
    achse.set_ylim(-bereich_db, 3)
    _beschrifte(
        achse,
        uebersetze("Zeit nach der ersten Ankunft in ms"),
        uebersetze("Pegel in dB, Höchstwert = 0"),
    )
    _legende(achse)
    bild.savefig(pfad, bbox_inches="tight")


def zeichne_reflektogramm(
    ankuenfte: Mapping[str, Sequence[Ankunft]],
    pfad: str | Path,
    titel: str,
    raum: Raum | None = None,
    band_hz: float | None = None,
    bis_ms: float | None = None,
    bereich_db: float = 50.0,
):
    """Direktschall und Reflexionen eines Platzes als einzelne Linien ueber der Zeit.

    ankuenfte: je Quelle das Ergebnis von `reflektogramm`. raum: fuer die Namen der Flaechen an den
        staerksten Reflexionen.
    band_hz: Nennfrequenz einer Terz; ohne Angabe gilt der A-bewertete Summenpegel.
    """
    alle = []  # (Zeit in s, Pegel, Ordnung, Name)
    for quelle, liste in ankuenfte.items():
        for a in liste:
            pegel = summenpegel(a.pegel_db, "A") if band_hz is None else a.pegel_db[_band(band_hz)]
            flaechen = [raum.flaechen[nr].name for nr in a.folge] if raum else []
            name = " + ".join(filter(None, flaechen)) if a.folge else quelle
            if a.folge and name and len(ankuenfte) > 1:
                name += f" ({quelle})"
            if np.isfinite(pegel):
                alle.append((a.zeit_s, float(pegel), len(a.folge), name))
    if not alle:
        raise ValueError("Am Platz kommt weder Direktschall noch eine Reflexion an")
    beginn = min(a[0] for a in alle)
    spaeteste = (max(a[0] for a in alle) - beginn) * 1e3
    if bis_ms is None:
        bis_ms = max(spaeteste * 1.05, 10.0)
    elif bis_ms <= 0:
        raise ValueError("bis_ms muss groesser 0 sein")
    alle = [((zeit - beginn) * 1e3, *rest) for zeit, *rest in alle]
    unten, oben = _pegelbereich(np.array([a[1] for a in alle]), bereich_db)
    sichtbar = [a for a in alle if a[0] <= bis_ms and a[1] >= unten]

    unterzeile = uebersetze("Erste Ankunft nach {beginn} ms", beginn=_dezimal(beginn * 1e3, 1))
    if not any(a[2] == 0 for a in alle):
        unterzeile += uebersetze("; kein Direktschall")
    if fehlen := len(alle) - len(sichtbar):
        unterzeile += uebersetze("; {anzahl} Ankünfte außerhalb des Bildes", anzahl=fehlen)
    bild, achse = _bild(titel, unterzeile)
    for ordnung in range(4):
        gruppe = [a for a in sichtbar if min(a[2], 3) == ordnung]
        if not gruppe:
            continue
        zeit, pegel = np.array([a[:2] for a in gruppe]).T
        farbe = _TEXT if ordnung == 0 else FARBEN[ordnung - 1]
        text = ("Direktschall", "1. Ordnung", "2. Ordnung", "ab 3. Ordnung")[ordnung]
        ebene = 6 - ordnung
        achse.vlines(zeit, unten, pegel, color=farbe, linewidth=1.5, zorder=ebene)
        achse.plot(
            zeit, pegel, _ZEICHEN[ordnung], color=farbe, markeredgecolor="white", markersize=8,
            label=uebersetze(text), zorder=ebene + 0.5,
        )  # fmt: skip
    achse.set_xlim(-0.03 * bis_ms, bis_ms)
    achse.set_ylim(unten, oben)
    if band_hz is None:
        was = uebersetze("Pegel in dB(A)")
    else:
        was = uebersetze("Pegel in dB, Terz {band}Hz", band=_hertz(band_hz))
    _beschrifte(achse, uebersetze("Zeit nach der ersten Ankunft in ms"), was)
    _legende(achse)
    _benenne(achse, sichtbar)
    bild.savefig(pfad, bbox_inches="tight")


def _benenne(achse, ankuenfte):
    """Nummern am Direktschall und an den staerksten Reflexionen, dazu eine Liste rechts."""
    gruppen: dict[tuple, dict] = {}  # gleichzeitige, gleich laute Ankuenfte teilen die Nummer
    for zeit, pegel, ordnung, name in ankuenfte:
        if name:
            gruppen.setdefault((round(zeit, 1), round(pegel, 1), ordnung > 0), {})[name] = None
    lauteste = sorted(gruppen, key=lambda g: -g[1])
    wahl = [g for g in lauteste if not g[2]][:BENANNTE_QUELLEN]
    wahl += [g for g in lauteste if g[2]][:BENANNTE_REFLEXIONEN]
    zeilen, belegt = [], []
    for nr, (zeit, pegel, reflexion) in enumerate(sorted(wahl), 1):
        # Nummern dicht benachbarter Marken uebereinander; eine Ziffer ist rund 8 Punkt hoch
        x, y = achse.transData.transform((zeit, pegel)) * 72 / achse.figure.dpi + (0, 6)
        while any(abs(x - bx) < 9 and abs(y - by) < 9 for bx, by in belegt):
            y += 1
        belegt.append((x, y))
        versatz = y - achse.transData.transform((zeit, pegel))[1] * 72 / achse.figure.dpi
        achse.annotate(
            str(nr), (zeit, pegel), (0, versatz), textcoords="offset points", ha="center",
            color=_TEXT, fontsize=8, fontweight="bold", zorder=8,
        )  # fmt: skip
        namen = list(gruppen[zeit, pegel, reflexion])
        text = ", ".join(namen[:2]) + (uebersetze(" u. a.") if len(namen) > 2 else "")
        zeilen.append(f"{nr}  {text}\n    {_dezimal(zeit, 1)} ms, {_dezimal(pegel, 1)} dB")
    achse.annotate(
        "\n".join(zeilen), (1, 1), (8, -72), xycoords="axes fraction",
        textcoords="offset points", va="top", color=_TEXT, fontsize=8, linespacing=1.3,
    )  # fmt: skip


def _frequenzkurven(kurven) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    if not 1 <= len(kurven) <= len(FARBEN):
        raise ValueError(f"Ein Diagramm fasst 1 bis {len(FARBEN)} Kurven, nicht {len(kurven)}")
    ergebnis = {}
    for name, kurve in kurven.items():
        f, werte = kurve if isinstance(kurve, tuple) else (exakte_mittenfrequenzen(), kurve)
        f, werte = np.asarray(f, dtype=float), np.asarray(werte, dtype=float)
        if f.ndim != 1 or f.shape != werte.shape:
            raise ValueError(
                f"Kurve '{name}' braucht 28 Terzwerte oder gleich viele Frequenzen und Werte"
            )
        ergebnis[name] = f, np.where(np.isfinite(werte), werte, np.nan)
    if all(np.isnan(w).all() for _, w in ergebnis.values()):
        raise ValueError("Keine Kurve hat einen auswertbaren Wert")
    return ergebnis


def _zeichne_ueber_frequenz(kurven, pfad, titel, unterzeile, achsenname, grenzen):
    bild, achse = _bild(titel, unterzeile)
    achse.set_xscale("log")
    for nr, (name, (f, werte)) in enumerate(kurven.items()):
        # Einzelne Baender als Punkte; feine Kurven unterscheidet zusaetzlich die Strichart
        baender = len(f) <= len(TERZ_MITTENFREQUENZEN)
        achse.plot(
            f, werte, color=FARBEN[nr], label=name, linewidth=2 if baender else 1.5,
            linestyle="-" if baender else _STRICHE[nr], marker=_ZEICHEN[nr] if baender else None,
            markersize=6, markeredgecolor="white", markeredgewidth=0.7,
        )  # fmt: skip
    achse.set_xlim(18, 11500)
    achse.set_ylim(grenzen)
    achse.set_xticks(_FREQUENZEN, [_hertz(f).strip() for f in _FREQUENZEN])
    achse.set_xticks([], minor=True)
    _beschrifte(achse, uebersetze("Frequenz in Hz"), achsenname, zeitachse=False)
    if len(kurven) > 1:
        _legende(achse)
    bild.savefig(pfad, bbox_inches="tight")


def _bild(titel: str, unterzeile: str):
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError(
            'Diagramme brauchen matplotlib: pip install "raumakustik[karte]"'
        ) from fehler
    bild = Figure(figsize=(8, 4.2), dpi=150, facecolor="white")
    FigureCanvasAgg(bild)
    achse = bild.add_subplot()
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    oben = 24 if unterzeile else 8
    achse.annotate(titel, (0, 1), (0, oben), color=_TEXT, fontsize=12, fontweight="bold", **links)
    achse.annotate(unterzeile, (0, 1), (0, 8), color=_NEBENTEXT, fontsize=9, **links)
    return bild, achse


def _beschrifte(achse, x: str, y: str, zeitachse: bool = True):
    achse.set_xlabel(x, color=_NEBENTEXT)
    achse.set_ylabel(y, color=_NEBENTEXT)
    achse.tick_params(colors=_NEBENTEXT, labelsize=8, length=0)
    achse.grid(color="#e6e6e6", linewidth=0.7)
    achse.set_axisbelow(True)
    for eine in (achse.xaxis, achse.yaxis) if zeitachse else (achse.yaxis,):
        eine.set_major_formatter(lambda w, _: zahlentext(f"{w:.6g}"))
    for seite in achse.spines.values():
        seite.set_visible(False)


def _legende(achse):
    achse.legend(
        loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, borderaxespad=0, fontsize=9,
        labelcolor=_TEXT,
    )  # fmt: skip


def _zeit_ms(zeit_s: np.ndarray, beginn_s: float, bis_ms: float | None) -> np.ndarray:
    if not np.isfinite(beginn_s):
        raise ValueError("Am Platz kommt kein Schall an")
    if bis_ms is not None and bis_ms <= 0:
        raise ValueError("bis_ms muss groesser 0 sein")
    return (zeit_s - beginn_s) * 1e3


def _pegelbereich(pegel: np.ndarray, hoechstens_db: float) -> tuple[float, float]:
    """Auf 10 dB gerundet, mit etwas Platz ueber dem hoechsten Wert."""
    oben = np.ceil((pegel.max() + 4) / 10) * 10
    return max(np.floor((pegel.min() - 2) / 10) * 10, oben - hoechstens_db), oben


def _band(band_hz: float) -> int:
    if band_hz not in TERZ_MITTENFREQUENZEN:
        raise ValueError(f"{band_hz} Hz ist keine Nennfrequenz einer Terz von 20 Hz bis 10 kHz")
    return TERZ_MITTENFREQUENZEN.index(band_hz)


def _hertz(f: float) -> str:
    return zahlentext(f"{f / 1000:g}") + " k" if f >= 1000 else zahlentext(f"{f:g}") + " "
