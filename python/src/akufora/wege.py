# SPDX-License-Identifier: GPL-3.0-or-later
"""Schallwege von den Lautsprechern zu einem Hoerplatz: Auswahl, Namen und Nummern.

Reflektogramm, 3D-Ansicht und glTF-Modell nutzen dieselbe Auswahl. Mit denselben Angaben gehoert
eine Nummer deshalb ueberall zum selben Weg.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.direktschall import summenpegel
from akufora.geometrie import Raum
from akufora.karte import _dezimal
from akufora.spiegelquellen import Ankunft
from akufora.texte import uebersetze

BENANNTE_QUELLEN, BENANNTE_REFLEXIONEN = 4, 4
NAMENSLAENGE = 45


@dataclass(frozen=True, eq=False)
class Weg:
    """Direktschall (ordnung 0), Reflexion oder gebeugter Schall an einem Hoerplatz.

    nummer: 0 ohne Nummer; gleichzeitige und gleich laute Wege teilen sich eine.
    zeit_ms: nach der ersten Ankunft am Platz. pegel_db: dieses Wegs allein, in einheit.
    name: Quelle oder Flaechen in der Reihenfolge ab der Quelle, bei Beugung steht sie davor.
    punkte_m: Quelle, Reflexions- und Beugungspunkte und Hoerplatz, Form (ordnung + 2, 3).
    schluessel: Quelle, Nummern der Flaechen und ob gebeugt; bleibt, wenn sich etwas verschiebt.
    relativ: pegel_db ist der Unterschied zum Direktschall, siehe `waehle_wege`.
    """

    zeit_ms: float
    pegel_db: float
    ordnung: int
    name: str
    quelle: str
    punkte_m: np.ndarray | None
    einheit: str = "dB(A)"
    nummer: int = 0
    schluessel: tuple = ()
    relativ: bool = False


@dataclass(frozen=True, eq=False)
class Auswahl:
    """Wege im gewaehlten Zeit- und Pegelbereich; fehlen: Anzahl ausserhalb.

    bezug: Weg, dessen Pegel als 0 dB zaehlt, hier mit seinem absoluten Pegel; sonst None.
    """

    wege: list[Weg]
    beginn_s: float
    bis_ms: float
    grenzen_db: tuple[float, float]
    fehlen: int
    mit_direktschall: bool
    bezug: Weg | None = None


def waehle_wege(
    ankuenfte: Mapping[str, Sequence[Ankunft]],
    raum: Raum | None = None,
    band_hz: float | None = None,
    bis_ms: float | None = None,
    bereich_db: float = 50.0,
    anzahl: int = BENANNTE_REFLEXIONEN,
    ab_ms: float = 0.0,
    relativ: bool = False,
    leiser_db: float | None = None,
) -> Auswahl:
    """Wege aller Quellen, die staerksten mit Nummer.

    ankuenfte: je Quelle das Ergebnis von `reflektogramm`. raum: fuer die Namen der Flaechen.
    band_hz: Nennfrequenz einer Terz; ohne Angabe gilt der A-bewertete Summenpegel.
    bis_ms, bereich_db: laesst spaetere Wege weg und solche, die weit unter dem lautesten liegen.
    anzahl, ab_ms: Nummern bekommen die anzahl staerksten Reflexionen ab diesem Zeitpunkt.
    relativ: Pegel gegenueber dem Direktschall, der zuerst eintrifft. Ist er ueberall verdeckt,
        zaehlt die erste Ankunft. Auswahl und Nummern bleiben dieselben.
    leiser_db: genaue Grenze unter dem lautesten Weg; bereich_db gilt nur auf 10 dB genau, weil
        dort die Achse des Diagramms endet.
    """
    if anzahl < 0:
        raise ValueError("anzahl darf nicht negativ sein")
    if bis_ms is not None and bis_ms <= 0:
        raise ValueError("bis_ms muss größer 0 sein")
    if leiser_db is not None and leiser_db < 0:
        raise ValueError("leiser_db darf nicht negativ sein")
    alle = []
    for quelle, liste in ankuenfte.items():
        for a in liste:
            pegel = summenpegel(a.pegel_db, "A") if band_hz is None else a.pegel_db[band(band_hz)]
            if not np.isfinite(pegel):
                continue
            flaechen = [raum.flaechen[nr] for nr in a.folge] if raum else []
            name = " + ".join(filter(None, (f.name or f.material.name for f in flaechen)))
            ordnung = len(a.folge)
            if a.gebeugt:
                name = " + ".join(filter(None, (uebersetze("Beugung an Kante"), name)))
                ordnung = len(a.weg_m) - 2
            einheit = "dB(A)" if band_hz is None else "dB"
            weg = Weg(
                a.zeit_s, float(pegel), ordnung, name if ordnung else quelle, quelle,
                a.weg_m, einheit, schluessel=(quelle, tuple(a.folge), a.gebeugt),
            )  # fmt: skip
            alle.append(weg)
    if not alle:
        raise ValueError("Am Platz kommt weder Direktschall noch eine Reflexion an")
    beginn = min(w.zeit_ms for w in alle)  # noch in s
    alle = [replace(w, zeit_ms=(w.zeit_ms - beginn) * 1e3) for w in alle]
    if bis_ms is None:
        bis_ms = max(max(w.zeit_ms for w in alle) * 1.05, 10.0)
    unten, oben = pegelbereich(np.array([w.pegel_db for w in alle]), bereich_db)
    grenze = unten
    if leiser_db is not None:
        grenze = max(unten, max(w.pegel_db for w in alle) - leiser_db)
        unten = max(unten, np.floor((grenze - 2) / 10) * 10)
    sichtbar = [w for w in alle if w.zeit_ms <= bis_ms and w.pegel_db >= grenze]
    wege, bezug = _nummeriere(sichtbar, anzahl, ab_ms), None
    if relativ:
        bezug = min(alle, key=lambda w: (w.ordnung > 0, round(w.zeit_ms, 1), -w.pegel_db))
        wege = [_relativ(w, bezug) for w in wege]
        werte = [w.pegel_db for w in wege or [_relativ(bezug, bezug)]]
        unten, oben = pegelbereich(np.array(werte), np.inf)
    return Auswahl(
        wege, beginn, bis_ms, (unten, oben),
        len(alle) - len(sichtbar), any(w.ordnung == 0 for w in alle), bezug,
    )  # fmt: skip


def _relativ(weg: Weg, bezug: Weg) -> Weg:
    """Aus gerundeten Pegeln: So stimmt der Unterschied mit den angezeigten Zahlen ueberein."""
    unterschied = round(round(weg.pegel_db, 1) - round(bezug.pegel_db, 1), 1)
    return replace(weg, pegel_db=unterschied, einheit="dB", relativ=True)


def _nummeriere(wege: list[Weg], anzahl: int, ab_ms: float) -> list[Weg]:
    def gruppe(w: Weg):
        return round(w.zeit_ms, 1), round(w.pegel_db, 1), w.ordnung > 0

    gruppen = {gruppe(w) for w in wege if w.name and (w.ordnung == 0 or w.zeit_ms >= ab_ms)}
    lauteste = sorted(gruppen, key=lambda g: (-g[1], g))
    wahl = [g for g in lauteste if not g[2]][:BENANNTE_QUELLEN]
    wahl += [g for g in lauteste if g[2]][:anzahl]
    nummern = {g: nr for nr, g in enumerate(sorted(wahl), 1)}
    return [replace(w, nummer=nummern.get(gruppe(w), 0)) for w in wege]


def beschrifte_wege(wege: Sequence[Weg], direktschall: bool = False) -> dict[int, str]:
    """Je Nummer zwei Zeilen: Name, dann Zeit und Pegel.

    direktschall: setzt das Wort vor den Namen der Quelle.
    """
    gruppen: dict[int, list[Weg]] = {}
    for w in wege:
        if w.nummer:
            gruppen.setdefault(w.nummer, []).append(w)
    mehrere = len({w.quelle for w in wege}) > 1
    texte = {}
    for nr in sorted(gruppen):
        erster, namen = gruppen[nr][0], {}
        for w in gruppen[nr]:
            name = f"{w.name} ({w.quelle})" if w.ordnung and mehrere else w.name
            namen[name if len(name) <= NAMENSLAENGE else name[: NAMENSLAENGE - 1] + "…"] = None
        text = ", ".join(list(namen)[:2]) + (uebersetze(" u. a.") if len(namen) > 2 else "")
        if direktschall and erster.ordnung == 0:
            text = f"{uebersetze('Direktschall')} {text}"
        zeit, pegel = _dezimal(erster.zeit_ms, 1), _dezimal(erster.pegel_db, 1)
        if erster.relativ:  # mit Vorzeichen, sonst waere es mit einem Pegel zu verwechseln
            pegel = ("+" if erster.pegel_db > 0 else "") + pegel.replace("-", "\N{MINUS SIGN}")
        texte[nr] = f"{text}\n{zeit} ms, {pegel} {erster.einheit}"
    return texte


def gleiche_ankunft(wege: Sequence[Weg], weg: Weg) -> list[Weg]:
    """Alle Wege, die im Reflektogramm am selben Punkt liegen wie weg, auch weg selbst."""

    def ort(w: Weg):
        return round(w.zeit_ms, 1), round(w.pegel_db, 1)

    return [w for w in wege if ort(w) == ort(weg)]


def beschreibe(wege: Sequence[Weg], gewaehlt: Collection[tuple]) -> str:
    """Name, Zeit und Pegel der Wege mit diesen Schluesseln, wie in `beschrifte_wege`."""
    marken = [replace(w, nummer=int(w.schluessel in gewaehlt)) for w in wege]
    return beschrifte_wege(marken, direktschall=True).get(1, "")


def pegelbereich(pegel: np.ndarray, hoechstens_db: float) -> tuple[float, float]:
    """Auf 10 dB gerundet, mit etwas Platz ueber dem hoechsten Wert."""
    oben = np.ceil((pegel.max() + 4) / 10) * 10
    return max(np.floor((pegel.min() - 2) / 10) * 10, oben - hoechstens_db), oben


def band(band_hz: float) -> int:
    """Nummer einer Terz nach ihrer Nennfrequenz."""
    if band_hz not in TERZ_MITTENFREQUENZEN:
        raise ValueError(f"{band_hz} Hz ist keine Nennfrequenz einer Terz von 20 Hz bis 10 kHz")
    return TERZ_MITTENFREQUENZEN.index(band_hz)
