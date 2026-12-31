# SPDX-License-Identifier: GPL-3.0-or-later
"""Liegt die gemessene Nachhallzeit im Bereich von `materialeinfluss`?

Mittel der Oktaven 500 Hz und 1 kHz und der Plaetze, in s: Messung, Rechnung wie eingestellt und
Bereich nur durch Zufall und Streugrad, dann auch durch den Absorptionsgrad. Braucht Referenzdaten
in AKUFORA_DATEN; was fehlt, bleibt weg.

Aufruf: python materialeinfluss.py (rund 1 Minute)
"""

import time

import arni
import arni_laden
import bras
import nikolauskapelle
import numpy as np
import ungleichmaessig

from akufora.direktschall import Quelle
from akufora.luft import Luft
from akufora.materialeinfluss import materialeinfluss

TERZEN = list(ungleichmaessig.BAENDER)
STRAHLEN = 10_000


def faelle():
    """Name, Raum, Quelle, Plaetze, Luft, Radius in m, Messung in s oder nan."""
    if ordner := bras.datenordner():
        for s in bras.SZENEN.values():
            soll = np.nanmean(bras.messung(ordner, s).t30_s[:5, TERZEN])
            for satz in ("initial", "fitted"):
                raum = bras.raum(ordner, s, satz)
                yield (f"BRAS {s.name} {satz}", raum, s.quellen_m[0], s.punkte_m, s.luft,
                       s.radius_m, soll)  # fmt: skip
    if (ordner := arni_laden.ordner()) and (ordner / "combinations_setup.csv").exists():
        alle = arni_laden.zustaende(ordner)
        for k in arni_laden.auswahl(alle)[::4]:
            soll = np.nanmean(arni.messung_s(ordner, k, alle[k])[TERZEN])
            yield (f"Arni {k} ({55 - sum(alle[k])} zu)", arni.raum(alle[k]), arni.QUELLE_M,
                   arni.MIKROFONE_M, arni.LUFT, 0.4, soll)  # fmt: skip
    if (ordner := nikolauskapelle.ordner()) and (ordner / "materials.csv").exists():
        raum = nikolauskapelle.raum(nikolauskapelle.materialien(ordner)[0])
        wo, q = nikolauskapelle.orte(ordner), nikolauskapelle.QUELLEN[0]
        punkte = [wo[p] for r, p in nikolauskapelle.WEGE if r == q]
        werte = nikolauskapelle.gemessene_kennwerte(ordner)
        soll = np.mean([w["t30_s"][0, 3:5] for (r, _), w in werte.items() if r == q])
        yield "Nikolauskapelle", raum, wo[q], punkte, nikolauskapelle.LUFT, 0.3, soll
    for name, angaben in {
        "Quader alles 0,25": dict(boden=0.25, decke=0.25, waende=0.25),
        "Quader nur Decke 0,9": dict(decke=0.9),
        "Quader nur Boden 0,7": dict(boden=0.7),
    }.items():
        plaetze = [(12, 5, 1.2), (18, 11, 1.2), (21, 4, 1.2)]
        raum = ungleichmaessig.halle((25, 16, 8), **angaben)
        yield name, raum, (4, 8, 2), plaetze, Luft(), 1.0, np.nan


def main():
    kopf = ("Messung", "Rechnung", "nur Streugrad", "", "ganz", "", "darin", "s")
    print(f"{'':26}" + "".join(f"{k:>10}" for k in kopf))
    treffer = np.zeros((2, 2), dtype=int)  # Arni oder andere; nur Streugrad oder ganz
    anzahl = np.zeros(2, dtype=int)
    for name, raum, quelle, punkte, luft, radius, soll in faelle():
        beginn = time.perf_counter()
        dauer_s = min(8 * ungleichmaessig.eyring_s(raum, luft) + 0.5, 12.0)
        e = materialeinfluss([Quelle(quelle, 94.0)], punkte, raum, luft, strahlen=STRAHLEN,
                             radius_m=radius, dauer_s=dauer_s)  # fmt: skip
        mittel = np.nanmean(e.t30_s, axis=1)
        mitte = mittel[[lauf[:2] == (1.0, 1.0) for lauf in e.laeufe]].mean()
        streuung = mittel[[lauf[0] == 1.0 for lauf in e.laeufe]]
        grenzen = (streuung.min(), streuung.max()), e.mittel_s
        darin = [von <= soll <= bis for von, bis in grenzen]
        if np.isfinite(soll):
            anzahl[(art := int(name.startswith("Arni")))] += 1
            treffer[art] += darin
        text = "/".join("ja" if d else "nein" for d in darin) if np.isfinite(soll) else "-"
        print(f"{name:26}" + "".join(f"{z:10.2f}" for z in (soll, mitte, *grenzen[0], *grenzen[1]))
              + f"{text:>10}{time.perf_counter() - beginn:10.1f}", flush=True)  # fmt: skip
    for name, t, n in zip(("andere", "Arni"), treffer, anzahl, strict=True):
        print(f"Messung im Bereich, {name}: {t[0]} von {n} nur Streugrad, {t[1]} von {n} ganz")


if __name__ == "__main__":
    main()
