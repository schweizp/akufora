# SPDX-License-Identifier: GPL-3.0-or-later
"""Saal aus Massen bearbeiten, ohne Qt: Griffe zum Ziehen, Raster, Teile einfuegen und aendern.

Gewaehlt ist wie im Fenster Art und Name: ("saal", "Saal") oder ("teil", Name).
"""

import warnings
from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np

from akufora.geometrie import Material, Raum
from akufora.kalibrierung import mit_materialien
from akufora.oberflaeche.bearbeiten import platzhalter, schichten
from akufora.oberflaeche.meldungen import fehlertext
from akufora.saalplan import DACHFORMEN, PORTALWAND_M, Saalplan, Teil
from akufora.texte import zahlentext

SAAL = ("saal", "Saal")
OBERSEITE = " Oberseite"
RASTER_M = 0.1  # Bearbeitungsraster, solange niemand ein anderes waehlt
OHNE_RASTER_M = 0.01
LINIEN_MAX = 60  # mehr Rasterlinien je Richtung waeren nur noch eine graue Flaeche

ARTEN = {
    "buehne": ("Bühne", "Podest im Saal"),
    "buehnenhaus": ("Bühnenhaus", "Raum hinter einem Portal in der Stirnwand"),
    "rang": ("Rang", "Freie Platte an Rückwand oder Seite, waagrecht oder ansteigend"),
    "tribuene": ("Tribüne", "Ansteigender Boden, ohne einzelne Stufen"),
    "stuetze": ("Stütze", "Vom Boden bis zur Decke"),
    "wandfeld": ("Feld auf einer Wand", "Anderes Material: Vorhang, Fenster, Tür"),
    "bodenfeld": ("Feld auf dem Boden", "Anderes Material: Bestuhlung, Teppich"),
}
KURZNAMEN = {"wandfeld": "Vorhang", "bodenfeld": "Bestuhlung"}
DAECHER = {
    "": "Eben",
    "sattel": "Satteldach, First längs",
    "sattel_quer": "Satteldach, First quer",
    "pult_hinten": "Schräg, steigt nach hinten",
    "pult_vorn": "Schräg, steigt nach vorn",
}
assert set(DAECHER) == {"", *DACHFORMEN}
SEITEN = {"vorn": "Stirnwand", "hinten": "Rückwand", "links": "Links", "rechts": "Rechts"}
# Feld -> Beschriftung, kleinster und groesster Wert in m
MASSE = {
    "abstand_m": ("Abstand von der Stirnwand", 0, 200),
    "versatz_m": ("Aus der Mitte nach rechts", -100, 100),
    "laenge_m": ("Tiefe", 0.1, 200),
    "breite_m": ("Breite", 0.1, 200),
    "hoehe_m": ("Höhe", 0.05, 60),
    "portalbreite_m": ("Breite des Portals", 0.5, 100),
    "portalhoehe_m": ("Höhe des Portals", 0.5, 60),
    "boden_m": ("Boden liegt auf", 0, 10),
    "vorn_m": ("Oberkante vorn", 0, 60),
    "hinten_m": ("Oberkante hinten", 0, 60),
    "dicke_m": ("Dicke der Platte", 0.05, 5),
    "bruestung_m": ("Höhe der Brüstung", 0, 3),
    "staerke_m": ("Stärke", 0.1, 5),
    "unten_m": ("Unterkante", 0, 60),
}
SAALMASS_M = (1, 200)  # kleinstes und groesstes Mass des Saals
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


# Griffe


def griffe(plan: Saalplan, auswahl: tuple[str, str] | None) -> dict[str, Griff]:
    """Woran sich das Gewaehlte ziehen laesst; "lage" verschiebt es als Ganzes."""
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
    x, y, z = p.laenge_m, p.breite_m, p.hoehe_m
    klein, gross = SAALMASS_M
    # Wo die Decke am niedrigsten und am hoechsten ist
    tief, hoch = {
        "": ((x / 2, y / 2), None),
        "sattel": ((x / 2, y), (x / 2, y / 2)),
        "sattel_quer": ((x, y / 2), (x / 2, y / 2)),
        "pult_hinten": ((0, y / 2), (x, y / 2)),
        "pult_vorn": ((x, y / 2), (0, y / 2)),
    }[p.dach]
    bis = p.first_m - 0.1 if p.dach else gross
    trapez = p.breite_hinten_m is not None
    seite = (0 if trapez else x / 2, y, z / 2)
    gefunden = {
        "laenge": _griff((x, y / 2, z / 2), Achse(X, x, {"laenge_m": 1}, klein, gross)),
        "breite": _griff(seite, Achse(Y, y, {"breite_m": 1}, klein, gross)),
        "hoehe": _griff((*tief, z), Achse(Z, z, {"hoehe_m": 1}, klein, bis)),
    }
    if trapez:
        halb = p.breite_hinten_m / 2
        achse = Achse(Y, halb, {"breite_hinten_m": 2}, klein / 2, gross / 2)
        gefunden["hinten"] = _griff((x, y / 2 + halb, z / 2), achse)
    if hoch:
        achse = Achse(Z, p.first_m, {"first_m": 1}, z + 0.1, gross)
        gefunden["first"] = _griff((*hoch, p.first_m), achse)
    return gefunden


def _bodengriffe(p: Saalplan, teil: Teil) -> dict[str, Griff]:
    """Buehne, Tribuene und Bodenfeld: Rechtecke auf dem Boden."""
    m, rand = teil.masse, max(p.breite_m, p.breite_hinten_m or 0) / 2
    versatz, halb = m["versatz_m"], m["breite_m"] / 2
    x0, x1 = m["abstand_m"], m["abstand_m"] + m["laenge_m"]
    mitte = p.breite_m / 2 + versatz
    vorn = m.get("vorn_m", m.get("hoehe_m", 0.0))
    hinten = m.get("hinten_m", vorn)
    z = (vorn + hinten) / 4
    gefunden = {
        "lage": _griff(
            ((x0 + x1) / 2, mitte, (vorn + hinten) / 2),
            Achse(X, x0, {"abstand_m": 1}, 0, p.laenge_m - m["laenge_m"]),
            Achse(Y, versatz, {"versatz_m": 1}, halb - rand, rand - halb),
        ),
        "vorn": _griff(
            (x0, mitte, vorn / 2), Achse(X, x0, {"abstand_m": 1, "laenge_m": -1}, 0, x1)
        ),
        "hinten": _griff((x1, mitte, hinten / 2), Achse(X, x1, {"laenge_m": 1}, x0, p.laenge_m)),
        "links": _griff(
            ((x0 + x1) / 2, mitte - halb, z),
            Achse(Y, versatz - halb, {"breite_m": -1, "versatz_m": 0.5}, -rand, versatz + halb),
        ),
        "rechts": _griff(
            ((x0 + x1) / 2, mitte + halb, z),
            Achse(Y, versatz + halb, {"breite_m": 1, "versatz_m": 0.5}, versatz - halb, rand),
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
    m, rand = teil.masse, max(p.breite_m, p.breite_hinten_m or 0) / 2
    ort = (m["abstand_m"], p.breite_m / 2 + m["versatz_m"], p.hoehe_m / 2)
    return {
        "lage": _griff(
            ort,
            Achse(X, m["abstand_m"], {"abstand_m": 1}, 0, p.laenge_m),
            Achse(Y, m["versatz_m"], {"versatz_m": 1}, -rand, rand),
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
            Achse(innen, m["laenge_m"], {"laenge_m": 1}, 0, max(p.laenge_m, p.breite_m)),
        ),
        "oben vorn": _griff(_raum(ecken[2], vorn), Achse(Z, vorn, {"vorn_m": 1}, dick, p.hoehe_m)),
        "oben hinten": _griff(
            _raum(ecken[1], hinten), Achse(Z, hinten, {"hinten_m": 1}, dick, p.hoehe_m)
        ),
    }
    if m["seite"] != "hinten":
        a, b = p.wand_m(m["seite"])
        weite = float(np.linalg.norm(b - a))
        laengs = Achse(_raum(b - a, 0) / weite, m["abstand_m"], {"abstand_m": 1}, 0, weite - 0.1)
        gefunden["anfang"] = _griff(_raum((ecken[0] + ecken[3]) / 2, (vorn + hinten) / 2), laengs)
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
    decke, mitte = max(p.hoehe_m, p.first_m if p.dach else 0), (von + bis) / 2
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
    m, mitte = teil.masse, p.breite_m / 2 + teil.masse["versatz_m"]
    boden, halb, portal = m["boden_m"], m["breite_m"] / 2, m["portalbreite_m"] / 2
    portal_oben, oben = boden + m["portalhoehe_m"], boden + m["hoehe_m"]
    x1 = -PORTALWAND_M
    x0, z = x1 - m["laenge_m"], (boden + oben) / 2
    frei = p.breite_m / 2 - abs(m["versatz_m"])
    decke = max(p.hoehe_m, p.first_m if p.dach else 0)
    return {
        "lage": _griff(
            ((x0 + x1) / 2, mitte, z),
            Achse(Y, m["versatz_m"], {"versatz_m": 1}, portal - p.breite_m / 2,
                  p.breite_m / 2 - portal),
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
    masse = vars(plan) if auswahl == SAAL else finde(plan, auswahl[1]).masse
    schritt, neu = raster_m or OHNE_RASTER_M, {}
    for achse, weg in zip(griffe(plan, auswahl)[griff].achsen, weg_m, strict=True):
        if abs(weg) < 1e-9:  # diese Richtung bleibt, auch neben dem Raster
            continue
        ziel = round((achse.wert + weg) / schritt) * schritt
        # Liegt das Mass schon jenseits der Grenze, soll es nicht springen
        ziel = np.clip(ziel, min(achse.von, achse.wert), max(achse.bis, achse.wert))
        weite = ziel - achse.wert
        for feld, faktor in achse.felder.items():
            grenzen = SAALMASS_M if auswahl == SAAL else MASSE[feld][1:]
            weite = np.clip(weite, *sorted((g - masse[feld]) / faktor for g in grenzen))
        for feld, faktor in achse.felder.items():
            neu[feld] = round(float(masse[feld] + faktor * weite), 4)
    if auswahl == SAAL:
        return replace(plan, **neu)
    return setze_teil(plan, auswahl[1], masse={**masse, **neu})


def rasterlinien(plan: Saalplan, raster_m: float) -> np.ndarray:
    """Strecken (N, 2, 2) im Grundriss des Saals; bei feinem Raster nur jede zweite, fuenfte, …"""
    groesste = max(plan.laenge_m, plan.breite_m, plan.breite_hinten_m or 0)
    stufen = (z * 10**p for p in range(6) for z in (1, 2, 5))
    schritt = raster_m * next(s for s in stufen if groesste / (s * raster_m) <= LINIEN_MAX)
    laenge, mitte = plan.laenge_m, plan.breite_m / 2
    vorn, hinten = mitte, (plan.breite_hinten_m or plan.breite_m) / 2
    x = np.arange(schritt, laenge - 1e-6, schritt)
    halb = vorn + (hinten - vorn) * x / laenge
    quer = np.stack([np.column_stack([x, mitte - halb]), np.column_stack([x, mitte + halb])], 1)
    rand = max(vorn, hinten)
    zahl = int((rand - 1e-6) / schritt)
    y = np.arange(-zahl, zahl + 1) * schritt  # ab der Mitte, wie der Versatz der Teile
    von, bis = np.zeros(len(y)), np.full(len(y), laenge)
    if vorn != hinten:
        x_rand = np.clip((np.abs(y) - vorn) / (hinten - vorn) * laenge, 0, laenge)
        ausserhalb = np.abs(y) > min(vorn, hinten)
        (von if hinten > vorn else bis)[ausserhalb] = x_rand[ausserhalb]
    laengs = np.stack([np.column_stack([von, y + mitte]), np.column_stack([bis, y + mitte])], 1)
    return np.concatenate([quer, laengs])


# Teile


def finde(plan: Saalplan, name: str) -> Teil | None:
    return next((t for t in plan.teile if t.name == name), None)


def auswahl_an(plan: Saalplan, schicht: str) -> tuple[str, str]:
    """Was zu einer Schicht des gebauten Raums gehoert: ein Teil oder der Saal selbst."""
    for name in (schicht, schicht.removesuffix(OBERSEITE)):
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
    name = teil.name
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
    texte = [f"Achtung: {m.message}" for m in meldungen]
    texte += [
        f"Achtung: „{n}“ liegt außerhalb des Saals oder ist verdeckt."
        for n in verdeckte(plan, raum)
    ]
    return mit_materialien(raum, stoffe), texte


def verdeckte(plan: Saalplan, raum: Raum) -> list[str]:
    """Teile, von denen im Raum nichts zu sehen ist."""
    da = schichten(raum)
    return [t.name for t in plan.teile if not {t.name, t.name + OBERSEITE} & set(da)]


def nur_im_raum(plan: Saalplan, raum: Raum) -> list[str]:
    """Schichten, die durch Umgruppieren oder Umbenennen entstanden und beim Neubau wegfallen."""
    return sorted(set(schichten(raum)) - set(schichten(plan.baue(platzhalter))))


def saaltext(plan: Saalplan) -> str:
    hoehe = plan.first_m if plan.dach else plan.hoehe_m
    masse = (plan.laenge_m, plan.breite_m, hoehe)
    return "Saal, " + " × ".join(zahlentext(f"{w:g}") for w in masse) + " m"


def masstext(plan: Saalplan, auswahl: tuple[str, str], vorher: Saalplan) -> str:
    """Was sich gegenueber vorher geaendert hat, fuer die Statuszeile beim Ziehen."""
    if auswahl == SAAL:
        namen = {"laenge_m": "Länge", "breite_m": "Breite", "breite_hinten_m": "Breite hinten",
                 "hoehe_m": "Höhe", "first_m": "Höchste Stelle"}  # fmt: skip
        neu, alt = vars(plan), vars(vorher)
    else:
        namen = {feld: text for feld, (text, *_) in MASSE.items()}
        neu, alt = (finde(p, auswahl[1]).masse for p in (plan, vorher))
    texte = [f"{namen[f]} {zahlentext(f'{w:.2f}')} m" for f, w in neu.items()
             if f in namen and w != alt[f]]  # fmt: skip
    return f"{auswahl[1]}: {', '.join(texte)}" if texte else auswahl[1]
