# SPDX-License-Identifier: GPL-3.0-or-later
"""Beschriftungen in Karten, Diagrammen, 3D-Ansicht und Report auf Deutsch oder Englisch.

Im Programm steht der deutsche Text, `ENGLISCH` enthaelt die Uebersetzung dazu.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

SPRACHEN = ("de", "en")
#: Sprache ohne `textsprache`; das Fenster setzt sie, damit sie auch in seinen Rechenprozessen gilt
UMGEBUNG = "AKUFORA_SPRACHE"
_aktuell: ContextVar[str | None] = ContextVar("textsprache", default=None)


def grundsprache() -> str:
    return "en" if os.environ.get(UMGEBUNG) == "en" else "de"


def _sprache() -> str:
    return _aktuell.get() or grundsprache()


@contextmanager
def textsprache(kuerzel: str) -> Iterator[None]:
    """Sprache aller Beschriftungen im with-Block: "de" oder "en".

    Namen aus dem Projekt und Quellenangaben bleiben, wie sie sind; Fehlermeldungen sind deutsch.
    """
    if kuerzel not in SPRACHEN:
        raise ValueError(f"Sprache '{kuerzel}' gibt es nicht: {', '.join(SPRACHEN)}")
    vorher = _aktuell.set(kuerzel)
    try:
        yield
    finally:
        _aktuell.reset(vorher)


def uebersetze(text: str, **werte) -> str:
    """Text in der aktuellen Sprache; werte ersetzen wie bei `str.format` die Platzhalter.

    Ohne Uebersetzung bleibt der Text deutsch.
    """
    if _sprache() == "en":
        text = ENGLISCH.get(text, text)
    return text.format(**werte) if werte else text


def zahlentext(text: str) -> str:
    """Zahlen in Python-Schreibweise mit Dezimalzeichen der Sprache und echtem Minuszeichen."""
    if _sprache() == "de":
        text = text.translate({ord(","): ".", ord("."): ","})
    return text.replace("-", "\N{MINUS SIGN}")


ENGLISCH = {
    # Karten und 3D-Ansicht
    "Mittel {mittel}{e}; Bereich {unten} bis {oben}{e}": (
        "Mean {mittel}{e}; range {unten} to {oben}{e}"
    ),
    "{unten} bis {oben}": "{unten} to {oben}",
    "ab {unten}": "from {unten}",
    "bis {oben}": "up to {oben}",
    "unter {grenze}": "below {grenze}",
    "über {grenze}": "above {grenze}",
    "; {anteil} % im Ziel ({bereich}{e}), übrige schraffiert": (
        "; {anteil}% on target ({bereich}{e}), others hatched"
    ),
    "; {anteil} % im Toleranzband": "; {anteil}% within tolerance band",
    " um das Mittel ({ziel})": " around the mean ({ziel})",
    " um den Median ({ziel})": " around the median ({ziel})",
    "; {anzahl} Plätze ohne Wert": "; {anzahl} positions without value",
    "Strecke ab ({x} m; {y} m) in m": "Distance from ({x} m; {y} m) in m",
    "{ort}: {was}, „{name}“ minus „{vergleich}“": "{ort}: {was}, “{name}” minus “{vergleich}”",
    "{projekt}: Blick von {platz}": "{projekt}: view from {platz}",
    "Direktschall dB(A), 20 Hz bis 10 kHz": "Direct sound dB(A), 20 Hz to 10 kHz",
    "Summenpegel dB(A), 20 Hz bis 10 kHz": "Overall level dB(A), 20 Hz to 10 kHz",
    "Summenpegel unbewertet, 20 bis {bis} Hz": "Overall level unweighted, 20 to {bis} Hz",
    # Diagramme
    "Frequenzgang": "Frequency response",
    "Nachhallzeit": "Reverberation time",
    "Energie-Zeit-Kurve": "Energy-time curve",
    "Impulsantwort": "Impulse response",
    "Reflektogramm: {platz}": "Reflectogram: {platz}",
    "{ort}, Platz {nummer}": "{ort}, position {nummer}",
    "Frequenz in Hz": "Frequency in Hz",
    "Pegel in dB re 20 µPa": "Level in dB re 20 µPa",
    "Pegel in dB(A)": "Level in dB(A)",
    "Pegel in dB, Terz {band}Hz": "Level in dB, {band}Hz third-octave band",
    "Pegel relativ zum Direktschall in dB": "Level relative to direct sound in dB",
    "Pegel relativ zur ersten Ankunft in dB": "Level relative to first arrival in dB",
    ", Terz {band}Hz": ", {band}Hz third-octave band",
    "; 0 dB = {weg}, {pegel} {einheit}": "; 0 dB = {weg}, {pegel} {einheit}",
    "Pegel in dB, Höchstwert = 0": "Level in dB, maximum = 0",
    "Nachhallzeit in s": "Reverberation time in s",
    "Schalldruck in Pa": "Sound pressure in Pa",
    "Zeit nach der ersten Ankunft in ms": "Time after first arrival in ms",
    "Erste Ankunft nach {beginn} ms": "First arrival after {beginn} ms",
    "; Spitze {spitze} ms danach": "; peak {spitze} ms later",
    "; kein Direktschall": "; no direct sound",
    "; {anzahl} Ankünfte außerhalb des Bildes": "; {anzahl} arrivals outside the plot",
    "Alle Terzen, unbewertet": "All third-octave bands, unweighted",
    "Terz {band}Hz": "{band}Hz third-octave band",
    "Terzen {von}Hz bis {bis}Hz": "third-octave bands {von}Hz to {bis}Hz",
    "{groesse}, Mittel der {terzen}": "{groesse}, mean of the {terzen}",
    "Pegel dB(A)": "Level dB(A)",
    "Pegel unbewertet": "Level unweighted",
    "Anteil der Fläche": "Share of area",
    "STI: je Variante mit ihrem Sprachpegel und Störgeräusch": (
        "STI: each variant with its own speech level and background noise"
    ),
    "–: an keinem Platz auswertbar.": "–: no result at any position.",
    "Variante": "Variant",
    "Mittel": "Mean",
    "Std.-Abw.": "Std. dev.",
    "Mittel − Std.-Abw.": "Mean − std. dev.",
    "im Ziel": "in target",
    "Alle zusammen": "All together",
    "Fläche": "Area",
    "{anzahl} Publikumsflächen": "{anzahl} audience areas",
    "Publikumsflächen im Vergleich": "Audience areas compared",
    "Frequenzgang je Publikumsfläche": "Frequency response per audience area",
    "Nachhallzeit je Publikumsfläche": "Reverberation time per audience area",
    "Verteilung je Publikumsfläche": "Distribution per audience area",
    "Direktschall und Reflexionen": "Direct sound and reflections",
    "Wellenrechnung": "Wave simulation",
    "Nachhall und Kennwerte": "Reverberation and parameters",
    "Breitband-Impulsantwort": "Broadband impulse response",
    "; ohne {flaechen}": "; without {flaechen}",
    "Punkt: Median, Kasten: 25 bis 75 %, Linie: 5 bis 95 % der Fläche": (
        "Dot: median, box: 25 to 75 %, line: 5 to 95 % of the area"
    ),
    "Linie: Median der Plätze je Terz, Band: 10 bis 90 % der Plätze": (
        "Line: median of the positions per third-octave band, shading: 10 to 90 % of the positions"
    ),
    "Mittel ± Standardabweichung. „Alle zusammen“ ist nach Quadratmetern gewichtet, das "
    "Raster der Flächen spielt dafür keine Rolle.": (
        "Mean ± standard deviation. “All together” is weighted by square metres, so the grid of "
        "the areas does not matter."
    ),
    "Minimum": "Minimum",
    "Maximum": "Maximum",
    "Standardabweichung": "Standard deviation",
    "Unterschied zu „{name}“": "Difference from “{name}”",
    "Mittel über alle Plätze, in Klammern der Unterschied zu „{name}“.": (
        "Mean of all positions, difference from “{name}” in brackets."
    ),
    "{name} (stumm: {elemente})": "{name} (muted: {elemente})",
    "Gain je Element: {gains} dB": "Gain per element: {gains} dB",
    "Element {nr}: {filter}": "Element {nr}: {filter}",
    "{anzahl} × {typ}": "{anzahl} × {typ}",
    "Unterkante {z} m": "Bottom edge {z} m",
    "Line-Array": "Line array",
    "Elemente": "Elements",
    "Splay in °": "Splay in °",
    "Ort: vordere Oberkante des obersten Elements, dessen Neigung ist angegeben. "
    "Splay-Winkel von oben nach unten.": (
        "Position: front top edge of the top element, whose tilt is given. "
        "Splay angles from top to bottom."
    ),
    "Standardabweichung\n{wert}": "Standard deviation\n{wert}",
    "ohne Wert": "no value",
    "kein Schall": "no sound",
    "{name}\nMedian: {median}\n25 bis 75 %: {q1} bis {q3}\n5 bis 95 %: {unten} bis {oben}": (
        "{name}\nMedian: {median}\n25 to 75 %: {q1} to {q3}\n5 to 95 %: {unten} to {oben}"
    ),
    "Energie je Zeitschritt": "Energy per time step",
    "Abklingkurve": "Decay curve",
    "Direktschall": "Direct sound",
    "1. Ordnung": "1st order",
    "2. Ordnung": "2nd order",
    "ab 3. Ordnung": "3rd order and above",
    " u. a.": " and others",
    # Tabellen
    "{platz}, Pegel in dB": "{platz}, level in dB",
    "Pegel": "Level",
    "Größe": "Quantity",
    "Einheit": "Unit",
    "Datei": "File",
    "Abtastrate in Hz": "Sample rate in Hz",
    "Druck in Pa bei Wert 1": "Pressure in Pa at value 1",
    "Erste Ankunft in ms": "First arrival in ms",
    # Report: Projekt und Raum
    "Raumakustik-Simulation mit Akufora, {tag:%d.%m.%Y}": (
        "Room acoustics simulation with Akufora, {tag:%Y-%m-%d}"
    ),
    "{tag:%d.%m.%Y}, {version}": "{tag:%Y-%m-%d}, {version}",
    "Raum": "Room",
    "Projekt und Raum": "Project and room",
    "Äußere Maße (x, y, z)": "Outer dimensions (x, y, z)",
    "Volumen": "Volume",
    "nicht bestimmbar, das Raummodell ist nicht geschlossen": (
        "cannot be determined, the room model is not closed"
    ),
    "Oberfläche": "Surface area",
    "Luft": "Air",
    "{temperatur} °C, {feuchte} % relative Feuchte, {druck} kPa": (
        "{temperatur} °C, {feuchte}% relative humidity, {druck} kPa"
    ),
    "Publikumsfläche {name}": "Audience area {name}",
    "{flaeche} m², Ohrhöhe {hoehe} m über dem Boden": (
        "{flaeche} m², ear height {hoehe} m above floor"
    ),
    "Raster {raster} m": "grid {raster} m",
    "Berechnungen": "Calculations",
    "Ergebnis": "Result",
    "Plätze": "Positions",
    "Verfahren": "Method",
    "Datum, Version": "Date, version",
    "{anzahl} Hörplätze": "{anzahl} listening positions",
    "Direktschall, Quellen phasenrichtig summiert, ohne Verdeckung": (
        "Direct sound, sources summed with phase, no obstruction"
    ),
    "Direktschall und Spiegelquellen, phasenrichtig summiert": (
        "Direct sound and image sources, summed with phase"
    ),
    "Wellenrechnung (FDTD), nur Bassbereich": "Wave simulation (FDTD), bass range only",
    "Spiegelquellen und Ray Tracing": "Image sources and ray tracing",
    "Breitband-Impulsantwort: Wellenrechnung im Bass, darüber geometrisch": (
        "Broadband impulse response: wave simulation in the bass, geometrical above"
    ),
    "Reflexionen bis Ordnung": "reflections up to order",
    "Spiegelquellen bis Ordnung": "image sources up to order",
    "Strahlen je Quelle": "rays per source",
    "Radius der Empfangskugeln": "receiver sphere radius",
    "Grenze der Wellenrechnung": "wave simulation limit",
    "Dauer": "duration",
    # Report: Lautsprecher und Materialien
    "Lautsprecher": "Loudspeakers",
    "Name": "Name",
    "Typ": "Type",
    "x / y / z in m": "x / y / z in m",
    "Azimut / Neigung": "Azimuth / tilt",
    "dB(A) in 1 m": "dB(A) at 1 m",
    "Gain in dB": "Gain in dB",
    "Delay in ms": "Delay in ms",
    "EQ und Weichen": "EQ and crossovers",
    ", gerollt {winkel}°": ", rolled {winkel}°",
    "Polarität gedreht": "Polarity inverted",
    "{name} (stumm)": "{name} (muted)",
    "Kugel (ideal)": "Omnidirectional (ideal)",
    "Niere (ideal)": "Cardioid (ideal)",
    "eigene Richtcharakteristik": "custom directivity",
    "Glocke {f}Hz, {db} dB, Q {guete}": "Bell {f}Hz, {db} dB, Q {guete}",
    "Terz-EQ, {von} bis {bis} dB": "Third-octave EQ, {von} to {bis} dB",
    "Hochpass {f}Hz, {bauart} {db} dB/Okt.": "High-pass {f}Hz, {bauart} {db} dB/oct.",
    "Tiefpass {f}Hz, {bauart} {db} dB/Okt.": "Low-pass {f}Hz, {bauart} {db} dB/oct.",
    "Azimut ab der x-Achse gegen den Uhrzeigersinn, Neigung positiv nach oben. Der Pegel gilt "
    "auf Achse im Freifeld einschließlich Gain und EQ. Mit Nr. stehen die Lautsprecher in den "
    "Karten.": (
        "Azimuth counter-clockwise from the x axis, tilt positive upwards. The level applies "
        "on axis in the free field, including gain and EQ. No. is the number of the loudspeaker "
        "in the maps."
    ),
    " Stumme Lautsprecher sind in keinem Ergebnis enthalten.": (
        " Muted loudspeakers are not included in any result."
    ),
    "Materialien": "Materials",
    "Material": "Material",
    "Fläche in m²": "Area in m²",
    "Quelle der Daten": "Data source",
    "eigene Angabe, ohne Quelle": "user input, no source given",
    "aus Oktaven übertragen": "transferred from octave bands",
    "Absorptionsgrad je Oktave in Hz, Mittel der drei Terzen. Gerechnet wird mit Terzwerten.": (
        "Absorption coefficient per octave in Hz, mean of the three third-octave bands. The "
        "calculation uses third-octave values."
    ),
    # Report: Karten und Hoerplaetze
    "Karten": "Maps",
    "Ort": "Location",
    "Pegel in dB": "Level in dB",
    "T30 in s": "T30 in s",
    "EDT in s": "EDT in s",
    "C80 in dB": "C80 in dB",
    "C80, Mittel 500 Hz und 1 kHz": "C80, mean of 500 Hz and 1 kHz",
    "STI ohne Störgeräusch": "STI without background noise",
    "Mittel über die Fläche, in Klammern kleinster und größter Wert.": (
        "Mean over the area, minimum and maximum in brackets."
    ),
    " Pegel in dB(A), bei Wellenrechnungen unbewertet und nur für den Bassbereich.": (
        " Level in dB(A); for wave simulations unweighted and bass range only."
    ),
    " Pegel in dB(A).": " Level in dB(A).",
    "{mittel} ({unten} bis {oben})": "{mittel} ({unten} to {oben})",
    "Hörplätze": "Listening positions",
    "Nr.": "No.",
    "Platz": "Position",
    "blau Unterdruck, weiß Ruhe, rot Überdruck; Puls bis {f} Hz": (
        "blue negative pressure, white silence, red positive pressure; pulse up to {f} Hz"
    ),
    "{zeit} ms nach dem Puls, Schallweg {weg} m": "{zeit} ms after the pulse, sound path {weg} m",
    "IACC früh": "IACC early",
    "IACC spät": "IACC late",
    (
        " IACC: Ähnlichkeit an beiden Ohren, Mittel der Oktaven 500 Hz bis 2 kHz, bis "
        "80 ms und danach; Kugelkopf mit Blick zur Mitte der Lautsprecher."
    ): (
        " IACC: similarity at both ears, mean of the 500 Hz to 2 kHz octaves, up to 80 ms and "
        "after; spherical head facing the centre of the loudspeakers."
    ),
    " T30, EDT, C80 und D50: Mittel der Oktaven 500 Hz und 1 kHz.": (
        " T30, EDT, C80 and D50: mean of the 500 Hz and 1 kHz octaves."
    ),
    "STI": "STI",
    "Sprachpegel in dB(A)": "Speech level in dB(A)",
    ", Sprache {pegel} dB(A) in 1 m": ", speech {pegel} dB(A) at 1 m",
    ", Störgeräusch {pegel} dB(A)": ", background noise {pegel} dB(A)",
    ", ohne Störgeräusch": ", without background noise",
    "Weitere Bilder": "Further images",
    "Seite {nr} von {anzahl}": "Page {nr} of {anzahl}",
    # Report: Annahmen und Grenzen
    "Annahmen und Grenzen": "Assumptions and limitations",
    "Die Ergebnisse sind Vorhersagen, keine Messwerte. Sie sind höchstens so genau wie "
    "Raummodell, Materialdaten und Lautsprecherdaten.": (
        "The results are predictions, not measurements. They are at best as accurate as the room "
        "model, material data and loudspeaker data."
    ),
    "Lautsprecher sind Punktquellen mit Richtcharakteristik. Nahfeld, Verzerrungen und "
    "Leistungsgrenzen (Limiter) sind nicht berücksichtigt; alle Lautsprecher bekommen dasselbe "
    "Signal.": (
        "Loudspeakers are point sources with directivity. Near field, distortion and power limits "
        "(limiters) are not considered; all loudspeakers receive the same signal."
    ),
    "Genauigkeit im Vergleich mit Messungen in drei Räumen (BRAS, 500 Hz bis 8 kHz, "
    "Spiegelquellen und Ray Tracing): Nachhallzeit T20 im Mittel 5 bis 17 % Abweichung, C80 0,4 "
    "bis 2,2 dB. Im Bass war T20 in einem Raum je nach Materialdaten 20 % zu lang bis rund doppelt "
    "so lang wie gemessen.": (
        "Accuracy compared with measurements in three rooms (BRAS, 500 Hz to 8 kHz, image sources "
        "and ray tracing): mean deviation of reverberation time T20 5 to 17%, C80 0.4 to 2.2 dB. "
        "In the bass, T20 in one room was between 20% too long and about twice as long as "
        "measured, depending on the material data."
    ),
    "Der reine Direktschall enthält weder Reflexionen noch Nachhall und beachtet keine "
    "Hindernisse. Im Raum ist es lauter, hinter Säulen oder unter Rängen leiser.": (
        "Direct sound alone contains neither reflections nor reverberation and ignores obstacles. "
        "The actual room is louder, but quieter behind columns or under balconies."
    ),
    "Direktschall und frühe Reflexionen ohne Nachhall: In halligen Räumen ist der "
    "Gesamtpegel vor allem auf den hinteren Plätzen höher. Gebeugter Schall ersetzt "
    "verdeckten Direktschall und verdeckte Reflexionen; hinter runden Säulen fehlt er.": (
        "Direct sound and early reflections without reverberation: in reverberant rooms the "
        "overall level is higher, especially in the rear seats. Diffracted sound "
        "replaces blocked direct sound and blocked reflections; it is missing behind round "
        "columns."
    ),
    "Beugung an Kante": "Diffraction at edge",
    "Die Wellenrechnung gilt nur bis zur angegebenen Grenzfrequenz. Einzelne Raummoden "
    "bestimmen dort Pegel und Nachhall; wenige Zentimeter oder Prozent bei den Raummaßen "
    "verschieben sie.": (
        "The wave simulation is valid only up to the stated frequency limit. Individual room modes "
        "determine level and reverberation there; a few centimetres or percent in the room "
        "dimensions shift them."
    ),
    "Spiegelquellen und Ray Tracing addieren Energien ohne Phase, nur Elemente "
    "eines Line-Arrays oder einer Gruppe wirken phasenrichtig zusammen. Unterhalb der "
    "Schröder-Frequenz des Raums gilt das nur eingeschränkt. Beugung um Kanten ist für "
    "Direktschall und frühe Reflexionen enthalten, nicht für den Nachhall.": (
        "Image sources and ray tracing add energies without phase, only elements of a line "
        "array or group combine with phase. Below the Schroeder "
        "frequency of the room this is of limited validity. Diffraction around edges is included "
        "for direct sound and early reflections, not for reverberation."
    ),
    "Ray Tracing ist ein Zufallsverfahren. Je weniger Strahlen und je kleiner die "
    "Empfangskugeln, desto stärker streuen die Werte, am meisten Nachhallzeit und C80. Große "
    "Unterschiede zwischen Nachbarplätzen sind dann kein Merkmal des Raums.": (
        "Ray tracing is a random method. The fewer rays and the smaller the receiver spheres, the "
        "more the values scatter, reverberation time and C80 most of all. Large differences "
        "between neighbouring positions are then not a property of the room."
    ),
    "Die Impulsantwort setzt sich aus Wellenrechnung und geometrischer Rechnung zusammen. "
    "Oberhalb der Grenzfrequenz ist ihr Nachhall statistisch nachgebildet, einzelne "
    "Ausschläge darin haben keine Entsprechung im Raum.": (
        "The impulse response combines wave simulation and geometrical calculation. Above the "
        "frequency limit its reverberation is modelled statistically; individual peaks in it have "
        "no counterpart in the room."
    ),
    # Richtcharakteristik
    "Richtcharakteristik: {name}": "Directivity: {name}",
    "Pegel relativ zur Achse; Mitte des Körpers = {db} dB": (
        "Level relative to on-axis; centre of the balloon = {db} dB"
    ),
    "Pegel in dB relativ zur Achse; gepunktet: −6 dB": (
        "Level in dB relative to on-axis; dotted: −6 dB"
    ),
    "Pegel in dB relativ zur Achse; Linie: −6 dB": ("Level in dB relative to on-axis; line: −6 dB"),
    "Horizontal": "Horizontal",
    "Vertikal": "Vertical",
    "{name}: + {plus}, − {minus}": "{name}: + {plus}, − {minus}",
    "rechts": "right",
    "unten": "down",
    "Horizontal, von oben gesehen": "Horizontal, seen from above",
    "Vertikal, von rechts gesehen": "Vertical, seen from the right",
    "Öffnungswinkel bis −6 dB\nhorizontal × vertikal": (
        "Coverage angle to −6 dB\nhorizontal × vertical"
    ),
    "−6 dB: {weite}": "−6 dB: {weite}",
    "+{db} dB bei Azimut {azimut}°,\nElevation {elevation}°": (
        "+{db} dB at azimuth {azimut}°,\nelevation {elevation}°"
    ),
    "vorne": "front",
    "links": "left",
    "oben": "up",
    "Abstrahlung bei {band}Hz, Mitte der Körper {db} dB unter dem Achspegel": (
        "Directivity at {band}Hz, centre of each balloon {db} dB below on-axis level"
    ),
    # Groessen fuer Karten
    "{groesse}, Mittel 500 Hz und 1 kHz": "{groesse}, mean of 500 Hz and 1 kHz",
    "T20": "T20",
    "T30": "T30",
    "EDT": "EDT",
    "C50": "C50",
    "C80": "C80",
    "D50": "D50",
    "Schwerpunktzeit Ts": "Centre time Ts",
    "Stärkemaß G": "Sound strength G",
    "Seitenschallgrad LF": "Lateral energy fraction LF",
    "{groesse}, Mittel 125 Hz bis 1 kHz": "{groesse}, mean of 125 Hz to 1 kHz",
    "Echo-Kriterium Sprache, hörbar über 1,0": "Echo criterion speech, audible above 1.0",
    "Echo-Kriterium Musik, hörbar über 1,8": "Echo criterion music, audible above 1.8",
    "Flatterechos": "Flutter echoes",
    "Keine parallelen Flächen mit Flatterecho gefunden.": (
        "No parallel surfaces with flutter echo found."
    ),
    "Flächen": "Surfaces",
    "Abstand in m": "Distance in m",
    "Periode in ms": "Period in ms",
    "Terz in Hz": "Third octave in Hz",
    "Abklingen in s": "Decay in s",
    "Raum in s": "Room in s",
    "Über Nachhall in dB": "Above reverb in dB",
    "{anzahl} weitere, schwächere Paare.": "{anzahl} more, weaker pairs.",
    "Abschätzung für ein kurzes Geräusch mitten zwischen den Flächen, ungünstigste Terz von "
    "500 Hz bis 4 kHz. Raum: übriger Nachhall an dieser Stelle. Kein genormtes Kriterium; "
    "gewölbte Flächen sind nicht erfasst.": (
        "Estimate for a short sound midway between the surfaces, worst third-octave band from "
        "500 Hz to 4 kHz. Room: remaining reverberation at this position. Not a standardised "
        "criterion; curved surfaces are not covered."
    ),
    "Ankunftszeit des Direktschalls ({quellen})": "Arrival time of direct sound ({quellen})",
    "Direktschall von {quellen} nach {bezug}": "Direct sound of {quellen} after {bezug}",
    # Hinweis auf ungleichmaessigen Nachhall
    # Einfluss geschaetzter Materialwerte
    "Einfluss geschätzter Materialwerte: T30 ist nicht auswertbar.": (
        "Influence of estimated material values: T30 cannot be evaluated."
    ),
    "Einfluss geschätzter Materialwerte: T30 liegt im Mittel der Hörplätze zwischen {von} und "
    "{bis} s, wenn der Absorptionsgrad um 20 % abweicht und der Streugrad halb oder doppelt so "
    "groß ist. Andere Fehler im Modell kommen dazu.": (
        "Influence of estimated material values: averaged over the listening positions, T30 lies "
        "between {von} and {bis} s if the absorption coefficient is off by 20 % and the scattering "
        "coefficient is half or twice as large. Other errors in the model come on top."
    ),
    "Einfluss geschätzter Materialwerte auf T30": "Influence of estimated material values on T30",
    "Eingestellt von": "As set, from",
    "Abweichend von": "Deviating, from",
    "bis": "to",
    "T30 in s, Mittel der Oktaven 500 Hz und 1 kHz. Eingestellt: mehrere Rechnungen mit den "
    "Materialwerten des Projekts; schon sie fallen etwas verschieden aus, weil die Strahlen "
    "zufällig starten. Abweichend: dazu Rechnungen mit kleineren und größeren Materialwerten.": (
        "T30 in s, mean of the 500 Hz and 1 kHz octaves. As set: several calculations with the "
        "material values of the project; even these differ slightly because the rays start at "
        "random. Deviating: also calculations with lower and higher material values."
    ),
    "Ungleichmäßiger Nachhall: {grund}": "Uneven reverberation: {grund}",
    "T30 ist im Mittel {t30} s, nach Eyring wären es {eyring} s.": (
        "T30 is {t30} s on average, Eyring would give {eyring} s."
    ),
    "T30 hängt hier stark vom Streugrad der Materialien ab und ist nur ein Anhaltspunkt.": (
        "T30 depends strongly on the scattering coefficient of the materials here and is only a "
        "rough guide."
    ),
    "Der Schall hält sich länger als bei gleichmäßiger Verteilung, etwa zwischen zwei harten "
    "Wänden oder in einem halligen Nebenraum.": (
        "Sound lingers longer than it would if evenly distributed, for example between two hard "
        "walls or in a reverberant side room."
    ),
    "Der Raum ist für seine Fläche sehr niedrig.": "The room is very low for its floor area.",
    "Der Raum ist für seine Länge und Höhe sehr schmal.": (
        "The room is very narrow for its length and height."
    ),
    "Es dämpfen vor allem Wände an zwei gegenüberliegenden Seiten, längs davon klingt der Schall "
    "lange nach.": (
        "Mainly walls on two opposite sides absorb, along them the sound decays slowly."
    ),
    "Es dämpft vor allem der Boden, zwischen den Wänden klingt der Schall lange nach.": (
        "Mainly the floor absorbs, between the walls the sound decays slowly."
    ),
    "Es dämpft vor allem die Decke, zwischen den Wänden klingt der Schall lange nach.": (
        "Mainly the ceiling absorbs, between the walls the sound decays slowly."
    ),
    "Es dämpfen vor allem Boden und Decke, zwischen den Wänden klingt der Schall lange nach.": (
        "Mainly floor and ceiling absorb, between the walls the sound decays slowly."
    ),
}
