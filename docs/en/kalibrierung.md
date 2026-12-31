# Fitting materials to a measured reverberation time

[Deutsche Fassung](../kalibrierung.md)

Absorption coefficients from tables are uncertain, especially in the bass. If there is a measured reverberation time for a hall, the calibration adjusts the absorption coefficients so that the simulation matches it. After
that, alterations and other loudspeakers can be assessed on this basis.

## In the program

From version 0.2.0: *Variants → Fit to measured reverberation time*.

1. **Hall as during the measurement:** Set seating, curtains and people in the model the way they were then. Place a loudspeaker and the
   listening positions roughly where the sound source and the microphones stood.
2. **Enter the measured values** per octave or third octave, T20 or T30. Leave empty what was not measured. Or read them with *From recording
   (WAV)* from impulse responses or a [bursting balloon](messung.md#reverberation-without-measuring-equipment).
3. **Choose the materials:** untick those whose values are known to be right.
4. **Calculate.** The bass up to 200 Hz is calculated accurately with waves or faster with rays. The run is shown at the top right with pass and
   progress, and can be cancelled there.
5. **Check the result:** measured, previous and new reverberation time, plus the absorption coefficients before and after. Akufora names
   bands that were not reached and materials that changed conspicuously. *Keep as variant* creates a new variant; the previous state
   stays.

The measured values stay in the project and are there again next time. As the measurement source, Akufora uses a source that is equally loud in
all directions, not the chosen loudspeaker; only its location counts.

## With Python

```python
neu, stand = projekt.kalibriert("Stadthalle kalibriert", {
    63: 2.4, 125: 1.9, 250: 1.6, 500: 1.5, 1000: 1.4, 2000: 1.3, 4000: 1.1,
})
print(stand.abweichung_prozent())             # remainder per band
print(stand.materialien["Holz"].absorptionsgrad)
neu.speichere("stadthalle-kalibriert.akufora")
```

- **Measured values:** T20 or T30 in s per third-octave centre frequency. Missing bands take the factor of the nearest measured one. The sources and listening positions of the project should be roughly where the measurement
  was made.
- **Calculation:** Bands up to 200 Hz are calculated with the wave calculation (FDTD), those above with ray tracing. Both are repeated up to six times (`runden=6`, ten times in the program); a large hall takes
  correspondingly long. The example hall with 3,000 m³ takes about one and a half minutes with the wave calculation, and only a few seconds with rays.
- **Flutter echoes:** Between hard parallel walls, more absorption on the ceiling can even lengthen the reverberation time. If the fitting makes no
  progress, it therefore calculates each material once on its own (*Influence of the materials*).
- **`anpassen=["Vorhang", "Holz"]`** restricts the fitting to uncertain materials. Well-known ones, such as concrete, should stay fixed.
- **`spielraum=1.5`:** factor by which the initial values may typically be wrong. The larger it is, the further the values may move.
- The source of a material from the database is kept and gets the addition “an Messung angepasst” (fitted to measurement).

## Absorption coefficients that already come from a measurement

Do not use absorption coefficients calculated back with Sabine or Eyring unchanged for the bass: the wave calculation then reverberates too long, by 20 % on average in the seminar room CR2. It is better to enter the measured
reverberation time itself and have the materials fitted here
([Validation](../validierung.md#lassen-sich-absorptionsgrade-aus-der-nachhallzeit-für-den-bass-umrechnen), German).

## Several states

A measurement determines only the absorption of the whole hall, not which surface absorbs how much. With a single measurement, all materials therefore change a little. For alterations this is uncertain. With several states of
the same hall, for example curtain open and closed, materials can be separated:

```python
from akufora import kalibriere

stand = kalibriere([(raum_offen, t_offen), (raum_zu, t_zu)], quellen, punkte)   # t: 28 third-octave bands, nan = missing
umbau = stand.auf(raum_mit_halbem_vorhang)
```

Materials with the same name count as the same in all states. Two calculations at a time run together automatically, with `pool=ProcessPoolExecutor()` as many states as the pool has processes.

## Limits

- The reverberation time used for fitting is no longer evidence of the accuracy of the simulation.
- The fitting also compensates for errors that have nothing to do with the material: wrong dimensions, missing fixtures, wrong scattering coefficient. Values that are not credible for the material point to this.
- In rooms with a flutter echo, the calculated reverberation time still varies from run to run (`seed`), by about 10 % in the example hall with hard side walls. More `strahlen` help.
- Absorption coefficients stay between 0.005 and 0.95. If the measurement cannot be reached with this, `abweichung_prozent()` shows the remainder.
- The prediction for other states has been tested with the measurement room Arni, see [Validation](../validierung.md#kalibrierung-und-vorhersage-messraum-arni) (German).
