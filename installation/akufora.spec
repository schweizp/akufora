# SPDX-License-Identifier: GPL-3.0-or-later
# PyInstaller: Programm mit allen Bibliotheken in einem Ordner. Aufruf ueber bauen.py.
#
# Ein Ordner statt einer einzigen Datei: Das Programm startet schneller, und Qt (LGPL) bleibt
# austauschbar.
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    PY_DYLIB_PATTERNS, collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata,
)

hier = Path(SPECPATH)
paket = hier.parent / "python/src/akufora"
# Schemas und Geometriekern laedt IfcOpenShell erst beim Benutzen aus seinem eigenen Ordner
# (unter Linux ohne "lib" am Anfang des Namens, das faende PyInstaller von sich aus nicht)
muster = [*PY_DYLIB_PATTERNS, "ifcopenshell_*.so"]
ifc = collect_dynamic_libs("ifcopenshell", search_patterns=muster)
gebaut = {d for m in ("_kern*", "*.dll", "*.so*", "*.dylib") for d in paket.glob(m)}
kern = [(str(d), "akufora") for d in sorted(gebaut)]

a = Analysis(
    [str(hier / "start.py")],
    pathex=[str(paket.parent)],
    binaries=[*kern, *ifc],
    datas=[
        (str(paket / "daten"), "akufora/daten"),
        (str(hier / "akufora.ico"), "."),
        *copy_metadata("akufora"),
        *collect_data_files("sofar"),
        *collect_data_files("ezdxf"),
        *collect_data_files("ifcopenshell"),
    ],
    hiddenimports=[
        *collect_submodules("akufora"),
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
laufzeit = [Path(d) for d in os.environ.get("AKUFORA_LAUFZEIT", "").split(os.pathsep) if d]
einmal = {d.name.casefold() for d in laufzeit}


def bleibt(ziel: str) -> bool:
    ort, name = Path(ziel).parent, Path(ziel).name.casefold()
    if name in einmal or (name.startswith("python3") and ort != Path()):
        return False
    return ort != Path() or name not in eigene


a.binaries = [b for b in a.binaries if bleibt(b[0])]
a.binaries += [(d.name, str(d), "BINARY") for d in laufzeit]
# Unter Linux und macOS sind es Verweise. IfcOpenShell suchte seine Teile sonst neben dem Verweis
a.datas = [d for d in a.datas if d[2] != "SYMLINK" or bleibt(d[0])]
if sys.platform.startswith("linux"):
    sys.path.insert(0, str(hier))
    from linux_paket import ohne_ueberfluessige

    eigen = (sys.prefix, sys.base_prefix, str(hier.parent))
    a.binaries = ohne_ueberfluessige(a.binaries, eigen)
    # Fuer bauen.py, das ihre Lizenztexte beilegt
    system = {q for _, q, _ in a.binaries if not q.startswith(eigen)}
    Path(os.environ["AKUFORA_SYSTEMLISTE"]).write_text("\n".join(sorted(system)), encoding="utf-8")
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, exclude_binaries=True, name="Akufora", console=False,
    icon=str(hier / "akufora.ico"),
)
sammlung = COLLECT(exe, a.binaries, a.datas, name="Akufora")
if sys.platform == "darwin":
    from importlib.metadata import version

    KENNUNG = "io.github.schweizp.akufora"
    BUNDLE(
        sammlung, name="Akufora.app", icon=str(hier / "akufora.ico"), bundle_identifier=KENNUNG,
        version=version("akufora"),
        info_plist={
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.music",
            "CFBundleDevelopmentRegion": "de",
            # Ohne diese Angabe haelt macOS das Programm fuer einsprachig: Knoepfe in Dateidialogen
            # und die Sprachwahl je Programm richten sich danach
            "CFBundleLocalizations": ["de", "en"],
            # Doppelklick auf eine Projektdatei; raumakustik hiess die Endung vor der Umbenennung
            "CFBundleDocumentTypes": [{
                "CFBundleTypeName": "Akufora-Projekt", "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Owner", "LSItemContentTypes": [f"{KENNUNG}.projekt"],
            }],
            "UTExportedTypeDeclarations": [{
                "UTTypeIdentifier": f"{KENNUNG}.projekt",
                "UTTypeDescription": "Akufora-Projekt", "UTTypeConformsTo": ["public.data"],
                "UTTypeTagSpecification": {
                    "public.filename-extension": ["akufora", "raumakustik"],
                },
            }],
        },
    )
