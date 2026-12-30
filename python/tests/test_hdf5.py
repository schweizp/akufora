# SPDX-License-Identifier: GPL-3.0-or-later
"""Eine Projektdatei darf keine anderen Dateien des Rechners in das Projekt holen."""

import io
import zipfile

import h5py
import numpy as np
import pytest

from akufora import Projekt, Quelle, lade_projekt
from akufora.gehaeuse import lade_gehaeuse
from akufora.geometrie import Material, quader
from akufora.hdf5 import hole, pruefe_verweise
from akufora.lautsprecher import (
    RASTERFORM,
    Ballon,
    Lautsprecher,
    lade_lautsprecher,
    speichere_lautsprecher,
)


def _box():
    ballon = Ballon(np.ones((*RASTERFORM, 28), dtype=complex))
    return Lautsprecher("Box", np.full(28, 90.0), ballon, (100, 10_000), "frei", "Test")


@pytest.fixture
def geheim(tmp_path):
    datei = tmp_path / "geheim.txt"
    datei.write_bytes(b"streng geheim " * 100)
    return datei


def ersetze_durch_verweis(gruppe, name, geheim):
    form = gruppe[name].shape
    del gruppe[name]
    gruppe.create_dataset(name, form, "u1", external=[(str(geheim), 0, h5py.h5f.UNLIMITED)])


def verfaelscht(quelle, ziel, geheim, innen="ergebnisse.h5"):
    """Projektdatei, in der das erste Feld eines Ergebnisses auf `geheim` zeigt."""
    with zipfile.ZipFile(quelle) as alt, zipfile.ZipFile(ziel, "w") as neu:
        for name in alt.namelist():
            inhalt = alt.read(name)
            if name == innen:
                puffer = io.BytesIO(inhalt)
                with h5py.File(puffer, "r+") as datei:
                    gruppe = datei[next(iter(datei))]
                    feld = next(n for n in gruppe if gruppe[n].ndim)
                    ersetze_durch_verweis(gruppe, feld, geheim)
                inhalt = puffer.getvalue()
            neu.writestr(name, inhalt)


def test_ergebnis(tmp_path, geheim):
    p = Projekt("Saal", quader(12, 8, 5, Material("Putz", 0.2)))
    p.quellen, p.punkte_m["Mitte"] = {"L": Quelle((1, 4, 3))}, (8, 4, 1.2)
    p.berechne("Direkt", "direktschall")
    p.speichere(tmp_path / "gut.akufora")
    assert lade_projekt(tmp_path / "gut.akufora").ist_aktuell("Direkt")
    verfaelscht(tmp_path / "gut.akufora", tmp_path / "boese.akufora", geheim)
    with pytest.raises(ValueError, match="andere Dateien"):
        lade_projekt(tmp_path / "boese.akufora")


def test_lautsprecher_und_gehaeuse(tmp_path, geheim):
    pfad = tmp_path / "box.h5"
    speichere_lautsprecher(_box(), pfad)
    lade_lautsprecher(pfad)
    with h5py.File(pfad, "r+") as datei:
        ersetze_durch_verweis(datei, "betrag", geheim)
    with pytest.raises(ValueError, match="andere Dateien"):
        lade_lautsprecher(pfad)
    pfad = tmp_path / "gehaeuse.h5"
    with h5py.File(pfad, "w") as datei:
        datei.attrs.update(format="akufora-gehaeuse", formatversion=1)
        datei["dreiecke"] = np.zeros(3)
        ersetze_durch_verweis(datei, "dreiecke", geheim)
    with pytest.raises(ValueError):
        lade_gehaeuse(pfad)


def test_alle_arten_von_verweisen(tmp_path, geheim):
    with h5py.File(tmp_path / "andere.h5", "w") as andere:
        andere["x"] = np.arange(3)
    with h5py.File(tmp_path / "x.h5", "w") as datei:
        datei["gut/zahl"] = 5
        datei["aussen"] = h5py.ExternalLink("andere.h5", "x")
        datei["weich"] = h5py.SoftLink("/aussen")
        lage = h5py.VirtualLayout((3,), "i8")
        lage[:] = h5py.VirtualSource("andere.h5", "x", (3,))
        datei.create_virtual_dataset("virtuell", lage)
        datei.create_dataset("roh", (4,), "u1", external=[(str(geheim), 0, 4)])
        for name in ("aussen", "weich", "virtuell", "roh", "fehlt"):
            with pytest.raises(ValueError):
                hole(datei, name)
        assert hole(hole(datei, "gut"), "zahl")[()] == 5
    with pytest.raises(ValueError, match="andere Dateien"):
        pruefe_verweise(tmp_path / "x.h5")
    pruefe_verweise(tmp_path / "andere.h5")
    pruefe_verweise(geheim)  # kein HDF5: das sagt danach die eigentliche Lesefunktion
