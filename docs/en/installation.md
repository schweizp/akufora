# Installation

[Deutsche Fassung](../installation.md)

## Windows

1. Double-click `Akufora-<version>-Windows.msi` and follow the steps. You need neither administrator rights nor Python.
2. The program is then in the Start menu as *Akufora*. Double-clicking an `.akufora` file opens the project.

**Warning at the first start:** The package is not signed. Windows therefore reports “Windows protected your PC”.
*More info → Run anyway* starts the installation. Only confirm this for packages that come directly from the project.

- **Without installing:** unpack the ZIP file and start `Akufora.exe` inside it.
- **New version:** simply install it over the old one. Projects and imported data are kept.
- **Removing:** *Settings → Apps*. Imported loudspeakers and materials remain in `%LOCALAPPDATA%\akufora`
  ([user database](benutzerdatenbank.md)).
- **For all users,** as administrator: `msiexec /i Akufora-….msi ALLUSERS=1 MSIINSTALLPERUSER=""`

**If there are problems:** Unexpected errors are recorded in `%LOCALAPPDATA%\akufora\fehlerbericht.txt`.
`Akufora.exe --selbsttest bericht.txt` shows whether the package is complete. Both files help when you give feedback.

## Linux

For 64-bit PCs (x86-64) from Ubuntu 22.04, Debian 12 or similarly recent (glibc 2.35). Python is not needed.

**Ubuntu, Debian, Linux Mint:** Install `Akufora-<version>-Linux.deb`. *Akufora* is then in the start menu, and
double-clicking an `.akufora` file opens the project.

```
sudo apt install ./Akufora-<version>-Linux.deb      # remove: sudo apt remove akufora
```

**Other distributions, or without administrator rights:** Unpack `Akufora-<version>-Linux.tar.gz` and start `./Akufora`
inside it. `./menueeintrag.sh` adds the program to the start menu, `./menueeintrag.sh --entfernen` removes it again.

- **Imported data** is in `~/.local/share/akufora` and is kept when you remove the program.
- **If there are problems:** Errors are recorded in `~/.local/share/akufora/fehlerbericht.txt`; the self-test is started with
  `akufora --selbsttest bericht.txt` or `./Akufora --selbsttest bericht.txt`.
- **Wayland:** The program runs there through XWayland, which the usual desktop environments include.

## macOS

From macOS 15, with separate packages for Apple silicon (M1 and newer) and Intel. *Apple menu → About This Mac* shows which
processor you have.

1. Open `Akufora-<version>-macOS-….dmg` and drag *Akufora* into the *Applications* folder. An arrow in the window shows
   where to.
2. Open Akufora there. macOS reports that it could not verify the program. Close the message with *Done*.
3. Open *System Settings → Privacy & Security*, scroll down and choose *Open Anyway* for Akufora, then enter your login password.
   This is needed only once per version. If the button is missing, open Akufora again: it stays for only about an hour.

**Why this message appears:** The package is not registered with Apple. Only confirm this for packages that come directly from
the project.

- **Imported data** and `fehlerbericht.txt` are in `~/Library/Application Support/akufora`.
- **Removing:** Drag Akufora from the Applications folder to the Trash.
- **Self-test:** `/Applications/Akufora.app/Contents/MacOS/Akufora --selbsttest bericht.txt`
- **Older macOS:** You can install it with [Python](oberflaeche.md).

## Building a package

### Windows

From the root folder. The [calculation core](../rechenkern.md) (German) must have been built with the preset `python-msvc`, for
the same Python version as the environment.

```
py -3.13 -m venv paket\umgebung
paket\umgebung\Scripts\pip install -r installation\anforderungen.txt
paket\umgebung\Scripts\pip install --no-deps -e python
dotnet tool install wix --version 5.0.2 --tool-path paket\wix
paket\umgebung\Scripts\python installation\bauen.py paket\bau --wix paket\wix\wix.exe
```

The script bundles the program with PyInstaller, adds licence texts and source code, runs the self-test and writes ZIP and MSI.
If the self-test fails, it stops.

### Linux

Build on the oldest system you want to support (Debian 12 with GCC 12): built on a newer one, the program does not run on older
ones. You need Git, a C++ compiler, `libxcb-cursor0` and [uv](https://docs.astral.sh/uv/) for Python 3.13; the self-test needs a
graphical desktop.

```
uv venv --python 3.13 --managed-python paket/umgebung
uv pip install --python paket/umgebung/bin/python -r installation/anforderungen.txt cmake ninja
uv pip install --python paket/umgebung/bin/python --no-deps -e python
export PATH="$PWD/paket/umgebung/bin:$PATH"
cmake --preset python -DPython_EXECUTABLE="$PWD/paket/umgebung/bin/python" && cmake --build --preset python
python installation/bauen.py paket/bau
```

The result is `.deb` and `.tar.gz`. Libraries for graphics drivers, fonts and system services come from the target computer
(`VOM_SYSTEM` in `linux_paket.py`) so that they match its drivers.

### macOS

CI builds this, you do not need a Mac: on GitHub under *Actions → Paket macOS → Run workflow*. The finished packages are then
attached to the run (*Artifacts*, 90 days). CI installs each package on a second machine, runs the self-test and opens a project
file. By hand, use the same commands as on Linux, after `export MACOSX_DEPLOYMENT_TARGET=15.0`.

### Files

| File in `installation/` | Purpose |
| --- | --- |
| `bauen.py`, `akufora.spec`, `start.py` | build script, contents and entry point of the program |
| `windows/akufora.wxs` | description of the MSI |
| `anforderungen.txt` | pinned versions of all libraries |
| `mac_paket.py`, `macos/` | `.dmg` with installation window, minimum macOS version, signature, note on the first start |
| `linux_paket.py`, `linux/` | `.deb` and `.tar.gz`, start menu, file type |
| `lizenzen/`, `lizenzhinweis.txt` | licence texts missing from the Python packages |

- **Commit before passing it on:** The enclosed source code comes from the last commit.
- **Changes:** Before a release, replace *in Arbeit* after the version in `CHANGELOG.md` with the date, likewise *in progress* in
  `CHANGELOG.en.md`. The build script encloses the files as `CHANGELOG.txt` and `CHANGELOG.en.txt`; their section also belongs in
  the text of the release on GitHub.
- **WiX 5.0.2** (MS-RL) is intentional: newer versions require a fee from some users.
- **New library or version:** test it in the development environment, then update `anforderungen.txt`.
