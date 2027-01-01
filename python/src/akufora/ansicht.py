# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht: Raummodell mit Karten und Lautsprechern als Bild (Pflichtenheft, "3D-Raummodell").

Jeder Bildpunkt ist ein Sehstrahl; gezeichnet wird, was er zuerst trifft. Raumflaechen zeigen nur
ihre Innenseite: Von aussen betrachtet fallen Decke und vordere Waende von selbst weg.
Braucht matplotlib, Extra "karte".
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType

import numpy as np
from scipy.ndimage import maximum_filter
from scipy.spatial import cKDTree

from akufora.abstrahlung import ballonkoerper
from akufora.ausschnitt import Leser, Stelle, lesbar, speichere
from akufora.beschriftung import beschrifte
from akufora.diagramm import FARBEN
from akufora.direktschall import Quelle
from akufora.geometrie import FANG_M, Material, Polygon, Raum, gleiche_punkte
from akufora.karte import _LINIE, _NEBENTEXT, _TEXT, BAND_PT, Einfaerbung, _gewichte, werttext
from akufora.marken import (
    RADIUS_PT,
    Marke,
    legendenspalten,
    nummern,
    zeichne_legende,
    zeichne_marken,
)
from akufora.publikum import Publikumsflaeche
from akufora.raytracing import _naechste_flaeche
from akufora.schnitt import Schnittraster
from akufora.symbol import Symbol, gemeinsame_namen, vorderkante_m
from akufora.wege import Weg, beschrifte_wege

#: Richtung vom Raum zur Kamera: Winkel im Grundriss ab der x-Achse und Hoehenwinkel, in Grad
ANSICHTEN = {"schraeg": (-50, 35), "oben": (-90, 90), "vorne": (0, 0), "seite": (-90, 0)}
BILDPUNKTE = 1600  # laengere Seite
STRAHLEN_JE_BLOCK = 200_000
NAH_M = 0.05  # was naeher an der Kamera liegt, ist nicht im Bild
BOXFARBEN = {"gehaeuse": "#4a4a4a", "front": "#f5f5f5", "gitter": "#7b828a", "akzent": "#f2a600"}
BOX_M = np.array([0.4, 0.5, 0.7])  # Tiefe, Breite, Hoehe des Lautsprechersymbols
BALLONFARBE = "#f2a600"
KNICK_COS = np.cos(np.radians(5))  # flachere Knicke zwischen Flaechen bekommen keine Linie


class _Kamera:
    """Parallelprojektion von aussen (auge_m None) oder Zentralprojektion von einem Ort."""

    def __init__(self, blick, rechts, auge_m=None):
        self.blick = blick / np.linalg.norm(blick)
        self.rechts = rechts / np.linalg.norm(rechts)
        self.hoch = np.cross(self.rechts, self.blick)
        self.auge_m = auge_m

    def bild(self, punkte_m) -> tuple[np.ndarray, np.ndarray]:
        """Bildkoordinaten (..., 2) und Tiefe (...); hinter der Kamera nan."""
        p = np.asarray(punkte_m, dtype=float)
        if self.auge_m is not None:
            p = p - self.auge_m
        lage, tiefe = p @ np.stack([self.rechts, self.hoch]).T, p @ self.blick
        if self.auge_m is not None:
            vorne = tiefe > NAH_M
            lage = np.where(vorne[..., None], lage, np.nan) / np.where(vorne, tiefe, 1)[..., None]
        return lage, tiefe

    def strahl(self, lage) -> tuple[np.ndarray, np.ndarray]:
        """Anfang und Richtung (N, 3); Anfang + Tiefe * Richtung ist der Raumpunkt."""
        quer = lage @ np.stack([self.rechts, self.hoch])
        if self.auge_m is None:
            return quer, np.broadcast_to(self.blick, quer.shape)
        return np.broadcast_to(self.auge_m, quer.shape), self.blick + quer

    def vor_der_kamera(self, ecken_m) -> np.ndarray:
        """Ecken des Teils eines Polygons, der vor der Kamera liegt."""
        a = np.asarray(ecken_m, dtype=float)
        if self.auge_m is None:
            return a
        b = np.roll(a, -1, axis=0)
        t_a, t_b = ((x - self.auge_m) @ self.blick - 1.01 * NAH_M for x in (a, b))
        kreuzt = (t_a > 0) != (t_b > 0)
        anteil = (t_a[kreuzt] / (t_a[kreuzt] - t_b[kreuzt]))[:, None]
        # Etwas weiter weg als NAH_M, damit `bild` auch die Schnittpunkte abbildet
        return np.concatenate([a[t_a > 0], a[kreuzt] + anteil * (b - a)[kreuzt]])

    def sieht(self, normale, punkt_m) -> bool:
        """Ob die Vorderseite einer Ebene zur Kamera zeigt."""
        richtung = self.blick if self.auge_m is None else punkt_m - self.auge_m
        return bool(richtung @ normale < -1e-9)


class _Bildspeicher:
    """Farbe und Tiefe je Bildpunkt; Zeile 0 ist unten."""

    def __init__(self, kamera: _Kamera, unten, oben):
        self.kamera, self.unten, self.oben = kamera, np.asarray(unten), np.asarray(oben)
        spanne = self.oben - self.unten
        self.schritt = spanne.max() / BILDPUNKTE
        breite, hoehe = np.maximum(np.round(spanne / self.schritt).astype(int), 1)
        self.farbe = np.ones((hoehe, breite, 3))
        self.tiefe = np.full((hoehe, breite), np.inf)
        self.wert = np.full((hoehe, breite), np.nan)  # der Karte, in der Groesse des Bildes

    def fuelle(self, normale, versatz: float, ecken_m, faerbe, zugabe_m: float = 0.0):
        """Zeichnet einen Teil der Ebene normale * x = versatz.

        ecken_m: Umriss (E, 3), begrenzt den Bildausschnitt.
        faerbe(punkte) liefert Auswahl und Farbe, bei Karten auch die Werte.
        zugabe_m: zieht den Teil beim Vergleich der Tiefen etwas nach vorne.
        """
        hoehe, breite = self.tiefe.shape
        umriss = self.kamera.vor_der_kamera(ecken_m)
        if not len(umriss):
            return
        pixel = (self.kamera.bild(umriss)[0] - self.unten) / self.schritt
        ende = np.array([breite, hoehe])
        von = np.clip(np.floor(pixel.min(axis=0)) - 1, 0, ende).astype(int)
        bis = np.clip(np.ceil(pixel.max(axis=0)) + 1, 0, ende).astype(int)
        spalte, zeile = (a.ravel() for a in np.meshgrid(*map(np.arange, von, bis)))
        for i in range(0, len(spalte), STRAHLEN_JE_BLOCK):
            s, z = spalte[i : i + STRAHLEN_JE_BLOCK], zeile[i : i + STRAHLEN_JE_BLOCK]
            anfang, richtung = self.kamera.strahl(
                self.unten + (np.column_stack([s, z]) + 0.5) * self.schritt
            )
            with np.errstate(divide="ignore", invalid="ignore"):
                tiefe = (versatz - anfang @ normale) / (richtung @ normale)
                offen = np.isfinite(tiefe) & (tiefe - zugabe_m < self.tiefe[z, s])
            if self.kamera.auge_m is not None:
                offen &= tiefe > NAH_M
            s, z, tiefe = s[offen], z[offen], tiefe[offen]
            punkte = anfang[offen] + tiefe[:, None] * richtung[offen]
            wahl, farbe, *wert = faerbe(punkte)
            self.tiefe[z[wahl], s[wahl]] = tiefe[wahl]
            self.farbe[z[wahl], s[wahl]] = farbe[wahl] if np.ndim(farbe) > 1 else farbe
            self.wert[z[wahl], s[wahl]] = wert[0][wahl] if wert else np.nan

    def sichtbar(self, punkte_m, zugabe_m: float) -> tuple[np.ndarray, np.ndarray]:
        """Bildkoordinaten und ob nichts davor liegt; an Umrissen grosszuegig."""
        lage, tiefe = self.kamera.bild(punkte_m)
        pixel = np.floor((np.nan_to_num(lage, nan=-1e9) - self.unten) / self.schritt)
        hoehe, breite = self.tiefe.shape
        x, y = np.clip(pixel, -1, [breite, hoehe]).astype(int).T
        im_bild = (x >= 0) & (x < breite) & (y >= 0) & (y < hoehe)
        weiteste = maximum_filter(self.tiefe, 3)
        frei = np.zeros(len(tiefe), dtype=bool)
        frei[im_bild] = tiefe[im_bild] < weiteste[y[im_bild], x[im_bild]] + zugabe_m
        return lage, frei


def zeichne_ansicht(
    raum: Raum,
    pfad: str | Path,
    titel: str,
    flaechen: Sequence[tuple[Publikumsflaeche | Schnittraster, object]] = (),
    quellen: Mapping[str, Quelle] | None = None,
    plaetze_m: Mapping[str, Sequence[float]] | None = None,
    ansicht: str | tuple[float, float] = "schraeg",
    auge_m: Sequence[float] | None = None,
    blickziel_m: Sequence[float] | None = None,
    oeffnung_grad: float = 80.0,
    ohne: Sequence[str] = (),
    ziellinien: bool = False,
    unterzeile: str = "",
    wege: Sequence[Weg] = (),
    ballon_hz: float | None = None,
    symbole: Mapping[str, Symbol] | None = None,
    platznummern: Mapping[str, int] | None = None,
    **farben,
):
    """Raum mit eingefaerbten Flaechen und Lautsprechern, als PNG, SVG oder PDF.

    flaechen: Paare aus Publikumsflaeche oder Schnittebene und Werten je Platz (P,); alle teilen
        eine Farbskala. Mit None statt Werten erscheint nur der Umriss. Die Farben liegen auf dem
        Boden, gelten aber in Ohrhoehe. Plaetze ohne Wert (nan) sind grau.
    plaetze_m: Hoerplaetze zum Einzeichnen.
    ansicht: "schraeg", "oben", "vorne" (Blick gegen die x-Richtung), "seite" (Blick in
        y-Richtung) oder Winkel in Grad: Richtung vom Raum zur Kamera im Grundriss, ab der x-Achse
        gegen den Uhrzeigersinn, und Hoehe ueber der Waagrechten.
    auge_m, blickziel_m: stattdessen Blick von einem Ort zu einem anderen, mit dem waagrechten
        Oeffnungswinkel oeffnung_grad.
    ohne: Namen von Raumflaechen oder Materialien, die nicht erscheinen sollen.
    ziellinien: verlaengert die Achse jedes Lautsprechers bis zur ersten Raumflaeche.
    wege: Schallwege mit Nummer, siehe `Projekt.reflexionswege`; auch verdeckte Teile sind zu sehen.
    ballon_hz: zeigt statt der Lautsprechersymbole die Abstrahlung in dieser Terz, siehe
        `abstrahlung.ballonkoerper`.
    symbole: Nummer, Beschriftung und Gehaeusehoehe der Quellen, nach ihren Namen.
    platznummern: 1 ist A usw., ohne Angabe der Reihe nach. Nummern und Buchstaben erklaert die
        Legende unter dem Bild. Mit wegen stehen stattdessen die Namen da.
    farben: einheit, stufe, grenzen, farbskala, stufenlos, toleranzband, automatisch und
        stufenzahl wie bei `zeichne_karte`.
    """
    try:
        from matplotlib.collections import LineCollection
        from matplotlib.figure import Figure
    except ImportError as fehler:
        raise ImportError(
            'Die 3D-Ansicht braucht matplotlib: pip install "akufora[karte]"'
        ) from fehler

    quellen, plaetze_m = quellen or {}, plaetze_m or {}
    bekannt = {n for f in raum.flaechen for n in (f.name, f.material.name)}
    if fehlt := [n for n in ohne if n not in bekannt]:
        raise ValueError(f"Weder Fläche noch Material im Raum: {', '.join(fehlt)}")
    sichtbare = [f for f in raum.flaechen if not {f.name, f.material.name} & set(ohne)]
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    groesse_m = np.ptp(ecken, axis=0).max()

    skala, zellfarben = _faerbe(flaechen, farben)
    kamera = _kamera(ansicht, auge_m, blickziel_m)
    if auge_m is None:
        orte = [ecken, *(np.array([q.position_m], dtype=float) for q in quellen.values())]
        lage = kamera.bild(np.concatenate(orte))[0]
        unten, oben = lage.min(axis=0), lage.max(axis=0)
        rand = 0.04 * (oben - unten).max()
        unten, oben = unten - rand, oben + rand
    else:
        if not 10 <= oeffnung_grad <= 140:
            raise ValueError("oeffnung_grad muss zwischen 10 und 140 liegen")
        halb = np.tan(np.radians(oeffnung_grad / 2))
        oben = np.array([halb, halb / 1.5])
        unten = -oben

    speicher = _Bildspeicher(kamera, unten, oben)
    innen = [kamera.sieht(f.normale, f.ecken_m[0]) for f in sichtbare]
    for f, zeigt in zip(sichtbare, innen, strict=True):
        if zeigt:
            speicher.fuelle(
                f.normale, f.normale @ f.ecken_m[0], f.ecken_m,
                lambda p, f=f: (f.enthaelt(p), _helligkeit(f.normale)),
            )  # fmt: skip
    for (flaeche, werte), farbe in zip(flaechen, zellfarben, strict=True):
        if farbe is not None:
            _fuelle_karte(speicher, flaeche, farbe, np.asarray(werte), 2e-3 * groesse_m)

    breite, hoehe = (oben - unten) * min(8 / (oben - unten)[0], 7 / (oben - unten)[1])
    bild = Figure(figsize=(max(breite, 4) + 1.9, hoehe + 1.2), dpi=150, facecolor="white")
    achse = bild.add_subplot()
    achse.set_position(
        [0.3 / bild.get_figwidth(), 0.5 / bild.get_figheight(),
         breite / bild.get_figwidth(), hoehe / bild.get_figheight()]
    )  # fmt: skip
    achse.imshow(
        speicher.farbe, origin="lower", extent=(unten[0], oben[0], unten[1], oben[1]), zorder=1
    )
    zugabe = 0.01 * groesse_m
    kanten, vorne = _kanten(sichtbare, innen)
    if auge_m is None:  # Vordere Kanten der Huelle nur andeuten
        huelle = _striche(speicher, kanten[~vorne], None)
        achse.add_collection(LineCollection(huelle, colors="#d0d0d0", linewidths=0.6))
    achse.add_collection(
        LineCollection(
            _striche(speicher, kanten[vorne], zugabe), colors=_NEBENTEXT, linewidths=0.9, zorder=2
        )
    )
    for flaeche, _ in flaechen:
        if isinstance(flaeche, Schnittraster):
            umriss = flaeche.kanten_m
        else:
            umriss = np.stack([flaeche.ecken_m, np.roll(flaeche.ecken_m, -1, axis=0)], axis=1)
        achse.add_collection(
            LineCollection(
                _striche(speicher, umriss, zugabe), colors=_TEXT, linewidths=1.1, zorder=3
            )
        )
    if ziellinien:
        _zeichne_ziellinien(achse, kamera, quellen, raum)
    namen = _zeichne_quellen(achse, kamera, quellen, groesse_m, ballon_hz, symbole or {})
    _zeichne_wege(achse, kamera, wege, 8 if skala is None else 80)
    plaetze = []
    for name, ort in plaetze_m.items():
        lage = kamera.bild(np.asarray(ort, dtype=float))[0]
        if np.isfinite(lage).all():
            achse.plot(*lage, "o", color="white", markeredgecolor=_TEXT, markersize=6, zorder=5)
            plaetze.append((name, tuple(lage)))
    if auge_m is None:
        _zeichne_achsenkreuz(achse, kamera)

    achse.set_xlim(unten[0], oben[0])
    achse.set_ylim(unten[1], oben[1])
    achse.set_axis_off()
    if wege:  # sie sind selbst nummeriert
        texte = [(", ".join(gleiche), ort) for gleiche, ort in namen]
        beschrifte(achse, [*texte, *plaetze], abstand_pt=5)
    else:
        nr = nummern(list(quellen), symbole or {})
        platznr = platznummern or {name: i for i, name in enumerate(plaetze_m, 1)}
        marken = [Marke(tuple((nr[n], n) for n in gleiche), ort) for gleiche, ort in namen]
        marken += [Marke(((platznr[name], name),), ort, platz=True) for name, ort in plaetze]
        gezeichnet = zeichne_marken(achse, marken, versatz_pt=RADIUS_PT + 1)
        spalten = legendenspalten(gezeichnet, 72 * max(breite, 4))
        zeichne_legende(achse, spalten, 14 + (BAND_PT if skala and skala.einfarbig else 0))
    links = dict(xycoords="axes fraction", textcoords="offset points", ha="left")
    achse.annotate(
        titel, (0, 1), (0, 24 if unterzeile else 8),
        color=_TEXT, fontsize=12, fontweight="bold", **links,
    )  # fmt: skip
    achse.annotate(unterzeile, (0, 1), (0, 8), color=_NEBENTEXT, fontsize=9, **links)
    if skala is not None:
        lesbar(achse, _lies_werte(speicher, skala.einheit))
        skala.zeichne_legende(achse, 0.18 / breite, -0.15 / hoehe)
    speichere(bild, pfad)


def _faerbe(flaechen, farben: dict) -> tuple[Einfaerbung | None, list[np.ndarray | None]]:
    """Gemeinsame Skala und je Flaeche die Farben ihrer Zellen."""
    werte = []
    for flaeche, w in flaechen:
        w = None if w is None else np.asarray(w, dtype=float)
        if w is not None and w.shape != (len(flaeche.punkte_m),):
            raise ValueError(
                f"Ansicht braucht genau einen Wert je Platz ({len(flaeche.punkte_m)}), "
                f"nicht die Form {w.shape}"
            )
        werte.append(w)
    mit_wert = [w for w in werte if w is not None]
    if not mit_wert:
        return None, werte
    alle = np.concatenate(mit_wert)
    if not np.isfinite(alle).any():
        raise ValueError("Kein Platz hat einen Wert")
    im_schnitt = any(isinstance(f, Schnittraster) for f, w in flaechen if w is not None)
    gemalt = [(f, w) for f, w in flaechen if w is not None]
    gewichte = None if im_schnitt else _gewichte(gemalt)
    vorgaben = {"oben_prozent": 98 if im_schnitt else 100, "gewichte": gewichte}
    skala = Einfaerbung(alle, **{**vorgaben, **farben})
    teile = iter(np.split(skala.farben(), np.cumsum([len(w) for w in mit_wert])[:-1]))
    return skala, [None if w is None else next(teile) for w in werte]


def _kamera(ansicht, auge_m, blickziel_m) -> _Kamera:
    if (auge_m is None) != (blickziel_m is None):
        raise ValueError("auge_m und blickziel_m gehören zusammen")
    if auge_m is not None:
        auge = np.asarray(auge_m, dtype=float)
        blick = np.asarray(blickziel_m, dtype=float) - auge
        if np.linalg.norm(blick) < 1e-6:
            raise ValueError("auge_m und blickziel_m müssen verschieden sein")
        rechts = np.cross(blick, [0.0, 0.0, 1.0])
        if np.linalg.norm(rechts) < 1e-6 * np.linalg.norm(blick):
            rechts = np.array([1.0, 0.0, 0.0])
        return _Kamera(blick, rechts, auge)
    if isinstance(ansicht, str):
        if ansicht not in ANSICHTEN:
            raise ValueError(f"Ansicht '{ansicht}' gibt es nicht: {', '.join(ANSICHTEN)}")
        ansicht = ANSICHTEN[ansicht]
    azimut, hoehe = np.radians(ansicht)
    if abs(hoehe) > np.pi / 2 + 1e-9:
        raise ValueError("Höhenwinkel muss zwischen -90 und 90 Grad liegen")
    zur_kamera = [np.cos(hoehe) * np.cos(azimut), np.cos(hoehe) * np.sin(azimut), np.sin(hoehe)]
    return _Kamera(-np.array(zur_kamera), np.array([-np.sin(azimut), np.cos(azimut), 0.0]))


def _helligkeit(normale) -> np.ndarray:
    """Graustufe einer Raumflaeche: Boden am hellsten, Waende je nach Richtung etwas dunkler."""
    licht = np.array([0.35, 0.2, 0.9]) / np.linalg.norm([0.35, 0.2, 0.9])
    return np.full(3, 0.89 + 0.07 * float(normale @ licht))


def _lies_werte(speicher: _Bildspeicher, einheit: str) -> Leser:
    """Wert der Karte an einem Bildpunkt; Plaetze ohne Wert und alles andere bleiben stumm."""
    werte, unten, schritt = speicher.wert.astype(np.float32), speicher.unten, speicher.schritt
    stellen = 1 if einheit.startswith(("dB", "ms")) else 2

    def lies(x, y, _je_x, _je_y):
        spalte, zeile = np.floor((np.array([x, y]) - unten) / schritt).astype(int)
        if not (0 <= zeile < werte.shape[0] and 0 <= spalte < werte.shape[1]):
            return None
        wert = werte[zeile, spalte]
        return None if np.isnan(wert) else Stelle(werttext(wert, einheit, stellen))

    return lies


def _fuelle_karte(speicher: _Bildspeicher, flaeche, farben, werte, zugabe_m: float):
    zellen = flaeche.zellen_m
    mitten = zellen.mean(axis=1)
    seiten = np.stack([zellen[0, 1] - zellen[0, 0], zellen[0, 3] - zellen[0, 0]])
    normale = np.cross(*seiten)
    normale /= np.linalg.norm(normale)
    baum = cKDTree(mitten)
    umriss = None
    if isinstance(flaeche, Publikumsflaeche):
        umriss = Polygon(flaeche.ecken_m, Material("Publikum", 0.0))

    def faerbe(punkte):
        if not len(punkte):
            return np.zeros(0, dtype=bool), farben[:0], werte[:0]
        # Bei laenglichen Zellen ist die naechste Mitte nicht immer die eigene
        nummern = baum.query(punkte, min(5, len(mitten)))[1].reshape(len(punkte), -1)
        rel = (punkte[:, None] - mitten[nummern]) @ seiten.T / np.sum(seiten**2, axis=1)
        passt = np.all(np.abs(rel) <= 0.5 + 1e-6, axis=2)
        wahl = passt.any(axis=1)
        if umriss is not None:
            wahl[wahl] = umriss.enthaelt(punkte[wahl])
        zelle = nummern[np.arange(len(punkte)), np.argmax(passt, axis=1)]
        return wahl, farben[zelle], werte[zelle]

    # Rechteck um alle Zellen in ihrer Ebene
    u = np.stack([seiten[0] / np.linalg.norm(seiten[0]), seiten[1] / np.linalg.norm(seiten[1])])
    lage = (zellen.reshape(-1, 3) - mitten[0]) @ u.T
    (x0, y0), (x1, y1) = lage.min(axis=0), lage.max(axis=0)
    rechteck = mitten[0] + np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) @ u
    speicher.fuelle(normale, normale @ mitten[0], rechteck, faerbe, zugabe_m)


def _kanten(flaechen: Sequence[Polygon], innen: Sequence[bool]) -> tuple[np.ndarray, np.ndarray]:
    """Raumkanten (K, 2, 3) und ob eine angrenzende Flaeche ihre Innenseite zeigt.

    Kanten zwischen Teilen derselben Ebene entfallen, importierte Modelle haben davon viele.
    """
    if not flaechen:
        return np.empty((0, 2, 3)), np.empty(0, dtype=bool)
    nummern = gleiche_punkte(np.concatenate([f.ecken_m for f in flaechen]), FANG_M)
    kanten: dict[tuple, list] = {}  # je Eckenpaar: Strecke und angrenzende Flaechen
    start = 0
    for nr, f in enumerate(flaechen):
        folge = nummern[start : start + len(f.ecken_m)].tolist()
        start += len(f.ecken_m)
        for i, (a, b) in enumerate(zip(folge, folge[1:] + folge[:1], strict=True)):
            strecke = f.ecken_m[[i, (i + 1) % len(folge)]]
            kanten.setdefault((min(a, b), max(a, b)), [strecke, []])[1].append(nr)
    strecken, vorne = [], []
    for strecke, nachbarn in kanten.values():
        normalen = [flaechen[nr].normale for nr in nachbarn]
        if len(nachbarn) == 2 and normalen[0] @ normalen[1] > KNICK_COS:
            continue
        strecken.append(strecke)
        vorne.append(any(innen[nr] for nr in nachbarn))
    return np.array(strecken).reshape(-1, 2, 3), np.array(vorne, dtype=bool)


def _striche(speicher: _Bildspeicher, strecken: np.ndarray, zugabe_m: float | None) -> list:
    """Sichtbare Teile der Strecken in Bildkoordinaten; zugabe_m None: auch Verdecktes."""
    if not len(strecken):
        return []
    # Dicht vor dem Auge braucht es kurze Schritte, sonst enden Kanten vor dem Bildrand
    teilung = np.linspace(0, 1, 201 if speicher.kamera.auge_m is None else 1001)[:, None]
    punkte = strecken[:, 0, None] + teilung * (strecken[:, 1, None] - strecken[:, 0, None])
    lage, frei = speicher.sichtbar(punkte.reshape(-1, 3), zugabe_m or 0.0)
    if zugabe_m is None:
        frei = np.isfinite(lage).all(axis=1)
    lage, frei = lage.reshape(len(strecken), -1, 2), frei.reshape(len(strecken), -1)
    striche = []
    for zeile, sicht in zip(lage, frei, strict=True):
        wechsel = np.flatnonzero(np.diff(np.concatenate([[0], sicht, [0]])))
        for von, bis in wechsel.reshape(-1, 2):
            if bis - von > 1:
                striche.append(zeile[[von, bis - 1]])  # Geraden bleiben im Bild Geraden
    return striche


def boxmasse_m(groesse_m: float) -> np.ndarray:
    """Tiefe, Breite, Hoehe des Symbols fuer Lautsprecher ohne bekannte Gehaeusemasse.

    groesse_m: laengste Seite des Raums. In grossen Raeumen groesser als echt, sonst waere die
    Ausrichtung nicht zu erkennen.
    """
    return BOX_M * max(1.0, 0.035 * groesse_m / BOX_M[2])


def zielpunkt_m(quelle: Quelle, raum: Raum) -> np.ndarray | None:
    """Wo die Achse eines Lautsprechers die erste Raumflaeche trifft; None im Freien."""
    ort = np.asarray(quelle.position_m, dtype=float)
    richtung = quelle.drehmatrix()[:, 0]
    weite = _naechste_flaeche(ort[None], richtung[None], raum)[1][0]
    return ort + weite * richtung if np.isfinite(weite) else None


def ballon_m(groesse_m: float) -> float:
    """Laenge der Ballons auf Achse in einem Raum mit dieser laengsten Seite."""
    return 0.1 * groesse_m


def schattierung(normalen: np.ndarray, kamera: _Kamera) -> np.ndarray:
    """Helligkeitsfaktor je Flaeche, Licht von links oben hinter der Kamera."""
    licht = -kamera.blick - 0.5 * kamera.rechts + 0.6 * kamera.hoch
    return 0.72 + 0.28 * np.clip(normalen @ licht / np.linalg.norm(licht), 0, 1)


def _zeichne_quellen(
    achse,
    kamera: _Kamera,
    quellen: Mapping[str, Quelle],
    groesse_m: float,
    ballon_hz: float | None = None,
    symbole: Mapping[str, Symbol] = MappingProxyType({}),
) -> list[tuple[list[str], tuple]]:
    """Lautsprecher als Box, Symbol oder Ballon, mit Pfeil, nie verdeckt.

    Rueckgabe: die Namen und wo sie im Bild stehen sollen.

    Auch Lautsprecher mit 3D-Modell stehen hier als Box mit den Massen des Modells.
    """
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import to_rgb

    ueblich = boxmasse_m(groesse_m)
    orte = []
    nach_tiefe = sorted(
        quellen.items(), key=lambda q: -kamera.bild(np.asarray(q[1].position_m, dtype=float))[1]
    )
    for name, quelle in nach_tiefe:
        ort = np.asarray(quelle.position_m, dtype=float)
        drehung = quelle.drehmatrix()
        seiten = symbole.get(name, Symbol(name)).seiten(ueblich)
        ecken = ort + np.concatenate([s.ecken_m for s in seiten]) @ drehung.T
        if not np.isfinite(kamera.bild(ecken)[0]).all():
            continue
        vorderkante = vorderkante_m(seiten)
        flaechen, farben, rand = [], [], _TEXT
        if ballon_hz is not None:
            vorderkante = ballon_m(groesse_m)
            koerper = ballonkoerper(quelle, ballon_hz)
            ecken = ort + vorderkante * koerper.vierecke @ drehung.T
            lage, tiefe = kamera.bild(ecken)
            if not np.isfinite(lage).all():
                continue
            normalen = koerper.normalen @ drehung.T
            blick = kamera.blick if kamera.auge_m is None else ecken[:, 0] - kamera.auge_m
            folge = np.argsort(-tiefe.mean(axis=1))
            folge = folge[(np.sum(normalen * blick, axis=1) < 0)[folge]]
            hell = schattierung(normalen[folge], kamera)[:, None]
            flaechen, farben = lage[folge], hell * to_rgb(BALLONFARBE)
            rand, ecken = farben, ecken.reshape(-1, 3)
        for seite in seiten if ballon_hz is None else ():
            vieleck = ort + seite.ecken_m @ drehung.T
            if kamera.sieht(drehung @ seite.normale, vieleck.mean(axis=0)):
                flaechen.append(kamera.bild(vieleck)[0])
                farben.append(BOXFARBEN[seite.rolle])
        achse.add_collection(
            PolyCollection(
                flaechen,
                facecolors=farben,
                edgecolors=rand,
                zorder=4,
                linewidths=0.8 if ballon_hz is None else 0.3,
            )  # fmt: skip
        )
        spitze = ort + drehung[:, 0] * (vorderkante + 0.07 * groesse_m)
        von, nach = kamera.bild(np.stack([ort + drehung[:, 0] * vorderkante, spitze]))[0]
        if np.isfinite([von, nach]).all():
            achse.annotate(
                "", nach, von, arrowprops=dict(arrowstyle="-|>", color=_TEXT, shrinkA=0, shrinkB=0),
                zorder=4.5,
            )  # fmt: skip
        oben = kamera.bild(ecken)[0]
        lage = (oben[:, 0].mean(), oben[:, 1].max())
        orte.append((name, tuple(np.round(lage, 3) + 0.0)))
    namen: dict[tuple, list[str]] = {}
    for name, lage in gemeinsame_namen(orte, symbole):
        namen.setdefault(lage, []).append(name)
    return [(gleiche, lage) for lage, gleiche in namen.items() if np.isfinite(lage).all()]


def _zeichne_ziellinien(achse, kamera: _Kamera, quellen: Mapping[str, Quelle], raum: Raum):
    for quelle in quellen.values():
        ziel = zielpunkt_m(quelle, raum)
        if ziel is None:
            continue
        lage = kamera.bild(np.linspace(np.asarray(quelle.position_m, dtype=float), ziel, 201))[0]
        achse.plot(*lage.T, "--", color=_TEXT, linewidth=1, zorder=3.5)
        achse.plot(*lage[-1], "x", color=_TEXT, markersize=7, markeredgewidth=1.8, zorder=3.5)


def _zeichne_wege(achse, kamera: _Kamera, wege: Sequence[Weg], abstand_pt: float):
    """Linien mit Nummern an den Reflexionspunkten und Liste rechts vom Bild."""
    kreis = dict(boxstyle="circle,pad=0.25", edgecolor="white", linewidth=0.8)
    schrift = dict(ha="center", va="center", color="white", fontsize=8, fontweight="bold")
    farben = {}
    for w in sorted(wege, key=lambda w: w.pegel_db):  # die lautesten zuoberst
        if not w.nummer:
            continue
        farbe = farben[w.nummer] = wegfarbe(w.ordnung)
        for strecke in zip(w.punkte_m, w.punkte_m[1:], strict=False):
            lage = kamera.bild(np.linspace(*strecke, 201))[0]
            achse.plot(*lage.T, color="white", linewidth=3.6, zorder=3.7)  # Rand auf Karten
            achse.plot(*lage.T, color=farbe, linewidth=1.6, zorder=3.7)
        marken = w.punkte_m[1:-1] if w.ordnung else w.punkte_m.mean(axis=0, keepdims=True)
        for lage in kamera.bild(marken)[0]:
            if np.isfinite(lage).all():
                achse.annotate(
                    str(w.nummer), lage, bbox={**kreis, "facecolor": farbe}, zorder=5.5,
                    annotation_clip=True, **schrift,
                )  # fmt: skip
    neben = dict(xycoords="axes fraction", textcoords="offset points")
    for i, (nr, text) in enumerate(beschrifte_wege(wege, direktschall=True).items()):
        y = -10 - 28 * i
        achse.annotate(
            str(nr), (1, 1), (abstand_pt + 6, y), bbox={**kreis, "facecolor": farben[nr]},
            **neben, **schrift,
        )  # fmt: skip
        achse.annotate(
            text, (1, 1), (abstand_pt + 18, y), va="center", color=_TEXT, fontsize=8,
            linespacing=1.3, **neben,
        )  # fmt: skip


def wegfarbe(ordnung: int) -> str:
    """Wie im Reflektogramm."""
    return _TEXT if ordnung == 0 else FARBEN[min(ordnung, 3) - 1]


def _zeichne_achsenkreuz(achse, kamera: _Kamera):
    """Richtungen x, y, z links unten neben dem Bild."""
    for name, richtung in zip("xyz", np.eye(3), strict=True):
        im_bild = np.array([richtung @ kamera.rechts, richtung @ kamera.hoch])
        if np.linalg.norm(im_bild) < 0.15:
            continue  # zeigt zur Kamera
        for text, weite, stil in (("", 20, dict(color=_LINIE)), (name, 27, None)):
            achse.annotate(
                text, (0, 0), tuple(im_bild * weite), xycoords="axes fraction",
                textcoords="offset points", ha="center", va="center", color=_NEBENTEXT, fontsize=8,
                arrowprops=stil and {**stil, "arrowstyle": "<-", "shrinkA": 0, "shrinkB": 0},
            )  # fmt: skip
