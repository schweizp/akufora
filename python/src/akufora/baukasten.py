# SPDX-License-Identifier: GPL-3.0-or-later
"""Saele aus einfachen Teilen bauen, wenn es kein 3D-Modell gibt (Pflichtenheft F01).

Grundriss hochziehen, Anbauten (Buehnenhaus, Nischen) anfuegen, Koerper (Buehne, Rang, Stuetzen)
hineinstellen, Felder mit anderem Material auf Waende und Boeden legen. Das Verknuepfen der Koerper
uebernimmt manifold3d (Apache-2.0), zu installieren mit `pip install akufora[baukasten]`.
"""

import warnings
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from akufora.geometrie import FANG_M, Material, Raum
from akufora.import_ifc import _schneide
from akufora.import_obj import baue_raum
from akufora.texte import zahlentext

BRUESTUNG_DICKE_M = 0.1
SAAL = "Saal"


@dataclass(frozen=True)
class Dach:
    """Schraege Decke, Hoehen ueber dem Boden des Raumteils.

    richtung_grad: Richtung im Grundriss, in der das Pultdach ansteigt, beim Satteldach quer zum
        First (0 = x-Achse, 90 = y-Achse).
    sattel: False fuer ein Pultdach von traufe_m bis first_m.
    """

    traufe_m: float
    first_m: float
    richtung_grad: float = 90.0
    sattel: bool = True

    def __post_init__(self):
        if not 0 <= self.traufe_m < self.first_m:
            raise ValueError("Der First muss höher liegen als die Traufe")


def rechteck(
    x_m: float, y_m: float, laenge_m: float, breite_m: float, drehung_grad: float = 0.0
) -> np.ndarray:
    """Grundriss eines Rechtecks, laenge_m laengs x; gedreht wird um die Ecke (x_m, y_m)."""
    if not (laenge_m > 0 and breite_m > 0):
        raise ValueError("Länge und Breite müssen größer 0 sein")
    c, s = np.cos(np.radians(drehung_grad)), np.sin(np.radians(drehung_grad))
    ecken = np.array([(0, 0), (laenge_m, 0), (laenge_m, breite_m), (0, breite_m)], dtype=float)
    return ecken @ np.array([[c, s], [-s, c]]) + [x_m, y_m]


class Saal:
    """Baukasten; `raum` liefert den fertigen Raum.

    grundriss_m: Ecken (E, 2) von oben gesehen gegen den Uhrzeigersinn. Wand 1 liegt zwischen der
        ersten und zweiten Ecke, Wand 2 zwischen der zweiten und dritten usw.
    hoehe_m: Raumhoehe oder ein `Dach`. Der Boden liegt bei z = 0.
    waende: ein Material fuer alle oder eines je Wand.

    Koerper duerfen ueber die Huelle hinausragen; das ist an schraegen Waenden besser als eine
    schmale Fuge. Spaetere Felder ueberdecken fruehere.
    """

    def __init__(
        self,
        grundriss_m,
        hoehe_m: float | Dach,
        boden: Material,
        waende: Material | Sequence[Material],
        decke: Material,
    ):
        self._stoffe: list[tuple[Material, str]] = []  # nach Kennzahl der Flaeche
        self._nummern: dict[tuple[str, str], int] = {}
        self._grundrisse: dict[str, np.ndarray] = {}
        self._boeden: dict[str, float] = {}
        self._luft: list = []
        self._koerper: list = []
        self._felder: list[tuple[str, str, str, list[np.ndarray], Material]] = []
        self._vorgabe = (boden, waende, decke)
        self._hoechster = 0.0
        self.anbau(SAAL, grundriss_m, hoehe_m)

    def anbau(
        self,
        name: str,
        grundriss_m,
        hoehe_m: float | Dach,
        unten_m: float = 0.0,
        boden: Material | None = None,
        waende: Material | Sequence[Material] | None = None,
        decke: Material | None = None,
    ):
        """Weiterer Raumteil. Wo er andere Teile beruehrt oder ueberlappt, ist die Wand offen.

        Ein Buehnenhaus hinter einem Portal sind zwei Anbauten: der Durchbruch in Wanddicke und
        dahinter das Haus. Ein Orchestergraben hat unten_m < 0 und reicht bis zum Saalboden.
        Ohne eigene Materialien gelten die des Saals; seine Waende nur, wenn es eines fuer alle ist.
        """
        ecken = _grundriss(grundriss_m, drehen=False)
        b, w, d = self._vorgabe
        boden, decke = boden or b, decke or d
        if waende is None:
            waende = w
            if name != SAAL and not isinstance(w, Material):
                raise ValueError(f"'{name}' braucht eigene Wandmaterialien")
        liste = [waende] * len(ecken) if isinstance(waende, Material) else list(waende)
        if len(liste) != len(ecken):
            raise ValueError(f"'{name}' hat {len(ecken)} Wände, aber {len(liste)} Materialien")
        dach = hoehe_m if isinstance(hoehe_m, Dach) else None
        hoehe = dach.first_m if dach else hoehe_m
        if not hoehe > 0:
            raise ValueError("Die Höhe muss größer 0 sein")
        self._neu(name, ecken, unten_m)
        seiten = [self._flaeche(name, f"Wand {i + 1}", m) for i, m in enumerate(liste)]
        unten = self._flaeche(name, "Boden", boden)
        oben = self._flaeche(name, "Decke", decke)
        z = np.full(len(ecken), float(unten_m))
        teil = _prisma(ecken, z, z + hoehe + (1.0 if dach else 0.0), seiten, unten, oben)
        if dach:
            for schnitt in _ueber_dach(ecken, unten_m, dach, oben):
                teil -= schnitt
        self._luft.append(teil)
        self._hoechster = max(self._hoechster, unten_m + hoehe)

    def koerper(
        self,
        name: str,
        grundriss_m,
        unten_m: float | tuple[float, float],
        oben_m: float | tuple[float, float],
        material: Material,
        oben: Material | None = None,
        richtung_grad: float = 0.0,
    ):
        """Fester Koerper mit senkrechten Seiten, etwa Buehne, Tribuene oder Reflektor.

        unten_m, oben_m: Hoehe ueber z = 0, bei schraegen Flaechen (vorn, hinten): Zwischen beiden
            steigt die Flaeche in richtung_grad (0 = x-Achse, 90 = y-Achse) gleichmaessig an.
        oben: Material der Oberseite, falls es abweicht. Stufen einer Tribuene werden nicht
            nachgebildet, ihre Wirkung gehoert in den Streugrad.
        """
        ecken = _grundriss(grundriss_m)
        lage = ecken @ _richtung(richtung_grad)
        lage = (lage - lage.min()) / np.ptp(lage)
        tief, hoch = (_hoehe(w, lage) for w in (unten_m, oben_m))
        if np.any(tief > hoch) or np.all(tief == hoch):
            raise ValueError(f"Die Oberseite von '{name}' muss über der Unterseite liegen")
        self._neu(name, ecken, float(tief.min()))
        seiten = [self._flaeche(name, f"Seite {i + 1}", material) for i in range(len(ecken))]
        unterseite = self._flaeche(name, "Unterseite", material)
        oberseite = self._flaeche(name, "Oberseite", oben or material)
        self._koerper.append(_prisma(ecken, tief, hoch, seiten, unterseite, oberseite))

    def buehne(self, grundriss_m, hoehe_m: float, material: Material, name: str = "Buehne"):
        """Podest auf dem Saalboden."""
        self.koerper(name, grundriss_m, 0.0, hoehe_m, material)

    def rang(
        self,
        name: str,
        grundriss_m,
        unterkante_m: float | tuple[float, float],
        dicke_m: float,
        material: Material,
        boden: Material | None = None,
        richtung_grad: float = 0.0,
        bruestung_m: float = 0.0,
    ):
        """Freie Platte, waagrecht oder nach hinten ansteigend (vorn, hinten) wie bei `koerper`.

        boden: Material der Oberseite. bruestung_m: Hoehe ueber der Platte an den Kanten, die gegen
            richtung_grad zeigen, also zur Buehne hin.
        """
        if not dicke_m > 0:
            raise ValueError("Die Dicke muss größer 0 sein")
        paar = np.broadcast_to(np.asarray(unterkante_m, dtype=float), (2,))
        ecken = _grundriss(grundriss_m)
        unten, oben = tuple(paar), tuple(paar + dicke_m)
        self.koerper(name, ecken, unten, oben, material, boden, richtung_grad)
        if not bruestung_m > 0:
            return
        r = _richtung(richtung_grad)
        nr = 0
        for a, b in zip(ecken, np.roll(ecken, -1, axis=0), strict=True):
            laengs = (b - a) / np.linalg.norm(b - a)
            einwaerts = np.array([-laengs[1], laengs[0]])
            if einwaerts @ r > 0.5:
                nr += 1
                innen = einwaerts * BRUESTUNG_DICKE_M
                hoehe = paar[0] + dicke_m
                # Beginnt in der Platte, damit beide zu einem Koerper verschmelzen
                self.koerper(f"{name} Bruestung {nr}", [a, b, b + innen, a + innen],
                             hoehe - dicke_m / 2, hoehe + bruestung_m, material)  # fmt: skip

    def stuetze(
        self,
        name: str,
        mitte_m: Sequence[float],
        staerke_m: float,
        material: Material,
        unten_m: float = 0.0,
        oben_m: float | None = None,
        rund: bool = False,
    ):
        """Quadratische oder runde Stuetze, ohne oben_m bis zur Decke.

        rund: als Zwoelfeck mit gleicher Querschnittsflaeche.
        """
        if not staerke_m > 0:
            raise ValueError("Die Stärke muss größer 0 sein")
        if rund:
            winkel = np.radians(15 + 30 * np.arange(12))
            radius = staerke_m / 2 * np.sqrt(np.pi / (6 * np.sin(np.radians(30))))
            ecken = radius * np.column_stack([np.cos(winkel), np.sin(winkel)])
        else:
            ecken = rechteck(-staerke_m / 2, -staerke_m / 2, staerke_m, staerke_m)
        # Ueber das bisher hoechste Dach hinaus, ohne genau darauf zu enden
        oben = self._hoechster + 1.0 if oben_m is None else oben_m
        self.koerper(name, ecken + np.asarray(mitte_m, dtype=float), unten_m, oben, material)

    def wandfeld(
        self,
        name: str,
        wand: int,
        von_m: float,
        bis_m: float,
        unten_m: float,
        oben_m: float,
        material: Material,
        teil: str = SAAL,
    ):
        """Rechteck mit anderem Material auf einer Wand, etwa Vorhang, Tuer oder Fenster.

        wand: Nummer ab 1. von_m, bis_m: laengs der Wand ab ihrer ersten Ecke. unten_m, oben_m:
            ueber dem Boden des Raumteils. teil: Name eines Anbaus oder Koerpers (dort: Seite).
        """
        ecken = self._ecken(teil)
        if not 1 <= wand <= len(ecken):
            raise ValueError(f"'{teil}' hat die Wände 1 bis {len(ecken)}")
        a, b = ecken[wand - 1], ecken[wand % len(ecken)]
        laenge = float(np.linalg.norm(b - a))
        if not (0 <= von_m < bis_m <= laenge + FANG_M and unten_m < oben_m):
            raise ValueError(f"Das Feld '{name}' passt nicht auf die {laenge:.2f} m lange Wand")
        r, z = (b - a) / laenge, self._boeden[teil]
        zelle = np.array([
            [*r, 0, -(r @ a) - von_m], [*-r, 0, r @ a + bis_m],
            [0, 0, 1, -z - unten_m], [0, 0, -1, z + oben_m],
        ])  # fmt: skip
        art = "Wand" if (teil, "Boden") in self._nummern else "Seite"
        self._felder.append((name, teil, f"{art} {wand}", [zelle], material))

    def bodenfeld(
        self,
        name: str,
        grundriss_m,
        material: Material,
        teil: str = SAAL,
        seite: str | None = None,
    ):
        """Feld mit anderem Material auf dem Boden, etwa Publikum oder Teppich.

        teil: Name eines Anbaus oder Koerpers. seite: "Boden" oder "Decke", bei Koerpern "Oberseite"
            oder "Unterseite"; ohne Angabe die begehbare.
        """
        self._ecken(teil)
        raumteil = (teil, "Boden") in self._nummern
        seite = seite or ("Boden" if raumteil else "Oberseite")
        if seite not in (("Boden", "Decke") if raumteil else ("Oberseite", "Unterseite")):
            raise ValueError(f"'{teil}' hat keine Seite '{seite}'")
        ecken = _grundriss(grundriss_m)
        zellen = []
        for dreieck in ecken[_dreiecke(ecken)]:
            kante = np.roll(dreieck, -1, axis=0) - dreieck
            innen = np.column_stack([-kante[:, 1], kante[:, 0]])
            innen /= np.linalg.norm(innen, axis=1)[:, None]
            abstand = -np.einsum("ij,ij->i", innen, dreieck)
            zellen.append(np.column_stack([innen, np.zeros(3), abstand]))
        self._felder.append((name, teil, seite, zellen, material))

    def raum(self) -> Raum:
        """Geschlossener Raum. Namen der Flaechen: "Saal Wand 1", "Rang Unterseite", Felder."""
        luft = self._luft[0]
        for teil in self._luft[1:]:
            luft += teil
        if len(luft.decompose()) > 1:
            raise ValueError("Ein Anbau berührt keinen anderen Raumteil")
        for koerper in self._koerper:
            luft -= koerper
        inseln = sorted(luft.decompose(), key=lambda k: -k.volume())
        if not inseln or luft.is_empty():
            raise ValueError("Die Körper füllen den Raum ganz aus")
        verloren = sum(k.volume() for k in inseln[1:])
        if verloren > 1e-6:
            volumen = zahlentext(f"{verloren:.1f}")
            warnings.warn(
                f"Körper trennen {volumen} m³ vom Raum ab; gerechnet wird nur mit dem größten Teil",
                stacklevel=2,
            )
        netz = inseln[0].to_mesh64()
        ecken = np.array(netz.vert_properties, dtype=float)[:, :3]
        # Luft liegt innen, die Dreiecke von manifold3d zeigen nach aussen
        stuecke = list(ecken[np.array(netz.tri_verts, dtype=int)][:, ::-1])
        kennzahl = np.array(netz.face_id, dtype=int).tolist()
        stoffe = list(self._stoffe)
        for name, teil, seite, zellen, material in self._felder:
            # Auch auf Stuecken frueherer Felder derselben Flaeche
            ziele = {self._nummern[teil, seite]}
            ziele |= {i for i, s in enumerate(stoffe) if len(s) > 2 and s[2] == (teil, seite)}
            stoffe.append((material, name, (teil, seite)))
            stuecke, kennzahl, getroffen = _lege_feld(
                stuecke, kennzahl, ziele, zellen, len(stoffe) - 1
            )
            if not getroffen:
                raise ValueError(
                    f"Das Feld '{name}' liegt nicht auf '{teil} {seite}' oder ist dort verdeckt"
                )
        grenzen = np.cumsum([len(ecken)] + [len(s) for s in stuecke])
        ergebnis = baue_raum(
            np.concatenate([ecken, *stuecke]),
            [list(range(a, b)) for a, b in zip(grenzen[:-1], grenzen[1:], strict=True)],
            [(str(k), str(k)) for k in kennzahl],
            [stoffe[k][1] for k in kennzahl],
            {str(k): s[0] for k, s in enumerate(stoffe)},
            FANG_M,
        )
        if fehler := ergebnis.pruefe():
            raise ValueError(
                "Die Hülle ist nicht geschlossen, vermutlich durch Teile mit wenigen Millimetern "
                "Abstand: " + "; ".join(fehler)
            )
        return ergebnis

    def _neu(self, name: str, ecken: np.ndarray, unten_m: float):
        if name in self._grundrisse:
            raise ValueError(f"'{name}' gibt es schon")
        self._grundrisse[name], self._boeden[name] = ecken, float(unten_m)

    def _flaeche(self, teil: str, seite: str, material: Material) -> int:
        self._stoffe.append((material, f"{teil} {seite}"))
        self._nummern[teil, seite] = len(self._stoffe) - 1
        return len(self._stoffe) - 1

    def _ecken(self, teil: str) -> np.ndarray:
        if teil not in self._grundrisse:
            raise ValueError(f"'{teil}' gibt es nicht: {', '.join(self._grundrisse)}")
        return self._grundrisse[teil]


def _manifold():
    try:
        import manifold3d
    except ImportError as fehler:
        raise ImportError(
            "Für den Baukasten fehlt manifold3d: pip install akufora[baukasten]"
        ) from fehler
    return manifold3d


def _richtung(grad: float) -> np.ndarray:
    return np.round([np.cos(np.radians(grad)), np.sin(np.radians(grad))], 15)


def _hoehe(wert, lage: np.ndarray) -> np.ndarray:
    vorn, hinten = np.broadcast_to(np.asarray(wert, dtype=float), (2,))
    return vorn + (hinten - vorn) * lage


def _dreiecke(ecken: np.ndarray) -> np.ndarray:
    return np.asarray(_manifold().triangulate([ecken]), dtype=int)


def _grundriss(ecken_m, drehen: bool = True) -> np.ndarray:
    """Geprueft und gegen den Uhrzeigersinn; mit drehen=False ist die Gegenrichtung ein Fehler."""
    ecken = np.array(ecken_m, dtype=float)
    if ecken.ndim != 2 or ecken.shape[1] != 2 or len(ecken) < 3 or not np.isfinite(ecken).all():
        raise ValueError("Ein Grundriss braucht mindestens 3 Ecken (x, y)")
    lokal = ecken - ecken[0]
    folge = np.roll(lokal, -1, axis=0)
    if np.min(np.linalg.norm(folge - lokal, axis=1)) < FANG_M:
        raise ValueError("Der Grundriss enthält dieselbe Ecke zweimal hintereinander")
    inhalt = float(lokal[:, 0] @ folge[:, 1] - lokal[:, 1] @ folge[:, 0]) / 2
    if inhalt < 0:
        if not drehen:
            raise ValueError("Der Grundriss muss gegen den Uhrzeigersinn laufen")
        ecken, inhalt = ecken[::-1].copy(), -inhalt
    d = (ecken - ecken[0])[_dreiecke(ecken)]
    a, b = d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]
    summe = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
    if inhalt < 1e-6 or abs(summe - inhalt) > 1e-6 * summe:
        raise ValueError("Der Grundriss überschneidet sich selbst oder hat keine Fläche")
    return ecken


def _prisma(ecken, unten, oben, seiten: list[int], boden: int, decke: int):
    """Koerper ueber einem Grundriss mit Hoehen je Ecke, die je eine Ebene bilden."""
    m = _manifold()
    n = len(ecken)
    punkte = np.vstack([np.column_stack([ecken, unten]), np.column_stack([ecken, oben])])
    # Laeuft der Koerper vorn auf null aus, gibt es dort nur eine Ecke
    hoch = np.where(oben - unten < FANG_M, np.arange(n), np.arange(n) + n)
    netz, kennzahl = [], []
    for d in _dreiecke(ecken):
        netz += [d[::-1], hoch[d]]
        kennzahl += [boden, decke]
    for i in range(n):
        j = (i + 1) % n
        netz += [[i, j, hoch[j]], [i, hoch[j], hoch[i]]]
        kennzahl += [seiten[i]] * 2
    netz = np.array(netz)
    gut = (netz != np.roll(netz, 1, axis=1)).all(axis=1)
    genutzt, netz = np.unique(netz[gut], return_inverse=True)
    netz = netz.reshape(-1, 3)
    return m.Manifold(
        m.Mesh64(
            punkte[genutzt],
            netz.astype(np.uint64),
            run_index=np.array([0, netz.size], np.uint64),
            run_original_id=np.array([m.Manifold.reserve_ids(1)], np.uint32),
            face_id=np.array(kennzahl)[gut].astype(np.uint64),
        )
    )


def _ueber_dach(ecken, unten_m: float, dach: Dach, kennzahl: int) -> list:
    """Koerper ueber den Dachflaechen, zum Abziehen."""
    r = _richtung(dach.richtung_grad)
    quer = np.array([-r[1], r[0]])
    laengs, seitlich = ecken @ r, ecken @ quer
    rand = 1.0 + np.ptp(laengs)
    links, rechts = seitlich.min() - 1, seitlich.max() + 1
    von, bis = laengs.min(), laengs.max()
    first = (von + bis) / 2 if dach.sattel else bis
    steigung = (dach.first_m - dach.traufe_m) / (first - von)
    oben = unten_m + dach.first_m + steigung * rand + 10
    if dach.sattel:
        bereiche = [(von - rand, first, steigung), (first, bis + rand, -steigung)]
    else:
        bereiche = [(von - rand, bis + rand, steigung)]
    ergebnis = []
    for a, b, s in bereiche:
        eck = np.array([(a, links), (b, links), (b, rechts), (a, rechts)])
        unten = unten_m + dach.first_m + s * (eck[:, 0] - first)
        xy = eck @ np.stack([r, quer])
        ergebnis.append(_prisma(xy, unten, np.full(4, oben), [kennzahl] * 4, kennzahl, kennzahl))
    return ergebnis


def _lege_feld(stuecke, kennzahl, ziele: set[int], zellen, neu: int, rand_m: float = 0.0):
    """Schneidet die Zellen (je Zeile: Normale nach innen, Abstand) aus den Zielflaechen aus.

    rand_m: Ecken, die naeher an einer Ebene liegen, gelten als auf ihr.
    """
    fertig, nummern, getroffen = [], [], False
    for stueck, k in zip(stuecke, kennzahl, strict=True):
        offen = [stueck] if k in ziele else []
        if not offen:
            fertig.append(stueck)
            nummern.append(k)
        for zelle in zellen:
            rest = []
            for s in offen:
                innen = s
                draussen = []
                for ebene in zelle:
                    abstand = innen @ ebene[:3] + ebene[3]
                    abstand = np.where(np.abs(abstand) < rand_m, 0.0, abstand)
                    aussen, innen = _schneide(innen, -abstand), _schneide(innen, abstand)
                    if aussen is not None:
                        draussen.append(aussen)
                    if innen is None:
                        break
                if innen is None:
                    rest.append(s)  # nicht getroffen, also auch nicht zerschneiden
                else:
                    fertig.append(innen)
                    nummern.append(neu)
                    getroffen = True
                    rest += draussen
            offen = rest
        fertig += offen
        nummern += [k] * len(offen)
    return fertig, nummern, getroffen
