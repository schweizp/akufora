# Field test for the technicians' team

[Deutsche Fassung](../praxistest.md)

You check whether Akufora is fit for everyday use: does it run on your computers, can you manage without help, and do the results
match halls you know? Parts 1 and 2 together take about three quarters of an hour, part 3 longer depending on the hall. Even an
abandoned test helps if you tell us what stopped you.

**Already tested an earlier version?** Then steps 36 to 43 of part 2 are enough, they are new in 0.2.1. If you skipped 0.2.0, add 29
to 35, for 0.1.2 also 22 to 28 and for 0.1.1 also 17 to 21. First simply install 0.2.1 over the old version. Projects and imported data are kept.
Everything else that has changed is in the [list of changes](../../CHANGELOG.en.md).

**On the Mac, please stop using 0.1.2:** that version can crash there, newer ones do not.

**Do not pass projects back and forth between versions:** 0.2.1 opens projects from all earlier versions. The reverse does not
always work. If several of you are testing, everyone should have 0.2.1.

**The program appears in the wrong language?** It follows the language of the computer. To change it: *File → Settings*, choose
*English* under *User interface* and restart Akufora. If it appears in German, the menu is called *Datei → Einstellungen* and the
field *Oberfläche*. These instructions use the English names.

**Do not use it for decisions yet:** Akufora is a prototype. Do not plan a system with it without checking the results in another way.
The program does not calculate loads and statics.

## 1. Installing

| Computer | Package |
| --- | --- |
| Windows | `Akufora-0.2.1-Windows.msi` |
| Mac with M1 or newer, from macOS 15 | `Akufora-0.2.1-macOS-Apple-Silicon.dmg` |
| Mac with Intel processor, from macOS 15 | `Akufora-0.2.1-macOS-Intel.dmg` |
| Ubuntu from 22.04, Debian from 12, Linux Mint | `Akufora-0.2.1-Linux.deb` |
| Other Linux | `Akufora-0.2.1-Linux.tar.gz` |

Windows and macOS show a warning at the first start because the packages are not signed. What to do then is described under
[Installation](installation.md).

The [packages](https://github.com/schweizp/akufora/releases/tag/v0.2.1) are on GitHub. *Help → About Akufora* shows which version is
running.

**Additional data:** With the package you receive four ZIP files, not through GitHub but directly. If you have
already imported them for 0.2.0, you do not need them again. You do not need them for the
example hall, only for part 3. **Unpacking is no longer necessary:** *Database → Import loudspeakers and/or materials from ZIP files*,
once per computer. After that they are available in every project.

| File | Content |
| --- | --- |
| `Akufora-Herstellermaterialien.zip` | Absorption coefficients of 1,798 products, as of 2012 at the latest |
| `Akufora-Lautsprecherdaten.zip` | Measured data of one studio monitor and several PA loudspeakers |
| `Akufora-Lautsprechersammlung.zip` | PA loudspeakers sorted by manufacturer, about 1,500 files. The import takes a few minutes and needs about 2 GB |
| `Akufora-Lautsprechergehaeuse.zip` | Dimensions and 3D models of about 1,680 loudspeakers for the 3D view. Import them after the loudspeakers |

- **Which of the two loudspeaker files?** The small one is enough for trying things out. The collection is worthwhile if you want to
  calculate with your own loudspeakers in part 3.
- **Before calculating,** read `Zuerst lesen.txt` in the ZIP file (German): the level applies to 2.83 V and not to the maximum level, and
  the manufacturer's filters are usually already included.

The manufacturer materials, the PA loudspeaker data and the enclosures are intended for this test only. Please do not pass them on or publish them.

## 2. Example hall

On the Mac, use Cmd instead of Ctrl.

**Calculating**

1. *File → Load example hall*. A hall with stage, balcony and two loudspeakers appears in the middle.
2. On the right choose *Method: Reverberation and parameters*, *Places: Listening positions* and *Accuracy: Standard*, then *Calculate*.
3. Compare the table at the bottom with these values:

| Listening position | Level | T30 | C80 | STI |
| --- | --- | --- | --- | --- |
| Row 3 | 100.6 dB(A) | 1.88 s | 2.0 dB | 0.58 |
| Centre | 100.3 dB(A) | 2.06 s | 2.1 dB | 0.56 |
| Below the balcony | 99.6 dB(A) | 2.15 s | 1.9 dB | 0.56 |

Small deviations are fine. Get in touch if they exceed 0.5 dB, 0.2 s or 0.02 for the STI. The values apply to *Standard (100,000 rays)*.
If a different number is shown there, the package lacks the fast calculation core: please report it.

**Map and 3D view**

4. Calculate *Method: Direct sound* with *Places: All audience areas*. The mean level should be 92.1 dB.
5. Rotate the hall with the left mouse button and zoom in with the mouse wheel (works from 0.2.1). Move it with
   the right mouse button. **Does it run smoothly?**
6. Move the mouse over the map: value and location appear next to it.
7. Click a loudspeaker, then drag it. The map should follow immediately. Then *Edit → Undo*.

**Comparing and output**

8. *Variants → New variant*. Click the *Curtain* on the left under *Materials* and assign a different material to it.
9. Calculate *Reverberation and parameters* for the *Listening positions* with *All variants* chosen under *Variant*. Under *Map*, choose the
   other version at *Difference to*: the table shows the difference in brackets.
10. *Output → Create report (PDF)*. Could you hand this report to a customer as it is?

**Saving and backup**

11. Save the project. The bottom of the window shows where. Quit Akufora and reopen the file with a double-click.
12. Move a loudspeaker, **do not save**, wait a good two minutes and then force Akufora to quit: on Windows in Task Manager, on the Mac
    with Cmd+Option+Esc, on Linux with `pkill -9 -i akufora`. At the next start choose *Restore*. **Is the loudspeaker in its new
    place?** Please try this only with the example hall.

**Input and display**

13. For a loudspeaker, enter the height `z` once as `5,5` and once as `5.5`. Both should give 5.50 m.
14. Calculate *Reverberation and parameters* again: the bar shows the percentage for *Rays*.
15. Without a mouse: use the Tab key to go from the project tree through *Properties* to the *Calculate* button. **Can you always see where
    you are?**
16. If you use a **dark colour scheme** or **enlarged text**: is everything readable and nothing cut off? Pay special attention to the tick
    at *Recalculate immediately after changes*, which appears on the right after the direct sound.

**New in 0.1.1**

17. Click a loudspeaker on the left with the **right mouse button**, *Copy*, then *Insert* on the heading *Loudspeakers*. The new one stands
    1 m beside it. Then *Edit → Undo*.
18. On the left under *Room*, double-click the line *Air* and enter 30 °C. Existing results are then “out of date”, F5 recalculates them.
19. *Insert → Section plane, horizontal*. It is visible in the hall and can be moved by its handle with the mouse.
20. Calculate *Places: All places* with *Method: Direct sound*. Everything is calculated one after the other.
21. Read the explanations under *Quantity* and *Method*. **Would someone who does not work with acoustics every day understand them?**

**New in 0.1.2: building a hall**

22. *File → New*, then *Build hall* in the toolbar at the top. Click the hall on the left and enter length, width and height under
    *Properties*.
23. *Add part → Balcony* and click the rear wall, then add a *Stage*. Make both larger and smaller by dragging the cubes with the mouse.
    **Can you manage without instructions?**
24. Click the hall and tick *free, with individual corners*. In the *Floor plan* on the right, double-clicking a wall inserts a corner. Two
    new corners and a little dragging turn the rectangle into an L.
    If you have a 2D plan as DXF, also try *File → Floor plan from DXF*.
25. *Calculate acoustics* at the top, then *Insert → Audience area as rectangle* and click two corners on the floor. Then move and enlarge
    the area with the mouse.

**New in 0.1.2: settings, graphics card, listening**

26. *File → Settings → Test graphics card* (in the application menu on the Mac). **Please copy the message word for word into your
    feedback,** even if no card is found. So far only an NVIDIA card on Windows has been tried; AMD, Apple and Linux are therefore
    especially important.
27. Load the example hall, choose *Method: Reverberation and parameters*, *Places: Parquet* and *Grid: 0.5 m*, and calculate. The duration
    is then shown at the bottom of the window. Next, under *Settings* at *For calculations*, choose *do not use for calculations* and
    calculate again. **Note both times.** With a GTX 1060 it is about 8 instead of 22 seconds. Then set it back to *automatic*.
28. Calculate *Method: Broadband impulse response* for the *Listening positions*, then *Output → Listen at a position*. Put on headphones and
    **start quietly**. Does it sound like such a hall?

**New in 0.2.0**

29. In the example hall, calculate *Method: Broadband impulse response* for the *Listening positions* if you have not done so yet,
    then click a listening position. *Detailed analysis* appears below the 3D view. Choose *Reflectogram* there, switch on *Paths in
    the hall* and click a point in the diagram. **Can you tell which wall the sound comes from?**
30. Click a loudspeaker, choose *Directivity balloon* in the detailed analysis and rotate it with the mouse.
31. Switch on *Ear height* and *Roof* in the toolbar and change the fields next to them. **Which do you prefer: maps on the floor or at
    ear height?** We will set the default accordingly.
32. Click an audience area and set *Occupancy* under *Properties* to *Empty rows of chairs*. Calculate *Reverberation and parameters*
    again and compare with the table above. Then *Edit → Undo*.
33. *Variants → Fit to measured reverberation time*. To try it out, enter 1.8 s for each band from 125 Hz to 4 kHz. This takes about
    a minute. It creates a new variant, the previous state is kept. If you have a recording from a hall, for example of a bursting
    balloon, try *From recording (WAV)*.
34. *File → Copy to pass on*, choosing *Without calculation results*. Open the copy and select *Start outstanding calculations* in the
    project tree.
35. If you have imported loudspeakers and enclosures: *Insert → Loudspeaker*, then under *Properties* choose one of your models with
    *Choose from database*. **Does it stand in the hall at the right size and in the right direction?**

**New in 0.2.1**

36. In the 3D view, zoom in close to a loudspeaker with the mouse wheel, move with the right mouse button, then go close to a wall.
    With the Shift key held it goes in finer steps. **Can you get everywhere, also with a trackpad?**
37. Move the border between *Project* and the 3D view with the mouse, also the one below *Project*. **Especially important on the Mac:**
    this did not work well in earlier versions.
38. Click a listening position and move the mouse over the diagram of the detailed analysis: the values appear next to it. Zoom in with the
    mouse wheel, a double click shows everything again.
39. Use *Insert → New folder for loudspeakers* to create a folder, and switch it off and on with
    its tick.
40. *Variants* in the toolbar at the top: copy the current variant with results and switch between the two.
    **Is it always clear which variant you are looking at?**
41. Click the heading *Audience areas* on the left. If the areas have been calculated, they appear together below, in a diagram and in
    one map.
42. Calculate and play *Output → Wave propagation as an animation* for one plane.
43. Click a loudspeaker and choose the *Directivity plot* in the detailed analysis. **Is it understandable?**

Do not test the menu items for the web platform under *File* yet, its server is not in operation.

## 3. A hall you know

The most useful hall is one with measured values, such as a reverberation time or levels from the last system tuning. Otherwise your
experience counts.

1. **Write down your expectation first,** before you calculate: how reverberant is the hall, where is it too quiet, where hard to
   understand? Otherwise it is easy to adapt your memory to the result.
2. **Room:** import a 3D model or use *File → Build hall*, also with a floor plan from a DXF drawing. On the left the hull must be shown as
   *closed*.
3. **Materials:** assign one to each layer. They have the greatest influence on the reverberation time. Note where you had to guess. After
   importing the manufacturer materials (see part 1), the search also finds manufacturers and product names.
4. **Loudspeakers:** after the import, look for your model under *Properties* with *Choose from database*. Your own data can be SOFA or CSV,
   systems from EASE Focus XLD. Akufora cannot read GLL or CLF files. Without measured data, take a simple pattern and say so in
   your feedback.
   - **Line arrays:** *Insert → Line array* and use the data of the single element.
   - **Level:** adapt it to your operation with the *Gain*. Reverberation time, C80 and the differences between positions do not depend on
     it, the absolute level does.
5. **Calculate** and compare with your expectation or measurement.

**How accurate Akufora is so far:** Compared with three measured rooms, the reverberation time from 500 Hz on was off by about 15 % on
average when the materials had not been fitted to the measurement. Below 250 Hz the errors are larger. More under
[Validation](../validierung.md) (German). The [user interface manual](oberflaeche.md) explains individual steps.

## 4. Feedback

Copy, fill in and send it to the person who gave you the package. Gaps are no problem.

```
Name, date:
Operating system and version:
Processor, graphics card:
Package (file name):

INSTALLATION AND EXAMPLE HALL
Installed without help?                   yes / no, because:
Table as in the instructions?             yes / no, values:
Rotating and zooming                      smooth / jerky / unusable
Map follows while dragging                at once / delayed / not at all
Double-click opens the project?           yes / no
Backup after forced quit                  complete / incomplete / none
Comma and point both work?                yes / no
Tab key: position recognisable?           yes / no, unclear at:
Colour scheme light / dark, text size:
Ticks and warnings easy to read?          yes / no, poor at:
Report usable for customers?              yes / no, missing:
Copying and inserting                     as expected / no, because:
Moving a section plane with the mouse     good / awkward / does not work
Explanations understandable?              yes / no, unclear at:
Import of the ZIP files                   worked / error, duration:

NEW IN 0.1.2
Built a hall without instructions?        yes / no, got stuck at:
Free floor plan, DXF plan                 good / awkward / does not work
Audience area as rectangle                good / awkward / does not work
Test graphics card reports:
Duration Parquet 0.5 m                    with card:        without card:
Listening at a position                   plausible / no, because:
Language of the user interface            German / English, unclear words:

NEW IN 0.2.0
Detailed analysis and paths in the hall   helpful / unclear, because:
Rotating the directivity balloon          smooth / jerky / does not work
Maps preferably                           on the floor / at ear height
Transparent roof                          helpful / no, because:
Occupancy understandable?                 yes / no, unclear:
Fitting to measured values                worked / error, values from:
Copy without results, recalculating       worked / error:
Loudspeakers at real size                 correct / wrong for:

NEW IN 0.2.1
Zooming and moving                        good / gets stuck at:
Resizing the panels of the window         works / does not work
Installation window on the Mac            picture with arrow visible / not
Values under the mouse                    helpful / in the way at:
Folders for loudspeakers                  helpful / unclear at:
Variants in the toolbar                   clear / mixed up at:
Animation of the waves                    smooth / jerky / error
Directivity plot understandable?          yes / no, unclear:

YOUR OWN HALL
Hall, approximate volume:
Compared with                             measurement / experience
Reverberation time expected / Akufora:
Level expected / Akufora:
Speech intelligibility plausible?
Loudspeaker data used (file name):
Where did you have to guess (material, loudspeaker)?
Time needed to set it up:

OVERALL
Where did you get stuck?
What is missing for you to use it every day?
What does your current program do better?
```

**If there is an error,** please add: what you did last, a screenshot and, if present, the file `fehlerbericht.txt`:

- **Windows:** `%LOCALAPPDATA%\akufora`
- **macOS:** `~/Library/Application Support/akufora`
- **Linux:** `~/.local/share/akufora`

**Confidential material:** The project is public on GitHub. So do not post hall plans, customers' project files or manufacturers'
loudspeaker data there; send them directly instead.
