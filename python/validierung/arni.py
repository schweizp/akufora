# SPDX-License-Identifier: GPL-3.0-or-later
"""Kalibrierung an zwei Zustaenden des Messraums Arni, Vorhersage der uebrigen.

Aufruf: RAUMAKUSTIK_DATEN=<Ordner> python validierung/arni.py (rund 17 Minuten, wegen
der Flatterechos sind viele Strahlen noetig; vorher arni_laden.py)

Arni (Aalto-Universitaet, 8,9 x 6,3 x 3,6 m) hat 55 Elemente an Waenden und Decke, deren Front
sich oeffnen (schluckend) und schliessen (schallhart) laesst. Angepasst wird an "alle zu" und "alle
offen"; geprueft an 40 anderen Zustaenden. Startwerte: Tabelle 1 in Prawda u. a., "Evaluation of
reverberation time models with variable acoustics", SMC 2020, unter 250 Hz deren Wert bei 250 Hz.
Masse der Elemente aus dem Aufsatz der Akustiikkapaeivaet 2021, Lagen aus Arni_layout.jpg.
"""

import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import arni_laden
import numpy as np
from scipy.io import wavfile

from raumakustik.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from raumakustik.baukasten import Saal, rechteck
from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, Raum
from raumakustik.kalibrierung import kalibriere, mit_materialien, nachhallzeit_gerechnet_s
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.materialien import STREUGRAD_GLATT
from raumakustik.messung import kurve_aus_impulsantworten
from raumakustik.statistik import nachhallzeit_eyring

LAENGE_M, BREITE_M, HOEHE_M = 8.9, 6.3, 3.6
ELEMENT_M, TIEFE_M, ELEMENTHOEHE_M = 0.6, 0.4, 2.4
QUELLE_M = (2.40, 1.80, 1.43)
MIKROFONE_M = (
    (7.15, 2.00, 1.35), (6.90, 4.81, 1.39), (4.45, 3.80, 1.44), (1.30, 3.15, 1.54),
    (3.81, 1.45, 1.54),
)  # fmt: skip
LUFT = Luft(temperatur_c=21.0, feuchte_prozent=40.0)  # Annahme, der Datensatz nennt keine Werte
ANPASSUNG = (0, 1)  # alle zu, alle offen
OKTAVEN_HZ = (250, 500, 1000, 2000, 4000, 8000)
STARTWERTE = {
    "Element offen": ((0.86, 0.77, 0.66, 0.45, 0.38, 0.42), STREUGRAD_GLATT),
    "Element zu": ((0.09, 0.05, 0.05, 0.04, 0.02, 0.03), STREUGRAD_GLATT),
    "Huelle": ((0.02, 0.03, 0.03, 0.04, 0.05, 0.05), STREUGRAD_GLATT),
}  # Absorptionsgrad je Oktave; Streugrad: Vorgabe des Programms fuer glatte Flaechen
BAENDER = range(4, 27)  # 50 Hz bis 8 kHz
BASS = range(4, 11)  # 50 bis 200 Hz: FDTD


def materialien() -> dict[str, Material]:
    f = np.log(exakte_mittenfrequenzen())
    return {
        name: Material(name, tuple(np.interp(f, np.log(OKTAVEN_HZ), alpha).tolist()), streu)
        for name, (alpha, streu) in STARTWERTE.items()
    }


def raum(offen: tuple[bool, ...]) -> Raum:
    """Raum mit den Elementen als Koerpern; offen je Element 1 bis 55."""
    stoffe = materialien()
    huelle = stoffe["Huelle"]
    saal = Saal(
        rechteck(0, 0, LAENGE_M, BREITE_M), HOEHE_M, boden=huelle, waende=huelle, decke=huelle
    )

    def front(nummer):
        return stoffe["Element offen" if offen[nummer - 1] else "Element zu"]

    e, t = ELEMENT_M, TIEFE_M
    # Name: Ecke x, y, Laenge, Breite, Unterkante, Wand der Front, Nummern laengs dieser Wand
    reihen = {
        "Sued": (0.61, 0, 8 * e, t, 0, 3, range(9, 17)),
        "West": (0, 0.75, t, 8 * e, 0, 2, range(17, 25)),
        "Ost": (LAENGE_M - t, 0.75, t, 8 * e, 0, 4, range(1, 9)),
        "Nord links": (0.60, BREITE_M - t, 6 * e, t, 0.63, 1, range(25, 31)),
        "Nord rechts": (5.03, BREITE_M - t, 5 * e, t, 0.63, 1, range(31, 36)),
    }
    for name, (x, y, laenge, breite, unten, wand, nummern) in reihen.items():
        grundriss = rechteck(x, y, laenge, breite)
        saal.koerper(name, grundriss, unten, unten + ELEMENTHOEHE_M, huelle)
        for i, nummer in enumerate(nummern):
            saal.wandfeld(
                f"Element {nummer}", wand, i * e, (i + 1) * e, 0, ELEMENTHOEHE_M,
                front(nummer), name,
            )  # fmt: skip
    # Je Haelfte der Decke: zwei Reihen zu vier, links und rechts davon ein einzelnes Element
    decke = {
        "Decke links": (0.444, ((47,), (46, 45, 44, 43), (48, 49, 50, 51), (42,))),
        "Decke rechts": (4.852, ((41,), (40, 39, 38, 37), (52, 53, 54, 55), (36,))),
    }
    y0, h = 0.946, ELEMENTHOEHE_M
    for name, (x0, (links, suedlich, noerdlich, rechts)) in decke.items():
        lagen = {links[0]: (x0, y0 + h / 2), rechts[0]: (x0 + 5 * e, y0 + h / 2)}
        for i in range(4):
            lagen[suedlich[i]] = (x0 + (i + 1) * e, y0)
            lagen[noerdlich[i]] = (x0 + (i + 1) * e, y0 + h)
        for nummer, (x, y) in lagen.items():
            koerper = f"{name} {nummer}"
            saal.koerper(koerper, rechteck(x, y, e, h), HOEHE_M - t, HOEHE_M, huelle)
            saal.bodenfeld(
                f"Element {nummer}", rechteck(x, y, e, h), front(nummer), koerper, "Unterseite"
            )
    return saal.raum()


def messung_s(ordner, zustand: int, offen: tuple[bool, ...]) -> np.ndarray:
    """T20 je Terz, Mittel der Mikrofone; nan, wo weniger als drei auswertbar sind."""
    werte = []
    for mikrofon in arni_laden.MIKROFONE:
        with warnings.catch_warnings():  # Zusatzangaben in der WAV-Datei
            warnings.simplefilter("ignore", wavfile.WavFileWarning)
            rate, h = wavfile.read(ordner / arni_laden.dateiname(zustand, offen, mikrofon))
        werte.append(kennwerte(kurve_aus_impulsantworten([h], rate)).t20_s[0])
    t = np.array(werte)
    gueltig = np.isfinite(t).sum(axis=0) >= 3
    ergebnis = np.full(t.shape[1], np.nan)
    ergebnis[gueltig] = np.nanmean(t[:, gueltig], axis=0)
    aussen = np.setdiff1d(np.arange(len(ergebnis)), BAENDER)
    ergebnis[aussen] = np.nan
    return ergebnis


def rechne(raum: Raum, dauer_s: float, baender, kerne: int = 1) -> np.ndarray:
    return nachhallzeit_gerechnet_s(
        raum,
        [Quelle(QUELLE_M, 94.0)],
        MIKROFONE_M,
        dauer_s,
        baender,
        LUFT,
        radius_m=0.4,
        kerne=kerne,
    )


def eyring(raum: Raum, dauer_s: float, baender, kerne: int = 1) -> np.ndarray:
    flaechen = [f.flaeche_m2 for f in raum.flaechen]
    alpha = np.array([f.material.absorptionsgrad for f in raum.flaechen])
    luft = 4 * raum.volumen_m3 * LUFT.daempfung_db_m(exakte_mittenfrequenzen()) / 4.343
    t = [nachhallzeit_eyring(raum.volumen_m3, flaechen, alpha[:, b]) for b in range(28)]
    return 1 / (1 / np.array(t) + luft / (0.161 * raum.volumen_m3))


def main():
    ordner = arni_laden.ordner()
    if ordner is None or not (ordner / "combinations_setup.csv").exists():
        sys.exit("Arni-Daten fehlen, siehe arni_laden.py (RAUMAKUSTIK_DATEN)")
    alle = arni_laden.zustaende(ordner)
    wahl = arni_laden.auswahl(alle)
    gemessen = {k: messung_s(ordner, k, alle[k]) for k in wahl}
    print("Terz/Hz       " + " ".join(f"{TERZ_MITTENFREQUENZEN[b]:5.0f}" for b in BAENDER))

    def zeile(name, werte, form="5.2f"):
        print(f"{name:14}" + " ".join(f"{werte[b]:{form}}" for b in BAENDER))

    zeile("alle zu/s", gemessen[0])
    zeile("alle offen/s", gemessen[1])
    if "messung" in sys.argv:
        for k in wahl[2:]:
            zeile(f"{k} ({55 - sum(alle[k])} zu)", gemessen[k])
        return
    beginn = time.perf_counter()
    raeume = {k: raum(alle[k]) for k in wahl}
    print(f"Raum: {raeume[0].volumen_m3:.0f} m3, Modelle nach {time.perf_counter() - beginn:.0f} s")
    paare = [(raeume[k], gemessen[k]) for k in ANPASSUNG]
    pruefung = [k for k in wahl if k not in ANPASSUNG]
    soll = np.array([gemessen[k] for k in pruefung])[:, BAENDER]
    dauer_s = 2 * np.nanmax(gemessen[0])
    # Nur Ost- und Westwand oder nur Sued- und Nordwand ganz geschlossen, Decke offen
    flattern = np.array([k in (8, 15) for k in pruefung])
    with ProcessPoolExecutor(8) as pool:
        for name, funktion in (("Simulation", rechne), ("Eyring", eyring)):
            stand = kalibriere(paare, [], [], LUFT, rechne=partial(funktion, kerne=4), pool=pool)
            print(f"\n{name}: {stand.runden} Runden, {time.perf_counter() - beginn:.0f} s")
            for art, tabelle in (("vorher", stand.vorher_s), ("nachher", stand.nachher_s)):
                for z, zustand in enumerate(("zu", "offen")):
                    zeile(f"{art} {zustand}/%", 100 * (tabelle[z] / gemessen[z] - 1), "+5.0f")
            for stoff, m in stand.materialien.items():
                zeile(f"a {stoff}"[:14], m.absorptionsgrad)
            for art, stoffe in (("Tabelle", {}), ("kalibriert", stand.materialien)):
                umbauten = [mit_materialien(raeume[k], stoffe) for k in pruefung]
                n = len(umbauten)
                ist = np.array(
                    list(pool.map(funktion, umbauten, [dauer_s] * n, [list(BAENDER)] * n))
                )[:, BAENDER]
                fehler = np.full((3, 28), np.nan)
                abweichung = 100 * (ist / soll - 1)
                fehler[0, BAENDER] = np.nanmean(abweichung, axis=0)
                fehler[1, BAENDER] = np.sqrt(np.nanmean(abweichung**2, axis=0))
                fehler[2, BAENDER] = np.nanmedian(np.abs(abweichung), axis=0)
                print(f"{art}, Fehler von T20 in {n} anderen Zustaenden in %")
                for x, zeilenname in zip(fehler, ("Mittel", "Effektivwert", "Median"), strict=True):
                    zeile(f"  {zeilenname}", x, "5.0f")
                for bereich, von, bis in (
                    ("50-200", 0, 7),
                    ("250-1250", 7, 15),
                    ("ab 1600", 15, 23),
                ):
                    x = np.abs(abweichung[:, von:bis])
                    print(f"  {bereich} Hz: Median {np.nanmedian(x):.0f} %, unter 10 %: "
                          f"{100 * np.mean(x[np.isfinite(x)] < 10):.0f} %")  # fmt: skip
                for k, x in zip(np.array(pruefung)[flattern], ist[flattern], strict=True):
                    werte = np.full(28, np.nan)
                    werte[BAENDER] = x
                    zeile(f"  {k} gemessen", gemessen[k])
                    zeile(f"  {k} gerechnet", werte)


if __name__ == "__main__":
    main()
