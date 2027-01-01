# Publikumsflächen und Karten

[English version](en/publikum.md)

Eine Publikumsfläche ist ein ebenes Stück Boden, waagrecht oder ansteigend. Das Programm verteilt
darauf ein Raster aus Hörplätzen in Ohrhöhe. Daraus entstehen Karten und Statistiken.

```python
from akufora import Publikumsflaeche, flaechenstatistik

projekt.publikum["Parkett"] = Publikumsflaeche([(6, 2, 0), (28, 2, 0), (28, 18, 0), (6, 18, 0)])
projekt.publikum["Tribüne"] = Publikumsflaeche(
    [(28, 2, 0), (36, 2, 3), (36, 18, 3), (28, 18, 0)], raster_m=0.5
)

projekt.berechne("Direktschall", "direktschall", flaeche="Parkett")
projekt.zeichne_karte("Direktschall", "parkett.png")       # Summenpegel dB(A)

# Einzelne Terz und Zielbereich
projekt.zeichne_karte("Direktschall", "parkett_125.png", band_hz=125)
pegel = projekt.kartenwerte("Direktschall", "pegel", band_hz=125)
print(flaechenstatistik(pegel, ziel=(87, 93)))             # Mittel, Bereich, Anteil im Ziel

# Klarheitsmaß C80, Mittel der Oktaven 500 Hz und 1 kHz
projekt.berechne("Nachhall", flaeche="Parkett", radius_m=0.4)
projekt.zeichne_karte("Nachhall", "c80.png", groesse="c80")
```

## Fläche

- Eckpunkte des Bodens in m, Umlaufsinn beliebig, auch konkav (L-Form). Bis 60° Neigung.
- `hoehe_m`: Ohrhöhe senkrecht über dem Boden, 1,2 m (sitzend) ist voreingestellt, stehend 1,7 m.
- `raster_m`: größte Zellengröße, voreingestellt 1 m. Das Raster folgt der längsten Kante.
- Liegt der Boden schon im Raummodell: `Publikumsflaeche(raum.flaechen[4].ecken_m)`.
- Mehrere Ebenen (Parkett, Rang, Balkon) sind mehrere Flächen.
- `material`: Besetzung der Fläche. Ohne Angabe gilt das Material der Raumfläche darunter.

### Besetzung

```python
from akufora import lade_materialien

materialien = lade_materialien()
parkett = [(6, 2, 0), (28, 2, 0), (28, 18, 0), (6, 18, 0)]
projekt.publikum["Parkett"] = Publikumsflaeche(parkett, material=materialien["ptb-456"].material())
projekt.berechne("Besetzt", flaeche="Parkett")

print(projekt.rechenraum.volumen_m3)                       # Raum, wie er gerechnet wird
print(projekt.ohne_boden())                                # Flächen, unter denen kein Boden liegt
```

`ptb-456` sind besetzte, `ptb-457` leere Stuhlreihen. Akufora schneidet den Umriss senkrecht aus dem Boden aus und setzt dort das
Material ein. `projekt.raum` bleibt dabei unverändert, gerechnet wird mit `projekt.rechenraum`, auch bei Sabine und Eyring.

- Gesucht wird der Boden bis 0,5 m über und unter der Fläche. Bei überlappenden Flächen gilt die erste.
- Das Material liegt eben auf dem Boden. Die Seiten eines Publikumsblocks, die zusätzlich Schall schlucken, fehlen. Bei kleinen,
  frei stehenden Blöcken fällt der Nachhall deshalb etwas zu lang aus.
- Hat der Raum dort schon eine Schicht für Publikum oder Bestuhlung, `material` weglassen.

## Verfahren

| Verfahren | Ergebnis | Hinweis |
| --- | --- | --- |
| `direktschall` | Terzpegel ohne Reflexionen | Auch ohne Raum. Balkone und Säulen werfen keinen Schatten |
| `reflexionen` | Terzpegel mit frühen Reflexionen | Berücksichtigt Verdeckung; `ordnung=0`: nur Direktschall mit Verdeckung |
| `energie_zeit_kurve` | Kurven für alle Kennwerte | Die Empfangskugeln dürfen keine Wand berühren: `radius_m` kleiner als der Abstand der Plätze zur Wand |
| `wellen` | Terzpegel bis 250 Hz mit Raummoden und Beugung | Siehe [Schnittebenen](schnittebene.md#verfahren-wellen) |
| `impulsantwort` | Impulsantwort je Platz | Viel Speicher, nur für kleine Flächen |

Kurven brauchen Speicher: rund 0,7 MB je Platz bei 3 s Dauer. Für 500 Plätze sind das etwa 0,35 GB.

Karten aus Kurven können körnig wirken, weil die Strahlen zufällig treffen. Beispiel C80 bei 1 kHz im
Saal mit 9.600 m³: Mit 20.000 Strahlen streut ein Platz bei `radius_m=0.4` um 1,0 dB, bei `radius_m=0.9`
oder mit 100.000 Strahlen um 0,4 dB. Für genaue Karten die Fläche also mindestens 1 m von den Wänden
entfernt enden lassen und einen großen Radius wählen, sonst `strahlen` erhöhen.

## Größen

`groesse` wählt den Kennwert, `band_hz` eine Terz oder einen [Bereich](#frequenzbereich-und-bewertung).
Ohne `band_hz` gilt das Mittel der Oktaven 500 Hz und 1 kHz wie in ISO 3382-1. Beides gibt es auch in `zeichne_differenz`, `zeichne_ansicht` und
`exportiere_gltf`; `kartenwerte` liefert die Zahlen.

| `groesse` | Bedeutung | Einheit |
| --- | --- | --- |
| `"pegel"` | Pegel der Terz oder des Bereichs, ohne `band_hz` der Summenpegel in dB(A) | dB |
| `"t20"`, `"t30"`, `"edt"` | Nachhallzeit, frühe Abklingzeit | s |
| `"c50"`, `"c80"`, `"d50"` | Klarheit für Sprache und Musik, Deutlichkeit (0 bis 1) | dB, dB, – |
| `"ts"` | Schwerpunktzeit | ms |
| `"g"` | Stärkemaß: wie sehr der Raum die Quelle verstärkt | dB |
| `"lf"` | [Seitenschallgrad](#seitenschallgrad): wie räumlich der Saal klingt, 0 bis 1 | – |
| `"sti"` | [Sprachverständlichkeit](#sprachverständlichkeit-mit-störgeräusch), 0 bis 1, ohne `band_hz` | – |
| `"sprachpegel"` | Pegel der Sprache am Platz in dB(A), ohne `band_hz` | dB |
| `"echo_sprache"`, `"echo_musik"` | [Echo-Kriterium](#echos-finden), ohne `band_hz` | – |

Alle außer dem Pegel brauchen ein Ergebnis mit `energie_zeit_kurve` oder `impulsantwort`.

**Stärkemaß G** ist der Pegel am Platz minus der Pegel, den dieselbe Schallleistung in 10 m Abstand im
Freien erzeugt. Es hängt nicht davon ab, wie laut die Box eingestellt ist. Es gilt für eine einzelne
Quelle, also vorher `projekt.solo("Links")` und neu rechnen. Zum Vergleich mit Messungen oder
Richtwerten eine ungerichtete Quelle nehmen, wie es die Norm verlangt: Eine Box, die aufs Publikum
zielt, ergibt dort höhere Werte.

### Seitenschallgrad

LF (in der Norm J<sub>LF</sub>) ist der Anteil der frühen Schallenergie, der von der Seite kommt. Viel
früher Seitenschall lässt eine Schallquelle breiter und den Klang räumlicher wirken.

```python
projekt.berechne("Nachhall", flaeche="Parkett", strahlen=50_000, radius_m=0.9, blick_m=(0, 0, 1.5))
projekt.zeichne_karte("Nachhall", "lf.png", groesse="lf")
```

- `blick_m` ist der Punkt, zu dem alle Hörer schauen, meist die Bühnenmitte. Ohne diese Angabe gibt es
  keinen Seitenschallgrad. Der Speicherbedarf der Rechnung verdoppelt sich damit.
- Gezählt wird nach ISO 3382-1: seitliche Energie von 5 bis 80 ms, geteilt durch die ganze Energie bis
  80 ms. Ohne `band_hz` gilt das Mittel der Oktaven 125 Hz bis 1 kHz.
- Üblich sind in Konzertsälen etwa 0,05 bis 0,35. Ein Unterschied von 0,05 ist gerade hörbar.
- Für den Vergleich mit Messungen oder Richtwerten nur eine ungerichtete Quelle auf der Bühne einschalten.
  Bei einer Beschallung mit mehreren Boxen zählt auch deren Direktschall als seitlich, wenn er später als
  5 ms nach dem ersten ankommt.
- Nur für `energie_zeit_kurve`, nicht für `impulsantwort`. Die Terzwerte stehen auch in der
  [CSV-Tabelle](export-daten.md) `terzwerte`.

### Ähnlichkeit an beiden Ohren (IACC)

IACC sagt, wie gleich der Schall an beiden Ohren ist: 1 heißt gleich, 0 heißt ganz verschieden. Je kleiner,
desto räumlicher klingt es. Die Werte gibt es an Hörplätzen mit dem Verfahren `impulsantwort`, ohne weitere
Angabe:

```python
projekt.berechne("Impulsantwort", "impulsantwort", radius_m=0.9)
frueh, spaet = projekt.ergebnisse["Impulsantwort"].iacc_mittel   # je Hörplatz
```

- **Früh** (bis 80 ms nach dem ersten Schall) beschreibt, wie breit die Quelle klingt, **spät** (80 ms bis 1 s),
  wie sehr der Hall umhüllt. Beides ist das Mittel der Oktaven 500 Hz bis 2 kHz, `iacc` enthält die Oktaven von
  125 Hz bis 4 kHz einzeln.
- Der Kopf schaut zur Mitte der eingeschalteten Lautsprecher. Er ist eine Kugel ohne Ohrmuscheln, Messungen mit
  einem Kunstkopf weichen deshalb ab, vor allem ab 2 kHz.
- Direktschall und erste Reflexionen kommen aus ihrer Richtung, der übrige Schall gleichmäßig von allen Seiten.
  Kommt der Hall im Saal vor allem aus einer Richtung, ist der späte Wert zu klein.
- Bis etwa 250 Hz sind beide Ohren durch die Rechnung nahezu gleich, dort sagt der Wert nichts.
- Sehr gute Konzertsäle haben früh etwa 0,3 bis 0,4, mit einer ungerichteten Quelle auf der Bühne. Unter einer
  Beschallung von vorn ist der Wert höher; für Sprache schadet das nicht.

### Frequenzbereich und Bewertung

```python
projekt.zeichne_karte("Direktschall", "sub.png", band_hz=(40, 100))       # Subwoofer, unbewertet
projekt.zeichne_karte("Direktschall", "summe.png", bewertung="Z")         # alle Terzen, unbewertet
projekt.zeichne_karte("Nachhall", "c80.png", groesse="c80", band_hz=(500, 4000))
```

- `band_hz=(40, 100)` nennt die unterste und die oberste Terz, beide zählen mit. Der Bereich reicht also
  von der Untergrenze der 40-Hz-Terz bis zur Obergrenze der 100-Hz-Terz.
- **Pegel:** Summe der Terzen. `bewertung="A"` oder `"Z"` (unbewertet) gilt nur für den Pegel. Ohne Angabe
  ist der Summenpegel A-bewertet, mit `band_hz` und bei Wellenrechnungen unbewertet.
- **Andere Kennwerte:** Mittel der Terzwerte. Alle Terzen zählen gleich, auch wenn die Box in einer
  davon leiser ist.
- Wellenrechnungen reichen nur bis zu ihrer höchsten Frequenz. Einen Bereich darüber hinaus lehnt das
  Programm ab.

## Sprachverständlichkeit mit Störgeräusch

Ohne weitere Angaben zeigt `"sti"` den Wert ohne Störgeräusch, also nur den Einfluss von Hall und Echos.
Lüftung, Publikum und zu leise Sprache senken ihn. Das Projekt braucht dafür zwei Angaben:

```python
from akufora import Sprachsituation, nr_kurve

projekt.sprache = Sprachsituation(stoerpegel_db=nr_kurve(35))    # Störgeräusch am Platz
projekt.stelle_sprachpegel_ein("Nachhall", 70)                   # Sprache im Mittel 70 dB(A)
projekt.zeichne_karte("Nachhall", "sti.png", groesse="sti", ziel=(0.5, 1.0))
projekt.zeichne_karte("Nachhall", "sprache.png", groesse="sprachpegel")
```

- **Störgeräusch:** 7 Oktavpegel in dB von 125 Hz bis 8 kHz, am besten im Saal gemessen. Ohne Messung
  liefert `nr_kurve` die Grenzkurve, die oft in der Vorgabe für die Lüftung steht. Es gilt für alle
  Plätze gleich.
- **Sprachpegel:** `stelle_sprachpegel_ein` regelt alle Boxen gemeinsam, bis die Sprache im
  energetischen Mittel des Ergebnisses oder mit `platz="Reihe 5"` an einem Hörplatz den Pegel hat.
  Direkt geht es mit
  `Sprachsituation(sprachpegel_1m_dba=…)`: Pegel auf Achse in 1 m vor der lautesten Box, für eine Person
  ohne Anlage etwa 60 dB(A) bei normaler Stimme.
- Das Programm rechnet dabei das Sprachspektrum der Norm hinein. Gain, EQ und die Verhältnisse der Boxen
  untereinander bleiben. Pegelkarten und Boxen im Projekt ändern sich nicht.
- **Nur Störgeräusch angegeben:** Dann zählt der Pegel, mit dem gerechnet wurde. Das passt nur, wenn die
  Quellen schon Pegel und Spektrum der Sprache haben (`sprachpegel_terz_db`).
- Mit einer der Angaben zählen auch Verdeckung und Hörschwelle nach IEC 60268-16. Sehr laute Sprache
  wird dadurch schlechter verständlich.
- Eine Änderung braucht keine neue Rechnung. Sie wirkt auf Karten, 3D-Ansicht, CSV-Übersicht und
  [Report](report.md); die Beschriftung nennt Sprachpegel und Störgeräusch.

## Echos finden

Eine späte, laute Reflexion oder eine zweite Box kann als Echo hörbar werden. Das Echo-Kriterium nach
Dietsch und Kraak (1986) bewertet, wie stark sich der Schall noch spät nach dem Direktschall aufbaut. Es
berücksichtigt, dass Nachhall dazwischen ein Echo verdeckt.

```python
projekt.berechne("Nachhall", flaeche="Parkett", strahlen=50_000, radius_m=0.9)
projekt.zeichne_karte("Nachhall", "echo.png", groesse="echo_sprache")   # Plätze mit Echo schraffiert

funde = projekt.echos("Nachhall")                                       # stärkstes zuerst
platz, echo = next(iter(funde.items()))
print(platz, echo.wert, echo.zeit_ms, echo.ort_m)

# Woher kommt es?
projekt.punkte_m["Echo"] = echo.ort_m
wege = projekt.reflexionswege("Echo", ab_ms=echo.zeit_ms - 5, bis_ms=echo.zeit_ms + 5)
projekt.zeichne_ansicht("echoweg.png", wege=wege, plaetze=["Echo"])
```

| | Sprache | Musik |
| --- | --- | --- |
| Echo hörbar über | 1,0 | 1,8 |
| Ausgewertet | 700 Hz bis 1,4 kHz | 700 Hz bis 2,8 kHz |

- Die Grenzen sind Mittelwerte aus Hörversuchen, kein scharfer Übergang. Bei Werten knapp darunter lohnt
  sich das Hinhören. Die Grenze für Musik gilt für schnelle, empfindliche Stücke; getragene Musik
  verträgt mehr.
- **Genug Strahlen:** Mit zu wenigen Strahlen entstehen Lücken im Nachhall, die Echos vortäuschen. Das
  Programm warnt dann und nennt die nötige Zahl.
- **Genauigkeit:** Einzelne Plätze streuen um rund 0,2, vereinzelt 0,3. Zwischen 0,8 und 1,2 (Sprache) ist
  das Ergebnis also offen. Siehe [Validierung](validierung.md#echo-kriterium).
- Gerechnet wird mit allen aktiven Boxen. Ein Echo durch eine falsch eingestellte Delay-Box wird also
  gefunden, `reflexionswege` zeigt sie dann als Direktschall.
- `reflexionswege` kennt nur spiegelnde Reflexionen bis zur gewählten `ordnung`. Bleibt die Liste leer,
  kam das Echo über mehr Flächen oder gestreut.
- Flatterechos zwischen parallelen Wänden sucht eine eigene Funktion, siehe unten.

## Flatterechos finden

Zwischen zwei glatten, harten und parallelen Flächen läuft der Schall hin und her. Klingt das langsamer ab
als der übrige Nachhall, hört man nach einem Klatschen ein Flattern oder Schnarren.

```python
for f in projekt.flatterechos():                # stärkstes zuerst, ohne vorherige Rechnung
    print(f.namen, f.abstand_m, f.periode_ms, f.nachhallzeit_s, f.hervortreten_db)
```

`hervortreten_db` sagt, wie weit die einzelnen Impulse höchstens aus dem übrigen Nachhall ragen, in der
ungünstigsten Terz um 500 Hz, 1, 2 oder 4 kHz. Gemeldet wird ab 0 dB. Mit `ab_db=-3` kommen Grenzfälle
dazu. `mitte_m` nennt eine Stelle, an der sich das Klatschen im Saal lohnt. In den [Report](report.md)
kommt die Liste mit `flatterechos=True`.

- **Dauer:** wenige Sekunden je verdächtigem Paar, in einem großen Saal zusammen bis zu einer Minute.
- **Abhilfe:** Mindestens eine der beiden Flächen stark absorbierend oder stark streuend ausführen, oder sie
  schräg stellen (ab 5° meldet das Programm sie nicht mehr). Danach erneut suchen.
- **Streugrad angeben:** Ohne Streugrad gelten Wände als spiegelglatt, und das Programm meldet zu viel. Wände
  mit Türen, Nischen oder Heizkörpern streuen.
- **Keine Norm:** Eine genormte Grenze gibt es nicht. Die 0 dB sind an einen einzigen Hörversuch in einem
  kleinen Raum angepasst. In einem großen Saal ist das nicht geprüft, dort zählt das Klatschen vor Ort.
  Siehe [Validierung](validierung.md#flatterechos).
- **Genauigkeit:** Nahe 0 dB schwankt der Wert durch den Zufall im Ray Tracing um 0,1 bis 0,2 dB, bei sehr
  deutlichen Flatterechos um rund 2 dB.
- **Ungünstigster Fall:** Gerechnet wird für ein kurzes Geräusch mitten zwischen den Flächen. Wer seitlich
  davon oder weiter weg sitzt, hört weniger. Sprache flattert weniger deutlich als Klatschen.
- **Nicht erfasst:** gewölbte Flächen (Tonnendecken, Kuppeln), auch wenn sie aus ebenen Stücken
  zusammengesetzt sind, und Umläufe über mehr als zwei Flächen.
- Das Raummodell muss geschlossen sein.

## Ankunftszeit und Delay

```python
projekt.zeichne_ankunftszeit("ankunft.png", "Parkett")                  # erste Ankunft ab dem Signal
projekt.zeichne_ankunftszeit("delay.png", "Parkett", quellen="Delay", bezug=["Links", "Rechts"])
print(projekt.ankunftszeiten_ms("Delay", ["Links", "Rechts"]))          # an den Hörplätzen
```

Mit `bezug` zeigt die Karte, wie viel später die Delay-Box ankommt als die früheste der Hauptboxen.
Negative Werte heißen: Die Delay-Box ist zuerst da, und der Klang scheint von ihr zu kommen. Die Linie
bei 0 ms trennt beide Bereiche.

Beispiel: Steht am Platz −30 ms und soll die Delay-Box 10 ms nach der Hauptanlage ankommen, muss ihre
Verzögerung um 40 ms größer werden (`verzoegerung_s`).

Das rechnet Akufora auch selbst, ebenso eine Ausrichtung für gleichmäßigen Direktschall. Beides ändert am Projekt nichts:

```python
v = projekt.schlage_delays_vor(["Links", "Rechts"], ["Delay"], nach_ms=10)["Delay"]
print(v.delay_s, v.plaetze, v.von_s, v.bis_s)
a = projekt.schlage_ausrichtung_vor(["Links", "Rechts"])
print(a.vorher, a.nachher)
projekt.quellen.update(a.quellen)                                       # übernehmen
```

- Die Karte rechnet sofort, ohne `berechne`, und berücksichtigt die eingestellte Verzögerung.
- Graue Plätze haben keinen Direktschall, etwa hinter einer Säule.
- Der Pegel zählt nicht mit. Wo die Delay-Box kaum zu hören ist, etwa hinter ihr, sind die Werte ohne
  Bedeutung.
- Die Laufzeit von Filtern und Weichen fehlt. Beim Abgleich von Subwoofern kann sie mehrere
  Millisekunden ausmachen.

## Karte

Draufsicht mit Raumkanten und Lautsprechern, als PNG, SVG oder PDF je nach Dateiendung. Benötigt
matplotlib: `pip install "akufora[karte]"`.

- Die Breite der Farbstufen passt sich [automatisch](oberflaeche.md#automatische-farbstufen) den Werten an, fest
  wird sie mit `stufe`, oder mit `automatisch=False` in der üblichen Breite von 3 dB. Die Skala reicht vom größten Wert höchstens 20 Stufen (`stufenzahl`, bis 40) nach
  unten, Kleineres bekommt die unterste Farbe (Pfeil an der Legende). `stufenlos=True` zeichnet
  fließende Übergänge.
- `grenzen=[78, 81, 84, 87, 90]`: feste Skala, damit sich mehrere Karten vergleichen lassen.
- `isolinien=True` zeichnet Linien an höchstens 8 runden Stufengrenzen, `isolinien=[85, 88]` an eigenen Werten.
- `ziel=(84, 90)` schraffiert alle Plätze außerhalb des Zielbereichs und nennt den Anteil im Ziel.
  Einseitig: `ziel=(0.5, float("inf"))`, zum Beispiel für STI ab 0,5.
- `toleranzband=Toleranzband(92, unter=3, ueber=1)` färbt alle Plätze von 89 bis 93 dB einheitlich,
  siehe unten.
- `histogramm=True` zeigt neben der Legende, wie viel der Fläche in jede Farbstufe fällt, darunter die
  Standardabweichung. Was über oder unter der Skala liegt, steht am Pfeil. Als Zahlen:
  `haeufigkeit(pegel, [81, 84, 87, 90])`.
- **Mehrere Flächen in einer Karte:** `projekt.zeichne_karte(["Parkett", "Rang"], "alle.png")` mit den Namen der Ergebnisse, alle gleich
  gerechnet. Die Farbskala gilt für alle, Mittel und Anteile zählen nach Quadratmetern. Liegen Flächen übereinander, ist die obere zu sehen.
- **Nummern:** Lautsprecher stehen als Zahl in der Karte, die Namen in der Legende darunter. `namen=False` lässt die Legende weg,
  `marken=1.5` vergrößert die Zahlen, etwa für kleine Bilder. `projekt.lautsprechernummern()` nennt die Nummern.
- Graue Plätze mit Kreuzen haben keinen Wert, etwa weil T30 nicht auswertbar ist.
- Für veraltete Ergebnisse zeichnet das Programm keine Karte, erst neu berechnen.
- Ohne Projekt: `zeichne_karte(flaeche, werte, pfad, titel)`.

### Toleranzband

```python
from akufora import Toleranzband

band = Toleranzband(92, unter=3, ueber=1)      # 89 bis 93 dB, grün
projekt.zeichne_karte("Direktschall", "karte.png", toleranzband=band)

# Zu leise und zu laut in eigenen Farben statt in der Farbskala
band = Toleranzband(92, 3, 1, farbe="#0aac23", farbe_unter="#257de0", farbe_ueber="#dc3c3d")
```

- Ohne Angabe gilt ±2, in der Einheit der Karte. Das geht für jeden Kennwert, etwa
  `Toleranzband(0.6, 0.05, 0.4)` für den STI.
- `Toleranzband(unter=3, ueber=3, bezug="mittel")` folgt dem Mittel jeder Karte, `bezug="median"` dem Median, nach Quadratmetern
  gewichtet und auf 0,1 dB gerundet (ohne dB auf 0,01). Nebeneinander gezeigte Varianten haben ein gemeinsames Ziel.
- Die Grenzen gehören zum Band. Sie stehen unter der Karte und sind auf dem Farbbalken markiert, der
  Anteil der Plätze im Band steht unter dem Titel.
- Als Zahl: `flaechenstatistik(pegel, ziel=band.grenzen).anteil_im_ziel`.
- Rot und Grün sind bei Rot-Grün-Schwäche schwer zu unterscheiden, dann etwa Blau, Weiß und Orange
  (`"#f47230"`) nehmen.
- Bei `turbo`, `jet` und `viridis` kommt Grün schon in der Skala vor. Dort eine andere `farbe` wählen,
  zum Beispiel `"#ffffff"`.

### Varianten vergleichen

`variante` legt eine unabhängige Kopie des Projekts ohne Ergebnisse an. Nach der Rechnung zeigt eine
Differenzkarte, was sich ändert:

```python
vorhang = projekt.variante("Mit Vorhang", raum=raum_mit_vorhang)
for p in (projekt, vorhang):
    p.berechne("Nachhall", flaeche="Parkett", radius_m=0.9)
vorhang.zeichne_differenz(
    "Nachhall", projekt, "vorhang.png", "c80", "C80: Wirkung des Vorhangs"
)
```

- Gerechnet wird dieses Projekt minus das andere. Rot heißt mehr, Blau weniger, Grau höchstens eine
  halbe Stufe Unterschied. Ohne Angabe einer Größe gilt der Summenpegel in dB(A).
- Die Skala ist symmetrisch mit höchstens vier Stufen je Seite (`stufe`, voreingestellt 1 dB). Größere
  Unterschiede bekommen die äußerste Farbe.
- Beide Ergebnisse müssen gleich heißen, aktuell sein und dieselben Plätze haben. Mit gleicher
  Strahlenzahl und gleichem Startwert rechnen.

`zeichne_vergleich` stellt zwei oder mehr Varianten nebeneinander, mit gemeinsamer Farbskala und
gleichem Maßstab. Darunter steht eine Tabelle mit den Mitteln von Pegel, T30, EDT, C80, D50 und STI:

```python
projekt.zeichne_vergleich("Nachhall", [vorhang, delay], "vergleich.png", groesse="sti")
projekt.exportiere_vergleich("Nachhall", [vorhang, delay], "vergleich.csv")
werte = projekt.vergleichswerte("Nachhall", vorhang)   # {"Leer": {"Pegel": ..., "T30": ...}, ...}
```

- Unterschiede (in Klammern und in der letzten Spalte der CSV-Datei) gelten gegenüber dem Projekt, das
  den Vergleich zeichnet. Ohne Nachhall (`direktschall`, `reflexionen`, `wellen`) steht nur der Pegel da.
- Anders als bei der Differenzkarte dürfen Plätze, Raster und Raum verschieden sein. Die Ergebnisse
  müssen aber gleich heißen, aktuell sein und mit demselben Verfahren für dieselbe Fläche oder Ebene
  gerechnet sein. Bei anderen Angaben, etwa weniger Strahlen, erscheint eine Warnung.
- Mittel zählen nur Plätze mit gültigem Wert. Ein Strich in der Tabelle heißt, dass kein Platz
  auswertbar ist. Beim T30 ist meist die gerechnete Dauer zu kurz, dann `dauer_s` erhöhen.
- `spalten` legt fest, wie viele Karten nebeneinander stehen (voreingestellt 2), `tabelle=False` lässt
  die Tabelle weg. `band_hz`, `ziel`, `stufe`, `grenzen`, `isolinien` und `toleranzband` wirken wie bei
  `zeichne_karte` und gelten für alle Karten.

### Lautsprecher stumm und solo

```python
projekt.solo("Sub")              # nur der Sub
projekt.schalte_stumm("Links")   # zusätzlich aus
projekt.schalte_stumm()          # alle wieder an
```

Stumme Quellen fehlen in Rechnung und Karte, bleiben aber im Projekt. Ergebnisse gelten für den
Zustand, in dem sie gerechnet wurden: Nach dem Umschalten sind sie veraltet, nach dem Zurückschalten
ohne neue Rechnung wieder aktuell.

### Farben im Projekt speichern

```python
from akufora import Darstellung, Toleranzband

projekt.darstellung["pegel"] = Darstellung(stufe=2, von=84, bis=100)
projekt.darstellung["sti"] = Darstellung(toleranzband=Toleranzband(0.6, 0.05, 0.4))
projekt.darstellung["c80"] = Darstellung(isolinien=(0, 3), ziel_von=0, histogramm=True)
```

Ohne `stufe` und feste Grenzen passt sich die Stufenbreite [automatisch](oberflaeche.md#automatische-farbstufen) den
Werten an. `Darstellung(stufe=3)` schaltet das für eine Größe ab, `Darstellung(stufenzahl=40)` erlaubt mehr Stufen als 20, `automatisch=False` beim Zeichnen für eine Karte.

Die Angaben gelten für alle Karten dieser Größe, auch in der 3D-Ansicht, im Report und in der
[Desktop-Oberfläche](oberflaeche.md#farben-linien-und-ziel), und steht in der Projektdatei. `variante` übernimmt es.
`differenzstufe` setzt die Stufe der Differenzkarten, `farbskala` eine Skala nur für diese Größe. Angaben
beim Zeichnen haben Vorrang: `stufe` oder `grenzen` dort ersetzen auch die festen Grenzen.

`isolinien` (`True` oder Werte), `ziel_von` und `ziel_bis` (auch nur eines davon) und `histogramm` wirken in 2D-Karten,
Report und Oberfläche, nicht in Differenzkarten, 3D-Ansicht und glTF. `zeichne_vergleich` übernimmt Isolinien und
Zielbereich des ersten Projekts.

### Farbskalen

| Name | Eigenschaft |
| --- | --- |
| `blau`, `viridis`, `cividis` | auch bei Farbsehschwäche und in Graustufen lesbar |
| `turbo` (Standard), `jet` | Regenbogen, trennen feine Pegelunterschiede gut; bei Farbsehschwäche und in Graustufen kaum lesbar |

```python
from akufora import Benutzerdatenbank, Farbskala

projekt.zeichne_karte("Direktschall", "karte.png", farbskala="turbo")

db = Benutzerdatenbank()
db.standardfarbskala = "turbo"                 # gilt für alle neuen Projekte

# Farben an festen Werten, dazwischen fließend
spl = Farbskala("SPL", ["#0e3d7e", "#0aac23", "#dc3c3d"], [80, 95, 105])
# Feste Stufen: ein Wert mehr als Farben
sti = Farbskala("STI", ["#dc3c3d", "#fbb315", "#0aac23"], [0, 0.45, 0.6, 1], stufig=True)
db.speichere_farbskala(spl)
projekt.zeichne_karte("Direktschall", "karte.png", farbskala="SPL")
```

- Eine eigene Skala mit Werten legt Bereich und Stufen der Karte selbst fest. Ohne Werte verteilen sich
  ihre Farben gleichmäßig über den Bereich, wie bei den vordefinierten.
- Eigene Skalen lassen sich auch in der [Oberfläche](oberflaeche.md#eigene-farbskalen) anlegen. Sie liegen in der
  [Benutzerdatenbank](benutzerdatenbank.md). Verwendet ein Projekt eine
  davon, kommt eine Kopie in die Projektdatei. Reports sehen so auf jedem Rechner gleich aus.
- Die erste Karte legt die Standardskala des Projekts fest (`projekt.farbskala`). Wer das Projekt mit
  anderen Einstellungen öffnet, sieht trotzdem dieselben Farben.

Mittelwert und Standardabweichung gelten den dB-Werten selbst, nicht der Schallenergie.
