# SPDX-License-Identifier: GPL-3.0-or-later
# PyInstaller: Programm mit allen Bibliotheken in einem Ordner. Aufruf ueber bauen.py.
#
# Ein Ordner statt einer einzigen Datei: Das Programm startet schneller, und Qt (LGPL) bleibt
# austauschbar.
import os
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata,
)

hier = Path(SPECPATH)
paket = hier.parent / "python/src/raumakustik"
# Schemas und Geometriekern laedt IfcOpenShell erst beim Benutzen aus seinem eigenen Ordner
ifc = collect_dynamic_libs("ifcopenshell")
kern = [(str(d), "raumakustik") for m in ("_kern*", "*.dll", "*.so*", "*.dylib") for d in paket.glob(m)]

a = Analysis(
    [str(hier / "start.py")],
    pathex=[str(paket.parent)],
    binaries=[*kern, *ifc],
    datas=[
        (str(paket / "daten"), "raumakustik/daten"),
        (str(hier / "raumakustik.ico"), "."),
        *copy_metadata("raumakustik"),
        *collect_data_files("sofar"),
        *collect_data_files("ezdxf"),
        *collect_data_files("ifcopenshell"),
    ],
    hiddenimports=[
        *collect_submodules("raumakustik"),
        "vtkmodules.vtkRenderingOpenGL2", "vtkmodules.vtkRenderingFreeType",
        "vtkmodules.vtkInteractionStyle",
        "matplotlib.backends.backend_agg", "matplotlib.backends.backend_pdf",
        "matplotlib.backends.backend_svg",
    ],
    excludes=["tkinter", "PyQt5", "PyQt6", "IPython", "pytest", "PySide6.QtQml", "PySide6.QtQuick"],
)
# PyInstaller legt Abhaengigkeiten zusaetzlich nach oben; sie liegen schon bei ihrem Modul
eigene = {Path(quelle).name.casefold() for quelle, _ in [*kern, *ifc]}
eigene -= {n for n in eigene if n.startswith("python")}  # das Original muss oben bleiben
# Die Laufzeit von Visual C++ genau einmal, in der neuesten Fassung: Windows bringt sie nicht mit,
# und es gilt fuer alle Bibliotheken die Kopie, die zuerst geladen wird
laufzeit = [Path(d) for d in os.environ.get("RAUMAKUSTIK_LAUFZEIT", "").split(os.pathsep) if d]
einmal = {d.name.casefold() for d in laufzeit}


def bleibt(ziel: str) -> bool:
    ort, name = Path(ziel).parent, Path(ziel).name.casefold()
    if name in einmal or (name.startswith("python3") and ort != Path()):
        return False
    return ort != Path() or name not in eigene


a.binaries = [b for b in a.binaries if bleibt(b[0])]
a.binaries += [(d.name, str(d), "BINARY") for d in laufzeit]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, exclude_binaries=True, name="Raumakustik", console=False,
    icon=str(hier / "raumakustik.ico"),
)
COLLECT(exe, a.binaries, a.datas, name="Raumakustik")
