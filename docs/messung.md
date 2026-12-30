# Einen Saal für den Vergleich mit der Simulation messen

[English version](en/messung.md)

Für Techniker, die einen Saal messen, damit wir die Simulation daran prüfen können. Schwerpunkt ist der
Bass (50 bis 160 Hz), weil die Simulation dort bisher am weitesten von Messungen abweicht. Welche Angaben
wie stark wirken, haben wir an einem Seminarraum (146 m³) und einem gerechneten Saal (1.500 m³)
durchgespielt ([Einzelheiten](validierung.md#welche-eingangsdaten-im-bass-zählen)).

**Stand Dezember 2026:** Eigene Messungen sind vorerst nicht vorgesehen, weil die Messausrüstung fehlt. Wir
prüfen mit veröffentlichten Messdaten. Diese Anleitung gilt, sobald jemand eine Ausrüstung hat oder leiht.
Maße, Oberflächen und Fotos lassen sich auch ohne sie aufnehmen und helfen bei jedem Saalmodell.

## Worauf es ankommt

| Rang | Angabe | So genau | Warum |
| --- | --- | --- | --- |
| 1 | Oberflächen: Material, Aufbau, Fläche | so vollständig wie möglich | Ist die gesamte Absorption um 10 % falsch, ist die Nachhallzeit es auch um rund 9 % |
| 2 | Höhe und Ort der Mikrofone und Lautsprecher | auf 2 bis 3 cm | 10 cm Fehler ändern den Pegel einer Terz an einem Platz typisch um 0,3 bis 1 dB, 25 cm um 0,6 bis 2,4 dB |
| 3 | Raummaße | auf 5 cm, kleine Räume auf 2 cm | 1 % Fehler verschiebt Raummoden, die Nachhallzeit ändert sich um 4 bis 7 % je Terz |
| 4 | Lufttemperatur | auf 1 °C | 3 °C ändern die Nachhallzeit um rund 2 % |

Die Genauigkeiten in der dritten Spalte sind daraus abgeschätzt.

## Vor Ort aufnehmen

**Oberflächen**
- Jede größere Fläche mit Material, Maßen und Foto. Besonders wichtig sind große Flächen, die tiefe Töne
  schlucken: Holzverkleidungen, abgehängte Decken, Gipskarton, Fenster, hohle Bühnen, Bestuhlung.
- Bei Platten vor einem Hohlraum: Plattendicke, Tiefe des Hohlraums, Dämmung darin.
- Zustand am Messtag: Vorhänge offen oder zu, Türen, Bestuhlung, Anzahl Personen.

**Maße**
- Länge, Breite und Höhe an mehreren Stellen mit dem Laser, dazu Bühne, Rang, Nischen und Schrägen.
- Nicht allein auf Pläne verlassen: Gebaut wird oft anders.

**Lautsprecher und Mikrofone**
- Ort jeweils von zwei Wänden und vom Boden aus messen. Auch die Höhe notieren.
- Beim Lautsprecher den Bezugspunkt nennen (etwa Mitte des Tieftöners), dazu Typ, Ausrichtung, EQ, Delay
  und Weiche.
- Jede Aufstellung fotografieren.

**Messung**
- Mindestens 2 Lautsprecherorte und 5 Mikrofonorte, jede Kombination einmal. So ist auch BRAS aufgebaut,
  die Messreihe, mit der wir bisher vergleichen.
- Subwoofer verwenden und laut genug messen: Bei BRAS reichte der Abstand zum Raumgeräusch unter
  50 Hz nicht.
- Impulsantworten als WAV speichern, unbearbeitet und nicht normiert.
- Temperatur und Luftfeuchte zu Beginn und am Ende.

## Nachhall ohne Messausrüstung

Für die [Anpassung der Materialien](kalibrierung.md) reicht oft ein platzender Luftballon und ein Aufnahmegerät:

- **Laut und einzeln:** großen Ballon prall aufblasen, je Aufnahme einmal platzen lassen. Gehörschutz tragen.
- **Ruhe:** Lüftung aus, Türen zu. Nach dem Knall still bleiben, bis nichts mehr zu hören ist, und noch 2 Sekunden warten.
- **Aufnahme:** als WAV, ohne automatische Pegelregelung, ohne Rauschunterdrückung und ohne Übersteuern. Das Gerät mindestens
  einige Meter vom Ballon entfernt.
- **Mehrere Orte:** mindestens 3 bis 5 Aufnahmen mit anderem Platz für Ballon oder Gerät. Akufora mittelt sie.

Was eine Aufnahme nicht hergibt, lässt Akufora leer. Klatschen reicht erst ab etwa 400 Hz. An echten Impulsantworten von drei
Räumen nachgebildet, traf der Ballon die Nachhallzeit ab 125 Hz auf 4 % genau, wenn er 60 dB über dem Grundgeräusch lag; bei 45 dB
blieben die meisten Terzen leer ([Einzelheiten](validierung.md#nachhallzeit-aus-einem-knall)). Mit echten Ballons ist das noch
nicht geprüft.

## Zwei Zustände messen

Wenn es geht, den Saal zweimal messen und nur eine Sache ändern, etwa alle Vorhänge auf und dann zu. Mit
der ersten Messung lassen sich die unsicheren Absorptionsgrade anpassen, mit der zweiten prüfen wir, ob
die Simulation die Änderung richtig vorhersagt. Mit nur einer Messung geht das nicht unabhängig.
