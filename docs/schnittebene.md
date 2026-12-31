# Schnittebenen

[English version](en/schnittebene.md)

Eine Schnittebene zeigt den Schalldruckpegel in einer waagrechten oder senkrechten Ebene durch den
ganzen Raum. Im Bassbereich macht sie Raummoden und Auslöschungen zwischen Subwoofern sichtbar.

```python
from akufora import Schnittebene

projekt.schnitte["Ohrhöhe"] = Schnittebene(1.2)                                # waagrecht, z = 1,2 m
projekt.schnitte["Mitte"] = Schnittebene(von_m=(0, 6), bis_m=(20, 6))          # senkrecht, längs
projekt.schnitte["Schräg"] = Schnittebene(von_m=(2, 2.5), bis_m=(18, 11))      # senkrecht, schräg

bass = projekt.berechne("Bass", "wellen", schnitt="Mitte", frequenz_hz=[42.9, 63])
projekt.zeichne_karte("Bass", "bass.png")                                      # Summe 20 bis 250 Hz

# Einzelne Terz (Nummer 5 = 63 Hz) und Sinuston
projekt.zeichne_karte("Bass", "terz.png", bass.daten.terzpegel_db()[:, 5], "Mitte: Terz 63 Hz")
projekt.zeichne_karte("Bass", "ton.png", bass.daten.einzelpegel_db[:, 1], "Mitte: Sinuston 63 Hz",
                      farbskala="turbo", stufenlos=True)
```

## Ebene

- `von_m` und `bis_m` sind zwei Punkte im Grundriss. Die Ebene läuft durch beide und reicht immer von
  Wand zu Wand.
- `raster_m`: größte Zellengröße, voreingestellt 0,25 m. Das reicht bis 250 Hz.
- `abstand_m`: so weit bleiben die Plätze von allen Raumflächen weg, voreingestellt 0. `"energie_zeit_kurve"` und
  `"impulsantwort"` brauchen einen `radius_m`, der kleiner ist als dieser Abstand; im Fenster sind 0,2 m voreingestellt.
- Verschieben heißt neu rechnen: Mit einer neuen Ebene ist das alte Ergebnis veraltet.
- Alle Verfahren sind möglich, zum Beispiel `"direktschall"`, um die Abdeckung im Längsschnitt zu
  sehen.

## Verfahren `wellen`

Wellenbasierte Rechnung (FDTD) bis 250 Hz, auch für Publikumsflächen und einzelne Hörplätze. Der Raum
muss geschlossen sein.

- **Terz oder Einzelfrequenz:** Ein Terzband mittelt über mehrere Moden und wirkt glatter. Einzelne
  Moden und Auslöschungen zeigt erst ein Sinuston (`frequenz_hz`, höchstens 280 Hz). Er hat den Pegel,
  den die Quelle in seinem Terzband hat.
- **Dauer:** Alle Lautsprecher rechnen gemeinsam, ihre Zahl spielt kaum eine Rolle. Nur bei Signalen, die
  dafür zu lang werden, bekommt jeder eine eigene Rechnung
  ([Einzelheiten](validierung.md#mehrere-lautsprecher-in-einem-lauf)). In einem Saal mit 11.500 m³
  dauert eine Rechnung auf einem i5-13500 rund 1 bis 2 Minuten je Sekunde
  Schall, siehe [Rechenzeit](validierung.md#rechenzeit-und-speicherbedarf-der-fdtd).
  Die Größe der Ebene spielt kaum eine Rolle.
- `f_max_hz=125` rechnet deutlich schneller und reicht für die meisten Subwoofer. Beispiel mit
  1.440 m³ und 1 s Schall: 2 s statt 9 s.
- `dauer_s`: ohne Angabe die Nachhallzeit nach Sabine, höchstens 5 s. Kürzer rechnen verbreitert schmale
  Resonanzen.
- Punkte, die in keiner freien Gitterzelle liegen (sehr nahe an schrägen Wänden), bleiben ohne Wert.

## Karte

Es gilt alles aus [Publikumsflächen und Karten](publikum.md#karte), auch Isolinien, Toleranzband und
Differenzkarten zwischen Varianten. Unterschiede:

- Ohne Angabe zeigt die Karte beim Verfahren `wellen` den unbewerteten Summenpegel.
- Die Farbskala endet oben beim 98-%-Wert. Sonst würden die hohen Pegel dicht vor den Lautsprechern den
  Rest einfarbig machen.
- Quellen mehr als 0,5 m neben der Ebene sind helle Kreise, Quellen in der Ebene schwarze Punkte.
- Senkrechte Ebenen längs x oder y sind mit der Raumkoordinate beschriftet, schräge mit der Strecke ab
  `von_m`.

## Animation der Wellenausbreitung

```python
from akufora.wellenfilm import speichere_gif

film = projekt.berechne_wellenfilm("Mitte", dauer_s=0.15, f_max_hz=250)
speichere_gif(film, "ausbreitung.gif", tempo=40)      # 40-mal langsamer
```

Alle aktiven Quellen geben zugleich einen kurzen Impuls ab. `film.druck_pa` enthält den Schalldruck in Pa je Bild und Rasterpunkt,
`film.zeit_s` die Zeit nach dem Impuls. Was der Film zeigt und was nicht, steht in der
[Anleitung zum Fenster](oberflaeche.md#wellenausbreitung-als-animation).
