# SPDX-License-Identifier: GPL-3.0-or-later
"""Farbskalen fuer Karten: vordefinierte und eigene (Pflichtenheft, "Mappings im Detail")."""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

STANDARD = "blau"
_BLAU = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")
#: Name -> Farben von unten nach oben oder Name der Skala in matplotlib. Jet und Turbo trennen
#: feine Unterschiede gut; blau, viridis und cividis sind auch bei Farbsehschwaeche und in
#: Graustufen lesbar.
VORDEFINIERT: dict[str, tuple[str, ...] | str] = {
    "blau": _BLAU,
    "viridis": "viridis",
    "cividis": "cividis",
    "turbo": "turbo",
    "jet": "jet",
}

FORMAT = "raumakustik-farbskalen"
VERSION = 1


@dataclass(frozen=True)
class Farbskala:
    """Eigene Farbskala.

    farben: "#rrggbb" von unten nach oben.
    werte: ohne Angabe verteilen sich die Farben gleichmaessig ueber den Bereich der Karte. Sonst
        aufsteigend, ein Wert je Farbe mit fliessendem Uebergang dazwischen; bei stufig=True die
        Grenzen der Stufen, also ein Wert mehr als Farben. Werte darunter und darueber bekommen
        die erste bzw. letzte Farbe.
    """

    name: str
    farben: Sequence[str]
    werte: Sequence[float] | None = None
    stufig: bool = False

    def __post_init__(self):
        if not self.name.strip() or self.name.casefold() in VORDEFINIERT:
            raise ValueError(f"Name '{self.name}' fehlt oder gehoert zu einer vordefinierten Skala")
        farben = tuple(str(f).lower() for f in self.farben)
        for farbe in farben:
            if not re.fullmatch("#[0-9a-f]{6}", farbe):
                raise ValueError(f"Farbskala '{self.name}': '{farbe}' ist keine Farbe wie #1757ac")
        if len(farben) < (1 if self.stufig else 2):
            raise ValueError(f"Farbskala '{self.name}' hat zu wenige Farben")
        if self.werte is None:
            if self.stufig:
                raise ValueError(f"Farbskala '{self.name}': Stufen brauchen Werte als Grenzen")
        else:
            werte = tuple(float(w) for w in self.werte)
            if len(werte) != len(farben) + self.stufig:
                raise ValueError(
                    f"Farbskala '{self.name}': {len(farben)} Farben brauchen "
                    f"{len(farben) + self.stufig} Werte"
                )
            if not np.all(np.isfinite(werte)) or np.any(np.diff(werte) <= 0):
                raise ValueError(f"Farbskala '{self.name}': Werte muessen aufsteigen")
            object.__setattr__(self, "werte", werte)
        object.__setattr__(self, "farben", farben)


def als_json(skala: Farbskala) -> dict:
    daten = {"name": skala.name, "farben": list(skala.farben)}
    if skala.werte is not None:
        daten |= {"werte": list(skala.werte), "stufig": bool(skala.stufig)}
    return daten


def speichere_farbskalen(skalen: Mapping[str, Farbskala], pfad: str | Path):
    daten = {"format": FORMAT, "version": VERSION}
    daten["farbskalen"] = [als_json(s) for s in skalen.values()]
    text = json.dumps(daten, ensure_ascii=False, indent=1)
    Path(pfad).write_text(text + "\n", encoding="utf-8", newline="\n")


def lade_farbskalen(pfad: str | Path) -> dict[str, Farbskala]:
    daten = json.loads(Path(pfad).read_text(encoding="utf-8"))
    if not isinstance(daten, dict) or daten.get("format") != FORMAT:
        raise ValueError(f"{pfad} enthaelt keine Farbskalen")
    if daten["version"] > VERSION:
        raise ValueError(f"Format {daten['version']} ist neuer als dieses Programm ({VERSION})")
    return {s["name"]: Farbskala(**s) for s in daten["farbskalen"]}


def _verlauf(skala: Farbskala | str):
    """Fliessende matplotlib-Farbtabelle ueber 0 bis 1."""
    from matplotlib import colormaps
    from matplotlib.colors import LinearSegmentedColormap

    farben = skala.farben if isinstance(skala, Farbskala) else VORDEFINIERT.get(skala)
    if farben is None:
        raise ValueError(f"Farbskala '{skala}' gibt es nicht: {', '.join(VORDEFINIERT)}")
    if isinstance(farben, str):
        return colormaps[farben]
    werte = getattr(skala, "werte", None)
    lage = np.linspace(0, 1, len(farben))
    if werte is not None:
        lage = (np.array(werte) - werte[0]) / (werte[-1] - werte[0])
    return LinearSegmentedColormap.from_list("eigene", list(zip(lage, farben, strict=True)), N=1024)


def farbzuordnung(skala: Farbskala | str, grenzen: np.ndarray, werte, stufenlos: bool, fehlt: str):
    """Farbtabelle, Norm, Beschriftungswerte und Pfeile der Legende fuer matplotlib.

    grenzen: Stufengrenzen der Karte; eine Skala mit eigenen Werten ersetzt sie.
    fehlt: Farbe fuer nan.
    """
    from matplotlib.colors import BoundaryNorm, ListedColormap, Normalize

    eigene = isinstance(skala, Farbskala) and skala.werte is not None
    if eigene:
        grenzen, stufenlos = np.array(skala.werte), not skala.stufig
    unter, ueber = np.any(werte < grenzen[0]), np.any(werte > grenzen[-1])
    pfeile = {(0, 0): "neither", (1, 0): "min", (0, 1): "max", (1, 1): "both"}[unter, ueber]
    if stufenlos:
        farben, norm = _verlauf(skala), Normalize(grenzen[0], grenzen[-1])
    elif eigene:
        farben = ListedColormap(skala.farben)
        farben = farben.with_extremes(under=skala.farben[0], over=skala.farben[-1])
        norm = BoundaryNorm(grenzen, farben.N)
    else:
        stufen = max(len(grenzen) - 1 + int(unter) + int(ueber), 2)
        farben = ListedColormap(_verlauf(skala)(np.linspace(0, 1, stufen)))
        norm = BoundaryNorm(grenzen, stufen, extend=pfeile)
    return farben.with_extremes(
        bad=fehlt, under=farben.get_under(), over=farben.get_over()
    ), norm, grenzen, pfeile  # fmt: skip
