# Tabellen (CSV) und Impulsantworten (WAV) exportieren

```python
projekt.berechne("Hörplätze")
projekt.berechne("Breitband", "impulsantwort")

projekt.exportiere_csv("Hörplätze", "kennwerte.csv")                    # eine Zeile je Platz
projekt.exportiere_csv("Hörplätze", "terzen.csv", "terzwerte")          # 28 Terzen
projekt.exportiere_csv("Breitband", "verlauf.csv", "frequenzgang")      # 1/12 Oktave
projekt.exportiere_wav("Breitband", "impulsantworten")                  # Ordner
```

Mit `plaetze="Reihe 5"` nur einzelne Plätze, wie bei [Diagrammen](diagramme.md). Veraltete Ergebnisse
lehnt das Programm ab.

## Tabellen

| Art | Aufbau | Geht mit |
| --- | --- | --- |
| `uebersicht` (Standard) | je Platz Ort und Summenpegel, dazu T30, EDT, C80, D50 und STI als eine Zahl | allen Ergebnissen; Kennwerte nur mit Nachhall |
| `terzwerte` | je Platz und Größe eine Zeile, Terzen als Spalten: Pegel, T20, T30, EDT, C50, C80, D50, Ts | wie oben |
| `frequenzgang` | je Frequenz eine Zeile, Plätze als Spalten | Verfahren `impulsantwort` |

- **Excel und LibreOffice:** Die Dateien haben Semikolon und Dezimalkomma. Für ein englisch
  eingestelltes Programm `sprache="en"` angeben, dann sind es Komma und Dezimalpunkt.
- **Leere Zellen:** Wert nicht auswertbar, nicht gerechnet oder kein Schall am Platz.
- **Kennwerte als eine Zahl** wie im [Report](report.md): Mittel der Oktaven 500 Hz und 1 kHz, STI ohne
  Störgeräusch.
- Beginnt ein Name mit `=`, `+`, `-` oder `@`, steht in der Tabelle ein Apostroph davor. Sonst würde
  Excel ihn als Formel lesen.

## Impulsantworten

Je Platz eine Datei „Ergebnis - Platz.wav“, einkanalig, 32 Bit Gleitkomma, 48 kHz (oder die
Abtastrate der Rechnung). Zeichen, die in Dateinamen nicht erlaubt sind, werden zu `_`.

- **Gemeinsamer Bezug:** Die lauteste Spitze aller exportierten Plätze hat den Wert 1.
  Pegelunterschiede zwischen den Plätzen bleiben so erhalten. Wer absolute Pegel braucht, nimmt den
  Druck in Pa aus der Tabelle „Ergebnis.csv“ im selben Ordner; dort stehen auch Ort, Datei und
  erste Ankunft.
- **Bezug beim Vergleich zweier Varianten:** Jeder Export hat seinen eigenen Bezug, auch dafür also den
  Druck aus der Tabelle verwenden.
- **Zeit 0** ist der Zeitpunkt des Signals. Am Anfang steht deshalb die Laufzeit zum Platz.
- **Anhören:** In einem Hall-Programm (Faltungshall) klingt trockene Musik oder Sprache wie am Platz,
  einkanalig und ohne Richtungseindruck.
- Oberhalb der Grenze der Wellenrechnung ist der Nachhall statistisch nachgebildet, siehe
  [Validierung](validierung.md).

Ein Export im SOFA-Format fehlt noch.
