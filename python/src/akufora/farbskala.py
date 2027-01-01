# SPDX-License-Identifier: GPL-3.0-or-later
"""Farbskalen fuer Karten: vordefinierte und eigene (Pflichtenheft, "Mappings im Detail")."""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

STANDARD = "turbo"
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

# Unterschiede: je Stufe eine Farbe, von der Mitte nach aussen
_WENIGER = ("#b6d5f8", "#6aabf1", "#257de0", "#0f4a96")
_MEHR = ("#f8c3c3", "#ee8383", "#dc3c3d", "#8c1b1c")
_GLEICH = "#efefef"

FORMAT = "akufora-farbskalen"
_FORMATE = (FORMAT, "raumakustik-farbskalen")  # frueherer Name des Programms
VERSION = 1


def _farbe(text: str) -> str:
    if not re.fullmatch("#[0-9a-fA-F]{6}", str(text)):
        raise ValueError(f"'{text}' ist keine Farbe wie #1757ac")
    return str(text).lower()


#: Woran sich das Ziel eines Toleranzbands ausrichten laesst
BEZUEGE = ("mittel", "median")


@dataclass(frozen=True)
class Toleranzband:
    """Bereich um einen Zielwert, in der Karte einheitlich gefaerbt, z. B. 92 dB -3/+1 dB.

    unter, ueber: erlaubte Abweichung nach unten und oben, nicht negativ.
    bezug: "mittel" oder "median", dann folgt das Ziel den Werten jeder Karte, siehe `fuer`; ziel
        ist so lange ohne Bedeutung und darf fehlen.
    farbe_unter, farbe_ueber: eigene Farben fuer Werte neben dem Band ("zu leise", "zu laut"); ohne
        Angabe behalten sie die Farbskala.
    """

    ziel: float | None = None
    unter: float = 2.0
    ueber: float = 2.0
    farbe: str = "#0aac23"
    farbe_unter: str | None = None
    farbe_ueber: str | None = None
    bezug: str | None = None

    def __post_init__(self):
        if self.bezug not in (None, *BEZUEGE):
            raise ValueError("bezug muss mittel oder median sein")
        if self.ziel is None:
            if self.bezug is None:
                raise ValueError("Toleranzband braucht ein Ziel")
            object.__setattr__(self, "ziel", 0.0)
        if not (np.isfinite([self.ziel, self.unter, self.ueber]).all()):
            raise ValueError("Toleranzband braucht endliche Zahlen")
        if self.unter < 0 or self.ueber < 0 or self.unter + self.ueber == 0:
            raise ValueError("Toleranzband braucht nicht negative Abweichungen und eine Breite")
        for name in ("farbe", "farbe_unter", "farbe_ueber"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, _farbe(getattr(self, name)))

    @property
    def grenzen(self) -> tuple[float, float]:
        """Untere und obere Grenze, beide gehoeren zum Band."""
        return self.ziel - self.unter, self.ziel + self.ueber

    def fuer(self, werte, gewichte=None, stellen: int = 1) -> "Toleranzband":
        """Mit dem Ziel zu diesen Werten, gerundet auf stellen; ohne bezug unveraendert.

        gewichte: etwa die Quadratmeter je Platz, wie bei `publikum.flaechenstatistik`.
        """
        werte = np.asarray(werte, dtype=float)
        da = np.isfinite(werte)
        if self.bezug is None or not da.any():
            return self
        gewichte = np.ones(len(werte)) if gewichte is None else np.asarray(gewichte, dtype=float)
        if self.bezug == "mittel":
            ziel = np.average(werte[da], weights=gewichte[da])
        else:
            ziel = median(werte[da], gewichte[da])
        return replace(self, ziel=round(float(ziel), stellen))


def median(werte: np.ndarray, gewichte: np.ndarray) -> float:
    """Wert, unter und ueber dem gleich viel Gewicht liegt."""
    folge = np.argsort(werte)
    werte, summe = werte[folge], np.cumsum(gewichte[folge])
    haelfte = summe[-1] / 2
    nah = 1e-9 * summe[-1]
    unten = np.searchsorted(summe, haelfte - nah)
    oben = np.searchsorted(summe, haelfte + nah, side="right")
    return float((werte[unten] + werte[oben]) / 2)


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
            raise ValueError(f"Name '{self.name}' fehlt oder gehört zu einer vordefinierten Skala")
        farben = tuple(_farbe(f) for f in self.farben)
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
                raise ValueError(f"Farbskala '{self.name}': Werte müssen aufsteigen")
            object.__setattr__(self, "werte", werte)
        object.__setattr__(self, "farben", farben)


def differenzskala(differenz, stufe: float = 1.0) -> Farbskala:
    """Symmetrische Skala: blau weniger, rot mehr, grau hoechstens eine halbe Stufe Unterschied.

    Hoechstens vier Stufen je Seite; gleiche Unterschiede haben bei gleicher stufe in jeder Karte
    dieselbe Farbe.
    """
    if not 0 < stufe < np.inf:
        raise ValueError("Stufe muss größer 0 sein")
    differenz = np.abs(np.asarray(differenz, dtype=float))
    groesste = np.max(differenz, where=np.isfinite(differenz), initial=0.0)
    n = int(np.clip(np.ceil(groesste / stufe - 0.5 - 1e-9), 1, len(_MEHR)))
    farben = [*_WENIGER[:n][::-1], _GLEICH, *_MEHR[:n]]
    grenzen = (np.arange(2 * n + 2) - n - 0.5) * stufe
    return Farbskala("Differenz", farben, grenzen, stufig=True)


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
    if not isinstance(daten, dict) or daten.get("format") not in _FORMATE:
        raise ValueError(f"{pfad} enthält keine Farbskalen")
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
