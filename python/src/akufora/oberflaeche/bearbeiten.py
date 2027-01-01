# SPDX-License-Identifier: GPL-3.0-or-later
"""Aendern eines Projekts, unabhaengig vom Fenster: Import, Materialien, Objekte, Rueckgaengig."""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.benutzerdatenbank import Benutzerdatenbank
from akufora.beugung import finde_ebenen
from akufora.direktschall import Quelle, kugel, niere, summenpegel
from akufora.geometrie import Material, Polygon, Raum, quader
from akufora.gruppe import Gruppe, LineArray
from akufora.import_dxf import lade_dxf
from akufora.import_gltf import lade_gltf
from akufora.import_ifc import lade_ifc
from akufora.import_obj import lade_obj
from akufora.import_skp import lade_skp
from akufora.kalibrierung import mit_materialien
from akufora.lautsprecher import Lautsprecher
from akufora.luft import Luft
from akufora.materialien import Eintrag
from akufora.nullpunkt import lage_ab
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.publikum import HOEHE_SITZEND_M, MAX_NEIGUNG_GRAD, Publikumsflaeche
from akufora.schnitt import Schnittebene
from akufora.statistik import nachhallzeit_eyring, nachhallzeit_sabine
from akufora.texte import zahlentext

#: Kennzeichnet Schichten, denen noch niemand ein Material zugewiesen hat
PLATZHALTER = Eintrag(
    "nicht-zugewiesen", _t("nicht zugewiesen"), "", {1000.0: 0.1}, _t("Platzhalter, kein Messwert")
)
OHNE_NAMEN = _t("ohne Material")  # Flaechen, die im 3D-Programm kein Material haben
MODELLE = (".obj", ".glb", ".gltf", ".dxf", ".ifc", ".skp")
DURCHSICHTIG = 0.25  # Deckkraft durchsichtiger Schichten im Bild
RADIUS_M, KLEINSTER_RADIUS_M = 1.0, 0.2  # Empfangskugeln beim Ray Tracing
ABSTAND_NEU_M = 1.0  # so weit liegen neue Objekte neben den vorhandenen
BODEN_NAHE_M = 0.05  # so weit darf eine Publikumsflaeche von ihrem Boden abweichen
RAND_M = 1e-3  # so nah aneinander gelten Flaechen einer Ebene als verbunden
MITTEN = slice(13, 19)  # Terzen der Oktaven 500 Hz und 1 kHz
#: Art eines Objekts -> Feld in `Projekt`
FELDER = {
    "quelle": "quellen", "gruppe": "gruppen", "platz": "punkte_m", "flaeche": "publikum",
    "schnitt": "schnitte",
}  # fmt: skip
RAUM = ("raum", "")  # wie eine Auswahl, zeigt die Masse des Raums
NULLPUNKT = ("nullpunkt", _t("Nullpunkt"))  # Art und Name, wie fuer Objekte


#: Lautsprecher ohne Messdaten
#: Summenpegel in dB(A) minus Pegel je Terz, wenn der in allen Terzen gleich ist, rund 11,7 dB.
#: `Quelle.pegel_1m_db` gilt je Terz, im Fenster steht die Summe wie in Karten und Tabellen.
SUMME_DB = float(summenpegel(np.zeros(len(TERZ_MITTENFREQUENZEN)), "A"))
PEGELHINWEIS = _t(
    "Summenpegel auf der Achse, 20 Hz bis 10 kHz A-bewertet, ohne Verstärkung und "
    "EQ.\nEr verteilt sich gleichmäßig auf alle Terzen, je Terz sind es {summe_db} "
    "dB weniger.",
    summe_db=zahlentext(f"{SUMME_DB:.1f}"),
)
EINFACH = {_t("Kugel (ungerichtet)"): kugel, _t("Niere (einfach)"): niere}


def platzhalter(schicht: str) -> Material:
    return Material(schicht or OHNE_NAMEN, 0.1, 0.1, eintrag=PLATZHALTER)


class _Platzhalter(Mapping):
    """Kennt jeden Materialnamen einer Datei."""

    def __contains__(self, name):
        return True

    def __getitem__(self, name: str) -> Material:
        return platzhalter(name)

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0


def lies_modell(
    pfad: str | Path,
    einheit_m: float | None = None,
    y_oben: bool = False,
    ifc_raum: str | None = None,
) -> Raum:
    """Raum aus einer Datei mit einem Platzhalter je Materialnamen.

    einheit_m gilt fuer OBJ (sonst 1) und DXF (sonst die Einheit der Datei, `OhneEinheit`, wenn sie
    fehlt), y_oben nur fuer OBJ. Die anderen Formate geben beides selbst an.
    """
    endung = Path(pfad).suffix.lower()
    if endung == ".obj":
        return lade_obj(pfad, _Platzhalter(), einheit_m or 1.0, y_oben)
    if endung in {".glb", ".gltf"}:
        return lade_gltf(pfad, _Platzhalter())
    if endung == ".dxf":
        return lade_dxf(pfad, _Platzhalter(), einheit_m)
    if endung == ".ifc":
        return lade_ifc(pfad, _Platzhalter(), ifc_raum)
    if endung == ".skp":
        return lade_skp(pfad, _Platzhalter())
    raise ValueError(
        _t("Dateien mit der Endung '{endung}' lassen sich nicht importieren.", endung=endung)
    )


def rechtecksaal(laenge_m: float, breite_m: float, hoehe_m: float) -> Raum:
    waende = [platzhalter(_t("Wände"))] * 4
    return quader(
        laenge_m, breite_m, hoehe_m, [*waende, platzhalter(_t("Boden")), platzhalter(_t("Decke"))]
    )


# Materialien


@dataclass(frozen=True)
class Schicht:
    """Alle Flaechen mit demselben Materialnamen."""

    name: str
    flaeche_m2: float
    material: Material

    @property
    def zugewiesen(self) -> bool:
        eintrag = self.material.eintrag
        return eintrag is None or eintrag.kennung != PLATZHALTER.kennung

    @property
    def materialtext(self) -> str:
        return self.material.eintrag.name if self.material.eintrag else _t("eigene Werte")


def schichten(raum: Raum | None) -> dict[str, Schicht]:
    """Schichten nach Namen, die groesste zuerst."""
    flaechen: dict[str, float] = {}
    stoffe: dict[str, Material] = {}
    for f in raum.flaechen if raum else ():
        name = f.material.name
        flaechen[name] = flaechen.get(name, 0.0) + f.flaeche_m2
        stoffe.setdefault(name, f.material)
    reihe = sorted(flaechen, key=lambda n: -flaechen[n])
    return {n: Schicht(n, flaechen[n], stoffe[n]) for n in reihe}


def weise_zu(raum: Raum, schicht: str, eintrag: Eintrag) -> Raum:
    """Die Schicht behaelt ihren Namen, sonst verschmoelze sie mit gleich belegten Schichten."""
    return mit_materialien(raum, {schicht: replace(eintrag.material(), name=schicht)})


def ebene_teile(raum: Raum) -> list[np.ndarray]:
    """Nummern der Flaechen, die in einer Ebene und Schicht aneinander liegen, groesste zuerst.

    So wird aus den Dreiecken eines Modells wieder die Wand, die man sieht.
    """
    gruppen: dict[tuple[int, str], list[int]] = {}
    for nr, (ebene, f) in enumerate(zip(finde_ebenen(raum), raum.flaechen, strict=True)):
        gruppen.setdefault((int(ebene), f.material.name), []).append(nr)
    teile = [t for nummern in gruppen.values() for t in _zusammenhaengend(raum, nummern)]
    return sorted(teile, key=lambda t: -sum(raum.flaechen[i].flaeche_m2 for i in t))


def _zusammenhaengend(raum: Raum, nummern: list[int]) -> list[np.ndarray]:
    """Teilt Flaechen einer Ebene nach gemeinsamen Raendern auf.

    Eine Ecke auf dem Rand der anderen genuegt, auch mitten auf einer langen Kante.
    """
    if len(nummern) == 1:
        return [np.array(nummern)]
    ecken = [raum.flaechen[i].ecken_m for i in nummern]
    besitzer = np.repeat(np.arange(len(ecken)), [len(e) for e in ecken])
    anfang = np.concatenate(ecken)
    weg = np.concatenate([np.roll(e, -1, axis=0) for e in ecken]) - anfang
    # Nur Ecken in der Naehe einer Kante kommen infrage
    weiten = np.linalg.norm(weg, axis=1) / 2 + 2 * RAND_M
    nahe = cKDTree(anfang).query_ball_point(anfang + weg / 2, weiten)
    kante = np.repeat(np.arange(len(anfang)), [len(n) for n in nahe])
    ecke = np.concatenate([np.asarray(n, dtype=int) for n in nahe])
    ab, laengs = anfang[ecke] - anfang[kante], weg[kante]
    quadrat = np.maximum(np.sum(laengs**2, axis=1), 1e-18)
    anteil = np.clip(np.sum(ab * laengs, axis=1) / quadrat, 0, 1)
    liegt = np.linalg.norm(ab - anteil[:, None] * laengs, axis=1) < RAND_M
    paare = besitzer[kante[liegt]], besitzer[ecke[liegt]]
    netz = coo_matrix((np.ones(liegt.sum()), paare), shape=(len(ecken), len(ecken)))
    anzahl, teil = connected_components(netz, directed=False)
    reihe = np.argsort(teil, kind="stable")
    return np.split(np.array(nummern)[reihe], np.cumsum(np.bincount(teil, minlength=anzahl))[:-1])


def ordne_zu(raum: Raum, nummern: Iterable[int], ziel: str) -> Raum:
    """Legt Flaechen in eine andere Schicht, die es noch nicht geben muss.

    In einer vorhandenen Schicht gilt deren Material. Eine neue behaelt das bisherige, wenn alle
    Flaechen dasselbe haben, sonst bekommt sie den Platzhalter.
    """
    ziel, nummern = ziel.strip(), {int(i) for i in nummern}
    if not ziel:
        raise ValueError(_t("Die Schicht braucht einen Namen."))
    if not nummern:
        raise ValueError(_t("Es ist keine Fläche ausgewählt."))
    vorhanden = schichten(raum)
    if ziel in vorhanden:
        material = vorhanden[ziel].material
    else:
        bisher = {raum.flaechen[i].material.name for i in nummern}
        material = platzhalter(ziel)
        if len(bisher) == 1:
            material = replace(vorhanden[bisher.pop()].material, name=ziel)
    return Raum(
        [replace(f, material=material) if i in nummern else f for i, f in enumerate(raum.flaechen)]
    )


def umbenannt(material: Material, schicht: str) -> Material:
    """Dasselbe Material fuer eine andere Schicht; ohne Zuweisung bleibt es dabei."""
    return replace(material, name=schicht)


def benenne_schicht_um(raum: Raum, alt: str, neu: str) -> Raum:
    if not (neu := neu.strip()):
        raise ValueError(_t("Die Schicht braucht einen Namen."))
    if neu in schichten(raum):
        raise ValueError(
            _t(
                "Die Schicht „{neu}“ gibt es schon. Zum Zusammenlegen im Menü Bearbeiten "
                "„Flächen umgruppieren“ wählen.",
                neu=neu,
            )
        )
    return mit_materialien(raum, {alt: replace(schichten(raum)[alt].material, name=neu)})


def lagewort(flaeche: Polygon) -> str:
    """Wohin die Innenseite zeigt: Boeden nach oben, Decken nach unten."""
    z = flaeche.normale[2]
    if abs(z) < 0.2:
        return _t("senkrecht")
    schraeg = "" if abs(z) > 0.999 else _t(", geneigt")
    return (_t("nach oben") if z > 0 else _t("nach unten")) + schraeg


def gleichnamige(neu: Raum, alt: Raum | None) -> dict[str, Material]:
    """Zugewiesene Materialien aus alt fuer die Schichten von neu, die noch keines haben."""
    vorher = schichten(alt)
    return {
        name: vorher[name].material
        for name, s in schichten(neu).items()
        if not s.zugewiesen and name in vorher and vorher[name].zugewiesen
    }


def mit_streugrad(raum: Raum, schicht: str, streugrad: float) -> Raum:
    material = schichten(raum)[schicht].material
    return mit_materialien(raum, {schicht: replace(material, streugrad=streugrad)})


def boden_unter(raum: Raum | None, flaeche: Publikumsflaeche) -> list[str]:
    """Schichten, auf denen eine Publikumsflaeche liegt, die haeufigste zuerst; Stichprobe."""
    if raum is None:
        return []
    mitten = flaeche.zellen_m.mean(axis=1)
    mitten = mitten[:: -(-len(mitten) // 25)]
    abstaende = np.array([f.entfernung_m(mitten) for f in raum.flaechen])
    nr = abstaende.argmin(axis=0)[abstaende.min(axis=0) < BODEN_NAHE_M]
    namen = [raum.flaechen[i].material.name for i in nr]
    return sorted(set(namen), key=lambda n: (-namen.count(n), n))


def mittelwert(grad) -> float:
    """Absorptions- oder Streugrad als Mittel der Oktaven 500 Hz und 1 kHz."""
    return float(np.mean(np.broadcast_to(grad, 28)[MITTEN]))


def sabine_s(raum: Raum) -> float | None:
    """Nachhallzeit nach Sabine bei 500 Hz und 1 kHz; None, wenn nichts absorbiert."""
    alpha = [mittelwert(f.material.absorptionsgrad) for f in raum.flaechen]
    if not any(alpha):
        return None
    return nachhallzeit_sabine(raum.volumen_m3, [f.flaeche_m2 for f in raum.flaechen], alpha)


def eyring_s(raum: Raum) -> float | None:
    """Wie `sabine_s`, nach Eyring; None auch, wenn alles vollstaendig absorbiert."""
    alpha = [mittelwert(f.material.absorptionsgrad) for f in raum.flaechen]
    try:
        return nachhallzeit_eyring(raum.volumen_m3, [f.flaeche_m2 for f in raum.flaechen], alpha)
    except ValueError:
        return None


# Objekte


def neuer_name(stamm: str, vorhanden: Iterable[str]) -> str:
    vorhanden, nr = set(vorhanden), 1
    while f"{stamm} {nr}" in vorhanden:
        nr += 1
    return f"{stamm} {nr}"


def freier_ort(raum: Raum | None, hoehe_m: float, belegt=()) -> tuple[float, float, float]:
    """Ort nahe der Raummitte, hoehe_m ueber dem tiefsten Punkt, auf 0,1 m gerundet.

    belegt: Orte, zu denen er im Grundriss mindestens `ABSTAND_NEU_M` haelt, wenn Platz ist.
    """
    belegt = np.reshape(np.array(list(belegt), dtype=float), (-1, 3))[:, :2]

    def frei(orte):
        weg = np.linalg.norm(orte[:, None, :2] - belegt[None], axis=2)
        return (weg > ABSTAND_NEU_M - 1e-6).all(axis=1)

    if raum is None:
        orte = np.column_stack([np.zeros(200), np.arange(200.0), np.full(200, hoehe_m)])
        return tuple(orte[np.argmax(frei(orte))].tolist())
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    unten, oben = ecken.min(axis=0), ecken.max(axis=0)
    anteil = np.linspace(0.05, 0.95, 19)
    x, y = (g.ravel() for g in np.meshgrid(*(unten[:2, None] + anteil * (oben - unten)[:2, None])))
    orte = np.round(np.column_stack([x, y, np.full(len(x), unten[2] + hoehe_m)]), 1)
    abstand = np.linalg.norm(orte[:, :2] - (unten + oben)[:2] / 2, axis=1)
    orte = orte[np.argsort(abstand, kind="stable")]
    innen = raum.enthaelt(orte)
    # Ohne freien Ort der mittlere im Raum, ohne Ort im Raum der mittlere
    return tuple(orte[np.argmax(2 * innen + (innen & frei(orte)))].tolist())


def zahl_ausserhalb(raum: Raum, punkte_m) -> int:
    """Wie viele Punkte ausserhalb einer geschlossenen Huelle liegen.

    Was hoechstens 1 cm von einer Flaeche entfernt ist, etwa eine Box in der Wand, zaehlt nicht.
    """
    punkte_m = np.asarray(punkte_m, dtype=float)
    aussen = punkte_m[~raum.enthaelt(punkte_m)]
    for f in raum.flaechen:
        if not len(aussen):
            break
        aussen = aussen[f.entfernung_m(aussen) > 0.01]
    return len(aussen)


def bodenflaechen(raum: Raum | None) -> list[Polygon]:
    """Flaechen, auf denen Publikum sitzen kann, die groesste zuerst."""
    steil = np.cos(np.radians(MAX_NEIGUNG_GRAD))
    flaechen = [f for f in raum.flaechen if f.normale[2] > steil] if raum else []
    return sorted(flaechen, key=lambda f: -f.flaeche_m2)


def benenne_um(projekt: Projekt, art: str, alt: str, neu: str):
    """Aendert den Namen eines Objekts, seine Stelle in der Reihenfolge bleibt."""
    neu = neu.strip()
    if neu == alt:
        return
    if not neu:
        raise ValueError(_t("Der Name darf nicht leer sein."))
    vergeben = set(getattr(projekt, FELDER[art]))
    if art in {"quelle", "gruppe"}:
        vergeben = {*projekt.quellen, *projekt.gruppen, *projekt.alle_quellen()}
    if neu in vergeben:
        raise ValueError(_t("Den Namen „{neu}“ gibt es schon.", neu=neu))
    feld = getattr(projekt, FELDER[art])
    setattr(projekt, FELDER[art], {neu if n == alt else n: w for n, w in feld.items()})
    if alt in projekt.stumm:
        projekt.stumm = projekt.stumm - {alt} | {neu}
    if art in {"quelle", "gruppe"}:
        projekt.ordner = {neu if n == alt else n: o for n, o in projekt.ordner.items()}
    if art in {"flaeche", "schnitt"}:  # offene Rechnungen heissen "Verfahren: Ort"
        betroffen = [n for n, a in projekt.offen.items() if a.get(art) == alt]
        projekt.offen = {
            n.removesuffix(alt) + neu if n in betroffen and n.endswith(f": {alt}") else n: (
                {**a, art: neu} if n in betroffen else a
            )
            for n, a in projekt.offen.items()
        }


def loesche(projekt: Projekt, art: str, name: str):
    feld = getattr(projekt, FELDER[art])
    setattr(projekt, FELDER[art], {n: w for n, w in feld.items() if n != name})
    if art in {"quelle", "gruppe"}:
        projekt.stumm = projekt.stumm - {name}
        projekt.ordner = {n: o for n, o in projekt.ordner.items() if n != name}
    projekt.offen = {n: a for n, a in projekt.offen.items() if a.get(art) != name}


def setze_ordner(projekt: Projekt, alt: str | None, neu: str, namen: Iterable[str]):
    """Legt einen Ordner an oder aendert ihn; namen: alle Lautsprecher, die darin liegen sollen."""
    neu = neu.strip()
    if not neu:
        raise ValueError(_t("Der Name darf nicht leer sein."))
    if neu != alt and neu in projekt.lautsprecherordner():
        raise ValueError(_t("Den Namen „{neu}“ gibt es schon.", neu=neu))
    rest = {n: o for n, o in projekt.ordner.items() if alt is None or o != alt}
    projekt.ordner = rest | dict.fromkeys(namen, neu)


def lage_m(art: str, objekt) -> tuple[float, ...]:
    """Ort, den `verschiebe` setzt; bei Schnittebenen (0, 0, Hoehe) oder der Punkt "Von"."""
    if art == "platz":
        return objekt
    if art != "schnitt":
        return objekt.position_m
    return (0.0, 0.0, objekt.hoehe_m) if objekt.hoehe_m is not None else (*objekt.von_m, 0.0)


def neuer_schnitt(raum: Raum, waagrecht: bool) -> Schnittebene:
    """Waagrecht in Ohrhoehe oder senkrecht laengs durch die Raummitte.

    Die Plaetze halten den Abstand, den Nachhall und Kennwerte brauchen.
    """
    x, y, z = freier_ort(raum, HOEHE_SITZEND_M)
    if waagrecht:
        return Schnittebene(hoehe_m=z, raster_m=0.5, abstand_m=KLEINSTER_RADIUS_M)
    ebene = Schnittebene(von_m=(x, y), bis_m=(x + 1, y), raster_m=0.5, abstand_m=KLEINSTER_RADIUS_M)
    orte = ebene.kanten_m(raum)[..., 0].round(1)
    if orte.size and np.ptp(orte) > 0:
        ebene = replace(ebene, von_m=(orte.min(), y), bis_m=(orte.max(), y))
    return ebene


def daneben(projekt: Projekt, art: str, objekt):
    """objekt an einem Ort, an dem noch keines seiner Art liegt: am eigenen oder 1 m daneben.

    Waagrechte Schnittebenen weichen in der Hoehe aus, um 0,5 m und moeglichst im Raum.
    """

    def ort(o) -> tuple[float, ...]:
        werte = np.ravel(o.ecken_m) if art == "flaeche" else lage_m(art, o)
        return tuple(np.round(werte, 3).tolist())

    if art in {"quelle", "gruppe"}:
        belegt = {ort(o) for o in (*projekt.quellen.values(), *projekt.gruppen.values())}
    else:
        belegt = {ort(o) for o in getattr(projekt, FELDER[art]).values()}
    versuche = [objekt]
    if art == "schnitt":
        stufe = 0.5 if objekt.hoehe_m is not None else 1.0
        for n in range(1, len(belegt) + 200):
            for weite in (n * stufe, -n * stufe):
                neu = _versetze_schnitt(objekt, weite)
                if projekt.raum is None or len(neu.kanten_m(projekt.raum)):
                    versuche.append(neu)
    else:
        for n in range(1, len(belegt) + 1):
            if art == "flaeche":
                versuche.append(replace(objekt, ecken_m=objekt.ecken_m + [0.0, n, 0.0]))
            else:
                x, y, z = (float(w) for w in lage_m(art, objekt))
                neu = (x, y + n, z)
                versuche.append(neu if art == "platz" else replace(objekt, position_m=neu))
    return next((o for o in versuche if ort(o) not in belegt), objekt)


def _versetze_schnitt(ebene: Schnittebene, weite_m: float) -> Schnittebene:
    if ebene.hoehe_m is not None:
        return replace(ebene, hoehe_m=round(ebene.hoehe_m + weite_m, 6))
    weg = np.round(weite_m * ebene.normale[:2], 6)
    return replace(
        ebene, **{f: tuple((getattr(ebene, f) + weg).tolist()) for f in ("von_m", "bis_m")}
    )


def verschiebe(projekt: Projekt, art: str, name: str, ort_m):
    ort = tuple(float(x) for x in ort_m)
    if art in {"quelle", "gruppe"}:
        feld = getattr(projekt, FELDER[art])
        feld[name] = replace(feld[name], position_m=ort)
    elif art == "schnitt":
        s = projekt.schnitte[name]
        if s.hoehe_m is not None:
            projekt.schnitte[name] = replace(s, hoehe_m=ort[2])
        else:
            bis = (np.add(s.bis_m, np.subtract(ort[:2], s.von_m))).round(6)
            projekt.schnitte[name] = replace(s, von_m=ort[:2], bis_m=tuple(bis.tolist()))
    else:
        projekt.punkte_m[name] = ort


def ortstext(ort_m) -> str:
    return "; ".join(zahlentext(f"{x:.2f}") for x in ort_m) + " m"


def lies_zahl(text: str) -> float:
    """Zahl mit Komma oder Punkt; ValueError mit verstaendlichem Text."""
    try:
        zahl = float(text.replace("\N{MINUS SIGN}", "-").replace(",", ".").replace("+", ""))
    except ValueError:
        zahl = np.nan
    if not np.isfinite(zahl):
        raise ValueError(_t("„{text}“ ist keine Zahl.", text=text))
    return zahl


# Lautsprecher, Line-Arrays und Gruppen


def boxtypen() -> dict[str, object]:
    """Beschriftung und Typ fuer `mit_typ`: einfache Muster und die Benutzerdatenbank."""
    return {**EINFACH, **boxnamen(Benutzerdatenbank().lautsprecher())}


def boxnamen(boxen: Mapping[str, Mapping]) -> dict[str, str]:
    """Eindeutige Beschriftung -> Kennung; bei gleichem Namen steht die Messdatei dabei."""
    namen = {k: " ".join(filter(None, (a["hersteller"], a["name"]))) for k, a in boxen.items()}
    haeufig = Counter(namen.values())
    ergebnis = {}
    for kennung, name in namen.items():
        if haeufig[name] > 1:
            name = f"{name} ({Path(boxen[kennung]['originaldatei']).stem or kennung})"
        ergebnis[f"{name} ({kennung})" if name in ergebnis else name] = kennung
    return ergebnis


def boxen(objekt: Quelle | LineArray | Gruppe) -> list[Quelle]:
    """Quellen, deren Messdaten ein Objekt benutzt."""
    if isinstance(objekt, LineArray):
        return [objekt.element]
    return list(objekt.quellen.values()) if isinstance(objekt, Gruppe) else [objekt]


def mit_boxen(objekt, aendere: Callable[[Quelle], Quelle]):
    """Dasselbe Objekt mit geaenderten Boxen."""
    if isinstance(objekt, LineArray):
        return replace(objekt, element=aendere(objekt.element))
    if isinstance(objekt, Gruppe):
        return replace(objekt, quellen={n: aendere(q) for n, q in objekt.quellen.items()})
    return aendere(objekt)


def mit_box(objekt, box: Lautsprecher):
    return mit_boxen(
        objekt,
        lambda q: replace(
            q, richtcharakteristik=box.richtcharakteristik, lautsprecher=box,
            pegel_1m_db=box.pegel_1m_db,
        ),
    )  # fmt: skip


def mit_typ(objekt, typ):
    """Andere Box an derselben Stelle; typ: Kennung in der Benutzerdatenbank, `kugel`, `niere`."""
    if not callable(typ):
        return mit_box(objekt, Benutzerdatenbank().lade_lautsprecher(typ))

    def einfach(q: Quelle) -> Quelle:
        pegel = q.pegel_1m_db if np.ndim(q.pegel_1m_db) == 0 else 94.0
        return replace(q, richtcharakteristik=typ, lautsprecher=None, pegel_1m_db=pegel)

    return mit_boxen(objekt, einfach)


def mit_anzahl(array: LineArray, anzahl: int) -> LineArray:
    """Mehr oder weniger Elemente unten; neue uebernehmen den letzten Winkel."""
    alt = array.splay_grad
    letzter = alt[-1] if alt else min(array.erlaubte_splay_grad or (0.0,), key=abs)

    def passe_an(werte, neu):
        return (*werte, *[neu] * anzahl)[:anzahl] if werte else ()

    return replace(
        array,
        splay_grad=(*alt, *[letzter] * anzahl)[: anzahl - 1],
        gain_je_element_db=passe_an(array.gain_je_element_db, 0.0),
        filter_je_element=passe_an(array.filter_je_element, ()),
    )


def mit_element(array: LineArray, nr: int, splay_grad=None, gain_db=None, filter_=None):
    """Aendert das Element nr (ab 0); splay_grad ist der Winkel zum Element darueber."""
    neu = {}
    if splay_grad is not None:
        neu["splay_grad"] = _ersetzt(array.splay_grad, nr - 1, splay_grad)
    if gain_db is not None:
        gains = _ersetzt(array.gain_je_element_db or (0.0,) * array.anzahl, nr, gain_db)
        neu["gain_je_element_db"] = gains if any(gains) else ()
    if filter_ is not None:
        folgen = _ersetzt(array.filter_je_element or ((),) * array.anzahl, nr, tuple(filter_))
        neu["filter_je_element"] = folgen if any(folgen) else ()
    return replace(array, **neu)


def _ersetzt(werte: tuple, nr: int, neu) -> tuple:
    return (*werte[:nr], neu, *werte[nr + 1 :])


def sub_reihe(box: Quelle, anzahl: int, abstand_m: float, ort_m) -> Gruppe:
    """Subs nebeneinander, mittig um ort_m; "1" steht links."""
    y = ((anzahl - 1) / 2 - np.arange(anzahl)) * abstand_m
    quellen = {str(i + 1): replace(box, position_m=(0.0, float(w), 0.0)) for i, w in enumerate(y)}
    return Gruppe(quellen, ort_m)


def sub_niere(box: Quelle, abstand_m: float, ort_m, luft: Luft) -> Gruppe:
    """Zwei Subs hintereinander, die sich nach hinten ausloeschen.

    Der hintere spielt umgepolt und um die Laufzeit des Abstands spaeter.
    """
    zeit = round(abstand_m / luft.schallgeschwindigkeit_m_s, 6)
    vorne = replace(box, position_m=(0.0, 0.0, 0.0))
    hinten = replace(
        box, position_m=(-abstand_m, 0.0, 0.0), verzoegerung_s=zeit, invertiert=not box.invertiert
    )
    return Gruppe({"vorne": vorne, "hinten": hinten}, ort_m)


# Anlagen aus XLD


def passender_typ(modell: str, typen: Mapping[str, object]) -> str:
    """Beschriftung der Messdaten, deren Name dem Modell entspricht, sonst die Kugel."""

    def kern(text: str) -> str:
        return "".join(z for z in text.casefold() if z.isalnum())

    namen = [t for t in typen if t not in EINFACH]
    if gesucht := kern(modell):
        for text in namen:
            if kern(text) == gesucht:
                return text
        for text in namen:  # davor der Hersteller, "4" darf aber nicht zu "x-14" passen
            if text.casefold().endswith(f" {modell.casefold()}"):
                return text
    return next(iter(EINFACH))


def xld_vorlage(typ, pegel_db: float, anzahl: int, hoehe_m: float) -> Quelle | LineArray | None:
    """Vorlage fuer `lade_xld`; None, wenn das Modell ausgelassen wird.

    typ: wie bei `mit_typ`, None oder ein Line-Array des Projekts. Von diesem gilt nur der Aufbau:
        Gain, Delay und EQ des ganzen Arrays kommen aus der Datei.
    pegel_db: Pegel in 1 m je Terz, nur fuer Boxen ohne Messdaten.
    anzahl: mehr als 1 ergibt ein Line-Array ohne Winkel zwischen den Elementen.
    """
    if typ is None:
        return None
    if isinstance(typ, LineArray):
        return replace(typ, verstaerkung_db=0.0, verzoegerung_s=0.0, filter=())
    pegel = pegel_db if callable(typ) else 94.0
    box = mit_typ(Quelle((0, 0, 0), pegel), typ)
    return box if anzahl == 1 else LineArray(box, (0, 0, 0), hoehe_m, [0.0] * (anzahl - 1))


def nullpunktbezug_m(projekt: Projekt) -> np.ndarray:
    """Von wo der Abstand des Nullpunkts zaehlt (x, y): Mitte der Stirnwand.

    Bei einem importierten Modell steht nicht fest, wo die ist; dort gilt der Rand mit dem
    kleinsten x und die Mitte seiner Breite.
    """
    if projekt.saalplan is not None:
        return np.array([0.0, projekt.saalplan.mitte_m]) - projekt.nullpunkt_m
    ecken = np.concatenate([f.ecken_m for f in projekt.raum.flaechen])
    return np.array([ecken[:, 0].min(), (ecken[:, 1].min() + ecken[:, 1].max()) / 2])


def nullpunkttext(ort_m) -> str:
    """Lage des Nullpunkts ab seinem Bezug in Worten."""
    laengs, quer = (round(float(w), 2) + 0.0 for w in ort_m)
    seite = "links" if quer < 0 else "rechts"
    mitte = _t("Mittellinie") if not quer else f"{zahlentext(f'{abs(quer):g}')} m {seite}"
    return (
        _t("{mitte}, {laengs} m ab vorn", mitte=mitte, laengs=zahlentext(f"{laengs:g}"))
        if laengs
        else mitte
    )


class Verlauf:
    """Fruehere Staende eines Projekts zum Zuruecknehmen; Ergebnisse gehoeren nicht dazu.

    Den Nullpunkt haben alle Varianten gemeinsam. Deshalb merkt sich jeder Stand, wie weit er zu
    seiner Zeit insgesamt verschoben war, und rueckt beim Zurueckholen dorthin, wo er jetzt ist.
    weg_m: diese Summe (2,), dasselbe Feld fuer die Verlaeufe aller Varianten.
    """

    FELDER = (
        "name", "raum", "quellen", "gruppen", "punkte_m", "publikum", "schnitte", "stumm", "luft",
        "saalplan", "nullpunkt_m", "offen", "ordner",
    )  # fmt: skip
    LAENGE = 100

    def __init__(self, weg_m: np.ndarray | None = None):
        self.weg_m = np.zeros(2) if weg_m is None else weg_m
        # Stand, weg_m dabei, und um wie viel ihn zu holen den Nullpunkt verschiebt
        self._zurueck: list[tuple[dict, np.ndarray, np.ndarray]] = []
        self._vor: list[tuple[dict, np.ndarray, np.ndarray]] = []
        self._schluessel = None

    @property
    def kann_zurueck(self) -> bool:
        return bool(self._zurueck)

    @property
    def kann_vor(self) -> bool:
        return bool(self._vor)

    def merke(self, projekt: Projekt, schluessel=None) -> bool:
        """Vor einer Aenderung aufrufen. Folgen mit demselben schluessel sind ein Schritt.

        Rueckgabe: ob ein neuer Schritt begann.
        """
        if schluessel is not None and schluessel == self._schluessel:
            return False
        self._schluessel = schluessel
        eintrag = self.stand(projekt), self.weg_m.copy(), np.zeros(2)
        self._zurueck = [*self._zurueck[1 - self.LAENGE :], eintrag]
        self._vor = []
        return True

    def verschiebe(self, weg_m):
        """Nach `merke`: Der Schritt verschiebt den Nullpunkt aller Varianten um weg_m."""
        stand, summe, zurueck = self._zurueck[-1]
        self._zurueck[-1] = stand, summe, zurueck - weg_m
        self.weg_m += weg_m

    def schliesse_schritt(self):
        """Die naechste Aenderung ist ein neuer Schritt, auch mit demselben schluessel."""
        self._schluessel = None

    def verwirf(self):
        """Nimmt das letzte `merke` zurueck, wenn die Aenderung doch nicht stattfand."""
        self._zurueck.pop()
        self._schluessel = None

    def zurueck(self, projekt: Projekt) -> np.ndarray:
        """Rueckgabe: um wie viel sich der Nullpunkt verschob; die Varianten muessen mit."""
        return self._hole(projekt, self._zurueck, self._vor)

    def vor(self, projekt: Projekt) -> np.ndarray:
        return self._hole(projekt, self._vor, self._zurueck)

    def _hole(self, projekt: Projekt, von: list, nach: list) -> np.ndarray:
        stand, summe, weg_m = von.pop()
        nach.append((self.stand(projekt), self.weg_m.copy(), -weg_m))
        self.weg_m += weg_m
        inzwischen = (self.weg_m - summe).round(9)
        if inzwischen.any():  # von einer anderen Variante aus verschoben
            stand = {**stand, **lage_ab(stand, inzwischen)}
        self.stelle_her(projekt, stand)
        return weg_m

    def stand(self, projekt: Projekt) -> dict:
        werte = {feld: getattr(projekt, feld) for feld in self.FELDER}
        return {f: type(w)(w) if isinstance(w, dict | set) else w for f, w in werte.items()}

    def stelle_her(self, projekt: Projekt, stand: dict):
        self._schluessel = None
        for feld, wert in stand.items():
            setattr(projekt, feld, wert)
