# Desktop user interface

[Deutsche Fassung](../oberflaeche.md)

```
pip install --only-final=:all: -e "./python[desktop]"
akufora                          # or: akufora saal.akufora
```

[Why `--only-final`?](../../README.en.md#installing-packages) On Windows and Linux, `akufora` is inside the environment, that is
`.venv\Scripts\akufora` or `.venv/bin/akufora`. For Windows, macOS and Linux there are [installation packages](installation.md) that do not
need Python.

**To try it out:** on the start page or under *File*, choose *Load example hall*, select *Places: All audience areas* on the right, press
*Calculate* and then switch the quantity under *Map*.

## Setting up your own hall

1. **Room:** *File → Import room model* (OBJ, glTF, DXF, IFC, SKP with an extra package) or build the hall
   [from dimensions](#building-a-hall-without-a-3d-model). The left side then shows whether the hull is closed. An open hull can only be
   calculated with direct sound; it has to be closed in the 3D program.
2. **Materials:** Every layer of the model is listed on the left under *Materials*. Click it, then *Assign material*. Until then a
   placeholder with an absorption coefficient of 0.10 applies and the layer is marked red. The search also understands common German terms
   for entries with English names and vice versa. If the division does not fit, see [Regrouping surfaces](#regrouping-surfaces).
3. **Loudspeakers, listening positions, areas:** with *Insert* or by right-clicking the heading in the project tree. All values are under
   *Properties*, where you can also import your own loudspeaker data (SOFA, CSV); many at once through the menu
   [*Database*](#collecting-loudspeakers-and-materials). For arrays see below.
4. **Moving in 3D:** Click a loudspeaker, array or listening position, then drag it: at the same height, or with the Shift key only up and
   down, in steps of 10 cm. The direct sound follows continuously, see below.

### Building a hall without a 3D model

*Build hall* in the toolbar, *File → Build hall* or Ctrl+1 switches to **build mode**. It turns dimensions from a floor plan or laser
measurement into a closed room. *Calculate acoustics* or Ctrl+2 takes you back. Everything is in the main window: the hall in 3D, its parts
in the project tree on the left, their dimensions under *Properties*, and on the right the *Floor plan* and longitudinal section with the
volume and anything that does not fit. Every step can be reverted with *Undo*.

- **Hall:** length, width and height, if you like wider or narrower at the back than at the front. The ceiling is flat, sloped or a gable
  roof with a lowest and highest point.
- **Free floor plan:** *free, with individual corners* under *Properties*, for L-shaped, oblique or irregular halls. It starts with the
  current floor plan. The corners are shown as a table; **+** adds one, **−** removes it. In the *Floor plan* you can drag corners and whole
  walls; double-clicking a wall inserts a corner, right-clicking a corner deletes it. The front wall stays straight, its two ends can be
  moved sideways. The numbers count from the [origin](#origin). Without the tick, the previous length and width apply again. Curves can be
  approximated with several corners.
- **Add part** (toolbar or right-click on *Room*): stage, stage house behind a proscenium, balcony on the rear wall or side, raked floor,
  column. Areas on walls or floor get their own material, for example curtain, windows or seating.
- **Click a surface:** For a balcony and wall area Akufora asks for the wall, for a raked floor, column and floor area for the place on the
  floor. This works in the floor plan, longitudinal section and 3D view; the wall under the mouse and the part on it are highlighted in all
  three. The longitudinal section shows the hall looking from the centre to the right, so choose left walls in the floor plan or 3D view.
  *Insert without clicking* uses a usual place, Esc cancels. Stage and stage house go straight to the front wall.
- **With the mouse:** Click a part, then drag. The cubes (small squares in the floor plan) change size and height, also those of the hall.
  The width grows to both sides, the centre line stays. In the floor plan you can do both in one go; in the 3D view, dragging otherwise
  rotates the view. A part stops at walls.
- **Grid:** *Grid* in the toolbar makes dimensions snap while dragging, preset to 0.10 m. The size next to it ranges from 0.01 to 5 m. With
  a fine grid, only every second, fifth or tenth line is drawn. Without the grid, 1 cm applies. Typed numbers always apply exactly.
- **Right-click on a part:** cut, copy, insert, duplicate, rename, delete. Entries greyed out in the project tree can only be changed again
  under *Calculate acoustics*.
- **Parts on walls:** Balcony and wall area lie on a wall of your choice, with a free floor plan identified by the numbers of its corners.
  You can change it under *Properties* in the list or with *Choose wall in the image*. The wall of the selected part is highlighted in all
  three views. If an area is wider than the new wall, it becomes narrower. A balcony does not have to span the whole wall. If a corner is
  added, a part stays on the section on which most of it lies; a balcony then ends there and the other section needs a second one.
- **Left and right** are seen from the audience, facing the front wall. A negative number at *From centre to the right* moves to the left.
- **Materials:** Each part becomes a layer with its name. For balconies and raked floors the top is a separate layer so that the audience can
  be placed there. They are assigned under *Calculate acoustics*.
- **Changing it later:** *Build hall* again. Assigned materials remain, results are then out of date. Listening positions and loudspeakers
  stay where they are. Regrouped surfaces and renamed layers are lost; Akufora asks first.
- **Imported models** cannot be rebuilt here. Akufora asks whether a new hall should replace the model.

Steps are not modelled, their effect belongs in the scattering coefficient. For room parts with different heights use the
[construction kit in Python](baukasten.md) or a 3D program.

### Floor plan from a DXF drawing

*File → Floor plan from DXF* turns a 2D plan into a hall with a free floor plan. In build mode the command is also available by
right-clicking *Room*, and *Import room model* offers it if a DXF file contains no 3D surfaces. Save DWG files as DXF in the CAD program
first.

1. **Choose the outline:** click inside the hall. If several outlines overlap, the smallest one under the mouse applies; the others are in
   the list *Outline*. The mouse wheel zooms, dragging moves the plan. Under *Layers in the image* you can hide anything that gets in the
   way, for example the seating.
2. **Trace the outline** if there is no suitable one, for example because doors interrupt the walls: click the corners one after the other,
   they snap to line ends. Clicking the first corner again closes the outline.
3. **Choose the front wall:** click the wall where the stage is. It must be on the outside with the whole hall behind it. The hall is rotated
   to match, and the [origin](#origin) lies in the middle of this wall.
4. **Check the dimensions:** *Unit* comes from the file; if it is missing there, it is estimated. Size and volume are shown at the bottom
   right. The *Height of the hall* is not in the plan and has to be entered.

*Simplify up to* leaves out projections and niches smaller than this and turns curves into straight pieces (preset 0.05 m). Fewer corners are
easier to change later. The new hall replaces the current one with its parts; *Undo* brings it back. Stage, balconies and columns do not come
from the plan but are added with *Add part*.

### Origin

All coordinates count from the origin: **x** towards the back of the hall, **y** to the right (seen from the audience, facing the front),
**z** upwards. In a hall you build, it lies at the front wall on the centre line, so usually at the middle of the stage. A pair of
loudspeakers is then at y = −4 and y = 4. In the 3D view and floor plan it is shown by a marker with the axes x and y.

- **With the mouse:** click the marker, then drag it, in both modes. When building, the grid applies, otherwise 10 cm.
- **With numbers:** click the origin on the left under *Room* and enter the distance to the front wall and to the centre under *Properties*.
  *To the centre line* moves it back sideways, the distance to the front wall stays.
- **Only the numbers change:** hall, loudspeakers, listening positions and areas stay where they are, also in the variants. Results remain
  valid. It cannot be moved during a calculation.
- **Imported models** initially keep the origin of their file so that a sound system from the same planning matches. The marker is not shown
  if it is far away, for example with national grid coordinates. The entries under *Properties* still work. If the model is imported again,
  it goes to the same place.

**Copying and editing:** Right-clicking a loudspeaker, listening position, audience area or section plane offers what you can do with it; the
same commands are in the *Edit* menu.

| Command | Key | Effect |
| --- | --- | --- |
| Cut, Copy | Ctrl+X, Ctrl+C | Remembers the object with all settings |
| Insert | Ctrl+V | Puts it in its old place. If there is already one there, 1 m beside it; horizontal section planes 0.5 m higher or lower. Also works in another variant or another project |
| Duplicate | Ctrl+D | Copy and insert in one step |
| Rename | F2 | Jumps to the name under *Properties* |
| Delete | Del | Comes back with *Undo*, except for results; Akufora asks first there |

For a material, right-clicking offers to assign it, rename it and hide it in the image.

**Level at 1 m** for simple patterns is the overall level in dB(A) on the axis, 20 Hz to 10 kHz, without gain and EQ. It is distributed evenly
over all third-octave bands: 105.7 dB(A) means 94 dB per band. If the data sheet gives an unweighted overall level, subtract 2.8 dB for this
distribution. In Python, `pegel_1m_db` remains the level per band.

**Outside the room:** Loudspeakers, listening positions and areas that are not completely inside the closed hull are marked red on the left, for
example after changing the room. *Calculate* then asks. With an open hull this check is skipped.

**Calculate is greyed out?** What is still missing is shown above it.

*Edit* takes back up to 100 steps. Deleted results do not come back, the program asks first. A new room replaces the old one; loudspeakers,
positions and areas stay. If layers have the same names as before, for example after a correction in the 3D program, Akufora offers to keep
their materials. If a DXF file states no unit, the import asks for it. The dimensions of the hall are then shown in the status bar.

Numbers can be entered with comma or point. The mouse wheel changes a field only if you have clicked it.

**Without a mouse:** The Tab key moves through the window: project, properties, *Calculate*, *Map*, listening positions. In tables the arrow keys
change the cell, Tab goes on to the next field. Akufora takes text size and light or dark colour scheme from the system; hall and diagrams keep
their light background.

## Regrouping surfaces

*Edit → Regroup surfaces* moves single surfaces into another or a new layer so that they get their own material.

1. Choose surfaces in the list or click them in the hall. Connected parts of one plane count as one surface; *Single facets* turns this off.
2. Under *In layer* choose an existing layer or type a new name, then *Move*. A new layer initially takes over the material of the old one.

Renaming layers: click one on the left and change the name under *Properties*. Akufora cannot split walls; for this the boundary must exist in
the 3D model.

## Collecting loudspeakers and materials

Everything you import is stored in a database on your own computer and can be chosen in every project.

- **Many at once:** *Database → Import loudspeakers and/or materials from ZIP files* or *… from folder*. Akufora looks inside for loudspeakers
  (CSV, SOFA, HDF5) and materials (CSV, JSON), separate or mixed; there is no need to unpack. What already exists is kept unless you choose
  *Replace existing entries*. At the end you see what was added, skipped or faulty. After cancelling, everything already added is kept.
- **Enclosures as well:** The folder may also contain [enclosure data](import-lautsprecher.md#enclosures-and-3d-models) (JSON), together with
  the loudspeakers or on its own later. Akufora assigns it by measurement file and name.
- **Searching and choosing:** *Choose from database* in the properties of a loudspeaker opens the tree with a search, sorted by manufacturer.
- **Managing:** *Database → Manage loudspeakers* or *Manage materials*: view, search, delete. Projects keep their own copy and can still be
  calculated after deletion.
- **Space and time:** about 2 MB per loudspeaker. 1,500 loudspeakers need about 2.7 GB and a few minutes. `AKUFORA_BENUTZERDATEN` sets a
  different location, see [User database](benutzerdatenbank.md#storage-location).

## Enclosure and 3D model of a loudspeaker

Without any details the 3D view shows a horn as a symbol; its size means nothing. For a loudspeaker at its real size:

1. Click a loudspeaker or line array, then *Enclosure and 3D model …* under *Properties*.
2. Enter width, height and depth from the data sheet, or *Load 3D model …* (GLB, glTF, OBJ, DXF, SKP or enclosure data as JSON). With a model,
   check unit and directions until *front* and *top* are right in the preview.
3. If the loudspeaker's location is the reference point of its measurement, for example the centre of the enclosure, enter where that point is.
   At 0 it is the centre of the front. The loudspeaker turns about this point.

The enclosure applies to all loudspeakers of this type and, through the database, in new projects too. For several types at once: *Database →
Manage loudspeakers*, where the column *Enclosure* shows which ones already have one.

The enclosure is for display only, results do not change. In line arrays each loudspeaker sits with the centre of its front at the location of the
element. Instead of a model, the report shows a box with its dimensions.

## Saving and automatic backup

*File → Save* confirms in the status bar where the project was saved. For large projects a window shows that saving is in progress and for how
long. *File → Recently opened* lists the last eight projects, the start page up to
five on the left with name and folder, fewer in small windows.
Anything deleted, moved or currently out of reach is not listed.

If someone else has changed the open project file in the meantime, for example on a network drive, saving asks: *Save as* keeps both versions,
*Overwrite* discards the other one.

As long as there are unsaved changes, Akufora backs them up in the background: every two minutes and after each finished calculation. If that is
not possible, a red warning appears at the bottom right. If the program crashes or the power fails, the next start offers the backup:

- **Restore** opens the backed-up state. It is not saved yet, the project file remains unchanged until then. If it has been changed elsewhere
  since, saving asks for a new location.
- **Later** asks again at the next start, **Delete backup** discards it for good.

So you can lose only what was added since the last backup. Saving, discarding and quitting normally delete the backup; it does not replace
saving. It is in the user folder under `sicherung`, on Windows `%LOCALAPPDATA%\akufora\sicherung`, and can be opened like any project file if
necessary.

### Size and computing time

Click a result in the project tree. *Properties* then shows how it was calculated, including grid and accuracy, how long that took and how much space it needs in the
file. It also shows when it was finished, to the second (only the date for results from 0.2.0 and earlier). Computing time and size also appear briefly in the tooltip when the mouse pointer rests on the result.

Clicking the heading *Results* shows the totals over all variants, the size of the project file and the three largest results. Delete what
you no longer need with *Del*; the file gets smaller the next time you save.

- **Computing time:** It applies to the computer that did the calculation. Results from version 0.2.0 and earlier show *not recorded*. The
  total counts only existing results, not deleted or repeated runs.
- **Size:** Until the first backup after calculating it is an estimate, shown as *at most*.
- **Opening and saving:** If it takes longer, a window shows the size and how far it has got. Several GB take about half a minute or more, depending on computer
  and drive.

### Passing on a project

A project file contains the complete measured data of the loudspeakers used and imported materials. *File → Copy to pass on* lists them first,
with manufacturer and, for loudspeakers, also the licence, and then saves a copy. Whether you may pass them on is for you to clarify. When saving
normally, the status bar shows *Contains imported data*.

If the project has results, you also choose what goes into the copy. The approximate size is shown next to each choice:

- **Without calculation results** (default): hall, loudspeakers, positions and all variants, plus a list of the calculations with their
  settings. The file is usually only a few MB.
- **With maps and parameters, without raw data of the areas:** maps, parameters, comparison, report and 3D view are there as soon as the file is
  opened, and the listener positions are complete, including listening. Only single positions on audience areas and section planes lack the impulse
  response, the energy-time curve and the export as WAV or SOFA. To get them, right-click the result there and recalculate it. The file is
  about 15 to 70 times smaller for large halls than with all raw data. The choice appears if there is such raw data.
- **With calculation results:** everything, including the raw data of every position. For large halls this can exceed 1 GB even when
  compressed. A good three digits are enough for the raw data per position; maps and parameters stay unchanged, see [project file](projektdatei.md).

With *With 3D view for the browser*, Akufora adds the hall, loudspeakers, listener positions and the ticked maps (level, T30, C80, STI) as
finished 3D models. The web platform shows them in the browser, even without calculation results. The view contains no measured data of
the loudspeakers, but it does contain loaded 3D models of enclosures. It shows the state when the copy was saved; opening the copy in
Akufora and saving it again removes the view. The web platform is still in progress.

*Add the report as a PDF* adds one report per variant with all up-to-date results to the view, in the language set under *File → Settings*.
On the web platform it can be downloaded next to the 3D view. It lists the absorption coefficients of the materials, so the *read*
permission is needed there. For large projects, this makes preparing the copy take longer.

Your open project stays as it is in any case. The open file cannot be overwritten with a copy that lacks something.

Whoever opens a copy without results sees the calculations in the project tree under *Results* as *still to calculate*. *Start outstanding
calculations*, on the right under *Calculate* or in the *Edit* menu, runs them one after the other, including those of the variants. After
*Cancel*, the rest stays in the list. Remove what you do not need with *Del*. Version 0.1.2 opens such files too, but does not show the list
and loses it when saving.

Results without raw data are shown from version 0.2.1. Version 0.2.0 lists them as *still to calculate*, earlier versions do not show them. If an
older version saves the file, they are missing afterwards.

### Uploading to the web platform

*File → Upload to the web platform* stores the same copy directly on the platform, without saving a file first. The platform is still
being built; you will receive the address and an account once it is running.

1. The first time, sign in with address, user name and password. Akufora remembers the address and name but never the password, and
   you stay signed in until you close Akufora. If your account has a second factor, Akufora then asks for the code from the
   authenticator app. You can set it up in the browser under your name.
   If your phone is gone, one of the recovery codes you received during setup works there too. Set up the new phone in the
   browser.
2. Choose the destination: a new project, if your account may create them, or one for which you have the *edit* permission. If you own exactly one with the same name, it is
   already selected, and so is a project you opened for editing. Projects of others show who owns them. Every upload creates a new version; earlier ones are kept.
3. Choose the contents as for the copy to pass on. Maps and parameters without the raw data of the areas and the 3D view for the browser with the report
   are preselected here. Whoever opens the project from the platform and continues with it does not have this raw data. Keep your own file.

At first only you can see a new project. You can share it in the browser. If the project contains imported data, everyone with the
*read* permission can download it, and the report too; with the *view* permission there is only the 3D view. Akufora only connects to the platform when you
upload or open a project from it, and only with encryption.

### Opening from the web platform

Only one person at a time works on a project on the platform. *File → Open from the web platform* shows the projects and who is
working on them. The newest version is opened; Akufora asks where to store the file on your computer.

- **Open for editing:** The project is reserved for you, others cannot upload a version. It is free again after your next upload.
  With *Keep working on it afterwards* you keep it.
- **View only:** You get the file but reserve nothing. This also works while someone else is working on it.
- **Request:** If someone else has the project, this tells them that you are waiting, with a message if you like. They see it in the
  browser and when uploading in Akufora. The browser shows you as soon as the project is free. The platform does not send e-mails.

Nothing changed after all? Use *Give back* on the project page in the browser. A reservation does not expire on its own. The owner of the
project can end a forgotten one there.

Akufora stores in the project file which version it comes from. If someone else has uploaded a newer one that your file lacks, the upload
stops with a message. Then transfer your changes to the newest version, or upload your state as a new project.

## Aiming loudspeakers

1. Click a loudspeaker or array. Its axis appears up to the first room surface, with the target point and distance at the end.
2. Drag the target point: it follows the room surface under the mouse, and rotation and tilt adjust in steps of 0.1°. The direct sound follows,
   see below. One drag is one step for *Undo*.

- **Line array:** The target point belongs to the top element, the angles between the elements stay. Thin lines show where the other elements
  are aiming.
- **Sub array:** It can only be rotated, the tilt of the loudspeakers stays.
- **Coverage cones:** *View → Coverage cones (−6 dB)* shows for one third-octave band where the level first falls 6 dB below that on the axis, up
  to the room surfaces. With nothing selected, the cones of all loudspeakers that are not muted appear. If a loudspeaker is not that directional
  all the way round, for example an omnidirectional one, this is stated at the bottom of the window.
- **Cone of a line array:** Sideways, the limit of the individual elements applies; at the top and bottom it ends at the axes of the top and
  bottom elements. In low bands the array radiates further up and down, which only the map shows.
- The cone includes neither distance nor the interaction of several loudspeakers, the map includes both.

## Setting up loudspeakers: direct sound follows continuously

1. Calculate *Direct sound* once for an audience area or section plane so that the map is visible.
2. Drag, rotate or mute loudspeakers, change level, delay or EQ: map and values are recalculated at once, as is the direct sound in the table of
   listening positions. This also applies after *Undo*.
3. In a new variant, calculate the direct sound once first; after that it follows there too. With *Difference to* you see while dragging what
   changes compared with the other version.

- **Fine grid:** If the calculation takes too long, the map shows a preview in a coarser grid while you drag. When the mouse stops, the full grid
  follows; until then *Preview* is shown below the map.
- **Colours:** Without [fixed limits](#colours-lines-and-target) the colour range follows the loudest position and the steps follow the spread; both
  may jump while dragging.
- **Direct sound only:** Reflections, reverberation and bass range are still calculated only when you press *Calculate*. Direct sound means without
  the room and without obstruction.
- *Recalculate immediately after changes* below the map switches the updating off.

Measured on a computer with 20 logical cores: 17 ms per mouse step in the example hall. With two arrays of 12 elements each with measured data and EQ
at 12,288 positions (0.25 m grid) about 0.1 s per step as a preview, and the full grid is there 2 s after releasing.

**Hearing one loudspeaker alone:** select it on the left, then *Edit → Switch on this loudspeaker only (solo)*, or the same with the right mouse
button. *Switch on all loudspeakers* undoes this, including ticks you have set individually. Both are also under *Properties* as *Only this* and
*All*. The tick on the heading *Loudspeakers* switches all of them on or off.

**Putting loudspeakers into folders:** *Insert → New folder for loudspeakers* or right-click in the project tree, then enter a name and tick the
loudspeakers, including line arrays and other groups.

- The tick on the folder switches everything in it. A click on the folder highlights them in the 3D view, *Only these* switches all others off.
- Right-click a loudspeaker and choose *In folder* to move it to another folder or take it out. Copies are in the same folder.
- *Dissolve folder* only removes the folder, the loudspeakers stay.
- Folders only keep things tidy: numbers, calculation and results stay the same. Several boxes that move and rotate together are a
  [line array or sub array](#eq-line-arrays-and-sub-arrays).

**Having delays suggested:** *Edit → Suggest delays* or right-click a loudspeaker.

1. Give the main system the role *Reference*, the fills *Adjust delay*. Anything that should neither change nor count stays *unchanged*.
2. Set *Later than the reference by*, usually 5 to 20 ms: the sound then stays at the front for the listeners. With 0 ms, all arrive at the same
   time.
3. The table shows the delay and how much later the fill arrives at its positions. *Apply* enters it.

Only positions where the fill is at most 6 dB quieter than the reference count, and of these the middle value (median). A line array or group gets
one common delay. Delays of filters and crossovers are not included; subwoofers cannot be aligned this way.

**Having the aiming suggested:** *Edit → Suggest aiming* searches, for the ticked loudspeakers, for the azimuth and tilt at which the direct sound is
as even as possible at all positions and also high. Below it you see the difference between loud and quiet positions, now and with the suggestion;
the loudest and quietest 5 % of positions do not count.

- The axis always points into the audience. Location and level stay, as do line arrays and groups, which are included in the calculation.
- Both suggestions use the direct sound from 1 to 4 kHz, without reflections, and take obstacles in the hall into account. They are a starting point
  and do not replace tuning and listening. *Undo* takes them back in one step.
- Several loudspeakers count with their energy; only the map shows cancellations between them.

**Aligning delays yourself:** *Output → Diagrams and images*, image *Arrival time (delays)*. With one loudspeaker and another under *Compared with*,
the map shows how much later the direct sound of the first one arrives; negative means earlier. On the line at 0 ms, both arrive at the same time.

## Listening at a position

*Output → Listen at a position* (Ctrl+H) or right-clicking a listening position plays a sound the way it arrives there. Please use **headphones** and
start quietly.

1. Calculate the method *Broadband impulse response* once for the place *Listening positions*.
2. Choose listening position and sound: clapping, a sequence of notes or, with *From file*, your own WAV recording of up to 2 minutes. Recordings
   without their own reverberation work best.
3. *Listen in the hall*, for comparison *Listen without the hall*. *Save as WAV* stores the sample as a file.

- **Loudness:** Level differences between the positions of one result remain audible, except with *Play all positions equally loud*. Different results
  and variants, however, cannot be compared in level.
- **Facing:** where the head looks, to the centre of all loudspeakers or to one of them.
- **Head:** The calculated head is a sphere without outer ears: left and right are correct, but front and back as well as above and below can hardly be
  told apart. With *From file*, a measured head-related transfer function (HRTF) in SOFA format (*SimpleFreeFieldHRIR*) applies.
- **Directions:** Direct sound, diffraction and early reflections come from their direction, the reverberation evenly from all sides. A late single echo
  therefore has no direction.
- All loudspeakers play the same signal. Suitable for comparing positions, not for judging sound quality.

## Temperature and humidity

*Edit → Temperature and humidity*, or double-clicking or right-clicking the line *Air* on the left under *Room*, sets the air in the hall; the defaults
are 20 °C, 50 % and 1013 hPa. The damping of high frequencies and the travel times depend on it. The direct sound shown is then recalculated, other
results are out of date. The Sabine and Eyring reverberation times on the left under *Room* do not take the air into account, they are only for
comparison.

## Creating and changing audience areas

*Insert → Audience area as rectangle*, then click two opposite corners on the floor in the 3D view. The outline follows the mouse, its size is shown in
the status bar, Esc cancels. This also fits irregular halls: the rectangle lies parallel to the nearest wall and follows the slope of the floor. It is
easiest from above (*View*). *Audience area on whole floor* covers an entire floor surface, as before.

A selected audience area has cubes that you drag with the mouse:

- **Centre:** moves the area.
- **Edge or corner of a rectangle:** changes the size, the opposite side stays.
- **Corner of another shape:** moves only this corner. A rectangle becomes another shape if you choose *Insert corner* or change a corner point under
  *Properties*.

Dimensions and locations snap to 0.1 m. *Properties* allows more precise values: length, width, centre and rotation of a rectangle, or every corner
point. Dragging always stays in the plane of the area. For another plane, such as a balcony, insert a new area there. A direct sound map on display is
recalculated while you drag, other results are out of date afterwards.

### Uneven reverberation

If mainly the floor and ceiling of a hall absorb, sound keeps running horizontally between the walls for a long time. T30 then depends strongly
on the scattering coefficient of the materials, which is usually just an estimate. Akufora points this out and gives the reason:

- **Before calculating** under *Calculate*, for *Reverberation and parameters*, *Broadband impulse response* and *All methods*.
- **With the result** under *Map* for T30, T20 and EDT as well as for the listening positions, there with the Eyring value for comparison.
- **In the report** under *Assumptions and limitations*.

The note does not mean that something was entered incorrectly. T30 is only a rough guide there. A [variant](#comparing-variants) with a different
scattering coefficient shows how much it matters. Where the limit comes from is explained in the [validation](../validierung.md#ungleichmäßiger-nachhall) (German).

### Influence of estimated material values

Absorption and scattering coefficients are rarely known exactly. *Output → Influence of estimated material values on T30* shows how much this
matters. Akufora calculates 13 times at the listening positions, only for the 500 Hz and 1 kHz octaves: with half and twice the scattering
coefficient, with absorption coefficients 20 % smaller and larger, and with other random numbers. Two ranges for T30 are then given per position:

- **With the material values as set:** several calculations in which everything is the same. The rays start at random, so each gives a slightly
  different T30. If this range is already wide, more rays are worthwhile.
- **If the material values deviate:** all calculations together, including those with lower and higher material values. If this range is much
  wider than the first, good material values matter.

The range then also appears with the result and in the report until something in the model changes. **It is not a statement of accuracy.** If surfaces
are missing in the model or a material does not fit at all, the real reverberation time can lie outside. This was often the case in comparisons with
measurements, see [validation](../validierung.md#einfluss-geschätzter-materialwerte) (German). Only a measurement in the hall makes T30 more certain, see
[fitting materials](kalibrierung.md).

### Occupancy

Chairs and audience absorb much more sound than a bare floor. In many halls this decides the reverberation. *Properties → Occupancy*
therefore shows what Akufora uses inside the area:

- **Occupied rows of chairs** and **Empty rows of chairs:** the same seating from the material database, with and without people.
- **Other material …:** any material from the database, such as upholstered chairs or a standing audience.
- **Same as the floor:** the material of the layer below. This is right if the room already has a layer for seating or audience
  there; otherwise it would count twice or not at all.

When you create an area on a hard floor (α below 0.3), Akufora asks for it at once. If the floor stays bare, a note appears in the
*Calculate* panel, and Akufora asks once before calculating. Projects from older versions calculate as before but show the same note.

The material applies exactly inside the outline, also with imported models, and also for Sabine and Eyring on the left under *Room*. The
room itself does not change. To compare empty and occupied, create a variant, change only the occupancy there and calculate both.
If there is no floor below the area, for example because it floats, Akufora says so and calculates without the material there.

## Several audience areas

*Places → All audience areas* calculates stalls, balcony and further areas one after the other. The map shows all areas together with one colour scale;
below it are the values overall and per area.

- **Overall values count by square metres:** Mean, standard deviation and shares therefore do not depend on how fine the grid of the
  individual areas is.
- **Comparing areas:** A click on the heading *Audience areas* in the project tree shows all areas together, see
  [Detailed analysis](#detailed-analysis). *Output → Diagrams and images* has the same images, and the report contains the
  comparison as soon as at least two areas calculated in the same way are ticked.

- Only results with the same method and the same accuracy that are not out of date appear together.
- *3D view with map* and the 3D model also show all areas, the image *Map* at first only the selected one;
  the *Only this area* button adds more.
- Methods with ray tracing or wave calculation take correspondingly longer per area.

## Calculating everything at once, for example overnight

*Method → All methods* and *Places → All places* (listening positions, audience areas and section planes) can be chosen separately or together, if you
like with *Variant → All variants*. Akufora then calculates one after the other, the fast methods first.

- **Questions come first:** Anything that cannot be calculated, such as reverberation in an open room model, is listed with the reason and left out. After
  that everything runs through without further questions.
- **If a calculation fails,** it continues with the next one. At the end you see what did not succeed.
- **Continuing:** Up-to-date results with the same settings are kept. After cancelling, calculate the same selection again and only the rest is done. Every
  finished result goes into the automatic backup.
- **The computer stays awake** while calculating, only the screen may turn off. Connect a laptop to the mains and leave it open. On Linux this needs
  systemd.

## Placing section planes

*Insert → Section plane* creates a horizontal plane at ear height or a vertical one lengthwise through the middle of the room. It appears in the 3D view at
once: as a line where it cuts walls, floor and fixtures, and filled in red while it is selected.

- **Moving:** drag the cube of the plane, in steps of 0.1 m. Horizontal planes move up and down, vertical ones sideways, the direction stays. For planes that
  are not selected, click their cube first. A horizontal plane cannot be dragged when viewed exactly from above; tilt the view for this.
- **Entering exactly or rotating:** change the height or the points *from* and *to* under *Properties*. Both are labelled in the image for the selected
  plane; it runs through both points and beyond them to the walls.
- **Distance to surfaces:** The positions of a new plane stay 0.2 m away from walls, floor, ceiling and fixtures. This is what *Reverberation and parameters*
  needs. Under *Properties* you can set more, up to 1 m makes the values steadier, or less, for example 0 m for bass range and direct sound. Planes from older
  projects have 0 m; enter a value there if necessary.
- If a plane does not meet the room, it appears as a frame with the addition *outside the room*.

## Map grid

*Grid* in the *Calculate* panel sets how close together the positions of the selected areas or the section plane are: 2, 1, 0.5, 0.25 or 0.1 m. The number of
positions this gives is shown next to it. For values in between, click the area on the left and enter them under *Properties*.

- **Half the grid, four times the effort:** It gives four times as many positions and a correspondingly longer calculation. 1 m is enough for an overview,
  0.5 m for details and the report.
- The grid belongs to the area and applies from the next calculation. Previous results stay valid in their own grid, which is shown under *Properties*. Only a
  direct sound on display is recalculated in the new grid at once.
- *Recalculate* uses the grid now set for the area. Other variants keep theirs; a difference map needs the same one in both.
- **Very fine grids:** With reverberation, each position needs about 0.1 MB per second of calculated duration. From about 2 GB, Akufora asks before calculating.
  Direct sound needs almost nothing and is also suitable for 0.1 m.

## Parameters of an audience area

Click an audience area in the 3D view. *Properties* then shows:

- **Occupancy:** what is used inside the area, see [above](#occupancy).
- **Floor:** the layer below with its absorption coefficient α at 500 Hz and 1 kHz.
- **Parameters** for each result on this area: mean and range of level, T30, EDT, C80, D50 and STI, without switching the quantity under *Map*. For direct
  sound, with *Reflections* and in the bass range there is only the level.
- **In brackets** the difference to the variant under *Difference to*.

A second click selects the layer below the audience so that you can change its material. The mean counts each grid cell equally; positions without an
evaluable value are left out.

## Numbers in the picture

Loudspeakers and groups have a number, listening positions a letter. They stand before the name in the project tree and are the same in the 3D view,
in maps, in *Diagrams and images* and in the report.

- **3D view:** The full name appears when the mouse is over the loudspeaker or listening position or when it is selected. Numbers that would
  cover each other share one label, such as *3–8*. They separate as you move closer. While you turn the
  view with the mouse they stay together a little longer so that they do not flicker.
- **Maps and saved images:** A legend with the names is below the image. It is missing in the small map of the
  [detailed analysis](#detailed-analysis); use the project tree there.
- **Order:** First single loudspeakers, then line arrays and other groups, each in the order of the project tree. Muted ones
  keep their number. After deleting, the following ones move up, so older printouts may show different numbers.
- **Images with reflection paths:** There the paths are numbered; loudspeakers and listening positions are shown with their names.

## Reading values from the map

Move the mouse over the map in the hall without pressing a button: value and location (x; y; z) appear next to it, in any viewing direction, on audience
areas and section planes, and with *Difference to* the difference.

- The value applies to the listening position in the middle of the grid cell, nothing is estimated in between. For audience areas, z is the ear height, on
  rising ones including the floor. For more precise locations, make the grid of the area smaller.
- *not evaluable* means that there is no value at this position, for example for T30.
- It works the same way in diagrams and images, see [Detailed analysis](#detailed-analysis).

### Level with or without A-weighting

Under *Map* and under *Output → Diagrams and images* you can choose the *Weighting* for the quantity *Level*:

| Choice | Meaning |
| --- | --- |
| Usual (default) | all third-octave bands together A-weighted, single bands and ranges unweighted; in the bass range the sum is unweighted too |
| A-weighted, dB(A) | like the ear: low frequencies count less |
| Unweighted (Z) | all frequencies count equally. Good for judging the bass |

The weighting in use is shown above the legend and in the title of the image. Differences, detailed analysis and 3D model follow the choice.

## Looking inside and measuring

- **Hiding layers:** Click the ceiling, balcony or another layer and choose transparent or hidden under *Properties* at *Display*. This affects only the
  image, the calculation always uses all surfaces. Values can be read through both. *View → Show all layers* brings them all back; every layer also stays
  selectable on the left under *Materials*. The setting lasts until you close the project.
- **View from the listening position:** Select a listening position, *Properties → View from here*. The camera looks at the centre of the active
  loudspeakers. Dragging turns the head, the mouse wheel zooms. *View → Oblique* takes you back.
- **Audience areas at ear height:** *Ear height* in the toolbar or *View → Audience areas at ear height* raises outline and map from
  the floor to the height used for the calculation. The opacity of the map is next to it, preset to 70 %. Thin lines show the
  floor below, and the cubes for dragging stay there. In the view from a listening position and under *Build hall*,
  everything lies on the floor.
- **Roof transparent:** *Roof* in the toolbar or *View → Roof transparent* makes everything above a height transparent, including beams
  and the upper part of the walls. The height, measured from the lowest point of the room (preset 3 m), and the opacity (10 %, *Roof
  off* hides it completely) then appear next to it. Clicks go through the roof. Calculations always use the whole room. In the view
  from a listening position and under *Build hall* the roof stays solid.
- **Room dimensions:** Click *Room* on the left. *Properties* shows length, width, height, volume, surface area and parts. They can
  only be changed under *Build hall*; the button there takes you to it. For imported models these are the largest dimensions;
  their shape can only be changed in the program they come from.
- **Plumb line:** A thin line leads from each listening position straight down to the floor below and shows its height.
- **Measuring distances:** *View → Measure distance* (Ctrl+M), then click two points. They snap to loudspeakers, listening positions and room corners. The
  distance is shown in the image, with the horizontal distance and height difference at the bottom. If a loudspeaker you snapped to is moved later, the line
  goes with it. A third click starts again, Ctrl+M ends measuring.

## EQ, line arrays and sub arrays

- **EQ and crossovers:** for each loudspeaker and array under *Properties → EQ and crossovers*. High-pass and low-pass (Linkwitz-Riley, Butterworth), bell and
  third-octave EQ act one after the other, the curve shows the sum ([EQ and crossovers](eq.md)).
- **Line array:** *Insert → Line array*. Its location is the front top edge of the top element. The table gives for each element the angle to the element above
  and the gain; the button below opens the filters of the selected row. Under *Rigging* you can enter the permitted angles; the program then rejects others.
- **Sub array:** *Insert → Sub array*, side by side or as a cardioid. In the cardioid, the rear sub plays with inverted polarity and later by the travel time of
  the distance. If the distance changes, adjust the delay as well.

You need the measured data of a single element, not of the whole array. What the calculation can and cannot do is described under
[Line arrays](line-arrays.md). The program does not check loads and statics.

## Systems from EASE Focus (XLD)

*File → Import system from EASE Focus (XLD)* takes over location, aiming, delay, gain and EQ of all loudspeakers in a file. What is already in the project is
kept. The whole import can be undone in one step.

1. **Measured data per model:** XLD contains none, only the name of the model. If one of your loudspeakers has the same name, it is already selected. Otherwise
   give a SOFA or CSV file with *File …*, take a simple pattern or leave the model out with *do not import*.
2. **Maximum level:** Gain and EQ in the file are relative to the maximum level of the loudspeaker. For simple patterns it belongs in the field *Maximum level at
   1 m*, in dB(A); the default of 105.7 dB(A) is only a placeholder. Measured data has its own level, which is not always the maximum level.
3. **Line arrays:** The file has only one entry per array. Enter number and height of the elements in the dialog and the angles afterwards in the properties. If a
   matching array is already in the project, *same as “…”* takes over its structure including angles.
4. **Position:** State which point of the file becomes the [origin](#origin) of the project and how the system is rotated. Below it you always see how far system and
   room extend and which loudspeakers are outside.

Axes, reference points and limits of the format are described in
[Importing loudspeaker data](import-lautsprecher.md#xld-systems-from-ease-focus).

## Comparing variants

A variant is a second version of the same project, for example with a curtain, different seating or other loudspeakers. All versions are in the same project
file.

1. *Variants → New variant* copies the version on display without its results, *Copy with results* includes them. The selection then appears at the top next to the *Variants* button; everything you change applies only to the
   chosen version. *Undo* counts separately for each version. Map and table stay empty until the variant has been calculated.
2. Choose *All variants* under *Variant* on the right and calculate. Anything already calculated with the same settings and up to date is kept.
3. *Difference to* under *Map* shows the difference to another version: red more, blue less, grey hardly any difference. In the table of listening positions it is in
   brackets.
4. *Variants → Maps side by side* shows the versions with a common colour scale and the means of the parameters. It starts with all that have the same,
   up-to-date result; the *Variants* button to the left of the image narrows this down. What is grey must be calculated first.
   *Parameters as table (CSV)* saves the numbers.

- **Renaming, deleting and more** are in the *Variants* menu and under the button of the same name in the toolbar.
- **Fitting to a measurement:** *Variants → Fit to measured reverberation time* changes the absorption coefficients so that the calculation matches the
  measured reverberation time, and creates the result as a variant, see [Fitting materials](kalibrierung.md#in-the-program).
- **No difference:** If the other version does not have the result yet, the map shows its own values and says so below.
- **Same positions:** Differences exist only if the positions are in the same place in both versions. Maps side by side also work with different seating.
- **Small differences:** T30 varies per position (see *Accuracy* below). At single positions a difference of this size does not mean anything yet, the mean over the
  area is more reliable.
- **Switching without a difference map:** Without [fixed limits](#colours-lines-and-target) the colour range follows the respective version. With fixed limits, the same
  colour means the same everywhere.
- The report describes the version on display. A deleted variant does not come back, the program asks first.

## Speech intelligibility with background noise

**For the STI, calculate with at least *Standard*:** In large, reverberant halls the *Preview* shows it up to about 0.03 too good if a listening position is close to a
wall or the floor. At single positions it can be more.

Without further details, the STI shows only the influence of reverberation and echoes and comes out too good for an occupied hall.
*Edit → Speech and background noise …* adds what else matters. The same button is below the map when the STI is on display. A new calculation is not needed.

1. **Background noise at the position:** ideally enter measured levels per octave. Without a measurement, take the NR limit curve from the specification for the
   ventilation; it does not include an audience.
2. **Level of the speech:** as the mean of the positions of a result, at one listening position or at 1 m in front of the loudest loudspeaker. When you change the
   place, the field converts the value, the speech stays equally loud. For the positions you need an up-to-date result with *Reverberation and parameters* or
   *Broadband impulse response*.

- The level at 1 m is stored. If you then move loudspeakers, it stays the same, so the level at the positions changes. The quantity *Speech level* shows it as a map.
- With several variants, the setting can apply to all of them.
- Below the map, in CSV tables and in the report you see what the STI was calculated with. *Undo* does not affect these settings.

What exactly is calculated is described under [Speech intelligibility](publikum.md#speech-intelligibility-with-background-noise).

## Colours, lines and target

The button *Colours, lines and target …* below the map sets how the selected quantity is displayed. This applies to the map in the hall, all images, the report and the
3D model, in all variants of the project.

| Setting | Effect |
| --- | --- |
| Colour scale | For all quantities. The default is Turbo; Turbo and Jet separate fine differences, Blue, Viridis and Cividis are also readable with colour vision deficiency. [Your own scales](#your-own-colour-scales) are in the list too; if one has fixed values, it applies only to this quantity |
| Use for new projects too | Makes the colour scale the default on this computer |
| Adjust steps and range automatically | Default. Chooses the step width for each map so that the values use the whole colour range, see [below](#automatic-colour-steps) |
| Maximum number of steps | Default 20, 2 to 40 are possible |
| Width of one step | Without automatic adjustment, for example 3 dB. The map then shows, from the largest value downwards, at most the number of steps set above |
| Smooth transitions | Colour gradient instead of steps |
| Fixed limits | Without automatic adjustment. The range stays the same, also after changes and when switching variants. *From the maps* chooses limits that suit all variants of this result. At most 40 steps |
| Step of the difference map | Colour step when comparing two variants |
| Contour lines | Lines of equal values, at up to 8 round step limits or at your own values, for example `85; 88` |
| Histogram | Only for images and report, where it is next to the colour scale. It is always visible in the window |
| Target range | *at least*, *at most* or both. Positions outside are hatched, for example all with an STI below 0.5. The share of positions within the target is shown below the map |
| Tolerance band | Colours all positions around a target value uniformly, for example 92 dB, down to 3 dB below and 1 dB above. The *Target* is the *Mean of the map*, the *Median of the map* or a *Fixed value*; mean and median follow each map by themselves. A new band starts with the mean and ±3 dB. The target and the share of positions within the band are shown below the map. If you like, the positions on either side also get one colour each |

Fixed limits, your own contour values, target range and tolerance band of a quantity apply to every third-octave band. For the level, limits for the overall level
therefore usually do not suit a single band. *Defaults* resets everything. The settings are stored in the project file; *Undo* does not affect them.

Contour lines and target range appear in the hall, in the 2D maps and in the report. Difference maps, the image of the 3D view and the 3D model do not show them. Older
versions of the program reject projects with contour lines, target range, histogram or their own number of steps.

Next to each colour step is the share of positions in it, above it mean, smallest and largest value and standard deviation.

### Automatic colour steps

Small differences get narrow steps, large ones wide steps: 0.3 dB if the level varies by 5 dB, 2 dB for 30 dB. The width is always round (1, 1.5, 2, 2.5, 3, 4, 5, 6 or 8
times a power of ten), with at most 20 steps per map, up to 40 if you like. If the difference is not enough for the finest width, there are fewer steps.

- **The same colour does not mean the same in every map.** Even a very evenly covered hall shows light and dark colours. The numbers of the legend are what counts. To
  compare versions or halls, switch off the automatic adjustment and set fixed limits; *Variants → Maps side by side* and the report always use one common scale per
  quantity.
- **Lower limit:** It never gets finer than 0.2 dB for the level, 0.06 dB for C50 and C80, 0.006 s for T30 and 0.003 for the STI. Such fine steps also show the scatter of
  the rays for T30 and C80: a colour change between neighbouring positions does not mean anything yet.
- **Legend:** With more than 12 steps only some of the numbers are shown. Hovering over it gives range and share of each step.
- **Outliers:** The 2 % of positions with the smallest and the 2 % with the largest values do not widen the steps. What lies outside is shown in the legend as “below …” or
  “above …”. Minimum and maximum in the statistics remain the real values.
- **Tolerance band:** Its limits are always step limits too. For this the steps become slightly wider or uneven at the band.
- **Switching off:** The step initially stays as the automatic adjustment chose it for all variants, and can then be changed.
- Difference maps keep their own fixed step. Scales with fixed values do not adapt.

### Your own colour scales

*New …* creates a scale and starts with the colours of the selected one; *Edit …* and *Delete* exist only for your own. The colours apply in one of three ways:

| Colours apply | Meaning |
| --- | --- |
| Evenly across the range of the map | As with the supplied scales, for all quantities |
| At fixed values, smooth in between | For example blue at 80 dB, green at 95 dB, red at 105 dB |
| Steps with fixed limits | For example red up to STI 0.45, yellow up to 0.6, green above |

- **+** adds another colour above one, **−** removes it. *From the map* distributes the values over the range of the map shown.
- They are saved only when you press *OK* in the window *Colours, lines and target*, in the [user database](benutzerdatenbank.md) for all projects. Scales in use are also
  stored in the project.
- A change affects all variants of the open project. Other projects keep their copy. Changing the name while editing creates a second scale.
- If another quantity still needs the scale, it cannot be deleted.

## Detailed analysis

Below the 3D view is the analysis of whatever is selected, in the project tree or with a click in the hall:

| Selected | Diagrams |
| --- | --- |
| Listening position | Frequency response, reverberation time per band, energy-time curve, impulse response, reflectogram |
| Heading *Listening positions* | The same diagrams for all positions, plus the reflection paths of all listening positions in the hall |
| Loudspeaker, line array, sub array | Polar diagram, directivity plot, directivity balloon, reflectogram of this loudspeaker only. The direction can be chosen at the top right: *Horizontal*, *Vertical* or both. What the images show: [Viewing directivity](richtcharakteristik.md) |
| Heading *Loudspeakers* | Reflectogram of all loudspeakers that are switched on |
| Audience area, section plane | Map from above in the quantity and band from the *Map* panel, arrival time |
| Heading *Audience areas* | Joint map, frequency response, reverberation time per band and distribution of all areas, also for all together |
| Result | For listening positions all positions in one diagram (up to 16, selectable), otherwise the map |

- **Follows along:** Direct sound and reflectogram follow every change, also while dragging with the mouse. Reverberation, impulse response and bass range are out of date
  after a change, F5 recalculates them.
- **Reflection paths in the hall:** With the *Reflectogram*, switch on *Paths in the hall*. The 3D view then shows all sound paths of the diagram in the same colours, the
  strongest ones bold and with the same number. Clicking a point in the diagram highlights its path in red and switches the paths on if necessary. Clicking the same point
  again or beside it removes the highlight. If several paths share a point, for example from the left and right loudspeakers, all are highlighted. With the keyboard, the left
  and right arrow keys go through the points, Esc clears the selection. Reflections up to the 2nd order are included, plus diffraction at edges.
- **Relative levels:** The switch *Relative levels* with the *Reflectogram* sets the direct sound to 0 dB. Each reflection then shows how much quieter (−) or louder (+) it is. With
  several loudspeakers, the direct sound that arrives first applies; if the direct sound is blocked, the first arrival. Above the diagram you see which path is 0 dB and its level.
- **Filtering paths:** The *Filters* button with the *Reflectogram* leaves only 1st-order reflections, only those up to a certain time after the first arrival, or only the loudest,
  for example down to 10 dB below the loudest path. This applies in the diagram and in the hall. The button shows how many filters are on; the number of arrivals left out is shown
  above the diagram.
- **Paths of all listening positions:** Click the heading *Listening positions* in the project tree and switch on *Paths in the hall* with the *Reflectogram*. You see the direct
  sound and the four strongest reflections per position; all paths would be too confusing. There is no diagram for this, as it always applies to one position.
- **Reflections of one loudspeaker:** Click the loudspeaker, choose *Reflectogram* and set the listening position next to it. With the heading *Loudspeakers* it is all that are
  switched on.
- **Several areas in one map:** The *Only this area* button above the map adds further areas, with one common colour scale.
  Areas calculated with the same method and the same accuracy are available. Where areas lie above each other, such as the balcony
  above the stalls, the map shows the upper one. Mean and distribution still count both completely.
- **Choosing listening positions:** A diagram shows at most 16 positions; more curves can no longer be told apart. The button above the diagram
  chooses which ones. From the ninth curve on, the colours repeat, then dashed and with hollow markers.
- **Comparing audience areas:** Frequency response and reverberation time show one line per area, the median of the positions, and a pale
  band that contains 80 % of the positions (up to 16 areas). The *Distribution* shows the quantity from the *Map* panel with mean, standard deviation and
  the range without the outermost 5 %, per area and for all together by square metres. For the STI it also gives the mean minus the
  standard deviation, a more cautious value than the mean. The *All areas* button narrows down which areas are included;
  the same choice applies to *Diagrams and images*. Only results with the same method and the same accuracy are compared.
- **Directivity balloon:** Dragging rotates it, the mouse wheel zooms, a double-click resets the view. The third-octave band is at the top right; the view stays when you change
  it, so frequencies are easy to compare. With the keyboard: arrow keys, plus, minus and Home. Front, left and up refer to the loudspeaker itself, not to its aiming in the hall.
- **Zooming and moving:** In diagrams and maps the mouse wheel zooms at the mouse pointer, more finely with Shift. Dragging moves the
  section, a double click or *Show all* shows everything again. With the mouse on the labels of an axis, the mouse wheel changes only that
  axis. *Axes …* or a right click sets start and end as numbers, also wider than usual. Maps keep their scale. When you switch to another
  listening position the section stays, so positions can be compared. With the keyboard: plus, minus, 0 for everything and the arrow keys,
  in the reflectogram only up and down. Polar diagrams have no such axes; there the whole image is enlarged.
- **Reading values:** Move the mouse over the image without pressing a button. Diagrams show the value of every curve
  and mark the nearest one; a ring shows the spot. Maps show value and location, over a number the name of the loudspeaker, and the
  directivity balloon shows direction and level. This also works under *Output → Diagrams and images*.
- **Grey tabs** are not available right now. Clicking one shows the reason and what helps, for example which method is missing.
- **Several results:** At the top right you can choose what the diagram is made from. What is in the map or table comes first.
- **More space:** Drag the border to the 3D view, or pull the panel out by its title bar, for example to a second screen.
- **Hiding it:** *View → Detailed analysis*. The table of listening positions is a tab next to it and can be pulled out in the same way.

To save the images, use *Output → Diagrams and images*.

## Outputting results

Everything is in the *Output* menu. Out-of-date results cannot be output, they have to be recalculated.

| Entry | Content |
| --- | --- |
| Diagrams and images | A window of its own: frequency response, reverberation time, energy-time curve, impulse response, map, 3D view, frequency response, reverberation time and distribution per audience area, variants side by side, difference map, reflectogram, reflection paths in the hall, arrival time, polar diagram, directivity plot, directivity balloon. Save as PNG, SVG or PDF, or pass on through the clipboard. Zooming and axes as in the [detailed analysis](#detailed-analysis); the section shown is saved |
| Wave propagation as an animation | A pulse spreads in a plane of the hall, see [below](#wave-propagation-as-an-animation) |
| Create report (PDF) | Room, loudspeakers, materials, maps and parameters, comparison of the audience areas, in German or English. Created in the background and can be cancelled |
| Table (CSV) | Overview, all values per third-octave band or the frequency response of an impulse response |
| Impulse responses as WAV, SOFA | Needs a result with the method *Broadband impulse response* |
| 3D model (glTF) | The hall with the map currently on display |

Which images are possible depends on the result. Reflectogram, reflection paths, arrival time and directivity need none.

**Resolution:** For PNG images and the clipboard you can choose 150, 300 or 600 dpi. 300 dpi is enough for printing in a report, 600 dpi is for large printouts. In SVG and
PDF, lines and text stay sharp at any size.

### Wave propagation as an animation

*Output → Wave propagation as an animation* shows what the bass does in the hall. All loudspeakers that are switched on emit a short pulse at the same time, with their level, delay, EQ and
polarity. Red is positive pressure, blue negative pressure.

1. **Plane:** *Horizontal at ear height*, lengthwise or crosswise through the middle of the room, or a [section plane](#placing-section-planes) of your own.
2. **Duration:** the suggestion is the time in which sound travels one and a half times through the hall.
3. **Frequencies:** The pulse reaches up to 63, 125 or 250 Hz. Low tones have long waves and are calculated faster.
4. *Calculate*. The film then plays in slow motion, 20 to 160 times slower. The slider takes you to any point in time.
5. *Save as video (GIF)* writes an animated GIF in the chosen slow motion. It plays in the browser and in presentations and usually has a few MB.

- The film shows where the sound goes, but no levels. For these there is the method *Bass range* and the map.
- Quiet waves are coloured more strongly than their pressure suggests, otherwise reflections would hardly be visible.
- Level and directivity of a loudspeaker apply to the whole pulse as at its middle frequency.
- The film does not stay in the project. The room envelope must be closed; listening positions are not needed.

## Mouse in the 3D view

| Mouse | Effect |
| --- | --- |
| Drag left | rotates |
| Drag right, Shift and drag left | moves |
| Drag middle | moves, with Shift it rotates. Can be swapped under [Settings](#settings) |
| Mouse wheel | zooms towards what is under the pointer, up to 0.3 m, or away from it |
| Shift and mouse wheel | the same in small steps, a quarter of the usual ones |
| Click | selects an object. Loudspeakers, listening positions and handles of the selected object can then be dragged with the left button |

With *View from here* at a listening position, the place stays fixed: dragging turns the head, the mouse wheel zooms.

## Settings

*File → Settings* (Ctrl+comma, in the application menu on the Mac). What is set there applies to all projects and remains for the next start:

- **User interface:** German, English or as the operating system (English for other languages). The change applies from the next start. Names in the project, for example of areas
  and listening positions, stay as they are, as do the names of the supplied materials. *Help* opens the manual in the language of the user interface.
- **Report and tables:** German or English for report and tables (CSV); if you do not choose, the same as the user interface. The language can be changed once more in the report
  dialog.
- **Colour scheme:** light, dark or as the operating system.
- **Audience areas, Opacity of the map:** the same choice as *Ear height* in the toolbar. Calculations always use ear height.
- **Roof in the 3D view, Transparent from, Opacity of the roof:** the same choice as *Roof* in the toolbar.
- **Mouse:** whether the middle button moves or rotates in the 3D view and whether turning the mouse wheel forward zooms in or out, see
  [Mouse in the 3D view](#mouse-in-the-3d-view). The direction of the wheel and the small steps with Shift also apply to the plan and the directivity balloon.
- **Graphics card:** *automatic* calculates reverberation and parameters on it from 300 positions on, if the computer has a dedicated card. *always* also uses it for few positions
  and with integrated graphics. *Test graphics card* shows which one was found and whether it calculates correctly. If the variable `AKUFORA_GPU` is set, it takes precedence.

Settings that belong to a view stay there, for example the editing grid under *Build hall*.

## Help

**What does the value mean?** Under *Method* you see what the result tells you, under *Quantity* what the quantity means and which values are usual. The column headings of the table,
the entries of the selection and the parameters of an area show the same when the mouse rests on them. All together:
*Help → Quantities and methods explained* (Shift+F1), there also with pictures of the methods; the window can stay open. Guide values are indications, not limits.

*Help* opens this manual (F1) and the field test in the browser. *Show error report* opens the file with unexpected errors; if one repeats, only the status bar says so. *About Akufora* gives version, calculation core and system
for feedback.

## What works

| Area | Content |
| --- | --- |
| Project (left) | Room, materials, loudspeakers, listening positions, areas, results. The tick mutes a loudspeaker, a folder or all of them, a click on a result displays it |
| Properties (bottom left) | Change values of the selected object or material |
| Toolbar (top) | Open, save, undo, the switch between *Build hall* and *Calculate acoustics*, the *Variants* button with the [selection](#comparing-variants) as soon as there are several, and whatever is often needed in the current mode. The same icons are in the menus and project tree. There a triangle means: material not assigned or object outside the room; a circular arrow: result is out of date |
| Centre | Hall in 3D, see [Mouse in the 3D view](#mouse-in-the-3d-view). *View* sets fixed viewing directions. The window layout is kept for the next start, *View → Reset window layout* restores the original one |
| Calculate (top right) | Choose variant, method, places and accuracy. A running calculation can be cancelled at any time; the bar shows the share of the current step, see below |
| Map (bottom right) | Quantity and third-octave band of the map, with *to band* also a range: as a sum for the level, otherwise as a mean. For the level also the [weighting](#level-with-or-without-a-weighting). Also legend, share of positions per step, mean, range and standard deviation. The mouse shows single values in the hall |
| Detailed analysis (bottom) | Diagrams for the selected object, see [Detailed analysis](#detailed-analysis) |
| Listening positions (bottom, separate tab) | Level, T30, EDT, C50, C80, D50 and STI per listening position. Clicking a row also selects the listening position in the 3D view and in the project; the other way round, its row is marked |

- **Out of date:** If something that enters the calculation changes, the direct sound on display is recalculated automatically. Every other result is then marked “out of date” and
  disappears from map and table. Grid and accuracy do not count.
- **Recalculate:** Right-clicking a result recalculates it with its previous settings, right-clicking *Results* all or only the out-of-date ones. The same is under *Edit*; F5
  recalculates all that are out of date.
- **Switching the map:** All quantities are created during the calculation, in the step *Quantities*. After that the map switches at once. If it does take longer, *is being
  calculated* appears in bold on yellow in the *Map* panel.
- **Results from 0.1.1 and older** do not contain the quantities yet. Akufora adds them once when you first switch the quantity and shows a waiting window in the meantime. For
  impulse responses at very many positions this can take more than a minute. After saving they are part of the project.
- **Not every quantity is always available:** Strength G applies only to a single loudspeaker, the lateral energy fraction LF needs a viewing direction. If something does not fit, the
  reason appears at once in the *Map* panel, without a calculation.
- **Accuracy:** T30 varies with the randomly chosen rays. In the example hall it varies per listening position by up to 0.4 s with 20,000 rays, by about 0.1 s with 100,000 and by
  about 0.06 s with 500,000.
- **Progress:** The step is shown below the bar: *Direct sound*, *Reflections*, *Rays*, *Waves*, *Impulse responses* and *Quantities* with a
  percentage, *Room grid* without. The percentage is the share of the computing work of the step, for direct sound and reflections the
  finished positions. Each step starts again at 0 %. The bar runs through once for the report, for the influence of estimated material
  values and in each pass of fitting the materials. If the hall reverberates longer than estimated, Akufora calculates the rays once more with twice the duration.
- **IACC** appears in the table of listening positions only for impulse responses calculated with version 0.2.1 or later.
- **A dash** in the table means: the value cannot be evaluated at this position.

## What is still missing

Projects prepared in [Python](publikum.md) can be opened, changed and calculated here, the project file is the same. The shape and position of the room surfaces of imported models
cannot be changed, that remains a task for the 3D program.

## Structure

Package `akufora.oberflaeche`, with PySide6 (Qt 6, LGPL-3.0) and VTK (BSD-3-Clause). The start screen is in its own package
`akufora_start`, which only loads Qt and is therefore there at once:

| File | Purpose |
| --- | --- |
| `fenster.py` | main window |
| `bearbeiten.py` | changes to the project without Qt: import, materials, undo |
| `eigenschaften.py`, `filterdialog.py`, `anlagendialog.py`, `farbdialog.py`, `skalendialog.py`, `farben.py`, `sprachdialog.py`, `dialoge.py`, `datenbankdialog.py`, `gehaeusedialog.py`, `flaechenwahl.py` | input fields and dialogs |
| `einstellungen.py`, `merkliste.py` | settings dialog and what the program remembers |
| `sprache.py`, `englisch.py`, `englisch_kern.py` | language of the user interface and English texts. The code contains the German text in `_t("…")`; a test reports missing translations |
| `publikumsbau.py`, `publikumsmodus.py` | drawing audience areas as rectangles and dragging handles, without and with the window |
| `szene.py`, `ansicht3d.py` | 3D scene and its part of the window |
| `karte.py` | colours, legend and table for a result, also as a difference to a variant |
| `rechnung.py` | calculation and report in a separate process so that the window stays responsive |
| `hoerdialog.py` | listening at a position and playback |
| `vorschlagdialog.py` | showing and applying suggestions for delays and aiming |
| `filmfenster.py` | wave propagation as an animation: settings, playback, saving |
| `anpassdialog.py` | entering measured values for fitting the materials, showing the result |
| `ausrichtung.py` | axes, aiming at a point, coverage cones |
| `nachfuehrung.py` | direct sound in short sections and as a preview, in the window's process |
| `details.py`, `detailfeld.py` | detailed analysis: which diagrams exist for the selected object, why there are none right now, and the panel |
| `flaechenknopf.py` | choice of the audience areas and listening positions that the detailed analysis and the images show together |
| `ballonansicht.py` | directivity balloon that can be rotated |
| `ausgabe.py`, `bilder.py` | possible images for a project and the window for them |
| `bildfeld.py` | shows an image; zooming, moving, setting axes |
| `startseite.py`, `hilfe.py` | first steps for an empty project, menu *Help* |
| `erklaerungen.py`, `verfahrensbild.py`, `kenngroessenfenster.py` | texts and pictures on quantities and methods, window for looking them up |
| `warten.py` | shows during imports and opening that work is in progress |
| `wachhalten.py` | keeps the computer awake during a calculation |
| `aufraeumen.py` | Python's garbage collection only in the main thread, otherwise Qt crashes |
| `felder.py`, `meldungen.py` | input fields that do not change unnoticed; errors in understandable words |
| `sicherung.py`, `merkliste.py` | automatic backup; recently opened projects and window layout |
| `besetzung.py` | occupancy of the audience areas: choice, question when creating, note on a bare floor |
| `beispiel.py` | example hall |
