# 3D-Modell exportieren (glTF)

[English version](en/export-gltf.md)

Der Saal mit Karten und Lautsprechern als eine Datei zum Drehen und Zoomen. Das Format glTF 2.0
(`.glb`) ist offen; viele 3D-Programme öffnen es, zum Beispiel Blender. Benötigt matplotlib:
`pip install "akufora[karte]"`.

```python
projekt.exportiere_gltf("saal.glb", ["Parkett", "Rang"])
projekt.exportiere_gltf("anlage.glb", ziellinien=True)          # ohne Karte
projekt.exportiere_gltf("c80.glb", "Nachhall", "c80", band_hz=1000)
```

Ergebnisse, Farben, `ohne` und `ziellinien` funktionieren wie bei der [3D-Ansicht](ansicht.md).
Hörplätze sind ohne Angabe dabei, `plaetze=False` lässt sie weg. Mit `wege=…` kommen
[Reflexionswege](ansicht.md#reflexionswege) hinzu, mit `ballon_hz=4000` die
[Abstrahlung der Boxen](richtcharakteristik.md#im-raum).

| Objekt in der Datei | Name | Inhalt |
| --- | --- | --- |
| Raum | je Material dessen Name | nur von innen sichtbar: von außen blickt man durch Decke und vordere Wände |
| Raumkanten | `Raumkanten` | Linien |
| Karte | Publikumsfläche oder Schnittebene | jede Rasterzelle in der Farbe der 2D-Karte, unabhängig vom Licht |
| Lautsprecher | wie im Projekt | [Gehäuse](import-lautsprecher.md#gehäuse-und-3d-modelle) in echter Größe, sonst ein Trichter als Symbol; Pfeil in Abstrahlrichtung |
| Hörplatz | wie im Projekt | kleiner orangefarbener Körper |
| Ballon | `Ballon Links` | Abstrahlung in einer Terz, einfarbig |
| Reflexionsweg | `Weg 2: Decke + Boden, 15,1 ms, 76,9 dB(A)` | dünne Stäbe, ein Objekt je Nummer, einzeln abschaltbar |
| Legende | `Legende` | Tafel neben dem Raum, von beiden Seiten lesbar |

- **Materialien ausblenden:** In Programmen mit Objektliste lässt sich jedes Material einzeln
  abschalten, etwa eine abgehängte Decke. Oder schon beim Export mit `ohne=["Deckensegel"]`.
- **Namen** von Lautsprechern und Plätzen stehen nur in der Objektliste, nicht als Schrift im Modell.
- **Maße** in m, nach glTF-Regel mit y nach oben: x bleibt x, unser z wird y, unser y wird −z.
- Karten liegen 3 cm über dem Boden, damit sich beide Flächen nicht überdecken.
- Manche Betrachter zeigen Wände trotzdem von beiden Seiten. Dann die Decke mit `ohne` weglassen.

Die Datei enthält Raumgeometrie, Materialnamen, Orte der Lautsprecher und Farben, aber keine
Messdaten von Herstellern. Geladene 3D-Modelle von Lautsprechern sind enthalten. Betrachter im Internet laden sie unter Umständen auf fremde Server hoch.

Für die Web-Plattform stehen Titel, Einheit und Stufengrenzen in `scenes[0].extras`.

Ohne Projekt: `speichere_gltf(raum, pfad, titel, [(flaeche, werte)], quellen)`.
