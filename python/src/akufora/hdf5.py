# SPDX-License-Identifier: GPL-3.0-or-later
"""HDF5 aus fremder Hand lesen, ohne dass die Datei auf andere Dateien des Rechners zugreift.

HDF5 kennt Verweise auf fremde Dateien und verfolgt sie beim Lesen von selbst. Ein boesartiges
Projekt holte sich so den Inhalt beliebiger Dateien als "Messwerte", und wer es weitergibt, gaebe
sie mit. Akufora schreibt solche Verweise nie.
"""

from pathlib import Path

import h5py


def hole(gruppe: h5py.Group, name: str) -> h5py.Dataset | h5py.Group:
    """Eintrag einer Gruppe; ValueError, wenn er auf etwas ausserhalb verweist."""
    if name not in gruppe:
        raise ValueError(f"{name} fehlt in der Datei")
    eintrag = gruppe[name] if _ist_eigener(gruppe, name) else None
    if isinstance(eintrag, h5py.Dataset) and (eintrag.external or eintrag.is_virtual):
        eintrag = None
    if not isinstance(eintrag, h5py.Dataset | h5py.Group):
        raise ValueError("Die Datei verweist auf andere Dateien und wird nicht gelesen")
    return eintrag


def _ist_eigener(gruppe: h5py.Group, name: str) -> bool:
    return isinstance(gruppe.get(name, getlink=True), h5py.HardLink)


def pruefe_verweise(pfad: str | Path):
    """Fuer Dateien, die eine andere Bibliothek liest; ValueError bei Verweisen nach aussen."""
    if not h5py.is_hdf5(pfad):
        return
    with h5py.File(pfad, "r") as datei:
        offen, gesehen = [datei], set()
        while offen:
            gruppe = offen.pop()
            for name in gruppe:
                eintrag = hole(gruppe, name)
                if isinstance(eintrag, h5py.Group) and eintrag.id not in gesehen:
                    gesehen.add(eintrag.id)
                    offen.append(eintrag)
