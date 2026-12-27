# SPDX-License-Identifier: GPL-3.0-or-later
"""Absorptionsgrade fuer den Bass aus gemessener Nachhallzeit: Raummoden statt Eyring.

Aufruf: python validierung/bass_absorption.py [quader|CR2|arni [Wege]]
(AKUFORA_DATEN fuer CR2 und arni) Wege: Tabelle, Eyring, Moden, FDTD; ohne Angabe Eyring und Moden

Nach Eyring zurueckgerechnete Absorptionsgrade sind fuer die Wellenrechnung zu niedrig, weil Moden,
die an einer Wand nur entlanglaufen, dort halb so viel Energie verlieren. `nachhallzeit_moden`
schaetzt das ohne FDTD aus den Moden eines Quaders mit den aeusseren Massen des Raums.

quader: Schaetzung gegen die exakte Loesung aus quadermoden.py
CR2: an die gemessene T20 angepasst (Eyring und Moden), dann mit der FDTD gerechnet
arni: an zwei Zustaende angepasst (Eyring, Moden, FDTD), 40 andere mit der FDTD vorhergesagt
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np

from akufora.baender import bandgrenzen, exakte_mittenfrequenzen
from akufora.fdtd import admittanz_aus_absorption
from akufora.geometrie import Raum
from akufora.luft import Luft
from akufora.statistik import nachhallzeit_eyring

BAENDER = range(4, 11)  # 50 bis 200 Hz
MODEN_MIN = 5  # sonst zaehlen die naechsten Moden ausserhalb der Terz mit


def nachhallzeit_moden(raum: Raum, baender, luft: Luft | None = None) -> np.ndarray:
    """T20 je Terz in s (28,), sonst nan: Mittel ueber alle Orte, ohne Luftdaempfung.

    Quader mit den aeusseren Massen des Raums. Jede seiner sechs Waende bekommt die Summe aus
    Flaeche mal Admittanz der Flaechen, die in ihre Richtung zeigen (schraege anteilig nach dem
    Quadrat der Normalen), gleichmaessig verteilt. Die gedaempften Moden sind dafuer genau
    geloest; genaehert ist die gleich starke Anregung aller Moden.
    """
    luft = luft or Luft()
    c = luft.schallgeschwindigkeit_m_s
    masse = np.ptp(np.concatenate([f.ecken_m for f in raum.flaechen]), axis=0)
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    normale = np.array([f.normale for f in raum.flaechen])
    # (Flaechen, 2 Enden, 3 Achsen), bezogen auf Wand und Volumen des Quaders
    anteil = np.stack([np.where(normale < 0, normale**2, 0), np.where(normale > 0, normale**2, 0)])
    anteil = anteil.transpose(1, 0, 2) * np.array([f.flaeche_m2 for f in raum.flaechen])[
        :, None, None
    ] * masse / abs(raum.volumen_m3)  # fmt: skip
    ergebnis = np.full(28, np.nan)
    for b in baender:
        stoffe = {id(p.material): p.material for p in raum.flaechen}
        admittanz = {
            i: admittanz_aus_absorption(float(np.broadcast_to(m.absorptionsgrad, 28)[b]))
            for i, m in stoffe.items()
        }
        waende = np.tensordot([admittanz[id(p.material)] for p in raum.flaechen], anteil, 1)
        mitte = np.sqrt(unten[b] * oben[b])
        k = 2 * np.pi * mitte / c
        x, y, z = (
            _eigenwerte(masse[i], k, waende[:, i], int(1.5 * k * masse[i] / np.pi) + 3)
            for i in range(3)
        )
        wellenzahl = np.sqrt((x[:, None, None] + y[:, None] + z).ravel())
        f = c / (2 * np.pi) * wellenzahl.real
        drin = (f >= unten[b]) & (f < oben[b])
        if drin.sum() < MODEN_MIN:
            drin = np.argsort(np.abs(np.log(np.maximum(f, 1e-3) / mitte)))[:MODEN_MIN]
        ergebnis[b] = _t20(2 * c * np.abs(wellenzahl[drin].imag))
    return ergebnis


def _eigenwerte(laenge_m: float, k: float, admittanzen, anzahl: int) -> np.ndarray:
    """Quadrate der Wellenzahlen zwischen zwei Waenden, wie quadermoden._eine_richtung.

    Von harten Waenden aus in Schritten zur gesuchten Admittanz, damit jede Mode ihre bleibt.
    """
    n = np.arange(anzahl)
    kappa = n * np.pi / laenge_m + 0j
    for stufe in np.linspace(0, 1, 21)[1:]:
        a, b = (1j * k * y * stufe for y in admittanzen)
        if stufe < 0.06:
            kappa = np.sqrt(kappa**2 + (a + b) * np.where(n == 0, 1, 2) / laenge_m)
        for _ in range(12):
            s, co = np.sin(kappa * laenge_m), np.cos(kappa * laenge_m)
            rest = (kappa**2 - a * b) * s - (a + b) * kappa * co
            steigung = (2 * kappa + (a + b) * kappa * laenge_m) * s
            steigung += ((kappa**2 - a * b) * laenge_m - (a + b)) * co
            kappa = kappa - rest / steigung
    return kappa**2


def _t20(rate: np.ndarray) -> float:
    """T20 der Summe gleich starker, verschieden schnell abklingender Moden."""
    t = np.linspace(0, 30 * np.log(10) / 10 / rate.min(), 2000)
    rest = np.exp(-np.outer(t, rate)) @ (1 / rate)
    pegel = 10 * np.log10(rest / rest[0])
    bereich = (pegel <= -5) & (pegel >= -25)
    return -60 / np.polyfit(t[bereich], pegel[bereich], 1)[0]


def moden(raum: Raum, dauer_s: float, baender, luft: Luft) -> np.ndarray:
    return nachhallzeit_moden(raum, baender, luft)


def eyring(raum: Raum, dauer_s: float, baender, luft: Luft) -> np.ndarray:
    flaechen = [f.flaeche_m2 for f in raum.flaechen]
    t = np.full(28, np.nan)
    for b in baender:
        alpha = [np.broadcast_to(f.material.absorptionsgrad, 28)[b] for f in raum.flaechen]
        t[b] = nachhallzeit_eyring(raum.volumen_m3, flaechen, alpha)
    return t


def zeile(name: str, werte, form: str = "7.2f"):
    print(f"{name:30}" + "".join(f"{x:{form}}" for x in werte))


def pruefe_quader():
    import quadermoden as qm

    with ProcessPoolExecutor(3) as pool:
        exakt = list(pool.map(qm.vergleich, qm.FAELLE))
    b = range(qm.BAENDER.start, qm.BAENDER.stop)
    for (name, (masse, alpha, _)), (soll, *_) in zip(qm.FAELLE.items(), exakt, strict=True):
        print(name)
        raum = qm.raum(masse, alpha)
        zeile("  exakt/s", soll)
        zeile("  Moden/s", nachhallzeit_moden(raum, b)[qm.BAENDER])
        zeile("  Eyring/s", eyring(raum, 0, b, Luft())[qm.BAENDER])


def _fdtd(aufgabe) -> np.ndarray:
    from akufora.kalibrierung import nachhallzeit_gerechnet_s

    raum, quellen, punkte, dauer_s, luft = aufgabe
    return nachhallzeit_gerechnet_s(raum, quellen, punkte, dauer_s, list(BAENDER), luft, kerne=2)


def pruefe_cr2():
    import bras
    import bras_bass

    from akufora.direktschall import Quelle
    from akufora.kalibrierung import kalibriere

    ordner, luft = bras.datenordner(), bras.CR2.luft
    raum = bras.raum(ordner, bras.CR2, "initial")
    soll = np.full(28, np.nan)
    soll[BAENDER] = np.nanmean(bras_bass.messung(ordner, BAENDER)[0], axis=0)
    quellen = [Quelle((x, y, bras_bass.SUBWOOFER_Z_M)) for x, y, _ in bras.CR2.quellen_m]
    raeume = {"initial": raum}
    for name, rechne in (("Eyring", eyring), ("Moden", moden)):
        stand = kalibriere([(raum, soll)], [], [], luft, rechne=partial(rechne, luft=luft))
        raeume[name] = stand.auf(raum)
    with ProcessPoolExecutor(3) as pool:
        ist = list(
            pool.map(_fdtd, [(r, quellen, bras.CR2.punkte_m, 3.0, luft) for r in raeume.values()])
        )
    zeile("Messung/s", soll[BAENDER])
    for name, t in zip(raeume, ist, strict=True):
        fehler = 100 * (t / soll - 1)[BAENDER]
        zeile(f"FDTD, {name}: Fehler/%", fehler, "+7.0f")
        print(f"{'':30} Mittel {fehler.mean():+.0f} %, Betrag {np.abs(fehler).mean():.0f} %")


def pruefe_arni():
    import arni
    import arni_laden

    from akufora.direktschall import Quelle
    from akufora.kalibrierung import kalibriere, mit_materialien

    ordner = arni_laden.ordner()
    alle = arni_laden.zustaende(ordner)
    wahl = arni_laden.auswahl(alle)
    soll = {k: arni.messung_s(ordner, k, alle[k]) for k in wahl}
    for t in soll.values():
        t[BAENDER.stop :] = np.nan
    raeume = {k: arni.raum(alle[k]) for k in wahl}
    paare = [(raeume[k], soll[k]) for k in arni.ANPASSUNG]
    pruefung = [k for k in wahl if k not in arni.ANPASSUNG]
    ziel = np.array([soll[k] for k in pruefung])[:, BAENDER]
    dauer_s = 2 * max(np.nanmax(t) for _, t in paare)
    with ProcessPoolExecutor(6) as pool:
        wege = {"Tabelle": None, "Eyring": partial(eyring, luft=arni.LUFT)}
        wege |= {"Moden": partial(moden, luft=arni.LUFT), "FDTD": partial(arni.rechne, kerne=4)}
        for name in sys.argv[2:] or ("Eyring", "Moden"):
            rechne, stoffe = wege[name], {}
            if rechne:
                stand = kalibriere(paare, [], [], arni.LUFT, rechne=rechne, pool=pool)
                stoffe = stand.materialien
            for stoff, m in stoffe.items():
                zeile(f"  a {stoff}", np.array(m.absorptionsgrad)[BAENDER])
            auftraege = [
                (mit_materialien(raeume[k], stoffe), [Quelle(arni.QUELLE_M)], arni.MIKROFONE_M,
                 dauer_s, arni.LUFT)
                for k in pruefung
            ]  # fmt: skip
            fehler = 100 * (np.array(list(pool.map(_fdtd, auftraege)))[:, BAENDER] / ziel - 1)
            zeile(f"{name}: Median |Fehler|/%", np.nanmedian(np.abs(fehler), axis=0), "7.0f")
            zeile(f"{name}: Mittel/%", np.nanmean(fehler, axis=0), "+7.0f")
            print(f"{name}: Median {np.nanmedian(np.abs(fehler)):.0f} %, "
                  f"Mittel {np.nanmean(fehler):+.0f} %", flush=True)  # fmt: skip


def main():
    faelle = {"quader": pruefe_quader, "CR2": pruefe_cr2, "arni": pruefe_arni}
    faelle[sys.argv[1] if len(sys.argv) > 1 else "quader"]()


if __name__ == "__main__":
    main()
