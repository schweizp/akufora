# SPDX-License-Identifier: GPL-3.0-or-later
"""Diagramme je Hoerplatz (Pflichtenheft, "Darstellungsformen").

Frequenzgang, Nachhallzeit je Terz, Impulsantwort, Energie-Zeit-Kurve und Reflektogramm, als PNG,
SVG oder PDF (nach der Dateiendung). Zeiten zaehlen ab der ersten Ankunft am Platz.
Braucht matplotlib, Extra "karte".
"""

import math
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import numpy as np

from akufora.ausschnitt import Leser, Stelle, beschneide, lesbar, speichere
from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.geometrie import Raum
from akufora.impulsantwort import Impulsantwort
from akufora.karte import _LINIE, _NEBENTEXT, _TEXT, _dezimal
from akufora.kennwerte import abklingkurve_db, kennwerte
from akufora.messung import ankunft_s
from akufora.raytracing import EnergieZeitKurve
from akufora.spiegelquellen import Ankunft
from akufora.texte import uebersetze, zahlentext
from akufora.wege import (
    BENANNTE_REFLEXIONEN,
    Weg,
    band,
    beschreibe,
    beschrifte_wege,
    gleiche_ankunft,
    pegelbereich,
    waehle_wege,
)

# Reihenfolge so gewaehlt, dass Nachbarn auch bei Farbenfehlsichtigkeit unterscheidbar sind
FARBEN = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
)  # fmt: skip
#: Mehr Kurven sind in einem Bild nicht auseinanderzuhalten: acht Farben, durchgezogen und
#: gestrichelt
KURVEN_MAX = 2 * len(FARBEN)
GEWAEHLT = "#d1395a"  # wie im 3D-Bild
_ZEICHEN = "osD^vPX*"
_STRICHE = ("-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), (0, (1, 1)), (0, (8, 3)))
_FREQUENZEN = (31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000)
ALLE_TERZEN_BIS = 50.0  # Verhaeltnis der Enden einer Frequenzachse
VORLAUF_MS = 5.0
LEGENDENZEILE_PT = 14
ZEILENPAAR_PT = 23  # Hoehe eines Eintrags neben dem Reflektogramm
_GROESSE_ZOLL: ContextVar[tuple[float, float] | None] = ContextVar("groesse_zoll", default=None)
_UEBLICH_ZOLL = (8.0, 4.2)


@contextmanager
def bildgroesse(breite_zoll: float, hoehe_zoll: float):
    """Diagramme in diesem Block haben diese Groesse; die Schrift bleibt gleich gross.

    Listen neben dem Diagramm enden dann am unteren Rand, statt es zu verkleinern.
    """
    marke = _GROESSE_ZOLL.set((breite_zoll, hoehe_zoll))
    try:
        yield
    finally:
        _GROESSE_ZOLL.reset(marke)


def zeichne_frequenzgang(
    kurven: Mapping[str, object],
    pfad: str | Path,
    titel: str,
    unterzeile: str = "",
    grenzen_db: tuple[float, float] | None = None,
    streuung: Mapping[str, np.ndarray] | None = None,
):
    """Pegel ueber der Frequenz, bis zu `KURVEN_MAX` Kurven (Plaetze, Varianten, ...).

    kurven: je Name 28 Terzpegel in dB oder ein Paar (Frequenzen in Hz, Pegel in dB), etwa von
        `Impulsantwort.pegel_db`.
    grenzen_db: Bereich der Pegelachse; ohne Angabe hoechstens 60 dB, damit tiefe Ausloeschungen
        den Rest nicht stauchen.
    streuung: je Name untere und obere Werte (2, F), als blasses Band hinter der Kurve.
    """
    kurven = _frequenzkurven(kurven)
    werte = _alle_werte(kurven, streuung)
    if grenzen_db is None:
        unten, oben = pegelbereich(werte[np.isfinite(werte)], 60)
        grenzen_db = min(unten, oben - 30), oben
    _zeichne_ueber_frequenz(
        kurven, pfad, titel, unterzeile, uebersetze("Pegel in dB re 20 µPa"), grenzen_db,
        _dezibel, streuung,
    )  # fmt: skip


def zeichne_nachhallzeit(
    kurven: Mapping[str, object],
    pfad: str | Path,
    titel: str,
    unterzeile: str = "",
    streuung: Mapping[str, np.ndarray] | None = None,
):
    """Nachhallzeit in s ueber der Frequenz, Kurven wie bei `zeichne_frequenzgang`.

    Baender ohne auswertbare Nachhallzeit (nan) bleiben leer.
    """
    kurven = _frequenzkurven(kurven)
    werte = _alle_werte(kurven, streuung)
    oben = werte[np.isfinite(werte)].max() * 1.1
    _zeichne_ueber_frequenz(
        kurven, pfad, titel, unterzeile, uebersetze("Nachhallzeit in s"), (0, oben),
        lambda t: f"{_dezimal(t, 2)} s", streuung,
    )  # fmt: skip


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
    beschneide(achse)
    lesbar(achse, lies_kurven({"": (zeit[wahl], h[wahl])}, _ms, _pascal, spitzen=True))
    _beschrifte(
        achse, uebersetze("Zeit nach der ersten Ankunft in ms"), uebersetze("Schalldruck in Pa")
    )
    speichere(bild, pfad)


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
    energie = energie.sum(axis=1) if band_hz is None else energie[:, band(band_hz)]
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
    beschneide(achse)
    mitten = (raender[:-1] + raender[1:]) / 2
    kurven = {
        uebersetze("Energie je Zeitschritt"): (mitten, pegel),
        uebersetze("Abklingkurve"): (raender, abklingen),
    }
    lesbar(achse, lies_kurven(kurven, _ms, _dezibel))
    _beschrifte(
        achse,
        uebersetze("Zeit nach der ersten Ankunft in ms"),
        uebersetze("Pegel in dB, Höchstwert = 0"),
    )
    _legende(achse)
    speichere(bild, pfad)


def zeichne_reflektogramm(
    ankuenfte: Mapping[str, Sequence[Ankunft]],
    pfad: str | Path,
    titel: str,
    raum: Raum | None = None,
    band_hz: float | None = None,
    bis_ms: float | None = None,
    bereich_db: float = 50.0,
    anzahl: int = BENANNTE_REFLEXIONEN,
    ab_ms: float = 0.0,
    gewaehlt: Collection[tuple] = (),
    relativ: bool = False,
    leiser_db: float | None = None,
) -> list[tuple[Weg, float, float]]:
    """Direktschall und Reflexionen eines Platzes als einzelne Linien ueber der Zeit.

    ankuenfte: je Quelle das Ergebnis von `reflektogramm`. raum: fuer die Namen der Flaechen an den
        staerksten Reflexionen.
    gewaehlt: `Weg.schluessel` der Wege, die hervorgehoben sind.
    Uebrige Angaben wie bei `wege.waehle_wege`.

    Ergebnis: je Weg im gezeigten Ausschnitt auch, wo seine Marke im Bild liegt, von links und von
    oben, 0 bis 1.
    """
    auswahl = waehle_wege(
        ankuenfte, raum, band_hz, bis_ms, bereich_db, anzahl, ab_ms, relativ, leiser_db
    )
    beginn, bis_ms, (unten, oben) = auswahl.beginn_s, auswahl.bis_ms, auswahl.grenzen_db

    unterzeile = uebersetze("Erste Ankunft nach {beginn} ms", beginn=_dezimal(beginn * 1e3, 1))
    if not auswahl.mit_direktschall:
        unterzeile += uebersetze("; kein Direktschall")
    if fehlen := auswahl.fehlen:
        unterzeile += uebersetze("; {anzahl} Ankünfte außerhalb des Bildes", anzahl=fehlen)
    if bezug := auswahl.bezug:
        unterzeile += uebersetze(
            "; 0 dB = {weg}, {pegel} {einheit}", weg=bezug.name,
            pegel=_dezimal(bezug.pegel_db, 1), einheit=bezug.einheit,
        )  # fmt: skip
        achse_text = uebersetze("Pegel relativ zum Direktschall in dB")
        if not auswahl.mit_direktschall:
            achse_text = uebersetze("Pegel relativ zur ersten Ankunft in dB")
    hier = [w for w in auswahl.wege if w.schluessel in gewaehlt]
    if hier:  # an derselben Stelle, damit das Diagramm beim Anklicken nicht springt
        text = beschreibe(auswahl.wege, gewaehlt).replace("\n", ": ")
        bild, achse = _bild(titel, text, GEWAEHLT)
    else:
        bild, achse = _bild(titel, unterzeile)
    for ordnung in range(4):
        gruppe = [w for w in auswahl.wege if min(w.ordnung, 3) == ordnung]
        if not gruppe:
            continue
        zeit, pegel = np.array([(w.zeit_ms, w.pegel_db) for w in gruppe]).T
        farbe = _TEXT if ordnung == 0 else FARBEN[ordnung - 1]
        text = ("Direktschall", "1. Ordnung", "2. Ordnung", "ab 3. Ordnung")[ordnung]
        ebene = 6 - ordnung
        achse.vlines(zeit, unten, pegel, color=farbe, linewidth=1.5, zorder=ebene)
        achse.plot(
            zeit, pegel, _ZEICHEN[ordnung], color=farbe, markeredgecolor="white", markersize=8,
            label=uebersetze(text), zorder=ebene + 0.5,
        )  # fmt: skip
    if hier:
        zeit, pegel = np.array([(w.zeit_ms, w.pegel_db) for w in hier]).T
        achse.vlines(zeit, unten, pegel, color=GEWAEHLT, linewidth=3, zorder=7)
        achse.plot(
            zeit, pegel, "o", color="none", markeredgecolor=GEWAEHLT, markeredgewidth=2.5,
            markersize=15, zorder=7.5,
        )  # fmt: skip
    achse.set_xlim(-0.03 * bis_ms, bis_ms)
    achse.set_ylim(unten, oben)
    beschneide(achse)
    lesbar(achse, _lies_wege(auswahl.wege))
    if bezug:
        achse.axhline(0, color=_NEBENTEXT, linewidth=1, zorder=2)
        was = achse_text
        if band_hz is not None:
            was += uebersetze(", Terz {band}Hz", band=_hertz(band_hz))
    elif band_hz is None:
        was = uebersetze("Pegel in dB(A)")
    else:
        was = uebersetze("Pegel in dB, Terz {band}Hz", band=_hertz(band_hz))
    _beschrifte(achse, uebersetze("Zeit nach der ersten Ankunft in ms"), was)
    _legende(achse)
    _benenne(achse, auswahl.wege)
    rahmen = speichere(bild, pfad)
    (links, rechts), (tief, hoch) = achse.get_xlim(), achse.get_ylim()
    wege = [w for w in auswahl.wege if links <= w.zeit_ms <= rechts and tief <= w.pegel_db <= hoch]
    if not wege:
        return []
    marken = achse.transData.transform([(w.zeit_ms, w.pegel_db) for w in wege]) / bild.dpi
    x, y = ((marken - rahmen.min) / rahmen.size).T
    return list(zip(wege, x.tolist(), (1 - y).tolist(), strict=True))


def _benenne(achse, wege: Sequence[Weg]):
    """Nummern am Direktschall und an den staerksten Reflexionen, dazu eine Liste rechts."""
    belegt = []
    marken = {(round(w.zeit_ms, 1), round(w.pegel_db, 1)): w.nummer for w in wege if w.nummer}
    for (zeit, pegel), nr in sorted(marken.items(), key=lambda m: m[1]):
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
    zeilen = [f"{nr}  {text}".replace("\n", "\n    ") for nr, text in beschrifte_wege(wege).items()]
    if _GROESSE_ZOLL.get():
        platz_pt = achse.bbox.ymax * 72 / achse.figure.dpi - 72
        if (passen := int(platz_pt // ZEILENPAAR_PT)) < len(zeilen):
            zeilen = [*zeilen[: max(passen, 1)], "…"]
    achse.annotate(
        "\n".join(zeilen), (1, 1), (8, -72), xycoords="axes fraction",
        textcoords="offset points", va="top", color=_TEXT, fontsize=8, linespacing=1.3,
    )  # fmt: skip


def _frequenzkurven(kurven) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    if not 1 <= len(kurven) <= KURVEN_MAX:
        raise ValueError(f"Ein Diagramm fasst 1 bis {KURVEN_MAX} Kurven, nicht {len(kurven)}")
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


def _alle_werte(kurven, streuung) -> np.ndarray:
    baender = [np.ravel(b) for b in (streuung or {}).values()]
    return np.concatenate([*(w for _, w in kurven.values()), *baender])


def lies_kurven(
    kurven: Mapping[str, tuple[np.ndarray, np.ndarray]],
    x_text: Callable[[float], str],
    y_text: Callable[[float], str],
    spitzen: bool = False,
) -> Leser:
    """Werte aller Kurven dort, wo die naechstgelegene einen Punkt hat.

    spitzen: vom Groesseren aus dem, was im Bild auf einen Fleck faellt, statt vom Naechsten.
    """

    def naechster(x, y, wo_x, je_x):
        if spitzen and len(dicht := np.flatnonzero(np.abs(x - wo_x) <= 1.5 * je_x)):
            return int(dicht[np.argmax(np.abs(y[dicht]))])
        return int(np.argmin(np.abs(x - wo_x)))

    def lies(wo_x, wo_y, je_x, je_y):
        nah = None
        for name, (x, y) in kurven.items():
            i = naechster(x, y, wo_x, je_x)
            if np.isfinite(y[i]):
                weite = math.hypot((x[i] - wo_x) / je_x, (y[i] - wo_y) / je_y)
                nah = min(nah or (np.inf,), (weite, name, float(x[i]), float(y[i])))
        if nah is None:
            return None
        _, gemeint, hier, hoehe = nah
        zeilen = [x_text(hier)]
        for name, (x, y) in kurven.items():
            wert = y[naechster(x, y, hier, 0)]
            text = y_text(wert) if np.isfinite(wert) else uebersetze("ohne Wert")
            marke = "▸ " if name == gemeint and len(kurven) > 1 else ""
            zeilen.append(f"{marke}{name}: {text}" if name else text)
        return Stelle("\n".join(zeilen), (hier, hoehe))

    return lies


def _lies_wege(wege: Sequence[Weg]) -> Leser:
    """Schallweg, dessen Marke oder Linie unter dem Zeiger liegt."""

    def lies(x, y, je_x, je_y):
        marken = [(math.hypot((w.zeit_ms - x) / je_x, (w.pegel_db - y) / je_y), w) for w in wege]
        linien = [(abs(w.zeit_ms - x) / je_x, w) for w in wege if w.pegel_db >= y]
        for orte, fang in ((marken, 12), (linien, 5)):
            weite, weg = min(orte, key=lambda m: m[0], default=(np.inf, None))
            if weite <= fang:
                gleiche = {w.schluessel for w in gleiche_ankunft(wege, weg)}
                return Stelle(beschreibe(wege, gleiche), (weg.zeit_ms, weg.pegel_db))
        return None

    return lies


def _ms(zeit: float) -> str:
    return f"{_dezimal(zeit, 1)} ms"


def _dezibel(pegel: float) -> str:
    return f"{_dezimal(pegel, 1)} dB"


def _pascal(druck: float) -> str:
    return zahlentext(f"{druck:.3g}") + " Pa"


def _frequenztext(f: float) -> str:
    """Nennfrequenz der Terz, wenn f ihre genaue Mitte ist."""
    nenn = TERZ_MITTENFREQUENZEN[int(np.argmin(np.abs(exakte_mittenfrequenzen() / f - 1)))]
    passt = np.isclose(exakte_mittenfrequenzen(), f, rtol=1e-6).any()
    return (_hertz(nenn) if passt else _hertz(float(f"{f:.3g}"))) + "Hz"


def _zeichne_ueber_frequenz(
    kurven, pfad, titel, unterzeile, achsenname, grenzen, werttext, streuung=None
):
    bild, achse = _bild(titel, unterzeile)
    achse.set_xscale("log")
    for nr, (name, (f, werte)) in enumerate(kurven.items()):
        # Einzelne Baender als Punkte; feine Kurven unterscheidet zusaetzlich die Strichart
        baender = len(f) <= len(TERZ_MITTENFREQUENZEN)
        # Ab der neunten Kurve dieselben Farben, aber gestrichelt und mit hohlen Zeichen
        runde, nr = divmod(nr, len(FARBEN))
        strich = ("-", "--")[runde] if baender else _STRICHE[(nr + 3 * runde) % len(_STRICHE)]
        rand = dict(markerfacecolor="white", markeredgecolor=FARBEN[nr], markeredgewidth=1.4)
        if not runde:
            rand = dict(markeredgecolor="white", markeredgewidth=0.7)
        if streuung and name in streuung:
            achse.fill_between(f, *streuung[name], color=FARBEN[nr], alpha=0.14, linewidth=0)
        achse.plot(
            f, werte, color=FARBEN[nr], label=name, linewidth=2 if baender else 1.5,
            linestyle=strich, marker=_ZEICHEN[nr] if baender else None, markersize=6 - runde,
            **rand,
        )  # fmt: skip
    achse.set_xlim(18, 11500)
    achse.set_ylim(grenzen)
    beschneide(achse)
    lesbar(achse, lies_kurven(kurven, _frequenztext, werttext))
    von, bis = achse.get_xlim()
    # Nah herangeholt ist Platz fuer alle Terzen; Striche daneben erweiterten die Achse wieder
    stellen = TERZ_MITTENFREQUENZEN if bis / von < ALLE_TERZEN_BIS else _FREQUENZEN
    stellen = [f for f in stellen if von <= f <= bis]
    achse.set_xticks(stellen, [_hertz(f).strip() for f in stellen])
    achse.set_xticks([], minor=True)
    _beschrifte(achse, uebersetze("Frequenz in Hz"), achsenname, zeitachse=False)
    if len(kurven) > 1:
        _legende(achse)
    speichere(bild, pfad)


def _bild(titel: str, unterzeile: str, farbe: str = _NEBENTEXT):
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError('Diagramme brauchen matplotlib: pip install "akufora[karte]"') from fehler
    bild = Figure(figsize=_GROESSE_ZOLL.get() or _UEBLICH_ZOLL, dpi=150, facecolor="white")
    FigureCanvasAgg(bild)
    achse = bild.add_subplot()
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    oben = 24 if unterzeile else 8
    achse.annotate(titel, (0, 1), (0, oben), color=_TEXT, fontsize=12, fontweight="bold", **links)
    achse.annotate(unterzeile, (0, 1), (0, 8), color=farbe, fontsize=9, **links)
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
    zeilen = max(int(achse.bbox.height / achse.figure.dpi * 72 / LEGENDENZEILE_PT), 1)
    achse.legend(
        ncols=-(-len(achse.get_legend_handles_labels()[1]) // zeilen), columnspacing=1.2,
        loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, borderaxespad=0, fontsize=9,
        labelcolor=_TEXT,
    )  # fmt: skip


def _zeit_ms(zeit_s: np.ndarray, beginn_s: float, bis_ms: float | None) -> np.ndarray:
    if not np.isfinite(beginn_s):
        raise ValueError("Am Platz kommt kein Schall an")
    if bis_ms is not None and bis_ms <= 0:
        raise ValueError("bis_ms muss größer 0 sein")
    return (zeit_s - beginn_s) * 1e3


def _hertz(f: float) -> str:
    return zahlentext(f"{f / 1000:g}") + " k" if f >= 1000 else zahlentext(f"{f:g}") + " "
