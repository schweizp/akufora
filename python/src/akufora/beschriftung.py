# SPDX-License-Identifier: GPL-3.0-or-later
"""Namen neben Punkten im Bild so legen, dass sie sich nicht ueberdecken.

Braucht matplotlib, Extra "karte".
"""

from collections.abc import Sequence

import numpy as np

_TEXT, _LINIE = "#191919", "#666666"
SCHRIFT_PT = 9
MARKE_PT = 5  # halbe Breite der Punkte
REIHEN = 10  # so viele Zeilen weit darf ein Name ausweichen
DURCHGAENGE = 5
VERSUCHE_BIS = 25  # mit mehr Namen genuegt eine Reihenfolge, sonst dauerte es zu lange
# Was ein Platz fuer den Namen kostet. Die Entfernung zaehlt in Zeilen, alles uebrige je ganz
# verdecktem Namen, getroffener Marke usw.
_NAME, _MARKE, _PFEIL, _STRICH, _KARTE, _DRAUSSEN, _ZEILE = 60.0, 8.0, 0.6, 3.0, 2.5, 200.0, 0.35
_FREMD = 5.0  # naeher an einem anderen Punkt als am eigenen
_KREUZ = 6.0  # zwei Linien kreuzen sich


def beschrifte(
    achse,
    namen: Sequence[tuple[str, tuple[float, float]]],
    abstand_pt: float = 8.0,
    pfeile: Sequence[tuple] = (),
    karten: Sequence[np.ndarray] = (),
):
    """Schreibt Namen an Punkte; erst aufrufen, wenn Lage und Grenzen der Achse feststehen.

    Wo ueber dem Punkt kein Platz ist, weicht der Name aus und eine duenne Linie fuehrt zurueck.
    namen: Text und Ort in Koordinaten der Achse; weit ausserhalb bleiben sie weg.
    pfeile: Anfang und Ende von Pfeilen, karten: Umrisse (N, 2) farbiger Flaechen. Beides bleibt
        moeglichst frei.
    """
    achse.apply_aspect()  # sonst verschoebe es die Achse erst beim Zeichnen
    pt = achse.figure.dpi / 72
    rahmen = achse.get_window_extent()
    in_px = achse.transData.transform
    rand = 0.1 * min(rahmen.width, rahmen.height)  # Boxen duerfen oben hinausragen
    da = []
    for text, ort in namen:
        x, y = in_px(ort)
        hier = rahmen.x0 - rand <= x <= rahmen.x1 + rand
        if hier and rahmen.y0 - rand <= y <= rahmen.y1 + rand:
            da.append((text, ort, np.array([x, y])))
    if not da:
        return
    schilder = [
        achse.annotate(
            text, ort, (0, 0), textcoords="offset points", ha="center", va="center", color=_TEXT,
            zorder=6, fontsize=SCHRIFT_PT, annotation_clip=False,
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=1),
        )
        for text, ort, _ in da
    ]  # fmt: skip
    masse = [s.get_window_extent() for s in schilder]
    halb = np.array([(m.width, m.height) for m in masse]) / 2 + 1.5 * pt
    punkte = np.array([p for _, _, p in da])
    strecken = [np.linspace(*in_px(np.array(p, dtype=float)), 6)[1:] for p in pfeile]
    spitzen = np.concatenate(strecken) if strecken else np.empty((0, 2))
    umrisse = [in_px(np.asarray(u, dtype=float)) for u in karten]
    lage = _Lage(punkte, halb, spitzen, umrisse, rahmen.get_points(), pt, abstand_pt * pt)
    for (_, ort, _), schild, h, weg in zip(da, schilder, halb, lage.wege(), strict=True):
        schild.set_position(tuple(weg / pt))
        von = np.clip(0, weg - h, weg + h)  # naechster Punkt des Schildes
        if np.linalg.norm(von) > (abstand_pt + 3) * pt:
            achse.annotate(
                "", ort, tuple(von / pt), textcoords="offset points", zorder=5.8,
                annotation_clip=False,
                arrowprops=dict(
                    arrowstyle="-", color=_LINIE, linewidth=0.7, shrinkA=0, shrinkB=MARKE_PT - 1
                ),
            )  # fmt: skip


class _Lage:
    """Sucht zu jedem Punkt den Weg zur Mitte seines Namens; alles in Bildpunkten.

    halb: halbe Breite und Hoehe der Namen (N, 2). spitzen: Punkte auf den Pfeilen. rahmen: untere
    und obere Ecke der Achse.
    """

    def __init__(self, punkte, halb, spitzen, umrisse, rahmen, pt: float, abstand: float):
        self.punkte, self.halb, self.spitzen, self.umrisse = punkte, halb, spitzen, umrisse
        self.rahmen, self.pt, self.abstand = rahmen, pt, abstand

    def wege(self) -> np.ndarray:
        """Weg je Name, Form (N, 2): der Reihe nach der beste, dann mehrmals nachgebessert."""
        kandidaten = [self._kandidaten(h) for h in self.halb]
        fest = [self._fest(i, w) for i, w in enumerate(kandidaten)]
        x, y = self.punkte.T
        folgen = [np.lexsort((x, -y))]
        if len(x) <= VERSUCHE_BIS:
            folgen += [folgen[0][::-1], np.lexsort((y, x)), np.argsort(-self.halb[:, 0])]
        versuche = [self._versuche(folge, kandidaten, fest) for folge in folgen]
        return min(versuche, key=lambda v: v[0])[1]

    def _versuche(self, folge, kandidaten, fest) -> tuple[float, np.ndarray]:
        """Kosten und Wege, wenn die Namen in dieser Reihenfolge ihren Platz suchen."""
        wege, gelegt = np.zeros_like(self.punkte), np.zeros(len(folge), dtype=bool)
        for _ in range(DURCHGAENGE):
            vorher = wege.copy()
            for i in folge:
                gelegt[i] = False
                kosten = fest[i] + self._paare(i, kandidaten[i], wege, np.flatnonzero(gelegt))
                wege[i], gelegt[i] = kandidaten[i][np.argmin(kosten)], True
            self._tausche(wege)
            if np.allclose(wege, vorher):
                break
        alle = np.arange(len(folge))
        summe = sum(self._kosten(i, wege, alle[alle != i]) for i in alle)
        return summe, wege

    def _kosten(self, i: int, wege, andere) -> float:
        weg = wege[i][None]
        return float((self._fest(i, weg) + self._paare(i, weg, wege, andere))[0])

    def _tausche(self, wege):
        """Vertauscht zwei Namen, deren Linien sich kreuzen, wenn es dadurch besser wird."""
        alle = np.arange(len(wege))
        for i in alle:
            for k in alle[i + 1 :]:
                if not self._kreuzt(i, wege[i][None], wege, np.array([k]))[0]:
                    continue
                ohne_i, ohne_k = alle[alle != i], alle[alle != k]
                vorher = self._kosten(i, wege, ohne_i) + self._kosten(k, wege, ohne_k)
                alt = wege[[i, k]].copy()
                mitten = self.punkte[[k, i]] + wege[[k, i]]
                # Die dem Punkt zugewandte Seite bleibt, wo sie beim anderen war
                seite = np.sign(mitten[:, 0] - self.punkte[[i, k], 0])
                mitten[:, 0] += seite * (self.halb[[i, k], 0] - self.halb[[k, i], 0])
                wege[[i, k]] = mitten - self.punkte[[i, k]]
                if self._kosten(i, wege, ohne_i) + self._kosten(k, wege, ohne_k) >= vorher:
                    wege[[i, k]] = alt

    def _kandidaten(self, halb) -> np.ndarray:
        """Moegliche Wege, der uebliche zuerst: ueber dem Punkt."""
        b, h = halb
        neben, zeile = b + self.abstand, 2 * h
        waagrecht = [0, b / 2, -b / 2, b, -b, neben, -neben]
        waagrecht += [s * (neben + n * 2 * zeile) for n in (1, 2, 4) for s in (1, -1)]
        senkrecht = [
            s * (self.abstand + h + n * zeile / 2) for n in range(2 * REIHEN) for s in (1, -1)
        ]
        wege = [(x, y) for y in senkrecht for x in waagrecht]
        wege += [(x, y) for y in (0, h, -h) for x in waagrecht if abs(x) >= neben]
        return np.array(wege)

    def _fest(self, i: int, wege) -> np.ndarray:
        """Kosten je Weg, die nicht von den uebrigen Namen abhaengen."""
        from matplotlib.path import Path as Linienzug

        halb, mitten = self.halb[i], self.punkte[i] + wege
        kosten = _MARKE * _treffer(mitten, halb, self.punkte, (MARKE_PT - 1) * self.pt)
        kosten += _PFEIL * _treffer(mitten, halb, self.spitzen, self.pt)
        if self.umrisse:
            raster = np.stack(np.meshgrid(np.linspace(-1, 1, 5), (-0.7, 0.7)), axis=-1)
            proben = (mitten[:, None] + raster.reshape(-1, 2) * halb).reshape(-1, 2)
            drin = np.zeros(len(proben), dtype=bool)
            for umriss in self.umrisse:
                drin |= Linienzug(umriss).contains_points(proben)
            kosten += _KARTE * drin.reshape(len(mitten), -1).mean(axis=1)
        unten, oben = self.rahmen
        hinaus = np.maximum(unten - (mitten - halb), mitten + halb - oben)
        kosten += _DRAUSSEN * (np.clip(hinaus, 0, None) / (2 * halb)).sum(axis=1)
        # Entfernung bis zum Rand des Namens, nicht bis zu seiner Mitte
        eigener = np.linalg.norm(np.clip(np.abs(wege) - halb, 0, None), axis=1)
        kosten += _ZEILE * np.clip(eigener - self.abstand, 0, None) / halb[1]
        fremde = np.delete(self.punkte, i, axis=0)
        # Punkte dicht beisammen kann kein Name auseinanderhalten, dort hilft nur die Linie
        fremde = fremde[np.linalg.norm(fremde - self.punkte[i], axis=1) > 2 * MARKE_PT * self.pt]
        if len(fremde):
            luecken = np.clip(np.abs(fremde - mitten[:, None]) - halb, 0, None)
            fremder = np.linalg.norm(luecken, axis=2).min(axis=1)
            kosten += _FREMD * (fremder < np.minimum(eigener + self.pt, 1.5 * self.abstand))
            linie = self._linien(i, wege)[:, :, None]
            nah = np.linalg.norm(linie - fremde, axis=3) < MARKE_PT * self.pt
            kosten += _STRICH * nah.any(axis=1).sum(axis=1)
        # Bei Gleichstand ueber dem Punkt, danach darunter, zuletzt daneben
        return kosten + 0.3 * (wege[:, 1] <= 0) + 0.3 * np.abs(wege[:, 0]) / halb[0]

    def _paare(self, i: int, wege, alle_wege, andere) -> np.ndarray:
        """Kosten je Weg durch die schon gelegten anderen Namen und ihre Linien."""
        if not len(andere):
            return np.zeros(len(wege))
        halb, mitten = self.halb[i], self.punkte[i] + wege
        dort, groesse = self.punkte[andere] + alle_wege[andere], self.halb[andere]
        kosten = _NAME * _ueberdeckung(mitten, halb, dort, groesse)
        fremde = np.concatenate([self._linien(k, alle_wege[k][None])[0] for k in andere])
        kosten += _STRICH * _treffer(mitten, halb, fremde, 0)
        linie = self._linien(i, wege)[:, :, None]  # (K, 8, 1, 2)
        kosten += _STRICH * np.all(np.abs(linie - dort) < groesse, axis=3).sum(axis=(1, 2))
        return kosten + _KREUZ * self._kreuzt(i, wege, alle_wege, andere)

    def _enden(self, i: int, wege) -> np.ndarray:
        return np.clip(0, wege - self.halb[i], wege + self.halb[i])

    def _linien(self, i: int, wege) -> np.ndarray:
        """Je Weg acht Punkte auf der Linie zum Namen, Form (K, 8, 2)."""
        anteile = np.linspace(0.12, 0.96, 8)[None, :, None]
        return self.punkte[i] + anteile * self._enden(i, wege)[:, None]

    def _kreuzt(self, i: int, wege, alle_wege, andere) -> np.ndarray:
        """Wie viele Linien der anderen die Linie jedes Weges kreuzt."""
        a, b = self.punkte[i], self.punkte[i] + self._enden(i, wege)  # (2,), (K, 2)
        c = self.punkte[andere]
        d = c + np.array([self._enden(k, alle_wege[k][None])[0] for k in andere])

        def seite(p, q, r):
            return np.sign(
                (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1])
                - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
            )

        b = b[:, None]
        getrennt = (seite(a, b, c) * seite(a, b, d) < 0) & (seite(c, d, a) * seite(c, d, b) < 0)
        return getrennt.sum(axis=1)


def _treffer(mitten: np.ndarray, halb: np.ndarray, punkte: np.ndarray, rand: float) -> np.ndarray:
    """Wie viele punkte in jedem Rechteck um mitten liegen."""
    if not len(punkte):
        return np.zeros(len(mitten))
    return np.all(np.abs(punkte[None] - mitten[:, None]) < halb + rand, axis=2).sum(axis=1)


def _ueberdeckung(mitten, halb, andere, andere_halb) -> np.ndarray:
    """Anteil der Rechtecke um mitten (K, 2), den die anderen (N, 2) zusammen verdecken."""
    breite = np.minimum(mitten[:, None] + halb, andere + andere_halb) - np.maximum(
        mitten[:, None] - halb, andere - andere_halb
    )
    flaeche = np.prod(np.clip(breite, 0, None), axis=2)
    kleiner = np.minimum(4 * np.prod(halb), 4 * np.prod(andere_halb, axis=1))
    return (flaeche / kleiner).sum(axis=1)
