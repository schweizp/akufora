# SPDX-License-Identifier: GPL-3.0-or-later
"""Prototyp der Akustik-Simulation fuer Veranstaltungssaele (Ausbaustufe 1)."""

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import Quelle, kugel, niere, schalldruck, summenpegel, terzpegel
from raumakustik.geometrie import Material, Polygon, Raum, extrusion, quader
from raumakustik.luft import Luft
from raumakustik.spiegelquellen import (
    reflektogramm,
    schalldruck_mit_reflexionen,
    spiegelquellen,
    terzpegel_mit_reflexionen,
)
from raumakustik.statistik import (
    absorptionsflaeche,
    nachhallzeit_eyring,
    nachhallzeit_sabine,
    schroeder_frequenz,
)

__all__ = [
    "Luft",
    "Material",
    "Polygon",
    "Quelle",
    "Raum",
    "TERZ_MITTENFREQUENZEN",
    "absorptionsflaeche",
    "extrusion",
    "kugel",
    "nachhallzeit_eyring",
    "nachhallzeit_sabine",
    "niere",
    "quader",
    "reflektogramm",
    "schalldruck",
    "schalldruck_mit_reflexionen",
    "schroeder_frequenz",
    "spiegelquellen",
    "summenpegel",
    "terzpegel",
    "terzpegel_mit_reflexionen",
]
__version__ = "0.1.0"
