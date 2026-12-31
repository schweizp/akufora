# Richtcharakteristik ansehen

[English version](en/richtcharakteristik.md)

Wie eine Box in welcher Terz abstrahlt, zum Auswählen, Ausrichten und Prüfen importierter Daten.
Benötigt matplotlib: `pip install "akufora[karte]"`.

```python
projekt.zeichne_ballon("Links", "ballon.png")                                # 125, 500, 2000, 8000 Hz
projekt.zeichne_polar("Links", "polar.png", baender_hz=[500, 1000, 2000, 4000])
projekt.zeichne_richtdiagramm("Links", "richtdiagramm.png", richtung="horizontal")

box = lade_sofa("lautsprecher.sofa")                                         # ohne Projekt
zeichne_ballon(box, "ballon.png", box.name)
print(oeffnungswinkel_grad(box, [1000, 4000]))                               # horizontal, vertikal
```

- **Pegel** gelten immer relativ zur Achse der Box. Gain und EQ ändern das Bild deshalb nicht. Die
  Mitte liegt 30 dB darunter, mit `bereich_db=40` tiefer.
- **Ballon:** Länge und Farbe zeigen denselben Wert, in Stufen von 6 dB. `ansicht=(60, 25)` dreht den
  Blick wie bei der [3D-Ansicht](ansicht.md#blickrichtung); vorne ist x, links y.
- **Polardiagramme:** horizontal von oben gesehen, vorne ist oben im Bild; vertikal von rechts gesehen,
  vorne ist rechts. Positive Winkel zeigen nach links und nach oben, wie bei `azimut_grad` und
  `elevation_grad`.
- **Richtdiagramm:** alle Terzen auf einmal, die Frequenz waagrecht, der Winkel senkrecht, der Pegel als Farbe in Stufen von
  6 dB. Die Linie zeigt, wo der Pegel von der Achse aus zum ersten Mal 6 dB tiefer liegt. Wird der Bereich zwischen den
  Linien nach rechts schmaler, bündelt die Box zu hohen Frequenzen hin stärker.
- **Richtung:** `richtung="horizontal"` oder `"vertikal"` zeigt bei Polar- und Richtdiagramm nur diesen Schnitt, sonst stehen
  beide nebeneinander.
- **Öffnungswinkel:** voller Winkel zwischen den Stellen, an denen der Pegel zum ersten Mal 6 dB unter
  dem Achspegel liegt, links plus rechts und oben plus unten. 360° heißt, dass er nie so weit abfällt.
- Bis zu acht Terzen je Bild bei Ballon und Polardiagramm.

## Fehlerhafte Daten erkennen

| Auffälligkeit | Mögliche Ursache |
| --- | --- |
| Unter dem Ballon steht „+13,2 dB bei Azimut 90°“ | Daten sind verdreht: Die Box ist neben der Achse lauter als darauf |
| Links und rechts vertauscht | Azimut zählt in der Datei im Uhrzeigersinn; fällt nur bei unsymmetrischen Boxen auf |
| Kugel auch bei hohen Terzen | Datei enthält keine Richtungen für diese Terzen, es gilt der Randwert (`bereich_hz`) |
| Einzelne Zacken | Messfehler oder zu grobes Messraster |

Der Hinweis erscheint ab 1 dB über dem Achspegel. Bei tiefen Terzen, Dipolen und Line-Arrays kann
das auch echt sein.

## Im Raum

```python
projekt.zeichne_ansicht("saal.png", "Parkett", ballon_hz=4000)
projekt.exportiere_gltf("saal.glb", "Parkett", ballon_hz=4000)
```

Der Ballon ersetzt im Bild die Box und ist wie sie immer sichtbar; im 3D-Modell steht er zusätzlich
am selben Ort und lässt sich ausblenden. Seine Größe richtet sich nach dem Raum: Auf der Achse ist er
ein Zehntel der längsten Raumseite lang. Er zeigt nur die Form der Abstrahlung, nicht, wie weit der
Schall reicht oder welche Box lauter ist.
