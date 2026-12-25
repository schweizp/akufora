# SPDX-License-Identifier: GPL-3.0-or-later
"""Import von Raummodellen im Format Wavefront OBJ (Pflichtenheft F01).

3D-Programme liefern meist Dreiecke mit uneinheitlichen Normalen. Der Import richtet die Normalen
zur Luft hin aus und fasst zusammenhaengende ebene Dreiecke gleichen Materials wieder zu einer
Flaeche zusammen. Sonst wuerden Reflexionen auf Dreieckskanten doppelt zaehlen, und der
Rechenaufwand stiege unnoetig.

Annahme: Der Teil mit dem groessten Volumen ist die Raumhuelle, alle davon getrennten Teile sind
Koerper im Raum. Einzelne Platten ohne Dicke behalten ihre Normale; ihre Rueckseite schluckt alles.
Luecken werden nicht repariert, `Raum.pruefe` meldet sie.
"""

from collections import Counter, defaultdict, deque
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from raumakustik.geometrie import EBENHEIT_M, Material, Polygon, Raum, gleiche_punkte

FANG_IMPORT_M = 1e-4  # feiner als FANG_M, damit Flaechen beim Zusammenlegen eben bleiben
MINDESTFLAECHE_M2 = 1e-9


def lade_obj(
    pfad: str | Path,
    materialien: Mapping[str, Material],
    einheit_m: float = 1.0,
    y_oben: bool = False,
) -> Raum:
    """Raum aus einer OBJ-Datei; danach `Raum.pruefe` aufrufen.

    materialien: Zuordnung vom Materialnamen der Datei (usemtl), "" fuer Flaechen ohne Material.
    einheit_m: Laenge einer Dateieinheit in m, z. B. 0.001 bei Millimetern.
    y_oben: Datei hat die y-Achse nach oben statt der z-Achse.
    """
    punkte, flaechen, stoffe, namen = _lies(Path(pfad))
    punkte = punkte * einheit_m
    if y_oben:
        punkte = y_nach_z(punkte)
    return baue_raum(punkte, flaechen, [(s, s) for s in stoffe], namen, materialien)


def y_nach_z(punkte: np.ndarray) -> np.ndarray:
    """Dreht Koordinaten mit y nach oben so, dass z nach oben zeigt."""
    return punkte[:, [0, 2, 1]] * [1, -1, 1]


def vereine_seiten(punkte, flaechen: list[list[int]], stoffe: list[str], namen: list[str]):
    """Doppelt gezeichnete Flaechen zusammengefasst, Stoffe als (vorn, hinten) fuer `baue_raum`.

    Manche Programme schreiben Vorder- und Rueckseite als zwei Flaechen an derselben Stelle.
    """
    ecken = gleiche_punkte(punkte, FANG_IMPORT_M)
    erste: dict[frozenset, int] = {}
    ergebnis: list[list] = []
    for folge, stoff, name in zip(flaechen, stoffe, namen, strict=True):
        nummern = ecken[folge].tolist()
        i = erste.setdefault(frozenset(nummern), len(ergebnis))
        if i == len(ergebnis):
            ergebnis.append([folge, (stoff, stoff), name, _ab_kleinster(nummern)])
        elif _ab_kleinster(nummern) != ergebnis[i][3]:
            ergebnis[i][1] = (ergebnis[i][1][0], stoff)
    return tuple([e[k] for e in ergebnis] for k in range(3))


def baue_raum(
    punkte: np.ndarray,
    flaechen: list[list[int]],
    stoffe: list[tuple[str, str]],
    namen: list[str],
    materialien: Mapping[str, Material],
    kurz_m: float = 0.0,
) -> Raum:
    """Raum aus Flaechen (Punktnummern, Punkte in m, z nach oben), siehe Modulbeschreibung.

    stoffe: je Flaeche das Material der Vorderseite (Ecken gegen den Uhrzeigersinn) und der
    Rueckseite. Es gilt die Seite, die nach dem Ausrichten zur Luft zeigt.
    kurz_m: Ecken in diesem Abstand fallen auf den zuerst genannten Punkt zusammen.
    """
    ecken = gleiche_punkte(punkte, FANG_IMPORT_M).tolist()
    netz, herkunft = [], []
    for nr, flaeche in enumerate(flaechen):
        folge = [ecken[i] for i in flaeche]
        folge = [e for e, vorher in zip(folge, folge[-1:] + folge[:-1], strict=True) if e != vorher]
        for teil in _ebene_teile(folge, punkte):
            netz.append(teil)
            herkunft.append(nr)

    netz = _teile_kanten(netz, punkte)
    if kurz_m > 0:  # erst nach dem Teilen, sonst reissen Ecken von fremden Kanten ab
        netz, geblieben = _verschmelze(netz, punkte, kurz_m)
        herkunft = [herkunft[nr] for nr in geblieben]
        netz = _teile_kanten(netz, punkte, kurz_m)
    vorher = [_flaechenvektor(folge, punkte) for folge in netz]
    _richte_aus(netz, punkte)
    gedreht = [bool(_flaechenvektor(f, punkte) @ v < 0) for f, v in zip(netz, vorher, strict=True)]
    stoff = [stoffe[nr][seite] for nr, seite in zip(herkunft, gedreht, strict=True)]
    fehlend = sorted(name for name in set(stoff) if name not in materialien)
    if fehlend:
        raise ValueError(f"Materialien ohne Zuordnung: {', '.join(map(repr, fehlend))}")
    return Raum(
        [
            Polygon(punkte[folge], materialien[stoff[start]], namen[herkunft[start]])
            for start, folge in _fasse_zusammen(netz, stoff, punkte)
        ]
    )


def _lies(pfad: Path) -> tuple[np.ndarray, list[list[int]], list[str], list[str]]:
    """Punkte, Flaechen als Punktnummern, Material und Gruppenname je Flaeche."""
    punkte, flaechen, stoffe, namen = [], [], [], []
    stoff = name = ""
    text = pfad.read_text(encoding="utf-8-sig", errors="replace").replace("\\\n", " ")
    for nummer, zeile in enumerate(text.split("\n"), 1):
        befehl, _, rest = zeile.split("#")[0].strip().replace("\t", " ").partition(" ")
        rest = rest.strip()
        try:
            if befehl == "v":
                x, y, z = map(float, rest.split()[:3])
                punkte.append((x, y, z))
            elif befehl == "f":
                folge = [int(teil.split("/")[0]) for teil in rest.split()]
                folge = [i - 1 if i > 0 else len(punkte) + i for i in folge]
                if len(folge) < 3 or min(folge) < 0 or max(folge) >= len(punkte):
                    raise ValueError
                flaechen.append(folge)
                stoffe.append(stoff)
                namen.append(name)
            elif befehl == "usemtl":
                stoff = rest
            elif befehl in ("g", "o"):
                name = rest
        except ValueError:
            raise ValueError(f"{pfad.name}, Zeile {nummer} ist ungueltig: {zeile[:60]}") from None
    if not flaechen:
        raise ValueError(f"{pfad.name} enthaelt keine Flaechen")
    feld = np.array(punkte)
    if not np.all(np.isfinite(feld)):
        raise ValueError(f"{pfad.name} enthaelt ungueltige Koordinaten")
    return feld, flaechen, stoffe, namen


def _flaechenvektor(folge: list[int], punkte: np.ndarray) -> np.ndarray:
    """Normale mal Flaeche in m^2 (Newell)."""
    lokal = punkte[folge] - punkte[folge[0]]
    return np.cross(lokal, np.roll(lokal, -1, axis=0)).sum(axis=0) / 2


def _ebene_teile(folge: list[int], punkte: np.ndarray) -> list[list[int]]:
    """Die Flaeche selbst oder bei einem windschiefen Viereck zwei Dreiecke."""
    if len(folge) <= 3:
        return [folge] if len(folge) == 3 else []
    vektor = _flaechenvektor(folge, punkte)
    betrag = np.linalg.norm(vektor)
    hoehe = (punkte[folge] - punkte[folge[0]]) @ vektor / max(betrag, MINDESTFLAECHE_M2)
    if np.max(np.abs(hoehe)) <= EBENHEIT_M / 2:
        return [folge]
    if len(folge) == 4:
        a, b, c, d = folge
        return [[a, b, c], [a, c, d]]
    raise ValueError("Unebene Flaeche mit mehr als 4 Ecken, bitte trianguliert exportieren")


def _teile_kanten(
    netz: list[list[int]], punkte: np.ndarray, fang_m: float = FANG_IMPORT_M
) -> list[list[int]]:
    """Fuegt Ecken, die mitten auf der offenen Kante einer Flaeche liegen, dort als Ecke ein."""
    anzahl = Counter((min(k), max(k)) for f in netz for k in zip(f, f[1:] + f[:1], strict=True))
    # Mehr als zwei, wo sich Koerper laengs einer Kante beruehren
    offen = [k for k, n in anzahl.items() if n != 2]
    ecken = np.unique([e for k in offen for e in k]).astype(int)
    einschub = {}
    for a, b in offen:
        strecke = punkte[b] - punkte[a]
        laenge = np.linalg.norm(strecke)
        rel = punkte[ecken] - punkte[a]
        t = rel @ strecke / laenge
        quer = np.linalg.norm(rel - np.outer(t / laenge, strecke), axis=1)
        drauf = (t > fang_m) & (t < laenge - fang_m) & (quer < fang_m)
        if drauf.any():
            folge = ecken[drauf][np.argsort(t[drauf])].tolist()
            einschub[a, b], einschub[b, a] = folge, folge[::-1]
    if not einschub:
        return netz
    return [
        [e for a, b in zip(f, f[1:] + f[:1], strict=True) for e in (a, *einschub.get((a, b), ()))]
        for f in netz
    ]


def _verschmelze(netz, punkte, abstand_m) -> tuple[list[list[int]], list[int]]:
    """Flaechen mit zusammengefallenen Ecken und die Nummern derer, die dabei uebrig bleiben."""
    ziel = gleiche_punkte(punkte, abstand_m)
    while not np.array_equal(ziel, ziel[ziel]):
        ziel = ziel[ziel]
    neu, geblieben = [], []
    for nr, flaeche in enumerate(netz):
        folge: list[int] = []
        for e in ziel[flaeche].tolist():
            if folge and folge[-1] == e:
                continue
            if len(folge) > 1 and folge[-2] == e:  # hin und zurueck
                folge.pop()
            else:
                folge.append(e)
        while len(folge) > 1 and folge[0] == folge[-1]:
            folge.pop()
            if len(folge) > 2 and folge[1] == folge[-1]:
                folge.pop(0)
        if len(folge) > 2:
            neu.append(folge)
            geblieben.append(nr)
    # Vorder- und Rueckseite einer verschwundenen Schicht heben sich auf
    gesehen: dict[tuple, int] = {}
    weg = set()
    for i, folge in enumerate(neu):
        gegen = gesehen.pop(_ab_kleinster(folge[::-1]), None)
        if gegen is None:
            gesehen[_ab_kleinster(folge)] = i
        else:
            weg |= {i, gegen}
    return (
        [f for i, f in enumerate(neu) if i not in weg],
        [nr for i, nr in enumerate(geblieben) if i not in weg],
    )


def _ab_kleinster(folge: list[int]) -> tuple[int, ...]:
    """Dieselbe Eckenfolge, beginnend bei der kleinsten Nummer."""
    i = folge.index(min(folge))
    return tuple(folge[i:] + folge[:i])


def _nachbarn(netz: list[list[int]]) -> list[list[tuple[int, bool]]]:
    """Je Flaeche die Nachbarn ueber Kanten mit genau zwei Flaechen, und ob beide gleich laufen."""
    kanten = defaultdict(list)
    for nr, folge in enumerate(netz):
        for a, b in zip(folge, folge[1:] + folge[:1], strict=True):
            kanten[min(a, b), max(a, b)].append((nr, a < b))
    nachbarn: list[list[tuple[int, bool]]] = [[] for _ in netz]
    for eintraege in kanten.values():
        if len(eintraege) == 2:
            (i, vor_i), (j, vor_j) = eintraege
            nachbarn[i].append((j, vor_i != vor_j))
            nachbarn[j].append((i, vor_i != vor_j))
    return nachbarn


def _richte_aus(netz: list[list[int]], punkte: np.ndarray) -> None:
    """Dreht Flaechen um, bis alle Normalen zur Luft zeigen (siehe Modulbeschreibung)."""
    nachbarn = _nachbarn(netz)
    drehen: list[bool | None] = [None] * len(netz)
    teile = []
    for start in range(len(netz)):
        if drehen[start] is not None:
            continue
        drehen[start] = False
        teil, offen = [start], deque([start])
        while offen:
            nr = offen.popleft()
            for nachbar, passt in nachbarn[nr]:
                if drehen[nachbar] is None:
                    drehen[nachbar] = drehen[nr] == passt
                    teil.append(nachbar)
                    offen.append(nachbar)
        for nr in teil:
            if drehen[nr]:
                netz[nr].reverse()
        mitte = punkte[sorted({e for nr in teil for e in netz[nr]})].mean(axis=0)
        volumen = (
            sum(_flaechenvektor(netz[nr], punkte) @ (punkte[netz[nr][0]] - mitte) for nr in teil)
            / 3
        )  # positiv: Normalen zeigen vom Teil weg
        teile.append((volumen, teil))

    huelle = max(range(len(teile)), key=lambda i: abs(teile[i][0]))
    for i, (volumen, teil) in enumerate(teile):
        if (volumen > 0) == (i == huelle) and abs(volumen) > MINDESTFLAECHE_M2:
            for nr in teil:
                netz[nr].reverse()


def _fasse_zusammen(netz, stoff, punkte) -> list[tuple[int, list[int]]]:
    """Ebene Gebiete gleichen Materials als (groesste Ausgangsflaeche, Eckenfolge)."""
    vektoren = np.array([_flaechenvektor(folge, punkte) for folge in netz])
    groesse = np.linalg.norm(vektoren, axis=1)
    nachbarn = _nachbarn(netz)
    frei = [True] * len(netz)
    ergebnis = []
    for start in np.argsort(-groesse, kind="stable").tolist():
        if not frei[start] or groesse[start] < MINDESTFLAECHE_M2:
            continue
        normale = vektoren[start] / groesse[start]
        frei[start] = False
        gebiet, offen = [start], deque([start])
        while offen:
            for nr, passt in nachbarn[offen.popleft()]:
                if not (frei[nr] and passt and stoff[nr] == stoff[start]):
                    continue
                hoehe = (punkte[netz[nr]] - punkte[netz[start][0]]) @ normale
                gleich = vektoren[nr] @ normale > 0 or groesse[nr] < MINDESTFLAECHE_M2
                if gleich and np.max(np.abs(hoehe)) < EBENHEIT_M / 4:
                    frei[nr] = False
                    gebiet.append(nr)
                    offen.append(nr)
        umriss = _umriss([netz[nr] for nr in gebiet], punkte, normale)
        if _ist_eben(umriss, punkte):
            ergebnis.append((start, umriss))
        else:  # verschmolzene Ecken koennen schmale Gebiete kippen
            ergebnis += [(nr, d) for nr in gebiet for d in _zerlege(netz[nr], punkte)]
    return ergebnis


def _ist_eben(folge: list[int], punkte: np.ndarray) -> bool:
    """Wie in `Polygon` geprueft; Flaechen ohne Inhalt gelten als eben."""
    vektor = _flaechenvektor(folge, punkte)
    hoehe = (punkte[folge] - punkte[folge[0]]) @ vektor
    return bool(np.max(np.abs(hoehe)) <= EBENHEIT_M * np.linalg.norm(vektor))


def _zerlege(folge: list[int], punkte: np.ndarray) -> list[list[int]]:
    """Konvexes Stueck unveraendert oder, wenn es nicht eben ist, in Dreiecke geteilt."""
    ergebnis = []
    while len(folge) > 3 and not _ist_eben(folge, punkte):

        def kleinster(i, folge=folge):  # Inhalt des Dreiecks an Ecke i oder des Rests ohne sie
            ohr, rest = (
                [folge[i - 1], folge[i], folge[(i + 1) % len(folge)]],
                folge[:i] + folge[i + 1 :],
            )
            return min(np.linalg.norm(_flaechenvektor(f, punkte)) for f in (ohr, rest))

        i = max(range(len(folge)), key=kleinster)
        ergebnis.append([folge[i - 1], folge[i], folge[(i + 1) % len(folge)]])
        folge = folge[:i] + folge[i + 1 :]
    return [
        f
        for f in (*ergebnis, folge)
        if np.linalg.norm(_flaechenvektor(f, punkte)) > MINDESTFLAECHE_M2
    ]


def _umriss(folgen: list[list[int]], punkte: np.ndarray, normale: np.ndarray) -> list[int]:
    """Rand eines Gebiets als eine Eckenfolge.

    Loecher werden ueber eine Naht angeschlossen, die der Rand hin und zurueck durchlaeuft. Sie
    hebt sich bei Flaeche, Innen-Test und Kantenpruefung auf.
    """
    if len(folgen) == 1:
        return folgen[0]
    kanten = Counter(k for f in folgen for k in zip(f, f[1:] + f[:1], strict=True))
    rand = [(a, b) for a, b in sorted(kanten) for _ in range(kanten[a, b] - kanten.get((b, a), 0))]
    nach = defaultdict(list)
    for a, b in rand:
        nach[a].append(b)
    ringe = []
    for a, _ in rand:
        while nach[a]:
            ring = [a]
            while (b := nach[ring[-1]].pop()) != a:
                ring.append(b)
            ringe.append(ring)

    u = np.cross(normale, np.eye(3)[np.argmin(np.abs(normale))])
    eben = punkte @ np.stack([u / np.linalg.norm(u), np.cross(normale, u / np.linalg.norm(u))]).T
    von, bis = eben[[a for a, _ in rand]], eben[[b for _, b in rand]]
    umriss = ringe.pop(0)
    while ringe:
        r, i, j = _naht(umriss, ringe, eben, von, bis)
        ring = ringe.pop(r)
        ring = ring[j:] + ring[:j]
        if umriss[i] == ring[0]:
            umriss = umriss[:i] + ring + umriss[i:]
        else:
            umriss = umriss[: i + 1] + ring + ring[:1] + umriss[i:]
    return umriss


def _naht(umriss, ringe, eben, von, bis) -> tuple[int, int, int]:
    """Kuerzeste Verbindung (Ring, Ecke im Umriss, Ecke im Ring), die keinen Rand kreuzt."""
    ziele = [(r, j) for r, ring in enumerate(ringe) for j in range(len(ring))]
    p, q = eben[umriss], eben[[ringe[r][j] for r, j in ziele]]
    abstand = np.linalg.norm(p[:, None] - q[None], axis=2)

    def seite(a, b, c):
        return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (
            c[..., 0] - a[..., 0]
        )

    reihenfolge = np.argsort(abstand, axis=None)
    for i, k in zip(*np.unravel_index(reihenfolge, abstand.shape), strict=True):
        a, b = p[i], q[k]
        kreuzt = (seite(a, b, von) * seite(a, b, bis) < -1e-18) & (
            seite(von, bis, a) * seite(von, bis, b) < -1e-18
        )
        if not kreuzt.any():
            return ziele[k][0], int(i), ziele[k][1]
    raise ValueError("Flaeche mit Loch laesst sich nicht zusammenfassen")
