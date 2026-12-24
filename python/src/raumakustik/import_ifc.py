# SPDX-License-Identifier: GPL-3.0-or-later
"""Import von Raeumen aus Gebaeudemodellen im Format IFC (ISO 16739), Pflichtenheft F01.

Optional: Das Lesen uebernimmt IfcOpenShell (LGPL), zu installieren mit
`pip install raumakustik[ifc]`.

Ein Gebaeudemodell besteht aus Bauteilen mit Dicke, Fugen und Ueberschneidungen, daraus entsteht
keine geschlossene Huelle. Gelesen wird deshalb der Raumkoerper (IfcSpace), den Architekturprogramme
als Luftvolumen mit ausgeben. Seine Flaechen bekommen das Material des Bauteils dahinter; Tueren,
Fenster und andere Bauteile teilen sie dafuer in Rechtecke auf. Leibungen, Rahmen und Fugen fallen
weg. Mehrere Raeume werden ueber gemeinsame Flaechen und offene Durchbrueche verbunden, Bauteile im
Raum (Stuetzen, Raenge) vom Luftvolumen abgezogen; das erledigt manifold3d (Apache-2.0). Danach
laeuft dieselbe Aufbereitung wie bei OBJ, siehe `import_obj`.
"""

import os
import warnings
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from raumakustik.geometrie import FANG_M, Material, Polygon, Raum, gleiche_punkte
from raumakustik.import_obj import _richte_aus, baue_raum

DAVOR_M = 0.05  # so weit duerfen Bauteile (Tuerzargen, Belaege) in den Raum ragen
FANG_RAUM_M = 2e-3  # naehere Ecken des Raumkoerpers fallen zusammen
FANG_DURCHBRUCH_M = 0.01  # Durchbrueche duerfen so weit vor den Raeumen enden
FANG_SCHNITT_M = 0.06  # Schnittkanten in diesem Abstand fallen zusammen, etwa an Fensterprofilen
MINDESTBREITE_M = 0.1  # schmalere Bauteile teilen keine Flaeche ab und zaehlen nicht im Raum
_BAUTEILE = (
    "IfcWall", "IfcSlab", "IfcRoof", "IfcCovering", "IfcDoor", "IfcWindow", "IfcCurtainWall",
    "IfcPlate", "IfcMember", "IfcColumn", "IfcBeam", "IfcStair", "IfcStairFlight", "IfcRamp",
    "IfcRampFlight", "IfcBuildingElementProxy", "IfcFooting",
)  # fmt: skip


@dataclass(frozen=True)
class IfcRaum:
    """Raumkoerper einer IFC-Datei. kennung: GlobalId. unten_m, oben_m: Huellquader."""

    name: str
    kennung: str
    volumen_m3: float
    unten_m: tuple[float, float, float]
    oben_m: tuple[float, float, float]


@dataclass
class _Bauteil:
    element: object
    ecken_m: np.ndarray  # (N, 3)
    dreiecke: np.ndarray  # (T, 3)
    achsen: np.ndarray  # Spalten: Achsen des Bauteils in Raumkoordinaten
    ort_m: np.ndarray


def ifc_raeume(pfad: str | Path) -> list[IfcRaum]:
    """Raeume einer IFC-Datei, der groesste zuerst."""
    datei = _oeffne(Path(pfad))
    return [r for r, _ in _raeume(datei)]


def ifc_materialien(
    pfad: str | Path,
    raum: str | Sequence[str] | None = None,
    tiefe_m: float = 0.5,
    einbauten: bool | Sequence[str] = True,
) -> dict[str, float]:
    """Materialnamen, die `lade_ifc` fuer diesen Raum braucht, mit ihrer Flaeche in m^2.

    Die uebrigen Angaben wie dort.
    """
    _, stuecke, stoffe, *_ = _lies(Path(pfad), raum, tiefe_m, einbauten)
    flaechen: Counter = Counter()
    for ecken, stoff in zip(stuecke, stoffe, strict=True):
        flaechen[stoff] += float(np.linalg.norm(_vektor(ecken)))
    return dict(flaechen.most_common())


def lade_ifc(
    pfad: str | Path,
    materialien: Mapping[str, Material],
    raum: str | Sequence[str] | None = None,
    ursprung_m: Sequence[float] = (0.0, 0.0, 0.0),
    tiefe_m: float = 0.5,
    einbauten: bool | Sequence[str] = True,
) -> Raum:
    """Raum aus einer IFC-Datei; danach `Raum.pruefe` aufrufen.

    materialien: Zuordnung vom Materialnamen der Datei, siehe `ifc_materialien`. Bei Schichten gilt
        die Schicht, die zum Raum zeigt. Bauteile ohne Material heissen wie ihre Klasse, etwa
        "IfcDoor". "" steht fuer Flaechen ohne Bauteil dahinter, etwa Durchgaenge.
    raum: Name oder Kennung aus `ifc_raeume`; ohne Angabe muss es genau einen geben. Eine
        Liste verbindet mehrere Raeume, die sich beruehren oder zwischen denen ein Durchbruch ohne
        Tuer liegt, etwa Saal und Buehnenhaus.
    ursprung_m: Punkt der Datei, der zum Nullpunkt wird.
    tiefe_m: so weit hinter der Flaeche wird ein Bauteil gesucht, etwa ein Fenster in der Leibung.
    einbauten: Bauteile im Raum (Stuetzen, Treppen, Raenge) als Koerper uebernehmen; oder nur die
        genannten Klassen, etwa ["IfcColumn", "IfcSlab"]. Stangen unter 10 cm Dicke fallen weg.
    """
    raumecken, stuecke, stoffe, namen, hinweise = _lies(Path(pfad), raum, tiefe_m, einbauten)
    grenzen = np.cumsum([len(raumecken)] + [len(s) for s in stuecke])
    ergebnis = baue_raum(
        np.concatenate([raumecken, *stuecke]) - np.asarray(ursprung_m, dtype=float),
        [list(range(a, b)) for a, b in zip(grenzen[:-1], grenzen[1:], strict=True)],
        [(s, s) for s in stoffe],
        namen,
        materialien,
        FANG_M,
    )
    for hinweis in hinweise:
        warnings.warn(hinweis, stacklevel=2)
    return ergebnis


def _oeffne(pfad: Path):
    try:
        import ifcopenshell
        import ifcopenshell.geom  # noqa: F401
    except ImportError as fehler:
        raise ImportError(
            "Fuer IFC-Dateien fehlt IfcOpenShell: pip install raumakustik[ifc]"
        ) from fehler
    if not pfad.is_file():
        raise FileNotFoundError(pfad)
    try:
        return ifcopenshell.open(str(pfad))
    except Exception as fehler:  # fremder Parser, bei beschaedigten Dateien beliebige Fehler
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler}") from fehler


def _formen(datei, elemente) -> list[_Bauteil]:
    """Geometrie in m; Elemente ohne Koerper fehlen."""
    from ifcopenshell import geom

    if not elemente:
        return []
    schritte = geom.iterator(geom.settings(), datei, os.cpu_count() or 1, include=elemente)
    ergebnis = []
    weiter = schritte.initialize()
    while weiter:
        form = schritte.get()
        matrix = np.array(form.transformation.matrix, dtype=float).reshape(4, 4).T
        ecken = np.array(form.geometry.verts, dtype=float).reshape(-1, 3)
        dreiecke = np.array(form.geometry.faces, dtype=int).reshape(-1, 3)
        if len(dreiecke):
            achsen, ort = matrix[:3, :3], matrix[:3, 3]
            element = datei.by_id(form.id)
            ergebnis.append(_Bauteil(element, ecken @ achsen.T + ort, dreiecke, achsen, ort))
        weiter = schritte.next()
    return sorted(ergebnis, key=lambda b: b.element.id())  # Reihenfolge der Threads ist zufaellig


def _raeume(datei) -> list[tuple[IfcRaum, _Bauteil]]:
    ergebnis = []
    for form in _formen(datei, datei.by_type("IfcSpace")):
        e = form.element
        form.dreiecke = _ordne(form)
        if not len(form.dreiecke):
            continue
        d = form.ecken_m[form.dreiecke] - form.ecken_m[0]
        volumen = abs(np.einsum("ij,ij->i", d[:, 0], np.cross(d[:, 1], d[:, 2])).sum()) / 6
        name = " ".join(dict.fromkeys(t for t in (e.Name, e.LongName) if t)) or e.GlobalId
        unten, oben = form.ecken_m.min(axis=0).tolist(), form.ecken_m.max(axis=0).tolist()
        raum = IfcRaum(name, e.GlobalId, float(volumen), tuple(unten), tuple(oben))
        ergebnis.append((raum, form))
    return sorted(ergebnis, key=lambda r: -r[0].volumen_m3)


def _waehle(alle, name: str | None, pfad: Path) -> tuple[IfcRaum, _Bauteil]:
    if not alle:
        raise ValueError(
            f"{pfad.name} enthaelt keine Raeume (IfcSpace). Im Architekturprogramm Raeume anlegen "
            "und beim Export einschliessen"
        )
    treffer = alle
    if name is not None:
        treffer = [
            (r, form) for r, form in alle
            if name in (r.name, r.kennung, form.element.Name, form.element.LongName)
        ]  # fmt: skip
    if len(treffer) == 1:
        return treffer[0]
    if treffer:
        grund = "Bitte einen Raum waehlen (bei gleichen Namen mit der Kennung)"
    else:
        grund, treffer = f"Raum '{name}' gibt es nicht", alle
    liste = ", ".join(f"'{r.name}' ({r.kennung}, {r.volumen_m3:.0f} m3)" for r, _ in treffer[:10])
    mehr = f" und {len(treffer) - 10} weitere" if len(treffer) > 10 else ""
    raise ValueError(f"{grund}: {liste}{mehr}")


def _lies(pfad: Path, name, tiefe_m: float, einbauten):
    """Raumecken, ebene Stuecke der Raumflaeche mit Material und Bauteilname, Hinweise."""
    from ifcopenshell.util.unit import calculate_unit_scale

    if not tiefe_m > 0:
        raise ValueError("tiefe_m muss groesser 0 sein")
    datei = _oeffne(pfad)
    alle = _raeume(datei)
    auswahl = [name] if name is None or isinstance(name, str) else list(name)
    gewaehlt = {r.kennung: (r, form) for r, form in (_waehle(alle, n, pfad) for n in auswahl)}
    if not gewaehlt:
        raise ValueError("Mindestens einen Raum angeben")
    laenge_m = calculate_unit_scale(datei)
    raum = next(iter(gewaehlt.values()))[1]
    if len(gewaehlt) > 1:
        raum = _verbinde(datei, list(gewaehlt.values()))
    elemente = []
    for klasse in _BAUTEILE:
        try:
            elemente += datei.by_type(klasse)
        except RuntimeError:  # Klasse gibt es in dieser IFC-Fassung nicht
            continue
    teile = [t for t in _formen(datei, elemente) if _nahe(t, raum, tiefe_m)]
    raum, teile, hinweise = _baue_ein(raum, teile, einbauten)

    stuecke, stoffe, namen = [], [], []
    schnitte = _Schnitte(raum.ecken_m)
    for einwaerts, ecken in _ebenen(raum):
        for stueck, teil in _teile_auf(ecken, einwaerts, teile, tiefe_m, schnitte):
            stuecke.append(stueck)
            if teil is None:
                stoffe.append("")
                namen.append("")
            else:
                stoffe.append(_materialname(teil, einwaerts, laenge_m))
                namen.append(teil.element.Name or teil.element.is_a())
    return raum.ecken_m[np.unique(raum.dreiecke)], stuecke, stoffe, namen, hinweise


def _nahe(teil: _Bauteil, raum: _Bauteil, abstand_m: float) -> bool:
    """Ob sich die Huellquader bis auf den Abstand beruehren."""
    unten, oben = teil.ecken_m.min(axis=0) - abstand_m, teil.ecken_m.max(axis=0) + abstand_m
    return bool(
        np.all(oben >= raum.ecken_m.min(axis=0)) and np.all(unten <= raum.ecken_m.max(axis=0))
    )


def _koerper(ecken_m: np.ndarray, dreiecke: np.ndarray):
    """Volumenkoerper fuer Verknuepfungen; None, wenn das Netz nicht geschlossen ist."""
    try:
        from manifold3d import Manifold, ManifoldError, Mesh64
    except ImportError as fehler:
        raise ImportError(
            "Um Raeume zu verbinden oder Bauteile im Raum zu uebernehmen, fehlt manifold3d: "
            "pip install raumakustik[ifc]. Ohne Bauteile im Raum: einbauten=False"
        ) from fehler
    nummern = gleiche_punkte(ecken_m, 1e-5)[dreiecke]
    gut = (nummern != np.roll(nummern, 1, axis=1)).all(axis=1)
    genutzt, nummern = np.unique(nummern[gut], return_inverse=True)
    try:
        koerper = Manifold(Mesh64(ecken_m[genutzt], nummern.reshape(-1, 3).astype(np.uint64)))
    except ManifoldError:
        return None
    if koerper.is_empty():
        return None
    if koerper.volume() < 0:
        return _koerper(ecken_m, dreiecke[:, ::-1])
    return koerper


def _netz(koerper, null_m: np.ndarray, element) -> _Bauteil:
    netz = koerper.simplify(FANG_RAUM_M).to_mesh64()
    ecken = np.array(netz.vert_properties, dtype=float)[:, :3] + null_m
    raum = _Bauteil(element, ecken, np.array(netz.tri_verts, dtype=int), np.eye(3), null_m)
    raum.dreiecke = _ordne(raum)
    return raum


def _verbinde(datei, raeume: list[tuple[IfcRaum, _Bauteil]]) -> _Bauteil:
    """Ein Koerper aus mehreren Raeumen und den offenen Durchbruechen zwischen ihnen."""
    null = raeume[0][1].ecken_m[0]
    koerper = []
    for r, form in raeume:
        k = _koerper(form.ecken_m - null, form.dreiecke)
        if k is None:
            raise ValueError(
                f"Raum '{r.name}' ist nicht geschlossen und laesst sich nicht verbinden"
            )
        koerper.append(k)
    offen = [o for o in datei.by_type("IfcOpeningElement") if not o.HasFillings]
    ganz = koerper[0]
    for k in koerper[1:]:
        ganz += k
    for form in _formen(datei, offen):
        if sum(_nahe(form, f, DAVOR_M) for _, f in raeume) < 2:
            continue
        # Laengs der Wanddicke etwas laenger, damit der Durchbruch in beide Raeume reicht
        lokal = (form.ecken_m - form.ort_m) @ form.achsen
        mitte = (lokal.min(axis=0) + lokal.max(axis=0)) / 2
        spanne = np.ptp(lokal, axis=0)
        faktor = np.ones(3)
        k = int(np.argmin(spanne))
        faktor[k] = 1 + 2 * FANG_DURCHBRUCH_M / spanne[k]
        ecken = (mitte + (lokal - mitte) * faktor) @ form.achsen.T + form.ort_m
        durchbruch = _koerper(ecken - null, form.dreiecke)
        if durchbruch and sum((durchbruch ^ k).volume() > 1e-6 for k in koerper) > 1:
            ganz += durchbruch
    inseln = ganz.decompose()
    if len(inseln) > 1:
        gruppen = [
            " + ".join(f"'{r.name}'" for (r, _), k in zip(raeume, koerper, strict=True)
                       if (k ^ insel).volume() > 0.5 * k.volume())
            for insel in inseln
        ]  # fmt: skip
        raise ValueError(
            "Zwischen diesen Raeumen gibt es keine offene Verbindung: " + "; ".join(gruppen)
        )
    return _netz(ganz, null, raeume[0][1].element)


def _baue_ein(raum: _Bauteil, teile: list[_Bauteil], einbauten):
    """Raum ohne das Volumen der Bauteile darin, die Bauteile fuer die Materialsuche, Hinweise."""
    # Ein Bauteil im Raum, das nicht uebernommen wird, soll auch nicht als Boden oder Decke gelten
    frei = _im_raum(raum, teile)
    innen = [t for t, f in zip(teile, frei, strict=True) if f]
    rest = [t for t, f in zip(teile, frei, strict=True) if not f]
    if einbauten is False:
        return raum, rest, []
    klassen = _BAUTEILE if einbauten is True else tuple(einbauten)

    def gewollt(t: _Bauteil) -> bool:
        masse = np.sort(np.ptp((t.ecken_m - t.ort_m) @ t.achsen, axis=0))
        return any(t.element.is_a(k) for k in klassen) and masse[1] >= MINDESTBREITE_M

    null = raum.ecken_m[0]
    innen, ragt = [t for t in innen if gewollt(t)], [t for t in rest if gewollt(t)]
    ragt = [t for t in ragt if _ragt_hinein(raum, t)]
    if not innen and not ragt:
        return raum, rest, []
    luft = _koerper(raum.ecken_m - null, raum.dreiecke)
    if luft is None:
        return raum, rest, ["Raumkoerper nicht geschlossen, Bauteile im Raum nicht uebernommen"]
    abzug, offen = None, Counter()
    for t in innen + ragt:
        k = _koerper(t.ecken_m - null, t.dreiecke)
        if k is None:
            if t not in ragt:
                offen[t.element.is_a()] += 1
            continue
        if t in ragt:
            # Mittlere Dicke der Durchdringung: Belaege und Zargen vor der Wand zaehlen nicht
            schnitt = k ^ luft
            if schnitt.is_empty() or 2 * schnitt.volume() < DAVOR_M * schnitt.surface_area():
                continue
        else:
            rest.append(t)
        abzug = k if abzug is None else abzug + k
    hinweise = []
    if offen:
        hinweise.append(
            "Bauteile im Raum nicht uebernommen, weil ihr Koerper nicht geschlossen ist: "
            + ", ".join(f"{n} x {k}" for k, n in sorted(offen.items()))
        )
    if abzug is None:
        return raum, rest, hinweise
    inseln = sorted((luft - abzug).decompose(), key=lambda k: -k.volume())
    if not inseln:
        raise ValueError("Die Bauteile fuellen den Raum ganz aus")
    verloren = sum(k.volume() for k in inseln[1:])
    if verloren > 0.01 * inseln[0].volume():
        hinweise.append(
            f"Bauteile trennen {verloren:.1f} m3 vom Raum ab, etwa ueber einer Zwischendecke; "
            "gerechnet wird nur mit dem groessten Teil"
        )
    return _netz(inseln[0], null, raum.element), rest, hinweise


def _ragt_hinein(raum: _Bauteil, teil: _Bauteil) -> bool:
    """Grobe Vorauswahl: Huellquader ragen weiter als DAVOR_M ineinander."""
    return _nahe(teil, raum, -DAVOR_M / 2)


def _im_raum(raum: _Bauteil, teile: list[_Bauteil]) -> list[bool]:
    """Ob ein Bauteil frei im Raum steht, also ueber die Haelfte seiner Oberflaeche von Luft umgeben
    ist. Belaege und Zargen bis DAVOR_M vor der Wand zaehlen nicht."""
    if not teile:
        return []
    dreiecke = raum.ecken_m[raum.dreiecke] - raum.ecken_m[0]
    huelle = Raum(
        [Polygon(d, Material("", 0.0)) for d in dreiecke if np.linalg.norm(_vektor(d)) > 1e-8]
    )
    ecken = np.concatenate([t.ecken_m[t.dreiecke] for t in teile]) - raum.ecken_m[0]
    flaeche = np.linalg.norm(np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0]), axis=1)
    mitten = ecken.mean(axis=1)
    innen = huelle.enthaelt(mitten)
    for schritt in DAVOR_M * np.vstack([np.eye(3), -np.eye(3)]):
        innen[innen] = huelle.enthaelt(mitten[innen] + schritt)
    wer = np.repeat(np.arange(len(teile)), [len(t.dreiecke) for t in teile])
    anteil = np.bincount(wer, flaeche * innen) / np.maximum(np.bincount(wer, flaeche), 1e-12)
    return (anteil > 0.5).tolist()


def _vektor(ecken: np.ndarray) -> np.ndarray:
    """Normale mal Flaeche."""
    lokal = ecken - ecken[0]
    return np.cross(lokal, np.roll(lokal, -1, axis=0)).sum(axis=0) / 2


def _ordne(raum: _Bauteil) -> np.ndarray:
    """Dreiecke des Raumkoerpers mit verschmolzenen Ecken und Normalen nach innen."""
    ecken = gleiche_punkte(raum.ecken_m, FANG_RAUM_M)
    while not np.array_equal(ecken, ecken[ecken]):
        ecken = ecken[ecken]
    netz = [d for d in ecken[raum.dreiecke].tolist() if len(set(d)) == 3]
    if netz:
        _richte_aus(netz, raum.ecken_m)
    return np.array(netz, dtype=int).reshape(-1, 3)


def _ebenen(raum: _Bauteil) -> list[tuple[np.ndarray, np.ndarray]]:
    """Dreiecke des Raums nach Ebenen: Normale nach innen und Ecken (T, 3, 3)."""
    ecken = raum.ecken_m[raum.dreiecke]
    lokal = ecken - raum.ecken_m[0]
    vektor = np.cross(lokal[:, 1] - lokal[:, 0], lokal[:, 2] - lokal[:, 0])
    normalen = vektor / np.maximum(np.linalg.norm(vektor, axis=1), 1e-12)[:, None]
    abstand = np.einsum("ij,ij->i", lokal[:, 0], normalen)
    offen = np.ones(len(ecken), dtype=bool)
    ergebnis = []
    for nr in np.argsort(-np.linalg.norm(vektor, axis=1), kind="stable"):
        if offen[nr]:
            gleich = offen & (normalen @ normalen[nr] > 1 - 1e-8)
            gleich &= np.abs(abstand - abstand[nr]) < 1e-4
            gleich[nr] = True
            offen &= ~gleich
            ergebnis.append((normalen[nr], ecken[gleich]))
    return ergebnis


class _Schnitte:
    """Schnittebenen des ganzen Raums. Nachbarflaechen sollen dieselben benutzen, sonst entstehen an
    ihrer gemeinsamen Kante Bruchstuecke unter einem Millimeter."""

    def __init__(self, ecken_m: np.ndarray):
        self._null = ecken_m[0]
        self._ecken = ecken_m - ecken_m[0]
        self._lagen: list[tuple[np.ndarray, list[float]]] = []

    def fange(self, achse: np.ndarray, null: np.ndarray, wert: float) -> float:
        """Vorhandene Lage nahe `wert` (laengs achse ab null) oder diese selbst."""
        treffer = [paar for paar in self._lagen if abs(paar[0] @ achse) > 1 - 1e-9]
        if not treffer:
            treffer = [(achse, np.unique(self._ecken @ achse).tolist())]
            self._lagen += treffer
        richtung, lagen = treffer[0]
        zeichen = 1.0 if richtung @ achse > 0 else -1.0
        versatz = (null - self._null) @ richtung
        lage = versatz + zeichen * wert
        nahe = min(lagen, key=lambda x: abs(x - lage))
        if abs(nahe - lage) < FANG_SCHNITT_M:
            return zeichen * (nahe - versatz)
        lagen.append(lage)
        return wert


def _teile_auf(
    ecken, einwaerts, teile, tiefe_m, schnitte: _Schnitte
) -> list[tuple[np.ndarray, _Bauteil | None]]:
    """Dreiecke (T, 3, 3) einer Ebene, an den Rechtecken der Bauteile dahinter zerschnitten."""
    # Achsen in der Ebene laengs der laengsten Kante; an Waenden waagrecht und senkrecht
    kanten = (np.roll(ecken, -1, axis=1) - ecken).reshape(-1, 3)
    u = kanten[np.argmax(np.linalg.norm(kanten, axis=1))]
    if abs(einwaerts[2]) < 0.99:
        u = np.cross([0.0, 0.0, 1.0], einwaerts)
    u = u / np.linalg.norm(u)
    achsen = np.stack([u, np.cross(einwaerts, u)])
    null = ecken[0, 0]
    eben = (ecken.reshape(-1, 3) - null) @ achsen.T
    unten, oben = eben.min(axis=0), eben.max(axis=0)

    dahinter = []  # Rechteck, Bauteil, Dreiecke in Ebenenkoordinaten (Tiefe zuletzt)
    lage = np.vstack([achsen, -einwaerts])
    for teil in teile:
        dreiecke = ((teil.ecken_m - null) @ lage.T)[teil.dreiecke]
        normale = np.cross(dreiecke[:, 1] - dreiecke[:, 0], dreiecke[:, 2] - dreiecke[:, 0])
        tiefe = dreiecke[..., 2]
        wahl = (np.abs(normale[:, 2]) > 0.9 * np.linalg.norm(normale, axis=1)) & (
            (tiefe.min(axis=1) > -DAVOR_M) & (tiefe.max(axis=1) < tiefe_m)
        )
        wahl &= np.all(dreiecke[..., :2].min(axis=1) < oben, axis=1)
        wahl &= np.all(dreiecke[..., :2].max(axis=1) > unten, axis=1)
        if wahl.any():
            d = dreiecke[wahl]
            punkte = d[..., :2].reshape(-1, 2)
            dahinter.append((punkte.min(axis=0), punkte.max(axis=0), teil, d))

    stuecke = list(ecken)
    for von, bis, *_ in sorted(dahinter, key=lambda r: -np.prod(r[1] - r[0])):
        if np.min(bis - von) < MINDESTBREITE_M:
            continue
        von = np.array([schnitte.fange(achsen[k], null, von[k]) for k in (0, 1)])
        bis = np.array([schnitte.fange(achsen[k], null, bis[k]) for k in (0, 1)])
        stuecke = [s for alt in stuecke for s in _schneide_rechteck(alt, null, achsen, von, bis)]
    return [(s, _bauteil_hinter((s - null) @ achsen.T, dahinter)) for s in stuecke]


def _schneide_rechteck(ecken, null, achsen, von, bis) -> list[np.ndarray]:
    """Zerlegt ein konvexes Stueck in den Teil im Rechteck und bis zu vier daneben."""
    eben = (ecken - null) @ achsen.T
    if np.any(eben.min(axis=0) > bis - 1e-6) or np.any(eben.max(axis=0) < von + 1e-6):
        return [ecken]
    ergebnis = []
    innen: np.ndarray | None = ecken
    for k in (0, 1):
        for grenze, vorzeichen in ((von[k], 1.0), (bis[k], -1.0)):
            if innen is not None:
                abstand = vorzeichen * ((innen - null) @ achsen[k] - grenze)
                innen, aussen = _schneide(innen, abstand), _schneide(innen, -abstand)
                if aussen is not None:
                    ergebnis.append(aussen)
    return ergebnis if innen is None else [*ergebnis, innen]


def _schneide(ecken: np.ndarray, abstand: np.ndarray) -> np.ndarray | None:
    """Teil eines konvexen Vielecks mit abstand >= 0; None, wenn nur Rand uebrig bleibt."""
    abstand = np.where(np.abs(abstand) < 1e-6, 0.0, abstand)
    if not (abstand > 0).any():
        return None
    ergebnis = []
    for i in range(len(ecken)):
        a, b = abstand[i - 1], abstand[i]
        if a * b < 0:
            ergebnis.append(ecken[i - 1] + a / (a - b) * (ecken[i] - ecken[i - 1]))
        if b >= 0:
            ergebnis.append(ecken[i])
    return np.array(ergebnis)


def _bauteil_hinter(eben: np.ndarray, dahinter) -> _Bauteil | None:
    """Bauteil, das an den meisten Stellen des Stuecks als erstes hinter ihm liegt."""
    mitte = eben.mean(axis=0)
    proben = np.vstack([mitte, mitte + 0.6 * (eben[:5] - mitte)])
    tiefste, wer = np.full(len(proben), np.inf), np.full(len(proben), -1)
    for nr, (von, bis, _, d) in enumerate(dahinter):
        if np.any(eben.max(axis=0) < von) or np.any(eben.min(axis=0) > bis):
            continue
        a, ab, ac = d[:, 0], d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]
        nenner = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
        p = proben[:, None] - a[None, :, :2]
        s = (p[..., 0] * ac[:, 1] - p[..., 1] * ac[:, 0]) / nenner
        t = (ab[:, 0] * p[..., 1] - ab[:, 1] * p[..., 0]) / nenner
        drin = (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9)
        tiefe = np.where(drin, a[:, 2] + s * ab[:, 2] + t * ac[:, 2], np.inf).min(axis=1)
        naeher = tiefe < tiefste
        tiefste[naeher], wer[naeher] = tiefe[naeher], nr
    zahl = Counter(wer[wer >= 0].tolist())
    return dahinter[zahl.most_common(1)[0][0]][2] if zahl else None


def _materialname(teil: _Bauteil, einwaerts: np.ndarray, laenge_m: float) -> str:
    """Material der Schicht, die zum Raum zeigt, ersatzweise die Klasse des Bauteils."""
    from ifcopenshell.util.element import get_material, get_materials

    klasse = teil.element.is_a().removesuffix("StandardCase")
    stoff = get_material(teil.element)
    if stoff is None:
        return klasse
    satz = stoff.ForLayerSet if stoff.is_a("IfcMaterialLayerSetUsage") else stoff
    if not satz.is_a("IfcMaterialLayerSet"):
        return " + ".join(dict.fromkeys(m.Name for m in get_materials(teil.element) if m.Name)) or (
            klasse
        )
    schichten = [s.Material.Name for s in satz.MaterialLayers if s.Material and s.Material.Name]
    if not schichten:
        return klasse
    if satz is stoff:  # Lage der Schichten unbekannt
        return schichten[0] if len(set(schichten)) == 1 else " + ".join(dict.fromkeys(schichten))
    # Die erste Schicht beginnt am Versatz. Liegt er an einer Seite des Koerpers, ist das die Seite
    # der ersten Schicht; sonst (bei Decken aus Revit liegt er neben dem Koerper) gilt die Richtung.
    k = {"AXIS1": 0, "AXIS2": 1, "AXIS3": 2}[stoff.LayerSetDirection]
    laengs = (teil.ecken_m - teil.ort_m) @ teil.achsen[:, k]
    versatz = stoff.OffsetFromReferenceLine * laenge_m
    zu_unten, zu_oben = abs(laengs.min() - versatz), abs(laengs.max() - versatz)
    if min(zu_unten, zu_oben) < 0.2 * np.ptp(laengs):
        erste_oben = zu_oben < zu_unten
    else:
        erste_oben = stoff.DirectionSense == "NEGATIVE"
    raum_oben = einwaerts @ teil.achsen[:, k] > 0
    return schichten[0 if raum_oben == erste_oben else -1]
