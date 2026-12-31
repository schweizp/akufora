# Tabellen (CSV) und Impulsantworten (WAV, SOFA) exportieren

[English version](en/export-daten.md)

```python
projekt.berechne("Hörplätze")
projekt.berechne("Breitband", "impulsantwort")

projekt.exportiere_csv("Hörplätze", "kennwerte.csv")                    # eine Zeile je Platz
projekt.exportiere_csv("Hörplätze", "terzen.csv", "terzwerte")          # 28 Terzen
projekt.exportiere_csv("Breitband", "verlauf.csv", "frequenzgang")      # 1/12 Oktave
projekt.exportiere_wav("Breitband", "impulsantworten")                  # Ordner
projekt.exportiere_sofa("Breitband", "saal.sofa", lizenz="CC BY 4.0")
```

Mit `plaetze="Reihe 5"` nur einzelne Plätze, wie bei [Diagrammen](diagramme.md). Veraltete Ergebnisse
lehnt das Programm ab.

## Tabellen

| Art | Aufbau | Geht mit |
| --- | --- | --- |
| `uebersicht` (Standard) | je Platz Ort und Summenpegel, dazu T30, EDT, C80, D50 und STI als eine Zahl, bei `impulsantwort` auch [IACC](publikum.md#ähnlichkeit-an-beiden-ohren-iacc) früh und spät | allen Ergebnissen; Kennwerte nur mit Nachhall |
| `terzwerte` | je Platz und Größe eine Zeile, Terzen als Spalten: Pegel, T20, T30, EDT, C50, C80, D50, Ts, mit `blick_m` auch LF | wie oben |
| `frequenzgang` | je Frequenz eine Zeile, Plätze als Spalten | Verfahren `impulsantwort` |

- **Excel und LibreOffice:** Die Dateien haben Semikolon und Dezimalkomma. Für ein englisch
  eingestelltes Programm `sprache="en"` angeben, dann sind es Komma und Dezimalpunkt.
- **Leere Zellen:** Wert nicht auswertbar, nicht gerechnet oder kein Schall am Platz.
- **Kennwerte als eine Zahl** wie im [Report](report.md): Mittel der Oktaven 500 Hz und 1 kHz. Die
  Spalte des STI nennt [Sprachpegel und Störgeräusch](publikum.md#sprachverständlichkeit-mit-störgeräusch).
- Beginnt ein Name mit `=`, `+`, `-` oder `@`, steht in der Tabelle ein Apostroph davor. Sonst würde
  Excel ihn als Formel lesen.

## Impulsantworten als WAV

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
  einkanalig und ohne Richtungseindruck. Mit Richtungen, für Kopfhörer, geht es
  [im Fenster](oberflaeche.md#am-hörplatz-anhören) oder in Python:

  ```python
  from akufora import falte, gezupft, lade_kopf, speichere_stereo

  ohren = projekt.ohrantworten("Impulsantwort", "Reihe 3")  # mit kopf=lade_kopf("hrtf.sofa") gemessen
  ton = falte(gezupft(), ohren)
  speichere_stereo("reihe3.wav", 0.9 * ton / abs(ton).max(), 48_000)
  ```
- Oberhalb der Grenze der Wellenrechnung ist der Nachhall statistisch nachgebildet, siehe
  [Validierung](validierung.md).

## Impulsantworten als SOFA

Alle Plätze in einer Datei, mit Orten und absolutem Schalldruck, für Forschung und Programme, die
SOFA (AES69) lesen. Benötigt sofar: `pip install "akufora[sofa]"`. Zum Anhören und für einfache
Messprogramme ist WAV der bessere Weg.

| Feld | Inhalt |
| --- | --- |
| `SOFAConventions` | `SingleRoomSRIR`: je Hörplatz eine Messung mit einem Mikrofon |
| `Data.IR` | Schalldruck in Pa. Die Norm kennt kein Feld für die Einheit, sie steht in `Comment` |
| `ListenerPosition`, `ListenerDescriptions` | Orte in Raumkoordinaten (m) und Namen der Plätze; die Namen sind ein eigenes Zusatzfeld |
| `SourcePosition`, `SourceView`, `SourceUp` | Ort und Ausrichtung des Lautsprechers |
| `EmitterPosition`, `EmitterView`, `EmitterDescriptions` | bei mehreren aktiven Lautsprechern jeder einzelne, relativ zu ihrer Mitte (`SourcePosition`) |
| `RoomVolume`, `RoomTemperature` | Volumen nur bei geschlossenem Raummodell |

- **Mehrere Lautsprecher** spielen in den Impulsantworten gemeinsam. Für eine Datei je Lautsprecher
  vorher `projekt.solo("Links")` und neu rechnen.
- **Lizenz:** Ohne Angabe steht in der Datei, dass keine genannt ist. `organisation` nennt den Urheber.
- **Weitergabe:** Lautsprecherdaten stehen nicht in der Datei, aber Namen, Orte und die berechnete
  Wirkung im Raum.
