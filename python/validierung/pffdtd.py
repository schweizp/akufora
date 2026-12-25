# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigene FDTD im Vergleich mit PFFDTD (Brian Hamilton, MIT, https://github.com/bsxfun/pffdtd).

Aufruf: python validierung/pffdtd.py [quader|gedreht|cr2]

PFFDTD liegt in RAUMAKUSTIK_DATEN/vergleich/pffdtd: der Quelltext in `quelle`, eine eigene
Python-Umgebung mit numba, h5py, scipy, matplotlib, psutil, tqdm, resampy und memory_profiler in
`venv`. Beide Programme bekommen Dreiecke derselben Flaechen, dieselbe Wandadmittanz, dieselbe
Schallgeschwindigkeit und denselben Puls. PFFDTD bildet schraege Flaechen als Treppen mit
berichtigter Flaeche ab, wir mit angeschnittenen Zellen; bei achsparallelen Quadern mit passender
Maschenweite ist das Gitter gleich.
"""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import bras
import bras_bass
import gitterstreuung
import h5py
import numpy as np

from raumakustik.baender import exakte_mittenfrequenzen
from raumakustik.export_gltf import dreiecke
from raumakustik.fdtd import GUETE, WellenAntwort, wandadmittanz, wellenantwort
from raumakustik.geometrie import Material, Raum, extrusion, quader
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.messung import kurve_aus_impulsantworten


def ordner() -> Path | None:
    """Ordner mit PFFDTD und seiner Umgebung oder None, wenn etwas fehlt."""
    wurzel = os.environ.get("RAUMAKUSTIK_DATEN")
    if not wurzel:
        return None
    pfad = Path(wurzel) / "vergleich" / "pffdtd"
    return pfad if (pfad / "quelle/python").is_dir() and _python(pfad).exists() else None


def _python(pfad: Path) -> Path:
    return pfad / ("venv/Scripts/python.exe" if os.name == "nt" else "venv/bin/python")


def _kreise(material, f_max_hz: float, luft: Luft) -> np.ndarray:
    """Wandadmittanz als parallele Reihenkreise (K, 3): bezogene Impedanz D*s + E + F/s."""
    wand = wandadmittanz(material, f_max_hz, luft)
    zeilen = [(0.0, 1 / wand.leitwert, 0.0)] if wand.leitwert > 0 else []
    for staerke, f0 in zip(wand.staerke, wand.resonanz_hz, strict=True):
        if staerke > 0:
            w0 = 2 * np.pi * f0
            zeilen.append((GUETE / (staerke * w0), 1 / staerke, GUETE * w0 / staerke))
    if material.schwinger is not None:
        raise ValueError("Schwinger werden hier nicht uebertragen")
    return np.array(zeilen)


def wellenantwort_pffdtd(
    position_m, punkte_m, raum: Raum, dauer_s: float, maschenweite_m: float,
    f_max_hz: float = 250.0, luft: Luft | None = None, kerne: int = 8,
    alle_seiten: bool = False,
) -> WellenAntwort:  # fmt: skip
    """Wie `raumakustik.fdtd.wellenantwort`, gerechnet von PFFDTD.

    alle_seiten: In Zellen an Kanten und Ecken zaehlt PFFDTD nur eine der Waende als absorbierend.
        True zaehlt alle; das ist nur bei achsparallelen Waenden richtig.
    """
    wurzel, luft = ordner(), luft or Luft()
    if wurzel is None:
        raise FileNotFoundError("PFFDTD fehlt, siehe Kopf dieser Datei")
    materialien = {id(f.material): f.material for f in raum.flaechen}
    namen = {nr: f"stoff{i:02d}" for i, nr in enumerate(materialien)}
    netz = {}
    for nr, name in namen.items():
        ecken = np.concatenate(
            [f.ecken_m[dreiecke(f)].reshape(-1, 3) for f in raum.flaechen if id(f.material) == nr]
        )
        anzahl = len(ecken) // 3
        netz[name] = {
            "pts": ecken.tolist(),
            "tris": np.arange(3 * anzahl).reshape(-1, 3).tolist(),
            "color": [128, 128, 128],
            "sides": [3] * anzahl,  # beide Seiten absorbieren
        }
    modell = {
        "mats_hash": netz,
        "sources": [{"name": "S", "xyz": np.asarray(position_m, dtype=float).tolist()}],
        "receivers": [
            {"name": f"R{i}", "xyz": p}
            for i, p in enumerate(np.atleast_2d(np.asarray(punkte_m, dtype=float)).tolist())
        ],
    }
    ablage = wurzel / "arbeit"
    ablage.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ablage) as arbeit:
        pfad = Path(arbeit)
        (pfad / "modell.json").write_text(json.dumps(modell), encoding="utf-8")
        for nr, name in namen.items():
            with h5py.File(pfad / f"{name}.h5", "w") as datei:
                datei["DEF"] = _kreise(materialien[nr], f_max_hz, luft)
        with h5py.File(pfad / "auftrag.h5", "w") as datei:
            datei["c"] = luft.schallgeschwindigkeit_m_s
            datei["h"] = maschenweite_m
            datei["dauer_s"] = dauer_s
            datei["mitte_hz"] = f_max_hz / 2
            datei["kerne"] = kerne
            datei["alle_seiten"] = alle_seiten
            datei["stoffe"] = list(namen.values())
        skript = Path(__file__).with_name("pffdtd_lauf.py")
        lauf = subprocess.run(
            [_python(wurzel), "-X", "utf8", skript, wurzel / "quelle/python", arbeit],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )  # fmt: skip
        if lauf.returncode:
            raise RuntimeError("PFFDTD brach ab:\n" + lauf.stderr[-3000:])
        with h5py.File(pfad / "ergebnis.h5") as datei:
            # PFFDTD: Freifelddruck S(t) / (4*pi*r); bei uns S(t) / r
            return WellenAntwort(
                4 * np.pi * datei["druck"][:], datei["anregung"][:],
                float(datei["zeitschritt_s"][()]), f_max_hz,
            )  # fmt: skip


def _t20(antwort: WellenAntwort) -> np.ndarray:
    kurve = kurve_aus_impulsantworten(antwort.druck, 1 / antwort.zeitschritt_s)
    return kennwerte(kurve).t20_s


def vergleich_quader():
    """Gleiches Gitter: relative Abweichung des Spektrums (20 bis 250 Hz) je Wandart."""
    h, c = 0.125, Luft().schallgeschwindigkeit_m_s
    fallend = np.linspace(0.35, 0.1, 28)
    # In Zellmitten, sonst stoert die Interpolation (PFFDTD linear, wir kubisch)
    quelle, punkte = (1.5625, 1.3125, 1.1875), [(4.4375, 3.6875, 1.3125), (3.0625, 2.5625, 1.5625)]
    f = np.arange(20.0, 251.0)
    print("Quader 6 x 5 x 3 m, h = 0,125 m; mittlere Abweichung des Spektrums in %")
    for name, alpha in (("hart", 1e-6), ("fest 0,2", 0.2), ("fallend 0,35 bis 0,1", fallend)):
        raum = quader(6, 5, 3, Material("Wand", alpha))
        wir = wellenantwort(quelle, punkte, raum, 1.0, 250.0, c / 250 / h * 0.999999)
        soll, zeile = wir.uebertragung(f), ""
        for alle in (False, True):
            ist = wellenantwort_pffdtd(quelle, punkte, raum, 1.0, h, alle_seiten=alle)
            fehler = np.linalg.norm(ist.uebertragung(f) - soll) / np.linalg.norm(soll)
            zeile += f"  {'alle Seiten' if alle else 'unveraendert'} {100 * fehler:.3f}"
        print(f"  {name:22s}{zeile}")


def vergleich_gedreht():
    """T20 je Terz (50 bis 250 Hz) desselben Quaders, gerade und gedreht im Gitter."""
    g, c = gitterstreuung, Luft().schallgeschwindigkeit_m_s
    aufgaben = [(w, p) for w in g.WINKEL_GRAD for p in (11.7, 12.0, 12.3)]

    def fremd(aufgabe):
        winkel, aufloesung = aufgabe
        w = np.radians(winkel)
        drehung = np.eye(3)
        drehung[:2, :2] = [[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]]
        raum = extrusion(g.ECKEN @ drehung[:2, :2], 3.0, Material("", 0.1))
        antwort = wellenantwort_pffdtd(
            g.QUELLE @ drehung, g.PUNKTE @ drehung, raum, 2.5, c / 250 / aufloesung, kerne=4
        )
        return _t20(antwort)[:, g.BAENDER].mean(axis=0)

    with ProcessPoolExecutor(8) as pool:
        wir = np.array(list(pool.map(g.raummittel_t20_s, aufgaben)))
    with ThreadPoolExecutor(4) as pool:
        pffdtd = np.array(list(pool.map(fremd, aufgaben))).reshape(len(g.WINKEL_GRAD), 3, -1)
    wir = wir.reshape(pffdtd.shape)
    print("Quader 8 x 6 x 3 m, Absorptionsgrad 0,1: T20 in s, Mittel dreier Gitter (Spanne in %)")
    print("  f/Hz              " + "".join(f"{f:11.0f}" for f in exakte_mittenfrequenzen()[4:12]))
    for name, werte in (("wir", wir), ("PFFDTD", pffdtd)):
        for winkel, t in zip(g.WINKEL_GRAD, werte, strict=True):
            m = t.mean(axis=0)
            spanne = 100 * np.ptp(t, axis=0) / m
            zellen = "".join(f"{a:6.2f} ({b:2.0f})" for a, b in zip(m, spanne, strict=True))
            print(f"  {name:7s} {winkel:2d} Grad  {zellen}")


def vergleich_cr2(satz: str = "fitted", aufloesungen=(13.0, 14.5)):
    """Seminarraum CR2, 50 bis 250 Hz: Messung, unsere FDTD und PFFDTD an 10 Positionen."""
    daten, szene = bras.datenordner(), bras.CR2
    if daten is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    raum = bras.raum(daten, szene, satz)
    baender, mitten = list(bras_bass.BAENDER), exakte_mittenfrequenzen()
    c = szene.luft.schallgeschwindigkeit_m_s

    def fremd(aufgabe):
        aufloesung, nr, tief = aufgabe
        x, y, z = szene.quellen_m[nr]
        antwort = wellenantwort_pffdtd(
            (x, y, bras_bass.SUBWOOFER_Z_M if tief else z), szene.punkte_m, raum,
            bras_bass.DAUER_S, c / 250 / aufloesung, luft=szene.luft, kerne=4,
        )  # fmt: skip
        betrag = [np.abs(antwort.uebertragung(bras_bass.frequenzen(b))) for b in baender]
        return _t20(antwort)[:, baender], np.stack(betrag, axis=1)

    aufgaben = [(a, nr, tief) for a in aufloesungen for nr in (0, 1) for tief in (True, False)]
    with ThreadPoolExecutor(4) as pool:
        teile = list(pool.map(fremd, aufgaben))
    ist_tief = mitten[baender] < bras_bass.UEBERGANG_HZ
    ergebnisse = {"Messung": bras_bass.messung(daten)}
    for a in aufloesungen:
        ergebnisse[f"wir {a:g}"] = bras_bass.simulation_gemeinsam(daten, satz, a)
    for i, a in enumerate(aufloesungen):
        t20, betrag = [], []
        for tief, hoch in (teile[4 * i : 4 * i + 2], teile[4 * i + 2 : 4 * i + 4]):
            t20.append(np.where(ist_tief, tief[0], hoch[0]))
            betrag.append(np.where(ist_tief[:, None], tief[1], hoch[1]))
        ergebnisse[f"PFFDTD {a:g}"] = np.concatenate(t20), np.concatenate(betrag)
    pegel = {n: bras_bass.pegelabweichung_db(b) for n, (_, b) in ergebnisse.items()}
    print(f"CR2, Satz {satz}; Zahl hinter dem Namen: Punkte je Wellenlaenge bei 250 Hz")
    print("  f/Hz                        " + "".join(f"{f:7.0f}" for f in mitten[baender]))
    for name, (t20, _) in ergebnisse.items():
        zeile = "".join(f"{t:7.2f}" for t in np.nanmean(t20, axis=0))
        print(f"  T20 in s    {name:15s} {zeile}")
    bezug = f"wir {aufloesungen[-1]:g}"
    for ziel in ("Messung", bezug):
        for name in ergebnisse:
            if name in ("Messung", ziel):
                continue
            fehler = np.sqrt(np.mean((pegel[name] - pegel[ziel]) ** 2, axis=0))
            zeile = "".join(f"{x:7.2f}" for x in fehler)
            print(f"  Pegelabweichung in dB  {name} gegen {ziel}: {zeile}")


def main():
    if ordner() is None:
        sys.exit("PFFDTD fehlt, siehe Kopf dieser Datei (RAUMAKUSTIK_DATEN)")
    faelle = {"quader": vergleich_quader, "gedreht": vergleich_gedreht, "cr2": vergleich_cr2}
    for name in sys.argv[1:] or faelle:
        faelle[name]()


if __name__ == "__main__":
    main()
