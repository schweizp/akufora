# Akufora – Raumakustik-Simulation für Veranstaltungssäle

[English version](README.en.md)

Desktop-Applikation zur Simulation von Lautsprechern in Veranstaltungssälen: Direktschall,
Reflexionen, Nachhall und Bassbereich (wellenbasiert bis 250 Hz), mit Web-Plattform zum
Austausch und Betrachten von Projekten. Anforderungen: siehe [docs/README.md](docs/README.md).

Lizenz: GPL-3.0-or-later (siehe [LICENSE](LICENSE)).

## Aufbau

| Ordner | Inhalt |
| --- | --- |
| `python/` | Prototyp in Python (Ausbaustufe 1), Paket `akufora` |
| `cpp/` | Eigener Rechenkern in C++20 (Ausbaustufe 2) |
| `docs/` | Pflichtenheft und Entwicklerdokumentation |
| `.vscode/` | Einstellungen, Aufgaben und Debug-Konfigurationen für VS Code |
| `.github/workflows/` | Automatische Builds auf Windows, macOS und Linux |

## Voraussetzungen

| Werkzeug | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Git | Git for Windows | Xcode Command Line Tools | Paketverwaltung |
| Python ≥ 3.11 | python.org oder `winget install Python.Python.3.12` | `brew install python` | Paketverwaltung |
| C++-Compiler | Visual Studio 2022 Build Tools (Workload „Desktopentwicklung mit C++“) | `xcode-select --install` | `gcc` ≥ 12 oder `clang` ≥ 15 |
| CMake ≥ 3.25, Ninja | mit den VS Build Tools oder `winget install Kitware.CMake Ninja-build.Ninja` | `brew install cmake ninja` | Paketverwaltung |
| clangd | `winget install LLVM.LLVM` | `brew install llvm` | Paketverwaltung |

## Einrichten in VS Code

1. Ordner öffnen: *Datei → Ordner öffnen…* und diesen Ordner wählen.
2. Die empfohlenen Erweiterungen installieren (VS Code fragt beim ersten Öffnen nach).
3. *Terminal → Aufgabe ausführen… → Python: Umgebung einrichten*, danach in der Statusleiste den
   Interpreter `.venv` wählen.
4. *Terminal → Aufgabe ausführen… → Python: Tests* bzw. *C++: Bauen und testen (Debug)*.
   Unter Windows VS Code dafür aus der „Developer PowerShell for VS 2022“ starten oder in
   CMake Tools das Preset `debug-msvc` wählen.

## Pakete installieren

Die Aufgabe oben installiert alles Nötige. Von Hand geht es in der aktivierten Umgebung so:

```
python -m pip install --upgrade "pip>=26"
pip install --only-final=:all: -e "./python[dev]"
```

`--only-final=:all:` lässt nur fertige Fassungen zu. Ohne diese Angabe nimmt pip auch Vorabversionen von NumPy,
weil das Paket manifold3d `numpy>=1.26.0b1` verlangt. Das betrifft die Extras `dev`, `desktop`, `baukasten` und
`ifc`. Die Option gibt es ab pip 26, ältere Fassungen melden „no such option“.

Welche NumPy-Fassung installiert ist, zeigt `pip show numpy`. Steht dort eine Vorabversion wie `2.6.0rc1`:

```
pip install --only-final=:all: --force-reinstall numpy
```

## Rechenkern

Der Python-Prototyp läuft auch ohne C++. Der gebaute Kern beschleunigt ihn: siehe
[docs/rechenkern.md](docs/rechenkern.md).

## Mitarbeit

Siehe [CONTRIBUTING.md](CONTRIBUTING.md).
