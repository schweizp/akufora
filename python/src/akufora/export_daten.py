# SPDX-License-Identifier: GPL-3.0-or-later
"""Ergebnisse als CSV-Tabelle und Impulsantworten als WAV-Dateien (Pflichtenheft, "Exporte").

CSV fuer Excel und LibreOffice: UTF-8 mit Kennung, auf Deutsch mit Semikolon und Dezimalkomma, auf
Englisch mit Komma und Dezimalpunkt. Fehlende Werte und Plaetze ohne Schall sind leere Zellen.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from akufora.auswertung import waehle
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.benutzerdatenbank import _ersetze
from akufora.groessen import beschrifte_sti
from akufora.impulsantwort import Impulsantwort
from akufora.kennwerte import kennwerte, seitenschallgrad
from akufora.messung import ankunft_s
from akufora.projekt import Projekt, _energiekurve, _summenpegel
from akufora.raytracing import EnergieZeitKurve
from akufora.sprache import einzahlwerte
from akufora.texte import textsprache
from akufora.texte import uebersetze as _t

ARTEN = ("uebersicht", "terzwerte", "frequenzgang")
_KENNWERTE = {  # Feld in `Kennwerte`: Name, Einheit, Nachkommastellen
    "t20_s": ("T20", "s", 3),
    "t30_s": ("T30", "s", 3),
    "edt_s": ("EDT", "s", 3),
    "c50_db": ("C50", "dB", 2),
    "c80_db": ("C80", "dB", 2),
    "d50": ("D50", "", 3),
    "ts_s": ("Ts", "s", 4),
}


def exportiere_csv(
    projekt: Projekt,
    ergebnis: str,
    pfad: str | Path,
    art: str = "uebersicht",
    plaetze: str | int | Sequence[str | int] | None = None,
    sprache: str = "de",
):
    """Schreibt ein Ergebnis als Tabelle.

    art: "uebersicht" (eine Zeile je Platz: Ort, Summenpegel und, falls vorhanden, T30, EDT, C80,
        D50, STI als Einzahlwerte), "terzwerte" (je Platz und Groesse eine Zeile mit 28 Terzen)
        oder "frequenzgang" (nur Impulsantworten: je Frequenz eine Zeile, 1/12 Oktave).
    plaetze: wie bei `Projekt.zeichne_diagramm`, ohne Angabe alle.
    """
    if art not in ARTEN:
        raise ValueError(f"Tabelle '{art}' gibt es nicht: {', '.join(ARTEN)}")
    e, nummern, orte = _waehle(projekt, ergebnis, plaetze)
    daten = waehle(e.daten, list(nummern.values()))
    mit_zeit = isinstance(daten, EnergieZeitKurve | Impulsantwort)
    with textsprache(sprache):
        ortskopf = [_t("Platz"), "x in m", "y in m", "z in m"]
        zeilen: list[list]
        if art == "frequenzgang":
            if not isinstance(daten, Impulsantwort):
                raise ValueError(f"Ergebnis '{ergebnis}' enthält keine Impulsantwort")
            f, pegel = daten.pegel_db()
            namen = [_t("{platz}, Pegel in dB", platz=n) for n in nummern]
            zeilen = [[_t("Frequenz in Hz"), *namen]]
            zeilen += [
                [_zelle(f[i], 2), *(_zelle(w, 2) for w in pegel[:, i])] for i in range(len(f))
            ]
        elif art == "uebersicht":
            summe, was = _summenpegel(replace(e, daten=daten))
            kopf, spalten = [was], [(summe, 2)]
            if mit_zeit:
                quellen = list(projekt.aktive_quellen().values())
                kurve = _energiekurve(daten, range(len(nummern)))
                werte = einzahlwerte(kurve, projekt.sprache, quellen)
                kopf += [
                    _t("T30 in s"),
                    _t("EDT in s"),
                    _t("C80 in dB"),
                    "D50",
                    beschrifte_sti(projekt.sprache),
                ]
                stellen = {"T30": 3, "EDT": 3, "C80": 2, "D50": 3, "STI": 3}
                spalten += [(werte[g], n) for g, n in stellen.items()]
            zeilen = [[*ortskopf, *kopf]]
            for i, name in enumerate(nummern):
                zeilen.append([name, *_ort(orte[i]), *(_zelle(w[i], n) for w, n in spalten)])
        else:
            groessen = [(_t("Pegel"), "dB", 2, daten.terzpegel_db())]
            if mit_zeit:
                kurve = _energiekurve(daten, range(len(nummern)))
                k = kennwerte(kurve)
                groessen += [(*_KENNWERTE[f.name], getattr(k, f.name)) for f in fields(k)]
                if kurve.seitlich_pa2 is not None:
                    groessen.append(("LF", "", 3, seitenschallgrad(kurve)))
            baender = [_zelle(f, None) for f in TERZ_MITTENFREQUENZEN]
            zeilen = [[*ortskopf, _t("Größe"), _t("Einheit"), *baender]]
            for i, name in enumerate(nummern):
                for groesse, einheit, stellen, werte in groessen:
                    terzen = (_zelle(w, stellen) for w in werte[i])
                    zeilen.append([name, *_ort(orte[i]), groesse, einheit, *terzen])
    _schreibe(pfad, zeilen, sprache)


def exportiere_wav(
    projekt: Projekt,
    ergebnis: str,
    ordner: str | Path,
    plaetze: str | int | Sequence[str | int] | None = None,
    sprache: str = "de",
) -> dict[str, Path]:
    """Schreibt je Platz eine WAV-Datei (32 Bit Gleitkomma) und eine Tabelle dazu.

    Alle Dateien haben denselben Bezug, Pegelunterschiede zwischen den Plaetzen bleiben erhalten:
    Die groesste Spitze aller Plaetze hat den Wert 1. Die Tabelle nennt den Druck in Pa dazu. Zeit 0
    ist der Zeitpunkt des Signals, die Laufzeit ist also enthalten.

    Rueckgabe: Datei je Platz.
    """
    e, nummern, orte = _waehle(projekt, ergebnis, plaetze)
    if not isinstance(e.daten, Impulsantwort):
        raise ValueError(f"Ergebnis '{ergebnis}' enthält keine Impulsantwort")
    druck, rate = e.daten.druck_pa[list(nummern.values())], e.daten.abtastrate_hz
    bezug_pa = float(np.abs(druck).max())
    if bezug_pa == 0:
        raise ValueError("Alle Impulsantworten sind leer")
    ordner = Path(ordner)
    basis = _dateinamen([ergebnis])[0]
    dateien = {
        name: ordner / f"{datei}.wav"
        for name, datei in zip(
            nummern, _dateinamen([f"{basis} - {n}" for n in nummern]), strict=True
        )
    }
    with textsprache(sprache):
        kopf = [_t("Platz"), "x in m", "y in m", "z in m", _t("Datei"), _t("Abtastrate in Hz"),
                _t("Druck in Pa bei Wert 1"), _t("Erste Ankunft in ms")]  # fmt: skip
        zeilen = [kopf]
        for i, (name, datei) in enumerate(dateien.items()):
            ankunft = ankunft_s(druck[i : i + 1], rate)[0] if np.any(druck[i]) else np.nan
            zeilen.append(
                [name, *_ort(orte[i]), datei.name, _zelle(rate, None), _zelle(bezug_pa, None),
                 _zelle(ankunft * 1e3, 2)]
            )  # fmt: skip
    for h, datei in zip(druck, dateien.values(), strict=True):
        werte = (h / bezug_pa).astype(np.float32)
        _ersetze(datei, lambda ziel, werte=werte: wavfile.write(ziel, rate, werte))
    _schreibe(ordner / f"{basis}.csv", zeilen, sprache)
    return dateien


def _waehle(projekt: Projekt, ergebnis: str, plaetze):
    """Ergebnis, Nummern der Plaetze nach Namen und ihre Orte (P, 3) in m."""
    if ergebnis not in projekt.ergebnisse:
        raise ValueError(f"Ergebnis '{ergebnis}' gibt es nicht")
    projekt._pruefe_aktuell(ergebnis)
    e = projekt.ergebnisse[ergebnis]
    nummern = projekt._platznummern(e, plaetze)
    if e.punkte:
        return e, nummern, np.array([projekt.punkte_m[n] for n in nummern], dtype=float)
    return e, nummern, projekt._ort(e.flaeche, e.schnitt).punkte_m[list(nummern.values())]


class _Zahl(str):
    """Zahl als Text mit Dezimalpunkt, zur Unterscheidung von Namen wie "1.5"."""


def _zelle(wert: float, stellen: int | None) -> str:
    """stellen: None fuer so viele wie noetig."""
    if not np.isfinite(wert):
        return ""
    return _Zahl(f"{wert:.6g}" if stellen is None else f"{wert:.{stellen}f}")


def _ort(punkt_m) -> list[str]:
    return [_zelle(x, 3) for x in punkt_m]


def _schreibe(pfad: str | Path, zeilen: Iterable[list[str]], sprache: str):
    """zeilen: erste mit den Ueberschriften, Zahlen aus `_zelle`."""
    trenner = ";" if sprache == "de" else ","
    text = "".join(trenner.join(_feld(f, sprache) for f in z) + "\r\n" for z in zeilen)
    inhalt = text.encode("utf-8-sig")
    _ersetze(Path(pfad), lambda ziel: ziel.write_bytes(inhalt))


def _feld(feld: str, sprache: str) -> str:
    if isinstance(feld, _Zahl):
        return feld.replace(".", ",") if sprache == "de" else feld
    if not feld:
        return ""
    # Namen wie "=1+1" aus fremden Projekten soll die Tabellenkalkulation nicht ausrechnen
    if feld.startswith(("=", "+", "-", "@", "\t", "\r")):
        feld = f"'{feld}"
    # Immer in Anfuehrungszeichen: So bleibt "a;=1+1" auch bei anderem Trennzeichen ein Feld. Das
    # Modul csv kann das nicht, weil es die Zahlen mit Komma fuer Text haelt
    return '"' + feld.replace('"', '""') + '"'


def _dateinamen(namen: Sequence[str]) -> list[str]:
    """Auf allen Systemen gueltige, verschiedene Dateinamen ohne Endung."""
    ergebnis: list[str] = []
    for name in namen:
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)[:100].strip(" .") or "_"
        if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name):
            name += "_"
        neu, nr = name, 2
        while neu.casefold() in {n.casefold() for n in ergebnis}:
            neu, nr = f"{name} ({nr})", nr + 1
        ergebnis.append(neu)
    return ergebnis
