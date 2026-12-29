# SPDX-License-Identifier: GPL-3.0-or-later
"""STI: Auswertung und Simulation gegen gemessene Impulsantworten.

Aufruf: AKUFORA_DATEN=<Ordner> python validierung/sti_messung.py [Strahlen]

1. Auswertung: STI aus den gemessenen Impulsantworten der Nikolauskapelle, verglichen mit den
   Werten, die die Autoren mit dem Programm IRIS bestimmt haben (Tabellenblatt Speech).
2. Simulation: Nikolauskapelle und die drei BRAS-Raeume gegen dieselbe Auswertung der Messung.

Ueberall ohne Stoergeraeusch, Verdeckung und Hoerschwelle: Der STI haengt dann nur vom Raum ab.
Quellen und Lizenzen der Daten stehen in nikolauskapelle.py und bras.py.
"""

import re
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

import bras
import nikolauskapelle as nk
import numpy as np

from akufora.direktschall import Quelle
from akufora.messung import kurve_aus_impulsantworten
from akufora.raytracing import energie_zeit_kurve
from akufora.sprache import ERSTE_TERZ, sti

ZIEL = 0.03
_NS = {"t": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def iris_sti(pfad: Path) -> dict[tuple[str, str], float]:
    """STI (maennliches Spektrum, ohne Stoergeraeusch) je Weg aus den Tabellen der Autoren."""
    werte = {}
    for datei in sorted(pfad.glob("Nikolauskapelle*_Results_*.xlsx")):
        with zipfile.ZipFile(datei) as mappe:
            texte = [
                "".join(t.text or "" for t in si.iterfind(".//t:t", _NS))
                for si in ElementTree.fromstring(mappe.read("xl/sharedStrings.xml"))
            ]
            blatt = ElementTree.fromstring(mappe.read("xl/worksheets/sheet2.xml"))  # Speech
        for zeile in blatt.iterfind(".//t:row", _NS):
            felder = {}
            for zelle in zeile.iterfind("t:c", _NS):
                wert = zelle.findtext("t:v", None, _NS)
                if wert is not None:
                    spalte = re.match("[A-Z]+", zelle.get("r"))[0]
                    felder[spalte] = texte[int(wert)] if zelle.get("t") == "s" else wert
            weg = re.fullmatch(r"(S\d)-Do_R-?(\d+)", felder.get("B", ""))
            if weg and weg[2] != "23":  # Ort nicht angegeben
                werte[weg[1], "R" + weg[2]] = float(felder["H"])
    return werte


def _rechne(quellen, punkte, raum, strahlen, **angaben) -> tuple[np.ndarray, np.ndarray]:
    """STI (Q * P,) und MTI (Q * P, 7), erst alle Punkte der ersten Quelle."""
    teile = [
        sti(energie_zeit_kurve([Quelle(q, 94.0)], p, raum, strahlen,
                               baender=range(ERSTE_TERZ, 28), kerne=4, **angaben), gehoer=False)
        for q, p in zip(quellen, punkte, strict=True)
    ]  # fmt: skip
    return tuple(np.concatenate(t) for t in zip(*teile, strict=True))


def _zeile(name: str, ist: np.ndarray, soll: np.ndarray) -> str:
    d = ist - soll
    betrag = np.abs(d)
    return (
        f"{name:34}{len(d):4d}{soll.mean():8.3f}{ist.mean():8.3f}{d.mean():+8.3f}"
        f"{betrag.mean():8.3f}{betrag.max():8.3f}{100 * np.mean(betrag <= ZIEL):7.0f} %"
    )


def _je_oktave(ist: np.ndarray, soll: np.ndarray) -> str:
    return (f"{'  MTI Abweichung 125 Hz bis 8 kHz':34}"
          + "".join(f"{x:+8.3f}" for x in (ist - soll).mean(axis=0)))  # fmt: skip


def kapelle(pfad: Path, strahlen: int) -> list[str]:
    kurven = nk.messung(pfad)
    gemessen = {w: tuple(x[0] for x in sti(k, gehoer=False)) for w, k in kurven.items()}
    fremd = iris_sti(pfad)
    soll = np.array([gemessen[w][0] for w in nk.WEGE])
    zeilen = [_zeile("Auswertung gegen IRIS", soll, np.array([fremd[w] for w in nk.WEGE]))]
    wo = nk.orte(pfad)
    punkte = [[wo[p] for q, p in nk.WEGE if q == quelle] for quelle in nk.QUELLEN]
    ist, mti = _rechne([wo[q] for q in nk.QUELLEN], punkte, nk.raum(nk.materialien(pfad)[0]),
                       strahlen, radius_m=0.3, dauer_s=5.0, luft=nk.LUFT)  # fmt: skip
    zeilen.append(_zeile("Nikolauskapelle", ist, soll))
    for q in nk.QUELLEN:
        hier = np.array([w[0] == q for w in nk.WEGE])
        zeilen.append(_zeile(f"  Quelle {q}", ist[hier], soll[hier]))
    return [*zeilen, _je_oktave(mti, np.array([gemessen[w][1] for w in nk.WEGE]))]


def bras_raum(ordner: Path, szene: bras.Szene, strahlen: int) -> list[str]:
    rate, antworten = bras.impulsantworten(ordner, szene)
    soll, soll_mti = sti(kurve_aus_impulsantworten(antworten, rate), gehoer=False)
    zeilen = []
    for satz in ("initial", "fitted"):
        ist, mti = _rechne(
            szene.quellen_m, [szene.punkte_m] * 2, bras.raum(ordner, szene, satz), strahlen,
            spiegelordnung=1, radius_m=szene.radius_m, dauer_s=szene.dauer_s, luft=szene.luft,
        )  # fmt: skip
        zeilen += [_zeile(f"BRAS {szene.name} {satz}", ist, soll), _je_oktave(mti, soll_mti)]
    return zeilen


def main():
    pfad, ordner = nk.ordner(), bras.datenordner()
    if pfad is None or not pfad.is_dir() or ordner is None:
        sys.exit("Referenzdaten fehlen (AKUFORA_DATEN), siehe nikolauskapelle.py und bras.py")
    strahlen = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    beginn = time.perf_counter()
    print(f"{strahlen} Strahlen. Abweichung des STI, Ziel hoechstens {ZIEL}")
    print(f"{'':34}{'n':>4}{'Soll':>8}{'Ist':>8}{'Mittel':>8}{'Betrag':>8}{'max':>8}{'im Ziel':>9}")
    with ProcessPoolExecutor(4) as pool:
        teile = [pool.submit(kapelle, pfad, strahlen)]
        teile += [pool.submit(bras_raum, ordner, s, strahlen) for s in bras.SZENEN.values()]
        for teil in teile:
            print(*teil.result(), sep="\n")
    print(f"{time.perf_counter() - beginn:.0f} s")


if __name__ == "__main__":
    main()
