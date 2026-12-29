# SPDX-License-Identifier: GPL-3.0-or-later
"""Bauplan eines Saals aus wenigen Massen, zum Speichern und spaeteren Aendern.

Er beschreibt, was sich im Fenster unter "Saal bauen" eingeben laesst, und wird mit dem `baukasten`
zum Raum. Fuer alles darueber hinaus gibt es den Baukasten selbst.

Lage: x laeuft von der Stirnwand (x = 0) nach hinten, y quer dazu. y = 0 ist die Mittellinie, fuer
das Publikum mit Blick nach vorn ist rechts positiv. Versatz zaehlt ab der Mitte der Stirnwand; das
ist nur bei einem freien Grundriss nicht immer y = 0.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np

from akufora.baukasten import Dach, Saal, rechteck
from akufora.geometrie import Material, Raum

UEBERSTAND_M = 0.2  # so weit reichen Raenge in die Waende, damit keine Fuge bleibt
PORTALWAND_M = 0.3
ENGSTE_STELLE_M = 0.05  # so weit bleibt eine Ecke von den uebrigen Waenden weg
#: Dachform -> Richtung des Anstiegs in Grad und ob es ein Satteldach ist
DACHFORMEN = {
    "sattel": (90.0, True), "sattel_quer": (0.0, True),
    "pult_hinten": (0.0, False), "pult_vorn": (180.0, False),
}  # fmt: skip
WAENDE = ("vorn", "hinten", "links", "rechts")
RANGSEITEN = WAENDE[1:]

#: Art -> Vorgaben eines neuen Teils, in m
TEILE: dict[str, dict] = {
    "buehne": {"abstand_m": 0.0, "versatz_m": 0.0, "laenge_m": 5.0, "breite_m": 8.0,
               "hoehe_m": 0.8},
    "buehnenhaus": {"versatz_m": 0.0, "portalbreite_m": 8.0, "portalhoehe_m": 4.5,
                    "laenge_m": 8.0, "breite_m": 12.0, "hoehe_m": 8.0, "boden_m": 0.8},
    "rang": {"seite": "hinten", "abstand_m": 0.0, "laenge_m": 4.0, "vorn_m": 3.5, "hinten_m": 4.5,
             "dicke_m": 0.3, "bruestung_m": 0.9, "ende_m": 0.0},
    "tribuene": {"abstand_m": 10.0, "versatz_m": 0.0, "laenge_m": 6.0, "breite_m": 10.0,
                 "vorn_m": 0.2, "hinten_m": 2.0},
    "stuetze": {"abstand_m": 10.0, "versatz_m": 3.0, "staerke_m": 0.4, "rund": True},
    "wandfeld": {"seite": "vorn", "abstand_m": 0.0, "laenge_m": 4.0, "unten_m": 0.0,
                 "hoehe_m": 3.0},
    "bodenfeld": {"abstand_m": 6.0, "versatz_m": 0.0, "laenge_m": 10.0, "breite_m": 8.0},
}  # fmt: skip


@dataclass(frozen=True)
class Teil:
    """Ein Teil des Saals; `masse` hat die Felder aus `TEILE` zur Art, fehlende gelten wie dort."""

    art: str
    name: str
    masse: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.art not in TEILE:
            raise ValueError(f"Unbekanntes Teil: {self.art}")
        if fremd := set(self.masse) - set(TEILE[self.art]):
            raise ValueError(f"'{self.name}' kennt keine Angabe {', '.join(sorted(fremd))}")
        object.__setattr__(self, "masse", {**TEILE[self.art], **self.masse})


SCHICHTEN = ("Boden", "Wände", "Decke", " Oberseite")


@dataclass(frozen=True)
class Saalplan:
    """Masse in m. breite_hinten_m: None fuer einen rechteckigen Saal, sonst Trapez.

    hoehe_m: bei einem Dach die Traufe, der niedrigste Punkt der Decke; first_m der hoechste.
    dach: "" fuer eine ebene Decke, sonst aus `DACHFORMEN`.
    ecken_m: freier Grundriss (x, y) statt Laenge und Breite, von oben gegen den Uhrzeigersinn. Die
        Stirnwand liegt bei x = 0 zwischen der letzten und der ersten Ecke, alles andere dahinter.
        Wand 1 geht von Ecke 1 zu Ecke 2 usw. Teile nennen als Seite "vorn" oder eine Wandnummer
        wie "2" und zaehlen den Abstand ab der ersten Ecke der Wand.
    schichten: so heissen Boden, Waende, Decke und der Zusatz fuer die Oberseite eines Teils. Sie
        stehen im Plan, damit ein Saal seine Namen und Materialien in jeder Sprache behaelt.
    """

    laenge_m: float = 20.0
    breite_m: float = 12.0
    hoehe_m: float = 6.0
    breite_hinten_m: float | None = None
    dach: str = ""
    first_m: float = 8.0
    teile: tuple[Teil, ...] = ()
    ecken_m: tuple[tuple[float, float], ...] = ()
    schichten: tuple[str, str, str, str] = SCHICHTEN

    def __post_init__(self):
        object.__setattr__(self, "schichten", tuple(self.schichten))
        ecken = tuple((float(x), float(y)) for x, y in self.ecken_m)
        object.__setattr__(self, "ecken_m", ecken)
        object.__setattr__(self, "teile", tuple(self.teile))
        if self.dach and self.dach not in DACHFORMEN:
            raise ValueError(f"Unbekannte Dachform: {self.dach}")

    @property
    def grundriss_m(self) -> np.ndarray:
        """Ecken (E, 2); beim Rechteck und Trapez Wand 1 bis 4: links, hinten, rechts, vorn."""
        if self.ecken_m:
            return np.array(self.ecken_m)
        x, vorn = self.laenge_m, self.breite_m / 2
        hinten = (self.breite_hinten_m or self.breite_m) / 2
        return np.array([(0, -vorn), (x, -hinten), (x, hinten), (0, vorn)])

    @property
    def kasten_m(self) -> np.ndarray:
        """Kleinste und groesste x und y des Grundrisses, (2, 2)."""
        e = self.grundriss_m
        return np.array([e.min(axis=0), e.max(axis=0)])

    @property
    def tiefe_m(self) -> float:
        """Von der Stirnwand bis zur hintersten Ecke."""
        return float(self.kasten_m[1, 0])

    @property
    def stirn_m(self) -> tuple[float, float]:
        """Linkes und rechtes Ende der Stirnwand (y)."""
        e = self.grundriss_m
        return float(e[0, 1]), float(e[-1, 1])

    @property
    def mitte_m(self) -> float:
        """Mitte der Stirnwand (y)."""
        return sum(self.stirn_m) / 2

    @property
    def hoechste_m(self) -> float:
        return max(self.hoehe_m, self.first_m) if self.dach else self.hoehe_m

    @property
    def waende(self) -> tuple[str, ...]:
        """Seiten, an denen ein Teil liegen kann, die Stirnwand zuerst."""
        if self.ecken_m:
            return ("vorn", *(str(i) for i in range(1, len(self.ecken_m))))
        return WAENDE

    def _wandnummer(self, seite: str) -> int:
        """Nummer der Wand im Umlauf, ab 1."""
        if seite not in self.waende:
            raise ValueError("Die Wand, an der das Teil liegt, gibt es in diesem Saal nicht")
        if self.ecken_m:
            return len(self.ecken_m) if seite == "vorn" else int(seite)
        return {"links": 1, "hinten": 2, "rechts": 3, "vorn": 4}[seite]

    def wand_m(self, seite: str) -> tuple[np.ndarray, np.ndarray]:
        """Anfang und Ende einer Wand: seitlich ab der Stirnwand, vorn und hinten ab links.

        Beim freien Grundriss geht es ausser vorn ab der Ecke mit der Nummer der Wand.
        """
        nr, e = self._wandnummer(seite), self.grundriss_m
        a, b = e[nr - 1], e[nr % len(e)]
        return (b, a) if seite in ("rechts", "vorn") else (a, b)

    def innen(self, seite: str) -> np.ndarray:
        """Richtung (2,) von einer Wand in den Saal."""
        nr, e = self._wandnummer(seite), self.grundriss_m
        x, y = e[nr % len(e)] - e[nr - 1]
        return np.array([-y, x]) / np.hypot(x, y)

    def umriss_m(self, teil: Teil) -> np.ndarray:
        """Grundriss (E, 2) eines Teils; beim Bühnenhaus ohne das Portal, beim Wandfeld (2, 2)."""
        m = teil.masse
        if teil.art == "rang":
            return self._rang(m, 0.0)
        if teil.art == "wandfeld":
            a, b = self.wand_m(m["seite"])
            richtung = (b - a) / np.linalg.norm(b - a)
            return a + np.outer((m["abstand_m"], m["abstand_m"] + m["laenge_m"]), richtung)
        mitte = self.mitte_m + m["versatz_m"]
        if teil.art == "stuetze":
            halb = m["staerke_m"] / 2
            return rechteck(m["abstand_m"] - halb, mitte - halb, 2 * halb, 2 * halb)
        x = m["abstand_m"] if "abstand_m" in m else -PORTALWAND_M - m["laenge_m"]
        return rechteck(x, mitte - m["breite_m"] / 2, m["laenge_m"], m["breite_m"])

    def aufriss_m(self, teil: Teil) -> np.ndarray:
        """Umriss (E, 2) eines Teils von der Seite gesehen, als x und z."""
        m, x = teil.masse, self.umriss_m(teil)[:, 0]
        a, b = float(x.min()), float(x.max())
        if teil.art in ("rang", "tribuene"):
            unten = (0.0, 0.0)
            if teil.art == "rang":
                unten = (m["vorn_m"] - m["dicke_m"], m["hinten_m"] - m["dicke_m"])
                if self.innen(m["seite"])[0] > -0.99:  # steigt quer zum Bild an
                    tief, hoch = sorted((m["vorn_m"], m["hinten_m"]))
                    return _kasten(a, b, tief - m["dicke_m"], hoch)
            return np.array([(a, unten[0]), (b, unten[1]), (b, m["hinten_m"]), (a, m["vorn_m"])])
        unten = m.get("boden_m", m.get("unten_m", 0.0))
        hoehe = {"stuetze": self.hoehe_m, "bodenfeld": 0.0}.get(teil.art)
        return _kasten(a, b, unten, unten + (m["hoehe_m"] if hoehe is None else hoehe))

    def portal_m(self, teil: Teil) -> tuple[np.ndarray, np.ndarray]:
        """Grundriss und Aufriss des Durchbruchs zu einem Buehnenhaus."""
        m = teil.masse
        y = self.mitte_m + m["versatz_m"] - m["portalbreite_m"] / 2
        hoch = m["boden_m"] + m["portalhoehe_m"]
        return (rechteck(-PORTALWAND_M, y, PORTALWAND_M, m["portalbreite_m"]),
                _kasten(-PORTALWAND_M, 0.0, m["boden_m"], hoch))  # fmt: skip

    def neues_teil(self, art: str, name: str) -> Teil:
        """Teil mit Vorgaben, die in diesen Saal passen."""
        m, tiefe, breite = dict(TEILE[art]), self.tiefe_m, float(np.diff(self.stirn_m)[0])
        if "breite_m" in m and art != "buehnenhaus":
            m["breite_m"] = min(m["breite_m"], breite)
        if art == "buehnenhaus":
            m["portalbreite_m"] = min(m["portalbreite_m"], round(0.8 * breite, 1))
            m["portalhoehe_m"] = min(m["portalhoehe_m"], round(0.8 * self.hoehe_m - 0.8, 1))
        elif art == "rang":
            m["seite"] = self._hinterste_wand()
            m["laenge_m"] = min(m["laenge_m"], round(tiefe / 4, 1))
            m["vorn_m"] = min(m["vorn_m"], round(0.5 * self.hoehe_m, 1))
            m["hinten_m"] = min(m["hinten_m"], round(0.65 * self.hoehe_m, 1))
        elif art == "stuetze":
            m["abstand_m"] = min(m["abstand_m"], round(tiefe / 2, 1))
            m["versatz_m"] = min(m["versatz_m"], round(breite / 4, 1))
        elif art == "wandfeld":
            m["laenge_m"] = min(m["laenge_m"], breite)
            m["hoehe_m"] = min(m["hoehe_m"], self.hoehe_m)
        else:
            m["laenge_m"] = min(m["laenge_m"], round(tiefe / 2, 1))
            m["abstand_m"] = min(m["abstand_m"], round(tiefe - m["laenge_m"], 1))
        teil = Teil(art, name, m)
        return self.in_den_saal(teil) if self.ecken_m else teil

    def _hinterste_wand(self) -> str:
        if not self.ecken_m:
            return "hinten"

        def wert(seite):  # am liebsten quer zum Saal, sonst die laengste
            a, b = self.wand_m(seite)
            quer = self.innen(seite)[0] < -0.7
            return quer, (a + b)[0] / 2 if quer else 0.0, np.linalg.norm(b - a)

        return max(self.waende[1:], key=wert)

    def in_den_saal(self, teil: Teil) -> Teil:
        """Schiebt ein neues Teil auf dem Boden ganz in den freien Grundriss, notfalls kleiner."""
        if teil.art not in ("buehne", "tribuene", "stuetze", "bodenfeld"):
            return teil
        m, (tief, hoch) = teil.masse, self.kasten_m
        for _ in range(5):
            umriss = self.umriss_m(Teil(teil.art, teil.name, m))
            a, b = umriss.min(axis=0), umriss.max(axis=0)
            wege = [np.arange(np.ceil(2 * (t - u)) / 2, h - o + 1e-9, 0.5)
                    for t, h, u, o in zip(tief, hoch, a, b, strict=True)]  # fmt: skip
            ziele = np.stack(np.meshgrid(*wege, indexing="ij"), -1).reshape(-1, 2)
            ziele = np.concatenate([[(0.0, 0.0)], ziele[np.argsort(np.linalg.norm(ziele, axis=1))]])
            anteil = np.stack(np.meshgrid(*[np.linspace(0.001, 0.999, 9)] * 2), -1).reshape(-1, 2)
            orte = a + anteil * (b - a) + ziele[:, None]
            passt = im_vieleck(self.grundriss_m, orte).all(axis=1)
            if passt.any():
                x, y = ziele[np.argmax(passt)]
                m = {**m, "abstand_m": round(float(m["abstand_m"] + x), 2),
                     "versatz_m": round(float(m["versatz_m"] + y), 2)}  # fmt: skip
                return Teil(teil.art, teil.name, m)
            m = {f: round(w / 2, 2) if f in ("laenge_m", "breite_m") else w for f, w in m.items()}
        return teil

    def _rang(self, m: dict, ueberstand_m: float) -> np.ndarray:
        """Streifen an der Wand; die ersten beiden Ecken liegen an ihr."""
        seite, (a, b) = m["seite"], self.wand_m(m["seite"])
        weite = np.linalg.norm(b - a)
        laengs, innen, vor = (b - a) / weite, self.innen(seite), ueberstand_m
        if seite == "hinten":
            anfang, ende = a - laengs * vor, b + laengs * vor
        else:
            von, bis = m["abstand_m"], m["ende_m"]
            if von + bis >= weite:
                raise ValueError("Der Rang beginnt erst hinter dem Saal oder hat keine Länge")
            # In eine Ecke hinein reicht er wie an der Wand; springt sie vor, endet er dort
            anfang, ende = a + laengs * von, b - laengs * bis
            if self.ecken_m and von == 0 and self._ist_innenecke(a):
                anfang = anfang - laengs * vor
            if bis == 0 and self._ist_innenecke(b):
                ende = ende + laengs * vor
        aussen, tief = innen * vor, innen * m["laenge_m"]
        return np.array([anfang - aussen, ende - aussen, ende + tief, anfang + tief])

    def _ist_innenecke(self, ecke: np.ndarray) -> bool:
        """Ob der Saal dort weniger als 180 Grad hat."""
        e = self.grundriss_m
        i = int(np.argmin(np.linalg.norm(e - ecke, axis=1)))
        a, b = e[i] - e[i - 1], e[(i + 1) % len(e)] - e[i]
        return bool(a[0] * b[1] - a[1] * b[0] > 1e-9)

    # Freier Grundriss

    def mit_ecken(self) -> "Saalplan":
        """Derselbe Saal mit freiem Grundriss."""
        if self.ecken_m:
            return self
        nummern = {"links": "1", "hinten": "2", "rechts": "3"}

        def lege_um(teil: Teil) -> Teil:
            m = dict(teil.masse)
            if m.get("seite") not in nummern:
                return teil
            if teil.art == "rang" and m["seite"] == "hinten":
                m["abstand_m"] = m["ende_m"] = 0.0
            elif m["seite"] == "rechts":  # diese Wand zaehlt danach von hinten
                m = self._andersherum(teil.art, m)
            return replace(teil, masse={**m, "seite": nummern[m["seite"]]})

        ecken = tuple(map(tuple, self.grundriss_m))
        return replace(
            self, ecken_m=ecken, breite_hinten_m=None, teile=tuple(map(lege_um, self.teile))
        )

    def ohne_ecken(self) -> "Saalplan":
        """Rechteck um y = 0, Laenge und Breite wie zuvor; Teile ruecken an die passende Wand."""
        neu = replace(self, ecken_m=(), teile=())

        def lege_um(teil: Teil) -> Teil:
            m = dict(teil.masse)
            if m.get("seite", "vorn") == "vorn":
                return teil
            x, y = self.innen(m["seite"])
            seite = ("links" if y > 0 else "rechts") if abs(y) > abs(x) else "hinten"
            if seite == "rechts":
                m = self._andersherum(teil.art, m)
            return neu.passe_an_wand(replace(teil, masse={**m, "seite": seite}))

        return replace(neu, teile=tuple(map(lege_um, self.teile)))

    def fuege_ecke_ein(self, wand: int, anteil: float = 0.5) -> "Saalplan":
        """Teilt eine Wand (ab 1, nicht die Stirnwand); Teile bleiben auf ihrem Stueck."""
        self._pruefe_ecke(wand, 1, len(self.ecken_m) - 1)
        a, b = self.wand_m(str(wand))
        ecke = tuple(round(float(w), 2) for w in a + anteil * (b - a))
        neu = replace(self, ecken_m=(*self.ecken_m[:wand], ecke, *self.ecken_m[wand:]), teile=())
        stueck = float(np.linalg.norm(np.subtract(ecke, a)))
        ganz = float(np.linalg.norm(b - a))

        def lege_um(teil: Teil) -> Teil:
            m = dict(teil.masse)
            if m.get("seite", "vorn") == "vorn" or int(m["seite"]) < wand:
                return teil
            nr = int(m["seite"])
            if nr == wand:
                bis = m["abstand_m"] + m["laenge_m"] if teil.art == "wandfeld" else ganz
                if teil.art == "rang":
                    bis = ganz - m["ende_m"]
                if (m["abstand_m"] + bis) / 2 <= stueck:
                    if teil.art == "rang":
                        m["ende_m"] = max(0.0, m["ende_m"] - (ganz - stueck))
                    return neu.passe_an_wand(replace(teil, masse=m))
                m["abstand_m"] = max(0.0, m["abstand_m"] - stueck)
            return neu.passe_an_wand(replace(teil, masse={**m, "seite": str(nr + 1)}))

        return replace(neu, teile=tuple(map(lege_um, self.teile)))

    def loesche_ecke(self, ecke: int) -> "Saalplan":
        """Entfernt eine Ecke (ab 1); die beiden an der Stirnwand bleiben."""
        self._pruefe_ecke(ecke, 2, len(self.ecken_m) - 1)
        if len(self.ecken_m) <= 3:
            raise ValueError("Ein Grundriss braucht mindestens 3 Ecken")
        davor = float(np.linalg.norm(np.subtract(*self.wand_m(str(ecke - 1)))))
        danach = float(np.linalg.norm(np.subtract(*self.wand_m(str(ecke)))))
        neu = replace(self, ecken_m=self.ecken_m[: ecke - 1] + self.ecken_m[ecke:], teile=())

        def lege_um(teil: Teil) -> Teil:
            m = dict(teil.masse)
            if m.get("seite", "vorn") == "vorn" or int(m["seite"]) < ecke - 1:
                return teil
            nr = int(m["seite"])
            if nr == ecke:
                m["abstand_m"] += davor
            elif nr == ecke - 1 and teil.art == "rang":
                m["ende_m"] += danach
            if nr >= ecke:
                m["seite"] = str(nr - 1)
            return neu.passe_an_wand(replace(teil, masse=m))

        return replace(neu, teile=tuple(map(lege_um, self.teile)))

    def setze_ecke(self, ecke: int, x_m: float, y_m: float) -> "Saalplan":
        """Verschiebt eine Ecke (ab 1)."""
        self._pruefe_ecke(ecke, 1, len(self.ecken_m))
        ecken = list(self.ecken_m)
        ecken[ecke - 1] = (x_m, y_m)
        return replace(self, ecken_m=tuple(ecken))

    def an_wand(self, teil: Teil) -> Teil:
        """Teil aus einem anderen Saal: Gibt es seine Wand hier nicht, kommt es an eine andere."""
        if teil.masse.get("seite", "vorn") in self.waende:
            return teil
        seite = self._hinterste_wand() if teil.art == "rang" else "vorn"
        return self.passe_an_wand(replace(teil, masse={**teil.masse, "seite": seite}))

    def _pruefe_ecke(self, nr: int, von: int, bis: int):
        if not self.ecken_m:
            raise ValueError("Der Saal hat keinen freien Grundriss")
        if not von <= nr <= bis:
            raise ValueError("Die Stirnwand bleibt eine gerade Wand mit ihren beiden Ecken")

    def _andersherum(self, art: str, m: dict) -> dict:
        """Masse mit dem Abstand vom anderen Ende der Wand."""
        if art == "rang":
            return {**m, "abstand_m": m["ende_m"], "ende_m": m["abstand_m"]}
        a, b = self.wand_m(m["seite"])
        rest = float(np.linalg.norm(b - a)) - m["abstand_m"] - m["laenge_m"]
        return {**m, "abstand_m": round(rest, 4)}

    def passe_an_wand(self, teil: Teil) -> Teil:
        """Kuerzt und schiebt ein Teil, bis es auf seine Wand passt."""
        m, (a, b) = dict(teil.masse), self.wand_m(teil.masse["seite"])
        weite = float(np.linalg.norm(b - a))
        if teil.art == "wandfeld":
            m["laenge_m"] = min(m["laenge_m"], weite)
            m["abstand_m"] = float(np.clip(m["abstand_m"], 0, weite - m["laenge_m"]))
        elif m["abstand_m"] + m["ende_m"] > weite - 0.1:
            m["abstand_m"] = m["ende_m"] = 0.0
        return replace(teil, masse=m)

    def baue(self, material: Callable[[str], Material]) -> Raum:
        """Geschlossener Raum. material: liefert zum Namen einer Schicht ihr Material.

        ValueError nennt, was nicht passt.
        """
        namen = [t.name for t in self.teile]
        belegt = {n.casefold() for n in self.schichten[:3]}
        for name in namen:
            if not name.strip():
                raise ValueError("Jedes Teil braucht einen Namen")
            if name.casefold() in belegt:
                raise ValueError(f"Den Namen '{name}' gibt es schon")
            belegt.add(name.casefold())
        if self.ecken_m:
            x = [e[0] for e in self.ecken_m]
            if len(x) < 3 or x[0] or x[-1] or min(x) < 0 or self.stirn_m[0] >= self.stirn_m[1]:
                raise ValueError(
                    "Die Stirnwand muss bei 0 m zwischen der letzten und der ersten Ecke liegen, "
                    "alle anderen Ecken dahinter"
                )
            if _engste_stelle(self.grundriss_m) < ENGSTE_STELLE_M:
                raise ValueError("Der Grundriss überschneidet sich oder berührt sich selbst")
        hoehe = self.hoehe_m
        if self.dach:
            if self.first_m <= self.hoehe_m:
                raise ValueError("Der First muss höher liegen als die Traufe")
            hoehe = Dach(self.hoehe_m, self.first_m, *DACHFORMEN[self.dach])
        saal = Saal(self.grundriss_m, hoehe, *map(material, self.schichten[:3]))
        # Felder zuletzt: Sie liegen auf dem, was vom Boden und von den Waenden uebrig ist
        for teil in sorted(self.teile, key=lambda t: t.art.endswith("feld")):
            self._lege(saal, teil, material)
        return saal.raum()

    def _lege(self, saal: Saal, teil: Teil, material: Callable[[str], Material]):
        m, name, stoff = teil.masse, teil.name, material(teil.name)
        umriss = self.umriss_m(teil)
        if teil.art == "buehne":
            saal.buehne(umriss, m["hoehe_m"], stoff, name)
        elif teil.art == "buehnenhaus":
            self._lege_buehnenhaus(saal, teil, umriss, stoff)
        elif teil.art == "rang":
            # Die Steigung gilt ab der Wand, der Koerper reicht aber in sie hinein
            anstieg = (m["hinten_m"] - m["vorn_m"]) / m["laenge_m"]
            unten = (m["vorn_m"] - m["dicke_m"],
                     m["hinten_m"] - m["dicke_m"] + anstieg * UEBERSTAND_M)  # fmt: skip
            ecken = self._rang(m, UEBERSTAND_M)
            zur_wand = ecken[0] - ecken[3]
            saal.rang(
                name, ecken, unten, m["dicke_m"], stoff, material(name + self.schichten[3]),
                float(np.degrees(np.arctan2(zur_wand[1], zur_wand[0]))), m["bruestung_m"],
            )  # fmt: skip
        elif teil.art == "tribuene":
            saal.koerper(name, umriss, 0.0, (m["vorn_m"], m["hinten_m"]), stoff,
                         material(name + self.schichten[3]))  # fmt: skip
        elif teil.art == "stuetze":
            saal.stuetze(name, umriss.mean(axis=0), m["staerke_m"], stoff, rund=bool(m["rund"]))
        elif teil.art == "wandfeld":
            nr = self._wandnummer(m["seite"])
            a, b = self.wand_m(m["seite"])
            laenge = float(np.linalg.norm(b - a))
            von, bis = m["abstand_m"], m["abstand_m"] + m["laenge_m"]
            if m["seite"] in ("rechts", "vorn"):  # die Waende laufen im Baukasten andersherum
                von, bis = laenge - bis, laenge - von
            if von < -1e-6 or bis > laenge + 1e-6:
                raise ValueError(f"'{name}' ist breiter als die Wand oder ragt darüber hinaus")
            von, bis = max(von, 0.0), min(bis, laenge)
            saal.wandfeld(name, nr, von, bis, m["unten_m"], m["unten_m"] + m["hoehe_m"], stoff)
        else:
            saal.bodenfeld(name, umriss, stoff)

    def _lege_buehnenhaus(self, saal: Saal, teil: Teil, umriss: np.ndarray, stoff: Material):
        m, name = teil.masse, teil.name
        mitte, halb = self.mitte_m + m["versatz_m"], m["portalbreite_m"] / 2
        if m["portalbreite_m"] > m["breite_m"] or m["portalhoehe_m"] > m["hoehe_m"]:
            raise ValueError(f"Das Portal ist größer als '{name}' dahinter")
        if mitte - halb < self.stirn_m[0] or mitte + halb > self.stirn_m[1]:
            raise ValueError(f"Das Portal von '{name}' ist breiter als die Stirnwand")
        if m["boden_m"] + m["portalhoehe_m"] > self.hoechste_m:
            raise ValueError(f"Das Portal von '{name}' ist höher als der Saal")
        portal, _ = self.portal_m(teil)
        stoffe = {"boden": stoff, "waende": stoff, "decke": stoff}
        saal.anbau(f"{name} Portal", portal, m["portalhoehe_m"], m["boden_m"], **stoffe)
        saal.anbau(name, umriss, m["hoehe_m"], m["boden_m"], **stoffe)

    def als_json(self) -> dict:
        daten = {**vars(self), "teile": [vars(t) for t in self.teile]}
        if not self.ecken_m:
            del daten["ecken_m"]
        if self.schichten == SCHICHTEN:  # aeltere Fassungen kennen die Angabe nicht
            del daten["schichten"]
        return daten


def _engste_stelle(ecken: np.ndarray) -> float:
    """Kleinster Abstand einer Ecke zu einer Wand, die nicht an ihr endet."""
    a, n = ecken, len(ecken)
    weg = np.roll(a, -1, axis=0) - a
    zu = a[:, None] - a[None]  # Ecke, Wand
    anteil = np.einsum("ijk,jk->ij", zu, weg) / np.maximum(np.sum(weg**2, axis=1), 1e-12)
    abstand = np.linalg.norm(zu - np.clip(anteil, 0, 1)[..., None] * weg, axis=-1)
    ecke, wand = np.indices((n, n))
    abstand[(ecke == wand) | (ecke == (wand + 1) % n)] = np.inf
    return float(abstand.min())


def im_vieleck(ecken: np.ndarray, orte: np.ndarray) -> np.ndarray:
    """Welche der Punkte (..., 2) im Vieleck (E, 2) liegen."""
    a, b = ecken, np.roll(ecken, -1, axis=0)
    x, y = orte[..., None, 0], orte[..., None, 1]
    quert = (a[:, 1] <= y) != (b[:, 1] <= y)
    hoehe = np.where(a[:, 1] == b[:, 1], 1.0, b[:, 1] - a[:, 1])
    rechts = x < a[:, 0] + (y - a[:, 1]) / hoehe * (b[:, 0] - a[:, 0])
    return np.sum(quert & rechts, axis=-1) % 2 == 1


def _kasten(a: float, b: float, unten: float, oben: float) -> np.ndarray:
    return np.array([(a, unten), (b, unten), (b, oben), (a, oben)])


def saalplan_aus_json(daten: dict) -> Saalplan:
    return Saalplan(**{**daten, "teile": tuple(Teil(**t) for t in daten.get("teile", ()))})
