# SPDX-License-Identifier: GPL-3.0-or-later
"""Fehler fremder Dateien und des Systems in verstaendlichen Worten."""

import errno
from pathlib import Path

_SYSTEM = {
    errno.EACCES: "Kein Zugriff. Vielleicht ist die Datei schreibgeschützt oder in einem anderen "
    "Programm geöffnet.",
    errno.ENOENT: "Die Datei oder ihr Ordner fehlt.",
    errno.ENOSPC: "Auf dem Datenträger ist kein Platz mehr.",
    errno.EROFS: "Der Datenträger ist schreibgeschützt.",
}
_SYSTEM[errno.EPERM] = _SYSTEM[errno.EACCES]


def fehlertext(fehler: Exception, pfad: str | Path | None = None) -> str:
    """Grund eines Fehlers; pfad steht schon in der Meldung und wird auf den Namen gekuerzt."""
    text = str(fehler) or type(fehler).__name__
    if isinstance(fehler, OSError):
        if fehler.errno in _SYSTEM:
            return _SYSTEM[fehler.errno]
        if fehler.errno is None or fehler.errno < 0:  # aus den Bibliotheken fuer SOFA und HDF5
            return (
                "Die Datei ist beschädigt oder hat ein anderes Format, als ihre Endung sagt.\n\n"
                f"Technische Angabe: {_kuerze(text, pfad)}"
            )
    if isinstance(fehler, KeyError) and fehler.args:
        return f"Die Angabe „{fehler.args[0]}“ fehlt."
    return _kuerze(text, pfad)


def _kuerze(text: str, pfad: str | Path | None) -> str:
    if pfad is None:
        return text
    for lang in (str(pfad).replace("\\", "\\\\"), str(pfad)):
        text = text.replace(lang, Path(pfad).name)
    return text
