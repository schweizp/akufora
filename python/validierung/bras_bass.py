# SPDX-License-Identifier: GPL-3.0-or-later
"""FDTD im Bassbereich gegen die Messung im Seminarraum BRAS CR2 (50 bis 250 Hz).

Aufruf: python validierung/bras_bass.py [initial|fitted] [Punkte je Wellenlaenge] [gemeinsam]

Daten und Umgebungsvariable wie in bras.py. Je Terz eine Rechnung mit dem Absorptionsgrad dieser
Terz; mit "gemeinsam" eine Rechnung fuer alle Terzen, deren Waende dem Absorptionsgrad ueber der
Frequenz folgen (eine je Hoehe der Quelle). Quelle ist bis 177 Hz (Uebergangsfrequenz) der
Subwoofer der Dodekaederquelle, darueber die Mitteltoneinheit. Unter 50 Hz hat die Messung zu
wenig Stoerabstand. Die Punkte je Wellenlaenge gelten bei 250 Hz.
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import bras
import numpy as np

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen
from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Material, Polygon, Raum
from raumakustik.kennwerte import kennwerte
from raumakustik.messung import kurve_aus_impulsantworten

SZENE = bras.CR2
BAENDER = range(4, 12)  # 50 bis 250 Hz
SUBWOOFER_Z_M = 0.46
UEBERGANG_HZ = 177.0
DAUER_S = 3.0
STUETZEN = 48  # Frequenzen je Terz fuer Pegel und Frequenzgang


def frequenzen(band: int) -> np.ndarray:
    unten, oben = bandgrenzen(exakte_mittenfrequenzen()[band])
    return unten + (oben - unten) * (np.arange(STUETZEN) + 0.5) / STUETZEN


def raum_fuer_band(ordner, satz: str, band: int, faktor: float = 1.0) -> Raum:
    """Raummodell mit dem Absorptionsgrad eines Bandes, mal `faktor`."""
    raum = bras.raum(ordner, SZENE, satz)
    stoffe = {
        f.material.name: Material(
            f.material.name, min(1.0, faktor * float(f.material.absorptionsgrad[band]))
        )
        for f in raum.flaechen
    }
    return Raum([Polygon(f.ecken_m, stoffe[f.material.name], f.name) for f in raum.flaechen])


def _ein_fall(aufgabe) -> tuple[np.ndarray, np.ndarray]:
    """T20 in s (5,) und Betrag der Uebertragungsfunktion (5, STUETZEN) fuer Quelle und Band."""
    ordner, satz, punkte_je_wellenlaenge, quelle, band, faktor = aufgabe
    x, y, z = SZENE.quellen_m[quelle]
    if exakte_mittenfrequenzen()[band] < UEBERGANG_HZ:
        z = SUBWOOFER_Z_M
    antwort = wellenantwort(
        (x, y, z), SZENE.punkte_m, raum_fuer_band(ordner, satz, band, faktor), DAUER_S, 250.0,
        punkte_je_wellenlaenge, SZENE.luft, kerne=1,
    )  # fmt: skip
    kurve = kurve_aus_impulsantworten(antwort.druck, 1 / antwort.zeitschritt_s)
    return kennwerte(kurve).t20_s[:, band], np.abs(antwort.uebertragung(frequenzen(band)))


def simulation(ordner, satz, punkte_je_wellenlaenge=14.0, baender=BAENDER, faktor=1.0, prozesse=8):
    """T20 (10, B) und Betrag der Uebertragungsfunktion (10, B, STUETZEN), erst Quelle 1."""
    aufgaben = [
        (ordner, satz, punkte_je_wellenlaenge, q, b, faktor) for q in (0, 1) for b in baender
    ]
    with ProcessPoolExecutor(prozesse) as pool:
        t20, betrag = zip(*pool.map(_ein_fall, aufgaben), strict=True)
    n = len(baender)
    t20 = np.concatenate([np.stack(t20[:n], axis=1), np.stack(t20[n:], axis=1)])
    return t20, np.concatenate([np.stack(betrag[:n], axis=1), np.stack(betrag[n:], axis=1)])


def _gemeinsam(aufgabe) -> tuple[np.ndarray, np.ndarray]:
    """T20 (5, B) und Betrag (5, B, STUETZEN) aller Baender aus einer Rechnung."""
    ordner, satz, punkte_je_wellenlaenge, quelle, baender = aufgabe
    x, y, z = SZENE.quellen_m[quelle]
    if exakte_mittenfrequenzen()[baender[0]] < UEBERGANG_HZ:
        z = SUBWOOFER_Z_M
    antwort = wellenantwort(
        (x, y, z), SZENE.punkte_m, bras.raum(ordner, SZENE, satz), DAUER_S, 250.0,
        punkte_je_wellenlaenge, SZENE.luft, kerne=1,
    )  # fmt: skip
    kurve = kurve_aus_impulsantworten(antwort.druck, 1 / antwort.zeitschritt_s)
    betrag = [np.abs(antwort.uebertragung(frequenzen(b))) for b in baender]
    return kennwerte(kurve).t20_s[:, baender], np.stack(betrag, axis=1)


def simulation_gemeinsam(ordner, satz, punkte_je_wellenlaenge=14.0):
    """Wie `simulation`, mit frequenzabhaengigen Waenden statt einer Rechnung je Terz."""
    tief = [b for b in BAENDER if exakte_mittenfrequenzen()[b] < UEBERGANG_HZ]
    hoch = [b for b in BAENDER if b not in tief]
    aufgaben = [(ordner, satz, punkte_je_wellenlaenge, q, b) for q in (0, 1) for b in (tief, hoch)]
    with ProcessPoolExecutor(4) as pool:
        teile = list(pool.map(_gemeinsam, aufgaben))
    return tuple(
        np.concatenate([np.concatenate([teile[i][n], teile[i + 1][n]], axis=1) for i in (0, 2)])
        for n in (0, 1)
    )


def messung(ordner, baender=BAENDER):
    """Wie `simulation`; der Betrag enthaelt zusaetzlich den Frequenzgang der Quelle."""
    abtastrate, h = bras.impulsantworten(ordner, SZENE)
    t20 = kennwerte(kurve_aus_impulsantworten(h, abtastrate)).t20_s[:, list(baender)]
    zeit = np.arange(h.shape[1]) / abtastrate
    f = np.concatenate([frequenzen(b) for b in baender])
    betrag = np.abs(h @ np.exp(-2j * np.pi * np.outer(zeit, f)))
    return t20, betrag.reshape(len(h), len(baender), STUETZEN)


def pegelabweichung_db(betrag: np.ndarray) -> np.ndarray:
    """Terzpegel je Position relativ zum Mittel aller Positionen; der Quellpegel faellt heraus."""
    pegel = 10 * np.log10(np.mean(betrag**2, axis=2))
    return pegel - pegel.mean(axis=0)


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    satz = sys.argv[1] if len(sys.argv) > 1 else "initial"
    aufloesung = float(sys.argv[2]) if len(sys.argv) > 2 else 14.0
    gemeinsam = "gemeinsam" in sys.argv[3:]
    rechne = simulation_gemeinsam if gemeinsam else simulation
    (t_mess, h_mess), (t_sim, h_sim) = messung(ordner), rechne(ordner, satz, aufloesung)
    p_mess, p_sim = pegelabweichung_db(h_mess), pegelabweichung_db(h_sim)
    print(f"BRAS CR2, FDTD, Materialsatz {satz}, {aufloesung:g} Punkte je Wellenlaenge")
    print("  Waende: " + ("frequenzabhaengig" if gemeinsam else "je Terz eine Rechnung"))
    print("  f/Hz | T20/s Mess.  Sim. | Pegel je Position: Streuung Mess. Sim., Fehler/dB, Korr.")
    for i, b in enumerate(BAENDER):
        fehler = np.sqrt(np.mean((p_sim[:, i] - p_mess[:, i]) ** 2))
        korrelation = np.corrcoef(p_sim[:, i], p_mess[:, i])[0, 1]
        print(
            f"{exakte_mittenfrequenzen()[b]:6.0f} |      {np.nanmean(t_mess[:, i]):5.2f} "
            f"{np.nanmean(t_sim[:, i]):5.2f} |     {p_mess[:, i].std():5.2f} "
            f"{p_sim[:, i].std():5.2f} {fehler:5.2f} {korrelation:5.2f}"
        )
    abweichung = 100 * (np.nanmean(t_sim, axis=0) / np.nanmean(t_mess, axis=0) - 1)
    print(f"T20 im Mittel {abweichung.mean():+.1f} %, Betrag {abs(abweichung).mean():.1f} %")


if __name__ == "__main__":
    main()
