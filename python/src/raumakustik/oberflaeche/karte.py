# SPDX-License-Identifier: GPL-3.0-or-later
"""Werte eines Ergebnisses fuer die Anzeige: Karte im Raum und Tabelle der Hoerplaetze."""

from dataclasses import dataclass

import numpy as np

from raumakustik.groessen import GROESSEN, Frequenzwahl
from raumakustik.karte import Einfaerbung, _dezimal, _stellen
from raumakustik.projekt import Projekt
from raumakustik.publikum import flaechenstatistik

OHNE_BAND = {"sti", "sprachpegel", "echo_sprache", "echo_musik"}
#: Spalten der Tabelle: Groesse und Nachkommastellen
SPALTEN = {"pegel": 1, "t30": 2, "edt": 2, "c50": 1, "c80": 1, "d50": 2, "sti": 2}


@dataclass(frozen=True, eq=False)
class Karte:
    """zellen_m (P, 4, 3) und farben (P, 3); stufen: (Farbe, Text) von oben nach unten."""

    zellen_m: np.ndarray
    farben: np.ndarray
    stufen: list[tuple[str, str]]
    beschriftung: str
    statistik: str


def hat_kurve(projekt: Projekt, ergebnis: str) -> bool:
    """Ob es ausser dem Pegel weitere Groessen gibt."""
    return projekt.ergebnisse[ergebnis].verfahren in {"energie_zeit_kurve", "impulsantwort"}


def karte(projekt: Projekt, ergebnis: str, groesse: str, band_hz: Frequenzwahl | None) -> Karte:
    """Karte eines Ergebnisses auf Publikumsflaeche oder Schnittebene.

    ValueError, wenn es veraltet oder an keinem Platz auswertbar ist.
    """
    e = projekt._kartenergebnis(ergebnis)
    werte, text, vorgaben = projekt._werte(e, groesse, band_hz)
    if not np.isfinite(werte).any():
        raise ValueError(f"{text}: an keinem Platz auswertbar")
    skala = Einfaerbung(werte, farbskala=projekt.farbskala or "blau", **vorgaben)
    grenzen, einheit = skala.grenzen, f" {skala.einheit}".rstrip()
    zahlen = [_dezimal(g, _stellen(grenzen)) for g in grenzen]
    mitten = (grenzen[1:] + grenzen[:-1]) / 2
    stufen = [
        (mitte, f"{von} bis {bis}{einheit}")
        for mitte, von, bis in zip(mitten, zahlen[:-1], zahlen[1:], strict=True)
    ]
    if skala.pfeile in {"min", "both"}:
        stufen.insert(0, (-1e300, f"unter {zahlen[0]}{einheit}"))
    if skala.pfeile in {"max", "both"}:
        stufen.append((1e300, f"über {zahlen[-1]}{einheit}"))
    farben = skala.tabelle(skala.norm(np.array([w for w, _ in stufen])))[:, :3]
    s, n = flaechenstatistik(werte), max(1, _stellen(grenzen))
    statistik = (
        f"{len(werte)} Plätze: Mittel {_dezimal(s.mittel, n)}{einheit}, "
        f"{_dezimal(s.minimum, n)} bis {_dezimal(s.maximum, n)}{einheit}"
    )
    if s.ohne_wert:
        statistik += f", {s.ohne_wert} ohne Wert"
    return Karte(
        zellen_m=projekt._ort(e.flaeche or None, e.schnitt or None).zellen_m,
        farben=skala.farben(),
        stufen=[
            ("#" + "".join(f"{round(255 * x):02x}" for x in farbe), text_)
            for farbe, (_, text_) in zip(farben, stufen, strict=True)
        ][::-1],
        beschriftung=text,
        statistik=statistik,
    )


def tabelle(projekt: Projekt, ergebnis: str) -> tuple[list[str], list[list[str]]]:
    """Ueberschriften und je Hoerplatz eine Zeile; ein Strich, wo es keinen Wert gibt."""
    e = projekt.ergebnisse[ergebnis]
    koepfe, spalten = ["Hörplatz"], [list(e.punkte)]
    for groesse in SPALTEN if hat_kurve(projekt, ergebnis) else ["pegel"]:
        art, stellen = GROESSEN[groesse], SPALTEN[groesse]
        try:
            werte = projekt.kartenwerte(ergebnis, groesse)
        except ValueError:
            if not projekt.ist_aktuell(ergebnis):
                raise
            werte = np.full(len(e.punkte), np.nan)
        einheit = art.einheit
        if groesse == "pegel":
            einheit = "dB" if e.verfahren == "wellen" else "dB(A)"
        koepfe.append(f"{art.name} in {einheit}" if einheit else art.name)
        spalten.append([_dezimal(w, stellen) if np.isfinite(w) else "–" for w in werte])
    return koepfe, [list(zeile) for zeile in zip(*spalten, strict=True)]
