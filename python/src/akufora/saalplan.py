# SPDX-License-Identifier: GPL-3.0-or-later
"""Bauplan eines Saals aus wenigen Massen, zum Speichern und spaeteren Aendern.

Er beschreibt, was sich im Fenster unter "Saal bauen" eingeben laesst, und wird mit dem `baukasten`
zum Raum. Fuer alles darueber hinaus gibt es den Baukasten selbst.

Lage: x laeuft von der Stirnwand (x = 0) nach hinten, y von der rechten zur linken Wand, gesehen vom
Publikum mit Blick nach vorn ist links y = 0. Die Mitte der Stirnwand liegt bei y = breite_m / 2.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from akufora.baukasten import Dach, Saal, rechteck
from akufora.geometrie import Material, Raum

UEBERSTAND_M = 0.2  # so weit reichen Raenge in die Waende, damit keine Fuge bleibt
PORTALWAND_M = 0.3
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
             "dicke_m": 0.3, "bruestung_m": 0.9},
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


@dataclass(frozen=True)
class Saalplan:
    """Masse in m. breite_hinten_m: None fuer einen rechteckigen Saal, sonst Trapez.

    hoehe_m: bei einem Dach die Traufe, der niedrigste Punkt der Decke; first_m der hoechste.
    dach: "" fuer eine ebene Decke, sonst aus `DACHFORMEN`.
    """

    laenge_m: float = 20.0
    breite_m: float = 12.0
    hoehe_m: float = 6.0
    breite_hinten_m: float | None = None
    dach: str = ""
    first_m: float = 8.0
    teile: tuple[Teil, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "teile", tuple(self.teile))
        if self.dach and self.dach not in DACHFORMEN:
            raise ValueError(f"Unbekannte Dachform: {self.dach}")

    @property
    def grundriss_m(self) -> np.ndarray:
        """Ecken (4, 2); Wand 1 bis 4: links, hinten, rechts, vorn."""
        mitte, vorn = self.breite_m / 2, self.breite_m / 2
        hinten = (self.breite_hinten_m or self.breite_m) / 2
        x = self.laenge_m
        return np.array(
            [(0, mitte - vorn), (x, mitte - hinten), (x, mitte + hinten), (0, mitte + vorn)]
        )

    def wand_m(self, seite: str) -> tuple[np.ndarray, np.ndarray]:
        """Anfang und Ende einer Wand: seitlich ab der Stirnwand, vorn und hinten ab links."""
        e = self.grundriss_m
        return {"links": (e[0], e[1]), "rechts": (e[3], e[2]), "vorn": (e[0], e[3]),
                "hinten": (e[1], e[2])}[seite]  # fmt: skip

    def umriss_m(self, teil: Teil) -> np.ndarray:
        """Grundriss (E, 2) eines Teils; beim Bühnenhaus ohne das Portal, beim Wandfeld (2, 2)."""
        m = teil.masse
        if teil.art == "rang":
            return self._rang(m, 0.0)
        if teil.art == "wandfeld":
            a, b = self.wand_m(m["seite"])
            richtung = (b - a) / np.linalg.norm(b - a)
            return a + np.outer((m["abstand_m"], m["abstand_m"] + m["laenge_m"]), richtung)
        mitte = self.breite_m / 2 + m["versatz_m"]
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
                if m["seite"] != "hinten":  # steigt quer zum Bild an
                    tief, hoch = sorted((m["vorn_m"], m["hinten_m"]))
                    return _kasten(a, b, tief - m["dicke_m"], hoch)
            return np.array([(a, unten[0]), (b, unten[1]), (b, m["hinten_m"]), (a, m["vorn_m"])])
        unten = m.get("boden_m", m.get("unten_m", 0.0))
        hoehe = {"stuetze": self.hoehe_m, "bodenfeld": 0.0}.get(teil.art)
        return _kasten(a, b, unten, unten + (m["hoehe_m"] if hoehe is None else hoehe))

    def portal_m(self, teil: Teil) -> tuple[np.ndarray, np.ndarray]:
        """Grundriss und Aufriss des Durchbruchs zu einem Buehnenhaus."""
        m = teil.masse
        y = self.breite_m / 2 + m["versatz_m"] - m["portalbreite_m"] / 2
        hoch = m["boden_m"] + m["portalhoehe_m"]
        return (rechteck(-PORTALWAND_M, y, PORTALWAND_M, m["portalbreite_m"]),
                _kasten(-PORTALWAND_M, 0.0, m["boden_m"], hoch))  # fmt: skip

    def neues_teil(self, art: str, name: str) -> Teil:
        """Teil mit Vorgaben, die in diesen Saal passen."""
        m = dict(TEILE[art])
        if "breite_m" in m and art != "buehnenhaus":
            m["breite_m"] = min(m["breite_m"], self.breite_m)
        if art == "buehnenhaus":
            m["portalbreite_m"] = min(m["portalbreite_m"], round(0.8 * self.breite_m, 1))
            m["portalhoehe_m"] = min(m["portalhoehe_m"], round(0.8 * self.hoehe_m - 0.8, 1))
        elif art == "rang":
            m["laenge_m"] = min(m["laenge_m"], round(self.laenge_m / 4, 1))
            m["vorn_m"] = min(m["vorn_m"], round(0.5 * self.hoehe_m, 1))
            m["hinten_m"] = min(m["hinten_m"], round(0.65 * self.hoehe_m, 1))
        elif art == "stuetze":
            m["abstand_m"] = min(m["abstand_m"], round(self.laenge_m / 2, 1))
            m["versatz_m"] = min(m["versatz_m"], round(self.breite_m / 4, 1))
        elif art == "wandfeld":
            m["laenge_m"] = min(m["laenge_m"], self.breite_m)
            m["hoehe_m"] = min(m["hoehe_m"], self.hoehe_m)
        else:
            m["laenge_m"] = min(m["laenge_m"], round(self.laenge_m / 2, 1))
            m["abstand_m"] = min(m["abstand_m"], round(self.laenge_m - m["laenge_m"], 1))
        return Teil(art, name, m)

    def _rang(self, m: dict, ueberstand_m: float) -> np.ndarray:
        """Streifen an der Wand; die ersten beiden Ecken liegen an ihr."""
        a, b = self.wand_m(m["seite"])
        laengs = (b - a) / np.linalg.norm(b - a)
        if m["seite"] != "hinten":
            a = a + laengs * m["abstand_m"]
            if (b - a) @ laengs <= 0:
                raise ValueError("Der Rang beginnt erst hinter dem Saal")
        innen = np.array([laengs[1], -laengs[0]])
        if innen @ (self.grundriss_m.mean(axis=0) - a) < 0:
            innen = -innen
        vor = laengs * ueberstand_m
        anfang = a - (vor if m["seite"] == "hinten" else 0)
        aussen, tief = innen * ueberstand_m, innen * m["laenge_m"]
        return np.array([anfang - aussen, b + vor - aussen, b + vor + tief, anfang + tief])

    def baue(self, material: Callable[[str], Material]) -> Raum:
        """Geschlossener Raum. material: liefert zum Namen einer Schicht ihr Material.

        ValueError nennt, was nicht passt.
        """
        namen = [t.name for t in self.teile]
        belegt = {n.casefold() for n in ("Boden", "Wände", "Decke")}
        for name in namen:
            if not name.strip():
                raise ValueError("Jedes Teil braucht einen Namen")
            if name.casefold() in belegt:
                raise ValueError(f"Den Namen '{name}' gibt es schon")
            belegt.add(name.casefold())
        hoehe = self.hoehe_m
        if self.dach:
            if self.first_m <= self.hoehe_m:
                raise ValueError("Der First muss höher liegen als die Traufe")
            hoehe = Dach(self.hoehe_m, self.first_m, *DACHFORMEN[self.dach])
        saal = Saal(
            self.grundriss_m, hoehe, material("Boden"), material("Wände"), material("Decke")
        )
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
                name, ecken, unten, m["dicke_m"], stoff, material(f"{name} Oberseite"),
                float(np.degrees(np.arctan2(zur_wand[1], zur_wand[0]))), m["bruestung_m"],
            )  # fmt: skip
        elif teil.art == "tribuene":
            saal.koerper(name, umriss, 0.0, (m["vorn_m"], m["hinten_m"]), stoff,
                         material(f"{name} Oberseite"))  # fmt: skip
        elif teil.art == "stuetze":
            saal.stuetze(name, umriss.mean(axis=0), m["staerke_m"], stoff, rund=bool(m["rund"]))
        elif teil.art == "wandfeld":
            nr = {"links": 1, "hinten": 2, "rechts": 3, "vorn": 4}[m["seite"]]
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
        mitte, halb = self.breite_m / 2 + m["versatz_m"], m["portalbreite_m"] / 2
        if m["portalbreite_m"] > m["breite_m"] or m["portalhoehe_m"] > m["hoehe_m"]:
            raise ValueError(f"Das Portal ist größer als '{name}' dahinter")
        if mitte - halb < 0 or mitte + halb > self.breite_m:
            raise ValueError(f"Das Portal von '{name}' ist breiter als die Stirnwand")
        if m["boden_m"] + m["portalhoehe_m"] > max(self.hoehe_m, self.first_m if self.dach else 0):
            raise ValueError(f"Das Portal von '{name}' ist höher als der Saal")
        portal, _ = self.portal_m(teil)
        stoffe = {"boden": stoff, "waende": stoff, "decke": stoff}
        saal.anbau(f"{name} Portal", portal, m["portalhoehe_m"], m["boden_m"], **stoffe)
        saal.anbau(name, umriss, m["hoehe_m"], m["boden_m"], **stoffe)

    def als_json(self) -> dict:
        return {**vars(self), "teile": [vars(t) for t in self.teile]}


def _kasten(a: float, b: float, unten: float, oben: float) -> np.ndarray:
    return np.array([(a, unten), (b, unten), (b, oben), (a, oben)])


def saalplan_aus_json(daten: dict) -> Saalplan:
    return Saalplan(**{**daten, "teile": tuple(Teil(**t) for t in daten.get("teile", ()))})
