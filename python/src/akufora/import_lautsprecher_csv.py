# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigene Lautsprechermessungen aus einer CSV-Tabelle (Pflichtenheft, "Eigenes Messformat").

Oben stehen Angaben (Name; Wert), darunter die Tabelle mit einer Zeile je Messrichtung:

    name;Testbox
    herkunft;eigene Messung 2026
    abstand_m;2
    azimut;elevation;100;125;...;p100;p125;...
    0;0;88,1;90,3;...

Gemessen ist entweder die volle Kugel oder, wie mit einem Drehteller ueblich, je eine volle Runde
horizontal und vertikal. Zwischen den beiden Runden wird der Pegel in dB interpoliert, gewichtet mit
cos^2 und sin^2 des Winkels um die Achse. Das ist genau, wenn der Pegel nur von x, y^2 und z^2 der
Richtung abhaengt und in y^2 und z^2 linear ist; sonst ist es zwischen den Runden eine Naeherung.

Gelesen wird auch die Tabelle, die ein Skript aus der Exportfunktion des EASE GLL Viewers erzeugt:
eine Zeile je Richtung und Frequenz mit den Spalten VIEWER_KOPF. GLL-Dateien liest Akufora nicht.
"""

import csv
import warnings
from datetime import date
from pathlib import Path

import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.lautsprecher import (
    ACHSE_GRAD,
    RASTERFORM,
    Ballon,
    Lautsprecher,
    einheitlich,
    kartesisch,
    raster,
    rasterrichtungen,
)
from akufora.tabelle import lies_csv

ANGABEN = ("name", "herkunft", "lizenz", "hersteller", "version", "abstand_m", "azimut_positiv")
SCHRITT_GRAD = 15.0  # groessere Schritte einer Runde geben eine Warnung
ABWEICHUNG_DB = 2.0  # so weit duerfen Messungen derselben Richtung auseinander liegen
# Parallele: Winkel zur Achse. Meridian: Winkel um die Achse, 0 Grad = links, 90 Grad = oben
VIEWER_KOPF = ["meridian_deg", "parallel_deg", "freq_hz", "level_db_1m_2v83", "phase_deg"]


def lade_lautsprecher_csv(pfad: str | Path) -> Lautsprecher:
    """Liest einen Lautsprecher aus einer CSV-Tabelle.

    Angaben: name, herkunft (beide Pflicht), abstand_m (Pflicht ohne die Zeile pegel_1m), lizenz,
        hersteller, version, azimut_positiv (links oder rechts, ohne Angabe links).
    Spalten: azimut und elevation in Grad; je Frequenz eine Spalte mit der Nennfrequenz einer Terz
        in Hz fuer den Pegel in dB, wahlweise "p125" fuer die Phase in Grad (spaeter = negativ).
        Fuer die vertikale Runde bleibt azimut 0, elevation laeuft von 0 bis 360.
    Eine Zeile mit pegel_1m statt des Azimuts nennt den Pegel auf Achse in 1 m. Die uebrigen Pegel
        zaehlen dann nur relativ zur Achse, etwa bei normierten Polardiagrammen.

    Tabellen aus dem GLL Viewer (VIEWER_KOPF) brauchen keine Angaben: Der Name kommt vom Dateinamen,
        die Pegel gelten fuer 2,83 V in 1 m.
    """
    angaben, winkel, pegel, phase, pegel_1m, baender = _lies(pfad)
    for pflicht in ("name", "herkunft"):
        if not angaben.get(pflicht):
            raise ValueError(f"Angabe '{pflicht}' fehlt")
    drehsinn = angaben.get("azimut_positiv", "links").lower()
    if drehsinn not in ("links", "rechts"):
        raise ValueError("azimut_positiv muss links oder rechts sein")
    if drehsinn == "rechts":
        winkel = winkel * [-1, 1]

    richtung = kartesisch(np.column_stack([winkel, np.ones(len(winkel))]))
    auf_achse = richtung[:, 0] >= np.cos(np.radians(ACHSE_GRAD))
    if not np.any(auf_achse):
        raise ValueError("Keine Messung auf Achse (azimut 0, elevation 0)")
    # Nur die Messungen, die der Achse am naechsten liegen: je Runde eine
    auf_achse = richtung[:, 0] >= richtung[:, 0].max() - 1e-6
    if np.max(np.ptp(pegel[auf_achse], axis=0)) > ABWEICHUNG_DB:
        warnings.warn(
            f"Messungen auf Achse weichen um mehr als {ABWEICHUNG_DB:g} dB voneinander ab: Wurde "
            "zwischen den Runden der Pegel oder der Aufbau verändert?",
            stacklevel=2,
        )
    achse = pegel[auf_achse].mean(axis=0)
    achsphase = einheitlich(phase[auf_achse].mean(axis=0))
    if pegel_1m is None:
        try:
            abstand = float(angaben["abstand_m"].replace(",", "."))
        except (KeyError, ValueError):
            raise ValueError("abstand_m (Messabstand) oder Zeile pegel_1m fehlt") from None
        if not 0 < abstand < np.inf:
            raise ValueError("abstand_m muss positiv sein")
        pegel_1m = achse + 20 * np.log10(abstand)

    # Terzen liegen in log(f) gleich weit auseinander: Interpolation ueber die Bandnummer
    alle = np.arange(len(TERZ_MITTENFREQUENZEN))
    relativ = _auf_baender(pegel - achse, baender, alle)
    drehung = einheitlich(_auf_baender(phase * np.conj(achsphase), baender, alle))
    in_schnitten = np.minimum(np.abs(richtung[:, 1]), np.abs(richtung[:, 2])) < 1e-6
    if np.all(in_schnitten):
        werte = _aus_schnitten(richtung, relativ, drehung)
    else:
        werte = raster(richtung, 10 ** (relativ / 20) * drehung)
    return Lautsprecher(
        name=angaben["name"],
        pegel_1m_db=np.interp(alle, baender, pegel_1m),
        richtcharakteristik=Ballon(werte),
        bereich_hz=(TERZ_MITTENFREQUENZEN[baender[0]], TERZ_MITTENFREQUENZEN[baender[-1]]),
        lizenz=angaben.get("lizenz", ""),
        herkunft=angaben["herkunft"],
        hersteller=angaben.get("hersteller", ""),
        originaldatei=Path(pfad).name,
        version=angaben.get("version", ""),
        importdatum=date.today().isoformat(),
    )


def _lies(pfad):
    """Angaben, Winkel (R, 2), Pegel (R, F), Phasenfaktor (R, F), Achspegel (F,), Bandnummern."""
    text, trenner = lies_csv(pfad)
    angaben, kopf, winkel, werte, pegel_1m = {}, None, [], [], None
    for nr, zeile in enumerate(csv.reader(text.splitlines(), delimiter=trenner), start=1):
        zellen = [z.strip() for z in zeile]
        if not any(zellen):
            continue
        if kopf is None:
            name = zellen[0].lower()
            if name == VIEWER_KOPF[0]:
                vorgaben = {
                    "name": Path(pfad).stem,
                    "herkunft": "Export aus dem EASE GLL Viewer (2,83 V, 1 m)",
                    "abstand_m": "1",
                }
                zeilen = text.splitlines()[nr:]
                messung = _lies_viewer_schnell(zellen, zeilen, trenner)
                if messung is None:
                    rest = csv.reader(zeilen, delimiter=trenner)
                    messung = _lies_viewer(zellen, rest, nr + 1)
                return {**vorgaben, **angaben}, *messung
            if name == "azimut":
                kopf = [z.lower() for z in zellen]
                spalten, phasen = _spalten(kopf)
            elif name in ANGABEN:
                angaben[name] = f"{trenner} ".join(z for z in zellen[1:] if z)
            else:
                raise ValueError(
                    f"Zeile {nr}: „{zellen[0]}“ ist unbekannt. Vor der Kopfzeile mit „azimut“ sind "
                    f"nur diese Angaben erlaubt: {', '.join(ANGABEN)}"
                )
            continue
        zellen += [""] * (len(kopf) - len(zellen))
        ist_achspegel = zellen[0].lower() == "pegel_1m"
        if ist_achspegel:
            zellen[0] = zellen[1] = "0"
        noetig = [0, 1, *spalten.values(), *(() if ist_achspegel else phasen.values())]
        zahlen = {}
        for s in noetig:
            try:
                zahlen[s] = float(zellen[s].replace(",", "."))
            except ValueError:
                zahlen[s] = np.nan
            if not np.isfinite(zahlen[s]):
                raise ValueError(f"Zeile {nr}, Spalte '{kopf[s]}': '{zellen[s]}' ist keine Zahl")
        pegel = [zahlen[s] for s in spalten.values()]
        if ist_achspegel:
            pegel_1m = np.array(pegel)
        else:
            winkel.append([zahlen[0], zahlen[1]])
            werte.append(pegel + [zahlen[s] for s in phasen.values()])
    if not werte:
        raise ValueError("Tabelle fehlt: Kopfzeile mit azimut;elevation und Messwerte nötig")
    werte, anzahl = np.array(werte), len(spalten)
    phase = np.exp(1j * np.radians(werte[:, anzahl:])) if phasen else np.ones((len(werte), anzahl))
    return angaben, np.array(winkel), werte[:, :anzahl], phase, pegel_1m, list(spalten)


def _lies_viewer_schnell(kopf, zeilen, trenner):
    """Wie `_lies_viewer`, fuer vollstaendige Tabellen; None, wenn etwas daran auffaellt.

    Dann liest `_lies_viewer` Zeile fuer Zeile und nennt den Fehler.
    """
    if [z.lower() for z in kopf] != VIEWER_KOPF or not any(z.strip() for z in zeilen):
        return None
    if trenner != ",":
        zeilen = [z.replace(",", ".") for z in zeilen]
    try:
        tabelle = np.loadtxt(zeilen, delimiter=trenner, comments=None, ndmin=2)
    except ValueError:
        return None
    if not len(tabelle) or tabelle.shape[1] != len(VIEWER_KOPF) or not np.all(np.isfinite(tabelle)):
        return None
    unten, oben = tabelle[:, :2].min(axis=0), tabelle[:, :2].max(axis=0)
    if min(unten) < 0 or oben[0] >= 360 or oben[1] > 180:
        return None
    tabelle = tabelle[np.isin(tabelle[:, 2], TERZ_MITTENFREQUENZEN)]
    if not len(tabelle):
        return None
    baender, band = np.unique(tabelle[:, 2], return_inverse=True)
    if len(tabelle) % len(baender):
        return None
    # Ueblich ist Richtung fuer Richtung mit allen Frequenzen in derselben Reihenfolge
    tabelle = tabelle.reshape(-1, len(baender), len(VIEWER_KOPF))
    band = band.reshape(-1, len(baender))
    winkel = tabelle[:, :1, :2]
    if np.any(tabelle[:, :, :2] != winkel) or np.any(band != np.arange(len(baender))):
        return None
    if len(np.unique(winkel[:, 0], axis=0)) != len(winkel):
        return None
    nummern = [TERZ_MITTENFREQUENZEN.index(f) for f in baender]
    return _aus_viewer(winkel[:, 0], tabelle[:, :, 3], tabelle[:, :, 4], nummern)


def _lies_viewer(kopf, zeilen, erste_zeile):
    """Tabelle aus dem GLL Viewer; Rueckgabe wie `_lies` ohne die Angaben."""
    if [z.lower() for z in kopf] != VIEWER_KOPF:
        raise ValueError(f"Tabelle aus dem GLL Viewer braucht die Spalten {', '.join(VIEWER_KOPF)}")
    messungen = {}  # (Meridian, Parallele) -> {Bandnummer: (Pegel, Phase)}
    for nr, zeile in enumerate(zeilen, start=erste_zeile):
        if not any(z.strip() for z in zeile):
            continue
        try:
            meridian, parallele, frequenz, pegel, phase = (
                float(z.replace(",", ".")) for z in zeile
            )
        except ValueError:
            raise ValueError(f"Zeile {nr}: fünf Zahlen erwartet") from None
        if not np.all(np.isfinite([meridian, parallele, frequenz, pegel, phase])):
            raise ValueError(f"Zeile {nr}: fünf Zahlen erwartet")
        if not (0 <= meridian < 360 and 0 <= parallele <= 180):
            raise ValueError(f"Zeile {nr}: Meridian 0 bis unter 360, Parallele 0 bis 180 Grad")
        baender = messungen.setdefault((meridian, parallele), {})
        # Zwischenfrequenzen und Terzen oberhalb von 10 kHz rechnet Akufora nicht
        if frequenz in TERZ_MITTENFREQUENZEN:
            band = TERZ_MITTENFREQUENZEN.index(frequenz)
            if band in baender:
                raise ValueError(f"Zeile {nr}: Richtung und Frequenz kommen mehrfach vor")
            baender[band] = (pegel, phase)
    baender = sorted(set().union(*messungen.values()))
    if not baender:
        raise ValueError("Tabelle fehlt: keine Werte für Terzen von 20 Hz bis 10 kHz")
    if any(len(m) != len(baender) for m in messungen.values()):
        raise ValueError("Export unvollständig: Nicht jede Richtung hat alle Frequenzen")
    werte = np.array([[messung[b] for b in baender] for messung in messungen.values()])
    return _aus_viewer(np.array(list(messungen)), werte[:, :, 0], werte[:, :, 1], baender)


def _aus_viewer(richtungen, pegel, phase_grad, baender):
    """Rueckgabe von `_lies_viewer`; richtungen: Meridian und Parallele (R, 2) in Grad."""
    # Luecken wuerden sonst unbemerkt interpoliert, etwa nach einem abgebrochenen Export
    vorhanden = set(map(tuple, richtungen.tolist()))
    meridiane, parallelen = (np.unique(spalte) for spalte in richtungen.T)
    schritt = max(
        np.diff([*meridiane, meridiane[0] + 360]).max(), np.diff([0, *parallelen, 180]).max()
    )
    ringe = [p for p in parallelen if 0 < p < 180]
    if schritt > SCHRITT_GRAD or any((m, p) not in vorhanden for m in meridiane for p in ringe):
        raise ValueError(
            "Export unvollständig: Nötig ist die volle Kugel in Schritten bis "
            f"{SCHRITT_GRAD:g} Grad"
        )

    m, p = np.radians(richtungen).T
    seite = np.sin(p) * np.cos(m)
    hoehe = np.sin(p) * np.sin(m)
    winkel = np.degrees([np.arctan2(seite, np.cos(p)), np.arcsin(np.clip(hoehe, -1, 1))]).T
    return winkel, pegel, np.exp(1j * np.radians(phase_grad)), None, baender


def _spalten(kopf: list[str]) -> tuple[dict[int, int], dict[int, int]]:
    """Bandnummer -> Spalte, aufsteigend, fuer Pegel und Phase."""
    if len(kopf) < 2 or kopf[1] != "elevation":
        raise ValueError("Die zweite Spalte muss elevation heißen")
    pegel, phase = {}, {}
    for s, name in enumerate(kopf[2:], start=2):
        if not name:
            continue
        ziel = phase if name.startswith("p") else pegel
        try:
            band = TERZ_MITTENFREQUENZEN.index(float(name.removeprefix("p").replace(",", ".")))
        except ValueError:
            raise ValueError(f"Spalte '{name}' ist keine Terz-Nennfrequenz") from None
        if band in ziel:
            raise ValueError(f"Spalte '{name}' kommt mehrfach vor")
        ziel[band] = s
    if not pegel:
        raise ValueError("Keine Spalte mit Pegeln")
    if phase and phase.keys() != pegel.keys():
        raise ValueError("Phase muss für alle Frequenzen angegeben sein oder für keine")
    return dict(sorted(pegel.items())), dict(sorted(phase.items()))


def _auf_baender(werte: np.ndarray, baender: list[int], alle: np.ndarray) -> np.ndarray:
    return np.array([np.interp(alle, baender, zeile) for zeile in werte])


def _aus_schnitten(richtung: np.ndarray, pegel: np.ndarray, phase: np.ndarray) -> np.ndarray:
    """Ballon aus horizontaler und vertikaler Runde; pegel in dB relativ zur Achse."""
    x, y, z = rasterrichtungen().T
    ziel = np.degrees(np.arccos(np.clip(x, -1, 1)))
    radius2 = y**2 + z**2
    auf_achse = radius2 < 1e-12
    anteil_h = np.where(auf_achse, 0.5, y**2 / np.where(auf_achse, 1, radius2))
    summe_pegel, summe_phase = 0.0, 0.0
    for name, achse, quer, anteil in (
        ("horizontale", 1, 2, anteil_h),
        ("vertikale", 2, 1, 1 - anteil_h),
    ):
        seite = (y, z)[achse - 1]
        in_ebene = np.abs(richtung[:, quer]) < 1e-6
        haelften = [
            _haelfte(richtung[teil], pegel[teil], phase[teil])
            for teil in (
                in_ebene & (vorzeichen * richtung[:, achse] > -1e-6) for vorzeichen in (1, -1)
            )
        ]
        if haelften[0] is None and haelften[1] is None:
            raise ValueError(
                f"Die {name} Runde fehlt oder reicht nicht von 0 bis 180 Grad. Nötig ist die "
                "volle Kugel oder je eine Runde horizontal und vertikal"
            )
        if haelften[0] is None or haelften[1] is None:
            warnings.warn(f"Nur eine Hälfte der {name}n Runde gemessen, gespiegelt", stacklevel=3)
            haelften = [h or haelften[0] or haelften[1] for h in haelften]
        for vorne, (winkel, werte, faktoren) in zip((seite >= 0, seite < 0), haelften, strict=True):
            lage = np.interp(ziel, winkel, np.arange(len(winkel)))
            i = np.minimum(lage.astype(int), len(winkel) - 2)
            g = (lage - i)[:, None]
            gewicht = (anteil * vorne)[:, None]
            summe_pegel = summe_pegel + gewicht * ((1 - g) * werte[i] + g * werte[i + 1])
            drehung = einheitlich((1 - g) * faktoren[i] + g * faktoren[i + 1])
            summe_phase = summe_phase + gewicht * drehung
    return (10 ** (summe_pegel / 20) * einheitlich(summe_phase)).reshape(*RASTERFORM, -1)


def _haelfte(richtung, pegel, phase):
    """Winkel zur Achse, Pegel und Phase einer halben Runde, aufsteigend; None, wenn sie fehlt."""
    grad = np.round(np.degrees(np.arccos(np.clip(richtung[:, 0], -1, 1))), 3)
    winkel, gruppe = np.unique(grad, return_inverse=True)
    # Auf und hinter der Achse zaehlen Messungen zu beiden Haelften und sind allein keine Haelfte
    if len(winkel) < 3 or winkel[0] > ACHSE_GRAD or winkel[-1] < 180 - ACHSE_GRAD:
        return None
    if np.max(np.diff(winkel)) > SCHRITT_GRAD:
        warnings.warn(f"Messschritte bis {np.max(np.diff(winkel)):g} Grad sind grob", stacklevel=4)
    mittel = [
        np.array([w[gruppe == g].mean(axis=0) for g in range(len(winkel))]) for w in (pegel, phase)
    ]
    return winkel, mittel[0], einheitlich(mittel[1])
