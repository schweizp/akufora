# SPDX-License-Identifier: GPL-3.0-or-later
"""Ausschnitt eines Diagramms oder einer Karte: andere Achsen, sonst dasselbe Bild.

    sicht = Ausschnitt(x=(0, 50))
    with zeige_ausschnitt(sicht):
        projekt.zeichne_reflektogramm("Mitte", "anfang.png")

Wer ein Bild zeichnet, ruft `beschneide`, sobald die Grenzen der Achse stehen, und am Ende
`speichere`. Bilder ohne solche Achsen (Ballon, Polardiagramm, 3D-Ansicht) werden als Ganzes
vergroessert; x und y sind dort Anteile der Breite und Hoehe von 0 bis 1, von links und unten.

Was sich an einer Zeichenflaeche ablesen laesst, meldet `lesbar`; danach gibt `Ausschnitt.lies` die
Werte an einem Punkt des Bildes.
"""

import math
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np

LUPE_MAX = 20.0  # so weit lassen sich Bilder ohne Achsen hoechstens vergroessern
RAND_ZOLL = 0.1  # wie matplotlib mit bbox_inches="tight"


class Stelle(NamedTuple):
    """Werte an einem Punkt des Bildes. ort: wo der abgelesene Punkt genau liegt, sonst None."""

    text: str
    ort: tuple[float, float] | None = None


#: (x, y, Breite und Hoehe eines Bildpunkts) in Einheiten der Achsen -> was dort steht
Leser = Callable[[float, float, float, float], Stelle | None]


class _Ablesung(NamedTuple):
    """feld: links, unten, rechts, oben als Anteil des ganzen Bildes; x, y: Grenzen darin."""

    feld: tuple[float, float, float, float]
    x: tuple[float, float]
    y: tuple[float, float]
    log_x: bool
    lies: Leser


@dataclass
class Ausschnitt:
    """x, y: gewuenschte Grenzen, None fuer die ueblichen. Nach dem Zeichnen die wirklichen.

    Das Uebrige steht erst nach dem Zeichnen fest:
    ganz_x, ganz_y: uebliche Grenzen. log_x: logarithmische Achse.
    felder: je Zeichenflaeche links, unten, rechts, oben als Anteil des Bildes, ab links unten.
    gekoppelt: gleicher Massstab auf beiden Achsen. fest_y: y laesst sich nicht aendern.
    lupe: das Bild hat keine Achsen, x und y sind Anteile des ganzen Bildes.
    name_x, name_y: Beschriftung, leer, wo Zahlen auf der Achse nichts sagen.
    """

    x: tuple[float, float] | None = None
    y: tuple[float, float] | None = None
    ganz_x: tuple[float, float] = (0.0, 1.0)
    ganz_y: tuple[float, float] = (0.0, 1.0)
    felder: list[tuple[float, float, float, float]] = field(default_factory=list)
    log_x: bool = False
    gekoppelt: bool = False
    fest_y: bool = False
    lupe: bool = False
    name_x: str = ""
    name_y: str = ""
    _achsen: list = field(default_factory=list, repr=False)
    _lesbar: list = field(default_factory=list, repr=False)
    _ablesungen: list[_Ablesung] = field(default_factory=list, repr=False)

    @property
    def ganz(self) -> bool:
        """Ob das ganze Bild zu sehen ist."""
        paare = ((self.x, self.ganz_x), (self.y, self.ganz_y))
        return all(w is None or np.allclose(w, g, rtol=1e-6, atol=1e-9) for w, g in paare)

    def lies(self, links: float, unten: float, breite: float, hoehe: float) -> Stelle | None:
        """Was an einem Punkt des gezeigten Bildes steht; alles als Anteil des Bildes.

        breite, hoehe: eines Bildpunkts auf dem Bildschirm, fuer Punkte dicht beieinander.
        """
        (x0, x1), (y0, y1) = (self.x, self.y) if self.lupe else ((0.0, 1.0), (0.0, 1.0))
        ort = np.array([x0 + links * (x1 - x0), y0 + unten * (y1 - y0)])
        pixel = np.array([breite * (x1 - x0), hoehe * (y1 - y0)])
        for feld, x, y, log_x, lies in reversed(self._ablesungen):
            ecke, groesse = np.array(feld[:2]), np.subtract(feld[2:], feld[:2])
            anteil = (ort - ecke) / groesse
            if not ((anteil >= 0) & (anteil <= 1)).all():
                continue
            grenzen = np.array([np.log10(x) if log_x else x, y], dtype=float)
            laenge = np.ptp(grenzen, axis=1)
            weite = grenzen[:, 1] - grenzen[:, 0]
            (wo_x, wo_y), (je_x, je_y) = grenzen[:, 0] + anteil * weite, pixel / groesse * laenge
            if log_x:
                wo_x = 10**wo_x
                je_x *= wo_x * math.log(10)
            stelle = lies(float(wo_x), float(wo_y), float(je_x), float(je_y))
            if stelle is None or stelle.ort is None:
                return stelle
            px, py = stelle.ort
            anteil = (np.array([math.log10(px) if log_x else px, py]) - grenzen[:, 0]) / weite
            if not ((anteil >= 0) & (anteil <= 1)).all():
                return Stelle(stelle.text)
            px, py = (ecke + anteil * groesse - (x0, y0)) / (x1 - x0, y1 - y0)
            return Stelle(stelle.text, (float(px), float(py)))
        return None


_SICHT: ContextVar[Ausschnitt | None] = ContextVar("ausschnitt", default=None)


@contextmanager
def zeige_ausschnitt(ausschnitt: Ausschnitt | None):
    """Bilder in diesem Block zeigen den Ausschnitt; er erfaehrt dabei die Lage der Achsen."""
    marke = _SICHT.set(ausschnitt)
    try:
        yield
    finally:
        _SICHT.reset(marke)


def _pruefe(grenzen, log: bool = False):
    a, b = (float(w) for w in grenzen)
    if not (np.isfinite([a, b]).all() and a < b):
        raise ValueError("Ein Ausschnitt braucht zwei aufsteigende Grenzen")
    if log and a <= 0:
        raise ValueError("Die Frequenzachse beginnt über 0 Hz")
    return a, b


def _wie_im_bild(grenzen, ganz_laenge: float, faktor: float) -> tuple[float, float]:
    """Um die Mitte so lang wie die andere Achse, im Verhaeltnis des ganzen Bildes."""
    mitte, halb = sum(grenzen) / 2, ganz_laenge * faktor / 2
    return mitte - halb, mitte + halb


def beschneide(
    achse, gekoppelt: bool = False, fest_y: bool = False, namen: tuple[bool, bool] = (True, True)
):
    """Setzt die gewuenschten Grenzen; aufrufen, sobald die ueblichen gesetzt sind.

    namen: ob sich x und y als Zahlen angeben lassen.
    Mehrere Achsen eines Bildes brauchen dieselben Grenzen und zeigen denselben Ausschnitt.
    """
    sicht = _SICHT.get()
    if sicht is None:
        return
    sicht.ganz_x, sicht.ganz_y = (
        tuple(float(w) for w in g) for g in (achse.get_xlim(), achse.get_ylim())
    )
    sicht.log_x, sicht.gekoppelt = achse.get_xscale() == "log", gekoppelt
    sicht.fest_y, sicht.lupe = fest_y, False
    x = sicht.ganz_x if sicht.x is None else _pruefe(sicht.x, sicht.log_x)
    y = sicht.ganz_y if sicht.y is None or fest_y else _pruefe(sicht.y)
    if gekoppelt:
        laengen = [g[1] - g[0] for g in (sicht.ganz_x, sicht.ganz_y)]
        faktoren = (x[1] - x[0]) / laengen[0], (y[1] - y[0]) / laengen[1]
        gewollt = [f for f, w in zip(faktoren, (sicht.x, sicht.y), strict=True) if w is not None]
        faktor = max(gewollt, default=1.0)
        x, y = (_wie_im_bild(w, g, faktor) for w, g in zip((x, y), laengen, strict=True))
    sicht.x, sicht.y = x, y
    achse.set_xlim(x)
    achse.set_ylim(y)
    sicht._achsen.append((achse, namen))


def lesbar(achse, lies: Leser, grenzen: tuple | None = None):
    """Nach dem Zeichnen gibt `Ausschnitt.lies` an dieser Zeichenflaeche, was lies dazu sagt.

    lies darf das Bild nicht festhalten und spricht spaeter die Sprache, die jetzt gilt.
    grenzen: ((links, rechts), (unten, oben)) statt der Grenzen der Achse.
    """
    if (sicht := _SICHT.get()) is not None:
        umfeld = copy_context()
        sicht._lesbar.append((achse, lambda *wo: umfeld.run(lies, *wo), grenzen))


def _ort_im_bild(achse, bild, rahmen) -> tuple[float, float, float, float]:
    """Links, unten, rechts, oben einer Zeichenflaeche als Anteil des Rahmens."""
    achse.apply_aspect()
    ort = achse.get_window_extent().transformed(bild.dpi_scale_trans.inverted())
    return tuple(((np.array([ort.min, ort.max]) - rahmen.min) / rahmen.size).ravel().tolist())


def _rahmen(bild):
    """Was `savefig` mit bbox_inches="tight" ausgibt, in Zoll."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    leinwand = bild.canvas if hasattr(bild.canvas, "get_renderer") else FigureCanvasAgg(bild)
    return bild.get_tightbbox(leinwand.get_renderer()).padded(RAND_ZOLL)


def speichere(bild, pfad):
    """Schreibt das Bild ohne leeren Rand und merkt sich im Ausschnitt, wo die Achsen liegen.

    Rueckgabe: der Rahmen in Zoll.
    """
    sicht, rahmen = _SICHT.get(), _rahmen(bild)
    if sicht is None:
        bild.savefig(pfad, bbox_inches=rahmen)
        return rahmen
    sicht._ablesungen = [
        _Ablesung(
            _ort_im_bild(achse, bild, rahmen), *(grenzen or (achse.get_xlim(), achse.get_ylim())),
            grenzen is None and achse.get_xscale() == "log", lies,
        )
        for achse, lies, grenzen in sicht._lesbar
    ]  # fmt: skip
    sicht._lesbar = []  # haelt wie _achsen sonst das ganze Bild im Speicher
    if sicht._achsen:
        sicht.felder = [_ort_im_bild(achse, bild, rahmen) for achse, _ in sicht._achsen]
        mit_x, mit_y = sicht._achsen[0][1]
        sicht.name_x = sicht._achsen[0][0].get_xlabel() if mit_x else ""
        sicht.name_y = sicht._achsen[0][0].get_ylabel() if mit_y else ""
        sicht._achsen = []  # haelt sonst das ganze Bild im Speicher
        bild.savefig(pfad, bbox_inches=rahmen)
        return rahmen
    sicht.lupe, sicht.gekoppelt, sicht.fest_y, sicht.log_x = True, True, False, False
    sicht.ganz_x = sicht.ganz_y = (0.0, 1.0)
    sicht.felder, sicht.name_x, sicht.name_y = [(0.0, 0.0, 1.0, 1.0)], "", ""
    sicht.x, sicht.y = (_pruefe(w or (0.0, 1.0)) for w in (sicht.x, sicht.y))
    _speichere_teil(bild, pfad, rahmen, sicht)
    return rahmen


def _speichere_teil(bild, pfad, rahmen, sicht):
    """Ein Teil des Bildes mit so vielen Bildpunkten wie sonst das ganze."""
    from matplotlib import rcParams
    from matplotlib.transforms import Bbox

    ecken = np.array([sicht.x, sicht.y]).T * rahmen.size + rahmen.min
    faktor = min(1 / max(sicht.x[1] - sicht.x[0], sicht.y[1] - sicht.y[0]), LUPE_MAX)
    dpi = rcParams["savefig.dpi"]
    dpi = bild.dpi if dpi == "figure" else dpi
    bild.savefig(pfad, bbox_inches=Bbox(ecken), dpi=dpi * max(faktor, 1.0))
