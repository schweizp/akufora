# SPDX-License-Identifier: GPL-3.0-or-later
"""Werte eines Ergebnisses fuer die Anzeige: Karte im Raum und Tabelle der Hoerplaetze."""

from dataclasses import dataclass

import numpy as np

from raumakustik.farbskala import differenzskala
from raumakustik.groessen import GROESSEN, Frequenzwahl
from raumakustik.karte import Einfaerbung, _dezimal, _stellen, _unterschied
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


def pruefe_vergleich(projekt: Projekt, gegen: Projekt, ergebnis: str, gleiche_plaetze=True):
    """ValueError mit dem Grund, wenn sich beide Ergebnisse nicht vergleichen lassen.

    gleiche_plaetze: ob auch die Orte der Plaetze gleich sein muessen, nicht nur ihr Name.
    """
    if ergebnis not in gegen.ergebnisse:
        raise ValueError(f"„{ergebnis}“ ist in „{gegen.name}“ noch nicht gerechnet.")
    e, anderes = projekt.ergebnisse[ergebnis], gegen.ergebnisse[ergebnis]
    for p in (projekt, gegen):
        if not p.ist_aktuell(ergebnis):
            raise ValueError(f"„{ergebnis}“ ist in „{p.name}“ veraltet, bitte neu rechnen.")
    if any(getattr(e, f) != getattr(anderes, f) for f in ("verfahren", "flaeche", "schnitt")):
        raise ValueError(f"„{ergebnis}“ ist in „{gegen.name}“ mit anderem Verfahren gerechnet.")
    if e.punkte != anderes.punkte or (
        gleiche_plaetze and not np.array_equal(_punkte_m(projekt, e), _punkte_m(gegen, anderes))
    ):
        raise ValueError(f"„{gegen.name}“ hat andere Plätze, deshalb gibt es keinen Unterschied.")


def _punkte_m(projekt: Projekt, e) -> np.ndarray:
    if e.punkte:
        return np.array([projekt.punkte_m[name] for name in e.punkte], dtype=float)
    return projekt._ort(e.flaeche or None, e.schnitt or None).punkte_m


def _mit_vorzeichen(wert: float, stellen: int) -> str:
    wert = round(float(wert), stellen) + 0.0
    return ("+" if wert > 0 else "±" if wert == 0 else "") + _dezimal(wert, stellen)


def karte(
    projekt: Projekt, ergebnis: str, groesse: str, band_hz: Frequenzwahl | None,
    gegen: Projekt | None = None,
) -> Karte:  # fmt: skip
    """Karte eines Ergebnisses auf Publikumsflaeche oder Schnittebene.

    gegen: Variante, deren Werte abgezogen werden.
    ValueError, wenn ein Ergebnis fehlt, veraltet oder an keinem Platz auswertbar ist.
    """
    e = projekt._kartenergebnis(ergebnis)
    zahl = _dezimal
    if gegen is None:
        werte, text, vorgaben = projekt._werte(e, groesse, band_hz)
        skala_ = projekt.farbskala or "blau"
    else:
        pruefe_vergleich(projekt, gegen, ergebnis)
        werte, andere, text, vorgaben = projekt._gegenueber(gegen, ergebnis, groesse, band_hz)
        werte, zahl = _unterschied(werte, andere), _mit_vorzeichen
        text = f"{text}, „{projekt.name}“ minus „{gegen.name}“"
        vorgaben = {"stufe": 1.0, **vorgaben}
        skala_ = differenzskala(werte, vorgaben["stufe"])
    if not np.isfinite(werte).any():
        raise ValueError(f"{text}: an keinem Platz auswertbar")
    skala = Einfaerbung(werte, farbskala=skala_, **vorgaben)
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
        f"{len(werte)} Plätze: Mittel {zahl(s.mittel, n)}{einheit}, "
        f"{zahl(s.minimum, n)} bis {zahl(s.maximum, n)}{einheit}"
    )
    if s.ohne_wert:
        statistik += f", {s.ohne_wert} ohne Wert"
    if gegen is not None:
        strahlen = {p.ergebnisse[ergebnis].angaben.get("strahlen") for p in (projekt, gegen)}
        if len(strahlen) > 1:
            statistik += "\nAchtung: mit verschiedener Genauigkeit gerechnet"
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


def tabelle(
    projekt: Projekt, ergebnis: str, gegen: Projekt | None = None
) -> tuple[list[str], list[list[str]]]:
    """Ueberschriften und je Hoerplatz eine Zeile; ein Strich, wo es keinen Wert gibt.

    gegen: Variante; der Unterschied zu ihr steht in Klammern, sofern sie dasselbe Ergebnis hat.
    """
    if gegen is not None:
        try:
            pruefe_vergleich(projekt, gegen, ergebnis)
        except ValueError:
            gegen = None
    e = projekt.ergebnisse[ergebnis]
    koepfe, spalten = ["Hörplatz"], [list(e.punkte)]
    for groesse in SPALTEN if hat_kurve(projekt, ergebnis) else ["pegel"]:
        art, stellen = GROESSEN[groesse], SPALTEN[groesse]
        werte = _platzwerte(projekt, ergebnis, groesse)
        einheit = art.einheit
        if groesse == "pegel":
            einheit = "dB" if e.verfahren == "wellen" else "dB(A)"
        koepfe.append(f"{art.name} in {einheit}" if einheit else art.name)
        texte = [_dezimal(w, stellen) if np.isfinite(w) else "–" for w in werte]
        if gegen is not None:
            # Unterschied der gerundeten Zahlen, damit die Zeile in sich stimmt
            andere = np.round(_platzwerte(gegen, ergebnis, groesse), stellen)
            texte = [
                f"{t} ({_mit_vorzeichen(d, stellen)})" if np.isfinite(d) else t
                for t, d in zip(texte, _unterschied(np.round(werte, stellen), andere), strict=True)
            ]
        spalten.append(texte)
    return koepfe, [list(zeile) for zeile in zip(*spalten, strict=True)]


def _platzwerte(projekt: Projekt, ergebnis: str, groesse: str) -> np.ndarray:
    """Wie `Projekt.kartenwerte`, aber nan statt eines Fehlers, wenn kein Platz auswertbar ist."""
    try:
        return projekt.kartenwerte(ergebnis, groesse)
    except ValueError:
        if not projekt.ist_aktuell(ergebnis):
            raise
        return np.full(len(projekt.ergebnisse[ergebnis].punkte), np.nan)
