# SPDX-License-Identifier: GPL-3.0-or-later
"""Woran ist ungleichmaessiger Nachhall zu erkennen? Grundlage fuer die Warnung im Programm.

Je Raum, Mittel der Oktaven 500 Hz und 1 kHz: T30 der Simulation im Verhaeltnis zu Eyring, der
Einfluss des Streugrads (T30 mit halbem gegen T30 mit doppeltem) und das `ebenenverhaeltnis`.
BRAS, Arni und die Nikolauskapelle nur, wenn AKUFORA_DATEN gesetzt ist.

Aufruf: python ungleichmaessig.py [zufall]
"""

import dataclasses
import sys

import arni
import arni_laden
import bras
import nikolauskapelle
import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum, quader
from akufora.gleichmaessigkeit import ebenenverhaeltnis, nachhallhinweis
from akufora.kennwerte import kennwerte
from akufora.luft import Luft
from akufora.oberflaeche.beispiel import beispielprojekt
from akufora.raytracing import energie_zeit_kurve
from akufora.statistik import nachhallzeit_eyring

BAENDER = range(TERZ_MITTENFREQUENZEN.index(400), TERZ_MITTENFREQUENZEN.index(1250) + 1)
STRAHLEN = 10_000


def je_terz(wert) -> np.ndarray:
    return np.broadcast_to(np.asarray(wert, dtype=float), (28,))


def eyring_s(raum: Raum, luft: Luft) -> float:
    """Mittel der Terzen, mit Luftdaempfung."""
    s = [f.flaeche_m2 for f in raum.flaechen]
    alpha = np.array([je_terz(f.material.absorptionsgrad) for f in raum.flaechen])
    luft_je_s = luft.daempfung_db_m(exakte_mittenfrequenzen()) * luft.schallgeschwindigkeit_m_s
    t = [nachhallzeit_eyring(raum.volumen_m3, s, alpha[:, b]) for b in BAENDER]
    return float(np.mean(1 / (1 / np.array(t) + luft_je_s[list(BAENDER)] / 60)))


def mit_streuung(raum: Raum, faktor: float) -> Raum:
    def neu(m: Material) -> Material:
        streu = np.clip(je_terz(m.streugrad) * faktor, 0, 0.95)
        return dataclasses.replace(m, streugrad=tuple(streu.tolist()))

    return Raum([dataclasses.replace(f, material=neu(f.material)) for f in raum.flaechen])


def t30_s(raum: Raum, quelle, punkte, luft: Luft, radius_m: float, seed: int) -> np.ndarray:
    lang = min(6 * eyring_s(raum, luft) + 0.5, 10.0)
    kurve = energie_zeit_kurve(
        [Quelle(quelle, 94.0)], punkte, raum, STRAHLEN, radius_m=radius_m, dauer_s=lang,
        luft=luft, seed=seed, baender=BAENDER,
    )  # fmt: skip
    return kennwerte(kurve).t30_s[:, list(BAENDER)].mean(axis=1)


def halle(masse, boden=0.05, decke=0.05, waende=0.05, streu=0.1, seite=None) -> Raum:
    """Quader; seite: Absorptionsgrad der Waende bei y = 0 und y = Breite, sonst wie waende."""
    raum = quader(*masse, Material("x", 0.1))
    flaechen = []
    for f in raum.flaechen:
        nx, ny, nz = np.round(f.normale)
        unten = f.ecken_m[:, 2].max() < 1e-6
        a = (boden if unten else decke) if nz else (seite if ny and seite is not None else waende)
        flaechen.append(dataclasses.replace(f, material=Material(f"a{a}", a, streugrad=streu)))
    return Raum(flaechen)


def faelle():
    luft, m = Luft(), (25, 16, 8)
    plaetze = [(12, 5, 1.2), (18, 11, 1.2), (21, 4, 1.2)]
    for name, angaben in {
        "Quader alles 0,05": {},
        "Quader alles 0,25": dict(boden=0.25, decke=0.25, waende=0.25),
        "Quader alles 0,5": dict(boden=0.5, decke=0.5, waende=0.5),
        "nur Decke 0,9": dict(decke=0.9),
        "nur Decke 0,6": dict(decke=0.6),
        "nur Boden 0,7 (Publikum)": dict(boden=0.7),
        "Boden 0,7, Waende 0,15": dict(boden=0.7, waende=0.15),
        "Boden 0,7, Decke 0,6": dict(boden=0.7, decke=0.6),
        "Boden 0,7, Decke 0,6, Waende 0,2": dict(boden=0.7, decke=0.6, waende=0.2),
        "nur Seitenwaende 0,8": dict(seite=0.8),
    }.items():
        for streu in (0.1, 0.3):
            yield (
                f"{name}, s {streu}",
                halle(m, streu=streu, **angaben),
                (4, 8, 2),
                plaetze,
                luft,
                1.0,
            )
    flach = [(20, 8, 1.2), (30, 20, 1.2), (36, 12, 1.2)]
    yield "flach 45x30x5, Decke 0,8", halle((45, 30, 5), decke=0.8), (4, 15, 2), flach, luft, 1.0
    yield (
        "flach 45x30x5, alles 0,2",
        halle((45, 30, 5), 0.2, 0.2, 0.2),
        (4, 15, 2),
        flach,
        luft,
        1.0,
    )
    p = beispielprojekt()
    ort = next(iter(p.quellen.values())).position_m
    yield "Beispielsaal", p.rechenraum, ort, list(p.punkte_m.values()), p.luft, 1.0
    if ordner := bras.datenordner():
        for s in bras.SZENEN.values():
            for satz in ("initial", "fitted"):
                raum = bras.raum(ordner, s, satz)
                yield f"BRAS {s.name} {satz}", raum, s.quellen_m[0], s.punkte_m, s.luft, s.radius_m
    if (ordner := arni_laden.ordner()) and (ordner / "combinations_setup.csv").exists():
        alle = arni_laden.zustaende(ordner)
        for k in arni_laden.auswahl(alle):
            zu = 55 - sum(alle[k])
            yield (
                f"Arni {k} ({zu} zu)",
                arni.raum(alle[k]),
                arni.QUELLE_M,
                arni.MIKROFONE_M,
                arni.LUFT,
                0.4,
            )
    if (ordner := nikolauskapelle.ordner()) and (ordner / "materials.csv").exists():
        raum = nikolauskapelle.raum(nikolauskapelle.materialien(ordner)[0])
        wo, q = nikolauskapelle.orte(ordner), nikolauskapelle.QUELLEN[0]
        punkte = [wo[p] for r, p in nikolauskapelle.WEGE if r == q]
        yield "Nikolauskapelle", raum, wo[q], punkte, nikolauskapelle.LUFT, 0.3


def zufaellige(anzahl: int):
    """Quader, die beim Festlegen der Grenzen nicht dabei waren."""
    zufall = np.random.default_rng(7)
    arten = (
        {}, dict(decke=0.7), dict(boden=0.6), dict(seite=0.6), dict(decke=0.4, boden=0.4),
        dict(boden=0.6, waende=0.3), dict(decke=0.7, waende=0.25),
    )  # fmt: skip
    for i in range(anzahl):
        x, y, z = (zufall.uniform(*g) for g in ((15, 45), (10, 28), (4, 12)))
        a, streu = zufall.uniform(0.05, 0.25), float(zufall.choice([0.1, 0.2, 0.3]))
        angaben = dict(boden=a, decke=a, waende=a) | arten[i % len(arten)]
        plaetze = [(x * 0.5, y * 0.3, 1.2), (x * 0.8, y * 0.7, 1.2)]
        name = f"{x:.0f}x{y:.0f}x{z:.0f} a{a:.2f} {arten[i % len(arten)]}"[:38]
        yield name, halle((x, y, z), streu=streu, **angaben), (3, y * 0.45, 2), plaetze, Luft(), 1.0


def main():
    spalten = ("Eyring", "T30", "/Eyr", "Ebene", "Streu", "Hinweis")
    print(f"{'':38}" + "".join(f"{s:>8}" for s in spalten))
    for name, raum, quelle, punkte, luft, radius in (
        zufaellige(28) if "zufall" in sys.argv else faelle()
    ):
        soll = eyring_s(raum, luft)
        t, wenig, viel = (
            float(np.nanmean(t30_s(mit_streuung(raum, f), quelle, punkte, luft, radius, seed)))
            for seed, f in enumerate((1.0, 0.5, 2.0))
        )
        zahlen = soll, t, t / soll, ebenenverhaeltnis(raum), wenig / viel
        hinweis = "ja" if nachhallhinweis(raum, luft, t) else "-"
        print(f"{name:38}" + "".join(f"{z:8.2f}" for z in zahlen) + f"{hinweis:>8}", flush=True)


if __name__ == "__main__":
    main()
