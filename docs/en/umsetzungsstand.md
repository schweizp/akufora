# Akufora: Implementation status

[Deutsche Fassung](../umsetzungsstand.md)

As of 1 January 2027 · **For testing: version 0.2.1** · Claude Doc (German): https://claude.ai/artifact/5eckEu4DQo5u3vSHRTtQgg

Setting up a hall, placing loudspeakers, calculating, comparing and producing a report: this works and can be tested. Of the 29
requirements in the [specification](../pflichtenheft.md) (German), 21 are done in version 0.1.0, 3 partly done and 5 open; in version
0.1.1 it is 24, 2 and 3, in version 0.1.2 26, 2 and 1, in versions 0.2.0 and 0.2.1 27, 1 and 1. The main gap is the web platform. The intended accuracy has
not been reached everywhere yet.

## Which version applies to me?

Your version is shown under *Help → About Akufora* and in the name of the package. In the tables, the column with that number applies. For
0.1.2, 0.2.0 and 0.2.1, use the column 0.1.1 plus everything in the last column that starts with “From 0.1.2”, from 0.2.0 on also
“From 0.2.0”, for 0.2.1 also “From 0.2.1”.

| Version | Date | Package | New |
| --- | --- | --- | --- |
| **0.2.1** | 1 Jan 2027 | [Test packages](https://github.com/schweizp/akufora/releases/tag/v0.2.1) | Mouse wheel in the 3D view, variants in the toolbar, folders for loudspeakers, evaluating audience areas together, values under the mouse, zooming diagrams, directivity plot, wave propagation as an animation, IACC, uncertainty of T30, smaller project files, progress in percent, faster impulse responses, installation window on the Mac, errors with the report of large projects and in the 3D view fixed |
| 0.2.0 | 31 Dec 2026 | [Test packages](https://github.com/schweizp/akufora/releases/tag/v0.2.0) | Crash on the Mac fixed, detailed analysis below the 3D view, reflection paths in the hall for all listening positions, levels relative to the direct sound, directivity balloon you can rotate, maps at ear height, transparent roof, loudspeakers at their real size or as a 3D model, occupancy of audience areas, fitting materials to a measured reverberation time, copy without calculation results, documents in English, safe opening of project files from others |
| 0.1.2 | 30 Dec 2026 | [Test packages](https://github.com/schweizp/akufora/releases/tag/v0.1.2) | Building halls without a 3D model, with a free floor plan or from a DXF drawing, audience areas as rectangles, user interface in English, settings, toolbar, suggestions for delays and aiming, listening at a position, reverberation on the graphics card, faster impulse response, maps switch at once |
| 0.1.1 | 28 Dec 2026 | [Test packages](https://github.com/schweizp/akufora/releases/tag/v0.1.1) | Copy to pass on with a warning about manufacturer data, solo, temperature and humidity, Eyring reverberation time, ranges of several third-octave bands, arrival time map, reflection paths in the hall, regrouping surfaces, bulk import from ZIP or folder with database, explanations of quantities and methods, faster map switching, recalculating results by right-click, inserting by right-click in the project tree, display during an import, grid selection when calculating, calculating all places and methods at once, section planes in the 3D view, copy and paste, editing by right-click in the project tree |
| 0.1.0 | 28 Dec 2026 | [Test packages](https://github.com/schweizp/akufora/releases/tag/v0.1.0) | first version for the field test |

- **done:** usable in the program. Your [field test](praxistest.md) shows whether it is fit for everyday use.
- **partly:** a part is missing or works only with Python scripts, not in the window.
- **open:** not started or not usable yet.

## Functions

Must = required for version 1, Should = wanted for version 1, Could = later.

| No. | Function | Priority | 0.1.0 | 0.1.1 | Where in the program, what is missing |
| --- | --- | --- | --- | --- | --- |
| F01 | Import room model | Must | done | done | *File → Import room model*: OBJ, glTF, DXF, IFC, SKP. Rhino and laser scans (Could) are missing |
| F02 | Check geometry | Must | done | done | The left side shows whether the hull is closed. Close gaps in the 3D program, Akufora does not repair them |
| F03 | Group surfaces into material layers | Must | partly | done | From 0.1.1 *Edit → Regroup surfaces*. In 0.1.0 the layers of the 3D model apply |
| F04 | Material database in third-octave bands | Must | done | done | Click a layer, *Assign material*. Your own materials as CSV or JSON |
| F05 | Loudspeaker database, SOFA and CSV | Must | done | done | *Properties → Choose from database* or *File …*. CLF is now only optional: it will come if the format description becomes available |
| F06 | Place loudspeakers, level, delay, polarity, EQ | Must | done | done | *Insert → Loudspeaker*, then drag or use *Properties* |
| F07 | Audience areas and listening positions | Must | done | done | *Insert*. From 0.1.2 audience areas can also be drawn as rectangles and changed with the mouse. From 0.2.0 optionally at ear height in the 3D view and with occupancy (occupied or empty rows of chairs, other material) |
| F08 | Direct sound map | Must | done | done | *Method: Direct sound*, follows while dragging |
| F09 | Impulse responses and energy-time curves | Must | done | done | *Method: Broadband impulse response* |
| F10 | T20, T30, EDT, C50, C80, D50, STI | Must | done | done | *Method: Reverberation and parameters* |
| F11 | Sabine and Eyring reverberation time | Must | done | done | On the left below the room. 0.1.0 shows only the Sabine value |
| F12 | Save and load project file | Must | done | done | *File*. From 0.2.0 the copy to pass on can leave out calculation results and keeps a list of the calculations to run again. From 0.2.1 about half the size with results, copy also without the raw data of the areas, size and computing time shown, progress when opening and saving |
| F13 | Line arrays and groups | Should | done | done | *Insert → Line array* or *Sub array* |
| F14 | Bass range up to 250 Hz as wave calculation | Must | done | done | *Method: Bass range up to 250 Hz*. For accuracy see below |
| F15 | Report as PDF | Should | done | done | *Output → Create report*, German or English |
| F16 | Compare variants | Should | done | done | Menu *Variants*. From 0.2.1 also in the toolbar, copying with results and choosing which maps stand side by side |
| F17 | Systems from EASE Focus (XLD) | Could | done | done | *File → Import system from EASE Focus*. Import the measured data of the loudspeakers separately |
| F18 | Listening at a position (binaural) | Could | open | open | Impulse responses are available as mono WAV. From 0.1.2 done: *Output → Listen at a position* with headphones |
| F19 | Optimise aiming and delays automatically | Could | open | open | From 0.1.2 done: *Edit → Suggest delays* and *Suggest aiming*. Line arrays get delays only |
| F20 | Web platform for exchanging and viewing | Should | open | open | Programmed but not in operation yet; until then, pass projects on as files. The menu items under *File* are already there from 0.2.0. From 0.2.1 the report as a PDF accompanies the 3D view if you wish |
| F21 | Automatic backup | Must | done | done | every 2 minutes and after each calculation |
| F22 | Undo and redo | Must | done | done | *Edit*, up to 100 steps |
| F23 | Check before calculating | Must | done | done | Note above *Calculate*, objects outside the room are red. Note on uneven reverberation from 0.2.1, also *Output → Influence of estimated material values on T30* |
| F24 | Progress and cancelling | Must | done | done | top right. From 0.2.1 also in percent for direct sound and reflections |
| F25 | Start page and help | Should | done | done | Start page for an empty project, from 0.2.1 with its own column for recently opened projects, menu *Help* |
| F26 | Keyboard, screen reader, dark colour scheme, large text | Should | partly | partly | Built in, but not yet tested with a real screen reader. Ticks in checkboxes may be hard to see in the dark scheme |
| F27 | Import and manage loudspeakers and materials in bulk | Should | open | done | From 0.1.1 menu *Database*. In 0.1.0 import each file individually. From 0.2.0 also enclosure data, assigned to the loudspeakers |
| F28 | Quantities and methods explained in the program | Should | open | done | From 0.1.1 under *Method* and *Quantity*, all together under *Help → Quantities and methods explained*. Pictures of the methods from 0.2.1 |
| F29 | Fit materials to measured reverberation times | Should | partly | partly | Up to 0.1.2 only with Python. Done from 0.2.0: *Variants → Fit to measured reverberation time*, with typed values or from recordings. Not yet tried in one of our halls because measured values are missing |

## Results and presentation

Details of the maps have no priority of their own in the specification. The priority of the maps applies here: Must.

| Requirement | Priority | 0.1.0 | 0.1.1 | Note |
| --- | --- | --- | --- | --- |
| Maps for level, STI, C50, C80, D50, T20, T30, EDT | Must | done | done | Choose the quantity under *Map* |
| Arrival time map, for aligning delays | Must | partly | done | *Output → Diagrams and images*. In 0.1.0 only in Python |
| Single third-octave band or all together | Must | partly | done | Under *Map*. Ranges with *to band* from 0.1.1, which also lets you set octaves. Level with or without A-weighting from 0.2.1 |
| Map grid: 2 to 0.1 m | Must | partly | done | From 0.1.1 *Grid* under *Calculate*. In 0.1.0 click the area on the left, then *Properties → Grid*. From 0.2.1 results stay valid when the grid changes |
| Colour scales, contour lines, target range, tolerance band | Must | done | done | *Colours, lines and target* below the map. From 0.2.1 the tolerance band can also follow the mean or median of the map |
| Show the contribution of single loudspeakers (mute, solo) | Must | partly | done | Mute with the tick on the left, from 0.2.1 also for folders that hold loudspeakers in the project tree. Solo under *Edit* from 0.1.1 |
| 3D view with map, coverage cones, measuring distances, view from the listening position | Must | done | done | Menu *View* and *Properties*. The mouse wheel only zooms from 0.2.1, with Shift in small steps; before that, drag with the right button. From 0.2.0 also the room dimensions: click *Room* on the left, and the roof transparent from a given height: *Roof* in the toolbar. From 0.2.0 loudspeakers at their real size or as a 3D model: *Properties → Enclosure and 3D model*. From 0.2.1 numbers instead of names in the picture, the full name appears under the mouse |
| Section planes, horizontal and vertical | Must | partly | done | *Insert → Section plane*. From 0.1.1 visible and movable in the 3D view, in 0.1.0 only by numbers under *Properties*. From 0.1.2 with an adjustable distance to walls and fixtures so that reverberation and parameters also work |
| Diagrams per listening position | Must | done | done | *Output → Diagrams and images*. From 0.2.0 also as *Detailed analysis* below the 3D view. Resolution up to 600 dpi and up to 16 selectable positions per diagram from 0.2.1, also zooming, moving, setting the axes and reading values under the mouse |
| Analysing audience areas together | Should | open | open | Done from 0.2.1: click the heading *Audience areas* on the left, also *Output → Diagrams and images* and the report. Plus a joint map of several areas: *Only this area* button above the map |
| Reflection paths | Should | partly | done | *Output → Diagrams and images*: reflectogram, from 0.1.1 also paths in the hall. From 0.2.0 directly in the 3D view, also for all listening positions, and levels relative to the direct sound. Filters by order, time and level from 0.2.1 |
| Polar diagram and directivity balloon | Should | done | done | *Output → Diagrams and images*. From 0.2.0 also by clicking the loudspeaker, with a balloon you can rotate. From 0.2.1 also the directivity plot, horizontal, vertical or both |
| Strength G, centre time Ts, echo criterion | Should | done | done | as a map quantity. G only if exactly one loudspeaker is active when calculating; from 0.1.2 this is shown at once, not only after a long calculation |
| Lateral energy fraction LF and IACC | Could | partly | partly | LF as a map. IACC from 0.2.1 at the listening positions of an impulse response, with a spherical head |
| Animation of wave propagation | Could | open | open | Done from 0.2.1: *Output → Wave propagation as an animation*, saved as an animated GIF |
| Export as PDF, PNG, SVG, CSV, WAV, SOFA, glTF | not stated | done | done | Menu *Output* |

## Operation

The requirements for getting started, input, messages and backup are implemented, including comma and point, asking for missing units in DXF
and understandable error messages. Open or uncertain:

| Requirement | Priority | 0.1.0 | 0.1.1 | Note |
| --- | --- | --- | --- | --- |
| User interface in German and English | not stated | partly | partly | Up to 0.1.1 user interface only in German, report also in English. From 0.1.2 the user interface is also in English, selectable under *File → Settings*; from 0.2.0 the manuals too |
| Warning before passing on manufacturer data in the project | not stated | partly | done | From 0.1.1 *File → Copy to pass on*. **In 0.1.0 take care yourself:** project files contain the data of the loudspeakers used |
| Immediately visible that work is in progress | Must | partly | done | 0.1.0 shows it only when calculating. Wait briefly there when switching maps and importing. From 0.1.2 all quantities come with the calculation, after which the map switches at once. Start screen from 0.2.1 |
| Recalculate out-of-date results directly | Should | open | done | From 0.1.1 right-click the result or F5. In 0.1.0 calculate again with the same settings |
| Calculate all places and all methods at once | Should | partly | done | From 0.1.1 *All places* and *All methods* under *Calculate*. In 0.1.0 only all audience areas and variants |
| Insert by right-click in the project tree | Should | open | done | In 0.1.0 through the menu *Insert* |
| Cut, copy, insert, duplicate, rename and delete in the menu and by right-click | Should | partly | done | In 0.1.0 the *Edit* menu has only duplicate (loudspeakers and listening positions) and delete; rename under *Properties* |
| Temperature and humidity | Must | partly | done | From 0.1.1 *Edit → Temperature and humidity*. 0.1.0 always uses 20 °C and 50 % |
| Simple modeller for halls without a 3D model | not stated | partly | partly | In the window only a rectangular hall. From 0.1.2 build mode *Build hall* with roofs, stage, balconies, raked floors and columns, edited with the mouse on a grid, and with a free floor plan made of individual corners; origin on the centre line and movable. Click the wall or place on the floor for a part in the image, the wall is highlighted. From 0.1.2 also *File → Floor plan from DXF*, including tracing. Room parts with different heights only in Python |

## Accuracy and technology

| Requirement | Target | 0.1.0 | 0.1.1 | So far |
| --- | --- | --- | --- | --- |
| Reverberation time from 500 Hz | at most 5 % deviation | partly | partly | About 15 % without fitting the materials (three measured rooms). 4.3 % in St. Nicholas' Chapel (Nikolauskapelle), Aachen (125 Hz to 4 kHz), where the materials had been fitted |
| C80 | at most 1 dB | partly | partly | 1.1 to 2.2 dB without fitting |
| STI | at most 0.03 | partly | partly | On average 0.01 to 0.03 in four measured rooms, up to 0.08 at single positions. Tested without background noise and with one source, not yet with a sound system |
| Bass up to 250 Hz | as above | partly | partly | On average 20 % too long in a measured seminar room, although the materials had been fitted |
| Map follows while dragging | under 1 s | done | done | 17 ms in the example hall, about 0.1 s as a preview with two large arrays |
| Whole hall with 2,000 surfaces | under 10 min | done | done | about 37 s with one loudspeaker and 100 listening positions |
| Windows, macOS, Linux | all three | done | done | Packages for all three, not signed yet: a warning appears at the first start |
| Graphics card for calculating | optional | open | open | From 0.1.2 partly: reverberation (ray tracing) from 300 positions on, tested on an NVIDIA card on Windows. AMD and Apple cards still need testing (*File → Settings → Test graphics card*), the bass range is calculated on the processor, from 0.2.1 at the same time as the card for impulse responses |

Details on accuracy are under [Validation](../validierung.md) (German).
