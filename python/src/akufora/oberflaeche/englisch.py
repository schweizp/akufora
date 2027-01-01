# SPDX-License-Identifier: GPL-3.0-or-later
"""Englische Texte der Oberflaeche, zum deutschen Text im Programm; siehe `sprache`."""

ENGLISCH = {
    "senkrecht": "vertical",
    "„{name}“": "“{name}”",
    "„{name}“: {grund}": "“{name}”: {grund}",
    "nicht importieren": "do not import",
    "Modell in der Datei": "Model in the file",
    "Anzahl": "Count",
    "Messdaten": "Measurement data",
    "Maximalpegel in 1 m": "Maximum level at 1 m",
    "Elemente": "Elements",
    "Höhe je Element": "Height per element",
    "{name} importieren": "Import {name}",
    "Lautsprecher der Datei": "Loudspeakers in the file",
    "Datenbank …": "Database …",
    "Unter allen importierten Lautsprechern suchen": "Search all imported loudspeakers",
    "Datei …": "File …",
    "Messdaten aus SOFA oder CSV importieren": "Import measurement data from SOFA or CSV",
    "aus Messdaten": "from measurement data",
    "Messdaten importieren": "Import measurement data",
    "Nullpunkt {achse}": "Origin {achse}",
    "Dieser Punkt der Datei wird zum Nullpunkt": "This point of the file becomes the origin",
    "Drehung gegen den Uhrzeigersinn": "Rotation counterclockwise",
    "Lage": "Placement",
    (
        "XLD nennt Ort, Ausrichtung, Delay, Gain und EQ jeder Box, aber keine Messdaten. Bitte "
        "je Modell angeben, womit gerechnet wird. Bei Line-Arrays steht nur ein Eintrag in der "
        "Datei: Zahl und Höhe der Elemente hier eintragen, die Winkel danach in den "
        "Eigenschaften."
    ): (
        "XLD gives the position, orientation, delay, gain and EQ of every box, but no "
        "measurement data. Please choose what to calculate with for each model. For "
        "line arrays the file holds only one entry: enter the number and height of the "
        "elements here, and the angles later under Properties."
    ),
    "wie „{name}“": "same as “{name}”",
    "Im Projekt schon vorhandene ersetzen: {doppelt}": (
        "Replace those already in the project: {doppelt}"
    ),
    "\nLine-Arrays lassen sich nicht seitlich kippen: {gekippt}": (
        "\nLine arrays cannot be tilted sideways: {gekippt}"
    ),
    "Kein Lautsprecher zum Importieren gewählt.": "No loudspeaker selected for import.",
    "Anlage: {orte}": "System: {orte}",
    "\nRaum: {wert}": "\nRoom: {wert}",
    "{text}\nAlle {anlage} Lautsprecher liegen im Raum.": (
        "{text}\nAll {anlage} loudspeakers are inside the room."
    ),
    "{text}\nAußerhalb des Raums ({aussen} von {anlage}): {aussen2}": (
        "{text}\nOutside the room ({aussen} of {anlage}): {aussen2}"
    ),
    "{achse} {a} bis {b}": "{achse} {a} to {b}",
    " und {namen} weitere": " and {namen} more",
    "Saal in 3D": "Hall in 3D",
    "Alle": "All",
    "Frequenzgang": "Frequency response",
    "Nachhallzeit je Terz": "Reverberation time per band",
    "Energie-Zeit-Kurve": "Energy-time curve",
    "Impulsantwort": "Impulse response",
    "Karte": "Map",
    "3D-Ansicht mit Karte": "3D view with map",
    "Varianten nebeneinander": "Variants side by side",
    "Differenz zu einer Variante": "Difference to a variant",
    "Reflektogramm": "Reflectogram",
    "Reflexionswege im Saal": "Reflection paths in the hall",
    "Ankunftszeit (Delays)": "Arrival time (delays)",
    "Polardiagramm": "Polar diagram",
    "Richtdiagramm": "Directivity plot",
    "Richtung": "Direction",
    "Wellenausbreitung als Animation": "Wave propagation as an animation",
    "Wellen&ausbreitung als Animation …": "Wave propagation as an &animation …",
    "Waagrecht in Ohrhöhe": "Horizontal at ear height",
    "Senkrecht, längs durch die Mitte": "Vertical, lengthwise through the middle",
    "Senkrecht, quer durch die Mitte": "Vertical, crosswise through the middle",
    "In 100 ms läuft der Schall rund 34 m weit.": "In 100 ms sound travels about 34 m.",
    "bis {f} Hz": "up to {f} Hz",
    "Tiefere Töne haben längere Wellen und sind schneller gerechnet.": (
        "Lower tones have longer waves and are calculated faster."
    ),
    (
        "Alle eingeschalteten Lautsprecher geben zugleich einen kurzen Impuls ab, mit ihrem Pegel, "
        "Delay, EQ und ihrer Polung. Der Film zeigt, wie er sich im Saal ausbreitet, auf Wände "
        "trifft und sich überlagert. Eigene Ebenen kommen aus Einfügen → Schnittebene."
    ): (
        "All loudspeakers that are switched on emit a short pulse at the same time, with their "
        "level, delay, EQ and polarity. The film shows how it spreads in the hall, hits walls and "
        "overlaps. Your own planes come from Insert → Section plane."
    ),
    "Dauer": "Duration",
    "Ebene": "Plane",
    "Berechnen": "Calculate",
    "Frequenzen": "Frequencies",
    "Schalldruck in der Ebene": "Sound pressure in the plane",
    "Zeitpunkt": "Point in time",
    "{faktor}-mal langsamer": "{faktor} times slower",
    "Zeitlupe": "Slow motion",
    "Als Video speichern (GIF) …": "Save as video (GIF) …",
    "Animiertes GIF: läuft im Browser und in Präsentationen.": (
        "Animated GIF: plays in the browser and in presentations."
    ),
    "Anhalten": "Pause",
    "Abspielen": "Play",
    "Video speichern": "Save video",
    "Animiertes GIF (*.gif)": "Animated GIF (*.gif)",
    "Das Video wird gespeichert …": "Saving the video …",
    "Das Video lässt sich nicht speichern:\n{pfad}\n\n{fehler}": (
        "The video cannot be saved:\n{pfad}\n\n{fehler}"
    ),
    "Einfluss geschätzter Materialwerte": "Influence of estimated material values",
    "&Einfluss geschätzter Materialwerte auf T30 …": (
        "&Influence of estimated material values on T30 …"
    ),
    "T30 in s mit den eingestellten\nMaterialwerten": "T30 in s with the\nmaterial values as set",
    "T30 in s, wenn die Material-\nwerte abweichen": "T30 in s if the\nmaterial values deviate",
    "So liest du die Tabelle: Die Strahlen starten zufällig, deshalb ergibt jede Rechnung ein "
    "etwas anderes T30, auch wenn sonst alles gleich ist. Die erste Spalte zeigt nur diese "
    "Schwankung. Die zweite zeigt den ganzen Bereich, wenn zusätzlich die Materialwerte "
    "abweichen. Ist sie viel breiter als die erste, kommt es auf gute Materialwerte an. Ist schon "
    "die erste breit, rechne genauer.": (
        "How to read the table: the rays start at random, so every calculation gives a slightly "
        "different T30 even if everything else is the same. The first column shows only this "
        "variation. The second shows the whole range if the material values deviate as well. If "
        "it is much wider than the first, good material values matter. If the first is already "
        "wide, calculate with higher accuracy."
    ),
    "{von} bis {bis}": "{von} to {bis}",
    "T30 je Hörplatz": "T30 per listening position",
    "Alle Lautsprecher sind stumm, oder es gibt keine.": (
        "All loudspeakers are muted, or there are none."
    ),
    "Report als PDF dazulegen": "Add the report as a PDF",
    "Je Variante ein Report mit Karten, Kennwerten und Diagrammen aller aktuellen "
    "Ergebnisse. Bei großen Projekten dauert das Vorbereiten dadurch länger.": (
        "One report per variant with maps, parameters and diagrams of all up-to-date results. "
        "For large projects, this makes the preparation take longer."
    ),
    "Horizontal und vertikal": "Horizontal and vertical",
    "Horizontal": "Horizontal",
    "Vertikal": "Vertical",
    "Welcher Schnitt durch die Achse der Box zu sehen ist": (
        "Which section through the axis of the box is shown"
    ),
    "Abstrahlballon": "Directivity balloon",
    "Schnittebene {name}": "Section plane {name}",
    "Platz {i} ({x:.1f}; {y:.1f}; {z:.1f} m)": "Position {i} ({x:.1f}; {y:.1f}; {z:.1f} m)",
    "Alle Hörplätze": "All listening positions",
    "Alle Plätze": "All positions",
    "Pegel fällt nicht ringsum um 6 dB ab": "Level does not drop by 6 dB all around",
    "Saal": "Hall",
    "Bühne": "Stage",
    "Podest im Saal": "Platform inside the hall",
    "Bühnenhaus": "Stage house",
    "Raum hinter einem Portal in der Stirnwand": "Room behind a proscenium in the front wall",
    "Rang": "Balcony",
    "Freie Platte an Rückwand oder Seite, waagrecht oder ansteigend": (
        "Free slab on the rear or side wall, level or raked"
    ),
    "Tribüne": "Raked floor",
    "Ansteigender Boden, ohne einzelne Stufen": "Rising floor, without individual steps",
    "Stütze": "Column",
    "Vom Boden bis zur Decke": "From floor to ceiling",
    "Feld auf einer Wand": "Panel on a wall",
    "Anderes Material: Vorhang, Fenster, Tür": "Different material: curtain, window, door",
    "Feld auf dem Boden": "Panel on the floor",
    "Anderes Material: Bestuhlung, Teppich": "Different material: seating, carpet",
    "Vorhang": "Curtain",
    "Bestuhlung": "Seating",
    "Eben": "Flat",
    "Satteldach, First längs": "Gable roof, ridge lengthwise",
    "Satteldach, First quer": "Gable roof, ridge crosswise",
    "Schräg, steigt nach hinten": "Sloped, rising to the rear",
    "Schräg, steigt nach vorn": "Sloped, rising to the front",
    "Stirnwand": "Front wall",
    "Rückwand": "Rear wall",
    "Links": "Left",
    "Rechts": "Right",
    "Abstand von der Stirnwand": "Distance from front wall",
    "Abstand von der Rückwand": "Distance from rear wall",
    "Aus der Mitte nach rechts": "From centre to the right",
    "Tiefe": "Depth",
    "Breite": "Width",
    "Höhe": "Height",
    "Breite des Portals": "Width of proscenium",
    "Höhe des Portals": "Height of proscenium",
    "Boden liegt auf": "Floor level",
    "Oberkante vorn": "Top edge at front",
    "Oberkante hinten": "Top edge at rear",
    "Dicke der Platte": "Slab thickness",
    "Höhe der Brüstung": "Height of parapet",
    "Stärke": "Thickness",
    "Unterkante": "Bottom edge",
    "Achtung: {message}": "Attention: {message}",
    "Achtung: „{n}“ liegt außerhalb des Saals oder ist verdeckt.": (
        "Attention: “{n}” is outside the hall or hidden."
    ),
    "Saal, ": "Hall, ",
    "Wand {seite} (Ecke {seite} bis {seite2})": "Wall {seite} (corner {seite} to {seite2})",
    "Länge": "Length",
    "Breite hinten": "Width at rear",
    "Höchste Stelle": "Highest point",
    "Ecke {nr} {achse}": "Corner {nr} {achse}",
    "Grundriss": "Floor plan",
    "Saal bauen": "Build hall",
    "Saal aus Maßen bauen und ändern": "Build and change a hall from dimensions",
    "Akustik rechnen": "Calculate acoustics",
    "Materialien, Lautsprecher, Plätze und Ergebnisse": (
        "Materials, loudspeakers, positions and results"
    ),
    "Zum Ändern oben „Akustik rechnen“ wählen": (
        "To change this, choose “Calculate acoustics” above"
    ),
    "Anklicken und ziehen, an den Kästchen die Größe ändern.": (
        "Click and drag; use the handles to change the size."
    ),
    (
        "Ecken und Wände an den Kästchen ziehen. Doppelklick auf eine Wand fügt eine "
        "Ecke ein, Rechtsklick auf eine Ecke löscht sie."
    ): (
        "Drag corners and walls by their handles. Double-click a wall to insert a "
        "corner, right-click a corner to delete it."
    ),
    "Werkzeugleiste": "Toolbar",
    "&Teil des Saals": "Par&t of the hall",
    "Saal &neu beginnen": "Start hall &over",
    "Setzt alle Maße zurück und entfernt alle Teile": "Resets all dimensions and removes all parts",
    "Raster": "Grid",
    "Beim Ziehen mit der Maus rasten die Maße ein": "Dimensions snap when dragging with the mouse",
    "Weite des Bearbeitungsrasters": "Size of the editing grid",
    "Schrittweite beim Ziehen mit der Maus": "Step size when dragging with the mouse",
    "Blick": "View",
    "Teil hinzufügen": "Add part",
    "Einfügen": "Insert",
    "Ohne Anklicken einfügen": "Insert without clicking",
    "An einen üblichen Ort, danach verschiebbar": "At a usual place, can be moved afterwards",
    "Abbrechen": "Cancel",
    "Taste Esc": "Esc key",
    (
        "Teil anklicken, dann ziehen. Die Würfel ändern Größe und Höhe. Weiter mit "
        "„Akustik rechnen“ in der Werkzeugleiste"
    ): (
        "Click a part, then drag. The cubes change size and height. Continue with "
        "“Calculate acoustics” in the toolbar"
    ),
    (
        "Diese Schichten sind durch Umgruppieren oder Umbenennen entstanden und fallen "
        "bei der ersten Änderung am Saal weg:\n\n{namen}\n\nTrotzdem den Saal ändern?"
    ): (
        "These layers were created by regrouping or renaming and will be lost with the "
        "first change to the hall:\n\n{namen}\n\nChange the hall anyway?"
    ),
    (
        "Der Raum kommt aus einem 3D-Modell, seine Form lässt sich hier nicht "
        "ändern.\n\nStattdessen einen neuen Saal aus Maßen beginnen? Er ersetzt das "
        "Modell; Rückgängig holt es zurück."
    ): (
        "The room comes from a 3D model; its shape cannot be changed here.\n\nStart a new "
        "hall from dimensions instead? It replaces the model; Undo brings it back."
    ),
    "Grundriss aus DXF-Plan": "Floor plan from DXF",
    "CAD-Zeichnungen (*.dxf)": "CAD drawings (*.dxf)",
    "Plan wird eingelesen: {name}": "Reading plan: {name}",
    "Der Plan lässt sich nicht lesen": "The plan cannot be read",
    "Der Grundriss ersetzt ": "The floor plan replaces ",
    "das 3D-Modell": "the 3D model",
    "den jetzigen Saal mit seinen Teilen": "the current hall with its parts",
    ". Rückgängig holt alles zurück.": ". Undo brings everything back.",
    "Übernommen: {plan}": "Applied: {plan}",
    "{wahltext} Esc bricht ab.": "{wahltext} Esc cancels.",
    "die Wand": "the wall",
    "die Stelle auf dem Boden": "the spot on the floor",
    "{neu}: {ziel} anklicken.": "{neu}: click {ziel}.",
    "{wahltext} Das geht im Grundriss, im Längsschnitt und im 3D-Bild.": (
        "{wahltext} This works in the floor plan, the longitudinal section and the 3D view."
    ),
    "keine passende Wand": "no suitable wall",
    "kein Boden": "no floor",
    "Dort ist {was}. {wahltext} Esc bricht ab.": "There is {was} there. {wahltext} Esc cancels.",
    "Volumen {volumen_m3} m³": "Volume {volumen_m3} m³",
    "{name} (außerhalb oder verdeckt)": "{name} (outside or hidden)",
    "Raum": "Room",
    "nicht zugewiesen": "not assigned",
    "Platzhalter, kein Messwert": "Placeholder, not a measured value",
    "ohne Material": "no material",
    "Nullpunkt": "Origin",
    (
        "Summenpegel auf der Achse, 20 Hz bis 10 kHz A-bewertet, ohne Verstärkung und "
        "EQ.\nEr verteilt sich gleichmäßig auf alle Terzen, je Terz sind es {summe_db} "
        "dB weniger."
    ): (
        "Overall level on axis, 20 Hz to 10 kHz, A-weighted, without gain and EQ.\nIt is "
        "spread evenly across all third-octave bands; each band is {summe_db} dB lower."
    ),
    "Kugel (ungerichtet)": "Sphere (omnidirectional)",
    "Niere (einfach)": "Cardioid (simple)",
    "Dateien mit der Endung '{endung}' lassen sich nicht importieren.": (
        "Files ending in '{endung}' cannot be imported."
    ),
    "Wände": "Walls",
    "Boden": "Floor",
    "Decke": "Ceiling",
    "eigene Werte": "own values",
    "Die Schicht braucht einen Namen.": "The layer needs a name.",
    "Es ist keine Fläche ausgewählt.": "No surface is selected.",
    (
        "Die Schicht „{neu}“ gibt es schon. Zum Zusammenlegen im Menü Bearbeiten "
        "„Flächen umgruppieren“ wählen."
    ): (
        "The layer “{neu}” already exists. To merge them, choose “Regroup surfaces” in "
        "the Edit menu."
    ),
    ", geneigt": ", sloped",
    "nach oben": "facing up",
    "nach unten": "facing down",
    "Der Name darf nicht leer sein.": "The name must not be empty.",
    "Den Namen „{neu}“ gibt es schon.": "The name “{neu}” already exists.",
    "„{text}“ ist keine Zahl.": "“{text}” is not a number.",
    "Mittellinie": "Centre line",
    "{mitte}, {laengs} m ab vorn": "{mitte}, {laengs} m from the front",
    "Putz": "Plaster",
    "Parkett": "Parquet",
    "Akustikdecke": "Acoustic ceiling",
    "Holz": "Wood",
    "Publikum": "Audience",
    "Beispielsaal": "Example hall",
    "Reihe 3": "Row 3",
    "Mitte": "Centre",
    "Unter dem Rang": "Below the balcony",
    "Beispiel zum Ausprobieren, Materialwerte sind Annahmen": (
        "Example to try things out, material values are assumptions"
    ),
    "PNG-Bild (*.png);;SVG-Grafik (*.svg);;PDF (*.pdf)": (
        "PNG image (*.png);;SVG graphic (*.svg);;PDF (*.pdf)"
    ),
    "Diagramme und Bilder": "Diagrams and images",
    "Speichern unter …": "Save as …",
    "In die Zwischenablage": "Copy to clipboard",
    "Ergebnis": "Result",
    "Bild": "Image",
    "Ort": "Place",
    "Größe": "Quantity",
    "Terz": "Band",
    "bis Terz": "to band",
    "Lautsprecher": "Loudspeakers",
    "Verglichen mit": "Compared with",
    "(noch keines)": "(none yet)",
    "Das Bild lässt sich nicht speichern:\n{pfad}\n\n{fehler}": (
        "The image cannot be saved:\n{pfad}\n\n{fehler}"
    ),
    "Noch kein Bild möglich: Es fehlen Lautsprecher und Ergebnisse.": (
        "No image possible yet: loudspeakers and results are missing."
    ),
    "Fläche": "Surface",
    "Hörplatz": "Listening position",
    "Alle eingeschalteten": "All switched on",
    "Bild speichern": "Save image",
    "Auflösung": "Resolution",
    "Bildschirm (150 dpi)": "Screen (150 dpi)",
    "Druck (300 dpi)": "Print (300 dpi)",
    "Großer Druck (600 dpi)": "Large print (600 dpi)",
    (
        "Für PNG-Bilder und die Zwischenablage. SVG und PDF bleiben bei Linien und Text in "
        "jeder Größe scharf."
    ): "For PNG images and the clipboard. In SVG and PDF, lines and text stay sharp at any size.",
    "Reflexionen": "Reflections",
    "Bis zur 2. Ordnung": "Up to 2nd order",
    "Nur 1. Ordnung": "1st order only",
    "Ankunft": "Arrival",
    "Bis {wert} ms nach der ersten": "Up to {wert} ms after the first",
    "Bis {wert} dB unter dem lautesten": "Down to {wert} dB below the loudest",
    (
        "Zeigt nur Reflexionen bis zu einer Ordnung, Ankunftszeit oder Lautstärke, im "
        "Diagramm und im Saal"
    ): (
        "Shows only reflections up to a certain order, arrival time or level, in the diagram "
        "and in the hall"
    ),
    "Filter ({zahl})": "Filters ({zahl})",
    "Lautsprecher und/oder Materialien, auch gemischt in einer Datei": (
        "Loudspeakers and/or materials, also mixed in one file"
    ),
    "ohne Angabe": "not stated",
    "{von} bis {bis} Hz": "{von} to {bis} Hz",
    "Hersteller": "Manufacturer",
    "Kategorie": "Category",
    "Suchen, auch mehrere Wörter": "Search, several words possible",
    "{was} suchen": "Search: {was}",
    "Nach {ordnung}": "By: {ordnung}",
    "Ordnen nach": "Sort by",
    "Nur eigene": "Own only",
    "Nur mitgelieferte": "Supplied only",
    "Herkunft": "Origin of data",
    "Noch keine {was} in der Datenbank.": "{was}: nothing in the database yet.",
    "Keine {was} zu „{suchtext}“ gefunden. Kürzer oder anders suchen.": (
        "{was}: nothing found for “{suchtext}”. Try a shorter or different search."
    ),
    "{passend} von {alle} passen zur Suche": "{passend} of {alle} match the search",
    "Version": "Version",
    "Datei": "File",
    "Lautsprecher wählen": "Choose loudspeaker",
    "ZIP-Dateien importieren …": "Import ZIP files …",
    "Datenbank": "Database",
    "Materialien": "Materials",
    "Material": "Material",
    "Ordner importieren …": "Import folder …",
    "Löschen …": "Delete …",
    "Schließen": "Close",
    "Gespeichert in {ordner} ({groesse})": "Stored in {ordner} ({groesse})",
    "Zum Löschen Einträge wählen, mehrere mit Umschalt- oder Strg-Taste.": (
        "Select entries to delete, several with the Shift or Ctrl key."
    ),
    "Quelle: {quelle}": "Source: {quelle}",
    ". Lizenz: {lizenz}": ". Licence: {lizenz}",
    ". Mitgeliefert, lässt sich nicht löschen": ". Supplied, cannot be deleted",
    "{kennungen} gewählt": "{kennungen} selected",
    ", davon {loeschbar} eigene. Mitgelieferte bleiben immer erhalten": (
        ", {loeschbar} of them own. Supplied entries are always kept"
    ),
    "\nund {namen} weitere": "\nand {namen} more",
    (
        "{namen} {namen2} aus der Datenbank löschen?\n\n{liste}\n\nDas lässt sich nicht "
        "rückgängig machen. Projekte, die sie schon benutzen, haben eine eigene Kopie "
        "und bleiben unverändert."
    ): (
        "Delete {namen} {namen2} from the database?\n\n{liste}\n\nThis cannot be undone. "
        "Projects that already use them have their own copy and stay unchanged."
    ),
    "Eintrag": "entry",
    "Einträge": "entries",
    "Löschen": "Delete",
    "Nicht alles ließ sich löschen: {fehler}": "Not everything could be deleted: {fehler}",
    "Lautsprecher und/oder Materialien importieren": "Import loudspeakers and/or materials",
    "ZIP und einzelne Dateien (*.zip *.csv *.sofa *.h5 *.json)": (
        "ZIP and single files (*.zip *.csv *.sofa *.h5 *.json)"
    ),
    "Ordner mit Lautsprechern und/oder Materialien wählen": (
        "Choose folder with loudspeakers and/or materials"
    ),
    "In die Datenbank importieren": "Import into the database",
    (
        "{namen}\n\nAkufora sucht darin Lautsprecher (CSV, SOFA, HDF5), Gehäuse (JSON) und "
        "Materialien (CSV, JSON), einzeln oder gemischt. Alles andere wird übergangen. "
        "Tausend Lautsprecher brauchen einige Minuten und rund 2 GB Speicherplatz."
    ): (
        "{namen}\n\nAkufora looks in them for loudspeakers (CSV, SOFA, HDF5), enclosures (JSON) "
        "and materials (CSV, JSON), individually or mixed. Everything else is skipped. A "
        "thousand loudspeakers take a few minutes and about 2 GB of disk space."
    ),
    "Vorhandene Einträge ersetzen": "Replace existing entries",
    "Sonst bleiben gleichnamige Einträge in der Datenbank, wie sie sind": (
        "Otherwise entries with the same name stay in the database as they are"
    ),
    "Fortschritt": "Progress",
    "Einzelheiten": "Details",
    "Importieren": "Import",
    "Dateien werden gelesen …": "Reading files …",
    "Der Import ist nicht vollständig: {fehler}": "The import is incomplete: {fehler}",
    "Wird gelesen: {datei}": "Reading: {datei}",
    (
        "Abgebrochen. Was bis dahin gelesen war, steht in der Datenbank. Derselbe "
        "Import noch einmal gestartet ergänzt den Rest."
    ): (
        "Cancelled. Everything read so far is in the database. Starting the same import "
        "again adds the rest."
    ),
    (
        "Neu in der Datenbank: {lautsprecher} Lautsprecher und {materialien} Materialien."
    ): "New in the database: {lautsprecher} loudspeakers and {materialien} materials.",
    "Darin sind keine Lautsprecher oder Materialien, die Akufora lesen kann.": (
        "It contains no loudspeakers or materials that Akufora can read."
    ),
    "Schon vorhanden und unverändert: {vorhanden}.": "Already present and unchanged: {vorhanden}.",
    "Nicht lesbar: {fehler}, Gründe unten.": "Not readable: {fehler}, reasons below.",
    "Übergangen, weil ohne Messdaten: {beilagen}.": (
        "Skipped because they have no measurement data: {beilagen}."
    ),
    "Nicht lesbar": "Not readable",
    "Importiert, mit Hinweis": "Imported, with a note",
    "Übergangen": "Skipped",
    "Meter": "Metre",
    "Zentimeter": "Centimetre",
    "Millimeter": "Millimetre",
    "Zoll": "Inch",
    "Fuß": "Foot",
    "Temperatur und Feuchte": "Temperature and humidity",
    "Auf Meereshöhe rund 1013 hPa, je 100 m Höhe rund 12 hPa weniger": (
        "Around 1013 hPa at sea level, around 12 hPa less per 100 m of altitude"
    ),
    "Gilt für alle Varianten": "Applies to all variants",
    ("Trockene Luft dämpft hohe Töne stärker, die Temperatur bestimmt die Laufzeiten. "): (
        "Dry air attenuates high frequencies more; the temperature determines the travel times. "
    ),
    "Vorhandene Ergebnisse sind nach einer Änderung veraltet.": (
        "Existing results are out of date after a change."
    ),
    "Temperatur": "Temperature",
    "Relative Feuchte": "Relative humidity",
    "Luftdruck": "Air pressure",
    "OBJ-Datei importieren": "Import OBJ file",
    "y-Achse zeigt nach oben (statt z)": "y axis points up (instead of z)",
    "Eine Einheit ist ein": "One unit is one",
    "{datei} importieren": "Import {datei}",
    ("Die Zeichnung nennt keine Einheit. Mit der falschen wird der Saal zu groß oder "): (
        "The drawing does not state a unit. With the wrong one the hall becomes too large or "
    ),
    "zu klein; die Maße stehen nach dem Import unten im Fenster.": (
        "too small; the dimensions are shown at the bottom of the window after the import."
    ),
    "Name": "Name",
    "Leere Felder: Es gelten die Angaben der Datei.": (
        "Empty fields: the details in the file apply."
    ),
    "Line-Array einfügen": "Insert line array",
    "Element": "Element",
    "Höhe eines Elements": "Height of one element",
    (
        "Nötig sind die Messdaten eines einzelnen Elements, nicht die des ganzen Arrays."
    ): "This needs the measurement data of a single element, not of the whole array.",
    "Sub-Array einfügen": "Insert sub array",
    "Nebeneinander": "Side by side",
    "Niere: zwei hintereinander": "Cardioid: two, one behind the other",
    "Sub": "Sub",
    "Anordnung": "Arrangement",
    "Abstand der Mitten": "Distance between centres",
    "Report erstellen": "Create report",
    "Deutsch": "German",
    "Englisch": "English",
    "{name} (veraltet)": "{name} (out of date)",
    "Flatterechos suchen (dauert bis zu einer Minute)": (
        "Search for flutter echoes (takes up to one minute)"
    ),
    "Titel": "Title",
    "Bearbeitet von": "Prepared by",
    "Sprache": "Language",
    "Oberfläche": "User interface",
    "Die Oberfläche wechselt beim nächsten Start.": "The user interface changes at the next start.",
    "hell": "light",
    "dunkel": "dark",
    " Oberseite": " top",
    "Ergebnisse": "Results",
    "Material für „{schicht}“": "Material for “{schicht}”",
    "Suchen, z. B. Vorhang": "Search, e.g. curtain",
    "Material suchen": "Search material",
    "Eigene Materialien importieren …": "Import own materials …",
    "Alle Kategorien": "All categories",
    "Alle Hersteller": "All manufacturers",
    "Werte: Absorptionsgrad je Terz": "Values: absorption coefficient per third-octave band",
    "Gemessen von {von} bis {bis} Hz. Quelle: {herkunft}": (
        "Measured from {von} to {bis} Hz. Source: {herkunft}"
    ),
    ", aus Oktaven übertragen": ", converted from octaves",
    "Kein Material gefunden": "No material found",
    " zu „{suchtext}“": " for “{suchtext}”",
    " in der Kategorie „{currenttext}“": " in category “{currenttext}”",
    " von „{currenttext}“": " by “{currenttext}”",
    (
        "{text}. Einen kürzeren oder anderen Suchbegriff versuchen, „Alle Kategorien“ "
        "wählen oder eigene Materialien importieren."
    ): (
        "{text}. Try a shorter or different search term, choose “All categories” or "
        "import your own materials."
    ),
    "Materialien importieren": "Import materials",
    "Materialien (*.csv *.json)": "Materials (*.csv *.json)",
    "Materialien werden eingelesen: {name}": "Reading materials: {name}",
    "Nichts importiert: {fehler}. Jede Kennung darf es nur einmal geben.": (
        "Nothing imported: {fehler}. Each identifier may occur only once."
    ),
    "Die Materialien lassen sich nicht importieren:\n{pfad}\n\n": (
        "The materials cannot be imported:\n{pfad}\n\n"
    ),
    "Boxen der Gruppe": "Boxes of the group",
    "Elemente des Line-Arrays": "Elements of the line array",
    "Eckpunkte": "Corners",
    (
        "So weit bleiben die Plätze von Wänden, Boden, Decke und Einbauten "
        "weg.\nNachhall und Kennwerte brauchen mindestens 0,2 m. Mehr Abstand, bis 1 m, "
        "gibt ruhigere Werte."
    ): (
        "This is how far positions stay away from walls, floor, ceiling and "
        "fittings.\nReverberation and parameters need at least 0.2 m. A larger distance, "
        "up to 1 m, gives steadier values."
    ),
    "Eigenschaften": "Properties",
    "Links oder im 3D-Bild ein Objekt wählen, um es zu ändern.": (
        "Choose an object on the left or in the 3D view to change it."
    ),
    "Drehung": "Rotation",
    "Neigung": "Tilt",
    "Rollen": "Roll",
    "eigene Richtcharakteristik": "own directivity",
    "{muster} (im Projekt)": "{muster} (in the project)",
    "Typ": "Type",
    "Aus der Datenbank wählen …": "Choose from database …",
    "Lautsprecherdaten importieren …": "Import loudspeaker data …",
    "Pegel in 1 m": "Level at 1 m",
    "Pegel je Box": "Level per box",
    "Verstärkung": "Gain",
    "Verzögerung": "Delay",
    "umgekehrt": "inverted",
    "umgepolt": "inverted",
    "verschiedene": "several",
    "Polarität": "Polarity",
    "keine": "none",
    "Filter": "Filters",
    "EQ und Weichen …": "EQ and crossovers …",
    "Blick von hier": "View from here",
    "Boxen, Orte ab dem Nullpunkt der Gruppe, x ist vorne:": (
        "Boxes, positions relative to the origin of the group, x points forward:"
    ),
    "ja": "yes",
    "nein": "no",
    "Umgepolt: bitte ja oder nein eintragen.": "Inverted: please enter yes or no.",
    "Die Verzögerung darf nicht negativ sein.": "The delay must not be negative.",
    "x in m": "x in m",
    "y in m": "y in m",
    "z in m": "z in m",
    "Gain dB": "Gain dB",
    "Delay ms": "Delay ms",
    "Elementhöhe": "Element height",
    "Vordere Oberkante des obersten Elements": "Front top edge of the uppermost element",
    "Neigung oben": "Tilt at top",
    "{unten} m hoch": "{unten} m high",
    "Elemente von oben, Winkel zum Element darüber:": (
        "Elements from the top, angle to the element above:"
    ),
    "Winkel": "Angle",
    "Filter des gewählten Elements …": "Filters of the selected element …",
    "alle, sonst z. B. 0; 1; 2,5; 5": "all, or e.g. 0; 1; 2.5; 5",
    "Winkel, die das Flugwerk zulässt. Andere lehnt das Programm ab.": (
        "Angles the rigging allows. The program rejects others."
    ),
    "Flugwerk": "Rigging",
    "Ohrhöhe": "Ear height",
    "{flaeche_m2} m², {punkte_m} Plätze": "{flaeche_m2} m², {punkte_m} positions",
    "Auch im 3D-Bild: an den Würfeln ziehen.": "Also in the 3D view: drag the cubes.",
    "Mitte x": "Centre x",
    "Mitte y": "Centre y",
    "Richtung der Länge, 0° ist längs der x-Achse": (
        "Direction of the length, 0° is along the x axis"
    ),
    "Schicht unter dem Publikum, Absorptionsgrad bei 500 Hz und 1 kHz": (
        "Layer below the audience, absorption coefficient at 500 Hz and 1 kHz"
    ),
    "Noch keine Kennwerte: rechts unter Orte „{name}“ wählen und rechnen.": (
        "No parameters yet: choose “{name}” under Places on the right and calculate."
    ),
    "Veraltet, bitte neu rechnen.": "Out of date, please recalculate.",
    "Mittel": "Mean",
    "Bereich": "Range",
    "Eckpunkte am Boden": "Corners on the floor",
    "Ecke einfügen": "Insert corner",
    "Ecke löschen": "Delete corner",
    "Höhe z": "Height z",
    "Von": "From",
    "Bis": "To",
    "Abstand zu Flächen": "Distance to surfaces",
    "Unter 0,2 m Abstand lassen sich Nachhall und Kennwerte nicht rechnen.": (
        "Reverberation and parameters cannot be calculated with a distance below 0.2 m."
    ),
    "Verschieben auch im 3D-Bild: am Würfel der Ebene ziehen.": (
        "Can also be moved in the 3D view: drag the cube of the plane."
    ),
    "Ab der Stirnwand": "From the front wall",
    "Ab vorderem Rand": "From the front edge",
    "Rechts der Mitte": "Right of centre",
    "Auf die Mittellinie": "To the centre line",
    "Ab hier zählen alle Koordinaten: x nach hinten, y nach rechts, z nach oben. ": (
        "All coordinates count from here: x to the rear, y to the right, z up. "
    ),
    (
        "Beim Verschieben bleibt alles an seinem Platz, nur die Zahlen ändern sich, auch "
    ): "Moving it leaves everything in place, only the numbers change, also ",
    "in den Varianten. Ergebnisse bleiben gültig.": "in the variants. Results stay valid.",
    " Der vordere Rand ist der mit dem kleinsten x.": (
        " The front edge is the one with the smallest x."
    ),
    "So heißt später die Schicht, der ein Material zugewiesen wird": (
        "This will be the name of the layer that gets a material"
    ),
    "Art": "Kind",
    "frei, mit einzelnen Ecken": "free, with individual corners",
    "Zurück zum Rechteck gelten wieder Länge und Breite von vorher": (
        "Back to the rectangle, the previous length and width apply again"
    ),
    (
        "Für L-förmige, schräge oder verwinkelte Säle. Beginnt mit dem jetzigen Grundriss"
    ): "For L-shaped, slanted or irregular halls. Starts with the current floor plan",
    "Ecke {nr} {achse} in m": "Corner {nr} {achse} in m",
    "Neue Ecke zwischen {nr} und {nr2}": "New corner between {nr} and {nr2}",
    "Ecke {nr} löschen": "Delete corner {nr}",
    ("x zählt nach hinten, y nach rechts, beide ab dem Nullpunkt. Ecke 1 ist das linke "): (
        "x counts to the rear, y to the right, both from the origin. Corner 1 is the left "
    ),
    ("Ende der Stirnwand, die letzte das rechte; beide lassen sich nur seitlich schieben."): (
        "end of the front wall, the last one the right; both can only be moved sideways."
    ),
    "{zeichen}{zeile} von {ecken_m}": "{zeichen}{zeile} of {ecken_m}",
    "anders breit als vorn": "different width than at the front",
    "Hinten": "Rear",
    "Niedrigste Stelle": "Lowest point",
    "Wand": "Wall",
    "Wand im Bild wählen": "Choose wall in the image",
    "Dann im Grundriss, im Längsschnitt oder im 3D-Bild auf die Wand klicken": (
        "Then click the wall in the floor plan, the longitudinal section or the 3D view"
    ),
    "rund": "round",
    "Form": "Shape",
    "Abstand von Ecke {seite}": "Distance from corner {seite}",
    "Abstand von links": "Distance from the left",
    "Schicht": "Layer",
    "Betrifft nur das Bild, gerechnet wird immer mit der Fläche": (
        "Affects the image only, calculations always include the surface"
    ),
    "Anzeige": "Display",
    "Material zuweisen …": "Assign material …",
    "Flächen umgruppieren …": "Regroup surfaces …",
    "Einzelne Flächen in eine andere oder neue Schicht legen": (
        "Move single surfaces to another or a new layer"
    ),
    "Absorption": "Absorption",
    "Bis dahin rechnet das Programm mit Absorptionsgrad 0,10.": (
        "Until then the program calculates with an absorption coefficient of 0.10."
    ),
    "0,05 für glatte Flächen, 0,3 bis 0,7 für Publikum und starke Gliederung": (
        "0.05 for smooth surfaces, 0.3 to 0.7 for audience and strong relief"
    ),
    "Streugrad": "Scattering coefficient",
    "Je Terz verschieden, hier das Mittel bei 500 Hz und 1 kHz. ": (
        "Different per band; this is the mean at 500 Hz and 1 kHz. "
    ),
    "Eine Änderung gilt für alle Terzen.": "A change applies to all bands.",
    "Quelle": "Source",
    "wie das Betriebssystem": "same as the operating system",
    "automatisch, wenn es sich lohnt": "automatic, when it pays off",
    "immer, auch eingebaute Grafik": "always, including integrated graphics",
    "nicht zum Rechnen nutzen": "do not use for calculations",
    "Einstellungen": "Settings",
    "Maus": "Mouse",
    "Fenster wird aufgebaut …": "Setting up the window …",
    "verschiebt": "moves",
    "dreht": "rotates",
    "nach vorn holt heran": "forward zooms in",
    "nach vorn schiebt weg": "forward zooms out",
    "Mittlere Taste im 3D-Bild": "Middle button in the 3D view",
    "Mausrad": "Mouse wheel",
    (
        "Mit gedrückter Umschalttaste gilt das andere. Die linke Taste dreht immer, die "
        "rechte verschiebt immer."
    ): (
        "Holding Shift does the other one. The left button always rotates, the right button "
        "always moves."
    ),
    "Report und Tabellen": "Report and tables",
    "Darstellung": "Appearance",
    "Farbschema": "Colour scheme",
    ("Noch kein Raum. Oben „Saal bauen“ wählen oder unter Datei ein Modell importieren."): (
        "No room yet. Choose “Build hall” at the top or import a model under File."
    ),
    "Länge (x)": "Length (x)",
    "Breite (y)": "Width (y)",
    "Höhe (z)": "Height (z)",
    "Hülle": "Hull",
    "Volumen": "Volume",
    "Raumoberfläche": "Room surface area",
    (
        "Größte Maße des Raums aus dem 3D-Modell. Seine Form lässt sich nur im "
        "Ursprungsprogramm ändern, danach neu importieren. „Saal bauen“ oben beginnt "
        "stattdessen einen neuen Saal."
    ): (
        "Largest dimensions of the room from the 3D model. Its shape can only be changed in the "
        "original program; import it again afterwards. “Build hall” at the top starts a new hall "
        "instead."
    ),
    ("Hier nur zum Nachsehen. Maße und Teile ändern geht im Modus „Saal bauen“."): (
        "For viewing only. Change dimensions and parts in the “Build hall” mode."
    ),
    "trapezförmig": "trapezoidal",
    "rechteckig": "rectangular",
    "frei, {anzahl} Ecken": "free-form, {anzahl} corners",
    "Größte Länge": "Largest length",
    "Größte Breite": "Largest width",
    "Grundfläche": "Floor plan area",
    "Teile": "Parts",
    "auf dem Boden": "on the floor",
    "in Ohrhöhe": "at ear height",
    "Deckkraft der Karte": "Opacity of the map",
    "Publikumsflächen in &Ohrhöhe": "Audience areas at &ear height",
    "Karte {prozent} %": "Map {prozent} %",
    "Zeigt Umriss und Karte der Publikumsflächen in Ohrhöhe statt auf dem Boden": (
        "Shows outline and map of the audience areas at ear height instead of on the floor"
    ),
    "Deckkraft der Karte in Ohrhöhe: je kleiner, desto mehr scheint durch": (
        "Opacity of the map at ear height: the lower, the more shows through"
    ),
    "Beim Blick vom Hörplatz liegen Publikumsflächen auf dem Boden": (
        "In the view from a listening position, audience areas lie on the floor"
    ),
    (
        "Wo Umriss und Karte im 3D-Bild liegen. Gerechnet wird immer in Ohrhöhe. Beim "
        "Blick vom Hörplatz liegen sie auf dem Boden."
    ): (
        "Where outline and map appear in the 3D view. Calculations always use ear height. In the "
        "view from a listening position they lie on the floor."
    ),
    "Grafikkarte": "Graphics card",
    "Beim Rechnen": "For calculations",
    "Grafikkarte prüfen": "Test graphics card",
    (
        "Sie beschleunigt Nachhall und Kennwerte bei vielen Plätzen. Ohne passende "
        "Karte rechnet der Prozessor."
    ): (
        "It speeds up reverberation and parameters for many positions. Without a "
        "suitable card the processor does the work."
    ),
    "Festgelegt durch die Variable {umgebung}": "Set by the variable {umgebung}",
    "Grafikkarte wird geprüft …": "Testing graphics card …",
    "Gerechnet wird auf dem Prozessor. {fehler}.": "The processor does the calculations. {fehler}.",
    "„{name}“ rechnet richtig und lässt sich nutzen.": (
        "“{name}” calculates correctly and can be used."
    ),
    "Pegel": "Level",
    "Wie laut es an einem Platz ist.": "How loud it is at a position.",
    (
        "10 dB mehr klingen etwa doppelt so laut, 3 dB sind gut hörbar. Ziel ist meist, "
        "dass alle Plätze höchstens 3 dB vom Mittel abweichen."
    ): (
        "10 dB more sounds about twice as loud, 3 dB is clearly audible. The usual goal "
        "is that all positions deviate from the mean by no more than 3 dB."
    ),
    "Nachhallzeit T30": "Reverberation time T30",
    (
        "Wie lange der Raum nachklingt: die Zeit, bis der Schall um 60 dB abgefallen "
        "ist, hochgerechnet aus einem Abfall von 30 dB."
    ): (
        "How long the room keeps sounding: the time until the sound has dropped by 60 "
        "dB, extrapolated from a drop of 30 dB."
    ),
    (
        "Anhalt bei voll besetztem Saal: Sprache 0,8 bis 1,2 s, verstärkte Musik um 1 "
        "s, klassische Musik 1,6 bis 2,2 s. Große Säle liegen höher als kleine."
    ): (
        "Guide for a fully occupied hall: speech 0.8 to 1.2 s, amplified music around 1 "
        "s, classical music 1.6 to 2.2 s. Large halls are higher than small ones."
    ),
    "Nachhallzeit T20": "Reverberation time T20",
    "Wie T30, aber aus den ersten 20 dB des Abfalls hochgerechnet.": (
        "Like T30, but extrapolated from the first 20 dB of the decay."
    ),
    (
        "T20 und T30 sollten ähnlich sein. Weichen sie stark ab, klingt der Raum "
        "ungleichmäßig aus, etwa wegen eines halligen Nebenraums oder Flatterechos."
    ): (
        "T20 and T30 should be similar. If they differ strongly, the room decays "
        "unevenly, for example because of a reverberant side room or flutter echoes."
    ),
    "Frühe Abklingzeit EDT": "Early decay time EDT",
    ("Wie hallig der Raum an diesem Platz wirkt: Nachhallzeit aus den ersten 10 dB des Abfalls."): (
        "How reverberant the room seems at this position: reverberation time from the "
        "first 10 dB of the decay."
    ),
    (
        "Richtwerte wie bei T30. Deutlich kürzer als T30 heißt: Der Platz bekommt viel "
        "Direktschall und klingt trockener als der Raum insgesamt."
    ): (
        "Guide values as for T30. Much shorter than T30 means: the position gets a lot "
        "of direct sound and sounds drier than the room as a whole."
    ),
    "Deutlichkeitsmaß C50": "Clarity C50",
    (
        "Klarheit von Sprache: Schall der ersten 50 ms, der beim Verstehen hilft, "
        "gegenüber dem späteren, der verwischt."
    ): (
        "Clarity of speech: sound of the first 50 ms, which helps understanding, "
        "compared with the later sound that blurs."
    ),
    ("Über 0 dB gut, über 3 dB sehr gut, unter −3 dB verwaschen. Höher ist für Sprache besser."): (
        "Above 0 dB good, above 3 dB very good, below −3 dB blurred. Higher is better for speech."
    ),
    "Klarheitsmaß C80": "Clarity C80",
    "Durchsichtigkeit von Musik: Schall der ersten 80 ms gegenüber dem späteren.": (
        "Transparency of music: sound of the first 80 ms compared with the later sound."
    ),
    (
        "Klassische Musik etwa −2 bis +4 dB, verstärkte Musik besser über +4 dB. Hohe "
        "Werte klingen klar, niedrige verschmelzen."
    ): (
        "Classical music around −2 to +4 dB, amplified music better above +4 dB. High "
        "values sound clear, low ones blend."
    ),
    "Deutlichkeit D50": "Definition D50",
    "IACC früh": "IACC early",
    "IACC spät": "IACC late",
    "Ähnlichkeit an beiden Ohren IACC": "Similarity at both ears IACC",
    (
        "Wie gleich der Schall an beiden Ohren ist, von 0 (ganz verschieden) bis 1 (gleich). "
        "Früh, die ersten 80 ms: wie breit die Quelle klingt. Spät: wie sehr der Hall umhüllt."
    ): (
        "How alike the sound is at both ears, from 0 (entirely different) to 1 (identical). "
        "Early, the first 80 ms: how wide the source sounds. Late: how much the reverberation "
        "envelops you."
    ),
    (
        "Je kleiner, desto räumlicher. Sehr gute Konzertsäle haben früh etwa 0,3 bis 0,4. Unter "
        "Beschallung von vorn ist der Wert höher, für Sprache schadet das nicht. Der Kopf schaut "
        "zur Mitte der Lautsprecher."
    ): (
        "The smaller, the more spacious. Very good concert halls have about 0.3 to 0.4 early. With "
        "loudspeakers in front the value is higher, which does no harm to speech. The head faces "
        "the centre of the loudspeakers."
    ),
    (
        "Anteil des Schalls, der in den ersten 50 ms ankommt. Dieselbe Aussage wie C50, "
        "nur als Zahl von 0 bis 1."
    ): (
        "Share of the sound that arrives in the first 50 ms. Says the same as C50, only "
        "as a number from 0 to 1."
    ),
    "Für Sprache über 0,5. Das entspricht C50 über 0 dB.": (
        "For speech above 0.5. That corresponds to C50 above 0 dB."
    ),
    "Schwerpunktzeit Ts": "Centre time Ts",
    "Wann der Schall im Mittel ankommt. Kleine Werte heißen klar, große hallig.": (
        "When the sound arrives on average. Small values mean clear, large ones reverberant."
    ),
    "Übliche Säle liegen bei 60 bis 260 ms, für Sprache besser am unteren Ende.": (
        "Typical halls are at 60 to 260 ms, for speech better at the lower end."
    ),
    "Stärkemaß G": "Sound strength G",
    (
        "Wie viel lauter der Raum eine Quelle macht, verglichen mit 10 m Abstand im Freien."
    ): "How much louder the room makes a source, compared with 10 m distance outdoors.",
    (
        "Übliche Säle liegen bei −2 bis +10 dB. Vor allem für unverstärkte Musik wichtig."
    ): "Typical halls are at −2 to +10 dB. Important above all for unamplified music.",
    "Seitenschallgrad LF": "Lateral energy fraction LF",
    (
        "Anteil des frühen Schalls, der von der Seite kommt. Er lässt Musik breit und "
        "umhüllend wirken."
    ): (
        "Share of the early sound that comes from the side. It makes music sound wide "
        "and enveloping."
    ),
    "Übliche Säle liegen bei 0,05 bis 0,35. Höher wirkt räumlicher.": (
        "Typical halls are at 0.05 to 0.35. Higher sounds more spacious."
    ),
    "Sprachübertragungsindex STI": "Speech transmission index STI",
    "Wie gut man Sprache versteht, von 0 (gar nicht) bis 1 (perfekt).": (
        "How well speech is understood, from 0 (not at all) to 1 (perfectly)."
    ),
    (
        "Unter 0,30 schlecht, bis 0,45 schwach, bis 0,60 ausreichend, bis 0,75 gut, "
        "darüber ausgezeichnet. Aussagekräftig ist er erst mit dem Störgeräusch im "
        "Saal."
    ): (
        "Below 0.30 bad, to 0.45 poor, to 0.60 fair, to 0.75 good, above that excellent. It is "
        "only meaningful with the background noise in the hall."
    ),
    "Sprachpegel": "Speech level",
    "Wie laut die Sprache an einem Platz ankommt.": "How loud speech arrives at a position.",
    ("Er sollte 10 bis 15 dB über dem Störgeräusch liegen, etwa von Lüftung und Publikum."): (
        "It should be 10 to 15 dB above the background noise, for example from "
        "ventilation and audience."
    ),
    "Echo-Kriterium für Sprache": "Echo criterion for speech",
    "Ob ein später, kräftiger Rückwurf als eigenes Echo auffällt.": (
        "Whether a late, strong reflection stands out as a separate echo."
    ),
    (
        "Über 1,0 hören viele Leute ein Echo. Solche Plätze sind schraffiert. Abhilfe: "
        "die Fläche, von der es kommt, dämpfen oder nicht direkt anstrahlen."
    ): (
        "Above 1.0 many people hear an echo. Such positions are hatched. Remedy: treat "
        "the surface it comes from, or do not aim directly at it."
    ),
    "Echo-Kriterium für Musik": "Echo criterion for music",
    "Wie das Echo-Kriterium für Sprache; Musik verdeckt Echos stärker.": (
        "Like the echo criterion for speech; music masks echoes more."
    ),
    "Über 1,8 hören viele Leute ein Echo. Solche Plätze sind schraffiert.": (
        "Above 1.8 many people hear an echo. Such positions are hatched."
    ),
    "Absorptionsgrad α": "Absorption coefficient α",
    "Wie viel Schall eine Fläche schluckt, von 0 (nichts) bis 1 (alles).": (
        "How much sound a surface absorbs, from 0 (nothing) to 1 (everything)."
    ),
    (
        "Beton 0,02, Parkett 0,05 bis 0,1, schwerer Vorhang oder besetzte Stühle 0,5 "
        "bis 0,9. Hängt stark von der Frequenz ab."
    ): (
        "Concrete 0.02, parquet 0.05 to 0.1, heavy curtain or occupied chairs 0.5 to "
        "0.9. Depends strongly on frequency."
    ),
    ("Welcher Teil des zurückgeworfenen Schalls in alle Richtungen geht statt wie im Spiegel."): (
        "Which part of the reflected sound goes in all directions instead of as in a mirror."
    ),
    "Glatte Wand 0,05, Publikum und stark gegliederte Flächen 0,3 bis 0,7.": (
        "Smooth wall 0.05, audience and strongly structured surfaces 0.3 to 0.7."
    ),
    "Nachhall nach Sabine und Eyring": "Reverberation after Sabine and Eyring",
    "Schnelle Schätzung aus Raumgröße und Materialien, ganz ohne Rechnung.": (
        "Quick estimate from room size and materials, without any calculation run."
    ),
    (
        "Beide setzen voraus, dass die Dämpfung gleichmäßig verteilt ist. Sabine passt "
        "bei wenig, Eyring bei viel Dämpfung. Genauer ist „Nachhall und Kennwerte“."
    ): (
        "Both assume evenly distributed absorption. Sabine suits little absorption, "
        "Eyring a lot. “Reverberation and parameters” is more accurate."
    ),
    "Standardabweichung": "Standard deviation",
    "Wie stark die Plätze untereinander abweichen.": (
        "How strongly the positions differ from one another."
    ),
    (
        "Rund zwei Drittel der Plätze liegen höchstens so weit vom Mittel. Je kleiner, "
        "desto gleichmäßiger ist der Saal versorgt."
    ): (
        "About two thirds of the positions are no further than this from the mean. The "
        "smaller it is, the more evenly the hall is covered."
    ),
    "Verfolgt den Schall mit seinen Reflexionen durch den Saal.": (
        "Follows the sound with its reflections through the hall."
    ),
    (
        "Zeigt, wie hallig der Raum ist und wie gut Sprache und Musik an jedem Platz "
        "ankommen: Pegel, T30, C80, STI und mehr. Für die meisten Fragen die richtige "
        "Wahl. Unter 100 bis 200 Hz ungenau, dafür gibt es „Bassbereich“."
    ): (
        "Shows how reverberant the room is and how well speech and music arrive at "
        "every position: level, T30, C80, STI and more. The right choice for most "
        "questions. Inaccurate below 100 to 200 Hz; use “Bass range” for that."
    ),
    "Nur der Schall, der direkt vom Lautsprecher kommt, ohne Raum und Verdeckung.": (
        "Only the sound that comes straight from the loudspeaker, without room and obstruction."
    ),
    (
        "Zeigt, ob die Lautsprecher alle Plätze gleichmäßig abdecken und wie sie sich "
        "überlagern. Dauert Sekunden, gut zum Ausrichten. Sagt nichts über Hall und "
        "Verständlichkeit."
    ): (
        "Shows whether the loudspeakers cover all positions evenly and how they "
        "overlap. Takes seconds, good for aiming. Says nothing about reverberation and "
        "intelligibility."
    ),
    "Direkter Schall und bis zu zwei Reflexionen, mit Verdeckung und Beugung.": (
        "Direct sound and up to two reflections, with obstruction and diffraction."
    ),
    (
        "Zeigt, was die ersten Rückwürfe am Pegel ändern und welche Plätze hinter "
        "Säulen oder Kanten liegen. Ohne Nachhall."
    ): (
        "Shows how the first reflections change the level and which positions lie "
        "behind columns or edges. Without reverberation."
    ),
    "Rechnet tiefe Töne als Wellen. Kann Minuten dauern.": (
        "Calculates low frequencies as waves. Can take minutes."
    ),
    (
        "Zeigt, wo es im Saal dröhnt und wo Bass fehlt, und wie Subwoofer zusammenwirken. Nur "
        "Pegel bis 250 Hz, keine Aussage zur Sprache."
    ): (
        "Shows where the hall booms and where bass is missing, and how subwoofers work "
        "together. Level up to 250 Hz only, says nothing about speech."
    ),
    "Alle Verfahren zusammen, vom Bass bis zu den Höhen. Dauert am längsten.": (
        "All methods combined, from bass to treble. Takes longest."
    ),
    (
        "Dieselben Kenngrößen wie „Nachhall und Kennwerte“, aber mit genauerem Bass. "
        "Für das Endergebnis und zum Export als WAV."
    ): (
        "The same quantities as “Reverberation and parameters”, but with more accurate "
        "bass. For the final result and for export as WAV."
    ),
    (
        "Rechnet alle Verfahren nacheinander, die schnellen zuerst.\nGut für die Pause "
        "oder über Nacht. Was schon gerechnet und aktuell ist, bleibt. Scheitert eine "
        "Rechnung, geht es mit der nächsten weiter."
    ): (
        "Runs all methods one after another, the fast ones first.\nGood for a break or "
        "overnight. What is already calculated and up to date stays. If one calculation "
        "fails, the next one follows."
    ),
    "<h2>Kenngrößen</h2><p>Richtwerte sind Anhaltspunkte, keine Grenzwerte.</p>": (
        "<h2>Quantities</h2><p>Guide values are reference points, not limits.</p>"
    ),
    "<h2>Verfahren</h2>": "<h2>Methods</h2>",
    "Blau": "Blue",
    "Viridis, auch bei Farbsehschwäche": "Viridis, suitable for colour vision deficiency",
    "Cividis, auch bei Farbsehschwäche": "Cividis, suitable for colour vision deficiency",
    "Turbo (Regenbogen)": "Turbo (rainbow)",
    "Jet (Regenbogen)": "Jet (rainbow)",
    "Farben, Linien und Ziel: {name}": "Colours, lines and target: {name}",
    "Neu …": "New …",
    "Ändern …": "Edit …",
    "Eigene Skala anlegen, ausgehend von der gewählten": (
        "Create own scale, based on the selected one"
    ),
    "Auch für neue Projekte verwenden": "Use for new projects too",
    "Stufen und Bereich automatisch an die Karte anpassen": (
        "Fit steps and range to the map automatically"
    ),
    (
        "Nutzt in jeder Karte den ganzen Farbbereich, sonst bleibt die Stufenbreite fest"
    ): "Uses the full colour range in every map, otherwise the step width stays fixed",
    "Bis {max_feste_stufen}; mehr Stufen zeigen feinere Übergänge": (
        "Up to {max_feste_stufen}; more steps show finer transitions"
    ),
    "Üblich: {stufe} {einheit}": "Usual: {stufe} {einheit}",
    "Fließende Übergänge statt Stufen": "Smooth transitions instead of steps",
    "Feste Grenzen": "Fixed limits",
    "Dann bedeutet dieselbe Farbe in jeder Karte dieser Größe dasselbe": (
        "Then the same colour means the same in every map of this quantity"
    ),
    "Aus den Karten": "From the maps",
    "Passend für die gezeigte Karte und dieselbe in allen Varianten": (
        "Suitable for the map shown and the same in all variants"
    ),
    "Isolinien bei": "Contour lines at",
    "runden Stufengrenzen, sonst z. B. 85; 88": "round step limits, or e.g. 85; 88",
    "Histogramm neben den Karten in Bildern und Report": (
        "Histogram next to the maps in images and report"
    ),
    "Zielbereich: Plätze außerhalb schraffieren": "Target range: hatch positions outside",
    "mindestens": "at least",
    "höchstens": "at most",
    "Toleranzband: Werte um ein Ziel einheitlich färben": (
        "Tolerance band: one colour for values around a target"
    ),
    "Werte daneben ebenfalls einheitlich färben": "One colour for values outside as well",
    "Feste Grenzen von": "Fixed limits from",
    "Feste Grenzen bis": "Fixed limits to",
    "Zielbereich mindestens": "Target range at least",
    "Zielbereich höchstens": "Target range at most",
    "Ziel des Toleranzbands": "Target of the tolerance band",
    "Ganz zeigen": "Show all",
    "Achsen einstellen …": "Set axes …",
    "Achsen einstellen": "Set axes",
    "Achsen …": "Axes …",
    "{achse}, von": "{achse}, from",
    "{achse}, bis": "{achse}, to",
    "Übliche": "Defaults",
    "Zurück zum ganzen Bild": "Back to the whole image",
    "Beide Achsen behalten denselben Maßstab, der Ausschnitt wächst dafür.": (
        "Both axes keep the same scale; the section grows to fit."
    ),
    "Das Ende einer Achse muss über dem Anfang liegen.": (
        "The end of an axis must be above its start."
    ),
    "Anfang und Ende der Achsen festlegen. Im Bild holt das Mausrad heran, über der Beschriftung "
    "einer Achse nur diese. Ziehen verschiebt, ein Doppelklick zeigt wieder alles.": (
        "Set the start and end of the axes. In the image the mouse wheel zooms, over the labels of "
        "an axis only that axis. Dragging moves, a double click shows everything again."
    ),
    "Mittel der Karte": "Mean of the map",
    "Median der Karte": "Median of the map",
    "Fester Wert": "Fixed value",
    "Mittel und Median folgen den Werten jeder Karte, auch nach einer neuen Rechnung. Median: Auf "
    "der einen Hälfte der Fläche ist der Wert kleiner, auf der anderen größer. Ein fester Wert "
    "gilt für alle Karten dieser Größe.": (
        "Mean and median follow the values of each map, also after a new calculation. Median: the "
        "value is lower on one half of the area and higher on the other. A fixed value applies to "
        "all maps of this quantity."
    ),
    "Erlaubt darunter": "Allowed below",
    "Erlaubt darüber": "Allowed above",
    "Farbe im Toleranzband": "Colour within the tolerance band",
    "Farbe für zu niedrig": "Colour for too low",
    "Farbe für zu hoch": "Colour for too high",
    "Farbskala": "Colour scale",
    "Höchstens so viele Stufen": "Maximum number of steps",
    "Breite einer Stufe": "Width of one step",
    "von": "from",
    "bis": "to",
    "Stufe der Differenzkarte": "Step of the difference map",
    "Ziel": "Target",
    "Erlaubt": "Allowed",
    "darunter,": "below,",
    "darüber": "above",
    "Zu niedrig / zu hoch": "Too low / too high",
    "Vorgaben": "Defaults",
    "{name} (feste Werte)": "{name} (fixed values)",
    "Eigene Skala": "Own scale",
    "Eigene Skala {nr}": "Own scale {nr}",
    ("„{name}“ wird noch gebraucht für: {nutzer}. Dort zuerst eine andere Farbskala wählen."): (
        "“{name}” is still needed for: {nutzer}. Choose another colour scale there first."
    ),
    "Der Zielbereich braucht eine untere oder obere Grenze.": (
        "The target range needs a lower or upper limit."
    ),
    "Diese Skala bringt ihre Grenzen mit und gilt nur für diese Größe.": (
        "This scale brings its own limits and applies only to this quantity."
    ),
    "Die Farbskala gilt für alle Größen, alles andere nur für diese.": (
        "The colour scale applies to all quantities, everything else only to this one."
    ),
    "Farbe wählen": "Choose colour",
    "{stufen}: {prozent} % der Plätze": "{stufen}: {prozent}% of positions",
    "Fasst alle Terzen von der oberen bis zu dieser Auswahl zusammen": (
        "Combines all bands from the upper one to this selection"
    ),
    "nur diese Terz": "this band only",
    "Projekt": "Project",
    "Rechnen": "Calculate",
    "Hörplätze": "Listening positions",
    "Projekt (*.akufora)": "Project (*.akufora)",
    "Projekt (*.akufora *.raumakustik)": "Project (*.akufora *.raumakustik)",
    "Neues Projekt": "New project",
    "Nachhall und Kennwerte": "Reverberation and parameters",
    "Direktschall": "Direct sound",
    "Direktschall und Reflexionen": "Direct sound and reflections",
    "Bassbereich bis 250 Hz": "Bass range up to 250 Hz",
    "Breitband-Impulsantwort": "Broadband impulse response",
    "Vorschau": "Preview",
    "Standard": "Standard",
    "Genau": "Fine",
    "Schräg": "Oblique",
    "Von oben": "From above",
    "Von vorne": "From the front",
    "Von der Seite": "From the side",
    "Automatische Sicherung nicht möglich, selbst speichern!": (
        "Automatic backup not possible, please save yourself!"
    ),
    "Ohne 3D-Ansicht": "Without 3D view",
    "&Zuletzt geöffnet": "Open &recent",
    "&Datei": "&File",
    "&Neu": "&New",
    "&Öffnen …": "&Open …",
    "&Beispielsaal laden": "Load exa&mple hall",
    "&Speichern": "&Save",
    "Speichern &unter …": "Save &as …",
    "Kopie zum &Weitergeben …": "Copy to &pass on …",
    "Raummodell &importieren …": "&Import room model …",
    "Saa&l bauen": "&Build hall",
    "&Grundriss aus DXF-Plan …": "Floor plan from &DXF …",
    "&Anlage aus EASE Focus importieren (XLD) …": "Import system from &EASE Focus (XLD) …",
    "Eins&tellungen …": "Se&ttings …",
    "B&eenden": "E&xit",
    "&Bearbeiten": "&Edit",
    "&Rückgängig": "&Undo",
    "&Wiederholen": "&Redo",
    "A&usschneiden": "Cu&t",
    "&Kopieren": "&Copy",
    "E&infügen": "&Paste",
    "&Verdoppeln": "&Duplicate",
    "U&mbenennen": "Rena&me",
    "&Löschen": "De&lete",
    "&Flächen umgruppieren …": "Re&group surfaces …",
    "&Nur diesen Lautsprecher einschalten (Solo)": "Switch on this loudspeaker &only (solo)",
    "&Alle Lautsprecher einschalten": "Switch on &all loudspeakers",
    "&Delays vorschlagen …": "&Suggest delays …",
    "Ausrichtun&g vorschlagen …": "Suggest a&iming …",
    "&Sprache und Störgeräusch …": "Speech and background &noise …",
    "&Temperatur und Feuchte …": "Temperature and &humidity …",
    "Gezeigtes &Ergebnis neu berechnen": "Recalculate result sho&wn",
    "Veraltete Ergebnisse neu &berechnen": "Recalculate out-o&f-date results",
    "Alle Ergebnisse neu berec&hnen": "R&ecalculate all results",
    "&Offene Rechnungen starten": "Start an&y outstanding calculations",
    "Offene Rechnungen starten ({offen})": "Start outstanding calculations ({offen})",
    "{name} (noch zu rechnen)": "{name} (still to calculate)",
    "Starten: Rechtsklick oder rechts unter „Rechnen“": (
        "Start: right-click or on the right under “Calculate”"
    ),
    "{strahlen} Strahlen": "{strahlen} rays",
    "{offen} Rechnungen stehen noch aus. Starten: rechts unter „Rechnen“": (
        "{offen} calculations are outstanding. Start them on the right under “Calculate”"
    ),
    "Eine Rechnung steht noch aus. Starten: rechts unter „Rechnen“": (
        "One calculation is outstanding. Start it on the right under “Calculate”"
    ),
    "Rechnet nacheinander, was beim Weitergeben des Projekts wegblieb, mit denselben "
    "Einstellungen und in allen Varianten": (
        "Calculates one after the other what was left out when the project was passed on, with the "
        "same settings and in all variants"
    ),
    "Kopie zum Weitergeben": "Copy to pass on",
    "Mit 3D-Ansicht für den Browser": "With 3D view for the browser",
    "Auf der Web-Plattform sind Saal, Lautsprecher und Hörplätze dann im Browser zu sehen, "
    "auch ohne Rechenergebnisse.": "On the web platform, the hall, loudspeakers and listener "
    "positions can then be seen in the browser, even without calculation results.",
    "Diese Karten kommen dazu:": "These maps are added:",
    "Karten kommen dazu, sobald es aktuelle Ergebnisse für eine Fläche gibt.": "Maps are added "
    "once there are current results for an area.",
    "Karten der 3D-Ansicht": "Maps of the 3D view",
    "Das ist die geöffnete Projektdatei. Die 3D-Ansicht gibt es nur "
    "in einer Kopie. "
    "Bitte einen anderen Namen wählen.": "This is the open project file. The 3D view is only "
    "available in a copy. Please choose another name.",
    "Kopie wird vorbereitet": "Preparing the copy",
    "Ohne Rechenergebnisse (rund {groesse})": "Without calculation results (about {groesse})",
    "Mit Rechenergebnissen (bis zu {groesse})": "With calculation results (up to {groesse})",
    "Saal, Lautsprecher, Plätze und alle Varianten. Wer die Datei öffnet, startet die Rechnungen "
    "dort mit einem Klick, mit denselben Einstellungen.": (
        "Hall, loudspeakers, positions and all variants. Whoever opens the file starts the "
        "calculations there with one click, using the same settings."
    ),
    "Mit Karten und Kennwerten, ohne Rohdaten der Flächen (rund {groesse})": (
        "With maps and parameters, without raw data of the areas (about {groesse})"
    ),
    "Karten, Kennwerte, Vergleich und Report sind nach dem Öffnen sofort da, Hörplätze sind "
    "vollständig. Nur für einzelne Plätze auf Publikumsflächen und Schnittebenen fehlen "
    "Impulsantwort und Energie-Zeit-Kurve.": (
        "Maps, parameters, comparison and report are there as soon as the file is opened, and "
        "listener positions are complete. Only single positions on audience areas and section "
        "planes lack their impulse response and energy-time curve."
    ),
    "Alles, auch die Rohdaten jedes Platzes auf den Flächen.": (
        "Everything, including the raw data of every position on the areas."
    ),
    "Dieses Projekt kam ohne die Rohdaten der Flächen. Karten und Kennwerte sind vollständig, für "
    "Impulsantworten und Kurven einzelner Plätze das Ergebnis links mit Rechtsklick neu "
    "berechnen.": (
        "This project came without the raw data of the areas. Maps and parameters are complete; "
        "for impulse responses and curves of single positions, right-click the result on the left "
        "and recalculate it."
    ),
    "höchstens {groesse}": "at most {groesse}",
    "nicht aufgezeichnet": "not recorded",
    "weniger als 1 s": "less than 1 s",
    "{groesse} beim letzten Speichern": "{groesse} when last saved",
    "noch nicht gespeichert": "not saved yet",
    "{ort}, {anzahl} Plätze": "{ort}, {anzahl} positions",
    "{raster}, jetzt eingestellt: {jetzt} m": "{raster}, now set to {jetzt} m",
    "Projektdatei": "Project file",
    "Rechenzeit": "Computing time",
    "Größe in der Datei": "Size in the file",
    "Fertig gerechnet": "Finished",
    "{zeit:%d.%m.%Y, %H:%M:%S} Uhr, Version {version}": (
        "{zeit:%Y-%m-%d, %H:%M:%S}, version {version}"
    ),
    "{tag:%d.%m.%Y}, Version {version}": "{tag:%Y-%m-%d}, version {version}",
    "{dauer}, {fehlen} ohne Angabe": "{dauer}, {fehlen} not recorded",
    "Speicherbedarf": "Storage",
    "Am größten": "Largest",
    "Alle Varianten zusammen.": "All variants together.",
    "Nicht mehr gebrauchte Ergebnisse links anklicken und löschen, das macht die Datei beim "
    "nächsten Speichern kleiner.": (
        "Click results you no longer need on the left and delete them; this makes the file "
        "smaller the next time you save."
    ),
    "Karten und Kennwerte sind nach dem Öffnen sofort da.": (
        "Maps and parameters are there as soon as the file is opened."
    ),
    "Dein geöffnetes Projekt und seine Ergebnisse bleiben, wie sie sind.": (
        "Your open project and its results stay as they are."
    ),
    "Die Kopie enthält diese importierten Daten vollständig:": (
        "The copy contains this imported data in full:"
    ),
    "weniger als 1 MB": "less than 1 MB",
    "{name} - ohne Ergebnisse": "{name} - without results",
    "Das ist die geöffnete Projektdatei. Was in der Kopie fehlt, wäre dort verloren. Bitte einen "
    "anderen Namen wählen.": (
        "This is the open project file. Whatever the copy leaves out would be lost there. "
        "Please choose a different name."
    ),
    "&Einfügen": "&Insert",
    "&Lautsprecher": "&Loudspeaker",
    "Line-&Array …": "Line &array …",
    "S&ub-Array …": "S&ub array …",
    "&Hörplatz": "Listening &position",
    "&Publikumsfläche als Rechteck": "Audience area as &rectangle",
    "Publikumsfläche auf ganzem &Boden …": "Audience area on whole &floor …",
    "&Schnittebene, waagrecht": "Section plane, &horizontal",
    "Schnittebene, sen&krecht": "Section plane, &vertical",
    "Nullpunkt auf die Mittellinie": "Origin to the centre line",
    "Im Bild ausblenden": "Hide in image",
    "Hier anhören …": "Listen here …",
    "Publikumsflächen": "Audience areas",
    "Schnittebenen": "Section planes",
    "&Varianten": "V&ariants",
    "&Neue Variante …": "&New variant …",
    "&Umbenennen …": "&Rename …",
    "Karten neben&einander …": "Maps side by &side …",
    "&Kennwerte als Tabelle (CSV) …": "&Parameters as table (CSV) …",
    "Daten&bank": "Data&base",
    "Lautsprecher und/oder Materialien aus &ZIP-Dateien importieren …": (
        "Import loudspeakers and/or materials from &ZIP files …"
    ),
    "Lautsprecher und/oder Materialien aus &Ordner importieren …": (
        "Import loudspeakers and/or materials from f&older …"
    ),
    "&Lautsprecher verwalten …": "Manage &loudspeakers …",
    "&Materialien verwalten …": "Manage &materials …",
    "Aus&gabe": "&Output",
    "Am &Hörplatz anhören …": "&Listen at a position …",
    "&Diagramme und Bilder …": "&Diagrams and images …",
    "&Report erstellen (PDF) …": "Create &report (PDF) …",
    "&Tabelle (CSV) …": "&Table (CSV) …",
    "Impulsantworten als &WAV …": "Impulse responses as &WAV …",
    "Impulsantworten als &SOFA …": "Impulse responses as &SOFA …",
    "&3D-Modell (glTF) …": "&3D model (glTF) …",
    "&Ansicht": "&View",
    "Abstrahl&kegel (−6 dB)": "&Coverage cones (−6 dB)",
    "Aus": "Off",
    "&Alle Schichten zeigen": "Show &all layers",
    "Abstand &messen": "&Measure distance",
    "Fensteraufteilung &zurücksetzen": "&Reset window layout",
    "&Hilfe": "&Help",
    "&Anleitung (im Browser)": "&Manual (in the browser)",
    "&Kenngrößen und Verfahren erklärt": "&Quantities and methods explained",
    "&Praxistest und Rückmeldebogen (im Browser)": (
        "&Field test and feedback form (in the browser)"
    ),
    "&Fehlerbericht zeigen": "Show &error report",
    "&Über Akufora": "&About Akufora",
    "Variante": "Variant",
    "Angezeigter und bearbeiteter Stand des Projekts": (
        "State of the project that is shown and edited"
    ),
    (
        "Abstand der Plätze in der Karte. Halbes Raster heißt viermal so viele Plätze "
        "und entsprechend längere Rechnung.\nZwischenwerte: Fläche links anklicken, "
        "Eigenschaften"
    ): (
        "Distance between positions in the map. Half the grid means four times as many "
        "positions and a correspondingly longer calculation.\nOther values: click the "
        "area on the left, then Properties"
    ),
    "Alle Verfahren": "All methods",
    "{name} ({strahlen}.000 Strahlen)": "{name} ({strahlen},000 rays)",
    "Verfahren": "Method",
    "Orte": "Places",
    "Genauigkeit": "Accuracy",
    "Differenz zu": "Difference to",
    "Bewertung": "Weighting",
    "Wie üblich": "Usual",
    "A-bewertet, dB(A)": "A-weighted, dB(A)",
    "Unbewertet (Z)": "Unweighted (Z)",
    (
        "A-bewertet: wie das Ohr, tiefe Töne zählen weniger. Unbewertet: alle Töne zählen "
        "gleich, gut für den Bass.\nWie üblich: der Pegel über alle Terzen A-bewertet, "
        "einzelne Terzen und Bereiche unbewertet."
    ): (
        "A-weighted: like the ear, low frequencies count less. Unweighted: all frequencies "
        "count equally, good for the bass.\nUsual: the level across all third-octave bands is "
        "A-weighted, single bands and ranges are unweighted."
    ),
    "Farben, Linien und Ziel …": "Colours, lines and target …",
    "Sprache und Störgeräusch …": "Speech and background noise …",
    "Bei Änderungen sofort neu rechnen": "Recalculate immediately after changes",
    "Der Direktschall folgt der Anlage, auch beim Ziehen im Saal": (
        "The direct sound follows the system, also while dragging in the hall"
    ),
    "Kennwerte an den Hörplätzen": "Parameters at the listening positions",
    "Projekt wird geöffnet: {name}": "Opening project: {name}",
    "Die Datei lässt sich nicht öffnen": "The file cannot be opened",
    "Projekt wird gespeichert: {name}": "Saving project: {name}",
    "Größe der Rechenergebnisse in der Datei: {groesse}": (
        "Size of the results in the file: {groesse}"
    ),
    "Größe der Projektdatei: {groesse}": "Size of the project file: {groesse}",
    "Sicherung wird geöffnet: {name}": "Opening backup: {name}",
    "Report wird vorbereitet": "Preparing report",
    "Die Datei lässt sich nicht speichern": "The file cannot be saved",
    ". Enthält importierte Daten": ". Contains imported data",
    "Gespeichert: {pfad}{hinweis}": "Saved: {pfad}{hinweis}",
    "Kopie zum Weitergeben speichern": "Save copy to pass on",
    "{name} - Kopie": "{name} - copy",
    "Wer die Datei bekommt, kann sie benutzen. Bitte vorher klären, ob du sie weitergeben darfst. "
    "Auch ein Report nennt die Absorptionsgrade der Materialien, aber keine Messdaten der "
    "Lautsprecher.": (
        "Whoever receives the file can use it. Please check first whether you may pass it on. A "
        "report also states the absorption coefficients of the materials, but no measurement data "
        "of the loudspeakers."
    ),
    "Kopie speichern …": "Save copy …",
    (
        "Die Projektdatei wurde inzwischen von anderer Seite "
        "geändert:\n{pfad}\n\n„Überschreiben“ verwirft diese fremden Änderungen endgültig. "
        "„Speichern unter …“ behält beide Fassungen."
    ): (
        "The project file has been changed by someone else in the "
        "meantime:\n{pfad}\n\n“Overwrite” discards those changes for good. “Save as …” "
        "keeps both versions."
    ),
    "Überschreiben": "Overwrite",
    "Projekt öffnen": "Open project",
    "Noch keine Projekte": "No projects yet",
    "&Liste leeren": "&Clear list",
    (
        "Die Datei gibt es nicht mehr, oder das Laufwerk fehlt:\n{pfad}\n\nDer Eintrag "
        "wurde aus der Liste entfernt."
    ): (
        "The file no longer exists, or the drive is missing:\n{pfad}\n\nThe entry was "
        "removed from the list."
    ),
    "Projekt speichern": "Save project",
    "Automatische Sicherung nicht möglich: {grund}": "Automatic backup not possible: {grund}",
    "Wiederherstellen": "Restore",
    "Sicherung löschen": "Delete backup",
    "Später": "Later",
    "Die Sicherung lässt sich nicht lesen": "The backup cannot be read",
    "Wiederhergestellt, aber noch nicht gespeichert": "Restored, but not saved yet",
    "Die laufende Rechnung abbrechen?": "Cancel the running calculation?",
    "Änderungen an „{name}“ speichern?": "Save changes to “{name}”?",
    "Saa&l ändern": "Edit ha&ll",
    "Kein Kegel bei {kegel_hz} Hz, nicht ringsum 6 dB leiser als vorne: ": (
        "No cone at {kegel_hz} Hz, not 6 dB quieter all around than in front: "
    ),
    "Plätzen": "positions",
    "Boxen": "boxes",
    "{name} ({zahl} von {orte} {was})": "{name} ({zahl} of {orte} {was})",
    "ein Raum (Menü Datei)": "a room (File menu)",
    "ein Lautsprecher (Menü Einfügen)": "a loudspeaker (Insert menu)",
    "ein Lautsprecher, der nicht stumm ist (Häkchen links)": (
        "a loudspeaker that is not muted (check mark on the left)"
    ),
    "ein Hörplatz oder eine Publikumsfläche (Menü Einfügen)": (
        "a listening position or an audience area (Insert menu)"
    ),
    "Alle Publikumsflächen": "All audience areas",
    "Alle Orte": "All places",
    " ({genau}{anzahl} Plätze)": " ({genau}{anzahl} positions)",
    "rund ": "around ",
    "je Fläche verschieden": "different per area",
    "wie eingestellt: {wie}": "as set: {wie}",
    "{flaechen} Flächen, Hülle {fehler}": "{flaechen} surfaces, hull {fehler}",
    "offen": "open",
    "geschlossen": "closed",
    "Nachhall nach Sabine: {wert} s": "Reverberation after Sabine: {wert} s",
    "Nachhall nach Eyring: {wert} s": "Reverberation after Eyring: {wert} s",
    "Luft: {grad} °C, {feuchte:.0f} % Feuchte": "Air: {grad} °C, {feuchte:.0f}% humidity",
    "Nachhall": "Reverberation",
    "Luft:": "Air:",
    "Ändern: Doppelklick oder Rechtsklick": "To change: double-click or right-click",
    "Nullpunkt: {wo}": "Origin: {wo}",
    "{name} (nicht zugewiesen)": "{name} (not assigned)",
    "{wert} (ausgeblendet)": "{wert} (hidden)",
    "{name} (außerhalb des Raums)": "{name} (outside the room)",
    "Neu berechnen: Rechtsklick oder F5": "Recalculate: right-click or F5",
    "Im Bild einblenden": "Show in image",
    "Blick von „{name}“. Zurück über Ansicht, etwa Schräg": (
        "View from “{name}”. Go back with View, for example Oblique"
    ),
    "Messen: zwei Punkte im Saal anklicken": "Measure: click two points in the hall",
    "zweiten Punkt anklicken": "click the second point",
    "dort ist nichts zum Messen": "there is nothing to measure there",
    "Abstand {weit}, waagrecht {waagrecht}, Höhenunterschied {hoch}": (
        "Distance {weit}, horizontal {waagrecht}, height difference {hoch}"
    ),
    "Messen: {text}": "Measure: {text}",
    "Neue Variante": "New variant",
    "Name:": "Name:",
    "„{name}“ gibt es schon.": "“{name}” already exists.",
    "Umbenennen": "Rename",
    (
        "„{name}“ ist die Grundlage des Projekts und lässt sich nicht löschen. Wähle "
        "zuerst oben in der Leiste die Variante, die weg soll."
    ): (
        "“{name}” is the basis of the project and cannot be deleted. First choose the "
        "variant to remove in the toolbar at the top."
    ),
    "Das Projekt hat noch keine Varianten.": "The project has no variants yet.",
    "Bitte warten, bis die laufende Rechnung fertig ist.": (
        "Please wait until the running calculation has finished."
    ),
    (
        "Die Variante „{name}“ mit ihren Ergebnissen löschen? Das lässt sich nicht "
        "rückgängig machen."
    ): "Delete the variant “{name}” with its results? This cannot be undone.",
    (
        "Dafür braucht es dasselbe aktuelle Ergebnis in mindestens zwei Varianten. "
        "Rechts unter „Variante“ „Alle Varianten“ wählen und rechnen."
    ): (
        "This needs the same up-to-date result in at least two variants. On the right, "
        "choose “All variants” under “Variant” and calculate."
    ),
    "Das Projekt hat noch keine Varianten: Varianten → Neue Variante.": (
        "The project has no variants yet: Variants → New variant."
    ),
    "Vergleich speichern": "Save comparison",
    "{name} - Varianten": "{name} - variants",
    "Tabelle für Excel (*.csv)": "Table for Excel (*.csv)",
    "Der Nullpunkt lässt sich erst verschieben, wenn die Rechnung fertig ist.": (
        "The origin can only be moved when the calculation has finished."
    ),
    "In „{strip}“ gelegt. Zurück mit Bearbeiten → Rückgängig": (
        "Moved to “{strip}”. Go back with Edit → Undo"
    ),
    "Höhe {ort_m} m": "Height {ort_m} m",
    "Von {ort_m}": "From {ort_m}",
    "Line-Array": "Line array",
    "Subs": "Subs",
    "{name}, Element {element}": "{name}, element {element}",
    "Platz": "Position",
    "Dafür braucht das Projekt einen Raum mit einem Boden.": (
        "This needs a project with a room that has a floor."
    ),
    "{i}. {wert}, {flaeche_m2} m², Höhe {min} m": "{i}. {wert}, {flaeche_m2} m², height {min} m",
    "Publikumsfläche": "Audience area",
    "Publikum auf dieser Fläche:": "Audience on this surface:",
    "Schnittebenen brauchen einen Raum.": "Section planes need a room.",
    "Schnitt": "Section",
    ("Rot im Bild: die neue Ebene. Am Würfel ziehen oder unter Eigenschaften eingeben"): (
        "Red in the image: the new plane. Drag its cube or enter values under Properties"
    ),
    "„{name}“ kopiert": "“{name}” copied",
    "Raumflächen lassen sich hier nicht löschen": "Room surfaces cannot be deleted here",
    "Das Ergebnis „{name}“ löschen? Das lässt sich nicht rückgängig machen.": (
        "Delete the result “{name}”? This cannot be undone."
    ),
    "Raummodell importieren": "Import room model",
    "3D-Modelle ({endungen})": "3D models ({endungen})",
    "Raummodell wird eingelesen: {name}": "Reading room model: {name}",
    "Raum wählen": "Choose room",
    "Raum aus der IFC-Datei:": "Room from the IFC file:",
    (
        "{name} ist ein 2D-Plan ohne 3D-Flächen.\n\nDaraus den Grundriss für einen Saal übernehmen?"
    ): "{name} is a 2D plan without 3D surfaces.\n\nUse it as the floor plan of a hall?",
    "Das Modell lässt sich nicht importieren": "The model cannot be imported",
    "Importiert: {weiten} m (x × y × Höhe)": "Imported: {weiten} m (x × y × height)",
    "Das Modell braucht eine Nacharbeit im 3D-Programm:\n\n": (
        "The model needs rework in the 3D program:\n\n"
    ),
    (
        "Diese Schichten gibt es auch im bisherigen Raum:\n\n{wert}\n\nIhre Materialien "
        "übernehmen? Bei einem anderen Saal besser „Nein“."
    ): (
        "These layers also exist in the present room:\n\n{wert}\n\nKeep their materials? "
        "For a different hall “No” is better."
    ),
    "Lautsprecher wird geladen": "Loading loudspeaker",
    "Der Lautsprecher lässt sich nicht laden: {fehler}": (
        "The loudspeaker cannot be loaded: {fehler}"
    ),
    "Lautsprecherdaten importieren": "Import loudspeaker data",
    "Lautsprecher (*.sofa *.csv *.h5)": "Loudspeakers (*.sofa *.csv *.h5)",
    "Lautsprecherdaten werden eingelesen: {name}": "Reading loudspeaker data: {name}",
    (
        "{fehler}. Er steht in den Eigenschaften unter „Aus der Datenbank wählen“ zur "
        "Wahl. Für neue Messdaten beim Import einen anderen Namen eintragen."
    ): (
        "{fehler}. It is available in the properties under “Choose from database”. For "
        "new measurement data, enter a different name when importing."
    ),
    "Der Lautsprecher lässt sich nicht importieren": "The loudspeaker cannot be imported",
    "Der Lautsprecher ist importiert. Hinweise dazu:\n\n": (
        "The loudspeaker has been imported. Notes:\n\n"
    ),
    "Anlage importieren": "Import system",
    "Anlage aus EASE Focus (*.xld)": "EASE Focus system (*.xld)",
    "Die Anlage lässt sich nicht importieren": "The system cannot be imported",
    "{namen} Lautsprecher importiert": "{namen} loudspeakers imported",
    "Die Anlage ist importiert. Hinweise dazu:\n\n": "The system has been imported. Notes:\n\n",
    "{currenttext} wird berechnet …": "{currenttext} is being calculated …",
    " wird berechnet …": " is being calculated …",
    "Rechne eine Publikumsfläche oder Schnittebene, um eine Karte zu sehen.": (
        "Calculate an audience area or section plane to see a map."
    ),
    "\nVorschau in grobem Raster, wird verfeinert …": "\nPreview on a coarse grid, being refined …",
    "Alle Lautsprecher sind stumm.": "All loudspeakers are muted.",
    "Die Werte stehen in der Tabelle der Hörplätze.": (
        "The values are in the table of listening positions."
    ),
    "\nIn Klammern der Unterschied zu „{name}“.": "\nIn brackets the difference to “{name}”.",
    "„{ergebnis}“ ist in „{name}“ noch nicht gerechnet.": (
        "“{ergebnis}” has not been calculated in “{name}” yet."
    ),
    (
        "„{name}“ stammt aus einer älteren Version. Akufora bestimmt einmal alle "
        "Größen, danach wechselt die Karte sofort. Speichere das Projekt, damit das so "
        "bleibt."
    ): (
        "“{name}” comes from an older version. Akufora determines all quantities once; "
        "after that the map changes immediately. Save the project to keep it that way."
    ),
    "Die Farbskalen lassen sich nicht für alle Projekte speichern:\n{grund}": (
        "The colour scales cannot be saved for all projects:\n{grund}"
    ),
    (
        "Zum Anhören braucht es ein aktuelles Ergebnis mit dem Verfahren „{verfahren}“ "
        "und dem Ort „Hörplätze“. Bitte erst rechnen."
    ): (
        "Listening needs an up-to-date result with the method “{verfahren}” and the "
        "place “Listening positions”. Please calculate it first."
    ),
    "Report speichern": "Save report",
    "{titel} - Report": "{titel} - Report",
    "PDF (*.pdf)": "PDF (*.pdf)",
    "Tabelle exportieren": "Export table",
    "Übersicht: eine Zeile je Platz": "Overview: one row per position",
    "Alle Werte je Terz": "All values per band",
    "Frequenzgang, 1/12 Oktave": "Frequency response, 1/12 octave",
    "Inhalt:": "Contents:",
    "Tabelle speichern": "Save table",
    "Impulsantworten exportieren": "Export impulse responses",
    "Ordner für die WAV-Dateien": "Folder for the WAV files",
    "Diesen Ordner gibt es schon, gleichnamige Dateien darin ersetzen?\n{ordner}": (
        "This folder already exists. Replace files of the same name in it?\n{ordner}"
    ),
    "SOFA-Datei speichern": "Save SOFA file",
    "SOFA (*.sofa)": "SOFA (*.sofa)",
    "Ein 3D-Modell braucht einen Raum.": "A 3D model needs a room.",
    "3D-Modell speichern": "Save 3D model",
    "3D-Modell (*.glb)": "3D model (*.glb)",
    " mit dem Verfahren „{verfahren}“": " with the method “{verfahren}”",
    "Dafür braucht es ein aktuelles Ergebnis{was}. Bitte erst rechnen.": (
        "This needs an up-to-date result{was}. Please calculate it first."
    ),
    "Ergebnis:": "Result:",
    "Wird gespeichert: {name}": "Saving: {name}",
    "Das Speichern ist fehlgeschlagen": "Saving failed",
    "Gespeichert: {ziel}": "Saved: {ziel}",
    "\n\nAchtung: {offen} Materialien nicht zugewiesen, es gelten Platzhalter.": (
        "\n\nAttention: {offen} materials not assigned, placeholders are used."
    ),
    "\n\nAchtung, außerhalb des Raums: {values}.": "\n\nAttention, outside the room: {values}.",
    "\n\nZum Rechnen fehlt noch:\n": "\n\nStill missing for the calculation:\n",
    "In „{name}“: ": "In “{name}”: ",
    "Das liegt außerhalb des Raums:\n\n": "This is outside the room:\n\n",
    (
        "\n\nWerte an diesen Plätzen und von diesen Lautsprechern sind nicht brauchbar. "
        "Trotzdem rechnen?"
    ): (
        "\n\nValues at these positions and from these loudspeakers are not usable. "
        "Calculate anyway?"
    ),
    " in „{name}“": " in “{name}”",
    "Alles ist schon gerechnet und aktuell": "Everything is already calculated and up to date",
    "Das lässt sich nicht rechnen:\n\n": "This cannot be calculated:\n\n",
    "\n\nDas auslassen und das Übrige rechnen?": "\n\nSkip this and calculate the rest?",
    (
        "Das sind {values} Plätze. Die Ergebnisse brauchen rund {bytes} GB Arbeitsspeicher und "
        "machen auch die Projektdatei groß; die Rechnung kann sehr lange "
        "dauern.\n\nEin gröberes Raster ist meist genau genug. Trotzdem rechnen?"
    ): (
        "That is {values} positions. The results need around {bytes} GB of memory and "
        "also make the project file large; the calculation can take very long.\n\nA "
        "coarser grid is usually accurate enough. Calculate anyway?"
    ),
    "Zum Rechnen fehlt ein Lautsprecher, der nicht stumm ist.": (
        "A loudspeaker that is not muted is missing for the calculation."
    ),
    "Das lässt sich nicht neu berechnen:\n\n": "This cannot be recalculated:\n\n",
    "„{ort}“ gibt es in diesem Stand nicht.": "“{ort}” does not exist in this state.",
    "Es gibt keine Hörplätze.": "There are no listening positions.",
    "Dieses Verfahren braucht eine geschlossene Raumhülle:\n\n": (
        "This method needs a closed room hull:\n\n"
    ),
    "Der Arbeitsspeicher reicht für diese Rechnung nicht aus.": (
        "There is not enough memory for this calculation."
    ),
    "{fertig} von {gesamt} Rechnungen fertig nach {dauer}": (
        "{fertig} of {gesamt} calculations finished after {dauer}"
    ),
    "{text}. Nicht gelungen:\n\n": "{text}. Failed:\n\n",
    "Abgebrochen": "Cancelled",
    "Der Arbeitsspeicher reicht für dieses Ergebnis nicht aus.": (
        "There is not enough memory for this result."
    ),
    "{was}: fehlgeschlagen\n\n{fehler}": "{was}: failed\n\n{fehler}",
    "{was}: fehlgeschlagen\n{fehler}": "{was}: failed\n{fehler}",
    "{schritt}, läuft": "{schritt}, running",
    "läuft": "running",
    "{gesamt} von {gesamt2}: {was}": "{gesamt} of {gesamt2}: {was}",
    "{was}\n{schritt} seit {dauer}": "{was}\n{schritt} for {dauer}",
    "{was}: fertig nach {dauer} s": "{was}: finished after {dauer} s",
    "Gespeichert: {pfad}": "Saved: {pfad}",
    "Der Report ist fertig:\n{pfad}\n\nÖffnen?": "The report is finished:\n{pfad}\n\nOpen it?",
    "Fehlerbericht: {pfad}": "Error report: {pfad}",
    "Bisher gibt es keinen Fehlerbericht": "There is no error report so far",
    "Über {programm}": "About {programm}",
    " und {texte} weitere": " and {texte} more",
    (
        "Akufora wurde nicht richtig beendet. Ungespeicherte Änderungen an „{wert}“ "
        "sind gesichert, Stand {zeit:%d.%m.%Y, %H:%M} Uhr."
    ): (
        "Akufora was not closed properly. Unsaved changes to “{wert}” have been backed "
        "up, as of {zeit:%d/%m/%Y, %H:%M}."
    ),
    "\n\nProjektdatei: {pfad}": "\n\nProject file: {pfad}",
    (
        "\nSie wurde seither geändert. Akufora überschreibt sie deshalb nicht, sondern "
        "fragt beim Speichern nach einem neuen Ort."
    ): (
        "\nIt has been changed since then. Akufora therefore does not overwrite it, but "
        "asks for a new place when saving."
    ),
    "… und {texte} weitere": "… and {texte} more",
    "Anteil der Plätze mit dieser Farbe": "Share of positions with this colour",
    "Einzelheiten stehen in\n{pfad}": "Details are in\n{pfad}",
    "Derselbe Fehler noch einmal. Einzelheiten: Hilfe → Fehlerbericht zeigen": (
        "The same error again. Details: Help → Show error report"
    ),
    "Unerwarteter Fehler: {fehler}\n\n{hinweis}": "Unexpected error: {fehler}\n\n{hinweis}",
    "Hochpass": "High-pass",
    "Tiefpass": "Low-pass",
    "Glocke": "Bell",
    "Terz-EQ": "Third-octave EQ",
    "Linkwitz-Riley {wert} dB/Okt.": "Linkwitz-Riley {wert} dB/oct",
    "Butterworth {wert} dB/Okt.": "Butterworth {wert} dB/oct",
    "Eigener": "Custom",
    "Frequenzgang der Filter": "Frequency response of the filters",
    "Filter: {titel}": "Filters: {titel}",
    "Hinzufügen": "Add",
    "Entfernen": "Remove",
    "Noch kein Filter. Die Filter wirken nacheinander.": (
        "No filter yet. Filters act one after another."
    ),
    "Frequenz": "Frequency",
    "Güte Q": "Quality Q",
    "Eine Oktave breit: 1,4. Eine Terz breit: 4,3": (
        "One octave wide: 1.4. One third-octave wide: 4.3"
    ),
    "Eigener Filter aus Python, hier nicht zu ändern.": (
        "Custom filter from Python, cannot be changed here."
    ),
    "Flanke": "Slope",
    "Bei Weichen mit 12 oder 36 dB/Okt. (Linkwitz-Riley) einen der Wege umpolen.": (
        "For crossovers with 12 or 36 dB/oct (Linkwitz-Riley), invert one of the ways."
    ),
    "Verstärkung je Terz": "Gain per band",
    "Verstärkung in dB": "Gain in dB",
    "Zeigt": "Show",
    "Flächen umgruppieren": "Regroup surfaces",
    (
        "Flächen im 3D-Bild anklicken oder in der Liste wählen, dann die Schicht "
        "angeben. Decken und verdeckte Flächen lassen sich in der Liste wählen oder "
        "nach dem Ausblenden der Schichten davor."
    ): (
        "Click surfaces in the 3D view or choose them in the list, then state the "
        "layer. Ceilings and hidden surfaces can be chosen in the list or after hiding "
        "the layers in front of them."
    ),
    "Flächen dieser Schicht zeigen": "Show surfaces of this layer",
    "Einzelne Teilflächen statt ganzer ebener Flächen": (
        "Single facets instead of whole flat surfaces"
    ),
    (
        "Etwa für eine Tür, die in derselben Ebene wie die Wand liegt. Modelle bestehen "
        "oft aus vielen Dreiecken, dann zählt jedes für sich."
    ): (
        "For example for a door in the same plane as the wall. Models often consist of "
        "many triangles; then each one counts separately."
    ),
    "Flächen": "Surfaces",
    "Auswahl aufheben": "Clear selection",
    "In diese Schicht legen": "Move to this layer",
    "Eine vorhandene Schicht wählen oder einen neuen Namen eintragen": (
        "Choose an existing layer or enter a new name"
    ),
    "Schicht wählen oder neu benennen": "Choose a layer or enter a new name",
    "Verschieben": "Move",
    "Zeigen": "Show",
    "In Schicht": "In layer",
    "Alle Schichten": "All layers",
    "Fläche {teil}": "Surface {teil}",
    "{unten} bis {oben} m": "{unten} to {oben} m",
    "Nichts ausgewählt": "Nothing selected",
    "{zahl} {wort} ausgewählt, {flaeche} m²": "{zahl} {wort} selected, {flaeche} m²",
    "Die Flächen bekommen das Material der Schicht: {materialtext}": (
        "The surfaces get the material of the layer: {materialtext}"
    ),
    "Neue Schicht mit dem bisherigen Material. Danach bei Bedarf ein anderes wählen": (
        "New layer with the present material. Choose another one afterwards if needed"
    ),
    "Neue Schicht aus mehreren, noch ohne Material": (
        "New layer from several, without a material yet"
    ),
    "Python (langsam, der schnelle Rechenkern fehlt)": (
        "Python (slow, the fast calculation core is missing)"
    ),
    (
        "Akufora {programmversion}\nRechenkern: {rechenkern}\nSystem: {platform}, "
        "{machine}\nPython {python_version}, Qt {qversion}\n\nRaumakustik-Simulation für "
        "Veranstaltungssäle. Freie Software unter der GPL-3.0-or-later, ohne "
        "Gewährleistung.\n{quelltext}"
    ): (
        "Akufora {programmversion}\nCalculation core: {rechenkern}\nSystem: {platform}, "
        "{machine}\nPython {python_version}, Qt {qversion}\n\nRoom acoustics simulation "
        "for event halls. Free software under GPL-3.0-or-later, without "
        "warranty.\n{quelltext}"
    ),
    "Klatschen": "Clapping",
    "Gezupfte Töne": "Plucked notes",
    "Aus Datei …": "From file …",
    "Einfacher Kopf (berechnet)": "Simple head (calculated)",
    "Mitte aller Lautsprecher": "Centre of all loudspeakers",
    (
        "Bitte mit Kopfhörer hören, zuerst leise. Der berechnete Kopf gibt links und "
        "rechts gut wieder, vorne und hinten sowie oben und unten kaum. Klangfarbe und "
        "Lautstärke hängen auch vom Kopfhörer ab: Zum Vergleichen von Plätzen geeignet, "
        "nicht zum Beurteilen des Klangs."
    ): (
        "Please listen with headphones, quietly at first. The calculated head reproduces left "
        "and right well, but front and rear as well as up and down hardly at all. Timbre and "
        "loudness also depend on the headphones: suitable for comparing positions, not for "
        "judging the sound."
    ),
    "Die Wiedergabe ist fehlgeschlagen": "Playback failed",
    "Es gibt kein Programm zum Abspielen von WAV-Dateien": (
        "There is no program for playing WAV files"
    ),
    "Am Hörplatz anhören": "Listen at a position",
    "Alle Plätze gleich laut abspielen": "Play all positions equally loud",
    "Ohne Haken bleiben die Pegelunterschiede der Plätze hörbar": (
        "Without the check mark, level differences between positions stay audible"
    ),
    "Klang": "Sound",
    "Blick zu": "Facing",
    "Kopf": "Head",
    "Im Saal anhören": "Listen in the hall",
    "Ohne Saal anhören": "Listen without the hall",
    "Nur der Klang selbst, zum Vergleich": "Only the sound itself, for comparison",
    "Stopp": "Stop",
    "Als WAV speichern …": "Save as WAV …",
    "Aufnahme wählen": "Choose recording",
    "Aufnahme (*.wav)": "Recording (*.wav)",
    "Kopf-Messung (HRTF) wählen": "Choose head measurement (HRTF)",
    "SOFA-Datei (*.sofa)": "SOFA file (*.sofa)",
    "Wird geladen: {name}": "Loading: {name}",
    "Der Klang am Platz wird berechnet": "Calculating the sound at the position",
    "{fehler}. „Als WAV speichern“ geht trotzdem.": "{fehler}. “Save as WAV” still works.",
    "Hörprobe speichern": "Save audio sample",
    "Nicht gespeichert: {fehler}": "Not saved: {fehler}",
    "nicht auswertbar": "not evaluable",
    "„{ergebnis}“ ist in „{name}“ veraltet, bitte neu rechnen.": (
        "“{ergebnis}” is out of date in “{name}”, please recalculate."
    ),
    "„{ergebnis}“ ist in „{name}“ mit anderem Verfahren gerechnet.": (
        "“{ergebnis}” was calculated with a different method in “{name}”."
    ),
    "„{name}“ hat andere Plätze, deshalb gibt es keinen Unterschied.": (
        "“{name}” has different positions, so there is no difference."
    ),
    "{text}, „{name}“ minus „{name2}“": "{text}, “{name}” minus “{name2}”",
    "{text}: an keinem Platz auswertbar": "{text}: not evaluable at any position",
    "{von} bis {bis}{einheit}": "{von} to {bis}{einheit}",
    "unter {zahlen}{einheit}": "below {zahlen}{einheit}",
    "über {zahlen}{einheit}": "above {zahlen}{einheit}",
    (
        "{plaetze}: Mittel {mittel}{einheit}, {minimum} bis {maximum}{einheit}, "
        "Standardabweichung {standardabweichung}{einheit}"
    ): (
        "{plaetze}: mean {mittel}{einheit}, {minimum} to {maximum}{einheit}, "
        "standard deviation {standardabweichung}{einheit}"
    ),
    "\n{anteil} % im Ziel ({ziel}{einheit}), übrige schraffiert": (
        "\n{anteil}% on target ({ziel}{einheit}), others hatched"
    ),
    ", {wert} % im Toleranzband": ", {wert}% within tolerance band",
    ", {ohne_wert} ohne Wert": ", {ohne_wert} without value",
    "\n{flaeche}: Mittel {mittel}{einheit}, {minimum} bis {maximum}{einheit}": (
        "\n{flaeche}: mean {mittel}{einheit}, {minimum} to {maximum}{einheit}"
    ),
    "\nAchtung: mit verschiedener Genauigkeit gerechnet": (
        "\nAttention: calculated with different accuracy"
    ),
    "{name} in {einheit}": "{name} in {einheit}",
    "{minimum} bis {maximum}": "{minimum} to {maximum}",
    "Kenngrößen und Verfahren": "Quantities and methods",
    '<p>Weiter unten: <a href="#verfahren">Verfahren in Bildern</a></p>': (
        '<p>Further down: <a href="#verfahren">methods in pictures</a></p>'
    ),
    "Dazu kommt der Nachhall. Ergebnis: Pegel, T30, C80, STI und mehr.": (
        "Plus the reverberation. Result: level, T30, C80, STI and more."
    ),
    "Nur der gerade Weg. Ergebnis: Pegel.": "Only the straight path. Result: level.",
    "Höchstens zwei Reflexionen. Ergebnis: Pegel.": "At most two reflections. Result: level.",
    "Alles als Welle, nur bis 250 Hz. Ergebnis: Pegel.": (
        "Everything as a wave, only up to 250 Hz. Result: level."
    ),
    (
        "Unter 200 Hz als Welle, über 250 Hz als Strahlen, dazwischen überblendet. Ergebnis: alle "
        "Kenngrößen."
    ): "Below 200 Hz as a wave, above 250 Hz as rays, blended in between. Result: all quantities.",
    (
        "<p>Akufora verfolgt den Schall auf zwei Arten: Mittlere und hohe Töne laufen wie "
        "Strahlen durch den Saal, der Bass breitet sich als Welle aus, läuft um Kanten und "
        "überlagert sich. So entstehen dröhnende und leise Stellen.</p>"
    ): (
        "<p>Akufora follows the sound in two ways: mid and high frequencies travel through the "
        "hall like rays, the bass spreads as a wave, bends around edges and overlaps with itself. "
        "This creates booming and quiet spots.</p>"
    ),
    (
        "<p>Schwarz ist der direkte Weg, orange sind die ersten Reflexionen, grün die "
        "vielen gestreuten Strahlen für den Nachhall, hier drei davon. Gezählt wird, was "
        "durch die Kugel um den Hörplatz geht.</p>"
        "<p>Die Bilder bei den Verfahren zeigen, welche Töne und welcher Teil des Schalls "
        "darin stecken: nach rechts die Zeit nach dem Signal, nach oben die Tonhöhe. Alle "
        "Verfahren gelten an jedem Platz im Saal. Die Zeiten sind Beispiele aus dem "
        "Beispielsaal.</p>"
    ): (
        "<p>Black is the direct path, orange are the first reflections, green the many scattered "
        "rays for the reverberation, three of them here. What passes through the sphere around "
        "the listening position is counted.</p>"
        "<p>The pictures for the methods show which frequencies and which part of the sound they "
        "contain: time after the signal to the right, pitch upwards. All methods apply at every "
        "position in the hall. The times are examples from the example hall.</p>"
    ),
    "Mittlere und hohe Töne: Schall als Strahlen": "Mid and high frequencies: sound as rays",
    "Bass: Schall als Wellen": "Bass: sound as waves",
    "Box": "Loudspeaker",
    "Erste Reflexionen": "First reflections",
    "Nachhall aus Strahlen": "Reverberation from rays",
    "Wellen": "Waves",
    "\nOhne Differenz: In „{name}“ ist das noch nicht gerechnet.": (
        "\nNo difference: this has not been calculated in “{name}” yet."
    ),
    "Übergang": "Transition",
    "hier ungenau": "inaccurate here",
    "Erklärungen": "Explanations",
    (
        "Kein Zugriff. Vielleicht ist die Datei schreibgeschützt oder in einem anderen "
        "Programm geöffnet."
    ): "Access denied. The file may be write-protected or open in another program.",
    "Die Datei oder ihr Ordner fehlt.": "The file or its folder is missing.",
    "Auf dem Datenträger ist kein Platz mehr.": "There is no space left on the drive.",
    "Der Datenträger ist schreibgeschützt.": "The drive is write-protected.",
    (
        "Ausweg: im 3D-Programm als OBJ oder glTF exportieren und diese Datei importieren."
    ): "Way out: export as OBJ or glTF in the 3D program and import that file.",
    ("„{ergebnis}“ ist veraltet. Rechts Verfahren und Orte wie im Namen wählen, dann „Rechnen“."): (
        "“{ergebnis}” is out of date. Choose method and places as in its name on the "
        "right, then “Calculate”."
    ),
    'Nachinstallieren: pip install "{paket}"': 'Install it with: pip install "{paket}"',
    (
        "Die Datei ist beschädigt oder hat ein anderes Format, als ihre Endung "
        "sagt.\n\nTechnische Angabe: {text}"
    ): (
        "The file is damaged or has a different format than its extension "
        "says.\n\nTechnical detail: {text}"
    ),
    "Die Angabe „{args}“ fehlt.": "The entry “{args}” is missing.",
    "Es gibt keine aktiven Lautsprecher oder keine Plätze.": (
        "There are no active loudspeakers or no positions."
    ),
    "Plan": "Plan",
    "Nachgezeichnet": "Traced",
    (
        "In den Saal klicken wählt seinen Umriss. Dann die Wand anklicken, an der die "
        "Bühne liegt: Sie wird zur Stirnwand. Das Mausrad vergrößert, Ziehen verschiebt "
        "den Plan."
    ): (
        "Clicking inside the hall selects its outline. Then click the wall where the "
        "stage is: it becomes the front wall. The mouse wheel zooms, dragging moves the "
        "plan."
    ),
    (
        "Hier gibt es keinen geschlossenen Umriss. „Umriss nachzeichnen“ geht immer: "
        "Ecken der Reihe nach anklicken."
    ): (
        "There is no closed outline here. “Trace outline” always works: click the "
        "corners one after another."
    ),
    (
        "Ecken des Saals der Reihe nach anklicken, sie rasten an Linienenden ein. Die "
        "erste Ecke noch einmal anklicken (oder Eingabetaste) schließt den Umriss. "
        "Rücktaste nimmt eine Ecke zurück, Esc bricht ab."
    ): (
        "Click the corners of the hall one after another; they snap to line ends. "
        "Clicking the first corner again (or Enter) closes the outline. Backspace "
        "removes a corner, Esc cancels."
    ),
    "Grundriss aus {datei}": "Floor plan from {datei}",
    "Alles zeigen": "Show all",
    "Umriss": "Outline",
    "Umriss nachzeichnen": "Trace outline",
    "Wenn die Wände im Plan keinen geschlossenen Umriss ergeben": (
        "If the walls in the plan do not form a closed outline"
    ),
    "Kleinere Vorsprünge und Nischen fallen weg, Bogen bekommen weniger Ecken": (
        "Smaller projections and niches are dropped, arcs get fewer corners"
    ),
    "Steht nicht im Plan. Dächer und schräge Decken danach im Fenster": (
        "Not in the plan. Roofs and sloped ceilings follow later in the window"
    ),
    "Layer des Plans": "Layers of the plan",
    "Einheit": "Unit",
    "Vereinfachen bis": "Simplify up to",
    "Höhe des Saals": "Height of the hall",
    "Layer im Bild": "Layers in the image",
    "Übernehmen": "Apply",
    "Die Zeichnung nennt keine Einheit, diese ist geschätzt. Bitte die Maße prüfen.": (
        "The drawing does not state a unit, this one is estimated. Please check the dimensions."
    ),
    "keiner gefunden": "none found",
    "Wand {wand}, {laenge} m": "Wall {wand}, {laenge} m",
    "Diese Wand kann nicht die Stirnwand sein, der Saal reicht über sie hinaus.": (
        "This wall cannot be the front wall, the hall extends beyond it."
    ),
    "{plan}\n{ecken_m} Ecken, Volumen {volumen} m³": (
        "{plan}\n{ecken_m} corners, volume {volumen} m³"
    ),
    "{fehler}. Vielleicht hilft ein größerer Wert bei „Vereinfachen bis“.": (
        "{fehler}. A larger value for “Simplify up to” may help."
    ),
    "Publikumsfläche: die erste Ecke auf dem Boden anklicken. Esc bricht ab.": (
        "Audience area: click the first corner on the floor. Esc cancels."
    ),
    "Publikumsfläche: die gegenüberliegende Ecke anklicken. Esc bricht ab.": (
        "Audience area: click the opposite corner. Esc cancels."
    ),
    "Dort ist kein Boden. {erste_ecke}": "There is no floor there. {erste_ecke}",
    "Mindestens 0,5 × 0,5 m. {zweite_ecke}": "At least 0.5 × 0.5 m. {zweite_ecke}",
    "{auswahl}: {ecken}. An den Würfeln ziehen oder unter Eigenschaften eingeben": (
        "{auswahl}: {ecken}. Drag the cubes or enter values under Properties"
    ),
    "{name}: Mitte {mitte}": "{name}: centre {mitte}",
    "Diese Rechnung braucht einen Raum.": "This calculation needs a room.",
    (
        "Die Schnittebene „{schnitt}“ reicht bis {text} m an eine Wand, den Boden oder "
        "einen Einbau heran. Für dieses Verfahren braucht es mindestens 0,2 m: Ebene "
        "links anklicken und unter Eigenschaften „Abstand zu Flächen“ eintragen."
    ): (
        "The section plane “{schnitt}” comes within {text} m of a wall, the floor or a "
        "fitting. This method needs at least 0.2 m: click the plane on the left and "
        "enter “Distance to surfaces” under Properties."
    ),
    (
        "Ein Hörplatz liegt nur {text} m von einer Wand, dem Boden oder einem Einbau "
        "entfernt. Für dieses Verfahren braucht es mindestens 0,2 m."
    ): (
        "A listening position is only {text} m from a wall, the floor or a fitting. "
        "This method needs at least 0.2 m."
    ),
    "Der Hörplatz „{namen}“": "The listening position “{namen}”",
    "Ein Platz": "A position",
    " von „{wert}“": " of “{wert}”",
    "Bitte einen von beiden": "Please move one of the two",
    "Bitte den Lautsprecher": "Please move the loudspeaker",
    "{platz} liegt genau auf dem Lautsprecher „{box}“. {wen} verschieben.": (
        "{platz} is exactly on the loudspeaker “{box}”. {wen}."
    ),
    "Die Rechnung": "The calculation",
    "{wort} ist abgestürzt (Code {code}).": "{wort} has crashed (code {code}).",
    "Report": "Report",
    "Der Import": "The import",
    "Import": "Import",
    "Grundriss und Längsschnitt": "Floor plan and longitudinal section",
    "Grundriss, {laenge} × {breite} m, Stirnwand links im Bild": (
        "Floor plan, {laenge} × {breite} m, front wall on the left of the image"
    ),
    "Längsschnitt von der Seite": "Longitudinal section from the side",
    "Wand {seite}": "Wall {seite}",
    "Ecke hier einfügen": "Insert corner here",
    "{ordner} ist nicht beschreibbar": "{ordner} is not writable",
    "Gleichmäßig über den Bereich der Karte": "Evenly across the range of the map",
    "An festen Werten, dazwischen fließend": "At fixed values, smooth in between",
    "Stufen mit festen Grenzen": "Steps with fixed limits",
    "Passt sich jeder Karte an und eignet sich für alle Größen.": (
        "Adapts to every map and suits all quantities."
    ),
    ("Jede Farbe gilt genau an ihrem Wert. Darunter und darüber bleibt die äußerste Farbe."): (
        "Each colour applies exactly at its value. Below and above, the outermost colour continues."
    ),
    (
        "Jede Farbe gilt ab ihrem Wert bis zur nächsten. Darunter und darüber bleibt "
        "die äußerste Farbe."
    ): (
        "Each colour applies from its value to the next. Below and above, the outermost "
        "colour continues."
    ),
    "Eigene Farbskala": "Own colour scale",
    "Farben umkehren": "Reverse colours",
    "Aus der Karte": "From the map",
    "Werte gleichmäßig über den Bereich der gezeigten Karte verteilen": (
        "Spread values evenly across the range of the map shown"
    ),
    "Farben gelten": "Colours apply",
    "Farben und Werte": "Colours and values",
    "Oben steht der höchste Wert, wie in der Legende.": (
        "The highest value is at the top, as in the legend."
    ),
    "Die Skala braucht einen Namen.": "The scale needs a name.",
    "Den Namen „{name}“ gibt es schon.": "The name “{name}” already exists.",
    "Die Werte müssen von unten nach oben größer werden.": (
        "The values must increase from bottom to top."
    ),
    "Farbe {nr} von unten": "Colour {nr} from the bottom",
    "ab": "from",
    "bei": "at",
    "Farbe darüber einfügen": "Insert colour above",
    "Farbe entfernen": "Remove colour",
    "{tipp}, Farbe {nr} von unten": "{tipp}, colour {nr} from the bottom",
    "Wert {nr} von unten": "Value {nr} from the bottom",
    "Sprache und Störgeräusch": "Speech and background noise",
    "keines": "none",
    "Grenzkurve NR (Lüftung)": "NR curve (ventilation)",
    "Pegel je Oktave": "Level per octave",
    "Steht oft in der Vorgabe für die Lüftung": (
        "Often stated in the specification for the ventilation"
    ),
    "Störpegel bei {wert} Hz": "Noise level at {wert} Hz",
    "nicht angegeben": "not stated",
    "in 1 m vor dem lautesten Lautsprecher": "at 1 m in front of the loudest loudspeaker",
    "im Mittel der Plätze von „{name}“": "mean of the positions of “{name}”",
    "am Hörplatz „{platz}“ von „{name}“": "at the listening position “{platz}” of “{name}”",
    "Pegel der Sprache in dB(A)": "Speech level in dB(A)",
    "Störgeräusch am Platz": "Background noise at the position",
    "Oktavpegel in dB": "Octave levels in dB",
    "Summe": "Sum",
    "Pegel der Sprache": "Level of the speech",
    "Dort kommt keine Sprache an, der Ort bleibt wie vorher.": (
        "No speech arrives there, the place stays as before."
    ),
    ("Der STI enthält dann nur Hall und Echos und fällt im besetzten Saal zu gut aus."): (
        "The STI then contains only reverberation and echoes and turns out too good for "
        "an occupied hall."
    ),
    (
        "Achtung: Ohne Sprachpegel zählt der gerechnete Pegel der Lautsprecher. Das "
        "passt nur, wenn sie schon Pegel und Spektrum der Sprache haben."
    ): (
        "Attention: without a speech level, the calculated level of the loudspeakers "
        "counts. That is only right if they already have the level and spectrum of "
        "speech."
    ),
    (
        "Der Pegel lässt sich auch an den Plätzen vorgeben, sobald „Nachhall und "
        "Kennwerte“ gerechnet ist."
    ): (
        "The level can also be set at the positions once “Reverberation and parameters” "
        "has been calculated."
    ),
    (
        "Alle Lautsprecher werden dafür gemeinsam lauter oder leiser gerechnet, nur für "
        "die Sprache. Pegelkarten ändern sich nicht."
    ): (
        "For this, all loudspeakers are made louder or quieter together, for speech "
        "only. Level maps do not change."
    ),
    "Beispielsaal laden": "Load example hall",
    "Fertiger Saal zum Ausprobieren": "Ready-made hall to try things out",
    "Raummodell importieren …": "Import room model …",
    "OBJ, glTF, DXF, IFC oder SKP, auch 2D-Pläne als DXF": (
        "OBJ, glTF, DXF, IFC or SKP, also 2D plans as DXF"
    ),
    "Aus Maßen, mit Dach, Bühne, Rang und Stützen": (
        "From dimensions, with roof, stage, balcony and columns"
    ),
    "Projekt öffnen …": "Open project …",
    "Eine gespeicherte Projektdatei": "A saved project file",
    "Neu oder aus einer Datei": "New or from a file",
    "Womit beginnen?": "How would you like to start?",
    "Zuletzt geöffnet": "Recently opened",
    "{stem} öffnen": "Open {stem}",
    ", außerhalb des Raums": ", outside the room",
    "Ziel, {weite} m": "Target, {weite} m",
    "Bezug": "Reference",
    "Delay anpassen": "Adjust delay",
    "unverändert": "unchanged",
    (
        "Gerechnet mit dem Direktschall von 1 bis 4 kHz, ohne Reflexionen. Der "
        "Vorschlag ist ein Anfang, er ersetzt das Einmessen und Hören im Saal nicht."
    ): (
        "Calculated with the direct sound from 1 to 4 kHz, without reflections. The "
        "suggestion is a start, it does not replace measuring and listening in the "
        "hall."
    ),
    "Plätze": "Positions",
    "Aufgabe": "Role",
    "Delay bisher": "Present delay",
    "Vorschlag": "Suggestion",
    "Kommt nach dem Bezug an": "Arrives after the reference",
    "Delays vorschlagen": "Suggest delays",
    (
        "Bezug ist die Hauptanlage. Die Lautsprecher mit „Delay anpassen“ kommen danach "
        "an, so bleibt der Schall für die Zuhörer vorne."
    ): (
        "The reference is the main system. The loudspeakers set to “Adjust delay” "
        "arrive after it, so the sound stays at the front for the listeners."
    ),
    "Üblich sind 5 bis 20 ms, bei 0 ms treffen alle gleichzeitig ein": (
        "5 to 20 ms is usual, at 0 ms all arrive at the same time"
    ),
    "Später als der Bezug um": "Later than the reference by",
    "Aufgabe von {name}": "Role of {name}",
    "Mindestens ein Lautsprecher muss „Bezug“ sein.": (
        "At least one loudspeaker must be the “Reference”."
    ),
    "Mindestens ein Lautsprecher braucht die Aufgabe „Delay anpassen“.": (
        "At least one loudspeaker needs the role “Adjust delay”."
    ),
    "Delays werden berechnet": "Calculating delays",
    "keiner": "none",
    "Es gibt nichts zu ändern.": "There is nothing to change.",
    "{plaetze} Plätzen": "{plaetze} positions",
    "1 Platz": "1 position",
    "{von} bis {bis} ms": "{von} to {bis} ms",
    "{zeit} an {plaetze}": "{zeit} at {plaetze}",
    "Ausrichten": "Aim",
    "Azimut bisher": "Present azimuth",
    "Neigung bisher": "Present tilt",
    "Ausrichtung vorschlagen": "Suggest aiming",
    (
        "Sucht für die angehakten Lautsprecher die Richtung, bei der der Pegel auf "
        "allen Plätzen möglichst gleich und dabei hoch ist. Orte und Pegel bleiben."
    ): (
        "Searches for the direction of the ticked loudspeakers in which the level is as "
        "even as possible at all positions and still high. Positions and levels stay."
    ),
    "Mindestens einen Lautsprecher anhaken.": "Tick at least one loudspeaker.",
    "Ausrichtung wird gesucht": "Searching for the aiming",
    "Bisher: {vorher}\nMit dem Vorschlag: {nachher}": (
        "So far: {vorher}\nWith the suggestion: {nachher}"
    ),
    "Keine bessere Richtung gefunden. Bisher: {vorher}": (
        "No better direction found. So far: {vorher}"
    ),
    "\nLine-Arrays und Gruppen bleiben, wie sie sind, zählen aber mit: ": (
        "\nLine arrays and groups stay as they are, but are included: "
    ),
    ("{spanne_db} dB Unterschied zwischen lauten und leisen Plätzen, im Mittel {mittel_db} dB"): (
        "{spanne_db} dB difference between loud and quiet positions, mean {mittel_db} dB"
    ),
    "Bitte warten": "Please wait",
    "Aufgabe läuft": "Task running",
    "\nläuft seit {dauer:.0f} s": "\nrunning for {dauer:.0f} s",
    "Detailauswertung": "Detailed analysis",
    "Wege im Saal": "Paths in the hall",
    "Relative Pegel": "Relative levels",
    (
        "Der Direktschall, der zuerst eintrifft, zählt als 0 dB. Die übrigen Werte zeigen, wie "
        "viel leiser (−) oder lauter (+) ein Schallweg ist."
    ): (
        "The direct sound that arrives first counts as 0 dB. The other values show how much "
        "quieter (−) or louder (+) a sound path is."
    ),
    "Für welchen Hörplatz das Reflektogramm gilt": (
        "Which listening position the reflectogram applies to"
    ),
    "Alle Lautsprecher": "All loudspeakers",
    "Es gibt noch keinen Hörplatz: „Einfügen → Hörplatz“.": (
        "There is no listening position yet: “Insert → Listening position”."
    ),
    "„{name}“ ist stumm. Schalte ihn links ein.": "“{name}” is muted. Switch it on at the left.",
    (
        "Das Reflektogramm zeigt immer nur einen Hörplatz. Schalte „Wege im Saal“ ein, um im "
        "3D-Bild die Reflexionen aller Hörplätze zugleich zu sehen, je Platz die stärksten."
    ): (
        "A reflectogram always shows a single listening position. Switch on “Paths in the hall” "
        "to see the reflections of all listening positions at once in the 3D view, the strongest "
        "ones for each position."
    ),
    "Ziehen dreht, das Mausrad zoomt, ein Doppelklick stellt zurück.": (
        "Drag to rotate, use the mouse wheel to zoom, double-click to reset."
    ),
    "Pegel relativ zur Achse\nMitte des Körpers = {db} dB": (
        "Level relative to the axis\nCentre of the body = {db} dB"
    ),
    "„{ort}“": "“{ort}”",
    "vorne": "front",
    "links": "left",
    "oben": "up",
    (
        "Zeigt die Schallwege dieses Reflektogramms im 3D-Bild. Ein Klick auf einen Punkt "
        "im Diagramm hebt seinen Weg hervor."
    ): "Shows the sound paths of this reflectogram in the 3D view. Click a point in the chart to "
    "highlight its path.",
    "Aus welchem Ergebnis die Auswertung stammt": "Which result the analysis is based on",
    (
        "Zu Materialien gibt es keine Detailauswertung. Ihre Absorptionsgrade stehen unter "
        "„Eigenschaften“."
    ): (
        "There is no detailed analysis for materials. Their absorption coefficients are "
        "shown under “Properties”."
    ),
    (
        "Wähle im Projekt oder im 3D-Bild einen Hörplatz, einen Lautsprecher, eine "
        "Publikumsfläche oder eine Schnittebene. Dann erscheint hier die Auswertung dazu. "
        "Ein Klick auf die Überschrift „Publikumsflächen“ zeigt alle Flächen gemeinsam."
    ): (
        "Select a listening position, a loudspeaker, an audience area or a section plane in"
        " the project or in the 3D view. Its analysis then appears here. A click on the "
        "heading “Audience areas” shows all areas together."
    ),
    "Es gibt noch keinen Lautsprecher: „Einfügen → Lautsprecher“.": (
        "There is no loudspeaker yet: “Insert → Loudspeaker”."
    ),
    "Alle Lautsprecher sind stumm. Schalte links mindestens einen ein.": (
        "All loudspeakers are muted. Switch on at least one on the left."
    ),
    "Reflexionen brauchen einen Saal. Importiere ein Raummodell oder baue einen.": (
        "Reflections need a hall. Import a room model or build one."
    ),
    "Dieses Diagramm zeigt immer nur einen Hörplatz. Wähle einen aus.": (
        "This diagram always shows a single listening position. Select one."
    ),
    (
        "Das Ergebnis ist veraltet: Seit der Rechnung haben sich Saal, Lautsprecher, Plätze"
        " oder Luft geändert. F5 rechnet veraltete Ergebnisse neu."
    ): (
        "The result is out of date: the hall, loudspeakers, positions or air have changed "
        "since the calculation. F5 recalculates outdated results."
    ),
    "„Breitband-Impulsantwort“": "“Broadband impulse response”",
    "„Nachhall und Kennwerte“ oder „Breitband-Impulsantwort“": (
        "“Reverberation and parameters” or “Broadband impulse response”"
    ),
    "ein beliebiges, am schnellsten „Direktschall“": "any of them, the quickest is “Direct sound”",
    "Die vorhandenen Ergebnisse enthalten das nicht.": "The existing results do not contain this.",
    "Hier ist noch nichts gerechnet.": "Nothing has been calculated here yet.",
    " Wähle unter „Rechnen“ bei „Orte“ {ort} und als Verfahren {verfahren}.": (
        " Under “Calculate”, choose {ort} for “Places” and as the method {verfahren}."
    ),
    "Gehäuse": ("Enclosure"),
    "Gehäuse und 3D-Modell …": ("Enclosure and 3D model …"),
    "Gehäuse und 3D-Modell": ("Enclosure and 3D model"),
    ("Maße und 3D-Modell für die gewählten Lautsprecher, auch für mehrere zugleich"): (
        "Dimensions and 3D model for the selected loudspeakers, also for several at once"
    ),
    "Gehäuse: {masse}": ("Enclosure: {masse}"),
    ("Das Gehäuse lässt sich nicht speichern: {fehler}"): (
        "The enclosure cannot be saved: {fehler}"
    ),
    "Größe unbekannt, im Bild steht ein Symbol": ("Size unknown, the view shows a symbol"),
    "{masse}, mit 3D-Modell": ("{masse}, with 3D model"),
    "Vorschau des Gehäuses": ("Preview of the enclosure"),
    "+ Bezugspunkt": ("+ Reference point"),
    "{namen} und {zahl} weitere": ("{namen} and {zahl} more"),
    "unbekannt": ("unknown"),
    "3D-Modell laden …": ("Load 3D model …"),
    "3D-Modell entfernen": ("Remove 3D model"),
    "Außenmaße aus dem Datenblatt:": ("Outer dimensions from the data sheet:"),
    (
        "Bezugspunkt der Messung, um ihn dreht sich die Box. Bei 0 ist es die Mitte der "
        "Vorderseite:"
    ): (
        "Reference point of the measurement, the loudspeaker rotates around it. At 0 it is "
        "the centre of the front:"
    ),
    "Hinter der Vorderseite": ("Behind the front"),
    "Über der Mitte": ("Above the centre"),
    "Links der Mitte": ("Left of the centre"),
    ("Von der Box aus gesehen, die nach vorne strahlt"): (
        "As seen from the loudspeaker, which radiates forwards"
    ),
    "Vorne ist in der Datei": ("Front in the file is"),
    "Oben ist in der Datei": ("Top in the file is"),
    (
        "Gilt für alle Boxen dieses Typs und auch in neuen Projekten. Nur für die "
        "Darstellung: Ergebnisse ändern sich nicht."
    ): (
        "Applies to all loudspeakers of this type, also in new projects. Only for display: "
        "results do not change."
    ),
    "3D-Modell laden": ("Load 3D model"),
    "3D-Modelle ({dateien})": ("3D models ({dateien})"),
    "3D-Modell wird gelesen: {name}": ("Reading 3D model: {name}"),
    ("Das 3D-Modell lässt sich nicht laden: {fehler}"): ("The 3D model cannot be loaded: {fehler}"),
    ("Damit wäre die Box {laenge} m groß. Bitte eine andere Einheit wählen."): (
        "This would make the loudspeaker {laenge} m large. Please choose another unit."
    ),
    ("{datei}. Die Maße kommen aus dem Modell."): ("{datei}. The dimensions come from the model."),
    ("Ohne 3D-Modell steht im Bild eine Box mit diesen Maßen."): (
        "Without a 3D model, the view shows a box with these dimensions."
    ),
    (
        "Weicht von den Maßen ab, die vorher hier standen: {masse}. Stimmen Einheit, Vorne "
        "und Oben?"
    ): (
        "Differs from the dimensions entered here before: {masse}. Are unit, front and top correct?"
    ),
    "Breite, Höhe und Tiefe angeben": ("Enter width, height and depth"),
    "Gehäuse zugewiesen: {gehaeuse} Lautsprechern.": (
        "Enclosures assigned: {gehaeuse} loudspeakers."
    ),
    "Gehäuse ohne passende Messdaten in der Datenbank: {uebrig}.": (
        "Enclosures without matching measurement data in the database: {uebrig}."
    ),
    "Gehäuse ohne passende Messdaten": ("Enclosures without matching measurement data"),
    "glTF/GLB, OBJ, DXF, SKP oder Gehäusedaten als JSON": (
        "glTF/GLB, OBJ, DXF, SKP or enclosure data as JSON"
    ),
    "Die Datei nennt weder Maße noch ein Modell.": (
        "The file contains neither dimensions nor a model."
    ),
    "Besetzte Stuhlreihen": "Occupied rows of chairs",
    "Leere Stuhlreihen": "Empty rows of chairs",
    "Besetzung der Publikumsfläche": "Occupancy of the audience area",
    (
        "Stühle und Publikum schlucken viel mehr Schall als ein blanker Boden. "
        "Womit soll Akufora in dieser Fläche rechnen?"
    ): (
        "Chairs and audience absorb much more sound than a bare floor. "
        "What should Akufora use in this area?"
    ),
    "Anderes Material aus der Datenbank …": "Other material from the database …",
    "Wie der Boden darunter: {boden}": "Same as the floor below: {boden}",
    "Später änderbar unter Eigenschaften, je Variante eigens.": (
        "Can be changed later under Properties, separately for each variant."
    ),
    "Wie der Boden": "Same as the floor",
    "Anderes Material …": "Other material …",
    "Womit Akufora innerhalb der Fläche rechnet, statt mit dem Boden": (
        "What Akufora uses inside the area instead of the floor"
    ),
    "Besetzung": "Occupancy",
    (
        "Achtung: Darunter liegt kein freier Boden, das Material lässt sich nicht "
        "einsetzen. Fläche verschieben oder „Wie der Boden“ wählen."
    ): (
        "Attention: There is no free floor below, the material cannot be applied. "
        "Move the area or choose “Same as the floor”."
    ),
    (
        "Achtung: Gerechnet wird mit dem blanken Boden. Das gilt nur für den leeren Saal "
        "ohne Stühle."
    ): (
        "Attention: The bare floor is used for the calculation. This only applies to the empty "
        "hall without chairs."
    ),
    (
        "\n\nAchtung, ohne Stühle und Publikum gerechnet: {namen}. "
        "Ändern: Fläche anklicken, dann „Besetzung“."
    ): (
        "\n\nAttention, calculated without chairs and audience: {namen}. "
        "To change: click the area, then “Occupancy”."
    ),
    (
        "Hier rechnet Akufora mit dem blanken Boden, ohne Stühle und Publikum:\n\n{namen}\n\n"
        "Das gilt nur für den leeren Saal. Besetzt ist der Nachhall meist deutlich kürzer. "
        "Zum Ändern die Fläche anklicken und unter Eigenschaften die „Besetzung“ wählen.\n\n"
        "Trotzdem rechnen?"
    ): (
        "Here Akufora calculates with the bare floor, without chairs and audience:\n\n{namen}\n\n"
        "This only applies to the empty hall. When occupied, reverberation is usually much "
        "shorter. To change this, click the area and choose the “Occupancy” under "
        "Properties.\n\nCalculate anyway?"
    ),
    "&Dach durchsichtig": "Roof &transparent",
    "Dach": "Roof",
    "wie gebaut": "as built",
    "Dach {prozent} %": "Roof {prozent} %",
    "Dach aus": "Roof off",
    "durchsichtig": "transparent",
    "ausgeblendet": "hidden",
    "Deckkraft des Dachs": "Opacity of the roof",
    "Deckkraft des Dachs: je kleiner, desto mehr scheint durch": (
        "Opacity of the roof: the lower, the more shows through"
    ),
    "Dach im 3D-Bild": "Roof in the 3D view",
    "Durchsichtig ab": "Transparent from",
    "Höhe, ab der das Dach durchsichtig ist": "Height from which the roof is transparent",
    (
        "Über dieser Höhe ist der Raum durchsichtig, gemessen ab seinem tiefsten Punkt. "
        "Niedriger, wenn noch Träger oder Decken die Sicht verdecken."
    ): (
        "Above this height the room is transparent, measured from its lowest point. "
        "Lower it if beams or ceilings still block the view."
    ),
    (
        "Macht alles über einer einstellbaren Höhe durchsichtig, damit Dach und Träger die Sicht "
        "in den Saal nicht verdecken. Nur im Bild, gerechnet wird immer mit dem ganzen Raum."
    ): (
        "Makes everything above an adjustable height transparent, so that roof and beams do not "
        "block the view into the hall. Only in the view, calculations always use the whole room."
    ),
    "Beim Blick vom Hörplatz bleibt das Dach fest": (
        "In the view from a listening position the roof stays solid"
    ),
    (
        "Der Raum ist nur {hoehe} m hoch. Für ein durchsichtiges Dach eine kleinere "
        "Höhe einstellen."
    ): "The room is only {hoehe} m high. Set a lower height for a transparent roof.",
    "An &gemessene Nachhallzeit anpassen …": "&Fit to measured reverberation time …",
    "An gemessene Nachhallzeit anpassen": "Fit to measured reverberation time",
    "Anpassung an die Messung": "Fit to the measurement",
    (
        "Für die Anpassung braucht es einen Lautsprecher dort, wo bei der Messung die "
        "Schallquelle stand."
    ): "The fit needs a loudspeaker where the sound source stood during the measurement.",
    "{name}, angepasst": "{name}, fitted",
    "Gemessen": "Measured",
    "Geschätzt": "Estimated",
    (
        "T20 oder T30 in Sekunden. Was nicht gemessen ist, bleibt leer. Geschätzt ist mit den"
        " jetzigen Materialien nach Eyring."
    ): (
        "T20 or T30 in seconds. Leave empty what was not measured. The estimate uses the "
        "current materials and Eyring's formula."
    ),
    "Aus Aufnahme (WAV) …": "From recording (WAV) …",
    (
        "Impulsantworten aus einem Messprogramm oder je Datei ein platzender Luftballon, bis "
        "zum Ende des Nachhalls aufgenommen. Mehrere Dateien werden gemittelt."
    ): (
        "Impulse responses from measurement software, or one bursting balloon per file, "
        "recorded until the reverberation has died away. Several files are averaged."
    ),
    "Messwerte leeren": "Clear measured values",
    "Der Lautsprecher, der dem Ort des Knalls oder der Messquelle am nächsten liegt": (
        "The loudspeaker closest to where the balloon burst or the measurement source stood"
    ),
    "genau, mit Wellenrechnung": "accurate, wave-based",
    "schnell, mit Strahlen": "fast, with rays",
    (
        "Betrifft die Terzen bis 200 Hz. Die Wellenrechnung dauert länger, stimmt aber auch "
        "bei Raummoden."
    ): (
        "Applies to the third-octave bands up to 200 Hz. The wave-based calculation takes "
        "longer but also handles room modes."
    ),
    "Darf sich ändern": "May change",
    "Messwerte je": "Measured values per",
    "Messquelle stand bei": "Source stood at",
    "Bass bis 200 Hz": "Bass up to 200 Hz",
    (
        "Bei Materialien, deren Werte sicher stimmen, den Haken entfernen. Die Messung legt "
        "nur die Summe fest: Je weniger angehakt sind, desto klarer das Ergebnis."
    ): (
        "Untick materials whose values are known to be right. The measurement only determines"
        " the total: the fewer are ticked, the clearer the result."
    ),
    (
        "Akufora ändert die Absorptionsgrade so lange, bis die gerechnete Nachhallzeit zur "
        "gemessenen passt. Gerechnet wird an den Hörplätzen des Projekts. Der jetzige Stand "
        "bleibt, das Ergebnis wird eine neue Variante."
    ): (
        "Akufora changes the absorption coefficients until the calculated reverberation time "
        "matches the measured one. It calculates at the listening positions of the project. "
        "The current state stays as it is; the result becomes a new variant."
    ),
    "Bitte eine Nachhallzeit zwischen 0,05 und 30 Sekunden eingeben.": (
        "Please enter a reverberation time between 0.05 and 30 seconds."
    ),
    "Links mindestens eine gemessene Nachhallzeit eintragen.": (
        "Enter at least one measured reverberation time on the left."
    ),
    "Mindestens ein Material anhaken, das sich ändern darf.": (
        "Tick at least one material that may change."
    ),
    "Aufnahmen öffnen": "Open recordings",
    "Aufnahmen (*.wav)": "Recordings (*.wav)",
    "Aufnahmen werden ausgewertet": "Evaluating recordings",
    (
        "In den Aufnahmen ist keine Nachhallzeit auswertbar. Der Knall muss sich deutlich vom"
        " Grundgeräusch abheben und die Aufnahme bis zum Ende des Nachhalls laufen."
    ): (
        "No reverberation time can be evaluated from the recordings. The bang must stand out "
        "clearly from the background noise, and the recording must run until the "
        "reverberation has died away."
    ),
    "{zahl} von {alle} Terzen ausgewertet.": "{zahl} of {alle} third-octave bands evaluated.",
    "Zu leise oder zu verrauscht: {fehlende}.": "Too quiet or too noisy: {fehlende}.",
    "Angepasste Materialien": "Fitted materials",
    "Bisher gerechnet": "Calculated before",
    "Angepasst gerechnet": "Calculated after fitting",
    "Als Variante übernehmen": "Keep as variant",
    "Verwerfen": "Discard",
    "Name der Variante": "Name of the variant",
    (
        "Nicht erreicht (mehr als 5 % Abweichung): {baender}. Mehr Materialien anhaken oder "
        "prüfen, ob im Modell große Flächen fehlen."
    ): (
        "Not reached (more than 5 % off): {baender}. Tick more materials or check whether "
        "large surfaces are missing from the model."
    ),
    "Alle gemessenen Bänder sind auf 5 % genau erreicht.": (
        "All measured bands are matched to within 5 %."
    ),
    (
        "Bis an die Grenze des Möglichen geändert: {namen}. Bitte Messwerte, Modell und "
        "Material prüfen."
    ): (
        "Changed to the limit of what is possible: {namen}. Please check the measured values,"
        " the model and the material."
    ),
    (
        "Auf mehr als das Doppelte oder weniger als die Hälfte geändert: {namen}. Stimmt das "
        "zugewiesene Material?"
    ): ("Changed to more than double or less than half: {namen}. Is the assigned material right?"),
    (
        "Dass die Nachhallzeit jetzt passt, ist Absicht und kein Beweis für die Simulation. "
        "Die Variante gilt für den Saal, wie er bei der Messung war."
    ): (
        "The reverberation time now matches by design; this does not prove the simulation "
        "right. The variant applies to the hall as it was during the measurement."
    ),
    "Absorptionsgrad": "Absorption coefficient",
    "Oktaven": "Octaves",
    "Terzen": "Third octaves",
    "Nachhallzeit": "Reverberation time",
    "Auf die Web-&Plattform hochladen …": "&Upload to the web platform …",
    "Auf die Web-Plattform hochladen": "Upload to the web platform",
    "Diese Adresse gibt es nicht, oder das Internet fehlt.": (
        "This address does not exist, or there is no internet connection."
    ),
    "Unter dieser Adresse antwortet kein Server.": "No server answers at this address.",
    (
        "Die Verbindung ist nicht sicher: Das Zertifikat des Servers stimmt nicht. Es "
        "wurde nichts gesendet."
    ): ("The connection is not secure: the server's certificate is not valid. Nothing was sent."),
    "Die Anmeldung ist abgelaufen. Bitte neu anmelden.": (
        "Your session has expired. Please sign in again."
    ),
    "Für dieses Projekt fehlt das Recht zum Bearbeiten.": (
        "You do not have permission to edit this project."
    ),
    "Dieses Projekt gibt es auf der Plattform nicht mehr, oder das Recht dazu fehlt.": (
        "This project no longer exists on the platform, or you do not have access to it."
    ),
    ("Die Datei ist für die Plattform zu groß. Ohne Ergebnisse ist sie meist viel kleiner."): (
        "The file is too large for the platform. Without results it is usually much smaller."
    ),
    "Die Plattform kann diese Projektdatei nicht lesen.": (
        "The platform cannot read this project file."
    ),
    "Zu viele Versuche. Bitte später noch einmal.": "Too many attempts. Please try again later.",
    "Gerade lädt jemand anderes hoch. Bitte gleich noch einmal.": (
        "Someone else is uploading right now. Please try again in a moment."
    ),
    "Auf dem Server ist nicht genug Platz.": "There is not enough space on the server.",
    "Das ist keine Internetadresse, Beispiel: akufora.beispiel.org": (
        "This is not a web address. Example: akufora.example.org"
    ),
    "Die Adresse muss mit https:// beginnen, sonst ist nichts geschützt.": (
        "The address must start with https://, otherwise nothing is protected."
    ),
    "Name oder Passwort stimmt nicht.": "User name or password is wrong.",
    "Die Übertragung wurde abgebrochen.": "The transfer was cancelled.",
    "Die Verbindung zum Server ist abgerissen oder zu langsam.": (
        "The connection to the server was lost or is too slow."
    ),
    (
        "Unter dieser Adresse antwortet keine Akufora-Plattform, oder sie ist gestört "
        "(Antwort {status})."
    ): (
        "There is no Akufora platform at this address, or it is not working properly "
        "(response {status})."
    ),
    "An der Web-Plattform anmelden": "Sign in to the web platform",
    "Adresse": "Address",
    "Anmeldename": "User name",
    "Passwort": "Password",
    "Anmelden": "Sign in",
    "Abmelden": "Sign out",
    (
        "Konten legt an, wer die Plattform betreut. Akufora merkt sich Adresse und Name, "
        "aber nicht das Passwort. Du bleibst angemeldet, bis du Akufora beendest."
    ): (
        "Accounts are created by whoever runs the platform. Akufora remembers the "
        "address and name, but not the password. You stay signed in until you close "
        "Akufora."
    ),
    "Angemeldet als {name} bei {adresse}": "Signed in as {name} at {adresse}",
    "Was ist neu? Zum Beispiel: Delays ergänzt": "What is new? For example: delays added",
    "Hochladen in": "Upload to",
    "&Von der Web-Plattform öffnen …": "Open &from the web platform …",
    "Von der Web-Plattform öffnen": "Open from the web platform",
    "Web-Plattform": "Web platform",
    "Danach weiter daran arbeiten": "Keep working on it afterwards",
    ". So lange nimmt die Plattform von anderen keine neue Fassung an.": (
        ". Until then the platform does not accept a new version from anyone else."
    ),
    "In Arbeit bei dir": "You are working on it",
    "In Arbeit bei {name} seit {zeit}": "{name} has been working on it since {zeit}",
    "{name} wartet auf dieses Projekt.": "{name} is waiting for this project.",
    "{name} wartet auf dieses Projekt: „{text}“": "{name} is waiting for this project: “{text}”",
    "Stand": "Status",
    "Frei": "Free",
    "Fassungen": "Versions",
    "Zum Bearbeiten öffnen": "Open for editing",
    "Nur ansehen": "View only",
    "Anfragen …": "Request …",
    "Noch keine Projekte. Lade eines hoch, oder lass dir eines freigeben.": (
        "No projects yet. Upload one, or ask someone to share one."
    ),
    "Ein Projekt wählen. Geöffnet wird immer die neueste Fassung.": (
        "Choose a project. The newest version is always opened."
    ),
    "Dieses Projekt darfst du ansehen, aber keine neue Fassung hochladen.": (
        "You may view this project but not upload a new version."
    ),
    "{stand}. Du kannst es ansehen oder anfragen, dann steht dort, dass du wartest.": (
        "{stand}. You can view it or request it; it then shows that you are waiting."
    ),
    "„Zum Bearbeiten“ reserviert das Projekt für dich, bis du es wieder hochlädst oder "
    "im Browser zurückgibst.": (
        "“For editing” reserves the project for you until you upload it again or give it back in "
        "the browser."
    ),
    "Projekt anfragen": "Request project",
    "Nachricht (nicht nötig):": "Message (optional):",
    "Das Projekt ist inzwischen frei.": "The project is free by now.",
    "Anfragen geht nicht: ": "Request is not possible: ",
    "Angefragt. Im Browser siehst du, sobald das Projekt wieder frei ist.": (
        "Requested. The browser shows you as soon as the project is free again."
    ),
    "Die Plattform ist nicht erreichbar: ": "The platform cannot be reached: ",
    "Dieses Projekt hat keine Fassung mehr.": "This project has no version any more.",
    "Öffnen geht nicht: ": "Opening is not possible: ",
    "Projekt auf diesem Rechner speichern": "Save project on this computer",
    "Das ist die geöffnete Projektdatei, sie würde dabei überschrieben. "
    "Bitte einen anderen Namen wählen.": (
        "This is the open project file; it would be overwritten. Please choose another name."
    ),
    "Das Projekt ist jetzt bei dir in Arbeit, bis du es wieder hochlädst": (
        "You are now working on the project until you upload it again"
    ),
    "Das Projekt ist inzwischen bei jemand anderem in Arbeit, oder es gibt eine neuere Fassung.": (
        "Someone else is working on the project by now, or there is a newer version."
    ),
    "In deinem Projekt fehlen Änderungen aus Fassung {nummer} von {name}. Öffne "
    "die neueste Fassung von der Plattform und übertrage deine Änderungen dorthin, "
    "oder lade deinen Stand als neues Projekt hoch.": (
        "Your project lacks changes from version {nummer} by {name}. Open the newest version from "
        "the platform and transfer your changes to it, or upload your state as a new project."
    ),
    "Die Datei ist unvollständig angekommen.": "The file arrived incomplete.",
    "Code aus der App": "Code from the app",
    "Der Code stimmt nicht oder wurde schon benutzt.": (
        "The code is wrong or has already been used."
    ),
    "Dein Konto hat einen zweiten Faktor. Bitte den Code aus der App eingeben, ohne "
    "Handy einen Notfallcode.": (
        "Your account has a second factor. Please enter the code from the app or, without your "
        "phone, a recovery code."
    ),
    "Bitte wählen": "Please choose",
    "Dein Konto darf keine Projekte anlegen. Wähle eines, das dir zum Bearbeiten "
    "freigegeben ist, oder frage, wer die Plattform betreut.": (
        "Your account may not create projects. Choose one shared with you for editing, or ask "
        "whoever runs the platform."
    ),
    "{projekt} (gehört {namen})": "{projekt} (owned by {namen})",
    "Kommentar": "Comment",
    "Hochladen": "Upload",
    "Zuerst siehst nur du das Projekt. Freigeben kannst du es danach im Browser.": (
        "At first only you can see the project. You can share it afterwards in the browser."
    ),
    (
        "Es entsteht eine neue Fassung, frühere bleiben erhalten. Sehen können sie alle, "
        "denen das Projekt freigegeben ist."
    ): (
        "This creates a new version; earlier ones are kept. Everyone the project is "
        "shared with can see it."
    ),
    "Wird übertragen": "Transferring",
    "{anzahl} Plätze": "{anzahl} positions",
    "{anzahl} Plätze, nach m² gewichtet": "{anzahl} positions, weighted by m²",
    "Frequenzgang je Fläche": "Frequency response per area",
    "Nachhallzeit je Fläche": "Reverberation time per area",
    "Verteilung": "Distribution",
    "Verteilung je Fläche": "Distribution per area",
    "Keine Publikumsfläche ausgewählt. Hake unter „Flächen“ mindestens eine an.": (
        "No audience area selected. Tick at least one under “Areas”."
    ),
    "Es gibt noch keine Publikumsfläche: „Einfügen → Publikumsfläche als Rechteck“.": (
        "There is no audience area yet: “Insert → Audience area as rectangle”."
    ),
    (
        "Welche Publikumsflächen das Bild gemeinsam zeigt. Die Wahl gilt in der "
        "Detailauswertung und unter „Diagramme und Bilder“."
    ): (
        "Which audience areas the picture shows together. The choice applies to the detailed "
        "analysis and to “Diagrams and images”."
    ),
    "Alle zeigen": "Show all",
    "{name} (noch nicht gerechnet)": "{name} (not calculated yet)",
    "Alle Flächen": "All areas",
    "Nur diese Fläche": "Only this area",
    "Alle abwählen": "Deselect all",
    "Die ersten {anzahl} zeigen": "Show the first {anzahl}",
    "Mehrere Hörplätze": "Several listening positions",
    "Hörplätze ({an} von {alle})": "Positions ({an} of {alle})",
    "Welche Hörplätze das Diagramm zeigt, höchstens {anzahl}: Mehr Kurven wären nicht zu "
    "unterscheiden. Die Wahl gilt in der Detailauswertung und unter „Diagramme und Bilder“.": (
        "Which listening positions the diagram shows, at most {anzahl}: more curves could not be "
        "told apart. The choice applies in the detailed analysis and under “Diagrams and images”."
    ),
    "Kein Hörplatz ausgewählt. Hake unter „Hörplätze“ mindestens einen an.": (
        "No listening position selected. Tick at least one under “Positions”."
    ),
    "Zeigt die Karten weiterer Publikumsflächen im selben Bild, mit gemeinsamer Farbskala. "
    "Zur Wahl stehen Flächen, die mit demselben Verfahren gerechnet sind.": (
        "Shows the maps of further audience areas in the same picture, with a common colour scale. "
        "You can choose areas calculated with the same method."
    ),
    "Flächen ({an} von {alle})": "Areas ({an} of {alle})",
    "Mit gedrückter Umschalttaste holt das Mausrad in kleinen Schritten heran.": (
        "With the Shift key held, the mouse wheel zooms in small steps."
    ),
    "{fertig} von {gesamt} übertragen": "{fertig} of {gesamt} transferred",
    "Alles übertragen, der Server prüft die Datei": (
        "Transfer complete, the server is checking the file"
    ),
    "Das Projekt ist hochgeladen.": "The project has been uploaded.",
    "Im Browser kannst du es ansehen und freigeben. Dort meldest du dich eigens an.": (
        "You can view and share it in the browser. You sign in there separately."
    ),
    "Im Browser öffnen": "Open in browser",
    "Hochladen geht nicht: ": "Upload is not possible: ",
    "Ordner bearbeiten …": ("Edit folder …"),
    "Ordner bearbeiten": ("Edit folder"),
    "Neuer Ordner": ("New folder"),
    "Ordner": ("Folder"),
    "&Nur diesen Ordner einschalten (Solo)": ("Switch on this folder &only (solo)"),
    "Nur diesen Lautsprecher einschalten (Solo)": ("Switch on this loudspeaker only (solo)"),
    "Alle Lautsprecher einschalten": ("Switch on all loudspeakers"),
    "Nur diesen": ("Only this"),
    "Nur diese": ("Only these"),
    "Einschalten": ("Switch on"),
    "Nur die Lautsprecher in diesem Ordner einschalten": (
        "Switch on only the loudspeakers in this folder"
    ),
    "Mit Ergebnissen kopieren": ("Copy with results"),
    "&Mit Ergebnissen kopieren …": ("Copy &with results …"),
    "{name}, Kopie": ("{name}, copy"),
    (
        "Welche Varianten nebeneinander stehen. Zur Wahl stehen alle mit demselben, "
        "aktuellen Ergebnis."
    ): (
        "Which variants stand side by side. You can choose from all with the same, "
        "up-to-date result."
    ),
    "In Ordner": ("In folder"),
    "Aus dem Ordner nehmen": ("Take out of the folder"),
    "Neuer &Ordner für Lautsprecher …": ("New f&older for loudspeakers …"),
    "Ordner auflösen, Lautsprecher behalten": ("Dissolve folder, keep loudspeakers"),
    "Ein Vergleich braucht zwei Varianten. Hake unter „Varianten“ mehr an.": (
        "A comparison needs two variants. Tick more under “Variants”."
    ),
    (
        "Welche Variante gerechnet wird; eine andere wird damit auch angezeigt.\nAlle "
        "Varianten: nacheinander, was schon gerechnet und aktuell ist, bleibt"
    ): (
        "Which variant is calculated; choosing another one also displays it.\nAll "
        "variants: one after another, what is already calculated and up to date stays"
    ),
    "Varianten anlegen, kopieren, umbenennen, löschen und vergleichen": (
        "Create, copy, rename, delete and compare variants"
    ),
    "Alle Varianten": ("All variants"),
    "Varianten": ("Variants"),
    "Varianten ({an} von {alle})": ("Variants ({an} of {alle})"),
    "{name} (dieses Ergebnis fehlt oder ist veraltet)": (
        "{name} (this result is missing or out of date)"
    ),
    "rechts": ("right"),
    "unten": ("down"),
    (
        "Ordner dienen der Übersicht im Projektbaum und schalten ihre Lautsprecher "
        "gemeinsam ein und aus. An der Rechnung ändern sie nichts."
    ): (
        "Folders keep the project tree tidy and switch their loudspeakers on and off "
        "together. They do not change the calculation."
    ),
}
