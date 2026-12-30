# Measuring a hall for comparison with the simulation

[Deutsche Fassung](../messung.md)

For technicians who measure a hall so that we can check the simulation against it. The focus is on the bass (50 to 160 Hz), because that is where the simulation has deviated most from measurements so far. We have tried out how
strongly each piece of information matters with a seminar room (146 m³) and a calculated hall (1,500 m³) ([details](../validierung.md#welche-eingangsdaten-im-bass-zählen), German).

**As of December 2026:** We do not plan measurements of our own for now because we lack the measuring equipment. We test with published measurement data. These instructions apply as soon as someone has or borrows equipment.
Dimensions, surfaces and photos can be recorded without it and help with every hall model.

## What matters

| Rank | Information | How accurate | Why |
| --- | --- | --- | --- |
| 1 | Surfaces: material, structure, area | as complete as possible | If the total absorption is wrong by 10 %, so is the reverberation time by about 9 % |
| 2 | Height and location of microphones and loudspeakers | to 2 to 3 cm | An error of 10 cm typically changes the level of a third-octave band at a position by 0.3 to 1 dB, 25 cm by 0.6 to 2.4 dB |
| 3 | Room dimensions | to 5 cm, small rooms to 2 cm | An error of 1 % shifts room modes, the reverberation time changes by 4 to 7 % per band |
| 4 | Air temperature | to 1 °C | 3 °C change the reverberation time by about 2 % |

The accuracies in the third column are estimated from this.

## Recording on site

**Surfaces**
- Every larger surface with material, dimensions and photo. Large surfaces that absorb low frequencies are especially important: wood panelling, suspended ceilings, plasterboard, windows, hollow stages, seating.
- For panels in front of a cavity: panel thickness, depth of the cavity, insulation in it.
- State on the day of the measurement: curtains open or closed, doors, seating, number of people.

**Dimensions**
- Length, width and height at several points with the laser, plus stage, balcony, niches and slopes.
- Do not rely on plans alone: buildings often differ from them.

**Loudspeakers and microphones**
- Measure each location from two walls and from the floor. Note the height as well.
- For the loudspeaker, state the reference point (for example the centre of the woofer), plus type, aiming, EQ, delay and crossover.
- Photograph each set-up.

**Measurement**
- At least 2 loudspeaker locations and 5 microphone locations, each combination once. BRAS, the measurement series we have compared with so far, is set up in the same way.
- Use a subwoofer and measure loudly enough: in BRAS the distance to the room noise below 50 Hz was not sufficient.
- Save impulse responses as WAV, unprocessed and not normalised.
- Temperature and humidity at the beginning and end.

## Measuring two states

If possible, measure the hall twice and change only one thing, for example all curtains open and then closed. With the first measurement the uncertain absorption coefficients can be fitted, with the second we check whether the
simulation predicts the change correctly. With only one measurement this cannot be done independently.
