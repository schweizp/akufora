# Projektdatei

[English version](en/projektdatei.md)

Eine Projektdatei (`.akufora`, vor der Umbenennung des Programms `.raumakustik`; beide lassen sich öffnen) enthält alles, was zu einer Berechnung gehört: Raum, Materialien,
Lautsprecher, Hörplätze, Publikumsflächen, Schnittebenen, Luftzustand und Ergebnisse. Die verwendeten Material- und Lautsprecherdaten
stehen als Kopie darin. Das Projekt lässt sich deshalb auf jedem Rechner öffnen und nachrechnen, auch
ohne die Benutzerdatenbank und nach Änderungen daran.

```python
from akufora import Benutzerdatenbank, Projekt, kennwerte, lade_obj, lade_projekt

db = Benutzerdatenbank()
box = db.lade_lautsprecher("acme-x12")

projekt = Projekt("Stadthalle", raum=raum)     # Raum aus quader, extrusion, lade_obj oder lade_skp
projekt.quellen["Links"] = box.quelle((1, 3, 5), azimut_grad=10)
projekt.quellen["Rechts"] = box.quelle((1, 9, 5), azimut_grad=-10)
projekt.punkte_m["Reihe 5"] = (8, 6, 1.2)

ergebnis = projekt.berechne("Nachhall", strahlen=20_000)
print(kennwerte(ergebnis.daten).t30_s)
projekt.speichere("stadthalle.akufora")

projekt = lade_projekt("stadthalle.akufora")
projekt.ist_aktuell("Nachhall")                # False, sobald sich eine Eingabe geändert hat
```

- Verfahren: `berechne(name, "direktschall")`, `"reflexionen"` (Terzpegel), `"wellen"` (Bassbereich),
  `"energie_zeit_kurve"` (Standard) und `"impulsantwort"`. Mit `flaeche="Parkett"` gilt die Rechnung den
  Plätzen einer [Publikumsfläche](publikum.md), mit `schnitt="Mitte"` einer
  [Schnittebene](schnittebene.md).
- Zu jedem Ergebnis sind alle Parameter einschließlich Startwert, Datum und Programmversion
  gespeichert. Nachrechnen: `projekt.berechne("neu", ergebnis.verfahren, **ergebnis.angaben)`.
- Auch das Umbenennen von Quellen, Hörplätzen oder Flächen macht ein Ergebnis veraltet, Name und
  Beschreibung des Projekts dagegen nicht. Auch ein anderes Raster nicht: Das Ergebnis gilt an seinen Plätzen weiter,
  sie stehen in `projekt.ergebnisort(ergebnis).punkte_m`.
- Quellen brauchen Messdaten (`Lautsprecher.quelle`), `kugel` oder `niere`. Selbst geschriebene
  Richtcharakteristiken lassen sich nicht speichern.

## Varianten

`projekt.variante("Mit Vorhang", raum=anderer_raum)` legt eine unabhängige Kopie ohne Ergebnisse an. Mit
`projekt.varianten.append(kopie)` gehört sie zum Projekt und steht nach dem Speichern in derselben Datei. Die
Namen müssen sich unterscheiden. Vergleichen: `kopie.zeichne_differenz(...)` und `projekt.zeichne_vergleich(...)`,
siehe [Publikumsflächen und Karten](publikum.md), oder in der [Desktop-Oberfläche](oberflaeche.md).

## Weitergeben

`projekt.exportiere(pfad)` schreibt dieselbe Datei wie `speichere` und warnt, wenn Daten von
Herstellern oder andere importierte Daten enthalten sind. `projekt.importierte_daten()` listet sie auf.
Mit `mit_ergebnissen=False` bleiben die Ergebnisse weg, die Datei ist dann meist nur wenige MB groß.
Womit gerechnet wurde, steht nach dem Laden in `projekt.offen`; `projekt.noch_zu_rechnen()` nennt die Namen,
und `projekt.berechne(name, **projekt.rechenangaben(name))` holt eine Rechnung nach.
Mit `mit_rohdaten=False` behalten Publikumsflächen und Schnittebenen nur Pegel und Kennwerte, die Datei wird um ein Vielfaches kleiner.
`ergebnis.mit_rohdaten` ist dann `False`; Impulsantwort und Energie-Zeit-Kurve einzelner Rasterplätze gibt es erst nach neuem Rechnen.
Mit `mit_webansicht=True` kommen Saal und Karten als 3D-Modelle für die Web-Plattform dazu.
Im Fenster geht dasselbe mit *Datei → Kopie zum Weitergeben*.
Ob sie weitergegeben werden dürfen, muss vorher geklärt sein. Projektdateien gehören nicht ins
Repository (`.gitignore`).

## Dateiformat

ZIP-Archiv, Format `akufora-projekt`, Version 1, mit Gruppen Version 2, mit Varianten Version 3, mit Isolinien, Zielbereich oder Histogramm in `darstellung` Version 4, mit eigener `stufenzahl` dort Version 5, mit `abstand_m` bei einer Schnittebene Version 6, mit `material` bei einer Publikumsfläche Version 7, mit `bezug` in einem `toleranzband` Version 8. Neuere Versionen lehnt das Programm ab.

| Datei im Archiv | Inhalt |
| --- | --- |
| `projekt.json` | gesamte Struktur, siehe unten |
| `lautsprecher/<n>.h5` | je Lautsprecher, Format wie in der [Benutzerdatenbank](benutzerdatenbank.md) |
| `gehaeuse/<n>.h5` | je Lautsprechertyp Maße und 3D-Modell, Format wie in der Benutzerdatenbank; fehlt ohne Angaben |
| `ergebnisse.h5` | je Ergebnis eine Gruppe mit seiner Nummer, dazu `auswertung <Nummer>` mit den fertigen Kenngrößen je Platz (ab 0.1.2 bei Nachhall und Impulsantwort; ältere Versionen übergehen sie); fehlt ohne Ergebnisse. Ab 0.2.1 sind Impulsantworten und Energie-Zeit-Kurven auf 10 Bit Nachkommastellen gerundet (relativer Fehler bis 0,05 %), die Zahlenart bleibt float32 |
| `varianten/<n>.akufora` | je Variante eine vollständige Projektdatei, ab 0 gezählt; fehlt ohne Varianten |
| `web/ansicht.json` | 3D-Ansicht für die Web-Plattform: `format` (`akufora-ansicht`), `version` (1) und `staende` mit `name`, `saal` und `karten` (`titel`, `text`, `modell`, `legende`); fehlt meist, Akufora übergeht sie beim Laden |
| `web/*.glb`, `web/*.png` | Modelle von Saal und Karten in m, y nach oben, und die Legenden dazu |
| `web/report_*.pdf` | Report eines Stands, im Verzeichnis bei ihm unter `report` genannt, ab 0.2.1 |

| Feld in `projekt.json` | Inhalt |
| --- | --- |
| `format`, `version`, `programmversion` | Kennung und Version des Formats, Version des Programms |
| `herkunft` | Kennungen (32 Hexadezimalziffern) der letzten 200 gespeicherten Stände, aus denen die Datei entstanden ist, die eigene zuletzt. Daran erkennt die Web-Plattform fehlende Änderungen; fehlt bis 0.1.2 und in Varianten |
| `name`, `beschreibung` | Angaben zum Projekt |
| `luft` | `temperatur_c`, `feuchte_prozent`, `druck_kpa` |
| `materialien` | Liste mit `name`, `absorptionsgrad` und `streugrad` (eine Zahl oder 28 Terzen), wahlweise `schwinger` und `eintrag` (Originalwerte und Herkunft wie in der [Materialdatenbank](materialien.md)) |
| `flaechen` | Liste mit `name`, `material` (Nummer in `materialien`, ab 0) und `ecken_m`, von innen gesehen gegen den Uhrzeigersinn |
| `quellen` | je Name: Ort, Pegel, Ausrichtung, Verstärkung, Verzögerung, `invertiert`, wahlweise `filter` (Liste, siehe [EQ](eq.md)) und entweder `lautsprecher` (Nummer der Datei) oder `richtcharakteristik` (`kugel`, `niere`) |
| `punkte_m` | je Name der Ort des Hörplatzes |
| `publikum` | je Name `ecken_m`, `hoehe_m` und `raster_m` der Publikumsfläche, dazu `material` (wie ein Eintrag in `materialien`), wenn eine Besetzung gewählt ist; darf fehlen |
| `schnitte` | je Name `raster_m` und entweder `hoehe_m` oder `von_m` und `bis_m` der Schnittebene, wahlweise `abstand_m` zu den Raumflächen; darf fehlen |
| `sprache` | `stoerpegel_db` (7 Oktavwerte oder `null`) und `sprachpegel_1m_dba` (Zahl oder `null`) für den [STI](publikum.md#sprachverständlichkeit-mit-störgeräusch); darf fehlen |
| `gruppen` | je Name `art` (`line_array` oder `gruppe`) und die Angaben wie in [Line-Arrays](line-arrays.md); `element` bzw. `quellen` sind aufgebaut wie `quellen`; darf fehlen |
| `stumm` | Namen der ausgeschalteten Quellen und Gruppen; darf fehlen |
| `ordner` | je Name einer Quelle oder Gruppe ihr Ordner im Projektbaum der Oberfläche, ab 0.2.1; ältere Versionen übergehen die Angabe; darf fehlen |
| `farbskala`, `farbskalen` | Name der Farbskala für [Karten](publikum.md) und Kopien der verwendeten eigenen Skalen (`name`, `farben`, wahlweise `werte` und `stufig`); dürfen fehlen |
| `darstellung` | je Größe (`pegel`, `t30`, …) die abweichenden Angaben für [Karten](publikum.md#farben-im-projekt-speichern): `stufe`, `von` und `bis`, `stufenlos`, `toleranzband` (`ziel`, `unter`, `ueber`, Farben, ab 0.2.1 wahlweise `bezug`: `mittel` oder `median`), `differenzstufe`, `farbskala`, `isolinien` (`true` oder Liste von Werten), `ziel_von`, `ziel_bis`, `histogramm`; darf fehlen |
| `saalplan` | Maße des Saals, wenn er im Fenster [aus Maßen gebaut](oberflaeche.md#einen-saal-ohne-3d-modell-bauen) ist (`laenge_m`, `breite_m`, `breite_hinten_m`, `hoehe_m`, `dach`, `first_m`, `teile` mit `art`, `name` und `masse`, bei freiem Grundriss `ecken_m`, bei englisch angelegten Sälen `schichten` mit den Namen für Boden, Wände, Decke und Oberseiten); gerechnet wird mit `flaechen`; darf fehlen |
| `nullpunkt_m` | wo der Nullpunkt (x, y) im Saalplan bzw. im importierten Modell liegt; beim Saalplan ist (0, 0) die Mitte der Stirnwand. Alle Orte der Datei zählen schon ab dem Nullpunkt. Darf fehlen, dann (0, 0); bei einem rechteckigen `saalplan` aus frühen Testversionen von 0.1.2 das linke Ende der Stirnwand |
| `offene_rechnungen` | je Name `verfahren`, wahlweise `flaeche` oder `schnitt` und die Parameter einer Rechnung, deren Ergebnis beim Weitergeben wegblieb; darf fehlen, Versionen bis 0.1.2 übergehen sie |
| `ergebnisse_ohne_rohdaten` | wie `ergebnisse`, für Ergebnisse, die ohne Kurven und Impulsantworten weitergegeben wurden; in `ergebnisse.h5` steht nur ihre Gruppe `auswertung <Nummer>`. Dieselben Namen stehen auch in `offene_rechnungen`, damit Version 0.2.0 sie nachrechnen kann; darf fehlen, ab 0.2.1 |
| `rechenzeiten_s` | je Ergebnis die Dauer der Rechnung in s; darf fehlen, ab 0.2.1 |
| `fertig_um` | je Ergebnis der Zeitpunkt, zu dem die Rechnung fertig war, nach ISO 8601 mit Zeitzone; darf fehlen, ab 0.2.1 |
| `materialeinfluss` | T30 in s je Lauf und Hörplatz (`t30_s`), je Lauf Faktor auf Absorptions- und Streugrad und Startwert (`laeufe`), `punkte` und Prüfsumme `eingabe`, siehe [Einfluss geschätzter Materialwerte](oberflaeche.md#einfluss-geschätzter-materialwerte); darf fehlen, Versionen bis 0.2.0 übergehen es |
| `nachhall_gemessen_s` | im Saal gemessene Nachhallzeit in s je Terzmittenfrequenz, etwa `{"125": 1.8}`, für die [Anpassung der Materialien](kalibrierung.md); darf fehlen, Versionen bis 0.1.2 übergehen sie |
| `gehaeuse` | je Kennung aus Hersteller und Name die Nummer der Datei; nur für die Darstellung, nur im Hauptprojekt; darf fehlen, Versionen bis 0.1.2 übergehen es |
| `ergebnisse` | je Name: `verfahren`, `angaben` (Parameter), `punkte` (Reihenfolge), `flaeche` (Publikumsfläche, sonst leer), `schnitt` (Schnittebene, sonst leer), `eingabe` (SHA-256 der Eingaben), `datum`, `programmversion`, `gruppe` |

| Verfahren | Datensätze der Gruppe |
| --- | --- |
| `direktschall`, `reflexionen` | `pegel_db` (Punkte × 28), in dB re 20 µPa |
| `wellen` | `pegel_db` (Punkte × 28, ohne Wert oberhalb der Grenzfrequenz), `frequenz_hz`, `einzelpegel_db` (Punkte × Frequenzen) |
| `energie_zeit_kurve` | `energie_pa2` (Punkte × Zeit × 28), `aufloesung_s`, `beginn_s` (Punkte), `verlorener_anteil` |
| `impulsantwort` | `druck_pa` (Punkte × Zeit), `abtastrate_hz`, `f_max_wellen_hz` |

Alle Einheiten SI, Koordinaten in m mit z nach oben. Den Nullpunkt verschiebt `projekt.verschiebe_nullpunkt(x_m, y_m)`, auch in den Varianten; Ergebnisse bleiben dabei aktuell. Kurven haben einfache Genauigkeit (32 Bit).
