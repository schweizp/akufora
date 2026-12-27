# SPDX-License-Identifier: GPL-3.0-or-later
"""Uebergang vom Subwoofer zum Mitteltoener in BRAS CR2: Erklaert er die Fehler um 200 Hz?

Aufruf: python validierung/bras_weiche.py [Punkte je Wellenlaenge]

bras_bass.py rechnet unter 177 Hz nur den Subwoofer, darueber nur den Mitteltoener. Hier rechnen
beide Einheiten je Terz einzeln (125 bis 250 Hz, Materialsatz "fitted") und werden dann addiert:
"hart" ist der Wechsel wie in bras_bass.py, "Weiche" eine Linkwitz-Riley-Weiche 4. Ordnung mit
gleicher Phase beider Einheiten. BRAS nennt nur die Uebergangsfrequenz; Flankensteilheit und
Phase sind Annahmen, deshalb auch die verpolte Summe und die Energiesumme als Grenzfaelle.
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import bras
import bras_bass
import numpy as np

from akufora.baender import exakte_mittenfrequenzen
from akufora.fdtd import wellenantwort

BAENDER = range(8, 12)  # 125 bis 250 Hz
F_HZ = np.stack([bras_bass.frequenzen(b) for b in BAENDER])


def _ein_fall(aufgabe) -> np.ndarray:
    """Uebertragungsfunktion (5, STUETZEN) fuer Quelle, Hoehe der Einheit und Band."""
    ordner, punkte_je_wellenlaenge, quelle, tief, band = aufgabe
    x, y, z = bras.CR2.quellen_m[quelle]
    antwort = wellenantwort(
        (x, y, bras_bass.SUBWOOFER_Z_M if tief else z), bras.CR2.punkte_m,
        bras_bass.raum_fuer_band(ordner, "fitted", band), bras_bass.DAUER_S, 250.0,
        punkte_je_wellenlaenge, bras.CR2.luft, kerne=1,
    )  # fmt: skip
    return antwort.uebertragung(bras_bass.frequenzen(band))


def einheiten(ordner, punkte_je_wellenlaenge: float) -> tuple[np.ndarray, np.ndarray]:
    """Subwoofer und Mitteltoener, je (10, Terzen, STUETZEN), erst Quelle 1."""
    aufgaben = [
        (ordner, punkte_je_wellenlaenge, q, tief, b)
        for tief in (True, False)
        for q in (0, 1)
        for b in BAENDER
    ]
    with ProcessPoolExecutor(6) as pool:
        h = np.array(list(pool.map(_ein_fall, aufgaben)))
    h = h.reshape(2, 2, len(BAENDER), 5, -1).transpose(0, 1, 3, 2, 4)
    return tuple(h.reshape(2, 10, len(BAENDER), -1))


def summen(sub: np.ndarray, mittel: np.ndarray) -> dict[str, np.ndarray]:
    """Betrag der Uebertragungsfunktion je Annahme ueber den Uebergang."""
    x4 = (F_HZ / bras_bass.UEBERGANG_HZ) ** 4
    tief, hoch = sub / (1 + x4), mittel * x4 / (1 + x4)
    return {
        "nur Subwoofer": np.abs(sub),
        "nur Mitteltoener": np.abs(mittel),
        "hart": np.abs(np.where(F_HZ < bras_bass.UEBERGANG_HZ, sub, mittel)),
        "Weiche": np.abs(tief + hoch),
        "Weiche, verpolt": np.abs(tief - hoch),
        "Energiesumme": np.sqrt(np.abs(tief) ** 2 + np.abs(hoch) ** 2),
    }


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (AKUFORA_DATEN)")
    aufloesung = float(sys.argv[1]) if len(sys.argv) > 1 else 14.0
    gemessen = bras_bass.pegelabweichung_db(bras_bass.messung(ordner, BAENDER)[1])
    print("Pegel je Position gegen die Messung: Fehler/dB, Korrelation")
    print(f"{'':18}" + "".join(f"{exakte_mittenfrequenzen()[b]:9.0f} Hz " for b in BAENDER))
    for name, betrag in summen(*einheiten(ordner, aufloesung)).items():
        pegel = bras_bass.pegelabweichung_db(betrag)
        fehler = np.sqrt(np.mean((pegel - gemessen) ** 2, axis=0))
        r = [np.corrcoef(a, b)[0, 1] for a, b in zip(pegel.T, gemessen.T, strict=True)]
        print(
            f"{name:18}" + "".join(f"  {e:4.1f} {k:5.2f}" for e, k in zip(fehler, r, strict=True))
        )


if __name__ == "__main__":
    main()
