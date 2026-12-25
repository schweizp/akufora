# SPDX-License-Identifier: GPL-3.0-or-later
"""Startet PFFDTD in dessen eigener Python-Umgebung; wird von pffdtd.py aufgerufen.

Aufruf: python pffdtd_lauf.py <Ordner "python" von PFFDTD> <Arbeitsordner>

PFFDTD (Brian Hamilton, MIT) bleibt unveraendert. Zwei Anpassungen geschehen hier von aussen: Namen,
die NumPy 2 nicht mehr kennt, und gemeinsamer Speicher, der bei nur einem Prozess unnoetig ist.
"""

import os
import sys
from multiprocessing import shared_memory

import h5py
import numpy as np


class _Speicher:
    """Ersatz fuer SharedMemory innerhalb eines Prozesses."""

    def __init__(self, create=True, size=0):
        self.buf = bytearray(size)

    def close(self):
        pass

    unlink = close


def main(quelle: str, ordner: str):
    vars(np).update(bool8=np.bool_, float=float)
    shared_memory.SharedMemory = _Speicher
    sys.path.insert(0, quelle)
    os.chdir(ordner)  # PFFDTD legt Zwischendateien im aktuellen Ordner ab
    from common.room_geo import RoomGeo
    from fdtd import sim_fdtd
    from fdtd.sim_comms import SimComms
    from fdtd.sim_consts import SimConsts
    from fdtd.sim_mats import SimMats
    from voxelizer.cart_grid import CartGrid
    from voxelizer.vox_grid import VoxGrid
    from voxelizer.vox_scene import VoxScene

    with h5py.File("auftrag.h5", "r") as datei:
        c, h = datei["c"][()], datei["h"][()]
        dauer_s, mitte_hz = datei["dauer_s"][()], datei["mitte_hz"][()]
        stoffe = {name: f"{name}.h5" for name in datei["stoffe"].asstr()[...]}
        kerne = int(datei["kerne"][()])
        alle_seiten = bool(datei["alle_seiten"][()])

    raum = RoomGeo("modell.json")
    # PFFDTD rechnet c = 343,2 * sqrt(Tc / 20); so kommt genau unser c heraus
    konstanten = SimConsts(Tc=20 * (c / 343.2) ** 2, rh=50, h=h)
    konstanten.save(".")
    SimMats(".").package(stoffe, raum.mat_str, ".")
    gitter = CartGrid(h=h, offset=3.5, bmin=raum.bmin, bmax=raum.bmax)
    gitter.save(".")
    ein_aus = SimComms(".")
    ein_aus.prepare_source_pts(raum.Sxyz[0])
    ein_aus.prepare_receiver_pts(raum.Rxyz)
    ein_aus.prepare_source_signals(dauer_s, "impulse")
    # Gleicher Ricker-Puls wie in unserer FDTD statt des Einheitsimpulses
    zeit = np.arange(ein_aus.in_sigs.shape[1]) * konstanten.Ts
    a = (np.pi * mitte_hz * (zeit - 1.5 / mitte_hz)) ** 2
    anregung = (1 - 2 * a) * np.exp(-a)
    ein_aus.in_sigs = ein_aus.in_alpha[:, None] * anregung
    ein_aus._scale_source_signals()
    ein_aus.save()
    voxel = VoxGrid(raum, gitter)
    voxel.fill(Nprocs=1)
    szene = VoxScene(raum, gitter, voxel)
    szene.calc_adj(Nprocs=1)
    if alle_seiten:
        # PFFDTD wiegt je Randzelle nur die Richtung einer Wand; an Kanten fehlen die uebrigen
        szene.saf_bn = np.sum(~szene.adj_bn, axis=1).astype(float)
    szene.save(".")
    ein_aus.check_for_clashes(szene.bn_ixyz)

    sim_fdtd.MMb = 16  # Resonanzkreise je Wand, Vorgabe 12
    rechnung = sim_fdtd.SimEngine(".", nthreads=kerne)
    rechnung.load_h5_data()
    rechnung.setup_mask()
    rechnung.allocate_mem()
    rechnung.set_coeffs()
    rechnung.checks()
    rechnung.run_all(100)
    druck = (rechnung.u_out.reshape(len(raum.Rxyz), 8, -1) * ein_aus.out_alpha[:, :, None]).sum(1)
    with h5py.File("ergebnis.h5", "w") as datei:
        datei["druck"] = druck
        datei["anregung"] = anregung
        datei["zeitschritt_s"] = konstanten.Ts


if __name__ == "__main__":
    main(*sys.argv[1:])
