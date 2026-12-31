# CLAUDE.md – Akufora, Raumakustik-Simulation für Veranstaltungssäle

Kontext für Claude Code in diesem Repository. Das vollständige Pflichtenheft liegt in
[`docs/pflichtenheft.md`](docs/pflichtenheft.md); bei Widersprüchen gilt diese Datei für
Entscheidungen, das Pflichtenheft für Details.

## Projekt in einem Satz

Open-Source-Desktop-Applikation, die Lautsprecher in Veranstaltungssälen simuliert (Direktschall,
Reflexionen, Nachhall, Bassbereich wellenbasiert) und Kennwerte wie T30, C80 und STI liefert; dazu
eine Web-Plattform zum Austausch und Betrachten von Projekten.

## Team und Arbeitsweise

- Philemon programmiert zusammen mit Claude. Ein Team von Veranstaltungstechnikern testet jede
  Ausbaustufe an realen Sälen (Praxistest, Abnahme).
- Philemon entwickelt unter **Windows und Linux mit NVIDIA-GPU**. Das Team nutzt Windows, Linux und
  macOS mit NVIDIA-, AMD- und Apple-GPUs.
- Kommunikation, Kommentare und Dokumentation auf **Deutsch**. Bezeichner im Code deutsch und ASCII
  (ae/oe/ue/ss statt Umlauten), z. B. `nachhallzeit_sabine`, `Flaeche`.

## Festgelegte Entscheidungen (nicht ohne Rückfrage ändern)

| Thema | Entscheidung |
| --- | --- |
| Name | **Akufora**; Paket, Modul und Dateiendung `akufora`, Umgebungsvariablen `AKUFORA_…`. Früher `raumakustik`: Alte Projektdateien und Benutzerdaten bleiben lesbar |
| Zielräume | 200 bis 20.000 m³; größter betreuter Saal rund 12.000 m³ |
| Produktform | Desktop-Applikation (Modellieren, Rechnen) + Web-Plattform (nur Austausch und Anzeige) |
| Rechenkern | **Eigener Kern** in C++20 mit Python-Anbindung (pybind11). Fremde Simulatoren (pyroomacoustics, PFFDTD, openCFS, edg-acoustics, I-Simpa, Pachyderm) nur als Vergleich in Tests, nie als Abhängigkeit |
| Verfahren | 1 Direktschall (komplexe Summation), 2 Spiegelquellen (Ordnung 2–3), 3 Ray/Cone-Tracing für Nachhall, 4 FDTD im Zeitbereich für den Bassbereich |
| Wellenbasierter Teil | Pflicht ab Version 1, Obergrenze **250 Hz** (rund 5 Mio. Zellen für 12.000 m³, CPU reicht) |
| Frequenzauflösung | **Terzbänder** (IEC 61260, 20 Hz–10 kHz), Anzeige wahlweise Terz oder Oktave |
| Plattformen | Desktop auf **Windows, macOS (inkl. Apple Silicon) und Linux** als Muss; Web: aktuelle Browser |
| Parallelisierung | **oneTBB**, nicht OpenMP (fehlt im Standard-Compiler unter macOS) |
| GPU | Optional und abschaltbar, herstellerunabhängig über **wgpu** (Paket `wgpu`, Shader in WGSL; nutzt Vulkan, unter macOS Metal). Eigene **Vulkan-Anbindung in C++** (macOS über MoltenVK) bleibt als spätere Option vorgemerkt. **Kein CUDA**. CPU-Pfad muss immer funktionieren |
| Lautsprecherdaten | **Nur offene Formate**: SOFA/AES69 (FreeFieldDirectivityTF) und eigene Messdaten als CSV; CLF (CF1/CF2) optional, sobald die Formatbeschreibung verfügbar ist (Stand 30.12.2026: nicht absehbar); XLD optional für Anlagenkonfigurationen. **Kein GLL/XGLC** (verschlüsselt, nicht offen spezifiziert), nichts davon entschlüsseln oder nachbauen. Herstellerdaten in diesen Formaten werden per Import genutzt, aber nicht mitverteilt |
| Lizenz | **GPL-3.0-or-later**. Keine Abhängigkeit, die nur GPL-2.0-only ist; keine proprietären SDKs. SketchUp: OBJ/glTF-Export als abgesicherter Weg, SKP direkt nur **optional** über openskp (MIT, feste Version) |
| Web-Plattform | Eigener Server, Docker-Container, HTTPS, Benutzerkonten mit Rechten je Projekt, Backups |
| Projektformat | Offen und versioniert: JSON für Struktur, HDF5 für Ergebnisse und Impulsantworten |

## Geplanter Technologie-Stack

- Prototyp und Tests: Python ≥ 3.11 mit NumPy/SciPy, pytest, ruff
- Kern: C++20, CMake ≥ 3.25 mit Presets, Ninja; Intel Embree (Strahl-Geometrie-Schnitte),
  oneTBB, pybind11
- Geometrie-Import: IfcOpenShell (IFC), ezdxf (DXF), eigene Leser für OBJ und glTF, optional openskp (SKP)
- SOFA: netCDF/HDF5 (C++), sofar (Python); CLF: eigener Parser, falls das Format verfügbar wird
- Desktop-Oberfläche: Qt 6 mit VTK, über PySide6 (Python)
- Grafikkarte: wgpu (BSD-2-Clause, darin wgpu-native unter MIT oder Apache-2.0), optional
- Web: TypeScript, React, Three.js; Backend Python (FastAPI) + PostgreSQL; CHORAS (TU Eindhoven)
  als Vorbild

Externe Bibliotheken erst einbinden, wenn eine Ausbaustufe sie braucht, und vorher die Lizenz
prüfen (siehe Tabelle „Lizenz des Projekts“ im Pflichtenheft).

## Ausbaustufen und aktueller Stand

1. **Prototyp in Python** (aktuell): Direktschall, Spiegelquellen, Ray Tracing, FDTD bis 250 Hz,
   Kennwerte; Validierung an analytischen Fällen, BRAS und im Vergleich mit pyroomacoustics/PFFDTD.
2. Portierung des Kerns nach C++20 (Embree, oneTBB), Python-API bleibt; Kombination von
   wellenbasiertem und geometrischem Teil zu einer Breitband-Impulsantwort.
3. Datenbanken für Lautsprecher (SOFA, CSV; CLF optional) und Materialien (Terz), mit Importern.
4. Desktop-Oberfläche (Qt): 3D-Ansicht, Lautsprecherplatzierung, Mappings, Report-Export.
5. Web-Plattform zum Austausch und Betrachten.
6. Ausbau: GPU-Beschleunigung, Line-Arrays, Auralisation.

**Stand 28.12.2026:** Der Python-Prototyp deckt die Stufen 1 und 3 weitgehend ab, dazu die Teile der
Stufen 2, 4 und 6, die ohne C++ und Oberfläche gehen. Anleitungen stehen in
[`docs/README.md`](docs/README.md).

- **Rechnen:** Direktschall, Beugung an Kanten (UTD), Spiegelquellen, Ray Tracing, FDTD bis 250 Hz,
  Breitband-Impulsantwort, Kennwerte nach ISO 3382-1 mit Seitenschallgrad und IACC, STI mit Störgeräusch, Echo-Kriterium,
  Flatterechos, EQ und Weichen, Line-Arrays, Anpassung der Materialien an gemessene Nachhallzeiten, Vorschläge für
  Delays und Ausrichtung, Anhören am Hörplatz (binaural, Kugelkopf oder HRTF aus SOFA).
- **Importe:** OBJ, glTF, DXF, IFC, SKP (optional) und Baukasten für Säle; Lautsprecher aus SOFA und CSV,
  Anlagen aus XLD;
  Materialdatenbank (PTB, pyroomacoustics) und Benutzerdatenbank, auch als Sammelimport aus ZIP oder Ordner.
- **Ergebnisse:** Karten, Schnittebenen, Diagramme, 3D-Ansicht, Variantenvergleich, Report (deutsch und
  englisch), Export als CSV, WAV, SOFA und glTF; alles über `Projekt` und die Projektdatei.
- **Geprüft** an analytischen Fällen, drei BRAS-Räumen, dem Messraum Arni, der Nikolauskapelle Aachen
  (dort auch gegen ODEON und TREBLE), pyroomacoustics und PFFDTD. Die Zielgenauigkeit wird noch
  nicht überall erreicht, vor allem im Bass: siehe [`docs/validierung.md`](docs/validierung.md).

**Offen:**

- C++-Kern: bisher Statistik, Geometrie, Strahl-Schnitte, Spiegelquellen, Beugung, Ray Tracing, FDTD
  und Auswertung (Embree, oneTBB). Python nutzt ihn, wenn er gebaut ist ([`docs/rechenkern.md`](docs/rechenkern.md));
  Pendelwege rechnen noch in Python, kosten aber kaum Zeit.
- Weitere Referenzdatensätze aus dem Pflichtenheft,
  Praxistest durch das Technikerteam.
- Optional: CLF-Import, sobald die Formatbeschreibung verfügbar ist. Animation der Wellenausbreitung (Priorität „Kann“).
- Desktop-Oberfläche (deutsch und englisch): Werkzeugleiste mit den Modi *Saal bauen* und *Akustik rechnen*, Säle bauen und importieren, Flächen umgruppieren, Datenbank verwalten, Kenngrößen erklärt, Materialien, Lautsprecher und Plätze bearbeiten, Rechnen,
  Ausrichten per Maus mit Abstrahlkegel, mitlaufender Direktschall beim Verschieben, Karten mit Abfrage per Maus, Kennwerte je Publikumsfläche per Klick,
  Schichten ausblenden, Blick vom Hörplatz, Abstände messen, Isolinien, Zielbereiche, Karte wahlweise in Ohrhöhe, Detailauswertung unter dem 3D-Bild, Reflexionswege im Saal, automatische und eigene Farbskalen, Diagramme, EQ, Line-Arrays,
  XLD-Import, STI mit Störgeräusch, Anpassung der Materialien an gemessene Nachhallzeiten (auch aus Aufnahmen), Variantenvergleich, Report, Export und automatische Sicherung gehen
  ([`docs/oberflaeche.md`](docs/oberflaeche.md)). Installationspakete für Windows (MSI), macOS (DMG,
  aus der CI) und Linux (deb, tar.gz), [`docs/installation.md`](docs/installation.md).
- GPU: Ray Tracing läuft über wgpu ([`docs/rechenkern.md`](docs/rechenkern.md)), geprüft nur auf einer NVIDIA-Karte unter
  Windows. Offen: AMD, Apple, Linux (Team), FDTD auf der Karte, eigene Vulkan-Anbindung in C++ (Option).
- Web-Plattform: Konten, Rechte je Projekt, Hoch- und Herunterladen und 3D-Ansicht gehen im Browser, Hochladen auch aus der Desktop-Anwendung, Code in `web/`
  ([`web/README.md`](web/README.md)). Offen: Sicherheitsprüfung, Betrieb auf dem Server.

## Aufbau des Repositories

```
python/                 Prototyp, Paket "akufora" (src-Layout), Startbild in "akufora_start", Tests in python/tests
installation/           Installationspakete (PyInstaller, WiX)
cpp/                    Eigener Rechenkern (Bibliothek akufora_kern), Tests in cpp/tests
web/                    Web-Plattform: server/ (FastAPI, Paket "akufora_web"), seiten/ (React), betrieb/ (Docker)
docs/pflichtenheft.md   Pflichtenheft
.vscode/                Einstellungen, Aufgaben, Debug-Konfigurationen
.github/workflows/      CI auf Windows, macOS, Linux (ohne GPU)
```

## Befehle

Python (aus dem Repository-Wurzelordner):

```
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install --upgrade "pip>=26"
.venv\Scripts\python -m pip install --only-final=:all: -e "./python[dev]"
# Linux/macOS
.venv/bin/python -m pip install --upgrade "pip>=26"
.venv/bin/python -m pip install --only-final=:all: -e "./python[dev]"

pytest python/tests
ruff check python
```

`--only-final=:all:` (ab pip 26) hält Vorabversionen fern: manifold3d verlangt `numpy>=1.26.0b1`, damit nähme
pip sonst auch Vorabversionen von NumPy.

C++:

```
cmake --preset debug-msvc && cmake --build --preset debug-msvc && ctest --preset debug-msvc   # Windows, aus der Developer PowerShell for VS 2022
cmake --preset debug && cmake --build --preset debug && ctest --preset debug                  # Linux/macOS
# Preset python-msvc bzw. python: Release und Python-Modul akufora._kern
```

## Regeln für Code und Beiträge

- Jede Quelldatei beginnt mit `SPDX-License-Identifier: GPL-3.0-or-later` als Kommentar.
- Was Anwender bemerken (neu, verbessert, behoben), kommt mit derselben Änderung in
  [`CHANGELOG.md`](CHANGELOG.md), in Worten für Anwender. Er liegt jedem Release bei.
- Texte der Oberfläche stehen im Code deutsch in `_t("…")`, die englische Fassung in `oberflaeche/englisch.py`,
  Meldungen des Rechenkerns in `oberflaeche/englisch_kern.py`. Ein Test meldet, was fehlt.
- **Dokumente für Anwender gibt es deutsch und englisch** (`docs/en/`, `README.en.md`, `CHANGELOG.en.md`,
  `CONTRIBUTING.en.md`). Deutsch ist der Master; jede Änderung zieht die englische Fassung im selben Commit nach.
  `test_dokumente.py` prüft Links, Überschriften, Tabellen und Codebeispiele. Nur deutsch: Pflichtenheft, Validierung, Rechenkern.
- Commits mit `git commit -s` (Developer Certificate of Origin).
- Jede neue Berechnung bekommt einen Test mit analytisch bekanntem Ergebnis. Python-Prototyp und
  C++-Kern werden gegen **dieselben Testwerte** geprüft; wer eine Formel ändert, ändert beide Seiten.
- Einheiten: SI (m, s, Hz, Pa); Pegel in dB mit angegebener Bezugsgröße. Einheit im Namen oder
  Docstring nennen (`volumen_m3`, `nachhallzeit_s`).
- Normen als Referenz: ISO 3382-1/-2 (Kennwerte), IEC 60268-16 (STI), IEC 61260 (Bänder),
  ISO 354 (Absorption), ISO 17497-1 (Streuung), ISO 9613-1 (Luftdämpfung).
- Material- und Lautsprecherdaten nur mit Quellenangabe je Eintrag. Mitgelieferte Startdatenbank
  nur aus offenen Quellen: PTB-Absorptionsgrad-Datenbank, pyroomacoustics, eigene Messungen.
- **Herstellerdaten** (Lautsprecher, Materialien) werden genutzt, aber nie eingecheckt oder
  mitverteilt: Der Nutzer importiert sie selbst (Importfunktionen für SOFA, XLD, CSV/JSON,
  Excel). Während der Entwicklung dürfen sie lokal liegen, nur in `daten/hersteller/` (per
  `.gitignore` ausgeschlossen). Tests, die sie brauchen, überspringen sich, wenn die Daten fehlen
  (`pytest.mark.skipif`); CI und Repository nutzen nur offene oder selbst erzeugte Testdaten.
  Details: Abschnitt „Umgang mit Herstellerdaten“ im Pflichtenheft.
- Große Simulationsergebnisse (`*.h5`) nicht ins Repository.
- Plattformneutral bleiben: keine Windows- oder Linux-only-APIs im Kern, Pfade über
  `std::filesystem` bzw. `pathlib`.

## Validierung

Referenzen: analytische Fälle, BRAS (TU Berlin/RWTH Aachen, CC BY-SA), weitere veröffentlichte
Messdaten (Liste mit Lizenz und Ablage im Pflichtenheft, Abschnitt „Validierung und Referenzdaten“),
Vergleichsrechnungen, Praxistest durch das Technikerteam. Eigene Messungen sind vorerst nicht
vorgesehen, es fehlt die Messausrüstung. Zielgenauigkeit: T30 innerhalb 5 %, C80 innerhalb 1 dB, STI
innerhalb 0,03.

Große Datensätze per Download-Skript nach `$AKUFORA_DATEN/referenzdaten/`, nicht ins Repository.
Daten mit Lizenz „nicht kommerziell“ (GRAP, C4DM) bleiben nur lokal. Ein Kennwert, auf den die
Materialien kalibriert wurden, ist keine unabhängige Prüfung.
