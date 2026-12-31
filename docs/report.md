# Report als PDF

[English version](en/report.md)

Ein Projekt als Dokument zum Weitergeben, A4 hochkant, auf Deutsch oder Englisch. Benötigt matplotlib:
`pip install "akufora[karte]"`.

```python
projekt.berechne("Parkett", flaeche="Parkett")
projekt.berechne("Rang", flaeche="Rang")
projekt.berechne("Hörplätze")

projekt.erstelle_report("saal.pdf", bearbeiter="Technikteam")
projekt.erstelle_report("hall.pdf", sprache="en")          # englische Fassung
```

| Abschnitt | Inhalt |
| --- | --- |
| Deckblatt | Titel, Datum, Beschreibung, [3D-Ansicht](ansicht.md) mit Karten, Raumdaten, Luft, Liste der Berechnungen |
| Lautsprecher | [Line-Arrays](line-arrays.md) mit Splay-Winkeln und Unterkante; Typ, Ort, Ausrichtung, Pegel auf Achse, Gain, Delay, EQ; stumme sind gekennzeichnet. Die Nummer ist die aus den Karten |
| Materialien | Fläche, Absorptionsgrad je Oktave, Quelle der Daten |
| Flatterechos | Parallele Flächen, zwischen denen der Schall hörbar hin und her laufen kann (nur mit `flatterechos=True`, rechnet bis zu einer Minute) |
| Karten | je Ergebnis der Pegel; bei Ergebnissen mit Nachhall auch C80 und STI, dazu eine Übersicht mit T30 |
| Publikumsflächen im Vergleich | sobald mindestens zwei Flächen gleich gerechnet sind: gemeinsame Karte des Pegels, Frequenzgang, Nachhallzeit und Verteilung je Fläche, Tabelle auch für alle zusammen, nach Quadratmetern gewichtet |
| Hörplätze | Tabelle mit Buchstabe aus dem 3D-Bild, Pegel, T30, EDT, C80, D50 und STI, bei Impulsantworten auch IACC; Frequenzgang und Nachhallzeit |
| Einfluss geschätzter Materialwerte auf T30 | Bereich je Hörplatz, wenn er [gerechnet](oberflaeche.md#einfluss-geschätzter-materialwerte) ist und noch zum Modell passt |
| Annahmen und Grenzen | allgemein und je verwendetem Verfahren, dazu ein Hinweis bei [ungleichmäßigem Nachhall](oberflaeche.md#ungleichmäßiger-nachhall) |

T30, EDT, C80 und D50 sind Mittel der Oktaven 500 Hz und 1 kHz. Der STI gilt ohne Störgeräusch,
solange das Projekt keine Angaben dazu hat, siehe
[Sprachverständlichkeit](publikum.md#sprachverständlichkeit-mit-störgeräusch). Der Report nennt die
Bedingungen beim Wert.

## Anpassen

```python
projekt.erstelle_report(
    "saal.pdf",
    ["Parkett", "Hörplätze"],                        # Auswahl und Reihenfolge
    titel="Stadthalle, Variante B",
    karten={"Parkett": {"stufe": 1, "ziel": (92, 98)}},
    ansicht={"ohne": ["Deckensegel"], "ansicht": (120, 25)},
    weitere_bilder={"Unterschied zu Variante A": "differenz.png"},
)
```

- **Ergebnisse:** Ohne Auswahl kommen alle hinein, die noch zum Modell passen. Veraltete fehlen mit
  einer Warnung; ausdrücklich genannt sind sie ein Fehler.
- **`karten`** ändert die Pegelkarte eines Ergebnisses, mit den Angaben von
  [Karten](publikum.md#karte). Ohne eigene Stufen haben alle Karten einer Größe dieselbe
  Skala, auch Schnittebenen und die Titelseite: Gleiche Farbe heißt gleicher Wert. Reiner Direktschall,
  Gesamtpegel mit Reflexionen und die unbewerteten Pegel einer Wellenrechnung gelten als verschiedene Größen.
- **`ansicht`** nimmt die Angaben der [3D-Ansicht](ansicht.md).
- **`weitere_bilder`** hängt Bilddateien (PNG, JPEG) an, etwa Variantenvergleiche, Differenzkarten oder Reflektogramme.

## Englisch

`sprache="en"` stellt alle Beschriftungen um, auch in Karten und Diagrammen, dazu Dezimalpunkt und
Datum (2026-12-24). Was aus dem Projekt stammt, bleibt unverändert: Titel, Beschreibung, Namen von
Lautsprechern, Plätzen, Flächen und Ergebnissen, Materialnamen und Quellenangaben.

Einzelne Bilder auf Englisch:

```python
from akufora import textsprache

with textsprache("en"):
    projekt.zeichne_karte("Parkett", "map.png")
    projekt.zeichne_diagramm("Hörplätze", "response.png")
```

Im [3D-Modell](export-gltf.md) bleiben die Objektnamen deutsch. Neue Beschriftungen im Programm
brauchen einen Eintrag in `akufora/texte.py`, sonst schlägt ein Test fehl.

## Hinweise

- Für die Karten lohnen sich mehr Strahlen als für einzelne Plätze. Zu wenige zeigen sich als
  fleckige Karten von C80 und T30-Werte, die von Platz zu Platz springen.
- Tabellen und Texte sind durchsuchbar, Karten und Diagramme sind Bilder.
- **Weitergabe:** Der Report nennt Lautsprechertypen und zeigt Absorptionsgrade, auch die importierter
  Materialien. Bei Herstellerdaten vorher prüfen, ob das erlaubt ist.
- Rechenzeit: wenige Sekunden, in Räumen mit sehr vielen Flächen durch die 3D-Ansicht länger.

Ohne die Methode des Projekts: `akufora.report.erstelle_report(projekt, pfad)`.
