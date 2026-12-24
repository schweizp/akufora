# SPDX-License-Identifier: GPL-3.0-or-later
"""Lautsprecherdaten aus SOFA-Dateien (AES69), Pflichtenheft F05.

Gelesen werden Messungen im Freifeld mit einem Empfaenger je Richtung, als Spektrum (Data.Real und
Data.Imag, z. B. FreeFieldDirectivityTF) oder als Impulsantwort (Data.IR, z. B. GeneralFIR).
Optional: Das Lesen uebernimmt sofar (MIT), zu installieren mit `pip install raumakustik[sofa]`.

Die Daten werden auf Terzbaender und ein festes Winkelraster umgerechnet. Betrag und Phase werden
getrennt interpoliert, damit Phasendrehungen zwischen den Messpunkten den Pegel nicht senken.
Die Phase gilt relativ zur Achse: Der Phasengang auf Achse entfaellt, Lautsprecher desselben Typs
summieren sich dadurch richtig, verschiedene Typen nur im Pegel genau.
"""

import warnings
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull, QhullError

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen
from raumakustik.direktschall import Quelle
from raumakustik.geometrie import gleiche_punkte

RASTER_GRAD = 2.5
LUECKE_GRAD = 45.0  # groessere Luecken zwischen den Messpunkten geben eine Warnung
ACHSE_GRAD = 5.0  # so weit darf die Messung "auf Achse" daneben liegen
ENTFERNUNG_MAX_M = 30.0  # darueber sind es vermutlich falsch beschriftete Winkel


def _einheitlich(komplex: np.ndarray) -> np.ndarray:
    betrag = np.abs(komplex)
    return np.where(betrag > 0, komplex / np.where(betrag > 0, betrag, 1), 1)


class Ballon:
    """Richtcharakteristik auf einem Winkelraster, als Funktion wie `niere` verwendbar.

    werte: komplex, Form (Elevation, Azimut, 28 Terzen), Elevation von -90 bis 90 Grad, Azimut ab 0
        gegen den Uhrzeigersinn ohne den Wert 360, jeweils im Abstand RASTER_GRAD.
    """

    def __init__(self, werte: np.ndarray):
        # Azimut 360 = 0 angehaengt; Betrag und Phasenfaktor (cos, sin) getrennt
        werte = np.concatenate([werte, werte[:, :1]], axis=1).astype(np.complex64)
        self._betrag, self._phase = np.abs(werte), _einheitlich(werte)

    def __call__(self, richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
        x, y, z = np.asarray(richtung, dtype=float).T
        zeile = (np.degrees(np.arcsin(np.clip(z, -1, 1))) + 90) / RASTER_GRAD
        spalte = np.degrees(np.arctan2(y, x)) % 360 / RASTER_GRAD
        band = np.interp(np.log(frequenz_hz), np.log(exakte_mittenfrequenzen()), np.arange(28))
        i, j, b = (
            np.minimum(lage.astype(int), anzahl - 2)
            for lage, anzahl in zip((zeile, spalte, band), self._betrag.shape, strict=True)
        )
        betrag, phase = 0.0, 0.0
        for di in (0, 1):
            for dj in (0, 1):
                winkel = np.abs(1 - di - (zeile - i)) * np.abs(1 - dj - (spalte - j))
                for db in (0, 1):
                    gewicht = winkel[:, None] * np.abs(1 - db - (band - b))
                    index = (i + di)[:, None], (j + dj)[:, None], b + db
                    betrag = betrag + gewicht * self._betrag[index]
                    phase = phase + gewicht * self._phase[index]
        return betrag * _einheitlich(phase)


@dataclass(frozen=True, eq=False)
class Lautsprecher:
    """Messdaten eines Lautsprechers.

    pegel_1m_db: Pegel auf Achse je Terz, auf 1 m umgerechnet; siehe `bezugspegel_db` in
        `lade_sofa`. bereich_hz: gemessener Bereich, ausserhalb gilt der Randwert.
    """

    name: str
    pegel_1m_db: np.ndarray
    richtcharakteristik: Ballon
    bereich_hz: tuple[float, float]
    lizenz: str
    herkunft: str

    def quelle(self, position_m, **angaben) -> Quelle:
        """Quelle an einem Ort; angaben: Ausrichtung, Verstaerkung usw. wie bei `Quelle`."""
        angaben = {"pegel_1m_db": self.pegel_1m_db, **angaben}
        return Quelle(position_m, richtcharakteristik=self.richtcharakteristik, **angaben)


def lade_sofa(
    pfad: str | Path,
    messung: int | None = None,
    bezugspegel_db: float = 94.0,
    positionen: Callable[[np.ndarray], np.ndarray] | None = None,
) -> Lautsprecher:
    """Liest einen Lautsprecher aus einer SOFA-Datei.

    messung: Nummer der Messung (ab 0), noetig bei Dateien mit mehreren Messungen, etwa eine je
        Einheit eines Mehrwegsystems.
    bezugspegel_db: Pegel, der dem Zahlenwert 1 in der Datei entspricht. 94 dB gilt fuer Daten in
        Pa. SOFA schreibt keinen Bezug vor; nicht kalibrierte Daten ergeben falsche Pegel.
    positionen: ersetzt falsch beschriftete Messpositionen. Bekommt die Zahlen der Datei (R, 3)
        und liefert Azimut (gegen den Uhrzeigersinn) und Elevation in Grad und Abstand in m.
    """
    try:
        import sofar
    except ImportError as fehler:
        raise ImportError(
            "Fuer SOFA-Dateien fehlt sofar: pip install raumakustik[sofa]"
        ) from fehler

    # Ohne Pruefung lesen: Viele veroeffentlichte Dateien verletzen die Norm in Nebensachen
    sofa = sofar.read_sofa(str(pfad), verify=False, verbose=False)
    art = sofa.GLOBAL_DataType
    if not art.startswith(("TF", "FIR")):
        raise ValueError(f"SOFA-Datentyp {art} wird nicht unterstuetzt, nur TF und FIR")
    daten = sofa.Data_Real if art.startswith("TF") else sofa.Data_IR
    anzahl = daten.shape[0]
    if messung is None:
        if anzahl > 1:
            raise ValueError(f"Datei enthaelt {anzahl} Messungen, messung (ab 0) angeben")
        messung = 0
    if not 0 <= messung < anzahl:
        raise ValueError(f"messung muss zwischen 0 und {anzahl - 1} liegen")

    richtung, abstand = _richtungen(sofa, messung, positionen)
    if len(richtung) != daten.shape[1] or len(richtung) < 4:
        raise ValueError("Datei braucht einen Empfaenger je Richtung")
    auf_achse = int(np.argmax(richtung[:, 0]))
    if richtung[auf_achse, 0] < np.cos(np.radians(ACHSE_GRAD)):
        raise ValueError("Keine Messung auf der Achse des Lautsprechers (SourceView)")

    if art.startswith("TF"):
        frequenz = np.ravel(sofa.N).astype(float)
        spektren = _auswahl(sofa.Data_Real, messung) + 1j * _auswahl(sofa.Data_Imag, messung)
        if not np.any(spektren.imag) and np.any(spektren.real < 0):
            warnings.warn(
                "Imaginaerteil ist ueberall 0, Vorzeichen wechseln: Vermutlich fehlt er in der "
                "Datei, Pegel und Phase sind dann falsch",
                stacklevel=2,
            )
        energie, kreuz = _terzen(frequenz, spektren, spektren[auf_achse])
        bereich = float(frequenz[frequenz > 0].min()), float(frequenz.max())
    else:
        rate = float(np.ravel(sofa.Data_SamplingRate)[0])
        energie, kreuz = _terzen_aus_impulsantworten(
            _auswahl(sofa.Data_IR, messung), rate, _verzoegerung(sofa, messung), auf_achse
        )
        bereich = rate / daten.shape[-1], rate / 2
    energie = energie * abstand[:, None] ** 2
    achse = energie[auf_achse]
    if not np.all(np.isfinite(energie)) or np.any(achse <= 0):
        raise ValueError("Messung auf Achse ist in einzelnen Terzen leer oder ungueltig")

    faktor = np.sqrt(energie / achse) * _einheitlich(kreuz)
    return Lautsprecher(
        name=str(sofa.GLOBAL_Title or Path(pfad).stem),
        pegel_1m_db=10 * np.log10(achse) + bezugspegel_db,
        richtcharakteristik=Ballon(_raster(richtung, faktor)),
        bereich_hz=bereich,
        lizenz=str(sofa.GLOBAL_License),
        herkunft="; ".join(
            str(x)
            for x in (
                sofa.GLOBAL_Organization,
                getattr(sofa, "GLOBAL_DatabaseName", ""),
                Path(pfad).name,
            )
            if x
        ),
    )


def _auswahl(feld: np.ndarray, messung: int) -> np.ndarray:
    """Daten einer Messung, Form (R, N); bei mehreren Emittern (M, R, E, N) nicht eindeutig."""
    feld = np.asarray(feld)
    if feld.ndim == 4:
        if feld.shape[2] != 1:
            raise ValueError("Dateien mit mehreren Emittern je Messung werden nicht unterstuetzt")
        feld = feld[:, :, 0]
    return feld[messung]


def _verzoegerung(sofa, messung: int) -> np.ndarray:
    """Data.Delay je Empfaenger in Abtastwerten."""
    werte = np.nan_to_num(np.asarray(getattr(sofa, "Data_Delay", 0.0), dtype=float))
    werte = np.atleast_2d(werte)
    return np.ravel(werte[min(messung, len(werte) - 1)])


def _ortsvektoren(sofa, name: str, messung: int) -> np.ndarray:
    """Eine Positionsangabe (…, 3) kartesisch; M steht vorne oder als dritte Achse."""
    werte = np.asarray(getattr(sofa, name), dtype=float)
    if werte.ndim == 3:
        werte = werte[:, :, min(messung, werte.shape[2] - 1)]
    elif werte.ndim == 1:
        werte = werte[None]
    elif name != "ReceiverPosition" and name != "EmitterPosition":
        werte = werte[min(messung, len(werte) - 1)][None]
    # Up hat keinen eigenen Typ, es gilt der von View
    typ = getattr(sofa, f"{name}_Type", None) or getattr(
        sofa, name.replace("Up", "View") + "_Type", "cartesian"
    )
    return _kartesisch(werte) if typ == "spherical" else werte


def _kartesisch(kugel: np.ndarray) -> np.ndarray:
    azimut, elevation = np.radians(kugel[:, 0]), np.radians(kugel[:, 1])
    return kugel[:, 2:3] * np.column_stack(
        [np.cos(elevation) * np.cos(azimut), np.cos(elevation) * np.sin(azimut), np.sin(elevation)]
    )


def _achsen(sofa, objekt: str, messung: int) -> np.ndarray:
    """Spalten vorne, links, oben aus View und Up; ohne Angabe die Raumachsen."""
    if not hasattr(sofa, f"{objekt}View"):
        return np.eye(3)
    vorne = _ortsvektoren(sofa, f"{objekt}View", messung)[0]
    vorne = vorne / np.linalg.norm(vorne)
    oben = np.array([0.0, 0.0, 1.0])
    if hasattr(sofa, f"{objekt}Up"):
        oben = _ortsvektoren(sofa, f"{objekt}Up", messung)[0]
    links = np.cross(oben, vorne)
    if np.linalg.norm(links) < 1e-6:
        raise ValueError(f"{objekt}View und {objekt}Up sind parallel")
    links /= np.linalg.norm(links)
    return np.column_stack([vorne, links, np.cross(vorne, links)])


def _richtungen(sofa, messung: int, positionen) -> tuple[np.ndarray, np.ndarray]:
    """Einheitsvektoren (R, 3) im System des Lautsprechers und Abstaende in m."""
    if positionen is not None:
        roh = np.asarray(sofa.ReceiverPosition, dtype=float)
        roh = roh[:, :, min(messung, roh.shape[2] - 1)] if roh.ndim == 3 else np.atleast_2d(roh)
        vektor = _kartesisch(np.asarray(positionen(roh), dtype=float))
    else:
        empfaenger = _ortsvektoren(sofa, "ReceiverPosition", messung)
        vektor = empfaenger @ _achsen(sofa, "Listener", messung).T
        vektor = vektor + _ortsvektoren(sofa, "ListenerPosition", messung)
        vektor = vektor - _ortsvektoren(sofa, "SourcePosition", messung)
        vektor = vektor @ _achsen(sofa, "Source", messung)
    abstand = np.linalg.norm(vektor, axis=1)
    if np.any(abstand <= 0) or np.any(abstand > ENTFERNUNG_MAX_M):
        raise ValueError(
            f"Messabstand {abstand.min():.3g} bis {abstand.max():.3g} m ist nicht plausibel; "
            "vermutlich sind Winkel als Meter beschriftet, dann `positionen` angeben"
        )
    return vektor / abstand[:, None], abstand


def _terzen(frequenz, spektren, achse) -> tuple[np.ndarray, np.ndarray]:
    """Mittlere Energie je Terz (R, 28) und Kreuzspektrum zur Achse, dessen Phase zaehlt."""
    mitten = exakte_mittenfrequenzen()
    unten, oben = bandgrenzen(mitten)
    energie = np.empty((len(spektren), len(mitten)))
    kreuz = np.empty(energie.shape, dtype=complex)
    gueltig = frequenz > 0
    log_f = np.log(frequenz[gueltig])
    if np.any(np.diff(log_f) <= 0):
        raise ValueError("Frequenzen der SOFA-Datei steigen nicht an")
    for b in range(len(mitten)):
        im_band = (frequenz >= unten[b]) & (frequenz < oben[b])
        if np.count_nonzero(im_band) >= 3:
            teil, bezug = spektren[:, im_band], achse[im_band]
            energie[:, b] = np.mean(np.abs(teil) ** 2, axis=1)
            kreuz[:, b] = np.mean(teil * np.conj(bezug), axis=1)
            continue
        # Grobe Stuetzstellen, meist selbst Terzen: ueber log(f) interpolieren
        lage = np.interp(np.log(mitten[b]), log_f, np.arange(len(log_f)))
        k = min(int(lage), len(log_f) - 1)
        k2, anteil = min(k + 1, len(log_f) - 1), lage - k
        s, a = spektren[:, gueltig], achse[gueltig]
        energie[:, b] = ((1 - anteil) * np.abs(s[:, k]) + anteil * np.abs(s[:, k2])) ** 2
        kreuz[:, b] = (1 - anteil) * _einheitlich(s[:, k] * np.conj(a[k])) + anteil * _einheitlich(
            s[:, k2] * np.conj(a[k2])
        )
    return energie, kreuz


def _terzen_aus_impulsantworten(antworten, rate_hz, verzoegerung, auf_achse):
    laenge = max(antworten.shape[-1], int(rate_hz))  # hoechstens 1 Hz Abstand
    f = np.fft.rfftfreq(laenge, 1 / rate_hz)
    f_max = bandgrenzen(exakte_mittenfrequenzen())[1][-1]
    f = f[f <= f_max]
    verzoegerung = np.broadcast_to(verzoegerung, len(antworten))

    def spektren(teil):
        drehung = np.exp(-2j * np.pi * np.outer(verzoegerung[teil] / rate_hz, f))
        return np.fft.rfft(antworten[teil], laenge, axis=1)[:, : len(f)] * drehung

    achse = spektren(slice(auf_achse, auf_achse + 1))[0]
    teile = [slice(i, i + 256) for i in range(0, len(antworten), 256)]
    energie, kreuz = zip(*(_terzen(f, spektren(t), achse) for t in teile), strict=True)
    return np.concatenate(energie), np.concatenate(kreuz)


def _raster(richtung: np.ndarray, werte: np.ndarray) -> np.ndarray:
    """Interpoliert Messrichtungen (R, 3) auf das Winkelraster, linear auf Dreiecken."""
    # Mehrfach gemessene Richtungen (oft der Pol) mitteln
    erste, gruppe = np.unique(gleiche_punkte(richtung, 1e-4), return_inverse=True)
    anzahl = np.bincount(gruppe)[:, None]
    richtung = richtung[erste]
    betrag, phase = (np.zeros((len(erste), werte.shape[1]), dtype=complex) for _ in range(2))
    np.add.at(betrag, gruppe, np.abs(werte))
    np.add.at(phase, gruppe, _einheitlich(werte))
    betrag, phase = betrag.real / anzahl, _einheitlich(phase)

    fehlt = "Messrichtungen umschliessen den Lautsprecher nicht, eine volle Kugel ist noetig"
    try:
        huelle = ConvexHull(richtung)
    except QhullError as fehler:
        raise ValueError(fehlt) from fehler
    tiefe = -huelle.equations[:, 3]  # Abstand der Dreiecke vom Mittelpunkt
    if tiefe.min() < 0.05:
        raise ValueError(fehlt)
    luecke = 2 * np.degrees(np.arccos(np.clip(tiefe.min(), 0, 1)))
    if luecke > LUECKE_GRAD:
        warnings.warn(f"Messrichtungen haben Luecken bis {luecke:.0f} Grad", stacklevel=3)

    elevation = np.arange(-90, 90 + RASTER_GRAD / 2, RASTER_GRAD)
    azimut = np.arange(0, 360, RASTER_GRAD)
    e, a = (x.ravel() for x in np.meshgrid(elevation, azimut, indexing="ij"))
    ziel = _kartesisch(np.column_stack([a, e, np.ones(len(a))]))
    # Richtung als Mischung der drei Ecken: nur im getroffenen Dreieck sind alle Anteile positiv.
    # Der Vergleich der Ebenen genuegt nicht, weil oft mehrere Dreiecke in einer Ebene liegen.
    umkehr = np.linalg.inv(np.swapaxes(richtung[huelle.simplices], 1, 2)).transpose(1, 0, 2)
    block = max(1, 10_000_000 // len(huelle.simplices))
    ecken, gewicht = [], []
    for i in range(0, len(ziel), block):
        anteile = np.stack([ziel[i : i + block] @ u.T for u in umkehr])  # (3, P, Dreiecke)
        # Der Strahl in Gegenrichtung ergibt lauter negative Anteile
        bezogen = anteile.min(axis=0) / np.abs(anteile).sum(axis=0)
        bestes = np.argmax(bezogen, axis=1)
        ecken.append(huelle.simplices[bestes])
        gewicht.append(anteile[:, np.arange(len(bestes)), bestes].T)
    ecken, gewicht = np.concatenate(ecken), np.maximum(np.concatenate(gewicht), 0)
    gewicht /= gewicht.sum(axis=1, keepdims=True)
    b = np.einsum("pe,pef->pf", gewicht, betrag[ecken])
    p = np.einsum("pe,pef->pf", gewicht, phase[ecken])
    return (b * _einheitlich(p)).reshape(len(elevation), len(azimut), -1)
