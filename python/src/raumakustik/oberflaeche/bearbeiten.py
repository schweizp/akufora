# SPDX-License-Identifier: GPL-3.0-or-later
"""Aendern eines Projekts, unabhaengig vom Fenster: Import, Materialien, Objekte, Rueckgaengig."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from raumakustik.geometrie import Material, Polygon, Raum, quader
from raumakustik.import_dxf import lade_dxf
from raumakustik.import_gltf import lade_gltf
from raumakustik.import_ifc import lade_ifc
from raumakustik.import_obj import lade_obj
from raumakustik.import_skp import lade_skp
from raumakustik.kalibrierung import mit_materialien
from raumakustik.materialien import Eintrag
from raumakustik.projekt import Projekt
from raumakustik.publikum import MAX_NEIGUNG_GRAD
from raumakustik.statistik import nachhallzeit_sabine
from raumakustik.texte import zahlentext

#: Kennzeichnet Schichten, denen noch niemand ein Material zugewiesen hat
PLATZHALTER = Eintrag(
    "nicht-zugewiesen", "nicht zugewiesen", "", {1000.0: 0.1}, "Platzhalter, kein Messwert"
)
OHNE_NAMEN = "ohne Material"  # Flaechen, die im 3D-Programm kein Material haben
MODELLE = (".obj", ".glb", ".gltf", ".dxf", ".ifc", ".skp")
MITTEN = slice(13, 19)  # Terzen der Oktaven 500 Hz und 1 kHz
#: Art eines Objekts -> Feld in `Projekt`
FELDER = {
    "quelle": "quellen", "gruppe": "gruppen", "platz": "punkte_m", "flaeche": "publikum",
    "schnitt": "schnitte",
}  # fmt: skip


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
    pfad: str | Path, einheit_m: float = 1.0, y_oben: bool = False, ifc_raum: str | None = None
) -> Raum:
    """Raum aus einer Datei mit einem Platzhalter je Materialnamen.

    einheit_m und y_oben gelten nur fuer OBJ, die anderen Formate geben beides selbst an.
    """
    endung = Path(pfad).suffix.lower()
    if endung == ".obj":
        return lade_obj(pfad, _Platzhalter(), einheit_m, y_oben)
    if endung in {".glb", ".gltf"}:
        return lade_gltf(pfad, _Platzhalter())
    if endung == ".dxf":
        return lade_dxf(pfad, _Platzhalter())
    if endung == ".ifc":
        return lade_ifc(pfad, _Platzhalter(), ifc_raum)
    if endung == ".skp":
        return lade_skp(pfad, _Platzhalter())
    raise ValueError(f"Dateien mit der Endung '{endung}' lassen sich nicht importieren.")


def rechtecksaal(laenge_m: float, breite_m: float, hoehe_m: float) -> Raum:
    waende = [platzhalter("Wände")] * 4
    return quader(
        laenge_m, breite_m, hoehe_m, [*waende, platzhalter("Boden"), platzhalter("Decke")]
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
        return self.material.eintrag.name if self.material.eintrag else "eigene Werte"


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


def mit_streugrad(raum: Raum, schicht: str, streugrad: float) -> Raum:
    material = schichten(raum)[schicht].material
    return mit_materialien(raum, {schicht: replace(material, streugrad=streugrad)})


def mittelwert(grad) -> float:
    """Absorptions- oder Streugrad als Mittel der Oktaven 500 Hz und 1 kHz."""
    return float(np.mean(np.broadcast_to(grad, 28)[MITTEN]))


def sabine_s(raum: Raum) -> float | None:
    """Nachhallzeit nach Sabine bei 500 Hz und 1 kHz; None, wenn nichts absorbiert."""
    alpha = [mittelwert(f.material.absorptionsgrad) for f in raum.flaechen]
    if not any(alpha):
        return None
    return nachhallzeit_sabine(raum.volumen_m3, [f.flaeche_m2 for f in raum.flaechen], alpha)


# Objekte


def neuer_name(stamm: str, vorhanden: Iterable[str]) -> str:
    vorhanden, nr = set(vorhanden), 1
    while f"{stamm} {nr}" in vorhanden:
        nr += 1
    return f"{stamm} {nr}"


def freier_ort(raum: Raum | None, hoehe_m: float) -> tuple[float, float, float]:
    """Ort nahe der Raummitte, hoehe_m ueber dem tiefsten Punkt, auf 0,1 m gerundet."""
    if raum is None:
        return 0.0, 0.0, hoehe_m
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    unten, oben = ecken.min(axis=0), ecken.max(axis=0)
    anteil = np.linspace(0.05, 0.95, 19)
    x, y = (g.ravel() for g in np.meshgrid(*(unten[:2, None] + anteil * (oben - unten)[:2, None])))
    orte = np.round(np.column_stack([x, y, np.full(len(x), unten[2] + hoehe_m)]), 1)
    abstand = np.linalg.norm(orte[:, :2] - (unten + oben)[:2] / 2, axis=1)
    orte = orte[np.argsort(abstand, kind="stable")]
    innen = raum.enthaelt(orte)
    return tuple(orte[np.argmax(innen)].tolist())  # ohne Treffer der mittlere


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
        raise ValueError("Der Name darf nicht leer sein.")
    vergeben = set(getattr(projekt, FELDER[art]))
    if art in {"quelle", "gruppe"}:
        vergeben = {*projekt.quellen, *projekt.gruppen, *projekt.alle_quellen()}
    if neu in vergeben:
        raise ValueError(f"Den Namen „{neu}“ gibt es schon.")
    feld = getattr(projekt, FELDER[art])
    setattr(projekt, FELDER[art], {neu if n == alt else n: w for n, w in feld.items()})
    if alt in projekt.stumm:
        projekt.stumm = projekt.stumm - {alt} | {neu}


def loesche(projekt: Projekt, art: str, name: str):
    feld = getattr(projekt, FELDER[art])
    setattr(projekt, FELDER[art], {n: w for n, w in feld.items() if n != name})
    if art in {"quelle", "gruppe"}:
        projekt.stumm = projekt.stumm - {name}


def verschiebe(projekt: Projekt, art: str, name: str, ort_m):
    ort = tuple(float(x) for x in ort_m)
    if art == "quelle":
        projekt.quellen[name] = replace(projekt.quellen[name], position_m=ort)
    else:
        projekt.punkte_m[name] = ort


def ortstext(ort_m) -> str:
    return "; ".join(zahlentext(f"{x:.2f}") for x in ort_m) + " m"


class Verlauf:
    """Fruehere Staende eines Projekts zum Zuruecknehmen; Ergebnisse gehoeren nicht dazu."""

    FELDER = (
        "name", "raum", "quellen", "gruppen", "punkte_m", "publikum", "schnitte", "stumm", "luft",
    )  # fmt: skip
    LAENGE = 100

    def __init__(self):
        self._zurueck: list[dict] = []
        self._vor: list[dict] = []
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
        self._zurueck = [*self._zurueck[1 - self.LAENGE :], self._stand(projekt)]
        self._vor = []
        return True

    def schliesse_schritt(self):
        """Die naechste Aenderung ist ein neuer Schritt, auch mit demselben schluessel."""
        self._schluessel = None

    def verwirf(self):
        """Nimmt das letzte `merke` zurueck, wenn die Aenderung doch nicht stattfand."""
        self._zurueck.pop()
        self._schluessel = None

    def zurueck(self, projekt: Projekt):
        self._vor.append(self._stand(projekt))
        self._stelle_her(projekt, self._zurueck.pop())

    def vor(self, projekt: Projekt):
        self._zurueck.append(self._stand(projekt))
        self._stelle_her(projekt, self._vor.pop())

    def _stand(self, projekt: Projekt) -> dict:
        werte = {feld: getattr(projekt, feld) for feld in self.FELDER}
        return {f: type(w)(w) if isinstance(w, dict | set) else w for f, w in werte.items()}

    def _stelle_her(self, projekt: Projekt, stand: dict):
        self._schluessel = None
        for feld, wert in stand.items():
            setattr(projekt, feld, wert)
