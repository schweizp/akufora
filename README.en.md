# Akufora – room acoustics simulation for event halls

[Deutsche Fassung](README.md)

Desktop application for simulating loudspeakers in event halls: direct sound, reflections, reverberation and the bass
range (wave-based up to 250 Hz), with a web platform for exchanging and viewing projects. Documentation: see
[docs/en/README.md](docs/en/README.md).

Licence: GPL-3.0-or-later (see [LICENSE](LICENSE)).

## Structure

| Folder | Content |
| --- | --- |
| `python/` | Prototype in Python (stage 1), package `akufora` |
| `cpp/` | Own calculation core in C++20 (stage 2) |
| `docs/` | Specification and documentation |
| `.vscode/` | Settings, tasks and debug configurations for VS Code |
| `.github/workflows/` | Automatic builds on Windows, macOS and Linux |

## Requirements

| Tool | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Git | Git for Windows | Xcode Command Line Tools | package manager |
| Python ≥ 3.11 | python.org or `winget install Python.Python.3.12` | `brew install python` | package manager |
| C++ compiler | Visual Studio 2022 Build Tools (workload “Desktop development with C++”) | `xcode-select --install` | `gcc` ≥ 12 or `clang` ≥ 15 |
| CMake ≥ 3.25, Ninja | with the VS Build Tools or `winget install Kitware.CMake Ninja-build.Ninja` | `brew install cmake ninja` | package manager |
| clangd | `winget install LLVM.LLVM` | `brew install llvm` | package manager |

## Setting up in VS Code

1. Open the folder: *File → Open Folder…* and choose this folder.
2. Install the recommended extensions (VS Code asks when you open the folder for the first time).
3. *Terminal → Run Task… → Python: Umgebung einrichten* (set up the environment), then choose the interpreter `.venv` in
   the status bar.
4. *Terminal → Run Task… → Python: Tests* or *C++: Bauen und testen (Debug)* (build and test).
   On Windows, start VS Code from the “Developer PowerShell for VS 2022” for this, or choose the preset `debug-msvc` in
   CMake Tools.

## Installing packages

The task above installs everything you need. By hand, in the activated environment:

```
python -m pip install --upgrade "pip>=26"
pip install --only-final=:all: -e "./python[dev]"
```

`--only-final=:all:` allows only final releases. Without it, pip also takes pre-releases of NumPy, because the package
manifold3d asks for `numpy>=1.26.0b1`. This affects the extras `dev`, `desktop`, `baukasten` and `ifc`. The option exists
from pip 26 on; older versions report “no such option”.

`pip show numpy` tells you which NumPy version is installed. If it is a pre-release such as `2.6.0rc1`:

```
pip install --only-final=:all: --force-reinstall numpy
```

## Calculation core

The Python prototype also runs without C++. Once built, the core speeds it up: see
[docs/rechenkern.md](docs/rechenkern.md) (German).

## Contributing

See [CONTRIBUTING.en.md](CONTRIBUTING.en.md).
