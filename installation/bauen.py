# SPDX-License-Identifier: GPL-3.0-or-later
"""Baut das fertige Programm und unter Windows das MSI, siehe docs/installation.md.

    python installation/bauen.py ZIELORDNER [--wix PFAD]

Aufrufen mit dem Python einer eigenen Umgebung aus `anforderungen.txt`. Der Rechenkern muss gebaut
sein (Preset python-msvc bzw. python).
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, wait
from importlib import metadata
from pathlib import Path

HIER = Path(__file__).resolve().parent
WURZEL = HIER.parent
NUR_BAU = {"altgraph", "pefile", "pip", "pyinstaller", "pyinstaller-hooks-contrib",
           "pywin32-ctypes", "raumakustik", "setuptools"}  # fmt: skip
LIZENZNAMEN = ("licen", "copying", "notice", "copyright", "authors")


def fuehre_aus(*befehl, **angaben):
    print("->", Path(str(befehl[0])).name, *map(str, befehl[1:4]), flush=True)
    subprocess.run([str(b) for b in befehl], check=True, **angaben)


def lege_lizenzen_an(ziel: Path):
    """Lizenztexte aller mitgelieferten Bibliotheken und eine Uebersicht mit ihren Quellen."""
    ziel.mkdir()
    zeilen, ohne = [], []
    for paket in sorted(metadata.distributions(), key=lambda p: p.name.casefold()):
        if paket.name.casefold() in NUR_BAU:
            continue
        m = paket.metadata
        # Klassifizierungen und Quellen sind je Paket verschieden vollstaendig
        lizenz = (
            m.get("License-Expression")
            or "; ".join(
                k.rsplit(" :: ", 1)[-1]
                for k in m.get_all("Classifier", [])
                if k.startswith("License")
            )
            or (m.get("License") or "siehe Lizenztext").splitlines()[0]
        )
        adressen = [a.split(", ", 1)[-1] for a in m.get_all("Project-URL", [])]
        adresse = m.get("Home-page") or (adressen[0] if adressen else "")
        zeilen.append(f"{paket.name} {paket.version}\n    {lizenz}\n    {adresse}")
        texte = [d for d in paket.files or [] if any(w in d.name.casefold() for w in LIZENZNAMEN)
                 and d.suffix not in {".py", ".pyc"}]  # fmt: skip
        for datei in texte:
            ordner = ziel / paket.name
            ordner.mkdir(exist_ok=True)
            kopie = ordner / datei.name
            if kopie.exists():
                kopie = ordner / "_".join(datei.parts[-3:])
            shutil.copyfile(datei.locate(), kopie)
        if not texte:
            ohne.append(paket.name)
    eigene = HIER / "lizenzen"
    shutil.copytree(eigene, ziel, dirs_exist_ok=True)
    fehlen = [n for n in ohne if not (ziel / n).exists()]
    if fehlen:
        raise SystemExit(f"Ohne Lizenztext: {', '.join(fehlen)}; nach installation/lizenzen legen")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", ziel / "Python.txt")
    kopf = (HIER / "lizenzhinweis.txt").read_text(encoding="utf-8")
    (ziel / "Uebersicht.txt").write_text(kopf + "\n".join(zeilen) + "\n", encoding="utf-8")


def laufzeit() -> list[Path]:
    """Weitergebbare Laufzeit von Visual C++ aus den Build Tools."""
    vswhere = Path(os.environ["ProgramFiles(x86)"], "Microsoft Visual Studio/Installer/vswhere.exe")
    befehl = [vswhere, "-products", "*", "-latest", "-property", "installationPath"]
    ordner = subprocess.run(befehl, capture_output=True, text=True, check=True).stdout.strip()
    fassungen = sorted(Path(ordner).glob("VC/Redist/MSVC/14*/x64/Microsoft.VC*.CRT"))
    if not fassungen:
        raise SystemExit("Die Laufzeit von Visual C++ fehlt in den Build Tools")
    return sorted(fassungen[-1].glob("*.dll"))


def pruefe(programm: Path, ordner: Path):
    """Selbsttest des fertigen Programms, ohne Zugriff auf Python und Benutzerdaten hier."""
    umgebung = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "VIRT"))}
    umgebung |= {"RAUMAKUSTIK_BENUTZERDATEN": str(ordner / "benutzer")}
    if sys.platform == "win32":
        umgebung["PATH"] = rf"{os.environ['SystemRoot']}\System32"
    bericht = ordner / "selbsttest.txt"
    lauf = subprocess.run(
        [programm, "--selbsttest", bericht], check=False, env=umgebung, timeout=180
    )
    print(bericht.read_text(encoding="utf-8") if bericht.exists() else "kein Bericht")
    if lauf.returncode:
        raise SystemExit(f"Der Selbsttest ist fehlgeschlagen (Code {lauf.returncode})")


def baue_msi(wix: Path, programm: Path, fassung: str, ziel: Path):
    erweiterung = "WixToolset.UI.wixext/5.0.2"
    fuehre_aus(wix, "extension", "add", erweiterung, cwd=ziel.parent)
    fuehre_aus(
        wix, "build", HIER / "windows/raumakustik.wxs", "-arch", "x64", "-culture", "de-DE",
        "-ext", "WixToolset.UI.wixext", "-d", f"Fassung={fassung}", "-d", f"Programm={programm}",
        "-d", f"Symbol={HIER / 'raumakustik.ico'}", "-pdbtype", "none", "-o", ziel, cwd=ziel.parent,
    )  # fmt: skip


def main():
    leser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    leser.add_argument("ziel", type=Path)
    leser.add_argument("--wix", type=Path, help="wix.exe, Version 5.0.2; ohne Angabe kein MSI")
    wahl = leser.parse_args()
    if not list((WURZEL / "python/src/raumakustik").glob("_kern*")):
        raise SystemExit("Der Rechenkern fehlt, erst bauen: docs/rechenkern.md")
    fassung = metadata.version("raumakustik")
    ziel = wahl.ziel.resolve()
    ziel.mkdir(parents=True, exist_ok=True)
    umgebung = dict(os.environ)
    if sys.platform == "win32":
        umgebung["RAUMAKUSTIK_LAUFZEIT"] = os.pathsep.join(map(str, laufzeit()))
    fuehre_aus(
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
        "--distpath", ziel, "--workpath", ziel / "zwischenstand", HIER / "raumakustik.spec",
        env=umgebung,
    )  # fmt: skip
    ordner = ziel / "Raumakustik"
    lege_lizenzen_an(ordner / "Lizenzen")
    shutil.copyfile(WURZEL / "LICENSE", ordner / "LICENSE.txt")
    stand = subprocess.run(
        ["git", "status", "--porcelain"], cwd=WURZEL, capture_output=True, check=True
    )
    if stand.stdout:
        print("Achtung: nicht committete Aenderungen, der beigelegte Quelltext weicht ab")
    fuehre_aus("git", "archive", "--format=zip", "-o", ordner / "Quelltext.zip", "HEAD", cwd=WURZEL)
    system = {"win32": "Windows", "darwin": "macOS"}.get(sys.platform, "Linux")
    name = f"Raumakustik-{fassung}-{system}"
    programm = ordner / ("Raumakustik.exe" if sys.platform == "win32" else "Raumakustik")
    beginn = time.monotonic()
    with tempfile.TemporaryDirectory() as test, ThreadPoolExecutor() as nebenher:
        arbeiten = [
            nebenher.submit(pruefe, programm, Path(test)),
            nebenher.submit(shutil.make_archive, ziel / name, "zip", ziel, "Raumakustik"),
        ]
        if wahl.wix:
            msi = ziel / f"{name}.msi"
            arbeiten.append(nebenher.submit(baue_msi, wahl.wix.resolve(), ordner, fassung, msi))
        try:
            for arbeit in arbeiten:
                arbeit.result()
        except BaseException:
            wait(arbeiten)
            for datei in ziel.glob(f"{name}.*"):  # nichts Fehlerhaftes zum Weitergeben
                datei.unlink()
            raise
    print(f"Geprueft und verpackt in {time.monotonic() - beginn:.0f} s")
    for datei in sorted(ziel.glob(f"{name}.*")):
        print(f"{datei}  {datei.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
