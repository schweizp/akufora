# Report als PDF

Ein Projekt als Dokument zum Weitergeben, A4 hochkant, auf Deutsch. Benötigt matplotlib:
`pip install "raumakustik[karte]"`.

```python
projekt.berechne("Parkett", flaeche="Parkett")
projekt.berechne("Rang", flaeche="Rang")
projekt.berechne("Hörplätze")

projekt.erstelle_report("saal.pdf", bearbeiter="Technikteam")
```

| Abschnitt | Inhalt |
| --- | --- |
| Deckblatt | Titel, Datum, Beschreibung, [3D-Ansicht](ansicht.md) mit Karten, Raumdaten, Luft, Liste der Berechnungen |
| Lautsprecher | Typ, Ort, Ausrichtung, Pegel auf Achse, Gain, Delay, EQ; stumme sind gekennzeichnet |
| Materialien | Fläche, Absorptionsgrad je Oktave, Quelle der Daten |
| Karten | je Ergebnis der Pegel; bei Ergebnissen mit Nachhall auch C80 und STI, dazu eine Übersicht mit T30 |
| Hörplätze | Tabelle mit Pegel, T30, EDT, C80, D50 und STI; Frequenzgang und Nachhallzeit |
| Annahmen und Grenzen | allgemein und je verwendetem Verfahren |

T30, EDT, C80 und D50 sind Mittel der Oktaven 500 Hz und 1 kHz. Der STI gilt ohne Störgeräusch und
hängt nicht vom Pegel ab; mit Störgeräusch ist er niedriger, siehe `sti`.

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
  [Karten](publikum.md#karte). Ohne eigene Stufen haben Publikumsflächen mit gleichem Rechenverfahren
  dieselbe Skala: Gleiche Farbe heißt gleicher Wert.
- **`ansicht`** nimmt die Angaben der [3D-Ansicht](ansicht.md).
- **`weitere_bilder`** hängt Bilddateien (PNG, JPEG) an, etwa Differenzkarten oder Reflektogramme.

## Hinweise

- Für die Karten lohnen sich mehr Strahlen als für einzelne Plätze. Zu wenige zeigen sich als
  fleckige Karten von C80 und T30-Werte, die von Platz zu Platz springen.
- Tabellen und Texte sind durchsuchbar, Karten und Diagramme sind Bilder.
- **Weitergabe:** Der Report nennt Lautsprechertypen und zeigt Absorptionsgrade, auch die importierter
  Materialien. Bei Herstellerdaten vorher prüfen, ob das erlaubt ist.
- Rechenzeit: wenige Sekunden, in Räumen mit sehr vielen Flächen durch die 3D-Ansicht länger.

Ohne die Methode des Projekts: `raumakustik.report.erstelle_report(projekt, pfad)`.
