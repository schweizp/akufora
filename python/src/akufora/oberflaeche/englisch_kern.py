# SPDX-License-Identifier: GPL-3.0-or-later
"""Meldungen des Rechenkerns auf Englisch; siehe `sprache.kerntext`.

{} steht fuer jede Stelle, an der das Programm etwas einsetzt, {0} fuer die erste davon.
"""

MELDUNGEN = {
    "Kenngrößen": "Quantities",
    "horizontale": "horizontal",
    "vertikale": "vertical",
    "Der Lautsprecher strahlt auf seiner Achse nicht ab": (
        "The loudspeaker does not radiate on its axis"
    ),
    "Es braucht mindestens einen Platz": "At least one position is needed",
    "Es braucht mindestens einen Lautsprecher als Bezug": (
        "At least one loudspeaker is needed as reference"
    ),
    "Es braucht mindestens einen Lautsprecher zum Ausrichten": (
        "At least one loudspeaker is needed for aiming"
    ),
    "Kein Platz hat einen Wert": "No position has a value",
    (
        "Das Stärkemaß G gilt nur für einen einzelnen Lautsprecher, eingeschaltet sind "
        "{}. Alle bis auf einen stummschalten und neu rechnen"
    ): (
        "Sound strength G applies to a single loudspeaker only, switched on are {0}. "
        "Mute all but one and recalculate"
    ),
    (
        "Der Seitenschallgrad braucht eine mit blick_m gerechnete Energie-Zeit-Kurve. "
        "Das geht bisher nur über Python, nicht im Fenster"
    ): (
        "Lateral energy fraction needs an energy-time curve calculated with blick_m. So "
        "far this works only in Python, not in the window"
    ),
    "Länge und Breite müssen größer 0 sein": "Length and width must be greater than 0",
    "Ein Grundriss braucht mindestens 3 Ecken (x, y)": (
        "A floor plan needs at least 3 corners (x, y)"
    ),
    "Der Grundriss enthält dieselbe Ecke zweimal hintereinander": (
        "The floor plan contains the same corner twice in a row"
    ),
    "Der Grundriss überschneidet sich selbst oder hat keine Fläche": (
        "The floor plan crosses itself or has no area"
    ),
    "Der First muss höher liegen als die Traufe": "The ridge must be higher than the eaves",
    "Die Höhe muss größer 0 sein": "The height must be greater than 0",
    "Die Oberseite von '{}' muss über der Unterseite liegen": (
        "The top of '{0}' must be above the bottom"
    ),
    "Die Dicke muss größer 0 sein": "The thickness must be greater than 0",
    "Die Stärke muss größer 0 sein": "The thickness must be greater than 0",
    "Das Feld '{}' passt nicht auf die {} m lange Wand": (
        "The panel '{0}' does not fit on the {1} m long wall"
    ),
    "Ein Anbau berührt keinen anderen Raumteil": (
        "An annex does not touch any other part of the room"
    ),
    "Die Körper füllen den Raum ganz aus": "The solids fill the room completely",
    "Körper trennen {} m³ vom Raum ab; gerechnet wird nur mit dem größten Teil": (
        "Solids separate {0} m³ from the room; only the largest part is calculated"
    ),
    "'{}' gibt es schon": "'{0}' already exists",
    "Für den Baukasten fehlt manifold3d: pip install akufora[baukasten]": (
        "manifold3d is missing for the building kit: pip install akufora[baukasten]"
    ),
    "Der Grundriss muss gegen den Uhrzeigersinn laufen": "The floor plan must run counterclockwise",
    "Das Feld '{}' liegt nicht auf '{} {}' oder ist dort verdeckt": (
        "The panel '{0}' is not on '{1} {2}' or is hidden there"
    ),
    ("Die Hülle ist nicht geschlossen, vermutlich durch Teile mit wenigen Millimetern Abstand: "): (
        "The hull is not closed, probably because of parts only a few millimetres apart: "
    ),
    "Aus dem Namen lässt sich keine Kennung bilden, kennung angeben": (
        "No identifier can be derived from the name, please state one"
    ),
    "{}: Materialien nur als .csv oder .json": "{0}: materials only as .csv or .json",
    "{} Kennungen gibt es schon ({})": "{0} identifiers already exist ({1})",
    "{}: Lautsprecher nur als .sofa, .csv oder .h5": "{0}: loudspeakers only as .sofa, .csv or .h5",
    "{} nennt keinen Hersteller, bitte angeben": "{0} does not state a manufacturer, please add it",
    "Lautsprecher „{}“ gibt es schon": "Loudspeaker “{0}” already exists",
    "Farbskala „{}“ gibt es schon": "Colour scale “{0}” already exists",
    "Farbskala '{}' gibt es nicht": "Colour scale '{0}' does not exist",
    "Kennung '{}': nur a-z, 0-9 und Bindestriche dazwischen": (
        "Identifier '{0}': only a-z, 0-9 and hyphens in between"
    ),
    "{} ist nicht lesbar: {}": "{0} is not readable: {1}",
    "Es gehen 2 bis {} Farbstufen": "2 to {0} colour steps are possible",
    "Feste Grenzen brauchen ein unteres und ein oberes Ende": (
        "Fixed limits need a lower and an upper end"
    ),
    "Das obere Ende der Skala muss über dem unteren liegen": (
        "The upper end of the scale must be above the lower one"
    ),
    "Das obere Ende des Zielbereichs muss über dem unteren liegen": (
        "The upper end of the target range must be above the lower one"
    ),
    ("Von {} bis {} sind es {} Farbstufen, höchstens {} gehen: breitere Stufen wählen"): (
        "From {0} to {1} there are {2} colour steps, at most {3} are possible: choose wider steps"
    ),
    "Stufe muss größer 0 sein": "The step must be greater than 0",
    "Isolinien brauchen mindestens einen Wert": "Contour lines need at least one value",
    "Impulsantwort ist leer": "The impulse response is empty",
    "Die Energie-Zeit-Kurve ist in diesem Band leer": "The energy-time curve is empty in this band",
    "Ein Diagramm fasst 1 bis {} Kurven, nicht {}": "A diagram holds 1 to {0} curves, not {1}",
    "Es braucht mindestens ein Ergebnis auf einer Publikumsfläche": (
        "At least one result on an audience area is needed"
    ),
    "Schnittebenen lassen sich nicht mit Publikumsflächen vergleichen": (
        "Section planes cannot be compared with audience areas"
    ),
    "Der Vergleich braucht genau ein Ergebnis je Publikumsfläche": (
        "The comparison needs exactly one result per audience area"
    ),
    "Die Ergebnisse sind mit verschiedenen Verfahren gerechnet": (
        "The results were calculated with different methods"
    ),
    "Diesem Ergebnis fehlt der Nachhall": "This result has no reverberation",
    "Keine Kurve hat einen auswertbaren Wert": "No curve has an evaluable value",
    "Am Platz kommt kein Schall an": "No sound arrives at the position",
    'Diagramme brauchen matplotlib: pip install "akufora[karte]"': (
        'Diagrams need matplotlib: pip install "akufora[karte]"'
    ),
    "Empfangspunkt liegt genau auf einer Quelle": "A receiver point is exactly on a source",
    "Mindestens eine Quelle nötig": "At least one source is needed",
    "Abtastrate ist zu niedrig für das Echo-Kriterium": (
        "The sampling rate is too low for the echo criterion"
    ),
    "Das Echo-Kriterium braucht Zeitschritte von höchstens 2 ms": (
        "The echo criterion needs time steps of at most 2 ms"
    ),
    "Ergebnis '{}' enthält keine Impulsantwort": "Result '{0}' contains no impulse response",
    "Dieses Ergebnis kam ohne Rohdaten in die Datei, es enthält nur Pegel und Kennwerte. Dafür "
    "bitte neu berechnen": (
        "This result came into the file without raw data; it contains only levels and parameters. "
        "Please recalculate it for this"
    ),
    "Alle Impulsantworten sind leer": "All impulse responses are empty",
    "Ergebnis '{}' gibt es nicht": "Result '{0}' does not exist",
    "Der 3D-Export schreibt nur .glb (glTF in einer Datei)": (
        "The 3D export writes only .glb (glTF in one file)"
    ),
    "SOFA-Dateien brauchen die Endung .sofa": "SOFA files need the extension .sofa",
    "Für SOFA-Dateien fehlt sofar: pip install akufora[sofa]": (
        "sofar is missing for SOFA files: pip install akufora[sofa]"
    ),
    "'{}' ist keine Farbe wie #1757ac": "'{0}' is not a colour like #1757ac",
    "{} enthält keine Farbskalen": "{0} contains no colour scales",
    "Format {} ist neuer als dieses Programm ({})": "Format {0} is newer than this program ({1})",
    "Ein Ausschnitt braucht zwei aufsteigende Grenzen": "A section needs two ascending limits",
    "Die Frequenzachse beginnt über 0 Hz": "The frequency axis starts above 0 Hz",
    "Toleranzband braucht ein Ziel": "The tolerance band needs a target",
    "bezug muss mittel oder median sein": "bezug must be mittel or median",
    "Toleranzband braucht endliche Zahlen": "The tolerance band needs finite numbers",
    "Toleranzband braucht nicht negative Abweichungen und eine Breite": (
        "The tolerance band needs non-negative deviations and a width"
    ),
    "Name '{}' fehlt oder gehört zu einer vordefinierten Skala": (
        "Name '{0}' is missing or belongs to a predefined scale"
    ),
    "Farbskala '{}' hat zu wenige Farben": "Colour scale '{0}' has too few colours",
    "Farbskala '{}': Stufen brauchen Werte als Grenzen": (
        "Colour scale '{0}': steps need values as limits"
    ),
    "Farbskala '{}': {} Farben brauchen {} Werte": (
        "Colour scale '{0}': {1} colours need {2} values"
    ),
    "Farbskala '{}': Werte müssen aufsteigen": "Colour scale '{0}': values must increase",
    "Raumgitter": "Room grid",
    "Absorptionsgrad muss zwischen 0 und 1 liegen": (
        "The absorption coefficient must be between 0 and 1"
    ),
    "Um die gerichtete Quelle bei {} ist zu wenig Platz für das Gitter": (
        "There is too little space for the grid around the directional source at {0}"
    ),
    "Punkt {} liegt nicht im Raum": "Point {0} is not inside the room",
    "Kein Punkt liegt im Raum": "No point is inside the room",
    "Wellen": "Waves",
    "Richtcharakteristik ist zu fein für die FDTD, Rest bis {} % entfällt": (
        "The directivity is too fine for the FDTD method, the rest of up to {0} % is dropped"
    ),
    "FDTD braucht eine geschlossene Hülle: ": "FDTD needs a closed hull: ",
    "Filter {} lässt sich nicht speichern": "Filter {0} cannot be saved",
    "Grenzfrequenz muss größer 0 sein": "The cut-off frequency must be greater than 0",
    "Ordnung muss zwischen 1 und {} liegen": "The order must be between 1 and {0}",
    "Linkwitz-Riley gibt es nur mit gerader Ordnung": "Linkwitz-Riley exists only with even order",
    "Mittenfrequenz und Güte müssen größer 0 sein": "Centre frequency and Q must be greater than 0",
    "Verstärkung muss eine endliche Zahl sein": "The gain must be a finite number",
    "Der Terz-EQ braucht 28 endliche Werte in dB": (
        "The third-octave EQ needs 28 finite values in dB"
    ),
    "Flatterechos brauchen eine geschlossene Hülle: ": "Flutter echoes need a closed hull: ",
    "Grundriss muss gegen den Uhrzeigersinn laufen, Höhe größer 0 sein": (
        "The floor plan must run counterclockwise, the height must be greater than 0"
    ),
    "Polygon braucht mindestens 3 Eckpunkte mit je 3 Koordinaten": (
        "A polygon needs at least 3 corners with 3 coordinates each"
    ),
    "Polygon '{}' hat keine Fläche": "Polygon '{0}' has no area",
    "Polygon '{}' ist nicht eben": "Polygon '{0}' is not flat",
    "Raum braucht mindestens eine Fläche": "A room needs at least one surface",
    "{} Kanten ohne passende Nachbarfläche (Lücke oder Normale)": (
        "{0} edges without a matching neighbour (gap or normal)"
    ),
    "{} Kanten mehrfach in gleicher Richtung (Normale oder doppelt)": (
        "{0} edges repeated in the same direction (normal or duplicate)"
    ),
    "Normalen zeigen nach außen": "Normals point outwards",
    "Absorptions- und Streugrad müssen zwischen 0 und 1 liegen": (
        "Absorption and scattering coefficients must be between 0 and 1"
    ),
    "Flächen {} und {} sind doppelt": "Surfaces {0} and {1} are duplicates",
    "AKUFORA_GPU muss auto, an oder aus sein": "AKUFORA_GPU must be auto, an or aus",
    "Keine passende Grafikkarte gefunden": "No suitable graphics card found",
    "Die Grafikkarte rechnet nicht mit, der Prozessor übernimmt ({})": (
        "The graphics card is not used, the processor takes over ({0})"
    ),
    "Die Probe ergibt auf der Karte andere Werte als auf dem Prozessor": (
        "The test gives different values on the card than on the processor"
    ),
    "Das Paket wgpu fehlt": "The package wgpu is missing",
    "Es gibt nur eingebaute Grafik": "There are only integrated graphics",
    "Zum Vergleich fehlt der Rechenkern in C++": (
        "The calculation core in C++ is missing for the comparison"
    ),
    "Die Karte liefert ungültige Zahlen": "The card returns invalid numbers",
    "Ein Frequenzbereich braucht die unterste und die oberste Terz": (
        "A frequency range needs the lowest and the highest band"
    ),
    "Keine Terz ist gerechnet": "No band has been calculated",
    "Die Elementhöhe muss größer 0 sein": "The element height must be greater than 0",
    "Eine Gruppe braucht mindestens eine Quelle": "A group needs at least one source",
    "{} braucht {} Einträge, einen je Element": "{0} needs {1} entries, one per element",
    "Splay-Winkel {} Grad lässt das Flugwerk nicht zu, möglich: {}": (
        "The rigging does not allow a splay angle of {0} degrees, possible: {1}"
    ),
    "{} enthält keine 3D-Flächen. Für 2D-Pläne: dxf_grundrisse": (
        "{0} contains no 3D surfaces. For 2D plans: dxf_grundrisse"
    ),
    "{} enthält ungültige Koordinaten": "{0} contains invalid coordinates",
    "{} enthält keine Linien": "{0} contains no lines",
    "Layer gibt es nicht: {}": "These layers do not exist: {0}",
    ". Im CAD-Programm vorher in Netze umwandeln": ". Convert to meshes in the CAD program first",
    "Für DXF-Dateien fehlt ezdxf: pip install akufora[dxf]": (
        "ezdxf is missing for DXF files: pip install akufora[dxf]"
    ),
    "Volumenkörper sind in DXF verschlüsselt und fehlen im Raum: ": (
        "Solids are encrypted in DXF and are missing in the room: "
    ),
    "Blöcke sind zu tief verschachtelt": "Blocks are nested too deeply",
    "{} enthält keine Flächen": "{0} contains no surfaces",
    "nur glTF 2.0 wird gelesen": "only glTF 2.0 can be read",
    "bitte ohne {} exportieren": "please export without {0}",
    "Punkte ohne drei Koordinaten": "points without three coordinates",
    "Eckennummer außerhalb der Punkte": "corner number outside the points",
    "Binärdaten sind unvollständig": "binary data are incomplete",
    "'{}' liegt außerhalb des Ordners der Datei": "'{0}' is outside the folder of the file",
    "die zugehörige Datei '{}' fehlt": "the related file '{0}' is missing",
    (
        "{} enthält keine Räume (IfcSpace). Im Architekturprogramm Räume anlegen und "
        "beim Export einschließen"
    ): (
        "{0} contains no rooms (IfcSpace). Create rooms in the architecture program and "
        "include them in the export"
    ),
    "Mindestens einen Raum angeben": "State at least one room",
    "Die Bauteile füllen den Raum ganz aus": "The building elements fill the room completely",
    (
        "Bauteile trennen {} m3 vom Raum ab, etwa über einer Zwischendecke; gerechnet "
        "wird nur mit dem größten Teil"
    ): (
        "Building elements separate {0} m3 from the room, for example above a suspended "
        "ceiling; only the largest part is calculated"
    ),
    "Für IFC-Dateien fehlt IfcOpenShell: pip install akufora[ifc]": (
        "IfcOpenShell is missing for IFC files: pip install akufora[ifc]"
    ),
    "Raum '{}' ist nicht geschlossen und lässt sich nicht verbinden": (
        "Room '{0}' is not closed and cannot be joined"
    ),
    "Zwischen diesen Räumen gibt es keine offene Verbindung: ": (
        "There is no open connection between these rooms: "
    ),
    "Bauteile im Raum nicht übernommen, weil ihr Körper nicht geschlossen ist: ": (
        "Building elements in the room not taken over because their solid is not closed: "
    ),
    "Keine Messung auf Achse (azimut 0, elevation 0)": (
        "No measurement on axis (azimuth 0, elevation 0)"
    ),
    (
        "Messungen auf Achse weichen um mehr als {} dB voneinander ab: Wurde zwischen "
        "den Runden der Pegel oder der Aufbau verändert?"
    ): (
        "Measurements on axis differ by more than {0} dB: was the level or the setup "
        "changed between the rounds?"
    ),
    "Tabelle fehlt: Kopfzeile mit azimut;elevation und Messwerte nötig": (
        "The table is missing: a header line with azimut;elevation and measured values is needed"
    ),
    "Tabelle aus dem GLL Viewer braucht die Spalten {}": (
        "A table from the GLL Viewer needs the columns {0}"
    ),
    "Tabelle fehlt: keine Werte für Terzen von 20 Hz bis 10 kHz": (
        "The table is missing: no values for bands from 20 Hz to 10 kHz"
    ),
    "Export unvollständig: Nicht jede Richtung hat alle Frequenzen": (
        "Export incomplete: not every direction has all frequencies"
    ),
    "Export unvollständig: Nötig ist die volle Kugel in Schritten bis {} Grad": (
        "Export incomplete: the full sphere in steps of up to {0} degrees is needed"
    ),
    "Die zweite Spalte muss elevation heißen": "The second column must be called elevation",
    "Keine Spalte mit Pegeln": "No column with levels",
    "Phase muss für alle Frequenzen angegeben sein oder für keine": (
        "The phase must be given for all frequencies or for none"
    ),
    "Messschritte bis {} Grad sind grob": "Measurement steps of up to {0} degrees are coarse",
    "Angabe '{}' fehlt": "The entry '{0}' is missing",
    "abstand_m muss positiv sein": "abstand_m must be positive",
    "Zeile {}: fünf Zahlen erwartet": "Line {0}: five numbers expected",
    "Zeile {}: Meridian 0 bis unter 360, Parallele 0 bis 180 Grad": (
        "Line {0}: meridian 0 to below 360, parallel 0 to 180 degrees"
    ),
    "Spalte '{}' kommt mehrfach vor": "Column '{0}' occurs more than once",
    (
        "Die {} Runde fehlt oder reicht nicht von 0 bis 180 Grad. Nötig ist die volle "
        "Kugel oder je eine Runde horizontal und vertikal"
    ): (
        "The {0} round is missing or does not reach from 0 to 180 degrees. The full "
        "sphere or one horizontal and one vertical round is needed"
    ),
    "Nur eine Hälfte der {}n Runde gemessen, gespiegelt": (
        "Only one half of the {0} round was measured, mirrored"
    ),
    "abstand_m (Messabstand) oder Zeile pegel_1m fehlt": (
        "abstand_m (measuring distance) or the line pegel_1m is missing"
    ),
    "Zeile {}, Spalte '{}': '{}' ist keine Zahl": "Line {0}, column '{1}': '{2}' is not a number",
    "Zeile {}: Richtung und Frequenz kommen mehrfach vor": (
        "Line {0}: direction and frequency occur more than once"
    ),
    "Spalte '{}' ist keine Terz-Nennfrequenz": (
        "Column '{0}' is not a nominal third-octave frequency"
    ),
    (
        "Zeile {}: „{}“ ist unbekannt. Vor der Kopfzeile mit „azimut“ sind nur diese "
        "Angaben erlaubt: {}"
    ): (
        "Line {0}: “{1}” is unknown. Before the header line with “azimut” only these "
        "entries are allowed: {2}"
    ),
    "Unebene Fläche mit mehr als 4 Ecken, bitte trianguliert exportieren": (
        "Uneven surface with more than 4 corners, please export triangulated"
    ),
    "Fläche mit Loch lässt sich nicht zusammenfassen": "A surface with a hole cannot be merged",
    "{}, Zeile {} ist ungültig: {}": "{0}, line {1} is invalid: {2}",
    "{} enthält keine sichtbaren Flächen": "{0} contains no visible surfaces",
    (
        "Für SketchUp-Dateien fehlt openskp: pip install akufora[skp]. Alternativ in "
        "SketchUp als OBJ exportieren und lade_obj verwenden."
    ): (
        "openskp is missing for SketchUp files: pip install akufora[skp]. Alternatively "
        "export as OBJ in SketchUp and use lade_obj."
    ),
    "SOFA-Datentyp {} wird nicht unterstützt, nur TF und FIR": (
        "SOFA data type {0} is not supported, only TF and FIR"
    ),
    "Datei braucht einen Empfänger je Richtung": "The file needs one receiver per direction",
    "Keine Messung auf der Achse des Lautsprechers (SourceView)": (
        "No measurement on the axis of the loudspeaker (SourceView)"
    ),
    "Messung auf Achse ist in einzelnen Terzen leer oder ungültig": (
        "The measurement on axis is empty or invalid in some bands"
    ),
    "{}View und {}Up sind parallel": "{0}View and {0}Up are parallel",
    (
        "Messabstand {} bis {} m ist nicht plausibel; vermutlich sind Winkel als Meter "
        "beschriftet, dann `positionen` angeben"
    ): (
        "A measuring distance of {0} to {1} m is not plausible; angles are probably "
        "labelled as metres, then state `positionen`"
    ),
    "Frequenzen der SOFA-Datei steigen nicht an": (
        "The frequencies of the SOFA file do not increase"
    ),
    "Datei enthält {} Messungen, messung (ab 0) angeben": (
        "The file contains {0} measurements, state messung (from 0)"
    ),
    (
        "Imaginärteil ist überall 0, Vorzeichen wechseln: Vermutlich fehlt er in der "
        "Datei, Pegel und Phase sind dann falsch"
    ): (
        "The imaginary part is 0 everywhere, signs change: it is probably missing in "
        "the file, level and phase are then wrong"
    ),
    "Dateien mit mehreren Emittern je Messung werden nicht unterstützt": (
        "Files with several emitters per measurement are not supported"
    ),
    "{} ist keine XLD-Datei: Der Kopf fehlt": "{0} is not an XLD file: the header is missing",
    "Längeneinheit '{}' ist nicht vorgesehen, nur m": "Length unit '{0}' is not supported, only m",
    "XLD-Version '{}' ist nicht geprüft, nur {}": "XLD version '{0}' has not been tested, only {1}",
    "{} enthält keine Lautsprecher": "{0} contains no loudspeakers",
    "Zeile {}: '{}' braucht {} endliche Zahlen": "Line {0}: '{1}' needs {2} finite numbers",
    (
        "'{}' ist um {} Grad um die Hauptachse gedreht. Der Drehsinn ist im Format "
        "nicht beschrieben, bitte die Ausrichtung prüfen"
    ): (
        "'{0}' is rotated by {1} degrees around the main axis. The format does not "
        "describe the direction of rotation, please check the orientation"
    ),
    "'{}': Phasenwerte werden nicht übernommen": "'{0}': phase values are not taken over",
    "Zeile {}: '{}' steht vor dem ersten 'Label'": "Line {0}: '{1}' comes before the first 'Label'",
    "Zeile {}: '{}' kommt bei diesem Lautsprecher zweimal vor": (
        "Line {0}: '{1}' occurs twice for this loudspeaker"
    ),
    "Zeile {}: '{}' braucht Zahlen mit Dezimalpunkt": (
        "Line {0}: '{1}' needs numbers with a decimal point"
    ),
    "Lautsprecher ab Zeile {}: '{}' fehlt": "Loudspeaker from line {0}: '{1}' is missing",
    "'{}': Ein Line-Array lässt sich nicht seitlich kippen": (
        "'{0}': a line array cannot be tilted sideways"
    ),
    "Zeile {}: '{}' ist unbekannt und fehlt": "Line {0}: '{1}' is unknown and is left out",
    "Reflexionen": "Reflections",
    "Direktschall": "Direct sound",
    "Bilder": "Images",
    "Seiten": "Pages",
    "Impulsantworten": "Impulse responses",
    "Es fehlt eine gemessene Nachhallzeit": "A measured reverberation time is missing",
    "Zielbereich braucht eine untere und eine größere obere Grenze": (
        "The target range needs a lower and a larger upper limit"
    ),
    "Beide Varianten brauchen gleich viele Werte": "Both variants need the same number of values",
    'Karten brauchen matplotlib: pip install "akufora[karte]"': (
        'Maps need matplotlib: pip install "akufora[karte]"'
    ),
    "Grenzen brauchen mindestens zwei aufsteigende Werte": (
        "Limits need at least two increasing values"
    ),
    "{} ist keine Lautsprecherdatei von Akufora": "{0} is not an Akufora loudspeaker file",
    "{}: Messdaten enthalten ungültige Zahlen": "{0}: measurement data contain invalid numbers",
    "Messrichtungen haben Lücken bis {} Grad": (
        "Measurement directions have gaps of up to {0} degrees"
    ),
    "{}: Datensatz {} fehlt oder hat die falsche Form": (
        "{0}: record {1} is missing or has the wrong shape"
    ),
    "Temperatur liegt unter dem absoluten Nullpunkt": "The temperature is below absolute zero",
    "Relative Feuchte muss zwischen 0 und 100 % liegen": (
        "The relative humidity must be between 0 and 100 %"
    ),
    "Luftdruck muss größer 0 sein": "The air pressure must be greater than 0",
    "{} ist keine Materialdatenbank": "{0} is not a material database",
    "Material '{}': Absorptionsgrad fehlt": "Material '{0}': absorption coefficient is missing",
    "Material '{}': {} fehlt": "Material '{0}': {1} is missing",
    "Kennung '{}' kommt mehrfach vor": "Identifier '{0}' occurs more than once",
    "Material '{}': {} Hz ist keine Terz": "Material '{0}': {1} Hz is not a third-octave band",
    "Material '{}': Wert {} bei {} Hz außerhalb von 0 bis {}": (
        "Material '{0}': value {1} at {2} Hz is outside 0 to {3}"
    ),
    "Zeile {}, Spalte '{}': '{}' ungültig": "Line {0}, column '{1}': '{2}' is invalid",
    ("Die Datei enthält keine Kopf-Messung (HRTF): Es braucht Impulsantworten für zwei Ohren"): (
        "The file contains no head measurement (HRTF): impulse responses for two ears are needed"
    ),
    "Die Datei braucht eine Richtung je Messung": "The file needs one direction per measurement",
    "Die Datei enthält ungültige Richtungen oder Messwerte": (
        "The file contains invalid directions or measured values"
    ),
    "Abtastrate {} Hz in der Datei ist nicht brauchbar": (
        "The sampling rate of {0} Hz in the file is not usable"
    ),
    "Die Messungen in der Datei sind leer": "The measurements in the file are empty",
    "Die Aufnahme ist leer": "The recording is empty",
    "Die Aufnahme ist länger als {} Minuten": "The recording is longer than {0} minutes",
    "Die Aufnahme enthält nur Stille oder ungültige Werte": (
        "The recording contains only silence or invalid values"
    ),
    "Die Datei ist keine lesbare WAV-Datei": "The file is not a readable WAV file",
    (
        "Der Umriss wäre {} × {} m groß. Möglich sind 1 bis 200 m, vielleicht stimmt "
        "die Einheit nicht"
    ): ("The outline would be {0} × {1} m. 1 to 200 m are possible, perhaps the unit is wrong"),
    "Der Umriss überschneidet sich selbst": "The outline crosses itself",
    "Die Stirnwand muss außen liegen, der ganze Saal dahinter": (
        "The front wall must be on the outside, with the whole hall behind it"
    ),
    "{} ist keine Projektdatei von Akufora": "{0} is not an Akufora project file",
    "Quellen gibt es nicht: {}": "These sources do not exist: {0}",
    "Zum Rechnen braucht das Projekt aktive Quellen und Hörplätze": (
        "The project needs active sources and listening positions for a calculation"
    ),
    "Publikumsfläche '{}' gibt es nicht": "Audience area '{0}' does not exist",
    "Die Varianten haben verschiedene Plätze": "The variants have different positions",
    "{}: an keinem Platz auswertbar": "{0}: not evaluable at any position",
    "An diesen Plätzen kommt keine Sprache an": "No speech arrives at these positions",
    "Flatterechos brauchen einen Raum": "Flutter echoes need a room",
    (
        "Zu wenige Strahlen: Lücken im Nachhall können Echos vortäuschen. Mit mindestens {} "
        "Strahlen oder größerem radius_m neu berechnen"
    ): (
        "Too few rays: gaps in the reverberation can look like echoes. Recalculate with "
        "at least {0} rays or a larger radius_m"
    ),
    "Es braucht mindestens eine Publikumsfläche oder einen Hörplatz": (
        "At least one audience area or one listening position is needed"
    ),
    "Nicht einzeln auszurichten oder stumm: {}": "Cannot be aimed individually or is muted: {0}",
    "Quellen sind stumm: {}": "Sources are muted: {0}",
    "An keinem Platz kommt Direktschall dieser Quellen an": (
        "No direct sound of these sources arrives at any position"
    ),
    "Eine 3D-Ansicht braucht einen Raum": "A 3D view needs a room",
    "Ein 3D-Modell braucht einen Raum": "A 3D model needs a room",
    "Für '{}' gibt es in '{}' keine Impulsantwort": (
        "There is no impulse response for '{0}' in '{1}'"
    ),
    "Ergebnisse passen nicht zusammen: {}": "Results do not match: {0}",
    "Ergebnis '{}' gilt nicht für eine Publikumsfläche oder Schnittebene": (
        "Result '{0}' does not apply to an audience area or section plane"
    ),
    "Mindestens ein Platz nötig": "At least one position is needed",
    "Hörplatz gibt es nicht: {}": "These listening positions do not exist: {0}",
    "Reflexionen brauchen einen Raum": "Reflections need a room",
    "Hörplatz '{}' gibt es nicht": "Listening position '{0}' does not exist",
    "Die Varianten brauchen verschiedene Namen": "The variants need different names",
    (
        "Quelle '{}': eigene Richtcharakteristik lässt sich nicht speichern, Quelle mit "
        "Lautsprecher.quelle anlegen"
    ): (
        "Source '{0}': an own directivity cannot be saved, create the source with "
        "Lautsprecher.quelle"
    ),
    "{} ist keine oder eine beschädigte Projektdatei": "{0} is not a project file or is damaged",
    "Verfahren '{}' braucht einen Raum": "Method '{0}' needs a room",
    "Schnittebene '{}' gibt es nicht": "Section plane '{0}' does not exist",
    "Schnittebenen brauchen einen Raum": "Section planes need a room",
    "Lautsprecher {} (Hersteller: {}, Lizenz: {})": (
        "Loudspeaker {0} (manufacturer: {1}, licence: {2})"
    ),
    "Material {} (Hersteller: {})": "Material {0} (manufacturer: {1})",
    "Mit dem Projekt werden diese Daten weitergegeben, bitte die Rechte prüfen: ": (
        "This data is passed on with the project, please check the rights: "
    ),
    "Den Namen '{}' oder '{}' gibt es zweimal": "The name '{0}' or '{1}' exists twice",
    "Ohne aktive Quelle braucht der Blick ein blickziel_m": (
        "Without an active source the view needs a blickziel_m"
    ),
    "Platz '{}' gibt es in diesem Ergebnis nicht": "Position '{0}' does not exist in this result",
    "Rasterweite muss größer 0 sein, Ohrhöhe nicht negativ": (
        "The grid size must be greater than 0, the ear height must not be negative"
    ),
    "Publikumsfläche ist steiler als {} Grad": "The audience area is steeper than {0} degrees",
    "Raster ist zu grob, keine Zellmitte liegt in der Fläche": (
        "The grid is too coarse, no cell centre is inside the area"
    ),
    "Hülle nicht geschlossen (siehe Raum.pruefe), dauer_s angeben": (
        "The hull is not closed (see Raum.pruefe), state dauer_s"
    ),
    "Strahlenzahl, Radius und Auflösung müssen größer 0 sein": (
        "Number of rays, radius and resolution must be greater than 0"
    ),
    "Empfangskugel schneidet eine Fläche, radius_m verkleinern": (
        "A receiver sphere cuts a surface, reduce radius_m"
    ),
    "Negative Verzögerungen sind hier nicht möglich": "Negative delays are not possible here",
    "Die Dauer muss zwischen 0,05 und 0,5 s liegen": "The duration must be between 0.05 and 0.5 s",
    "Strahlen": "Rays",
    "Strahlen auf der Grafikkarte": "Rays on the graphics card",
    "Strahlen und Wellen": "Rays and waves",
    "Keine Karte im Report zu: {}": "No map in the report for: {0}",
    'Der Report braucht matplotlib: pip install "akufora[karte]"': (
        'The report needs matplotlib: pip install "akufora[karte]"'
    ),
    "Veraltet und nicht im Report: {}": "Out of date and not in the report: {0}",
    "Möglich sind 1 bis {} Terzen": "1 to {0} bands are possible",
    'Richtbilder brauchen matplotlib: pip install "akufora[karte]"': (
        'Directivity plots need matplotlib: pip install "akufora[karte]"'
    ),
    "'{}' kennt keine Angabe {}": "'{0}' has no entry {1}",
    "Die Wand, an der das Teil liegt, gibt es in diesem Saal nicht": (
        "The wall the part belongs to does not exist in this hall"
    ),
    "Ein Grundriss braucht mindestens 3 Ecken": "A floor plan needs at least 3 corners",
    "Der Saal hat keinen freien Grundriss": "The hall has no free floor plan",
    "Die Stirnwand bleibt eine gerade Wand mit ihren beiden Ecken": (
        "The front wall stays one straight wall with its two corners"
    ),
    "Das Portal ist größer als '{}' dahinter": "The proscenium is larger than '{0}' behind it",
    "Das Portal von '{}' ist breiter als die Stirnwand": (
        "The proscenium of '{0}' is wider than the front wall"
    ),
    "Das Portal von '{}' ist höher als der Saal": "The proscenium of '{0}' is higher than the hall",
    "Der Rang beginnt erst hinter dem Saal oder hat keine Länge": (
        "The balcony starts behind the hall or has no length"
    ),
    "Jedes Teil braucht einen Namen": "Every part needs a name",
    "Den Namen '{}' gibt es schon": "The name '{0}' already exists",
    (
        "Die Stirnwand muss bei 0 m zwischen der letzten und der ersten Ecke liegen, "
        "alle anderen Ecken dahinter"
    ): (
        "The front wall must be at 0 m between the last and the first corner, all other "
        "corners behind it"
    ),
    "Der Grundriss überschneidet sich oder berührt sich selbst": (
        "The floor plan crosses or touches itself"
    ),
    "'{}' ist breiter als die Wand oder ragt darüber hinaus": (
        "'{0}' is wider than the wall or extends beyond it"
    ),
    "Speicherplatz": "Disk space",
    "Kein Hersteller angegeben": "No manufacturer stated",
    "Das ist keine lesbare ZIP-Datei": "This is not a readable ZIP file",
    "Die Datei ist nicht in UTF-8 gespeichert": "The file is not saved in UTF-8",
    "Die Datei ist kein gültiges JSON": "The file is not valid JSON",
    "{} gibt es nicht": "{0} does not exist",
    "{} ist keine lesbare ZIP-Datei": "{0} is not a readable ZIP file",
    (
        "Der Speicherplatz für die Datenbank ist fast aufgebraucht. Schon aufgenommene "
        "Einträge bleiben erhalten."
    ): ("The disk space for the database is almost used up. Entries already added are kept."),
    "Rasterweite muss größer 0 sein": "The grid size must be greater than 0",
    "Der Abstand zu den Flächen darf nicht negativ sein": (
        "The distance to the surfaces must not be negative"
    ),
    "Schnittebene liegt nicht im Raum": "The section plane is not inside the room",
    "Kein Rasterpunkt der Schnittebene liegt im Raum": (
        "No grid point of the section plane is inside the room"
    ),
    "von_m und bis_m müssen verschieden sein": "Start and end must be different",
    "Kein Rasterpunkt der Schnittebene hält {} m Abstand zu allen Flächen": (
        "No grid point of the section plane keeps {0} m distance to all surfaces"
    ),
    "Ordnung darf nicht negativ sein": "The order must not be negative",
    "Reflektogramm gilt für genau einen Punkt": "A reflectogram applies to exactly one point",
    "Sprachpegel muss eine Zahl sein": "The speech level must be a number",
    "Der Sprachpegel braucht mindestens eine aktive Quelle": (
        "The speech level needs at least one active source"
    ),
    "Absorptionsfläche muss größer 0 sein": "The absorption area must be greater than 0",
    "Mittlerer Absorptionsgrad muss zwischen 0 und 1 liegen": (
        "The mean absorption coefficient must be between 0 and 1"
    ),
    "Ergebnis '{}' gibt es in '{}' nicht": "Result '{0}' does not exist in '{1}'",
    "'{}' ist mit anderem Verfahren oder Ort gerechnet": (
        "'{0}' was calculated with a different method or place"
    ),
    "'{}' ist mit anderen Angaben gerechnet als '{}': ": (
        "'{0}' was calculated with other settings than '{1}': "
    ),
    "Am Platz kommt weder Direktschall noch eine Reflexion an": (
        "Neither direct sound nor a reflection arrives at the position"
    ),
    ("Das 3D-Modell braucht Dreiecke mit je einer Farbe"): (
        "The 3D model needs triangles with one colour each"
    ),
    ("Das 3D-Modell enthält ungültige Koordinaten"): ("The 3D model contains invalid coordinates"),
    ("Das 3D-Modell nennt Ecken, die es nicht gibt"): (
        "The 3D model refers to corners that do not exist"
    ),
    ("Maße und Bezugspunkt brauchen je drei Zahlen"): (
        "Dimensions and reference point each need three numbers"
    ),
    ("Gehäusemaße müssen größer 0 und höchstens {} m sein"): (
        "Enclosure dimensions must be greater than 0 and at most {0} m"
    ),
    ("{}: 3D-Modelle nur als .glb, .gltf, .obj, .dxf oder .skp"): (
        "{0}: 3D models only as .glb, .gltf, .obj, .dxf or .skp"
    ),
    ("Vorderseite und Oberseite müssen verschiedene Achsen sein"): (
        "Front and top must be different axes"
    ),
    ("{} enthält nur Volumenkörper. Im CAD-Programm vorher in Netze umwandeln"): (
        "{0} contains only solids. Convert them to meshes in the CAD program first"
    ),
    "3D-Modell zu {} ({})": ("3D model for {0} ({1})"),
    "{} nennt Ecken, die es nicht gibt": "{0} refers to corners that do not exist",
    "{} enthält keine Gehäusedaten": "{0} contains no enclosure data",
    (
        "Unter {} liegt kein freier Boden, das Material der Publikumsfläche lässt sich dort "
        "nicht einsetzen"
    ): (
        "There is no free floor below {0}, the material of the audience area cannot be applied "
        "there"
    ),
    "Einfluss der Materialien: ": "Influence of the materials: ",
    "Lauf {} von {}: ": "Run {0} of {1}: ",
    "Durchgang {} von höchstens {}: ": "Pass {0} of at most {1}: ",
    "Die Aufnahme ist länger als {} Sekunden": "The recording is longer than {0} seconds",
}
