# Exporting tables (CSV) and impulse responses (WAV, SOFA)

[Deutsche Fassung](../export-daten.md)

```python
projekt.berechne("Hörplätze")
projekt.berechne("Breitband", "impulsantwort")

projekt.exportiere_csv("Hörplätze", "kennwerte.csv")                    # one row per position
projekt.exportiere_csv("Hörplätze", "terzen.csv", "terzwerte")          # 28 third-octave bands
projekt.exportiere_csv("Breitband", "verlauf.csv", "frequenzgang")      # 1/12 octave
projekt.exportiere_wav("Breitband", "impulsantworten")                  # folder
projekt.exportiere_sofa("Breitband", "saal.sofa", lizenz="CC BY 4.0")
```

With `plaetze="Reihe 5"` only single positions, as for [diagrams](diagramme.md). The program rejects out-of-date results.

## Tables

| Type | Structure | Works with |
| --- | --- | --- |
| `uebersicht` (overview, default) | location and overall level per position, plus T30, EDT, C80, D50 and STI as single numbers, with `impulsantwort` also [IACC](publikum.md#similarity-at-both-ears-iacc) early and late | all results; parameters only with reverberation |
| `terzwerte` (third-octave values) | one row per position and quantity, bands as columns: level, T20, T30, EDT, C50, C80, D50, Ts, with `blick_m` also LF | as above |
| `frequenzgang` (frequency response) | one row per frequency, positions as columns | method `impulsantwort` |

- **Excel and LibreOffice:** The files use semicolon and decimal comma. For a program set to English give `sprache="en"`, which uses comma and decimal point.
- **Empty cells:** Value cannot be evaluated, was not calculated or no sound at the position.
- **Parameters as single numbers** as in the [report](report.md): mean of the octaves 500 Hz and 1 kHz. The STI column states
  [speech level and background noise](publikum.md#speech-intelligibility-with-background-noise).
- If a name starts with `=`, `+`, `-` or `@`, the table puts an apostrophe before it. Otherwise Excel would read it as a formula.

## Impulse responses as WAV

One file per position, “Result - Position.wav”, mono, 32-bit floating point, 48 kHz (or the sampling rate of the calculation). Characters not allowed in file names become `_`.

- **Common reference:** The loudest peak of all exported positions has the value 1. Level differences between the positions are thus kept. If you need absolute levels, take the pressure
  in Pa from the table “Result.csv” in the same folder; it also contains location, file and first arrival.
- **Reference when comparing two variants:** Each export has its own reference, so use the pressure from the table for this too.
- **Time 0** is the moment of the signal. The travel time to the position is therefore at the beginning.
- **Listening:** In a reverb program (convolution reverb), dry music or speech sounds as it does at the position, in mono and without a sense of direction. With directions, for
  headphones, use [the window](oberflaeche.md#listening-at-a-position) or Python:

  ```python
  from akufora import falte, gezupft, lade_kopf, speichere_stereo

  ohren = projekt.ohrantworten("Impulsantwort", "Reihe 3")  # measured with kopf=lade_kopf("hrtf.sofa")
  ton = falte(gezupft(), ohren)
  speichere_stereo("reihe3.wav", 0.9 * ton / abs(ton).max(), 48_000)
  ```
- Above the limit of the wave calculation, the reverberation is modelled statistically, see [Validation](../validierung.md) (German).

## Impulse responses as SOFA

All positions in one file, with locations and absolute sound pressure, for research and programs that read SOFA (AES69). Needs sofar: `pip install "akufora[sofa]"`. For listening and
simple measurement programs, WAV is the better choice.

| Field | Content |
| --- | --- |
| `SOFAConventions` | `SingleRoomSRIR`: one measurement with one microphone per listening position |
| `Data.IR` | Sound pressure in Pa. The standard has no field for the unit, it is given in `Comment` |
| `ListenerPosition`, `ListenerDescriptions` | Locations in room coordinates (m) and names of the positions; the names are an additional field of ours |
| `SourcePosition`, `SourceView`, `SourceUp` | Location and aiming of the loudspeaker |
| `EmitterPosition`, `EmitterView`, `EmitterDescriptions` | with several active loudspeakers each one, relative to their centre (`SourcePosition`) |
| `RoomVolume`, `RoomTemperature` | Volume only for a closed room model |

- **Several loudspeakers** play together in the impulse responses. For one file per loudspeaker, first call `projekt.solo("Links")` and recalculate.
- **Licence:** If you give none, the file says that none is stated. `organisation` names the author.
- **Passing it on:** The file does not contain loudspeaker data, but it does contain names, locations and the calculated effect in the room.
