# Benutzerdatenbank

[English version](en/benutzerdatenbank.md)

Einmal importierte Materialien und Lautsprecher bleiben hier gespeichert, getrennt vom Programm und
von der mitgelieferten Datenbank. So gehen sie bei einem Update nicht verloren und werden nicht mit
der Software verteilt.

```python
from akufora import Benutzerdatenbank

db = Benutzerdatenbank()
db.importiere_materialien("vorhaenge.csv")
kennung = db.importiere_lautsprecher("testbox.csv")  # oder .sofa

print(db.lautsprecher())                       # Kennung, Name, Hersteller, Herkunft
box = db.lade_lautsprecher(kennung)
materialien = db.alle_materialien()            # mitgelieferte und eigene
```

**Alles auf einmal** aus ZIP-Dateien, Ordnern oder einzelnen Dateien, im Programm über das Menü
[*Datenbank*](oberflaeche.md#lautsprecher-und-materialien-sammeln):

```python
from akufora.sammelimport import importiere_sammlung

ergebnis = importiere_sammlung("lautsprecher.zip")  # oder ein Ordner oder eine Liste
print(ergebnis.lautsprecher, ergebnis.vorhanden, ergebnis.fehler)
```

- Die Kennung eines Lautsprechers entsteht aus Hersteller und Name, wahlweise selbst angeben.
- Was es schon gibt, wird nur mit `ersetzen=True` überschrieben. Ein eigenes Material mit der Kennung
  eines mitgelieferten hat dann Vorrang.
- Löschen: `entferne_material(kennung)`, `entferne_lautsprecher(kennung)`.
- In SOFA-Dateien fehlen Name und Hersteller oft. Dann beim Import angeben:
  `db.importiere_lautsprecher("box.sofa", name="8030B", hersteller="Genelec")`.
- SOFA-Dateien mit Besonderheiten: weitere Angaben von `lade_sofa` anhängen, zum Beispiel
  `db.importiere_lautsprecher("box.sofa", messung=1)`.

## Speicherort

| System | Ordner |
| --- | --- |
| Windows | `%LOCALAPPDATA%\akufora` |
| macOS | `~/Library/Application Support/akufora` |
| Linux | `$XDG_DATA_HOME/akufora`, sonst `~/.local/share/akufora` |

Ein anderer Ort, etwa ein anderes Laufwerk, lässt sich mit der Umgebungsvariable
`AKUFORA_BENUTZERDATEN` festlegen. Zum Sichern oder Umziehen den ganzen Ordner kopieren. Nicht
gleichzeitig aus zwei Programmen importieren.

## Dateiformate

- `materialien.json`: wie die [mitgelieferte Materialdatenbank](materialien.md).
- `lautsprecher/<kennung>.h5`: HDF5, ein Lautsprecher je Datei, rund 2 MB.
- `lautsprecher/verzeichnis.json`: Namen und Herkunft für schnelle Listen, entsteht bei Bedarf neu.
- `gehaeuse/<kennung>.h5`: HDF5 mit Maßen, Bezugspunkt und wahlweise 3D-Modell, siehe
  [Gehäuse](import-lautsprecher.md#gehäuse-und-3d-modelle). Bleibt, wenn der Lautsprecher gelöscht wird.
- `farbskalen.json`: eigene [Farbskalen](publikum.md) für Karten.
- `einstellungen.json`: Name der Standardfarbskala.

| Inhalt der HDF5-Datei | Bedeutung |
| --- | --- |
| Attribute `format`, `formatversion` | `akufora-lautsprecher`, 1 |
| Attribute `name`, `lizenz`, `herkunft`, `hersteller`, `originaldatei`, `version`, `importdatum` | Angaben zur Herkunft |
| Attribut `bereich_hz` | gemessener Bereich |
| `frequenz_hz` (28) | Nennfrequenzen der Terzen |
| `pegel_1m_db` (28) | Pegel auf Achse in 1 m, in dB re 20 µPa |
| `betrag` (73 × 144 × 28) | Schalldruck relativ zur Achse; Elevation -90° bis 90°, Azimut 0° bis 357,5° gegen den Uhrzeigersinn, je 2,5° |
| `phase_rad` (73 × 144 × 28) | Phase relativ zur Achse |

Gespeichert wird das umgerechnete Raster, nicht die Originaldatei. Diese daher aufbewahren.
