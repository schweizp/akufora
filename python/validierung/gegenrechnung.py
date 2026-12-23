# SPDX-License-Identifier: GPL-3.0-or-later
"""Gegenrechnung der BRAS-Raeume mit pyroomacoustics (nur Vergleich, keine Abhaengigkeit).

Aufruf: python validierung/gegenrechnung.py [CR2|CR3|CR4] [initial|fitted] [Strahlen] [Streugrad]

Beide Programme rechnen dieselbe Geometrie mit denselben Absorptions- und Streugraden des Bandes
1 kHz, ohne Luftdaempfung (bei uns ueber das 40-Hz-Band, in dem sie verschwindet), Quelle 1.
Ohne Angabe gilt der Streugrad von BRAS. Verglichen wird auch mit der Eyring-Formel.
"""

import sys

import bras
import numpy as np
import pyroomacoustics as pra

from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, Polygon, Raum, gleiche_punkte
from raumakustik.import_obj import FANG_IMPORT_M, _flaechenvektor, _lies, _richte_aus, _teile_kanten
from raumakustik.kennwerte import kennwerte
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve
from raumakustik.statistik import nachhallzeit_eyring

QUELLBAND, RECHENBAND = 17, 3
SCHRITT_S = 0.004


def dreiecke(pfad) -> tuple[list[np.ndarray], list[str]]:
    """Dreiecke der OBJ-Datei, Normalen nach aussen (Vorgabe von pyroomacoustics)."""
    punkte, flaechen, stoffe, _ = _lies(pfad)
    punkte = punkte[:, [0, 2, 1]] * [1, -1, 1]
    ecken = gleiche_punkte(punkte, FANG_IMPORT_M)
    netz = _teile_kanten([[int(ecken[i]) for i in f] for f in flaechen], punkte)
    _richte_aus(netz, punkte)
    ergebnis, namen = [], []
    for flaeche, gerichtet, stoff in zip(flaechen, netz, stoffe, strict=True):
        vektor = _flaechenvektor(flaeche, punkte)
        if np.linalg.norm(vektor) > 1e-7:
            nach_innen = vektor @ _flaechenvektor(gerichtet, punkte) > 0
            ergebnis.append(punkte[flaeche[::-1] if nach_innen else flaeche])
            namen.append(stoff)
    return ergebnis, namen


def fremde_kurve(szene, netz, namen, materialien, strahlen) -> EnergieZeitKurve:
    waende = [
        pra.wall_factory(d.T, [materialien[n].absorptionsgrad], [materialien[n].streugrad])
        for d, n in zip(netz, namen, strict=True)
    ]
    raum = pra.Room(
        waende, fs=8000, max_order=0, ray_tracing=True, air_absorption=False, use_rand_ism=False
    )
    raum.set_ray_tracing(
        n_rays=strahlen,
        receiver_radius=szene.radius_m,
        energy_thres=1e-6,
        time_thres=szene.dauer_s,
        hist_bin_size=SCHRITT_S,
    )
    raum.set_sound_speed(szene.luft.schallgeschwindigkeit_m_s)
    raum.add_source(szene.quellen_m[0])
    raum.add_microphone_array(np.array(szene.punkte_m).T)
    raum.ray_tracing()
    schritte = int(szene.dauer_s / SCHRITT_S)
    energie = np.zeros((len(szene.punkte_m), schritte, 28))
    for zeile, histogramme in zip(energie, raum.rt_histograms, strict=True):
        h = np.asarray(histogramme[0][0]).sum(axis=0)[:schritte]
        zeile[: len(h)] = h[:, None]
    abstand = np.linalg.norm(np.array(szene.punkte_m) - szene.quellen_m[0], axis=1)
    beginn = abstand / szene.luft.schallgeschwindigkeit_m_s
    return EnergieZeitKurve(energie, SCHRITT_S, beginn, 0.0)


def vergleiche(ordner, szene, satz, strahlen, streugrad=None) -> tuple[float, float, float]:
    """T20 in s, Mittel ueber 5 Punkte: eigene Rechnung, pyroomacoustics, Eyring."""
    raum = bras.raum(ordner, szene, satz)
    materialien = {}
    for f in raum.flaechen:
        m = f.material
        s = m.streugrad[QUELLBAND] if streugrad is None else streugrad
        materialien[m.name] = Material(m.name, float(m.absorptionsgrad[QUELLBAND]), float(s))
    raum = Raum([Polygon(f.ecken_m, materialien[f.material.name], f.name) for f in raum.flaechen])

    unsere = energie_zeit_kurve(
        [Quelle(szene.quellen_m[0])], szene.punkte_m, raum, strahlen, spiegelordnung=0,
        radius_m=szene.radius_m, dauer_s=szene.dauer_s, luft=szene.luft, baender=[RECHENBAND],
        aufloesung_s=SCHRITT_S,
    )  # fmt: skip
    fremde = fremde_kurve(szene, *dreiecke(bras.modellpfad(ordner, szene)), materialien, strahlen)
    werte = [np.nanmean(kennwerte(k).t20_s[:, RECHENBAND]) for k in (unsere, fremde)]
    eyring = nachhallzeit_eyring(
        raum.volumen_m3,
        [f.flaeche_m2 for f in raum.flaechen],
        [f.material.absorptionsgrad for f in raum.flaechen],
    )
    return *werte, eyring


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    szene, satz, strahlen = bras.SZENEN[sys.argv[1]], sys.argv[2], int(sys.argv[3])
    streugrad = float(sys.argv[4]) if len(sys.argv) > 4 else None
    wir, fremd, eyring = vergleiche(ordner, szene, satz, strahlen, streugrad)
    print(
        f"{szene.name} {satz} Streugrad {'BRAS' if streugrad is None else streugrad}: T20 "
        f"wir {wir:.2f} s, pyroomacoustics {fremd:.2f} s, Eyring {eyring:.2f} s",
        flush=True,
    )


if __name__ == "__main__":
    main()
