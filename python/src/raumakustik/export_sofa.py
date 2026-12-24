# SPDX-License-Identifier: GPL-3.0-or-later
"""Impulsantworten als SOFA-Datei (AES69), Konvention SingleRoomSRIR (Pflichtenheft, "Exporte").

Optional: Das Schreiben uebernimmt sofar (MIT), zu installieren mit `pip install raumakustik[sofa]`.

Aufbau: je Hoerplatz eine Messung (M) mit einem Mikrofon (R = 1). Die Impulsantworten gelten fuer
alle aktiven Lautsprecher zusammen; mehrere sind deshalb Strahler (Emitter) einer Quelle, deren Ort
die Mitte der Lautsprecher ist. Koordinaten sind die des Raums in m.
"""

import shutil
import tempfile
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from raumakustik.benutzerdatenbank import _ersetze
from raumakustik.export_daten import _waehle
from raumakustik.impulsantwort import Impulsantwort
from raumakustik.projekt import Projekt, _programmversion

BEMERKUNG = (
    "Simulated, not measured. Data.IR is sound pressure in Pa; its Fourier transform (sum over "
    "samples) is the RMS pressure in Pa of a tone at the source level. All emitters radiate "
    "simultaneously. Sample 0 is the time of the signal, propagation delay is included."
)


def exportiere_sofa(
    projekt: Projekt,
    ergebnis: str,
    pfad: str | Path,
    plaetze: str | int | Sequence[str | int] | None = None,
    lizenz: str = "",
    organisation: str = "",
):
    """Schreibt die Impulsantworten eines Ergebnisses in eine SOFA-Datei.

    pfad: mit der Endung .sofa. plaetze: wie bei `Projekt.zeichne_diagramm`, ohne Angabe alle.
    lizenz: Nutzungsbedingungen, etwa "CC BY 4.0"; ohne Angabe steht in der Datei, dass keine
        genannt ist. organisation: Urheber der Daten.
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() != ".sofa":
        raise ValueError("SOFA-Dateien brauchen die Endung .sofa")
    e, nummern, orte = _waehle(projekt, ergebnis, plaetze)
    if not isinstance(e.daten, Impulsantwort):
        raise ValueError(f"Ergebnis '{ergebnis}' enthaelt keine Impulsantwort")
    try:
        import sofar
    except ImportError as fehler:
        raise ImportError(
            "Fuer SOFA-Dateien fehlt sofar: pip install raumakustik[sofa]"
        ) from fehler

    sofa = sofar.Sofa("SingleRoomSRIR")
    sofa.GLOBAL_Title = f"{projekt.name}: {ergebnis}"
    sofa.GLOBAL_ApplicationName = "raumakustik"
    sofa.GLOBAL_ApplicationVersion = _programmversion()
    sofa.GLOBAL_Comment = BEMERKUNG
    sofa.GLOBAL_Origin = f"Simulation, {e.datum}"
    sofa.GLOBAL_Organization = organisation
    if lizenz:
        sofa.GLOBAL_License = lizenz
    sofa.GLOBAL_RoomType = "reverberant"
    sofa.GLOBAL_RoomDescription = projekt.beschreibung
    sofa.RoomTemperature = projekt.luft.temperatur_c + 273.15
    for feld in ("RoomCornerA", "RoomCornerB", "RoomCorners", "MeasurementDate"):
        sofa.delete(feld)
    if projekt.raum.pruefe():
        sofa.delete("RoomVolume")
    else:
        sofa.RoomVolume = projekt.raum.volumen_m3

    sofa.ListenerPosition = orte
    # Eigenes Feld: ReceiverDescriptions je Messung laesst die Norm zu, sofar schreibt es aber nicht
    namen = np.array(list(nummern), dtype=str)[:, None]
    sofa.add_variable("ListenerDescriptions", namen, "string", "MS")
    _setze_quellen(sofa, projekt.aktive_quellen())
    sofa.Data_IR = e.daten.druck_pa[list(nummern.values()), None].astype(float)
    sofa.Data_SamplingRate = e.daten.abtastrate_hz

    with tempfile.TemporaryDirectory() as ordner:  # sofar besteht auf der Endung .sofa
        vorlaeufig = Path(ordner, "datei.sofa")
        sofar.write_sofa(str(vorlaeufig), sofa)  # prueft gegen die Norm
        _ersetze(pfad, lambda ziel: shutil.copyfile(vorlaeufig, ziel))


def _setze_quellen(sofa, quellen):
    """Ein Lautsprecher ist selbst die Quelle, mehrere sind Strahler um ihre Mitte."""
    positionen = np.array([q.position_m for q in quellen.values()], dtype=float)
    achsen = np.array([q.drehmatrix() for q in quellen.values()])  # Spalten vorne, links, oben
    vorne, oben = achsen[:, :, 0], achsen[:, :, 2]
    einer = len(quellen) == 1
    anzahl = len(sofa.ListenerPosition)
    sofa.SourcePosition = np.tile(positionen.mean(axis=0), (anzahl, 1))
    if einer:
        sofa.SourceView, sofa.SourceUp = vorne, oben
        vorne, oben = np.eye(3)[:1], np.eye(3)[2:]  # Strahler relativ zur Quelle
    sofa.EmitterPosition_Type, sofa.EmitterPosition_Units = "cartesian", "metre"
    sofa.EmitterPosition = (positionen - positionen.mean(axis=0))[..., None]
    sofa.EmitterView, sofa.EmitterUp = vorne[..., None], oben[..., None]
    sofa.EmitterDescriptions = np.array(list(quellen), dtype=str)[:, None]
    sofa.GLOBAL_SourceDescription = ", ".join(quellen)
