# SPDX-License-Identifier: GPL-3.0-or-later
"""Nikolauskapelle im Aachener Dom: Vergleich mit Messung, ODEON und TREBLE.

Aufruf: AKUFORA_DATEN=<Ordner> python validierung/nikolauskapelle.py [laden|modell]
    laden: Daten holen (0,3 GB); modell: nur Volumen und Flaechen des Nachbaus

Daten: M. Zerwas, S. Kayku, https://zenodo.org/records/23312556, CC BY 4.0. Das 3D-Modell der
Autoren ist nicht oeffentlich. Der Nachbau folgt dem Grundriss in ihrem Beitrag zur DAGA 2026
(https://doi.org/10.71568/DAGA2026.137, Abb. 3); den Massstab legen die
veroeffentlichten Koordinaten der Messpunkte fest, auf rund 0,1 m. Bekannt sind ausserdem der
Emporenboden (5,94 m, aus S3), das Volumen (3.050 m3, daraus die mittlere Hoehe) und die Flaechen
der Materialien. Annahmen: ebene Decken statt Gewoelbe, Dicke der Empore, geschlossene Bruestung,
Lage von Fenstern, Tueren und Bildern.

Die Absorptionsgrade haben die Autoren in ODEON an EDT und T30 angepasst. Der Nachhall prueft hier
also nur, ob unser Verfahren mit denselben Werten zum selben Ergebnis kommt.
"""

import csv
import io
import os
import sys
import time
import urllib.request
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from akufora.baukasten import Saal, rechteck
from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum
from akufora.kennwerte import kennwerte
from akufora.luft import Luft
from akufora.messung import kurve_aus_impulsantworten
from akufora.raytracing import EnergieZeitKurve, energie_zeit_kurve

ADRESSE = "https://zenodo.org/records/23312556/files/{}?download=1"
DATEIEN = ("README.md", "LICENSE.txt", "positions.csv", "materials.csv",
           "simulation_parameters.csv", "impulse_responses.zip",
           "Nikolauskapelle_Source1_Results_20260205.xlsx",
           "Nikolauskapelle-Source2_Results_20260205.xlsx",
           "Nikolauskapelle_Source3_Results_20260205.xlsx")  # fmt: skip
LUFT = Luft(temperatur_c=14.0, feuchte_prozent=60.0)
VOLUMEN_M3 = 3050.0
EMPORE_M, EMPORE_UNTEN_M = 5.94, 5.2  # Unterseite: Annahme, mittlere Hoehe der Gewoelbe
OKTAVEN_HZ = (63, 125, 250, 500, 1000, 2000, 4000, 8000)
ERSTE_TERZ = 4  # 50 Hz, die unterste der Oktave um 63 Hz
QUELLEN = ("S1", "S2", "S3")
STRAHLEN = 20_000
WEGE = [("S1", f"R{i}") for i in range(1, 23) if i != 5] + [
    (q, f"R{i}") for q in ("S2", "S3") for i in range(1, 13)
]
# Innenkante der Waende im Erdgeschoss, gegen den Uhrzeigersinn ab der Suedwestecke
GRUNDRISS_M = (
    (-14.9, -1.4), (-11.3, -1.4), (-10.0, -0.6), (-8.5, -0.3), (-6.9, -0.9), (-5.1, -0.6),
    (-3.5, -0.3), (-1.9, 1.2), (-1.9, 2.3), (-1.05, 3.1), (-1.05, 7.6), (2.0, 7.6), (4.2, 8.9),
    (4.2, 12.0), (2.0, 13.4), (-14.9, 13.4),
)  # fmt: skip
OEFFNUNG_M = (-11.7, -4.4, 2.0)  # der Empore: x von, x bis, y ab (bis zur Nordwand)
PFEILER_M = ((-11.7, 7.65), (-4.4, 7.65), (-11.7, 2.05), (-4.45, 2.05))
SAEULE_M = (-8.05, 2.05)
BAENKE_M = ((-11.7, 8.6, 6.3, 2.3), (-11.7, 3.2, 6.3, 3.4))
STEIN, GLAS, HOLZBANK, HOLZTUER, METALLTUER, BILD = (
    "stone (walls, piers, vaults, floor)", "glass / windows", "pews, wood, unupholstered",
    "wooden doors", "metal doors", "paintings",
)  # fmt: skip


def ordner() -> Path | None:
    wurzel = os.environ.get("AKUFORA_DATEN")
    return Path(wurzel, "referenzdaten", "nikolauskapelle") if wurzel else None


def lade(ziel: Path):
    ziel.mkdir(parents=True, exist_ok=True)
    for name in DATEIEN:
        if not (ziel / name).exists():
            with urllib.request.urlopen(ADRESSE.format(name), timeout=120) as antwort:
                teil = ziel / f"{name}.teil"
                with open(teil, "wb") as datei:
                    while block := antwort.read(1 << 20):
                        datei.write(block)
            teil.replace(ziel / name)


def _tabelle(pfad: Path) -> list[dict]:
    with open(pfad, encoding="utf-8-sig", newline="") as datei:
        return list(csv.DictReader(datei, delimiter=";"))


def _zahl(text: str) -> float:
    return float(text.replace(",", ".")) if text else np.nan


def orte(pfad: Path) -> dict[str, tuple[float, float, float]]:
    return {
        z["id"]: tuple(_zahl(z[k]) for k in ("x_m", "y_m", "z_m"))
        for z in _tabelle(pfad / "positions.csv")
    }


def materialien(pfad: Path) -> tuple[dict[str, Material], dict[str, float]]:
    """Kalibrierte Werte je Terz (in jeder Oktave gleich) und die Flaechen der Autoren in m^2."""
    stoffe, flaechen = {}, {}
    for z in _tabelle(pfad / "materials.csv"):
        if z["values"] != "calibrated":
            continue
        werte = np.repeat([_zahl(z[f"alpha_{f}Hz"]) for f in OKTAVEN_HZ], 3)
        alpha = np.concatenate([np.full(ERSTE_TERZ, werte[0]), werte])
        stoffe[z["material_group"]] = Material(
            z["material_group"], tuple(alpha.tolist()), _zahl(z["scattering"])
        )
        flaechen[z["material_group"]] = _zahl(z["area_m2"])
    return stoffe, flaechen


def raum(stoffe: dict[str, Material]) -> Raum:
    """Nachbau; die Raumhoehe folgt aus dem Volumen."""
    probe = _baue(stoffe, 14.0)
    grundflaeche = _baue(stoffe, 15.0).volumen_m3 - probe.volumen_m3  # ueber den Pfeilern
    return _baue(stoffe, 14.0 + (VOLUMEN_M3 - probe.volumen_m3) / grundflaeche)


def _baue(stoffe: dict[str, Material], hoehe_m: float) -> Raum:
    stein = stoffe[STEIN]
    saal = Saal(GRUNDRISS_M, hoehe_m, boden=stein, waende=stein, decke=stein)
    west, ost, sued = OEFFNUNG_M
    u_form = [
        (-16, -3),
        (6, -3),
        (6, 15),
        (ost, 15),
        (ost, sued),
        (west, sued),
        (west, 15),
        (-16, 15),
    ]
    saal.koerper("Empore", u_form, EMPORE_UNTEN_M, EMPORE_M, stein)
    for name, (x, y, laenge, breite) in {
        "Süd": (west - 0.15, sued - 0.15, ost - west + 0.3, 0.15),
        "West": (west - 0.15, sued - 0.15, 0.15, 12.0),
        "Ost": (ost, sued - 0.15, 0.15, 12.0),
    }.items():
        saal.koerper(f"Brüstung {name}", rechteck(x, y, laenge, breite), EMPORE_M - 0.1,
                     EMPORE_M + 1.0, stein)  # fmt: skip
    for i, (x, y) in enumerate(PFEILER_M):
        raute = [(x - 0.45, y), (x, y - 0.45), (x + 0.45, y), (x, y + 0.45)]
        saal.koerper(f"Pfeiler {i + 1}", raute, 0, hoehe_m, stein)
    saal.stuetze("Säule", SAEULE_M, 0.5, stein, 0, EMPORE_UNTEN_M)
    for i, bank in enumerate(BAENKE_M):
        saal.koerper(f"Bänke {i + 1}", rechteck(*bank), 0, 0.33, stoffe[HOLZBANK])

    def feld(name, wand, unten, oben, stoff, von=0.0, bis=None):
        a, b = (np.array(GRUNDRISS_M[k % len(GRUNDRISS_M)]) for k in (wand - 1, wand))
        laenge = float(np.linalg.norm(b - a))
        saal.wandfeld(name, wand, von, laenge if bis is None else bis, unten, oben, stoffe[stoff])

    # Tueren zum Sechzehneck auf beiden Ebenen, Holztueren und Vertaefelung, Bilder
    feld("Metalltür unten", 7, 0, 3.7, METALLTUER)
    feld("Metalltür oben", 7, EMPORE_M, EMPORE_M + 3.7, METALLTUER)
    feld("Holztür Süd", 5, 0, 3.8, HOLZTUER)
    feld("Holztür West", 16, 0, 4.0, HOLZTUER, 0.7, 2.9)
    feld("Vertäfelung", 16, 0, 3.7, HOLZTUER, 5.6, 12.0)
    feld("Bilder", 10, 0.5, 3.5, BILD, 0.4, 4.0)
    # Fenster: Chor auf beiden Ebenen, hohes Fenster und oberes Geschoss auf der Nordseite, Ostwand
    oben = hoehe_m - 1.2
    for wand in (12, 13, 14):
        feld(f"Fenster unten {wand}", wand, 1.8, 4.9, GLAS, 0.3, 2.3)
        feld(f"Fenster oben {wand}", wand, 7.2, oben, GLAS, 0.3, 2.3)
    feld("Nordfenster", 15, 1.8, oben, GLAS, 7.2, 11.9)
    feld("Nordfenster Ost", 15, 7.2, oben, GLAS, 3.2, 6.0)
    feld("Nordfenster Chor", 15, 7.2, oben, GLAS, 0.4, 2.4)
    feld("Ostfenster", 10, 7.2, oben, GLAS, 0.5, 4.0)
    feld("Westfenster", 16, 7.2, oben, GLAS, 6.0, 10.0)
    return saal.raum()


def messung(pfad: Path, wege=WEGE) -> dict[tuple[str, str], EnergieZeitKurve]:
    """Energie-Zeit-Kurven aus dem Kanal W (Kugelmikrofon) der Impulsantworten."""
    kurven = {}
    with zipfile.ZipFile(pfad / "impulse_responses.zip") as archiv:
        for name in archiv.namelist():
            stamm = Path(name).stem  # S1-Do_R12
            if not name.endswith(".wav") or "_R" not in stamm:
                continue
            quelle, punkt = stamm.split("-Do_")
            if (quelle, punkt) not in wege:  # bei R23 ist der Ort nicht angegeben
                continue
            rate, h = wavfile.read(io.BytesIO(archiv.read(name)))
            kurven[quelle, punkt] = kurve_aus_impulsantworten([h[:, 0].astype(float)], rate)
    return kurven


def gemessene_kennwerte(pfad: Path) -> dict[tuple[str, str], dict[str, np.ndarray]]:
    return {weg: _oktaven(kurve) for weg, kurve in messung(pfad).items()}


def _oktaven(kurve: EnergieZeitKurve) -> dict[str, np.ndarray]:
    """Kennwerte je Oktave ab 63 Hz, wie bei den Autoren Mittel der drei Terzen, (P, 8)."""
    k = kennwerte(kurve)
    ergebnis = {}
    for name in ("t30_s", "edt_s", "c80_db", "d50", "ts_s"):
        werte = getattr(k, name)[:, ERSTE_TERZ:]
        ergebnis[name] = werte.reshape(len(werte), 8, 3).mean(axis=2)
    return ergebnis


def rechne(aufgabe) -> dict[str, np.ndarray]:
    quelle, punkte, modell = aufgabe
    kurve = energie_zeit_kurve(
        [Quelle(quelle, 94.0)], punkte, modell, STRAHLEN, radius_m=0.3, dauer_s=5.0, luft=LUFT,
        baender=range(ERSTE_TERZ, 28), kerne=6,
    )  # fmt: skip
    ergebnis = _oktaven(kurve)
    # Staerkemass: Bezug ist der Freifeldpegel in 10 m, 20 dB unter dem in 1 m
    energie = kurve.energie_pa2[:, :, ERSTE_TERZ:].sum(axis=1).reshape(len(punkte), 8, 3)
    ergebnis["g_db"] = 10 * np.log10(energie.mean(axis=2) / 4e-10) - 74.0
    return ergebnis


def programme(pfad: Path) -> dict:
    """Werte von ODEON (14 Grad C) und TREBLE je Programm, Quelle, Punkt: Groesse -> (8,)."""
    spalten = {"t30_s": "T30_s", "edt_s": "EDT_s", "c80_db": "C80_dB", "d50": "D50",
               "ts_s": "Ts_ms", "g_db": "G_dB"}  # fmt: skip
    ergebnis = defaultdict(lambda: {k: np.full(8, np.nan) for k in spalten})
    for z in _tabelle(pfad / "simulation_parameters.csv"):
        if z["state"] != "unoccupied" or (
            z["model"] == "ODEON" and not z["air_conditions"].startswith("14")
        ):
            continue
        werte = ergebnis[z["model"], z["source"], "R" + z["receiver"].lstrip("R")]
        b = OKTAVEN_HZ.index(int(z["band_hz"]))
        for groesse, spalte in spalten.items():
            nach_14 = z.get(f"{spalte}_at_14C60")
            werte[groesse][b] = _zahl(nach_14 or z[spalte]) * (1e-3 if groesse == "ts_s" else 1)
    return ergebnis


def pruefe_modell(modell: Raum, soll: dict[str, float]):
    flaeche = defaultdict(float)
    for f in modell.flaechen:
        flaeche[f.material.name] += f.flaeche_m2
    hoehe = max(f.ecken_m[:, 2].max() for f in modell.flaechen)
    print(
        f"Volumen {modell.volumen_m3:.0f} m3, Hoehe {hoehe:.1f} m, {len(modell.flaechen)} Flaechen"
    )
    for name, wert in soll.items():
        print(f"  {name:38} {flaeche[name]:7.1f} m2, Autoren {wert:7.1f} m2")


def main():
    pfad = ordner()
    if pfad is None:
        sys.exit("Umgebungsvariable AKUFORA_DATEN fehlt")
    if "laden" in sys.argv:
        lade(pfad)
        return
    stoffe, soll_flaechen = materialien(pfad)
    modell = raum(stoffe)
    pruefe_modell(modell, soll_flaechen)
    wo = orte(pfad)
    if "modell" in sys.argv:
        innen = modell.enthaelt(np.array(list(wo.values())))
        print("Orte ausserhalb:", [k for k, i in zip(wo, innen, strict=True) if not i])
        return
    beginn = time.perf_counter()
    andere = programme(pfad)
    mit_quelle = {q: [p for r, p in WEGE if r == q] for q in QUELLEN}
    paare = [(q, p) for q in QUELLEN for p in mit_quelle[q]]
    with ProcessPoolExecutor(4) as pool:
        messwerte = pool.submit(gemessene_kennwerte, pfad)
        teile = list(
            pool.map(rechne, [(wo[q], [wo[p] for p in mit_quelle[q]], modell) for q in QUELLEN])
        )
        gemessen = messwerte.result()
    unser = {k: np.concatenate([teil[k] for teil in teile]) for k in teile[0]}
    tabelle = {
        "Messung": {k: np.array([gemessen[p][k][0] for p in paare]) for k in gemessen[paare[0]]},
        "unser Programm": unser,
    }
    for name in ("ODEON", "TREBLE"):
        tabelle[name] = {k: np.array([andere[name, *p][k] for p in paare]) for k in unser}
    print(f"{len(paare)} Wege, {time.perf_counter() - beginn:.0f} s")
    je_quelle = {q: np.array([p[0] == q for p in paare]) for q in QUELLEN}
    einheit = {"t30_s": "T30/s", "edt_s": "EDT/s", "c80_db": "C80/dB", "d50": "D50", "ts_s": "Ts/s",
               "g_db": "G/dB"}  # fmt: skip
    print(f"\n{'Mittel':28}" + "".join(f"{f:8d}" for f in OKTAVEN_HZ))
    for groesse, titel in einheit.items():
        for q, zeilen in je_quelle.items():
            for name, werte in tabelle.items():
                if groesse in werte:
                    mittel = np.nanmean(werte[groesse][zeilen], axis=0)
                    print(f"{titel:7}{q} {name:18}" + "".join(f"{x:8.2f}" for x in mittel))
    print("\nMittlerer Betrag der Abweichung je Weg, 125 Hz bis 4 kHz (T30, EDT in %)")
    print(f"{'':18}" + "".join(f"{einheit[g]:>9}" for g in tabelle["Messung"]))
    for name in ("unser Programm", "ODEON", "TREBLE"):
        for bereich, spalten in (
            ("alle", slice(1, 7)),
            ("125", slice(1, 2)),
            ("250-4k", slice(2, 7)),
        ):
            zeile = []
            for g, soll in tabelle["Messung"].items():
                d = tabelle[name][g][:, spalten] - soll[:, spalten]
                if g in ("t30_s", "edt_s"):
                    d = 100 * d / soll[:, spalten]
                zeile.append(np.nanmean(np.abs(d)))
            print(f"{name:15}{bereich:7}" + "".join(f"{x:9.3f}" for x in zeile))


if __name__ == "__main__":
    main()
