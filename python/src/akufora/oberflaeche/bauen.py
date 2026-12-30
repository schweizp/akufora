# SPDX-License-Identifier: GPL-3.0-or-later
"""Saal aus Massen bearbeiten, ohne Qt: Griffe zum Ziehen, Raster, Teile einfuegen und aendern.

Gewaehlt ist wie im Fenster Art und Name: ("saal", "Saal"), ("teil", Name) oder `NULLPUNKT`. Alle
Orte sind die des Saalplans; im Projekt zaehlen sie ab dessen Nullpunkt.
"""

import warnings
from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np

from akufora.geometrie import Material, Raum
from akufora.kalibrierung import mit_materialien
from akufora.oberflaeche.bearbeiten import NULLPUNKT, platzhalter, schichten
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import kerntext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.saalplan import DACHFORMEN, PORTALWAND_M, Saalplan, Teil, im_vieleck
from akufora.texte import zahlentext

SAAL = ("saal", _t("Saal"))
#: Namen der Schichten eines neuen Saals: Boden, Waende, Decke und Zusatz fuer Oberseiten
SCHICHTEN = (_t("Boden"), _t("Wände"), _t("Decke"), _t(" Oberseite"))
RASTER_M = 0.1  # Bearbeitungsraster, solange niemand ein anderes waehlt
OHNE_RASTER_M = 0.01
LINIEN_MAX = 60  # mehr Rasterlinien je Richtung waeren nur noch eine graue Flaeche

ARTEN = {
    "buehne": (_t("Bühne"), _t("Podest im Saal")),
    "buehnenhaus": (_t("Bühnenhaus"), _t("Raum hinter einem Portal in der Stirnwand")),
    "rang": (_t("Rang"), _t("Freie Platte an Rückwand oder Seite, waagrecht oder ansteigend")),
    "tribuene": (_t("Tribüne"), _t("Ansteigender Boden, ohne einzelne Stufen")),
    "stuetze": (_t("Stütze"), _t("Vom Boden bis zur Decke")),
    "wandfeld": (_t("Feld auf einer Wand"), _t("Anderes Material: Vorhang, Fenster, Tür")),
    "bodenfeld": (_t("Feld auf dem Boden"), _t("Anderes Material: Bestuhlung, Teppich")),
}
AN_WAND, AM_BODEN = ("rang", "wandfeld"), ("tribuene", "stuetze", "bodenfeld")
KURZNAMEN = {"wandfeld": _t("Vorhang"), "bodenfeld": _t("Bestuhlung")}
DAECHER = {
    "": _t("Eben"),
    "sattel": _t("Satteldach, First längs"),
    "sattel_quer": _t("Satteldach, First quer"),
    "pult_hinten": _t("Schräg, steigt nach hinten"),
    "pult_vorn": _t("Schräg, steigt nach vorn"),
}
assert set(DAECHER) == {"", *DACHFORMEN}
SEITEN = {
    "vorn": _t("Stirnwand"),
    "hinten": _t("Rückwand"),
    "links": _t("Links"),
    "rechts": _t("Rechts"),
}
# Feld -> Beschriftung, kleinster und groesster Wert in m
MASSE = {
    "abstand_m": (_t("Abstand von der Stirnwand"), 0, 200),
    "ende_m": (_t("Abstand von der Rückwand"), 0, 200),
    "versatz_m": (_t("Aus der Mitte nach rechts"), -100, 100),
    "laenge_m": (_t("Tiefe"), 0.1, 200),
    "breite_m": (_t("Breite"), 0.1, 200),
    "hoehe_m": (_t("Höhe"), 0.05, 60),
    "portalbreite_m": (_t("Breite des Portals"), 0.5, 100),
    "portalhoehe_m": (_t("Höhe des Portals"), 0.5, 60),
    "boden_m": (_t("Boden liegt auf"), 0, 10),
    "vorn_m": (_t("Oberkante vorn"), 0, 60),
    "hinten_m": (_t("Oberkante hinten"), 0, 60),
    "dicke_m": (_t("Dicke der Platte"), 0.05, 5),
    "bruestung_m": (_t("Höhe der Brüstung"), 0, 3),
    "staerke_m": (_t("Stärke"), 0.1, 5),
    "unten_m": (_t("Unterkante"), 0, 60),
}
SAALMASS_M = (1, 200)  # kleinstes und groesstes Mass des Saals
GROESSTE_LAGE_M = 200  # so weit duerfen Ecken eines freien Grundrisses vom Nullpunkt liegen
X, Y, Z = np.eye(3)


@dataclass(frozen=True, eq=False)
class Achse:
    """Richtung, in die sich ein Griff ziehen laesst.

    wert: Mass in m, das dabei mitwaechst und auf dem Raster einrastet, zwischen von und bis.
    felder: Mass des Teils -> um wie viel es sich je m Weg aendert.
    """

    richtung: np.ndarray
    wert: float
    felder: Mapping[str, float]
    von: float = -np.inf
    bis: float = np.inf


@dataclass(frozen=True, eq=False)
class Griff:
    ort_m: np.ndarray
    achsen: tuple[Achse, ...]


@dataclass(frozen=True)
class Bauplatz:
    """Was der Baumodus im Bild braucht; raster_m None ohne Raster."""

    plan: Saalplan
    raster_m: float | None = None
    null_m: tuple[float, float] = (0.0, 0.0)  # Nullpunkt des Projekts im Plan


@dataclass(frozen=True)
class Stelle:
    """Wohin ein Teil soll: seite nennt die Wand, None steht fuer den Boden.

    ort_m: x und y im Plan, bei einer Wand auf ihr. hoehe_m: None, wenn das Bild keine zeigt.
    """

    seite: str | None
    ort_m: tuple[float, float]
    hoehe_m: float | None = None


# Flaechen, auf die ein Teil kommt


def waende_fuer(plan: Saalplan, art: str) -> tuple[str, ...]:
    """Waende, an denen ein Teil dieser Art liegen kann."""
    return {"wandfeld": plan.waende, "rang": plan.waende[1:]}.get(art, ())


def stelle_im_grundriss(plan: Saalplan, art: str, ort_m, weite_m: float) -> Stelle | None:
    """Naechste Wand, hoechstens weite_m entfernt, oder der Boden an diesem Ort."""
    ort = np.asarray(ort_m, dtype=float)
    if art in AM_BODEN:
        return Stelle(None, _paar(ort)) if im_vieleck(plan.grundriss_m, ort) else None
    nahe = []
    for seite in waende_fuer(plan, art):
        a, b = plan.wand_m(seite)
        anteil = np.clip((ort - a) @ (b - a) / max((b - a) @ (b - a), 1e-9), 0, 1)
        fuss = a + anteil * (b - a)
        nahe.append((float(np.linalg.norm(ort - fuss)), seite, _paar(fuss)))
    weite, seite, fuss = min(nahe, default=(np.inf, "", (0.0, 0.0)))
    return Stelle(seite, fuss) if weite <= weite_m else None


def stelle_im_schnitt(plan: Saalplan, art: str, x_m, z_m, weite_m: float) -> Stelle | None:
    """Wie im Grundriss. Der Schnitt zeigt den Saal von der Mitte aus nach rechts gesehen.

    Waende quer zum Bild sind darin nur Striche; sie gelten bis weite_m daneben.
    """
    if not (-weite_m <= x_m <= plan.tiefe_m + weite_m and -weite_m <= z_m <= plan.hoechste_m):
        return None
    if art in AM_BODEN:
        return Stelle(None, (float(np.clip(x_m, 0, plan.tiefe_m)), plan.mitte_m))
    quer, laengs = [], []
    for seite in waende_fuer(plan, art):
        a, b = plan.wand_m(seite)
        if steht_quer(plan, seite):
            if (weite := abs((a + b)[0] / 2 - x_m)) <= weite_m:
                quer.append((float(weite), Stelle(seite, _paar((a + b) / 2), max(z_m, 0.0))))
        elif plan.innen(seite)[1] < 0 and min(a[0], b[0]) <= x_m <= max(a[0], b[0]):
            y = a[1] + (x_m - a[0]) / (b - a)[0] * (b - a)[1]
            # Die erste Wand rechts der Mitte; liegt dort keine, die letzte links davon
            weite = y - plan.mitte_m if y >= plan.mitte_m else 1e6 - y
            laengs.append((float(weite), Stelle(seite, _paar((x_m, y)), max(z_m, 0.0))))
    return min(quer or laengs, key=lambda s: s[0], default=(0.0, None))[1]


def stelle_im_raum(plan: Saalplan, art: str, ort_m, normale) -> Stelle | None:
    """Zu einem Punkt (3,) einer Raumflaeche, dessen Normale in den Saal zeigt."""
    x, y, z = map(float, ort_m)
    if art in AM_BODEN:
        oben = normale[2] > 0.5 and im_vieleck(plan.grundriss_m, np.array([x, y]))
        return Stelle(None, (x, y)) if oben else None
    stelle = stelle_im_grundriss(plan, art, (x, y), 0.05)
    if stelle and plan.innen(stelle.seite) @ normale[:2] > 0.9:
        return replace(stelle, hoehe_m=z)
    return None


def wand_des_gewaehlten(plan: Saalplan, auswahl: tuple[str, str] | None) -> str | None:
    """Wand, an der das gewaehlte Teil liegt; None, wenn es frei steht."""
    teil = finde(plan, auswahl[1]) if auswahl and auswahl[0] == "teil" else None
    seite = teil.masse.get("seite") if teil else None
    return seite if seite in plan.waende else None


def steht_quer(plan: Saalplan, seite: str) -> bool:
    """Ob eine Wand im Laengsschnitt von der Kante zu sehen ist."""
    return bool(abs(plan.innen(seite)[0]) > 0.95)


def auf_wand(plan: Saalplan, seite: str, dreiecke_m: np.ndarray) -> np.ndarray:
    """Welche der Dreiecke (D, 3, 3) des Raums auf einer Wand liegen."""
    a, b = plan.wand_m(seite)
    laenge = np.linalg.norm(b - a)
    zu = dreiecke_m[..., :2] - a
    laengs = zu @ (b - a) / laenge
    quer = zu @ plan.innen(seite)
    return ((abs(quer) < 1e-3) & (laengs > -1e-3) & (laengs < laenge + 1e-3)).all(axis=1)


def lege_an(plan: Saalplan, teil: Teil, stelle: Stelle, raster_m: float | None) -> Teil:
    """Teil mitten auf der Stelle, auf dem Raster und ganz auf der Wand oder im Saal.

    Ein Rang reicht danach ueber die ganze Wand. Ist die Wand kuerzer als ein Feld, wird es kuerzer.
    """
    schritt, m = raster_m or OHNE_RASTER_M, dict(teil.masse)

    def raste(wert, von, bis):
        return round(float(np.clip(round(wert / schritt) * schritt, von, max(von, bis))), 4)

    if stelle.seite is None:
        x, versatz = stelle.ort_m[0], stelle.ort_m[1] - plan.mitte_m
        links, rechts = plan.kasten_m[:, 1] - plan.mitte_m
        lang, halb = m.get("laenge_m", 0.0), m.get("breite_m", 0.0) / 2
        m["abstand_m"] = raste(x - lang / 2, 0, plan.tiefe_m - lang)
        m["versatz_m"] = raste(versatz, links + halb, rechts - halb)
        neu = replace(teil, masse=m)
        return plan.in_den_saal(neu) if plan.ecken_m else neu
    m |= {"seite": stelle.seite, "abstand_m": 0.0}
    if teil.art == "rang":
        return replace(teil, masse={**m, "ende_m": 0.0})
    m = plan.passe_an_wand(replace(teil, masse=m)).masse
    a, b = plan.wand_m(stelle.seite)
    weite = float(np.linalg.norm(b - a))
    laengs = float((np.asarray(stelle.ort_m) - a) @ (b - a)) / weite
    m = {**m, "abstand_m": raste(laengs - m["laenge_m"] / 2, 0, weite - m["laenge_m"])}
    if stelle.hoehe_m is not None:
        hoch = m["hoehe_m"]
        m["unten_m"] = raste(stelle.hoehe_m - hoch / 2, 0, plan.hoehe_m - hoch)
    return replace(teil, masse=m)


def kanten_m(plan: Saalplan, teil: Teil) -> np.ndarray:
    """Strecken (N, 2, 3) um ein Teil aus `AN_WAND` oder `AM_BODEN`."""
    m, u = teil.masse, plan.umriss_m(teil)
    if teil.art == "wandfeld":
        z0, z1 = m["unten_m"], m["unten_m"] + m["hoehe_m"]
        ring = np.array([_raum(u[0], z0), _raum(u[1], z0), _raum(u[1], z1), _raum(u[0], z1)])
        return np.stack([ring, np.roll(ring, -1, axis=0)], axis=1)
    unten, oben = np.zeros(len(u)), np.zeros(len(u))
    if teil.art == "rang":  # die ersten beiden Ecken liegen an der Wand
        oben = np.array([m["hinten_m"], m["hinten_m"], m["vorn_m"], m["vorn_m"]])
        unten = oben - m["dicke_m"]
    elif teil.art == "tribuene":
        oben = np.where(u[:, 0] > u[:, 0].mean(), m["hinten_m"], m["vorn_m"])
    elif teil.art == "stuetze":
        oben = oben + plan.hoehe_m
    unten, oben = np.column_stack([u, unten]), np.column_stack([u, oben])
    ringe = [np.stack([r, np.roll(r, -1, axis=0)], axis=1) for r in (unten, oben)]
    return np.concatenate([*ringe, np.stack([unten, oben], axis=1)])


def _paar(ort) -> tuple[float, float]:
    return float(ort[0]), float(ort[1])


# Griffe


def griffe(plan: Saalplan, auswahl: tuple[str, str] | None, null_m=(0.0, 0.0)) -> dict[str, Griff]:
    """Woran sich das Gewaehlte ziehen laesst; "lage" verschiebt es als Ganzes."""
    if auswahl == NULLPUNKT:  # quer rastet er ab der Mitte ein, laengs ab der Stirnwand
        (x, y), weit = null_m, GROESSTE_LAGE_M
        return {
            "nullpunkt": _griff(
                (x, y, 0), Achse(X, x, {}, -weit, weit), Achse(Y, y - plan.mitte_m, {}, -weit, weit)
            )
        }
    if auswahl == SAAL:
        return _saalgriffe(plan)
    teil = finde(plan, auswahl[1]) if auswahl and auswahl[0] == "teil" else None
    if teil is None:
        return {}
    try:
        return {
            "rang": _ranggriffe, "wandfeld": _wandfeldgriffe, "stuetze": _stuetzengriffe,
            "buehnenhaus": _buehnenhausgriffe,
        }.get(teil.art, _bodengriffe)(plan, teil)  # fmt: skip
    except ValueError:  # Der Rang beginnt erst hinter dem Saal
        return {}


def _saalgriffe(p: Saalplan) -> dict[str, Griff]:
    (_, y0), (x, y1) = p.kasten_m
    z, m = p.hoehe_m, (y0 + y1) / 2
    klein, gross = SAALMASS_M
    # Wo die Decke am niedrigsten und am hoechsten ist
    tief, hoch = {
        "": (_mitte(p), None),
        "sattel": ((x / 2, y1), (x / 2, m)),
        "sattel_quer": ((x, m), (x / 2, m)),
        "pult_hinten": ((0, m), (x, m)),
        "pult_vorn": ((x, m), (0, m)),
    }[p.dach]
    bis = p.first_m - 0.1 if p.dach else gross
    gefunden = _eckgriffe(p) if p.ecken_m else _rechteckgriffe(p)
    gefunden["hoehe"] = _griff((*tief, z), Achse(Z, z, {"hoehe_m": 1}, klein, bis))
    if hoch:
        achse = Achse(Z, p.first_m, {"first_m": 1}, z + 0.1, gross)
        gefunden["first"] = _griff((*hoch, p.first_m), achse)
    return gefunden


def _rechteckgriffe(p: Saalplan) -> dict[str, Griff]:
    """Breiten aendern sich nach beiden Seiten, damit die Mittellinie bleibt, wo sie ist."""
    x, z, trapez = p.laenge_m, p.hoehe_m, p.breite_hinten_m is not None
    klein, gross = SAALMASS_M

    def breite(ort_x, feld):
        halb = getattr(p, feld) / 2
        return _griff((ort_x, halb, z / 2), Achse(Y, halb, {feld: 2}, klein / 2, gross / 2))

    gefunden = {
        "laenge": _griff((x, 0, z / 2), Achse(X, x, {"laenge_m": 1}, klein, gross)),
        "breite": breite(0 if trapez else x / 2, "breite_m"),
    }
    if trapez:
        gefunden["hinten"] = breite(x, "breite_hinten_m")
    return gefunden


def _eckgriffe(p: Saalplan) -> dict[str, Griff]:
    """Ecken am Boden, dazu jede Wand auf halber Hoehe; die Stirnwand bleibt bei x = 0."""
    ecken, gefunden = p.grundriss_m, {}
    letzte, weit = len(ecken), GROESSTE_LAGE_M
    for nr, (x, y) in enumerate(ecken, 1):
        achsen = [Achse(Y, y, {f"y{nr}": 1}, -weit, weit)]
        if nr not in (1, letzte):
            achsen.insert(0, Achse(X, x, {f"x{nr}": 1}, 0, weit))
        gefunden[f"ecke {nr}"] = _griff((x, y, 0), *achsen)
    for nr in range(1, letzte):
        a, b = ecken[nr - 1], ecken[nr]
        richtung = -p.innen(str(nr))
        if nr in (1, letzte - 1):  # haengt an der Stirnwand und kann nur seitlich weg
            if abs(richtung[1]) < 0.3:
                continue
            richtung = np.array([0.0, np.sign(richtung[1])])
        felder = {
            f"{achse}{ecke}": float(r)
            for ecke in (nr, nr + 1)
            for achse, r in zip("xy", richtung, strict=True)
            if abs(r) > 1e-9
        }
        achse = Achse(_raum(richtung, 0), float((a + b) @ richtung) / 2, felder)
        gefunden[f"wand {nr}"] = _griff(_raum((a + b) / 2, p.hoehe_m / 2), achse)
    return gefunden


def _mitte(p: Saalplan) -> np.ndarray:
    """Ein Ort (2,) im Saal moeglichst in der Mitte, auch wenn der Grundriss dort ausspart."""
    mitte = p.kasten_m.mean(axis=0)
    ecken = p.grundriss_m
    if not p.ecken_m or im_vieleck(ecken, mitte):
        return mitte
    orte = (ecken[:, None] + ecken[None]) / 2
    orte = np.concatenate([orte.reshape(-1, 2), (orte[:, :, None] + ecken).reshape(-1, 2) / 2])
    orte = orte[im_vieleck(ecken, orte)]
    return orte[np.argmin(np.linalg.norm(orte - mitte, axis=1))] if len(orte) else mitte


def _bodengriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    """Buehne, Tribuene und Bodenfeld: Rechtecke auf dem Boden."""
    m, (links, rechts) = teil.masse, p.kasten_m[:, 1] - p.mitte_m
    versatz, halb = m["versatz_m"], m["breite_m"] / 2
    x0, x1 = m["abstand_m"], m["abstand_m"] + m["laenge_m"]
    mitte = p.mitte_m + versatz
    vorn = m.get("vorn_m", m.get("hoehe_m", 0.0))
    hinten = m.get("hinten_m", vorn)
    z = (vorn + hinten) / 4
    gefunden = {
        "lage": _griff(
            ((x0 + x1) / 2, mitte, (vorn + hinten) / 2),
            Achse(X, x0, {"abstand_m": 1}, 0, p.tiefe_m - m["laenge_m"]),
            Achse(Y, versatz, {"versatz_m": 1}, links + halb, rechts - halb),
        ),
        "vorn": _griff(
            (x0, mitte, vorn / 2), Achse(X, x0, {"abstand_m": 1, "laenge_m": -1}, 0, x1)
        ),
        "hinten": _griff((x1, mitte, hinten / 2), Achse(X, x1, {"laenge_m": 1}, x0, p.tiefe_m)),
        "links": _griff(
            ((x0 + x1) / 2, mitte - halb, z),
            Achse(Y, versatz - halb, {"breite_m": -1, "versatz_m": 0.5}, links, versatz + halb),
        ),
        "rechts": _griff(
            ((x0 + x1) / 2, mitte + halb, z),
            Achse(Y, versatz + halb, {"breite_m": 1, "versatz_m": 0.5}, versatz - halb, rechts),
        ),
    }
    if teil.art == "buehne":
        achse = Achse(Z, vorn, {"hoehe_m": 1}, 0, p.hoehe_m)
        gefunden["oben"] = _griff(((x0 + x1) / 2, mitte, vorn), achse)
    elif teil.art == "tribuene":  # an der Ecke, neben den Griffen fuer die Tiefe
        for name, x, z in (("vorn", x0, vorn), ("hinten", x1, hinten)):
            achse = Achse(Z, z, {f"{name}_m": 1}, 0, p.hoehe_m)
            gefunden[f"oben {name}"] = _griff((x, mitte + halb, z), achse)
    return gefunden


def _stuetzengriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    m, (links, rechts) = teil.masse, p.kasten_m[:, 1] - p.mitte_m
    ort = (m["abstand_m"], p.mitte_m + m["versatz_m"], p.hoehe_m / 2)
    return {
        "lage": _griff(
            ort,
            Achse(X, m["abstand_m"], {"abstand_m": 1}, 0, p.tiefe_m),
            Achse(Y, m["versatz_m"], {"versatz_m": 1}, links, rechts),
        )
    }


def _ranggriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    m, ecken = teil.masse, p.umriss_m(teil)  # die ersten beiden Ecken liegen an der Wand
    vorn, hinten, dick = m["vorn_m"], m["hinten_m"], m["dicke_m"]
    innen = _raum(ecken[3] - ecken[0], 0) / m["laenge_m"]
    hoch = Achse(Z, vorn, {"vorn_m": 1, "hinten_m": 1}, dick, p.hoehe_m - max(0, hinten - vorn))
    achsen = (hoch,)
    gefunden = {
        "tiefe": _griff(
            _raum((ecken[2] + ecken[3]) / 2, vorn - dick / 2),
            Achse(
                innen, m["laenge_m"], {"laenge_m": 1}, 0, float(np.ptp(p.kasten_m, axis=0).max())
            ),
        ),
        "oben vorn": _griff(_raum(ecken[2], vorn), Achse(Z, vorn, {"vorn_m": 1}, dick, p.hoehe_m)),
        "oben hinten": _griff(
            _raum(ecken[1], hinten), Achse(Z, hinten, {"hinten_m": 1}, dick, p.hoehe_m)
        ),
    }
    if m["seite"] != "hinten":
        a, b = p.wand_m(m["seite"])
        weite = float(np.linalg.norm(b - a))
        richtung, von, bis = _raum(b - a, 0) / weite, m["abstand_m"], m["ende_m"]
        laengs = Achse(richtung, von, {"abstand_m": 1}, 0, weite - bis - 0.1)
        ende = Achse(richtung, weite - bis, {"ende_m": -1}, von + 0.1, weite)
        hoehe = (vorn + hinten) / 2
        gefunden["anfang"] = _griff(_raum((ecken[0] + ecken[3]) / 2, hoehe), laengs)
        gefunden["ende"] = _griff(_raum((ecken[1] + ecken[2]) / 2, hoehe), ende)
        if bis:  # als Ganzes; reicht er bis zum Ende der Wand, waechst er dort mit
            laengs = Achse(richtung, von, {"abstand_m": 1, "ende_m": -1}, 0, von + bis)
        achsen = (laengs, hoch)
    gefunden["lage"] = _griff(_raum(ecken.mean(axis=0), (vorn + hinten) / 2), *achsen)
    return gefunden


def _wandfeldgriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    m, (von, bis) = teil.masse, p.umriss_m(teil)
    a, b = p.wand_m(m["seite"])
    weite = float(np.linalg.norm(b - a))
    laengs = _raum(b - a, 0) / weite
    s0, s1 = m["abstand_m"], m["abstand_m"] + m["laenge_m"]
    z0, z1 = m["unten_m"], m["unten_m"] + m["hoehe_m"]
    decke, mitte = p.hoechste_m, (von + bis) / 2
    return {
        "lage": _griff(
            _raum(mitte, (z0 + z1) / 2),
            Achse(laengs, s0, {"abstand_m": 1}, 0, weite - m["laenge_m"]),
            Achse(Z, z0, {"unten_m": 1}, 0, decke - m["hoehe_m"]),
        ),
        "anfang": _griff(
            _raum(von, (z0 + z1) / 2),
            Achse(laengs, s0, {"abstand_m": 1, "laenge_m": -1}, 0, s1),
        ),
        "ende": _griff(_raum(bis, (z0 + z1) / 2), Achse(laengs, s1, {"laenge_m": 1}, s0, weite)),
        "unten": _griff(_raum(mitte, z0), Achse(Z, z0, {"unten_m": 1, "hoehe_m": -1}, 0, z1)),
        "oben": _griff(_raum(mitte, z1), Achse(Z, z1, {"hoehe_m": 1}, z0, decke)),
    }


def _buehnenhausgriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    """Breiten aendern sich nach beiden Seiten, damit das Haus mittig hinter dem Portal bleibt."""
    m, mitte = teil.masse, p.mitte_m + teil.masse["versatz_m"]
    stirn = (p.stirn_m[1] - p.stirn_m[0]) / 2
    boden, halb, portal = m["boden_m"], m["breite_m"] / 2, m["portalbreite_m"] / 2
    portal_oben, oben = boden + m["portalhoehe_m"], boden + m["hoehe_m"]
    x1 = -PORTALWAND_M
    x0, z = x1 - m["laenge_m"], (boden + oben) / 2
    frei, decke = stirn - abs(m["versatz_m"]), p.hoechste_m
    return {
        "lage": _griff(
            ((x0 + x1) / 2, mitte, z),
            Achse(Y, m["versatz_m"], {"versatz_m": 1}, portal - stirn, stirn - portal),
        ),
        "tiefe": _griff((x0, mitte, z), Achse(-X, m["laenge_m"], {"laenge_m": 1})),
        "links": _griff(
            ((x0 + x1) / 2, mitte - halb, z), Achse(-Y, halb, {"breite_m": 2}, portal)
        ),
        "rechts": _griff(
            ((x0 + x1) / 2, mitte + halb, z), Achse(Y, halb, {"breite_m": 2}, portal)
        ),
        "oben": _griff(((x0 + x1) / 2, mitte, oben), Achse(Z, oben, {"hoehe_m": 1}, portal_oben)),
        "portal": _griff(
            (0, mitte + portal, (boden + portal_oben) / 2),
            Achse(Y, portal, {"portalbreite_m": 2}, 0, min(halb, frei)),
        ),
        "portal oben": _griff(
            (0, mitte, portal_oben),
            Achse(Z, portal_oben, {"portalhoehe_m": 1}, boden, min(oben, decke)),
        ),
    }  # fmt: skip


def _raum(xy, z: float) -> np.ndarray:
    return np.array([*xy, z], dtype=float)


def _griff(ort, *achsen: Achse) -> Griff:
    return Griff(np.asarray(ort, dtype=float), achsen)


def ziehe(
    plan: Saalplan, auswahl: tuple[str, str], griff: str, weg_m, raster_m: float | None
) -> Saalplan:
    """Plan, nachdem der Griff um weg_m gezogen ist, eine Zahl je Achse.

    raster_m: Schrittweite, auf der die Masse einrasten; None: auf 1 cm genau. Was an eine Grenze
    stoesst, etwa eine Wand, bleibt dort stehen.
    """
    saal = auswahl == SAAL
    masse = _saalmasse(plan) if saal else finde(plan, auswahl[1]).masse
    neu = {}
    for achse, weg in zip(griffe(plan, auswahl)[griff].achsen, weg_m, strict=True):
        weite = _raste_ein(achse, weg, raster_m)
        if not weite:
            continue
        for feld, faktor in achse.felder.items():
            if saal and feld[0] in "xy":  # Ecke eines freien Grundrisses
                grenzen = (0 if feld[0] == "x" else -GROESSTE_LAGE_M, GROESSTE_LAGE_M)
            else:
                grenzen = SAALMASS_M if saal else MASSE[feld][1:]
            weite = np.clip(weite, *sorted((g - masse[feld]) / faktor for g in grenzen))
        for feld, faktor in achse.felder.items():
            neu[feld] = round(float(masse[feld] + faktor * weite), 4)
    if saal and any(feld[0] in "xy" for feld in neu):
        for nr in range(1, len(plan.ecken_m) + 1):
            x, y = (neu.get(f"{achse}{nr}", masse[f"{achse}{nr}"]) for achse in "xy")
            plan = plan.setze_ecke(nr, x, y)
        return plan
    if saal:
        return replace(plan, **neu)
    return setze_teil(plan, auswahl[1], masse={**masse, **neu})


def _raste_ein(achse: Achse, weg: float, raster_m: float | None) -> float:
    """Weg, nach dem das Mass auf dem Raster und in seinen Grenzen liegt."""
    if abs(weg) < 1e-9:  # diese Richtung bleibt, auch neben dem Raster
        return 0.0
    schritt = raster_m or OHNE_RASTER_M
    ziel = round((achse.wert + weg) / schritt) * schritt
    # Liegt das Mass schon jenseits der Grenze, soll es nicht springen
    ziel = np.clip(ziel, min(achse.von, achse.wert), max(achse.bis, achse.wert))
    return float(ziel - achse.wert)


def ziehe_nullpunkt(plan: Saalplan, null_m, weg_m, raster_m: float | None) -> np.ndarray:
    """Weg (2,) des Nullpunkts, wenn die Maus um weg_m weiter ist; Raster wie bei `ziehe`."""
    achsen = griffe(plan, NULLPUNKT, null_m)["nullpunkt"].achsen
    return np.array([_raste_ein(a, w, raster_m) for a, w in zip(achsen, weg_m, strict=True)])


def _saalmasse(plan: Saalplan) -> dict:
    ecken = {
        f"{a}{nr}": w for nr, e in enumerate(plan.ecken_m, 1) for a, w in zip("xy", e, strict=True)
    }
    return {**vars(plan), **ecken}


def rasterlinien(plan: Saalplan, raster_m: float) -> np.ndarray:
    """Strecken (N, 2, 2) im Grundriss des Saals; bei feinem Raster nur jede zweite, fuenfte, …"""
    ecken, (tief, hoch) = plan.grundriss_m, plan.kasten_m
    stufen = (z * 10**p for p in range(6) for z in (1, 2, 5))
    groesste = float(np.max(hoch - tief))
    schritt = raster_m * next(s for s in stufen if groesste / (s * raster_m) <= LINIEN_MAX)
    linien = []
    for achse, null in ((0, 0.0), (1, plan.mitte_m)):  # quer ab der Mitte, wie der Versatz
        von, bis = tief[achse] - null + 1e-6, hoch[achse] - null - 1e-6
        nummern = np.arange(np.ceil(von / schritt), np.floor(bis / schritt) + 1)
        for wert in null + nummern * schritt:
            a, b = ecken, np.roll(ecken, -1, axis=0)
            quert = (a[:, achse] <= wert) != (b[:, achse] <= wert)
            a, b = a[quert], b[quert]
            anteil = (wert - a[:, achse]) / (b - a)[:, achse]
            enden = np.sort(a[:, 1 - achse] + anteil * (b - a)[:, 1 - achse])
            strecken = np.full((len(enden) // 2, 2, 2), wert)
            strecken[:, :, 1 - achse] = enden.reshape(-1, 2)
            linien.append(strecken)
    return np.concatenate(linien) if linien else np.zeros((0, 2, 2))


# Teile


def finde(plan: Saalplan, name: str) -> Teil | None:
    return next((t for t in plan.teile if t.name == name), None)


def auswahl_an(plan: Saalplan, schicht: str) -> tuple[str, str]:
    """Was zu einer Schicht des gebauten Raums gehoert: ein Teil oder der Saal selbst."""
    for name in (schicht, schicht.removesuffix(plan.schichten[3])):
        if finde(plan, name):
            return "teil", name
    return SAAL


def _freier_name(plan: Saalplan, stamm: str) -> str:
    vorhanden, name, nr = {t.name.casefold() for t in plan.teile}, stamm, 1
    while name.casefold() in vorhanden:
        nr += 1
        name = f"{stamm} {nr}"
    return name


def fuege_ein(plan: Saalplan, art: str) -> tuple[Saalplan, str]:
    """Neues Teil mit Vorgaben, die in den Saal passen; dazu sein Name."""
    name = _freier_name(plan, KURZNAMEN.get(art, ARTEN[art][0]))
    return replace(plan, teile=(*plan.teile, plan.neues_teil(art, name))), name


def lege_daneben(plan: Saalplan, teil: Teil) -> tuple[Saalplan, str]:
    """Kopie eines Teils, 1 m daneben, solange an ihrem Ort schon ein gleiches liegt."""
    teil, name = plan.an_wand(teil), teil.name
    if finde(plan, name):
        name = _freier_name(plan, name.rstrip(" 0123456789") or name)
    belegt = [(t.art, t.masse) for t in plan.teile]
    masse, feld = dict(teil.masse), "versatz_m" if "versatz_m" in teil.masse else "abstand_m"
    if teil.art == "rang" and masse["seite"] == "hinten":
        feld = "vorn_m"
    anfang, weiten = masse[feld], (s * n for n in range(1, len(belegt) + 2) for s in (1.0, -1.0))
    while (teil.art, masse) in belegt:
        weite = next(weiten)
        masse[feld] = max(anfang + weite, MASSE[feld][1])
        if feld == "vorn_m":
            masse["hinten_m"] = max(teil.masse["hinten_m"] + weite, 0)
    return replace(plan, teile=(*plan.teile, Teil(teil.art, name, masse))), name


def setze_teil(plan: Saalplan, name: str, /, **angaben) -> Saalplan:
    return replace(
        plan, teile=tuple(replace(t, **angaben) if t.name == name else t for t in plan.teile)
    )


def loesche(plan: Saalplan, name: str) -> Saalplan:
    return replace(plan, teile=tuple(t for t in plan.teile if t.name != name))


def setze_masse(plan: Saalplan, **angaben) -> Saalplan:
    """Masse des Saals; die hoechste Stelle weicht aus, wenn die niedrigste sie erreicht."""
    neu = replace(plan, **angaben)
    if neu.dach and neu.first_m <= neu.hoehe_m and "first_m" not in angaben:
        neu = replace(neu, first_m=neu.hoehe_m + 2)
    return neu


# Raum


def baue(plan: Saalplan, stoffe: Mapping[str, Material]) -> tuple[Raum, list[str]]:
    """Raum mit den Materialien aus stoffe (nach Schicht) und, was daran auffaellt.

    ValueError nennt, was nicht passt.
    """
    try:
        with warnings.catch_warnings(record=True) as meldungen:
            warnings.simplefilter("always")
            raum = plan.baue(platzhalter)
    except ImportError as fehler:
        raise ValueError(fehlertext(fehler)) from fehler
    texte = [_t("Achtung: {message}", message=kerntext(str(m.message))) for m in meldungen]
    texte += [
        _t("Achtung: „{n}“ liegt außerhalb des Saals oder ist verdeckt.", n=n)
        for n in verdeckte(plan, raum)
    ]
    return mit_materialien(raum, stoffe), texte


def verdeckte(plan: Saalplan, raum: Raum) -> list[str]:
    """Teile, von denen im Raum nichts zu sehen ist."""
    da = schichten(raum)
    return [t.name for t in plan.teile if not {t.name, t.name + plan.schichten[3]} & set(da)]


def nur_im_raum(plan: Saalplan, raum: Raum) -> list[str]:
    """Schichten, die durch Umgruppieren oder Umbenennen entstanden und beim Neubau wegfallen."""
    return sorted(set(schichten(raum)) - set(schichten(plan.baue(platzhalter))))


def saaltext(plan: Saalplan) -> str:
    masse = (*grundmasse(plan), plan.first_m if plan.dach else plan.hoehe_m)
    return _t("Saal, ") + " × ".join(zahlentext(f"{w:g}") for w in masse) + " m"


def grundmasse(plan: Saalplan) -> tuple[float, float]:
    """Laenge und Breite; beim freien Grundriss die des umschliessenden Rechtecks."""
    if plan.ecken_m:
        return tuple(round(float(w), 2) for w in np.ptp(plan.kasten_m, axis=0))
    return plan.laenge_m, plan.breite_m


def grundflaeche_m2(plan: Saalplan) -> float:
    """Flaeche des Grundrisses ohne Teile, etwa ein Buehnenhaus."""
    if not plan.ecken_m:
        hinten = plan.breite_m if plan.breite_hinten_m is None else plan.breite_hinten_m
        return plan.laenge_m * (plan.breite_m + hinten) / 2
    (x, y), (x2, y2) = (np.array(e).T for e in (plan.ecken_m, np.roll(plan.ecken_m, -1, axis=0)))
    return float(abs(np.sum(x * y2 - x2 * y)) / 2)


def wandname(plan: Saalplan, seite: str) -> str:
    if seite in SEITEN:
        return SEITEN[seite]
    return _t("Wand {seite} (Ecke {seite} bis {seite2})", seite=seite, seite2=int(seite) + 1)


def masstext(plan: Saalplan, auswahl: tuple[str, str], vorher: Saalplan, null_m=(0.0, 0.0)) -> str:
    """Was sich gegenueber vorher geaendert hat, fuer die Statuszeile beim Ziehen."""
    null = {}
    if auswahl == SAAL:
        namen = {
            "laenge_m": _t("Länge"),
            "breite_m": _t("Breite"),
            "breite_hinten_m": _t("Breite hinten"),
            "hoehe_m": _t("Höhe"),
            "first_m": _t("Höchste Stelle"),
        }
        for nr in range(1, len(plan.ecken_m) + 1):
            namen |= {f"{achse}{nr}": _t("Ecke {nr} {achse}", nr=nr, achse=achse) for achse in "xy"}
            null |= {f"{achse}{nr}": w for achse, w in zip("xy", null_m, strict=True)}
        neu, alt = _saalmasse(plan), _saalmasse(vorher)
    else:
        namen = {feld: text for feld, (text, *_) in MASSE.items()}
        neu, alt = (finde(p, auswahl[1]).masse for p in (plan, vorher))
    texte = [f"{namen[f]} {zahlentext(f'{w - null.get(f, 0.0):.2f}')} m" for f, w in neu.items()
             if f in namen and w != alt[f]]  # fmt: skip
    return f"{auswahl[1]}: {', '.join(texte)}" if texte else auswahl[1]
