# SPDX-License-Identifier: GPL-3.0-or-later
"""Line-Arrays und andere Lautsprechergruppen, die gemeinsam haengen und angesteuert werden.

Jedes Element ist eine eigene Punktquelle mit seiner Richtcharakteristik; die Wirkung des Arrays
entsteht aus der phasenrichtigen Summe. Dafuer muessen die Messdaten des Elements zum einzelnen
Element gehoeren, nicht zum ganzen Array. Beugung am Nachbargehaeuse fehlt.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from raumakustik.baender import terzwerte_bei
from raumakustik.direktschall import Quelle
from raumakustik.filter import Filter, frequenzgang
from raumakustik.luft import Luft

STUETZEN = 24  # Frequenzen je Terz fuer das Fernfeld
STELLEN = 6  # Orte und Winkel gerundet: gleiche Pruefsumme auf jedem Rechner


def _runde(werte) -> tuple[float, ...]:
    return tuple(float(w) + 0.0 for w in np.round(np.asarray(werte, dtype=float), STELLEN))


def _filterfolge(filter_) -> tuple[Filter, ...]:
    return (filter_,) if hasattr(filter_, "frequenzgang") else tuple(filter_)


def _mit_ansteuerung(quelle: Quelle, gruppe, verstaerkung_db=0.0, filter_=(), **lage) -> Quelle:
    return replace(
        quelle,
        verstaerkung_db=quelle.verstaerkung_db + gruppe.verstaerkung_db + verstaerkung_db,
        verzoegerung_s=quelle.verzoegerung_s + gruppe.verzoegerung_s,
        invertiert=bool(quelle.invertiert) != bool(gruppe.invertiert),
        filter=(*quelle.filter, *gruppe.filter, *filter_),
        **lage,
    )


@dataclass(frozen=True)
class LineArray:
    """Geflogenes Array aus gleichen Elementen, vorne an den Kanten aneinander gehaengt.

    element: Quelle mit den Daten eines Elements, etwa box.quelle((0, 0, 0)). Ihr Ort und ihre
        Ausrichtung zaehlen nicht, Gain, Delay und Filter gelten zusaetzlich.
    position_m: vordere Oberkante des obersten Elements, waagrecht in der Mitte.
    hoehe_m: Hoehe eines Elements an der Vorderseite.
    splay_grad: Winkel zwischen benachbarten Elementen von oben nach unten, einer weniger als
        Elemente; positiv kruemmt das Array nach unten.
    azimut_grad, neigung_grad: Richtung des obersten Elements, Neigung positiv nach oben.
    verstaerkung_db, verzoegerung_s, invertiert, filter: fuer das ganze Array.
    gain_je_element_db, filter_je_element: zusaetzlich je Element von oben, leer oder je ein Wert.
    erlaubte_splay_grad: Winkel, die das Flugwerk zulaesst; andere lehnt das Array ab.
    """

    element: Quelle
    position_m: Sequence[float]
    hoehe_m: float
    splay_grad: Sequence[float]
    azimut_grad: float = 0.0
    neigung_grad: float = 0.0
    verstaerkung_db: float = 0.0
    verzoegerung_s: float = 0.0
    invertiert: bool = False
    filter: Sequence[Filter] = ()
    gain_je_element_db: Sequence[float] = ()
    filter_je_element: Sequence[Sequence[Filter]] = ()
    erlaubte_splay_grad: Sequence[float] | None = None

    def __post_init__(self):
        if np.shape(self.position_m) != (3,):
            raise ValueError("Position braucht genau 3 Koordinaten")
        if not self.hoehe_m > 0:
            raise ValueError("Die Elementhoehe muss groesser 0 sein")
        setze = object.__setattr__
        setze(self, "position_m", tuple(float(x) for x in self.position_m))
        setze(self, "splay_grad", tuple(float(w) for w in self.splay_grad))
        setze(self, "gain_je_element_db", tuple(float(w) for w in self.gain_je_element_db))
        setze(self, "filter", _filterfolge(self.filter))
        setze(self, "filter_je_element", tuple(_filterfolge(f) for f in self.filter_je_element))
        for name in ("gain_je_element_db", "filter_je_element"):
            if len(getattr(self, name)) not in {0, self.anzahl}:
                raise ValueError(f"{name} braucht {self.anzahl} Eintraege, einen je Element")
        if self.erlaubte_splay_grad is not None:
            erlaubt = tuple(float(w) for w in self.erlaubte_splay_grad)
            setze(self, "erlaubte_splay_grad", erlaubt)
            falsch = [w for w in self.splay_grad if not np.isclose(w, erlaubt, atol=1e-6).any()]
            if falsch:
                raise ValueError(
                    f"Splay-Winkel {', '.join(f'{w:g}' for w in falsch)} Grad laesst das Flugwerk "
                    f"nicht zu, moeglich: {', '.join(f'{w:g}' for w in erlaubt)}"
                )

    @property
    def anzahl(self) -> int:
        return len(self.splay_grad) + 1

    @property
    def neigungen_grad(self) -> np.ndarray:
        """Neigung jedes Elements von oben nach unten."""
        return self.neigung_grad - np.concatenate([[0.0], np.cumsum(self.splay_grad)])

    def _kanten_m(self) -> np.ndarray:
        """Vordere Ober- und Unterkanten von oben nach unten, (anzahl + 1, 3)."""
        a, e = np.radians(self.azimut_grad), np.radians(self.neigungen_grad)
        oben = np.stack([-np.sin(e) * np.cos(a), -np.sin(e) * np.sin(a), np.cos(e)], axis=1)
        wege = np.vstack([np.zeros(3), -self.hoehe_m * oben])
        return np.asarray(self.position_m) + np.cumsum(wege, axis=0)

    @property
    def unterkante_m(self) -> float:
        """Hoehe der vorderen Unterkante des untersten Elements, etwa fuer die Durchfahrt."""
        return float(self._kanten_m()[-1, 2])

    def elemente(self) -> dict[str, Quelle]:
        """Elemente "1", "2", ... von oben; Ort ist die Mitte der Vorderseite."""
        kanten = self._kanten_m()
        gains = self.gain_je_element_db or (0.0,) * self.anzahl
        filter_ = self.filter_je_element or ((),) * self.anzahl
        return {
            str(i + 1): _mit_ansteuerung(
                self.element, self, gains[i], filter_[i],
                position_m=_runde((kanten[i] + kanten[i + 1]) / 2),
                azimut_grad=_runde([self.azimut_grad])[0],
                elevation_grad=_runde([neigung])[0],
            )
            for i, neigung in enumerate(self.neigungen_grad)
        }  # fmt: skip


@dataclass(frozen=True)
class Gruppe:
    """Beliebig angeordnete Quellen, etwa ein Sub-Array, gemeinsam bewegt und angesteuert.

    quellen: Orte in m und Richtungen im System der Gruppe, x ist vorne.
    position_m: Ort des Nullpunkts der Gruppe im Raum. azimut_grad: Drehung um die Senkrechte.
    verstaerkung_db, verzoegerung_s, invertiert, filter: zusaetzlich fuer alle Quellen.
    """

    quellen: Mapping[str, Quelle]
    position_m: Sequence[float] = (0.0, 0.0, 0.0)
    azimut_grad: float = 0.0
    verstaerkung_db: float = 0.0
    verzoegerung_s: float = 0.0
    invertiert: bool = False
    filter: Sequence[Filter] = ()

    def __post_init__(self):
        if np.shape(self.position_m) != (3,):
            raise ValueError("Position braucht genau 3 Koordinaten")
        if not self.quellen:
            raise ValueError("Eine Gruppe braucht mindestens eine Quelle")
        object.__setattr__(self, "position_m", tuple(float(x) for x in self.position_m))
        object.__setattr__(self, "quellen", dict(self.quellen))
        object.__setattr__(self, "filter", _filterfolge(self.filter))

    def elemente(self) -> dict[str, Quelle]:
        a = np.radians(self.azimut_grad)
        drehung = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        return {
            name: _mit_ansteuerung(
                q, self,
                position_m=_runde(np.asarray(self.position_m) + drehung @ q.position_m),
                azimut_grad=_runde([q.azimut_grad + self.azimut_grad])[0],
            )
            for name, q in self.quellen.items()
        }  # fmt: skip


def fernfeld(
    elemente: Sequence[Quelle], luft: Luft | None = None, terzmittel: bool = True
) -> Quelle:
    """Eine Quelle mit der Richtwirkung der ganzen Gruppe in grosser Entfernung.

    Zum Zeichnen von Ballon und Polardiagramm. Ihre Achse ist die mittlere Richtung der Elemente.
    Nahe an der Gruppe ist das Muster anders. terzmittel: Effektivwert ueber die Terz um jede
    Frequenz, ohne Phase; sonst komplex bei genau dieser Frequenz.
    """
    elemente = list(elemente)
    c = (luft or Luft()).schallgeschwindigkeit_m_s
    orte = np.array([q.position_m for q in elemente], dtype=float)
    mitte = orte.mean(axis=0)
    achse = np.sum([q.drehmatrix()[:, 0] for q in elemente], axis=0)
    if np.linalg.norm(achse) < 1e-6:
        achse = np.array([1.0, 0.0, 0.0])
    azimut = np.degrees(np.arctan2(achse[1], achse[0]))
    neigung = np.degrees(np.arctan2(achse[2], np.hypot(*achse[:2])))
    traeger = Quelle(mitte, 0.0, azimut_grad=azimut, elevation_grad=neigung)

    def muster(richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
        f = np.asarray(frequenz_hz, dtype=float)
        raumrichtung = np.asarray(richtung) @ traeger.drehmatrix().T
        summe = np.zeros((len(raumrichtung), len(f)), dtype=complex)
        for q, ort in zip(elemente, orte, strict=True):
            pegel = terzwerte_bei(q.pegel_1m_db, f) + q.verstaerkung_db
            zeit = q.verzoegerung_s - raumrichtung @ (ort - mitte) / c
            anteil = q.richtcharakteristik(raumrichtung @ q.drehmatrix(), f)
            anteil = anteil * 10 ** (pegel / 20) * frequenzgang(q.filter, f)
            anteil = anteil * np.exp(-2j * np.pi * np.outer(zeit, f))
            summe += -anteil if q.invertiert else anteil
        return summe

    def gemittelt(richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
        lagen = (np.arange(STUETZEN) + 0.5) / STUETZEN - 0.5  # gleich verteilt ueber die Terz
        energie = [np.abs(muster(richtung, frequenz_hz * 10 ** (x / 10))) ** 2 for x in lagen]
        return np.sqrt(np.mean(energie, axis=0))

    return replace(traeger, richtcharakteristik=gemittelt if terzmittel else muster)
