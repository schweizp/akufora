# SPDX-License-Identifier: GPL-3.0-or-later
"""Karte eines Kennwerts auf Publikumsflaeche oder Schnittebene (Pflichtenheft, "Mappings").

Braucht matplotlib (freie, PSF-aehnliche Lizenz), Extra "karte".
"""

from collections.abc import Callable, Mapping, Sequence
from copy import copy
from functools import partial
from itertools import count, pairwise
from pathlib import Path

import numpy as np

from akufora.ausschnitt import Leser, Stelle, beschneide, lesbar, speichere
from akufora.direktschall import Quelle
from akufora.farbskala import (
    STANDARD,
    Farbskala,
    Toleranzband,
    differenzskala,
    farbzuordnung,
)
from akufora.geometrie import Raum
from akufora.marken import Marke, legendenspalten, nummern, zeichne_marken
from akufora.marken import zeichne_legende as zeichne_namen
from akufora.publikum import Publikumsflaeche, flaechenstatistik, gewichte_m2, haeufigkeit
from akufora.schnitt import Schnittraster
from akufora.symbol import Symbol, gemeinsame_namen
from akufora.texte import uebersetze, zahlentext

ACHSE_PT, BAND_PT = 44, 20  # Platz unter der Karte fuer x-Achse und Toleranzband
MAX_STUFEN = 20  # Vorgabe, einstellbar bis `darstellung.MAX_FESTE_STUFEN`
MAX_ISOLINIEN = 8  # an Stufengrenzen, mehr verdeckten die Karte
FEINSTE_STUFE = 1 / 17  # der ueblichen Breite
BESCHRIFTUNG_INCH = 0.17  # Abstand der Zahlen am Farbbalken
_ZIFFERN = (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8)  # der automatischen Stufen, mal Zehnerpotenz
FANG_PX = 10  # so nah an einem Lautsprecher steht beim Ablesen sein Name
ABSEITS_M = 0.5  # Quellen weiter weg von einer Schnittebene sind als Kreis gezeichnet
_TEXT, _NEBENTEXT, _LINIE, _OHNE_WERT = "#191919", "#666666", "#b0b0b0", "#d9d9d9"
_SCHRAFFUR = "#000000"
SCHRAFFUR = 0.014  # Abstand der Linien im Verhaeltnis zur Bildbreite
_BALKEN = "#8c8c8c"
LEGENDE_INCH = 0.18  # Breite des Farbbalkens


def _dezimal(wert: float, stellen: int) -> str:
    return zahlentext(f"{wert:.{stellen}f}")


def _grenzen(
    werte: np.ndarray, stufe: float, hoechster: float | None = None, stufenzahl: int = MAX_STUFEN
):
    """Stufengrenzen von oben her, hoechstens stufenzahl Stufen.

    Einzelne Ausloeschungen sollen die Skala nicht dehnen: Unter den leisesten 2 % folgt nur noch
    eine Stufe.
    """
    hoechster = werte.max() if hoechster is None else hoechster
    oben = np.floor(hoechster / stufe + 1e-9) + 1
    unten = np.floor(werte.min() / stufe + 1e-9)
    unten = max(unten, np.floor(np.percentile(werte, 2) / stufe + 1e-9) - 1, oben - stufenzahl)
    return np.arange(unten, oben + 1) * stufe


def passende_stufe(
    werte: np.ndarray, stufe: float, hoechster: float | None = None, stufenzahl: int = MAX_STUFEN
) -> float:
    """Kleinste runde Stufe, mit der die Werte in hoechstens stufenzahl Stufen passen.

    Die leisesten und die lautesten 2 % zaehlen nicht, damit einzelne Ausreisser die Skala nicht
    dehnen, etwa Ausloeschungen oder Plaetze dicht am Lautsprecher.
    stufe: uebliche Breite, daran haengt die feinste: 0,2 dB beim Pegel, 0,003 beim STI. Noch
    feiner zeigte die Karte nur die Streuung der Rechnung.
    werte: ohne nan und inf, mindestens einer.
    """
    tiefster, oberster = np.percentile(werte, (2, 98))
    hoechster = oberster if hoechster is None else min(oberster, hoechster)
    for breite in _runde_breiten(stufe * FEINSTE_STUFE):
        unten, oben = (np.floor(w / breite + 1e-9) for w in (tiefster, hoechster))
        if oben + 1 - unten <= stufenzahl:
            return breite


def _runde_breiten(ab: float):
    """Runde Stufenbreiten aufsteigend, ohne Ende."""
    for zehner in count(int(np.floor(np.log10(ab)))):
        yield from (b for z in _ZIFFERN if (b := float(f"{z}e{zehner}")) >= ab)


def automatische_grenzen(
    werte: np.ndarray, stufe: float, hoechster: float | None = None, stufenzahl: int = MAX_STUFEN,
    band: Sequence[float] = (),
) -> np.ndarray:  # fmt: skip
    """Stufengrenzen in der Breite von `passende_stufe`.

    Fuer die uebrigen 2 % an jedem Ende kommt je eine Stufe dazu, wenn noch eine frei ist; was dann
    ausserhalb liegt, zeigt die Legende mit offenem Ende.
    band: Werte, die Stufengrenzen sein muessen, soweit sie in der Skala liegen.
    """
    hoechster = werte.max() if hoechster is None else hoechster
    breite = passende_stufe(werte, stufe, hoechster, stufenzahl)
    tiefster, oberster = np.percentile(werte, (2, 98))
    band = [g for g in band if tiefster < g < min(oberster, hoechster)]
    if band:
        # Lieber etwas breitere Stufen, die am Band aufgehen, als ungleiche
        for weiter in _runde_breiten(breite):
            if weiter > 2 * breite:
                break
            if np.allclose(
                np.divide(band, weiter), np.round(np.divide(band, weiter)), rtol=0, atol=1e-6
            ):
                breite = weiter
                break

    def nummer(wert):
        return int(np.floor(wert / breite + 1e-9))

    unten, oben = nummer(tiefster), nummer(min(oberster, hoechster)) + 1
    if oben - unten < stufenzahl and nummer(hoechster) >= oben:
        oben += 1
    if oben - unten < stufenzahl and nummer(werte.min()) < unten:
        unten -= 1
    grenzen = list(np.arange(unten, oben + 1) * breite)
    innen = grenzen[1:-1]
    for g in band:  # ersetzt die naechste Grenze
        if innen:
            naechste = min(innen, key=lambda x: abs(x - g))
            innen.remove(naechste)
            grenzen.remove(naechste)
        if g not in grenzen:
            grenzen.append(g)
    return np.array(sorted(grenzen))


def jede_wievielte(anzahl: int, hoechstens: int) -> int:
    """Abstand, in dem hoechstens so viele von anzahl Stufen eine Beschriftung bekommen."""
    return next((k for k in (1, 2, 5) if anzahl <= k * hoechstens), -(-anzahl // hoechstens))


def runde_grenzen(grenzen: np.ndarray, hoechstens: int) -> np.ndarray:
    """Hoechstens so viele der Stufengrenzen, in gleichem Abstand und moeglichst runde."""
    grenzen = np.asarray(grenzen, dtype=float)
    k = jede_wievielte(len(grenzen), hoechstens)
    nummern = np.arange(len(grenzen))
    if k > 1 and np.allclose(np.diff(grenzen), grenzen[1] - grenzen[0]):
        nummern = np.round(grenzen / (grenzen[1] - grenzen[0])).astype(int)
    return grenzen[nummern % k == 0]


class Einfaerbung:
    """Farben und Legende zu Werten in dB o. ae., gemeinsam fuer Karten und 3D-Ansicht.

    Parameter wie bei `zeichne_karte`. oben_prozent: Anteil der Werte, die ohne eigene grenzen
    unter dem oberen Ende der Skala liegen sollen. gewichte (P,): Quadratmeter je Platz, zaehlen
    nur fuer ein Toleranzband um Mittel oder Median.
    """

    def __init__(
        self, werte, einheit="dB", stufe=3.0, grenzen=None, farbskala=STANDARD, stufenlos=False,
        toleranzband=None, oben_prozent=100, automatisch=False,
        stufenzahl=MAX_STUFEN, gewichte=None,
    ):  # fmt: skip
        if toleranzband is not None:
            toleranzband = toleranzband.fuer(werte, gewichte, 1 if einheit == "dB" else 2)
        self.einheit, self.toleranzband = einheit, toleranzband
        if grenzen is None:
            if stufe <= 0:
                raise ValueError("Stufe muss größer 0 sein")
            endlich = werte[np.isfinite(werte)]
            hoechster = np.percentile(endlich, oben_prozent)
            if automatisch:
                band = () if toleranzband is None else toleranzband.grenzen
                grenzen = automatische_grenzen(endlich, stufe, hoechster, stufenzahl, band)
            else:
                grenzen = _grenzen(endlich, stufe, hoechster, stufenzahl)
        else:
            grenzen = np.asarray(grenzen, dtype=float)
            if len(grenzen) < 2 or np.any(np.diff(grenzen) <= 0):
                raise ValueError("Grenzen brauchen mindestens zwei aufsteigende Werte")
        e = f" {einheit}" if einheit else ""
        self.einfarbig = []  # (Auswahl, Farbe, Text der Legende)
        if toleranzband is not None:
            unten, oben = toleranzband.grenzen
            von, bis = (_dezimal(g, _stellen(np.array([g]))) for g in (unten, oben))
            # Rundungsfehler an den Grenzen (90 + 0,1 + ...) sollen nicht zaehlen
            klein, gross = werte < unten - 1e-9, werte > oben + 1e-9
            self.im_band = ~klein & ~gross & ~np.isnan(werte)
            self.einfarbig = [
                (
                    self.im_band,
                    toleranzband.farbe,
                    uebersetze("{unten} bis {oben}", unten=von, oben=bis) + e,
                ),
                (klein, toleranzband.farbe_unter, uebersetze("unter {grenze}", grenze=von) + e),
                (gross, toleranzband.farbe_ueber, uebersetze("über {grenze}", grenze=bis) + e),
            ]
            self.einfarbig = [x for x in self.einfarbig if x[1] is not None]
        # Werte mit eigener Farbe brauchen keinen Pfeil am Farbbalken
        skaliert = werte.copy()
        for auswahl, _, _ in self.einfarbig:
            skaliert[auswahl] = np.nan
        self.tabelle, self.norm, self.grenzen, self.pfeile = farbzuordnung(
            farbskala, grenzen, skaliert, stufenlos, _OHNE_WERT
        )
        self.werte = werte

    def teil(self, auswahl: slice) -> "Einfaerbung":
        """Dieselbe Skala fuer einen Teil der Werte."""
        neu = copy(self)
        neu.werte = self.werte[auswahl]
        neu.einfarbig = [(wahl[auswahl], farbe, text) for wahl, farbe, text in self.einfarbig]
        if self.toleranzband is not None:
            neu.im_band = self.im_band[auswahl]
        return neu

    def farben(self) -> np.ndarray:
        """RGB (P, 3) von 0 bis 1 je Wert."""
        werte = np.where(np.isneginf(self.werte), -1e300, self.werte)
        farben = self.tabelle(self.norm(np.ma.masked_invalid(werte)))[:, :3]
        from matplotlib.colors import to_rgb

        for auswahl, farbe, _ in self.einfarbig:
            farben[auswahl] = to_rgb(farbe)
        return farben

    def zeichne_legende(self, achse, breite: float, band_y: float, spalten: int = 3):
        """Farbbalken rechts neben der Achse, Toleranzband darunter; Masse relativ zur Achse."""
        from matplotlib.cm import ScalarMappable
        from matplotlib.patches import Patch

        grenzen = self.grenzen
        kasten = achse.inset_axes([1.03, 0, breite, 1])
        platz = achse.get_position().height * achse.figure.get_figheight() / BESCHRIFTUNG_INCH
        zahlen = runde_grenzen(grenzen, max(2, int(platz)))
        legende = achse.figure.colorbar(
            ScalarMappable(self.norm, self.tabelle), cax=kasten, ticks=zahlen, extend=self.pfeile
        )
        legende.outline.set_visible(False)
        legende.minorticks_off()
        legende.ax.set_title(self.einheit, color=_NEBENTEXT, fontsize=9, loc="left")
        legende.ax.set_yticklabels([_dezimal(g, _stellen(zahlen)) for g in zahlen])
        legende.ax.tick_params(colors=_NEBENTEXT, labelsize=8, length=0)
        if self.einfarbig:
            # Auf dem Farbbalken und mit genauen Grenzen unter der Karte
            band = self.toleranzband
            unten, oben = band.grenzen
            for (von, bis), farbe in (
                ((unten, oben), band.farbe),
                ((-np.inf, unten), band.farbe_unter),
                ((oben, np.inf), band.farbe_ueber),
            ):
                von, bis = max(von, grenzen[0]), min(bis, grenzen[-1])
                if farbe is not None and von < bis:
                    legende.ax.axhspan(von, bis, color=farbe, linewidth=0, zorder=5)
            achse.legend(
                handles=[Patch(color=farbe, label=text) for _, farbe, text in self.einfarbig],
                loc="upper left", bbox_to_anchor=(0, band_y), ncols=spalten, frameon=False,
                borderaxespad=0, fontsize=9, labelcolor=_NEBENTEXT, handlelength=1.2,
            )  # fmt: skip
        return legende.ax


def _zeichne_histogramm(
    achse, werte, grenzen: np.ndarray, streuung: str, legende_inch: float, gewichte=None
):
    """Anteil der Plaetze je Farbstufe als Balken neben dem Farbbalken (Achse der Legende)."""
    from matplotlib.patches import Rectangle

    links, laenge = 1 + 0.55 / legende_inch, 0.8 / legende_inch  # Einheit: Breite der Legende
    anteile = haeufigkeit(werte, grenzen, gewichte)
    hoehen = [(von, bis, achse.get_yaxis_transform()) for von, bis in pairwise(grenzen)]
    # Werte ausserhalb der Skala stehen neben den Pfeilen des Farbbalkens
    hoehen = [(-0.05, 0.0, achse.transAxes), *hoehen, (1.0, 1.05, achse.transAxes)]
    stufe_inch = achse.bbox.height / achse.figure.dpi / (len(grenzen) - 1)
    for anteil, (von, bis, lage) in zip(anteile, hoehen, strict=True):
        if anteil == 0:
            continue
        balken = anteil / anteile.max() * laenge
        achse.add_patch(
            Rectangle(
                (links, von), balken, bis - von, transform=lage, clip_on=False,
                facecolor=_BALKEN, edgecolor="white", linewidth=min(1.5, 9 * stufe_inch),
            )
        )  # fmt: skip
        if stufe_inch < 0.14 and anteil < anteile.max():
            continue  # sonst stuenden die Zahlen uebereinander
        prozent = _dezimal(100 * anteil, 0) if anteil >= 0.005 else "<1"
        achse.annotate(
            f"{prozent} %", (links + balken, (von + bis) / 2), (3, 0), xycoords=lage,
            textcoords="offset points", va="center", fontsize=8, color=_NEBENTEXT,
        )  # fmt: skip
    for text, y, abstand, seite in (
        (uebersetze("Anteil der Fläche"), 1.05 if anteile[-1] else 1, 6, "bottom"),
        (uebersetze("Standardabweichung\n{wert}", wert=streuung), -0.05, -6, "top"),
    ):
        achse.annotate(
            text, (links, y), (0, abstand), xycoords="axes fraction", va=seite,
            textcoords="offset points", fontsize=9, color=_NEBENTEXT,
        )  # fmt: skip


def _ausschnitt(karten) -> tuple[np.ndarray, np.ndarray]:
    """Mitte und Spanne in m mit Rand fuer Folgen (Flaeche, Quellen, Raum), auf einer Skala."""
    orte = []
    for flaeche, quellen, raum in karten:
        teil = [flaeche.zellen_m.reshape(-1, 3)]
        teil += [np.array([q.position_m for q in quellen.values()], float)] if quellen else []
        teil += [f.ecken_m for f in raum.flaechen] if raum else []
        orte.append(flaeche.lage_m(np.concatenate(teil)))
    orte = np.concatenate(orte)
    mitte, spanne = (orte.min(axis=0) + orte.max(axis=0)) / 2, np.ptp(orte, axis=0)
    return mitte, np.maximum(spanne * 1.08, spanne.max() * 0.25)


def _pruefe_werte(flaeche, werte) -> np.ndarray:
    werte = np.asarray(werte, dtype=float)
    if werte.shape != (len(flaeche.punkte_m),):
        raise ValueError(
            f"Karte braucht genau einen Wert je Platz ({len(flaeche.punkte_m)}), "
            f"nicht die Form {werte.shape}"
        )
    return werte


def _zieltext(ziel: Sequence[float]) -> str:
    unten, oben = (_dezimal(z, _stellen(np.array([z]))) if np.isfinite(z) else "" for z in ziel)
    if unten and oben:
        return uebersetze("{unten} bis {oben}", unten=unten, oben=oben)
    if unten:
        return uebersetze("ab {unten}", unten=unten)
    return uebersetze("bis {oben}", oben=oben)


def schraffurlinien(ecken: np.ndarray, auswahl: np.ndarray, abstand_m: float) -> np.ndarray:
    """Schraege Linien durch die gewaehlten Zellen, als Strecken (K, 2, D).

    ecken (P, 4, D): Zellen eines Rasters oder mehrerer. abstand_m: laengs der Zellkante. Er wird
    so gerundet, dass die Linien ueber die Zellgrenzen hinweg durchlaufen.
    """
    # Jede Zelle mit ihren eigenen Kanten: Die Karte kann mehrere Flaechen haben
    ab = ecken[:, 0] - ecken[0, 0]
    a, b = ecken[:, 1] - ecken[:, 0], ecken[:, 3] - ecken[:, 0]
    spalte, zeile = (
        np.floor(np.sum(ab * k, axis=1) / np.sum(k * k, axis=1) + 0.5 + 1e-6) for k in (a, b)
    )
    je_linie = abstand_m / np.linalg.norm(a, axis=1)
    weit = np.maximum(1, np.round(je_linie))  # so viele Zellen je Linie
    eng = np.maximum(1, np.round(1 / je_linie)).astype(int)  # so viele Linien je Zelle
    auswahl = auswahl & ((spalte - zeile) % weit == 0)
    strecken = [np.empty((0, 2, ecken.shape[2]))]
    for anzahl in np.unique(eng[auswahl]):
        zellen = np.flatnonzero(auswahl & (eng == anzahl))
        for versatz in np.arange(1 - anzahl, anzahl) / anzahl:
            u, v = max(versatz, 0.0), max(-versatz, 0.0)
            von = ecken[zellen, 0] + u * a[zellen] + v * b[zellen]
            bis = von + (1 - abs(versatz)) * (a[zellen] + b[zellen])
            strecken.append(np.stack([von, bis], axis=1))
    return np.concatenate(strecken)


def _male_werte(
    achse, flaeche, werte, farben: Einfaerbung, isolinien, ziel, ebene, linienabstand_m
):  # fmt: skip
    """Zellen, Schraffuren, Isolinien und Umriss einer Flaeche.

    ebene: bildet die zorder 2 bis 3 innerhalb der Flaeche auf die im ganzen Bild ab.
    """
    from matplotlib.collections import LineCollection, PolyCollection
    from matplotlib.patches import Polygon as Umriss

    grenzen, einfarbig = farben.grenzen, farben.einfarbig
    lage = flaeche.lage_m
    zellecken = lage(flaeche.zellen_m)
    zellen = PolyCollection(
        zellecken,
        array=np.ma.masked_invalid(np.where(np.isneginf(werte), -1e300, werte)),
        cmap=farben.tabelle, norm=farben.norm, edgecolors="face", linewidths=0.3,
        zorder=ebene(2),
    )  # fmt: skip
    achse.add_collection(zellen)
    flaechig = [
        PolyCollection(
            zellecken[auswahl],
            facecolors=farbe, edgecolors="face", linewidths=0.3, zorder=ebene(2.2),
        )
        for auswahl, farbe, _ in einfarbig
    ]  # fmt: skip
    schraffuren = [
        PolyCollection(
            zellecken[np.isnan(werte)],
            facecolors="none", edgecolors=_NEBENTEXT, linewidths=0, hatch="xxx",
            zorder=ebene(2.5),
        )
    ]  # fmt: skip
    if ziel is not None:
        verfehlt = (werte < ziel[0]) | (werte > ziel[1])
        strecken = schraffurlinien(zellecken, verfehlt, linienabstand_m)
        # Dunkel mit hellem Saum, damit sie auf jeder Farbe zu sehen sind
        schraffuren += [
            LineCollection(
                strecken, colors=farbe, linewidths=breite, capstyle="butt", zorder=ebene(hoehe)
            )
            for farbe, breite, hoehe in (("white", 1.9, 2.5), (_SCHRAFFUR, 0.9, 2.55))
        ]
    for sammlung in (*flaechig, *schraffuren):
        achse.add_collection(sammlung)
    if isolinien is not False:
        _zeichne_isolinien(
            achse,
            flaeche,
            werte,
            runde_grenzen(grenzen, MAX_ISOLINIEN) if isolinien is True else isolinien,
            ebene(2.8),
        )
    if isinstance(flaeche, Schnittraster):
        schnitt = lage(flaeche.kanten_m)
        achse.add_collection(
            LineCollection(schnitt, colors=_NEBENTEXT, linewidths=1.4, zorder=ebene(3))
        )
    else:
        umriss = Umriss(
            lage(flaeche.ecken_m), fill=False, edgecolor=_NEBENTEXT, linewidth=1, zorder=ebene(3)
        )
        achse.add_patch(umriss)
        for sammlung in (zellen, *flaechig, *schraffuren):
            sammlung.set_clip_path(umriss)


def _male_karte(
    achse, teile, farben: Einfaerbung, mitte, spanne, stellen, quellen, raum, isolinien,
    ziel, symbole,
) -> tuple[str, Callable[..., list[Marke]]]:  # fmt: skip
    """Karte ohne Titel und Legende.

    teile: Flaechen und ihre Werte; hoeher gelegene verdecken tiefere. farben: fuer alle Werte.
    Rueckgabe: Statistik als Unterzeile und eine Funktion, die die Lautsprecher nummeriert
    (`zeichne_marken`). Sie gehoert ans Ende, wenn die Lage der Achse im Bild feststeht.
    """
    from matplotlib.collections import LineCollection
    from matplotlib.ticker import MaxNLocator, MultipleLocator

    if ziel is not None and not (len(ziel) == 2 and ziel[0] < ziel[1]):
        raise ValueError("Zielbereich braucht eine untere und eine größere obere Grenze")
    flaeche, werte = teile[0][0], farben.werte
    gewichte = _gewichte(teile)
    zahlen = flaechenstatistik(werte, ziel, gewichte)
    e = f" {farben.einheit}" if farben.einheit else ""
    lage = flaeche.lage_m
    if raum:
        kanten = [lage(np.vstack([f.ecken_m, f.ecken_m[:1]])) for f in raum.flaechen]
        achse.add_collection(LineCollection(kanten, colors=_LINIE, linewidths=0.8, zorder=1))
    enden = np.cumsum([len(w) for _, w in teile])
    hoehen = [f.punkte_m[:, 2].mean() for f, _ in teile]
    for rang, nr in enumerate(np.argsort(hoehen, kind="stable")):
        teil = farben.teil(slice(enden[nr] - len(teile[nr][1]), enden[nr]))
        ebene = partial(_ebene, rang=rang, anzahl=len(teile))
        _male_werte(achse, *teile[nr], teil, isolinien, ziel, ebene, SCHRAFFUR * spanne.max())
    orte, spitzen, offen = [], {}, set()
    for name, quelle in (quellen or {}).items():
        ort_m = np.asarray(quelle.position_m, dtype=float)
        ort = lage(ort_m)
        vorne = lage(ort_m + quelle.drehmatrix()[:, 0]) - ort
        abseits = isinstance(flaeche, Schnittraster) and flaeche.abstand_m(ort_m) > ABSEITS_M
        farbe, rand = ("white", _TEXT) if abseits else (_TEXT, "white")
        achse.plot(
            *ort, "o", color=farbe, markeredgecolor=rand, markersize=4, markeredgewidth=0.6,
            zorder=5.9 - 0.1 * abseits,
        )  # fmt: skip
        runder_ort = tuple(np.round(ort, 2) + 0.0)
        orte.append((name, runder_ort))
        if abseits:
            offen.add(runder_ort)
        if np.linalg.norm(vorne) > 0.1:
            spitze = ort + vorne / np.linalg.norm(vorne) * spanne.max() * 0.05
            achse.annotate(
                "", spitze, ort, arrowprops=dict(arrowstyle="-|>", color=_TEXT), zorder=4
            )
            spitzen[runder_ort] = tuple(spitze)
    namen = {}  # Quellen am selben Ort im Bild teilen sich eine Marke
    for name, ort in gemeinsame_namen(orte, symbole or {}):
        namen.setdefault(ort, []).append(name)
    umrisse = [lage(f.ecken_m) for f, _ in teile if not isinstance(f, Schnittraster)]
    nr = nummern(list(quellen or {}), symbole or {})
    marken = [
        Marke(tuple((nr[n], n) for n in gleiche), ort, False, ort in offen, spitzen.get(ort))
        for ort, gleiche in namen.items()
    ]

    achse.set_aspect("equal")
    achse.set_xlim(mitte[0] - spanne[0] / 2, mitte[0] + spanne[0] / 2)
    achse.set_ylim(mitte[1] - spanne[1] / 2, mitte[1] + spanne[1] / 2)
    beschneide(achse, gekoppelt=True)
    obere_zuerst = [teile[nr] for nr in np.argsort(hoehen, kind="stable")[::-1]]
    zellen = [(f.lage_m(f.zellen_m), w) for f, w in obere_zuerst]
    boxen = [(m.ort, "\n".join(f"{n} · {name}" for n, name in m.eintraege)) for m in marken]
    lesbar(achse, _lies_karte(zellen, boxen, farben.einheit, stellen))
    # Gleiche Schritte auf beiden Achsen, passend zur laengeren Seite
    laenge = max(np.ptp(achse.get_xlim()), np.ptp(achse.get_ylim()))
    teilung = MaxNLocator(8, steps=[1, 2, 5, 10]).tick_values(0, laenge)
    for eine in (achse.xaxis, achse.yaxis):
        eine.set_major_locator(MultipleLocator(teilung[1] - teilung[0]))
        eine.set_major_formatter(lambda x, _: zahlentext(f"{x:g}"))
    achse.set_xlabel(flaeche.achsennamen[0], color=_NEBENTEXT)
    achse.set_ylabel(flaeche.achsennamen[1], color=_NEBENTEXT)
    achse.tick_params(colors=_NEBENTEXT, labelsize=8)
    for seite in achse.spines.values():
        seite.set_visible(False)

    text = [_dezimal(z, stellen) for z in (zahlen.mittel, zahlen.minimum, zahlen.maximum)]
    unterzeile = uebersetze(
        "Mittel {mittel}{e}; Bereich {unten} bis {oben}{e}",
        mittel=text[0], unten=text[1], oben=text[2], e=e,
    )  # fmt: skip
    if ziel is not None:
        bereich = _zieltext(ziel)
        anteil = _dezimal(100 * zahlen.anteil_im_ziel, 0)
        unterzeile += uebersetze(
            "; {anteil} % im Ziel ({bereich}{e}), übrige schraffiert",
            anteil=anteil, bereich=bereich, e=e,
        )  # fmt: skip
    if farben.toleranzband is not None:
        anteil = np.average(farben.im_band, weights=gewichte)
        unterzeile += uebersetze("; {anteil} % im Toleranzband", anteil=_dezimal(100 * anteil, 0))
        unterzeile += bezugstext(farben)
    if zahlen.ohne_wert:
        unterzeile += uebersetze("; {anzahl} Plätze ohne Wert", anzahl=zahlen.ohne_wert)
    return unterzeile, partial(zeichne_marken, achse, marken, umrisse)


def werttext(wert: float, einheit: str, stellen: int) -> str:
    if np.isnan(wert):
        return uebersetze("ohne Wert")
    if not np.isfinite(wert):
        return uebersetze("kein Schall")
    return f"{_dezimal(wert, stellen)} {einheit}".rstrip()


def _lies_karte(zellen, boxen, einheit: str, stellen: int) -> Leser:
    """Wert der Zelle unter dem Zeiger, an einem Lautsprecher dessen Nummer und Name.

    zellen: Ecken (P, 4, 2) und Werte (P,) je Flaeche, die obere zuerst. boxen: Ort und Text.
    """
    flaechen = []
    for ecken, werte in zellen:
        seiten = np.stack([ecken[:, 1] - ecken[:, 0], ecken[:, 3] - ecken[:, 0]], axis=2)
        flaechen.append((ecken[:, 0], np.linalg.pinv(seiten), werte))

    def lies(x, y, je_x, je_y):
        zeilen = [
            text
            for ort, text in boxen
            if np.hypot((ort[0] - x) / je_x, (ort[1] - y) / je_y) <= FANG_PX
        ]
        for ecke, kehrwert, werte in flaechen:
            anteile = np.einsum("nij,nj->ni", kehrwert, np.array([x, y]) - ecke)
            innen = np.flatnonzero(((anteile >= 0) & (anteile <= 1)).all(axis=1))
            if len(innen):
                zeilen.append(werttext(werte[innen[0]], einheit, stellen))
                break
        if not zeilen:
            return None
        return Stelle("\n".join([*zeilen, f"({_dezimal(x, 1)}; {_dezimal(y, 1)}) m"]))

    return lies


def bezugstext(farben: Einfaerbung) -> str:
    """Ziel eines Toleranzbands, das Mittel oder Median folgt, sonst leer."""
    band = farben.toleranzband
    if band.bezug is None:
        return ""
    ziel = _dezimal(band.ziel, 1 if farben.einheit == "dB" else 2)
    ziel = f"{ziel} {farben.einheit}".rstrip()
    if band.bezug == "mittel":
        return uebersetze(" um das Mittel ({ziel})", ziel=ziel)
    return uebersetze(" um den Median ({ziel})", ziel=ziel)


def _ebene(zorder: float, rang: int, anzahl: int) -> float:
    """Staffelt die zorder 2 bis 3 so, dass jede Flaeche ganz ueber der vorigen liegt."""
    return 2 + (rang + 0.99 * (zorder - 2)) / anzahl


def _gewichte(teile) -> np.ndarray | None:
    """Quadratmeter je Platz; None bei einer einzigen Flaeche, dort zaehlen alle gleich."""
    return None if len(teile) == 1 else np.concatenate([gewichte_m2(f) for f, _ in teile])


def zeichne_karte(flaeche: Publikumsflaeche | Schnittraster, werte, pfad, titel: str, **angaben):
    """Karte einer einzigen Flaeche, siehe `zeichne_karten`. werte: je Hoerplatz einer, (P,)."""
    zeichne_karten([(flaeche, werte)], pfad, titel, **angaben)


def zeichne_karten(
    teile: Sequence[tuple[Publikumsflaeche | Schnittraster, np.ndarray]],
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
    histogramm: bool = False,
    symbole: Mapping[str, Symbol] | None = None,
    automatisch: bool = False,
    stufenzahl: int = MAX_STUFEN,
    zusatz: str = "",
    marken: float = 1.0,
    namen: bool = True,
):
    """Eine Farbe je Rasterzelle, als PNG, SVG oder PDF (nach der Dateiendung).

    teile: je Flaeche sie selbst und ihre Werte, einer je Hoerplatz, Form (P,). Mehrere
        Publikumsflaechen teilen sich Bild und Farbskala; liegt eine ueber der anderen, ist die
        obere zu sehen. Statistik und Histogramm zaehlen dann nach Quadratmetern.
        Eine Schnittebene (`Schnittebene.raster`) steht immer allein. In
        Schnittebenen endet die Skala oben am 98-%-Wert, sonst bestimmten sie die hohen Pegel
        dicht vor den Lautsprechern. Quellen abseits der Ebene sind Kreise statt Punkte.
    titel: Groesse und Frequenzbereich nennen. zusatz: haengt an der Zeile darunter.
    stufe: Breite einer Farbstufe. Die Skala reicht vom groessten Wert hoechstens stufenzahl Stufen
        nach unten, kleinere Werte bekommen die unterste Farbe. grenzen: feste Skala als
        aufsteigende Stufengrenzen, zum Vergleich mehrerer Karten.
    stellen: Nachkommastellen in Legende und Statistik.
    quellen, raum: zusaetzlich einzeichnen. Plaetze ohne Wert (nan) sind grau mit Kreuzen.
    farbskala: "blau", "viridis", "cividis", "turbo", "jet" oder eine eigene. Hat die eigene feste
        Werte, bestimmt sie Bereich und Stufen; stufe, grenzen und stufenlos entfallen dann.
    stufenlos: fliessende Farben zwischen der untersten und obersten Grenze.
    isolinien: True fuer Linien an den Stufengrenzen (hoechstens 8), sonst die Werte der
        Linien. Sie verbinden die Zellmitten und enden deshalb eine halbe Zelle vor dem Rand.
    ziel: untere und obere Grenze des Zielbereichs, einseitig mit -inf oder inf. Plaetze ausserhalb
        sind schraffiert, der Anteil im Ziel steht unter dem Titel.
    toleranzband: faerbt alle Werte im Band einheitlich, mit Grenzen in der Legende und Anteil unter
        dem Titel. Auch zusammen mit ziel moeglich.
    histogramm: Anteil der Flaeche je Farbstufe neben der Legende, dazu die Standardabweichung.
    symbole: Nummern und gemeinsame Beschriftung fuer Quellen einer Gruppe, nach Namen der Quellen.
    marken: Faktor fuer die Groesse der Nummern. namen: Legende dazu unter der Karte.
    automatisch: Breite der Stufen nach den Werten waehlen (`passende_stufe`), ausgehend von stufe;
        ohne Wirkung mit grenzen.
    """
    try:
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError('Karten brauchen matplotlib: pip install "akufora[karte]"') from fehler

    teile = [(flaeche, _pruefe_werte(flaeche, werte)) for flaeche, werte in teile]
    schnitt = any(isinstance(flaeche, Schnittraster) for flaeche, _ in teile)
    if not teile or (schnitt and len(teile) > 1):
        raise ValueError("Eine Karte zeigt Publikumsflächen oder genau eine Schnittebene")
    werte, gewichte = np.concatenate([w for _, w in teile]), _gewichte(teile)
    zahlen = flaechenstatistik(werte, gewichte=gewichte)
    farben = Einfaerbung(
        werte, einheit, stufe, grenzen, farbskala, stufenlos, toleranzband,
        oben_prozent=98 if schnitt else 100, automatisch=automatisch,
        stufenzahl=stufenzahl, gewichte=gewichte,
    )  # fmt: skip

    # Rand fuer Achsen, Titel und Legende
    mitte, spanne = _ausschnitt([(flaeche, quellen, raum) for flaeche, _ in teile])
    breite, hoehe = spanne * min(8 / spanne[0], 7 / spanne[1])
    bild = Figure(figsize=(max(breite, 4) + 1.9, hoehe + 1.6), dpi=150, facecolor="white")
    achse = bild.add_subplot()
    achse.set_position(
        [0.8 / bild.get_figwidth(), 0.65 / bild.get_figheight(),
         max(breite, 4) / bild.get_figwidth(), hoehe / bild.get_figheight()]
    )  # fmt: skip
    unterzeile, nummeriere = _male_karte(
        achse, teile, farben, mitte, spanne, stellen, quellen, raum, isolinien, ziel, symbole
    )
    gezeichnet = nummeriere(groesse=marken)
    if namen:
        breite_pt = 72 * max(breite, 4)
        abstand_pt = ACHSE_PT + (BAND_PT if farben.einfarbig else 0)
        zeichne_namen(achse, legendenspalten(gezeichnet, breite_pt), abstand_pt)
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    achse.annotate(titel, (0, 1), (0, 24), color=_TEXT, fontsize=12, fontweight="bold", **links)
    achse.annotate(unterzeile + zusatz, (0, 1), (0, 8), color=_NEBENTEXT, fontsize=9, **links)
    legende = farben.zeichne_legende(achse, LEGENDE_INCH / max(breite, 4), -0.55 / hoehe)
    if histogramm:
        streuung = _dezimal(zahlen.standardabweichung, stellen)
        streuung += f" {einheit}" if einheit else ""
        _zeichne_histogramm(legende, werte, farben.grenzen, streuung, LEGENDE_INCH, gewichte)
    speichere(bild, pfad)


def _unterschied(werte, vergleich) -> np.ndarray:
    """werte - vergleich; nan, wo einer der beiden fehlt."""
    werte, vergleich = np.asarray(werte, dtype=float), np.asarray(vergleich, dtype=float)
    if werte.shape != vergleich.shape:
        raise ValueError("Beide Varianten brauchen gleich viele Werte")
    differenz = np.full(werte.shape, np.nan)
    beide = np.isfinite(werte) & np.isfinite(vergleich)
    differenz[beide] = werte[beide] - vergleich[beide]
    return differenz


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
    differenz = _unterschied(werte, vergleich)
    angaben = {"farbskala": differenzskala(differenz, stufe), **angaben}
    zeichne_karte(flaeche, differenz, pfad, titel, stufe=stufe, **angaben)


def _platznetz(flaeche, werte: np.ndarray):
    """Dreiecke zwischen benachbarten Plaetzen mit Wert, und die Auswahl dieser Plaetze.

    None statt der Dreiecke, wenn die Plaetze keine Flaeche aufspannen.
    """
    from matplotlib.tri import Triangulation

    gueltig = np.isfinite(werte)
    orte = flaeche.lage_m(flaeche.punkte_m[gueltig])
    # Eine einzelne Reihe von Plaetzen spannt keine Flaeche auf
    if len(orte) < 3 or np.linalg.matrix_rank(orte - orte[0], tol=1e-6) < 2:
        return None, gueltig
    netz = Triangulation(*orte.T)
    # Dreiecke ueber Luecken und Einbuchtungen hinweg weglassen: laenger als eine Zelldiagonale
    ecken = orte[netz.triangles]
    laengste = np.linalg.norm(ecken - np.roll(ecken, 1, axis=1), axis=2).max(axis=1)
    zelle = flaeche.lage_m(flaeche.zellen_m[0])
    diagonale = max(np.linalg.norm(zelle[2] - zelle[0]), np.linalg.norm(zelle[3] - zelle[1]))
    netz.set_mask(laengste > 1.01 * diagonale)
    return (None if netz.mask.all() else netz), gueltig


def isolinien_m(
    flaeche: Publikumsflaeche | Schnittraster, werte, linien: Sequence[float]
) -> dict[float, np.ndarray]:
    """Je Wert die Strecken (K, 2, 3) seiner Linie im Raum, auf der Flaeche statt in Ohrhoehe.

    Zwischen den Zellmitten linear interpoliert. Werte ohne Linie fehlen.
    """
    werte = _pruefe_werte(flaeche, werte)
    netz, gueltig = _platznetz(flaeche, werte)
    if netz is None:
        return {}
    dreiecke = netz.triangles[~netz.mask]
    orte, w = flaeche.zellen_m[gueltig].mean(axis=1)[dreiecke], werte[gueltig][dreiecke]
    orte_b, w_b = np.roll(orte, -1, axis=1), np.roll(w, -1, axis=1)
    ergebnis = {}
    for linie in np.unique(np.asarray(linien, dtype=float)):
        kreuzt = (w >= linie) != (w_b >= linie)  # keine oder genau zwei der drei Kanten
        if kreuzt.any():
            anteil = ((linie - w[kreuzt]) / (w_b[kreuzt] - w[kreuzt]))[:, None]
            punkte = orte[kreuzt] + anteil * (orte_b[kreuzt] - orte[kreuzt])
            ergebnis[float(linie)] = punkte.reshape(-1, 2, 3)
    return ergebnis


def _zeichne_isolinien(achse, flaeche, werte: np.ndarray, linien, zorder: float):
    from matplotlib.patheffects import withStroke

    linien = np.unique(np.asarray(linien, dtype=float))
    netz, gueltig = _platznetz(flaeche, werte)
    werte = werte[gueltig]
    linien = linien[(linien > werte.min()) & (linien < werte.max())]
    if netz is None or len(linien) == 0:
        return
    kurven = achse.tricontour(
        netz, werte, levels=linien, colors=_TEXT, linewidths=0.9, zorder=zorder
    )
    rand = [withStroke(linewidth=2.2, foreground="white")]
    kurven.set_path_effects(rand)
    stellen = _stellen(linien)
    for schrift in achse.clabel(kurven, fontsize=8, fmt=lambda x: _dezimal(x, stellen)):
        schrift.set_path_effects(rand)


def _stellen(grenzen: np.ndarray) -> int:
    """Kleinste Zahl von Nachkommastellen, mit der alle Grenzen genau dastehen."""
    return next((n for n in range(4) if np.allclose(np.round(grenzen, n), grenzen, atol=1e-6)), 4)
