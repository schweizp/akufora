# SPDX-License-Identifier: GPL-3.0-or-later
"""Varianten nebeneinander: Karten mit gemeinsamer Farbskala und Kennwerte (Pflichtenheft F16)."""

import warnings
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from textwrap import wrap

import numpy as np

from akufora.ausschnitt import speichere
from akufora.export_daten import _schreibe, _zelle
from akufora.groessen import beschrifte_sti
from akufora.groessen import groesse as finde_groesse
from akufora.karte import (
    _NEBENTEXT,
    _TEXT,
    ACHSE_PT,
    LEGENDE_INCH,
    Einfaerbung,
    _ausschnitt,
    _dezimal,
    _male_karte,
)
from akufora.marken import ZEILE_PT, legendenspalten, zeichne_legende
from akufora.projekt import Projekt, _auswertung, _mit_stellen, _summenpegel
from akufora.publikum import flaechenstatistik
from akufora.schnitt import Schnittraster
from akufora.texte import textsprache
from akufora.texte import uebersetze as _t

_ZEILE_INCH, _NAME_INCH = 0.24, 2.4
_STELLEN = {"Pegel": 1, "T30": 2, "EDT": 2, "C80": 1, "D50": 2, "STI": 2}


def _pruefe(projekte: Sequence[Projekt], ergebnis: str):
    """Ergebnisse aller Varianten; Fehler, wenn sie sich nicht vergleichen lassen."""
    if len(projekte) < 2:
        raise ValueError("Ein Vergleich braucht mindestens eine Variante")
    if len({p.name for p in projekte}) < len(projekte):
        raise ValueError("Die Varianten brauchen verschiedene Namen")
    for p in projekte:
        if ergebnis not in p.ergebnisse:
            raise ValueError(f"Ergebnis '{ergebnis}' gibt es in '{p.name}' nicht")
        p._pruefe_aktuell(ergebnis)
    alle = [p.ergebnisse[ergebnis] for p in projekte]
    erstes = alle[0]
    for p, e in zip(projekte, alle, strict=True):
        if (e.verfahren, e.flaeche, e.schnitt, e.punkte) != (
            erstes.verfahren, erstes.flaeche, erstes.schnitt, erstes.punkte,
        ):  # fmt: skip
            raise ValueError(f"'{p.name}' ist mit anderem Verfahren oder Ort gerechnet")
        anders = [k for k in sorted({*e.angaben, *erstes.angaben})
                  if e.angaben.get(k) != erstes.angaben.get(k)]  # fmt: skip
        if anders:
            warnings.warn(
                f"'{p.name}' ist mit anderen Angaben gerechnet als '{projekte[0].name}': "
                + ", ".join(anders),
                stacklevel=4,
            )
    return alle


def _kennwerte(projekt: Projekt, e) -> dict[str, np.ndarray]:
    """Werte je Platz, Schluessel wie _STELLEN; ohne Nachhall nur der Pegel."""
    werte = {"Pegel": _summenpegel(e)[0]}
    if e.mit_nachhall:
        quellen = list(projekt.aktive_quellen().values())
        werte |= _auswertung(e).einzahlwerte(projekt.sprache, quellen)
    return werte


def _mittel(werte: np.ndarray) -> float:
    werte = werte[np.isfinite(werte)]
    return float(werte.mean()) if len(werte) else np.nan


def vergleichswerte(projekte: Sequence[Projekt], ergebnis: str) -> dict[str, dict[str, float]]:
    """Je Variante die Mittel ueber alle Plaetze: Pegel (dB), T30, EDT (s), C80 (dB), D50, STI.

    Pegel ist der Summenpegel in dB(A), bei Wellenrechnungen unbewertet. Ohne Nachhall gibt es nur
    ihn. Plaetze ohne Wert zaehlen nicht mit; nan, wenn keiner einen hat.
    """
    alle = _pruefe(projekte, ergebnis)
    return {
        p.name: {k: _mittel(w) for k, w in _kennwerte(p, e).items()}
        for p, e in zip(projekte, alle, strict=True)
    }


def _namen(e) -> dict[str, str]:
    return {
        "Pegel": _summenpegel(e)[1].split(", ")[0], "T30": _t("T30 in s"), "EDT": _t("EDT in s"),
        "C80": _t("C80 in dB"), "D50": "D50", "STI": "STI",
    }  # fmt: skip


def _zur_sti(projekte: Sequence[Projekt]) -> str:
    if all(p.sprache == projekte[0].sprache for p in projekte):
        return beschrifte_sti(projekte[0].sprache)
    return _t("STI: je Variante mit ihrem Sprachpegel und Störgeräusch")


def exportiere_vergleich(
    projekte: Sequence[Projekt], ergebnis: str, pfad: str | Path, sprache: str = "de"
):
    """CSV mit einer Zeile je Variante und Kennwert, Form wie `export_daten.exportiere_csv`."""
    alle = _pruefe(projekte, ergebnis)
    with textsprache(sprache):
        zeilen = [
            [_t("Variante"), _t("Größe"), _t("Mittel"), _t("Minimum"), _t("Maximum"),
             _t("Standardabweichung"), _t("Unterschied zu „{name}“", name=projekte[0].name)]
        ]  # fmt: skip
        namen = _namen(alle[0])
        bezug: dict[str, float] = {}
        for p, e in zip(projekte, alle, strict=True):
            for groesse, werte in _kennwerte(p, e).items():
                stellen = _STELLEN[groesse] + 1
                name = beschrifte_sti(p.sprache) if groesse == "STI" else namen[groesse]
                zahlen = [np.nan] * 4
                if np.isfinite(werte).any():
                    s = flaechenstatistik(werte)
                    zahlen = [s.mittel, s.minimum, s.maximum, s.standardabweichung]
                erstes = bezug.setdefault(groesse, zahlen[0])
                zahlen.append(zahlen[0] - erstes)
                zeilen.append([p.name, name, *(_zelle(z, stellen) for z in zahlen)])
    _schreibe(pfad, zeilen, sprache)


def zeichne_vergleich(
    projekte: Sequence[Projekt],
    ergebnis: str,
    pfad: str | Path,
    groesse: str | None = None,
    titel: str | None = None,
    band_hz=None,
    bewertung: str | None = None,
    farbskala=None,
    spalten: int | None = None,
    tabelle: bool = True,
    stellen: int = 1,
    isolinien: bool | Sequence[float] | None = None,
    ziel: Sequence[float] | None = None,
    **farben,
):
    """Karten aller Varianten in einem Bild, gleiche Farbe heisst gleicher Wert.

    groesse, band_hz, bewertung: wie bei `Projekt.kartenwerte`. farbskala: wie bei
    `Projekt.zeichne_karte`, gilt fuer alle Karten.
    spalten: Karten nebeneinander, ohne Angabe hoechstens 2. tabelle: Mittel der Kennwerte je
    Variante unter den Karten, mit dem Unterschied zur ersten.
    stellen, isolinien, ziel und farben (einheit, stufe, grenzen, stufenlos, toleranzband,
    automatisch, stufenzahl): wie bei `karte.zeichne_karte`. Ohne Angabe gelten
    Isolinien und Ziel aus der Darstellung des ersten.
    """
    try:
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError('Karten brauchen matplotlib: pip install "akufora[karte]"') from fehler
    alle = _pruefe(projekte, ergebnis)
    for p in projekte:
        p._kartenergebnis(ergebnis)
    if spalten is not None and spalten < 1:
        raise ValueError("Mindestens eine Spalte")
    spalten = min(spalten or 2, len(projekte))
    reihen = -(-len(projekte) // spalten)

    gerechnet = [
        p._werte(e, groesse, band_hz, bewertung) for p, e in zip(projekte, alle, strict=True)
    ]
    werte, was = [w for w, _, _ in gerechnet], gerechnet[0][1]
    if groesse == "sti" and len({text for _, text, _ in gerechnet}) > 1:
        was = _zur_sti(projekte)
    gespeichert = projekte[0]._darstellung(groesse, farben)
    vorgaben = {"stellen": stellen, **_mit_stellen({**gerechnet[0][2], **gespeichert})}
    stellen = vorgaben.pop("stellen")
    auflagen = projekte[0]._auflagen(groesse)
    if isolinien is None:
        isolinien = auflagen.get("isolinien", False)
    if ziel is None:
        ziel = auflagen.get("ziel")
    if ziel is None and groesse and finde_groesse(groesse).hoechstens is not None:
        ziel = (-np.inf, finde_groesse(groesse).hoechstens)
    flaechen = [p.ergebnisort(e) for p, e in zip(projekte, alle, strict=True)]
    schnitt = isinstance(flaechen[0], Schnittraster)
    skala = Einfaerbung(
        np.concatenate(werte),
        farbskala=projekte[0]._farbskala(farbskala, groesse),
        oben_prozent=98 if schnitt else 100,
        **{**vorgaben, **farben},
    )
    quellen = [p.aktive_quellen() for p in projekte]
    raeume = [p.raum for p in projekte]
    mitte, spanne = _ausschnitt(zip(flaechen, quellen, raeume, strict=True))

    # Masse in Zoll: Karten gleich gross, darueber Name und Statistik, darunter die x-Achse
    breite = {1: 8.0, 2: 4.8}.get(spalten, 3.8)
    breite, hoehe = spanne * min(breite / spanne[0], 6 / spanne[1])
    feld = max(breite, 3.0)
    bilder = Figure(figsize=(1, 1), dpi=150, facecolor="white")
    symbole = _gemeinsame_nummern(projekte)
    achsen, unterzeilen, nummerierungen, start = [], [], [], 0
    for nr, (p, flaeche) in enumerate(zip(projekte, flaechen, strict=True)):
        achse = bilder.add_axes((0, 0, 1, 1), label=str(nr))
        teil = skala.teil(slice(start, start + len(werte[nr])))
        start += len(werte[nr])
        text, nummeriere = _male_karte(
            achse, [(flaeche, werte[nr])], teil, mitte, spanne, stellen, quellen[nr], p.raum,
            isolinien, ziel, symbole[nr],
        )  # fmt: skip
        achsen.append(achse)
        nummerierungen.append(nummeriere)
        unterzeilen.append(wrap(text, max(int(feld / 0.075), 20)))
    kopf = 0.45 + 0.16 * max(map(len, unterzeilen))
    abstand_x, abstand_y = 0.75, 0.6 + kopf
    gitter = (spalten * feld + (spalten - 1) * abstand_x, reihen * hoehe + (reihen - 1) * abstand_y)
    band = 0.35 if skala.einfarbig else 0.0
    marken = [m for n in nummerierungen for m in n.args[1]]
    namen = legendenspalten(marken, 72 * gitter[0])
    fussraum = 0.75 + band + (len(namen[0]) * ZEILE_PT / 72 + 0.1 if namen else 0)
    links, unten, oben = 0.8, fussraum, kopf + 0.4
    zeilen, fuss = _tabelle(projekte, alle) if tabelle else ([], [])
    unten += sum(h for _, h in zeilen) + 0.2 * len(fuss) + 0.3 if zeilen else 0
    gesamt = np.array([links + gitter[0] + 1.1, unten + gitter[1] + oben])
    bilder.set_size_inches(gesamt)

    def lege(achse, x, y, b, h):
        achse.set_position([x / gesamt[0], y / gesamt[1], b / gesamt[0], h / gesamt[1]])

    rand = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    for nr, (p, achse, text) in enumerate(zip(projekte, achsen, unterzeilen, strict=True)):
        reihe, spalte = divmod(nr, spalten)
        y = unten + (reihen - 1 - reihe) * (hoehe + abstand_y)
        lege(achse, links + spalte * (feld + abstand_x), y, feld, hoehe)
        nummerierungen[nr]()
        achse.annotate(
            "\n".join(text), (0, 1), (0, 6), color=_NEBENTEXT, fontsize=8.5, va="bottom", **rand
        )
        achse.annotate(
            p.name, (0, 1), (0, 9 + 11.5 * len(text)), color=_TEXT, fontsize=11, fontweight="bold",
            **rand,
        )  # fmt: skip
        if spalte:
            achse.set_ylabel("")
        if nr + spalten < len(projekte):
            achse.set_xlabel("")
    # Unsichtbare Achse ueber alle Karten fuer Titel und gemeinsame Legende
    ganz = bilder.add_axes((0, 0, 1, 1), label="ganz")
    lege(ganz, links, unten, *gitter)
    ganz.set_axis_off()
    skala.zeichne_legende(ganz, LEGENDE_INCH / gitter[0], -0.55 / gitter[1])
    zeichne_legende(ganz, namen, ACHSE_PT + 72 * band)
    if titel is None:
        titel = f"{alle[0].flaeche or alle[0].schnitt}: {ergebnis}, {was}"
    ganz.annotate(
        titel, (0, 1), (0, 72 * kopf + 6), color=_TEXT, fontsize=13, fontweight="bold", **rand
    )
    if zeilen:
        _zeichne_tabelle(ganz, zeilen, fuss, gitter, fussraum)
    speichere(bilder, pfad)


def _gemeinsame_nummern(projekte: Sequence[Projekt]) -> list[dict]:
    """Symbole je Variante; gleiche Namen haben ueberall die Nummer aus der ersten."""
    nummern = projekte[0].lautsprechernummern()
    for p in projekte[1:]:
        for name in p.lautsprechernummern():
            nummern.setdefault(name, len(nummern) + 1)
    return [
        {q: replace(s, nummer=nummern[s.beschriftung]) for q, s in p._symbole().items()}
        for p in projekte
    ]


def _tabelle(projekte, alle) -> tuple[list[tuple[list[str], float]], list[str]]:
    """Zeilen mit ihrer Hoehe in Zoll und Text darunter."""
    namen = _namen(alle[0])
    je_variante = [
        {k: _mittel(w) for k, w in _kennwerte(p, e).items()}
        for p, e in zip(projekte, alle, strict=True)
    ]
    spalten = list(je_variante[0])
    zeilen = [([_t("Variante"), *(namen[k] for k in spalten)], _ZEILE_INCH)]
    for p, mittel in zip(projekte, je_variante, strict=True):
        felder = wrap(p.name, 30) or [""]
        zeile = ["\n".join(felder)]
        for k in spalten:
            wert, erster = mittel[k], je_variante[0][k]
            text = _dezimal(wert, _STELLEN[k]) if np.isfinite(wert) else "–"
            if p is not projekte[0] and np.isfinite(wert - erster):
                # Unterschied der gerundeten Zahlen, damit die Zeile in sich stimmt
                d = round(wert, _STELLEN[k]) - round(erster, _STELLEN[k])
                d = round(d, _STELLEN[k])
                vorzeichen = "+" if d > 0 else "±" if d == 0 else ""
                text += f" ({vorzeichen}{_dezimal(d + 0.0, _STELLEN[k])})"
            zeile.append(text)
        zeilen.append((zeile, _ZEILE_INCH + 0.15 * (len(felder) - 1)))
    fuss = [_t("Mittel über alle Plätze, in Klammern der Unterschied zu „{name}“.",
               name=projekte[0].name)]  # fmt: skip
    if any(np.isnan(w) for mittel in je_variante for w in mittel.values()):
        fuss.append(_t("–: an keinem Platz auswertbar."))
    if "STI" in spalten:
        fuss.append(f"{_zur_sti(projekte)}.")
    return zeilen, fuss


def _zeichne_tabelle(achse, zeilen, fuss, gitter, abstand_inch: float):
    """Unter den Karten; Masse in Zoll ab der linken unteren Ecke des Gitters."""
    spaltenzahl = len(zeilen[0][0]) - 1
    breite = max(gitter[0], _NAME_INCH + 0.95 * spaltenzahl)
    je_spalte = min((breite - _NAME_INCH) / spaltenzahl, 1.5)
    y = -abstand_inch
    ort = dict(xycoords="axes fraction", va="center", fontsize=9, annotation_clip=False)
    for nr, (zeile, hoehe) in enumerate(zeilen):
        fett = "bold" if nr == 0 else "normal"
        for i, text in enumerate(zeile):
            x = _NAME_INCH + i * je_spalte if i else 0.0
            achse.annotate(
                text, (x / gitter[0], (y - hoehe / 2) / gitter[1]), color=_TEXT, fontweight=fett,
                ha="right" if i else "left", **ort,
            )  # fmt: skip
        y -= hoehe
        ende = (_NAME_INCH + spaltenzahl * je_spalte) / gitter[0]
        achse.plot(
            [0, ende], [y / gitter[1]] * 2, transform=achse.transAxes, color="#b0b0b0",
            linewidth=0.6, clip_on=False,
        )  # fmt: skip
    for text in fuss:
        y -= 0.2
        achse.annotate(text, (0, y / gitter[1]), color=_NEBENTEXT, **{**ort, "fontsize": 8})
