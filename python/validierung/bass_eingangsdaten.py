# SPDX-License-Identifier: GPL-3.0-or-later
"""Welche Eingangsdaten bestimmen im Bass den Fehler? Jede Angabe wird einzeln veraendert.

Aufruf: python validierung/bass_eingangsdaten.py [CR2|saal] (CR2 gut 1 Minute, saal rund 5)

CR2: Seminarraum aus BRAS (Daten wie in bras.py, Materialsatz "fitted"), 50 bis 160 Hz, auch gegen
die Messung. saal: Saal aus fdtd_aufwand.py mit 1.500 m3, 50 bis 125 Hz, ohne Messung. Je 2 Quellen
und 5 Mikrofone. Ausgegeben wird die Aenderung gegenueber der unveraenderten Rechnung:

- T20: Mittel der 10 Positionen, als Mittel und als Effektivwert ueber die Terzen in %
- C80 und Terzpegel: Effektivwert ueber Positionen und Terzen in dB

"Gitter" aendert nur die Maschenweite um 1 %: Was nicht groesser ist, ist Rechenungenauigkeit.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import bras
import bras_bass
import numpy as np
from bras_wand import DECKE
from fdtd_aufwand import saal

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Material, Raum, Schwinger
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.messung import kurve_aus_impulsantworten

PUNKTE_JE_WELLENLAENGE = 12.0  # bei der hoechsten Frequenz
MIKROFON_M = (0.1, 0.25)  # Versatz der Mikrofone, je Achse in beide Richtungen
SAAL_QUELLEN = ((2.5, 6.5, 1.45), (2.2, 11.0, 1.45))  # Subwoofer auf der 1 m hohen Buehne
SAAL_PUNKTE = ((8, 5, 1.2), (8, 11.5, 1.2), (11, 7.3, 1.2), (13, 11, 1.2), (14.2, 6, 1.2))


def grundfall(name: str):
    """Raum, Quellen, Punkte, Luft, Nummern der Terzen, Dauer in s."""
    if name == "saal":
        return saal(1500), SAAL_QUELLEN, SAAL_PUNKTE, Luft(), range(4, 9), 2.5
    raum = bras.raum(bras.datenordner(), bras.CR2, "fitted")
    quellen = tuple((x, y, bras_bass.SUBWOOFER_Z_M) for x, y, _ in bras.CR2.quellen_m)
    return raum, quellen, bras.CR2.punkte_m, bras.CR2.luft, range(4, 10), 2.0


def mit_material(raum: Raum, aendere) -> Raum:
    return Raum([replace(f, material=aendere(f.material)) for f in raum.flaechen])


def mal(faktor: float, nur: str | None = None):
    def aendere(m: Material) -> Material:
        if nur not in (None, m.name):
            return m
        return replace(m, absorptionsgrad=tuple(np.minimum(je_terz(m) * faktor, 1.0)))

    return aendere


def je_terz(m: Material) -> np.ndarray:
    return np.broadcast_to(np.asarray(m.absorptionsgrad, dtype=float), 28)


def gleichmaessig(raum: Raum) -> Raum:
    """Alle Flaechen mit demselben Absorptionsgrad, gesamte Absorption nach Sabine gleich."""
    flaeche = np.array([f.flaeche_m2 for f in raum.flaechen])
    alpha = flaeche @ np.array([je_terz(f.material) for f in raum.flaechen]) / flaeche.sum()
    return mit_material(raum, lambda m: replace(m, absorptionsgrad=tuple(alpha)))


def faelle(name: str) -> dict:
    """Je Fall die Abweichung vom Grundfall: raum, versatz_m der Quelle, luft oder gitter."""
    raum, _, _, luft, _, _ = grundfall(name)
    ergebnis = {"Grundfall": {}, "Gitter 1 % feiner": {"gitter": 1.01}}
    for stoff in dict.fromkeys(f.material.name for f in raum.flaechen):
        kurz = stoff.removeprefix("mat_CR2_")
        ergebnis[f"Absorption {kurz} +30 %"] = {"raum": mit_material(raum, mal(1.3, stoff))}
    ergebnis["Absorption alle +30 %"] = {"raum": mit_material(raum, mal(1.3))}
    ergebnis["Absorption alle -23 %"] = {"raum": mit_material(raum, mal(1 / 1.3))}
    ergebnis["Absorption gleich verteilt"] = {"raum": gleichmaessig(raum)}
    for achse in range(3):
        mass = np.where(np.arange(3) == achse, 1.01, 1.0)
        groesser = Raum([replace(f, ecken_m=f.ecken_m * mass) for f in raum.flaechen])
        ergebnis[f"Mass {'xyz'[achse]} +1 %"] = {"raum": groesser}
    waermer = replace(luft, temperatur_c=luft.temperatur_c + 3)
    ergebnis["Luft +3 Grad"] = {"luft": waermer}
    for achse in range(3):
        versatz = 0.1 * (np.arange(3) == achse)
        ergebnis[f"Quelle {'xyz'[achse]} +10 cm"] = {"versatz_m": versatz}
    if name == "CR2":
        # Annahme wie in bras_wand.py, BRAS nennt keinen Aufbau
        weich = Schwinger(20, 30, 100)
        ergebnis["Decke schwingt (20 kg/m2)"] = {
            "raum": mit_material(
                raum, lambda m: replace(m, schwinger=weich) if m.name == DECKE else m
            )
        }
    return ergebnis


def rechne(aufgabe) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """T20 in s, C80 in dB und Terzpegel in dB, je (Punkte, Terzen), fuer Fall und Quelle."""
    name, fall, quelle = aufgabe
    raum, quellen, punkte, luft, baender, dauer_s = grundfall(name)
    anders = faelle(name)[fall]
    punkte = np.array(punkte)
    if fall == "Grundfall":  # dazu die verschobenen Mikrofone
        achsen = np.concatenate([np.eye(3), -np.eye(3)])
        punkte = np.concatenate([punkte] + [punkte + m * a for m in MIKROFON_M for a in achsen])
    # Gleiches Gitter in allen Faellen mit denselben Massen
    f_max = 180.0 if name == "CR2" else 142.0
    aufloesung = PUNKTE_JE_WELLENLAENGE * anders.get("gitter", 1.0)
    antwort = wellenantwort(
        np.array(quellen[quelle]) + anders.get("versatz_m", 0), punkte, anders.get("raum", raum),
        dauer_s, f_max, aufloesung, anders.get("luft", luft), kerne=1,
    )  # fmt: skip
    werte = kennwerte(kurve_aus_impulsantworten(antwort.druck, 1 / antwort.zeitschritt_s))
    betrag = np.stack(
        [np.abs(antwort.uebertragung(bras_bass.frequenzen(b))) for b in baender], axis=1
    )
    pegel = 10 * np.log10(np.mean(betrag**2, axis=2))
    return werte.t20_s[:, list(baender)], werte.c80_db[:, list(baender)], pegel


def aenderung(fall, grund) -> list[float]:
    (t, c80, pegel), (t0, c0, p0) = fall, grund
    dt = 100 * (np.nanmean(t, axis=0) / np.nanmean(t0, axis=0) - 1)
    return [dt.mean(), effektiv(dt), effektiv(c80 - c0), effektiv(pegel - p0)]


def effektiv(x) -> float:
    return float(np.sqrt(np.nanmean(np.square(x))))


def gegen_messung(name: str, alle: dict, baender):
    t_mess, h_mess = bras_bass.messung(bras.datenordner(), baender)
    p_mess = bras_bass.pegelabweichung_db(h_mess)
    print(
        "\nGegen die Messung: T20 je Terz in %, Mittel; Pegel je Position: Fehler/dB, Korrelation"
    )
    print(f"{'':28}" + " ".join(f"{exakte_mittenfrequenzen()[b]:5.0f}" for b in baender))
    for fall, (t, _, pegel) in alle.items():
        dt = 100 * (np.nanmean(t, axis=0) / np.nanmean(t_mess, axis=0) - 1)
        p = pegel - pegel.mean(axis=0)
        r = np.mean([np.corrcoef(a, b)[0, 1] for a, b in zip(p.T, p_mess.T, strict=True)])
        print(f"{fall:28}" + " ".join(f"{x:+5.0f}" for x in dt)
              + f" | {dt.mean():+5.1f} | {effektiv(p - p_mess):4.2f} {r:5.2f}")  # fmt: skip


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "saal"
    if name == "CR2" and bras.datenordner() is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    raum, _, punkte, _, baender, _ = grundfall(name)
    namen = list(faelle(name))
    with ProcessPoolExecutor(8) as pool:
        teile = list(pool.map(rechne, [(name, fall, q) for fall in namen for q in (0, 1)]))
    roh = {
        fall: [np.stack(paar) for paar in zip(*teile[2 * i : 2 * i + 2], strict=True)]
        for i, fall in enumerate(namen)
    }  # je Groesse (Quellen, Punkte, Terzen)
    n = len(punkte)
    alle = {k: [x[:, :n].reshape(2 * n, -1) for x in v] for k, v in roh.items()}
    grund = alle["Grundfall"]
    print(f"{name}: {raum.volumen_m3:.0f} m3")
    print(
        "  Grundfall T20/s je Terz: " + " ".join(f"{t:.2f}" for t in np.nanmean(grund[0], axis=0))
    )
    print(f"{'Aenderung':28} T20 Mittel/%  T20 eff./%  C80 eff./dB  Pegel eff./dB")

    def zeile(fall, werte):
        print(f"{fall:28} {werte[0]:+12.1f} {werte[1]:11.1f} {werte[2]:12.2f} {werte[3]:14.2f}")

    for fall in namen[1:]:
        zeile(fall, aenderung(alle[fall], grund))
    for i, m in enumerate(MIKROFON_M):
        for j, achse in enumerate(("waagrecht", "Hoehe")):
            werte = []
            for a in ((0, 1, 3, 4), (2, 5))[j]:
                von = n * (1 + 6 * i + a)
                versetzt = [x[:, von : von + n].reshape(2 * n, -1) for x in roh["Grundfall"]]
                werte.append(aenderung(versetzt, grund))
            eff = np.sqrt(np.mean(np.square(werte), axis=0))
            zeile(f"Mikrofone {achse} {100 * m:.0f} cm", [np.mean(werte, axis=0)[0], *eff[1:]])
    if name == "CR2":
        # MP2 stand nach dem Direktschall rund 25 cm naeher an Quelle 1 (bras_masse.py): -y
        mp2 = n * (1 + 6 * 1 + 4) + 1
        ersatz = [x[:, :n].copy() for x in roh["Grundfall"]]
        for neu, x in zip(ersatz, roh["Grundfall"], strict=True):
            neu[:, 1] = x[:, mp2]
        alle["MP2 25 cm versetzt"] = [x.reshape(2 * n, -1) for x in ersatz]
        gegen_messung(name, alle, baender)


if __name__ == "__main__":
    main()
