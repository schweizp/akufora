# Akufora: Changes

[Deutsche Fassung](https://github.com/schweizp/akufora/blob/main/CHANGELOG.md)

What changes for users in each version, newest first. The version you are running is shown under *Help → About Akufora*.
What already works overall and what is missing is listed in the
[implementation status](https://github.com/schweizp/akufora/blob/main/docs/en/umsetzungsstand.md).

## 0.2.1, 1 January 2027

Project files from 0.1.0 to 0.2.0 can still be opened. The other way round, 0.2.0 cannot open projects in which the tolerance band
follows the mean or median, and it does not know folders for loudspeakers or results without raw data. If several of you work on one
project, it is best to switch together.

### New

- **Level with or without A-weighting:** Under *Map* and for the images you can choose the *Weighting*, for example unweighted to
  judge the bass. Until now it was fixed.
- **Filtering reflection paths:** The *Filters* button with the reflectogram shows only 1st-order reflections, only early ones or only
  loud ones, in the diagram and in the hall.
- **Methods in pictures:** *Help → Quantities and methods explained* shows how Akufora follows the sound in the hall, and which
  frequencies and which part of the sound each method contains.
- **Note on uneven reverberation:** If, for example, only the floor and ceiling absorb, the reverberation time T30 is uncertain. Akufora
  now says so and why, before the calculation, with the result and in the report.
- **Variants in the toolbar:** If a project has variants, the selection is now at the top next to *Calculate acoustics* instead of small above
  the project tree. You can always see which version is shown and changed. In return, *Undo* and *Redo* only show their icon.
- **Editing variants faster:** The new *Variants* button in the toolbar creates, copies, renames and deletes. With *Copy with results* the copy
  keeps its calculations; until now every variant started empty.
- **Folders for loudspeakers:** In the project tree, loudspeakers can be put into folders, such as *Delays* or *Balcony*. The tick on the
  folder switches everything in it on and off, and *Switch on this folder only (solo)* works too. Folders do not change the calculation.
- **Values under the mouse:** In the diagrams and maps of the detailed analysis and under *Output → Diagrams and images*, the values appear
  next to the mouse pointer, for example the frequency and the level of all curves. The directivity balloon shows direction and level as well.
- **Maps side by side with a choice:** The *Variants* button next to the image sets which variants are shown. Until now it was always all of
  them with the same, up-to-date result.
- **Start screen:** When starting, a picture with name and version appears at once until the window is ready.
- **Mouse settings:** Under *File → Settings* you can choose whether the middle button moves or rotates in the 3D view, and in which
  direction the mouse wheel zooms in.
- **Size and computing time:** Clicking a result shows under *Properties* how long the calculation took and how much space it needs, together with
  grid and accuracy. The heading *Results* shows the totals, the size of the project file and the largest results.
- **Much smaller copies with maps:** When passing on and uploading, the raw data of the areas can be left out. Maps, parameters, comparison and
  report remain, and gigabytes usually become some tens of MB. This is now preselected when uploading; before it was the copy without results.
- **Comparing audience areas:** A click on the heading *Audience areas* in the project shows frequency response, reverberation time and
  distribution of all areas in one image, together with the values for all of them. Individual areas can be deselected. The same images
  are available under *Output*, and the report contains the comparison automatically.
- **One map for several audience areas:** The top view in the detailed analysis can show several areas together, with one colour scale. The button
  above the map chooses them; it starts with *Only this area*. This also works under *Output → Diagrams and images*, and the report contains the joint map automatically.
- **Finer zoom:** With the Shift key held, the mouse wheel zooms in small steps, in the 3D view, in the plan and for the directivity balloon.
- **Directivity plot for loudspeakers:** The detailed analysis shows in one coloured image how widely a loudspeaker radiates per third-octave
  band, horizontally and vertically, with a line at −6 dB. You can choose *Horizontal*, *Vertical* or both, also for the polar diagram and
  under *Output → Diagrams and images*. This also works for line arrays and sub arrays.
- **Report on the web platform:** When uploading and for the copy to pass on, Akufora can add the report of each variant as a PDF; this is
  preselected when uploading. In the browser it can be downloaded next to the 3D view, by everyone with the *read* permission.
  For large projects the preparation takes longer; the tick *Add the report as a PDF* switches it off.
- **Wave propagation as an animation:** *Output → Wave propagation as an animation* shows in slow motion how a low-frequency pulse from all
  loudspeakers that are switched on travels through the hall, hits walls and overlaps. You can choose the plane and save the film as an
  animated GIF, for example for a presentation.
- **How spacious does it sound?** For impulse responses, the table, report and CSV state the value IACC for each listening position. It tells how
  alike the sound is at both ears: the smaller, the more spacious. Calculate existing results again to get it.
- **How certain is T30?** *Output → Influence of estimated material values on T30* calculates with deviating absorption and scattering
  coefficients and states for each listening position between which values T30 then lies. The range also appears with the result and in the
  report. Next to it you see how much T30 varies even without these deviations because the rays start at random. It does not cover other errors in the model, such as missing surfaces.
- **Zooming diagrams and maps:** In the detailed analysis and under *Output → Diagrams and images* the mouse wheel zooms, dragging moves
  and a double click shows everything again. Over the labels of an axis the mouse wheel changes only that axis. *Axes …* sets start and
  end as numbers. Saving and copying use the section shown.
- **Tolerance band around mean or median:** Under *Colours, lines and target* the target can now follow the mean or the median of each
  map, also after a new calculation. A new band starts with the mean and ±3 dB. Projects with this choice need 0.2.1 or later.
- **Sharper images:** PNG images and the clipboard are also available at 300 and 600 dpi, for printing.

### Improved

- **Results stay valid when the grid changes:** If you only change the grid of an area or section plane, the existing map is kept in its own grid and
  no longer counts as out of date. The new grid applies from the next calculation. The direct sound still recalculates by itself.
- **Progress when opening and saving:** For large projects, the size and the progress are now shown, not just a moving bar.
- **Progress in percent while calculating:** Direct sound and reflections now show what share of the positions is finished. Until now a bar
  only moved back and forth there, for minutes with a fine grid. When fitting materials, for the influence of estimated material values and
  for the report, the bar now runs through once instead of starting again and again or showing nothing.
- **A fine grid needs much less memory:** In a test, direct sound with reflections at 12,000 positions needed 0.2 instead of 2.1 GB.
  The results and the computing time do not change.
- **Size explained when opening and saving:** Next to the number it now says what it means: the size of the project file or of the
  calculation results in the file.
- **Up to 16 curves per diagram:** Until now it was eight. From the ninth on, the lines are dashed. If a project has more listening positions, the
  button above the diagram chooses which ones it shows, also under *Output → Diagrams and images*. In the report they are spread over several diagrams.
- **Materials fitted to a measurement sooner:** With several loudspeakers it takes about a third less time, because two at a time are
  calculated together. The results are the same.
- **Impulse responses finish sooner:** When the graphics card calculates the reverberation, the bass range now runs at the same time on the processor
  instead of afterwards. In the town hall with 2,576 positions this saves about 9 seconds.
- **Bass range faster:** While calculating, Akufora finds out by itself how many processor cores are fastest, because more are often
  slower. On the test computer this saves 10 to 18 % of the time; the results do not change.
- **Time of the calculation:** For new results, *Properties* shows to the second when they were finished.
- **Numbers instead of names in the maps:** Loudspeakers appear as numbers and listening positions as letters, with the names in a legend
  below. The map stays clear and nothing overlaps any more. The same numbers are in the project tree and in the lists of the report.
  In the rotatable 3D view, numbers close together are combined, such as "3–8"; the full name appears on clicking or under the mouse.
- **Listening position marked everywhere:** Clicking a row of the *Listening positions* table selects the position in the 3D view and
  in the project. If you click it there, its row is marked.
- **Moving without a middle button:** In the 3D view, dragging with the right mouse button, which used to zoom, now also moves the view, as
  does the left button while holding Shift.
- **Project files about half the size:** For large halls with reverberation or impulse responses, the file is roughly halved when saving,
  passing on and uploading. Maps and parameters stay the same. Existing projects shrink as soon as you save them once.
- **Hatching easier to see:** Positions outside the target range and with an audible echo are hatched more densely, with black lines that have
  a light edge. They stand out from any colour, in the 3D view and in the map from above.
- **Colours, lines and target:** The arrows on the dB fields now move in steps of 0.5 dB instead of up to 3 dB.
- **Start page:** *Recently opened* now has its own column on the left, with up to five projects instead of three, each with name and
  folder.
- **Choosing the variant to calculate:** *Calculate* now shows which variant is calculated. *All variants* is in the same list instead of a
  separate tick below.
- **Switching loudspeakers on and off faster:** *Only this* and *All* are now also under *Properties*, and the tick on the heading
  *Loudspeakers* switches all of them at once.
- **Manufacturer of the loudspeaker:** It is now shown under *Properties* next to the type.
- **Installing on the Mac:** When you open the package, a picture with an arrow shows where Akufora belongs and what to do when it is first opened.
- **Order of the methods:** *Reverberation and parameters* is now in third place, when calculating and in the help.
- **Calmer numbers in the 3D view:** While turning the view, numbers close together flickered because they kept regrouping. Now they stay
  together while you drag and only rearrange when there is enough space or you release the mouse.
- **Smaller cubes in the 3D view:** Listening positions and all points you can grab, such as on audience areas, parts of the hall and
  the target of a loudspeaker, now have the same size: 15 cm, and only as much more as it takes to stay visible
  from a distance. They are as easy to click as before.

### Fixed

- **Uploading large projects:** If the server took longer than 30 seconds to answer after the transfer, Akufora reported a lost
  connection although everything may have arrived. It now waits for up to ten minutes; you can cancel at any time.
- **Switching variants:** A new variant now really has no results until you calculate it. Previously the direct sound of the other version
  appeared there by itself. When you switch back, your own map no longer disappears if the other version has not been calculated yet;
  *No difference* is then shown below it.
- **Mean over several areas:** If the areas had different grids, the more finely calculated one counted too much. Now square
  metres count. The values per area were correct.
- **Report for large projects:** With results of several GB it could stop with an error report right at the start. It now also starts
  much faster and needs less memory.
- **Very large results:** A single calculation with a result of more than 4 GB was lost at the end on Windows.
- **Wrong level for single positions:** Below the frequency response of a single position, results with reverberation showed the overall level
  of the first position, and so did tables created in Python for single positions only. The curves themselves and the maps were correct.
- **Language on the Mac:** Akufora could start in English although the system is set to German. Now the language from the system settings
  applies, including a separate choice for Akufora there.
- **Zooming ended in the middle of the room:** After moving the 3D view it sometimes would not go any closer, as if there were an invisible wall.
  Now it always goes right up to what is under the mouse pointer.
- **3D view stopped responding:** If the whole hall was behind the camera, for example after zooming in strongly with the trackpad, every
  mouse movement brought up another error message and Akufora could no longer be used. Zooming in now no longer goes past the hall, and
  the same unexpected error is reported at most once per minute.
- **Resizing panels on the Mac:** The borders between *Project*, *Properties* and the 3D view were hard to grab, and the hall rotated
  instead. They are now wider.
- **Recently opened:** Files that no longer exist are not listed any more. Those on a USB stick or network drive appear again as soon as
  it can be reached.
- **Mouse wheel in the 3D view:** It did not zoom the hall. Now it does, towards the position of the mouse pointer.
- **Project tree:** It no longer jumps when a value changes under *Properties* or a loudspeaker is switched on or off.
- **Uploading to the web platform:** in 0.2.0, *File → Upload to the web platform* always stopped with an error report.
  Transfers over a real internet connection now work too, both when uploading and when opening from the platform.

## 0.2.0, 31 December 2026

**On the Mac, please update:** version 0.1.2 can crash there.

Project files from 0.1.0 to 0.1.2 can still be opened. The other way round, 0.1.2 cannot open projects in which an occupancy is
chosen. The web platform is not
in operation yet; the menu items for it are already built in.

### New

- **Detailed analysis below the 3D view:** Click a listening position, loudspeaker, audience area or section plane and its
  diagrams appear at once: frequency response, reverberation time, energy-time curve, impulse response, reflectogram, map,
  arrival time and directivity. They follow your changes, even while you drag with the mouse. If something is not available
  right now, the reason and what helps are shown there. Show or hide it with *View → Detailed analysis*.
- **Reflection paths in the hall:** With the reflectogram in the detailed analysis, *Paths in the hall* shows the sound paths
  to the listening position directly in the 3D view. Clicking a point in the diagram highlights its path, so you see at once
  which wall or ceiling causes a strong reflection. The heading *Listening positions* in the project tree shows the strongest
  paths of all listening positions together; clicking a loudspeaker shows only its own.
- **Relative levels in the reflectogram:** With *Relative levels* the direct sound counts as 0 dB, and each reflection shows directly
  how much quieter or louder it is. Available in the detailed analysis and under *Diagrams and images*.
- **Audience areas at ear height:** *Ear height* in the toolbar or in the *View* menu raises outline and map in the 3D view from
  the floor to ear height. The opacity of the map can be set next to it. Thin lines show which floor the area belongs to.
  Unless you change it, everything stays as before.
- **Roof transparent:** *Roof* in the toolbar or in the *View* menu makes everything above an adjustable height transparent,
  including beams and the upper part of the walls. Complex roof structures no longer hide the hall, and clicks go through them.
  Height and opacity are next to it in the same frame and under *Settings*. Calculations use the whole room.
- **Plumb line below listening positions:** A thin line leads from each listening position to the floor, so its height can be
  seen in the 3D view.
- **Room dimensions at a glance:** Under *Calculate acoustics*, clicking *Room* in the project tree shows length, width, height,
  volume, surface area and parts under *Properties*. A button there takes you to *Build hall* to change them.
- **Directivity balloon you can rotate:** Click a loudspeaker, line array or sub array and choose *Directivity balloon* in the
  detailed analysis. Rotate and zoom with the mouse and set the third-octave band next to it.
- **Copy without calculation results:** *File → Copy to pass on* can leave out the results. Several GB usually shrink to a few
  MB. The file keeps a list of the calculations: after opening it, *Start outstanding calculations* runs them one after the
  other with the same settings, including those of the variants. Version 0.1.2 opens the file too but ignores the list.
- **3D view for the browser:** *File → Copy to pass on* can add the hall, loudspeakers and maps to the copy as finished 3D
  models. This is meant for the web platform, which is still in progress. Older versions open such copies too.
- **Upload to the web platform:** *File → Upload to the web platform* stores the project there directly, as a new project or as a new
  version of an existing one. The password is not saved. The platform itself is still being built.
- **Open from the web platform:** *File → Open from the web platform* fetches the newest version, for editing or just for viewing.
  Only one person at a time has a project for editing; anyone else who needs it can request it. When uploading, Akufora also notices
  if your file lacks changes made by someone else.
- **Loudspeakers at their real size:** With the outer dimensions from the data sheet, loudspeakers and line arrays appear to
  scale in the 3D view, the report and the glTF export. Click a loudspeaker, then *Enclosure and 3D model* under *Properties*.
  Without dimensions a horn symbol is shown. The enclosure does not affect the results.
- **3D models for loudspeakers:** You can also load a model there as GLB, glTF, OBJ, DXF or SKP, with a preview. It applies to
  all loudspeakers of this type and in new projects too.
- **Enclosures for many loudspeakers at once:** *Database → … from folder* also takes enclosure data (JSON) and assigns it to
  the loudspeakers in the database. Anything that cannot be assigned clearly is listed at the end.
- **Occupancy of audience areas:** Chairs and audience absorb much more sound than a bare floor. *Properties → Occupancy* now
  shows what Akufora uses inside the area: occupied or empty rows of chairs, another material from the database, or the same as
  the floor. New areas on a hard floor ask for it at once. Empty and occupied can thus be compared as variants. **Please check
  existing projects:** Until now the floor below always applied. If it is bare and has no layer of its own for seating, the
  reverberation was too long for the occupied hall. Akufora now points this out before calculating.
- **Fit materials to a measurement:** *Variants → Fit to measured reverberation time* changes the absorption coefficients so that
  the calculated reverberation time matches the measured one. Type in the measured values or read them from recordings, for example
  of a bursting balloon. You choose which materials may change. The result becomes a new variant, the previous state stays.
- **Documents in English:** The manual, field test, installation guide, implementation status, this list of changes and the
  other user documents are now available in English as well. With the English user interface, the *Help* menu opens the
  English versions.

### Improved

- The table *Listening positions* is now a tab next to the detailed analysis. The window layout therefore starts afresh once.
- **Impulse responses finish sooner:** In the Stadtsaal with 2,576 positions the calculation takes 87 instead of 136 seconds,
  mainly because Akufora evaluates the parameters faster. If you recalculate an old project, individual positions differ slightly,
  because the random part of the reverberation is drawn anew. On average the values stay the same.

### Fixed

- **Opening project files from others safely:** A maliciously prepared project, loudspeaker or SOFA file could pull the contents of
  other files on your computer into the project, and passing the project on would have included them. Names in a file could also load
  images from the network or appear as links in messages. Neither is possible any more. Until you have this version, only open
  files from people you trust.
- **Crash on the Mac:** Akufora could crash on start-up and while working.
- **CSV export:** Texts are in quotation marks, so columns stay in place even if a name contains a comma or semicolon.

## 0.1.2, 30 December 2026

Project files from 0.1.0 and 0.1.1 can still be opened.

### New

- **Build halls without a 3D model:** *Build hall* replaces the former rectangular hall dialog. With gable roof or sloped
  ceiling, stage, stage house, balconies, raked floors, columns and areas for curtains, windows or seating. The hall can be
  changed later.
- **Free floor plan:** The hall no longer has to be rectangular. Corners can be inserted, deleted, dragged with the mouse or
  entered as numbers, for example for L-shaped or oblique halls. Balconies and wall areas can be placed on any wall,
  balconies also on just part of one.
- **Floor plan from a DXF drawing:** *File → Floor plan from DXF* reads a 2D plan from a CAD program. Click the outline and the
  front wall, enter the height, and the hall is ready. If the walls in the plan do not form a closed outline, you can trace it
  with the mouse. After that you continue in build mode.
- **Origin on the centre line:** In halls you build, it lies in the middle of the front wall, so a pair of loudspeakers has
  equal values on the left (−) and right (+). You can move it with the mouse or under *Properties*, also for imported models.
  Everything stays in place and results remain valid.
- **Build mode in the main window:** You build with the mouse in the 3D view, floor plan and longitudinal section, or with
  numbers under *Properties*. Dimensions snap to a grid of adjustable size (0.10 m). The parts are listed in the project tree;
  right-click to copy, duplicate, rename and delete.
- **Click the surface for a part:** Wall areas, balconies, floor areas, raked floors and columns go where you click, in the
  floor plan, longitudinal section or 3D view. Akufora shows beforehand which wall it is and where the part will be. The wall
  of the selected part is highlighted in all three views, even if you chose it from the list.
- **Draw audience areas as rectangles:** *Insert → Audience area as rectangle*, click two corners on the floor, done. This lets
  you calculate single zones even in irregular halls. Every audience area can then be moved and resized by its cubes in the
  3D view, rectangles also by length, width and rotation.
- **User interface in English:** Menus, dialogs, explanations and messages are now also available in English. Akufora follows
  the language of the operating system; you can change it under *File → Settings*, effective from the next start. The manuals
  and the names of the supplied materials stay as they are.
- **Settings** in one place: *File → Settings* with the language of the user interface, the language of report and tables,
  light or dark colour scheme and the graphics card, including a button to test the card.
- **Toolbar** with the most frequent commands and the switch between *Build hall* and *Calculate acoustics*.
- **Own icons** in the toolbar, menus and project tree, matching the light and dark colour schemes. Icons in the project tree
  now also show what is missing, outside the room or out of date.
- **Suggest delays:** *Edit → Suggest delays* calculates how much delay fill loudspeakers and line arrays need relative to the
  main system and shows how much later they arrive at their positions.
- **Suggest aiming:** *Edit → Suggest aiming* searches for the azimuth and tilt that give the most even direct sound and shows
  the difference to before.
- **Listen at a position:** *Output → Listen at a position* plays clapping, a sequence of notes or your own recording the way it
  sounds at the listening position on headphones, optionally with a measured head-related transfer function (HRTF) from a SOFA
  file.

### Improved

- **Section planes** keep 0.2 m away from walls, floor, ceiling and fixtures when created. This also allows reverberation and
  parameters on them. The distance is shown under *Properties*. Such projects cannot be opened in 0.1.1 and older.
- **Broadband impulse response much faster:** With many positions it calculates many times faster, especially with several
  loudspeakers. A hall of 3,000 m³ with six loudspeakers and 2,576 positions (0.25 m grid) takes about 5 minutes, previously
  more than an hour. It also needs much less memory.
- **Calculating on the graphics card:** From 300 positions on, the graphics card calculates the reverberation (ray tracing) if
  the computer has a dedicated one. The hall with 2,576 positions above then takes a good 2 minutes instead of 5. Akufora
  briefly tests the card first; if something is wrong, the processor calculates as before. You can switch it off under
  *Settings*. So far only an NVIDIA card has been tested; feedback on AMD and Apple is welcome.
- **Saving shows that it is running:** If it takes longer, a window with the elapsed time appears. Large projects also save much
  faster.
- **Maps switch at once:** Strength G, C80, STI and all other quantities are now created during the calculation. Previously
  Akufora calculated them only when you switched, which took several minutes per quantity for impulse responses at many
  positions. For results from older projects it does this once; save the project afterwards.
- The message that a quantity is being calculated is now bold on a yellow background.
- Because of the new panels, the window layout starts afresh once.

### Fixed

- The fact that strength G applies only to a single loudspeaker appeared only after minutes of calculation. Akufora now checks
  this and similar conditions first and gives the reason at once.
- There was too much empty space around the explanation under *Method* and the texts under *Map*, especially on the Mac.
- On the Mac, some selection boxes were too narrow and cut off their text, for example *Places* under *Calculate*.

## 0.1.1 (Alpha), 28 December 2026

Project files from 0.1.0 can still be opened.

### New

**Hall and loudspeakers**

- **Regroup surfaces:** *Edit → Regroup surfaces* puts single surfaces into another or a new layer so that they get their own
  material. Layers can be renamed.
- **Database for loudspeakers and materials:** The *Database* menu imports whole ZIP files or folders at once. You can search,
  view and delete the entries.
- **Solo:** One command switches on only the selected loudspeaker.
- **Cut, copy and paste** for loudspeakers, arrays, listening positions, audience areas and section planes, also into another
  variant or another project.
- **Right-click in the project tree:** On the headings it inserts new objects, on the entries it offers the matching commands.

**Calculating**

- **Everything at once, for example overnight:** *All places* and *All methods* calculate everything one after the other. An
  error does not stop the remaining calculations, and the computer stays awake in the meantime.
- **Map grid:** selectable from 2 m to 0.1 m when calculating, with the number of positions shown.
- **Recalculate:** Right-clicking a result recalculates it with its previous settings, F5 recalculates everything that is out of
  date.
- **Temperature and humidity** of the air in the hall can be set. 0.1.0 always used 20 °C and 50 %.
- **Eyring reverberation time** is shown next to the Sabine value for comparison.

**Results**

- **Section planes in the 3D view:** A new plane is visible in the hall at once and can be moved with the mouse.
- **Arrival time:** For aligning delays, a map shows when the direct sound arrives.
- **Reflection paths** can be seen in the hall.
- **Ranges of several third-octave bands** can be shown as a map.
- **Explanations** of quantities and methods are available in the program, all together under
  *Help → Quantities and methods explained*.

**Projects**

- **Copy to pass on:** lists beforehand which imported loudspeaker and material data the project contains.

### Improved

- Maps switch faster between quantities and bands. While a calculation is running, this is shown below the map.
- When importing, opening and exporting, a window shows that work is in progress.
- *Duplicate* also works for audience areas and section planes, F2 renames.
- Vertical section planes reach from wall to wall when created.

### Fixed

- A possible crash when importing, backing up and calculating is fixed.
- On macOS, Akufora could crash when importing a model and in *Diagrams and images*.

## 0.1.0 (Alpha), 28 December 2026

First version for the field test: import or create halls, place loudspeakers, calculate, compare variants and output a report.
Packages and details are on the page of
[release 0.1.0](https://github.com/schweizp/akufora/releases/tag/v0.1.0).
