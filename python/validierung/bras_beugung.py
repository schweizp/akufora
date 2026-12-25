# SPDX-License-Identifier: GPL-3.0-or-later
"""Beugung an der Trennwand (RS5) und am Quader (RS6) aus BRAS gegen die Messung.

Aufruf: RAUMAKUSTIK_DATEN=<Ordner> python validierung/bras_beugung.py [laden]

Daten: https://doi.org/10.14279/depositonce-6726.3, CC BY-SA 4.0; laden holt die 26 MB. Gemessen im
reflexionsarmen Raum mit hartem Boden. Er wirkt wie ein Spiegel: Koerper, Lautsprecher und Mikrofone
werden nach unten gespiegelt und alle gebeugten Wege phasenrichtig summiert. Den Frequenzgang des
Lautsprechers liefert die Messung mit freier Sicht (RS5, LS3 nach MP4); seine Richtwirkung fehlt.
"""

import os
import sys
import urllib.request
import warnings
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
from scipy.io import wavfile

from raumakustik.baender import TERZ_MITTENFREQUENZEN, bandgrenzen, exakte_mittenfrequenzen
from raumakustik.beugung import beugungswege
from raumakustik.geometrie import Material, Polygon, Raum, quader
from raumakustik.luft import Luft

ADRESSE = "https://api-depositonce.tu-berlin.de/server/api/core/bitstreams/{}/content"
ARCHIVE = {
    "RS5": "ccce535a-c508-4046-8748-4458b8e73d13",
    "RS6": "682afd25-8a84-4202-95fe-5d4c6867e7da",
}
LUFT = Luft(temperatur_c=20.0, feuchte_prozent=40.0)
X_QUELLE, X_MIKROFON, Y_MITTE = 2.487, 8.512, 2.985
# Hoehe der Lautsprecher und Mikrofone, dann x von, Dicke, Breite, Hoehe des Koerpers in m
SZENEN = {
    "RS5": ((1.235, 2.0, 3.0, 0.135), (1.235, 0.006, 2.0, 3.0), (5.487, 0.025, 4.75, 2.066)),
    "RS6": ((0.176, 0.4, 0.8), (0.006, 0.4, 0.8), (5.14, 0.72, 4.14, 0.72)),
}
BAENDER = range(7, 28)  # 100 Hz bis 10 kHz
FENSTER_S = 0.06  # danach kommen nur noch Reste aus dem Messraum


def ordner() -> Path | None:
    wurzel = os.environ.get("RAUMAKUSTIK_DATEN")
    return Path(wurzel, "referenzdaten", "bras") if wurzel else None


def lade(ziel: Path):
    for szene, nummer in ARCHIVE.items():
        (ziel / szene).mkdir(parents=True, exist_ok=True)
        archiv = ziel / szene / f"{szene}.zip"
        if not archiv.exists():
            with urllib.request.urlopen(ADRESSE.format(nummer), timeout=120) as antwort:
                archiv.write_bytes(antwort.read())
        with zipfile.ZipFile(archiv) as z:
            for name in z.namelist():
                if "/RIRs/wav/" in name and name.endswith(".wav"):
                    (ziel / szene / PurePosixPath(name).name).write_bytes(z.read(name))


def koerper(szene: str) -> Raum:
    """Koerper mit seinem Spiegelbild unter dem Boden, von aussen beschallt."""
    x, dicke, breite, hoehe = SZENEN[szene][2]
    ecke = np.array([x, Y_MITTE - breite / 2, -hoehe])
    innen = quader(dicke, breite, 2 * hoehe, Material("MDF", 0.0))
    return Raum([Polygon(f.ecken_m[::-1] + ecke, f.material) for f in innen.flaechen])


def _bandmittel(energie: np.ndarray, f: np.ndarray) -> np.ndarray:
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    return np.array([energie[(f >= u) & (f < o)].mean() for u, o in zip(unten, oben, strict=True)])


def gemessen(pfad: Path, szene: str, quelle: int, mikrofon: int, f: np.ndarray) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)  # Zusatzangaben in der Datei
        rate, h = wavfile.read(pfad / szene / f"{szene}_RIR_LS{quelle}_MP{mikrofon}.wav")
    h = np.asarray(h, dtype=float)[: int(FENSTER_S * rate)]
    return np.abs(np.fft.rfft(h, int(rate))[f.astype(int)]) ** 2  # Raster von 1 Hz


def gerechnet(szene: str, quelle: int, mikrofon: int, f: np.ndarray) -> np.ndarray:
    """Betragsquadrat bezogen auf eine Punktquelle mit Druck 1 in 1 m."""
    raum, k = koerper(szene), 2 * np.pi * f / LUFT.schallgeschwindigkeit_m_s
    hoehe_q, hoehe_m = SZENEN[szene][0][quelle - 1], SZENEN[szene][1][mikrofon - 1]
    punkte = np.array([[X_MIKROFON, Y_MITTE, hoehe_m]])
    druck = np.zeros(len(f), dtype=complex)
    for z in (hoehe_q, -hoehe_q):
        s = np.array([X_QUELLE, Y_MITTE, z])
        wege = beugungswege(raum, s, punkte, k)
        erster = np.linalg.norm(wege.orte_m[:, 0] - s, axis=1)
        weite = np.exp(-1j * np.outer(erster + wege.rest_m, k)) / erster[:, None]
        druck += np.sum(wege.faktor * weite, axis=0)
    return np.abs(druck) ** 2


def main():
    pfad = ordner()
    if pfad is None:
        sys.exit("Umgebungsvariable RAUMAKUSTIK_DATEN fehlt")
    if "laden" in sys.argv:
        lade(pfad)
        return
    f = np.arange(10.0, 11_300.0)
    # Pegel des Lautsprechers in 1 m; in Terzen, denn einzelne Frequenzen stoert die Kante
    laut = _bandmittel(gemessen(pfad, "RS5", 3, 4, f), f) * (X_MIKROFON - X_QUELLE) ** 2
    print(f"{'Abweichung in dB':18}" + "".join(f"{TERZ_MITTENFREQUENZEN[b]:7g}" for b in BAENDER))
    for szene, (quellen, mikrofone, (*_, hoehe)) in SZENEN.items():
        alle = []
        for q, z_q in enumerate(quellen, 1):
            for m, z_m in enumerate(mikrofone, 1):
                if (z_q + z_m) / 2 > hoehe:  # freie Sicht
                    continue
                ist = _bandmittel(gerechnet(szene, q, m, f), f) * laut
                d = 10 * np.log10(ist / _bandmittel(gemessen(pfad, szene, q, m, f), f))
                alle.append(d[list(BAENDER)])
                print(f"{szene} LS{q} MP{m}      " + "".join(f"{x:7.1f}" for x in alle[-1]))
        alle = np.array(alle)
        print(f"{'Mittel':18}" + "".join(f"{x:7.1f}" for x in alle.mean(axis=0)))
        print(f"{'mittlerer Betrag':18}" + "".join(f"{x:7.1f}" for x in np.abs(alle).mean(axis=0)))


if __name__ == "__main__":
    main()
