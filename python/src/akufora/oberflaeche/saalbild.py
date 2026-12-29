# SPDX-License-Identifier: GPL-3.0-or-later
"""Grundriss und Laengsschnitt eines Saals, mit der Maus zu bearbeiten."""

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QWidget

from akufora.oberflaeche import bauen
from akufora.oberflaeche.bearbeiten import NULLPUNKT
from akufora.oberflaeche.felder import nebenfarbe, px
from akufora.saalplan import Saalplan
from akufora.texte import zahlentext

GRIFF_PX, FANG_PX, ZUG_PX = 9, 11, 4
GRUND, RISS = [0, 1], [0, 2]  # Raumachsen, die ein Bild nach rechts und nach oben zeigt


class Saalbild(QWidget):
    """Beide Bilder im selben Massstab, y steigt im Grundriss nach oben wie im 3D-Bild von oben.

    Ein Klick waehlt, Ziehen verschiebt das Gewaehlte oder aendert an den Griffen seine Masse. Das
    Bild meldet nur den Weg; das Fenster aendert den Plan und ruft wieder `zeige`.
    """

    angeklickt = Signal(str, str)  # Art und Name, beide leer neben dem Saal
    gezogen = Signal(str, object)  # Griff und Weg in m je Achse seit dem Druecken der Taste
    losgelassen = Signal()
    ecke_gewuenscht = Signal(int, float)  # neue Ecke auf einer Wand, bei diesem Anteil
    ecke_weg = Signal(int)

    def __init__(self):
        super().__init__()
        self.plan, self.auswahl = Saalplan(), None
        self.raster_m: float | None = None
        self.null_m = (0.0, 0.0)  # Nullpunkt des Projekts im Plan
        self._zug: tuple | None = None  # Griff, sein Name, Raumachsen des Bilds, Ort der Maus
        self._zieht = False
        self.setMinimumSize(px(self, 320), px(self, 300))
        self.setMouseTracking(True)
        self.setAccessibleName("Grundriss und Längsschnitt")

    def sizeHint(self) -> QSize:
        return QSize(px(self, 460), px(self, 520))

    def zeige(
        self,
        plan: Saalplan,
        auswahl: tuple[str, str] | None,
        raster_m: float | None,
        null_m=(0.0, 0.0),
    ):
        self.plan, self.auswahl, self.raster_m = plan, auswahl, raster_m
        self.null_m = tuple(null_m)
        self.update()

    def _alle_griffe(self) -> dict[str, bauen.Griff]:
        return bauen.griffe(self.plan, self.auswahl, self.null_m)

    # Abbildung

    def _umrisse(self) -> list[tuple[str, np.ndarray, np.ndarray]]:
        """Name, Grundriss und Aufriss der Teile, die sich zeichnen lassen."""
        umrisse = []
        for teil in self.plan.teile:
            try:
                umrisse.append((teil.name, self.plan.umriss_m(teil), self.plan.aufriss_m(teil)))
            except ValueError:  # Der Rang beginnt erst hinter dem Saal
                continue
        return umrisse

    def _schnitt_m(self) -> np.ndarray:
        """Umriss des Saals im Schnitt durch die Mitte, als x und z."""
        p = self.plan
        tief, hoch, x = p.hoehe_m, max(p.first_m, p.hoehe_m), p.tiefe_m
        decke = {
            "": [(0, tief), (x, tief)], "sattel": [(0, hoch), (x, hoch)],
            "sattel_quer": [(0, tief), (x / 2, hoch), (x, tief)],
            "pult_hinten": [(0, tief), (x, hoch)], "pult_vorn": [(0, hoch), (x, tief)],
        }[p.dach]  # fmt: skip
        return np.array([(0, 0), *decke, (x, 0)], dtype=float)

    def _passe_ein(self):
        """Massstab und Lage beider Bilder; steht beim Ziehen fest, sonst liefe der Griff davon."""
        umrisse = self._umrisse()
        plaene = np.vstack([self.plan.grundriss_m, *(u for _, u, _ in umrisse)])
        risse = np.vstack([self._schnitt_m(), *(a for _, _, a in umrisse)])
        (x0, y0), (x1, y1) = plaene.min(axis=0), plaene.max(axis=0)
        z0, z1 = risse[:, 1].min(), risse[:, 1].max()
        zeile = self.fontMetrics().height()
        frei_b, frei_h = self.width() - 2 * zeile, self.height() - 6 * zeile
        s = max(1e-3, min(frei_b / (x1 - x0), frei_h / (y1 - y0 + z1 - z0)))
        links = (self.width() - s * (x1 - x0)) / 2 - s * x0
        self._massstab = s
        # Bildort des Nullpunkts; y im Grundriss und z im Schnitt gehen nach oben
        self._null = {
            tuple(GRUND): (links, 2.5 * zeile + s * y1),
            tuple(RISS): (links, 4.5 * zeile + s * (y1 - y0) + s * z1),
        }
        self._titel_y = 1.5 * zeile, 4 * zeile + s * (y1 - y0)

    def _punkt(self, achsen: list[int], ort) -> QPointF:
        """Bildort eines Punkts (2,) des Bilds."""
        x, y = self._null[tuple(achsen)]
        return QPointF(x + self._massstab * ort[0], y - self._massstab * ort[1])

    def _form(self, achsen: list[int], punkte) -> QPolygonF:
        return QPolygonF([self._punkt(achsen, p) for p in punkte])

    def _griffe(self, achsen: list[int]) -> dict[str, bauen.Griff]:
        """Im Grundriss alle, die waagrecht gehen, im Schnitt die fuer Hoehen."""
        return {
            name: griff
            for name, griff in self._alle_griffe().items()
            if name != "lage"
            and any((abs(a.richtung[2]) > 0.5) == (achsen == RISS) for a in griff.achsen)
        }

    # Zeichnen

    def paintEvent(self, _ereignis):
        if not self._zieht:
            self._passe_ein()
        plan, zeile = self.plan, self.fontMetrics().height()
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        maler.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        text, grau = palette.color(QPalette.ColorRole.Text), nebenfarbe(palette)
        betont = palette.color(QPalette.ColorRole.Highlight)
        if self.raster_m:
            hell = QColor(grau)
            hell.setAlpha(60)
            maler.setPen(QPen(hell, 1))
            for a, b in bauen.rasterlinien(plan, self.raster_m):
                maler.drawLine(self._punkt(GRUND, a), self._punkt(GRUND, b))
        maler.setPen(grau)
        laenge, breite = (zahlentext(f"{w:g}") for w in bauen.grundmasse(plan))
        oben, unten = self._titel_y
        maler.drawText(QPointF(zeile, oben),
                       f"Grundriss, {laenge} × {breite} m, Stirnwand links im Bild")  # fmt: skip
        maler.drawText(QPointF(zeile, unten), "Längsschnitt von der Seite")
        saal_gewaehlt = self.auswahl == bauen.SAAL
        maler.setPen(QPen(betont if saal_gewaehlt else text, 3 if saal_gewaehlt else 2))
        maler.drawPolygon(self._form(GRUND, plan.grundriss_m))
        maler.drawPolygon(self._form(RISS, self._schnitt_m()))
        gewaehlt = self.auswahl[1] if self.auswahl and self.auswahl[0] == "teil" else None
        for name, umriss, aufriss in sorted(self._umrisse(), key=lambda u: u[0] == gewaehlt):
            farbe = QColor(betont if name == gewaehlt else grau)
            maler.setPen(QPen(farbe, 3 if name == gewaehlt else 1.5))
            farbe.setAlpha(70)
            maler.setBrush(farbe)
            grund = self._form(GRUND, umriss)
            maler.drawPolygon(grund)
            maler.drawPolygon(self._form(RISS, aufriss))
            teil = bauen.finde(plan, name)
            if teil.art == "buehnenhaus":  # Durchbruch in der Stirnwand
                for form, achsen in zip(plan.portal_m(teil), (GRUND, RISS), strict=True):
                    maler.drawPolygon(self._form(achsen, form))
            maler.setPen(text)
            mitte = grund.boundingRect().center()
            feld = QRectF(mitte.x() - 100, mitte.y() - zeile, 200, 2 * zeile)
            if name == gewaehlt or self._massstab * np.ptp(umriss, axis=0).min() > zeile:
                feld = maler.boundingRect(feld, Qt.AlignmentFlag.AlignCenter, name)
                rechts = self.width() - feld.width() - 4
                feld.moveLeft(max(4, min(feld.left(), rechts)))  # am Rand nicht abschneiden
                maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, name)
        self._zeichne_nullpunkt(maler, betont if self.auswahl == NULLPUNKT else text)
        maler.setPen(QPen(palette.color(QPalette.ColorRole.Base), 1))
        maler.setBrush(betont)
        for achsen in (GRUND, RISS):
            for griff in self._griffe(achsen).values():
                ort = self._punkt(achsen, griff.ort_m[achsen])
                ecke = QPointF(GRIFF_PX / 2, GRIFF_PX / 2)
                maler.drawRect(QRectF(ort - ecke, ort + ecke))

        if saal_gewaehlt and plan.ecken_m:
            self._nummeriere(maler, text)

    def _zeichne_nullpunkt(self, maler: QPainter, farbe: QColor):
        """Kreis mit den Achsen x nach hinten und y nach rechts, gesehen vom Publikum."""
        ort, lang = self._punkt(GRUND, self.null_m), 1.5 * self.fontMetrics().height()
        spitze = lang / 4
        maler.setPen(QPen(farbe, 2))
        maler.setBrush(Qt.BrushStyle.NoBrush)
        maler.drawEllipse(ort, spitze, spitze)
        for name, weg, quer in (("x", QPointF(1, 0), QPointF(0, 1)),
                                ("y", QPointF(0, -1), QPointF(1, 0))):  # fmt: skip
            ende = ort + lang * weg
            maler.drawLine(ort + spitze * weg, ende)
            for seite in (-1, 1):
                maler.drawLine(ende, ende - spitze * weg + seite * spitze * quer)
            mitte = ende + 2 * spitze * (quer if name == "x" else -quer)  # neben der Spitze
            feld = QRectF(mitte.x() - lang / 2, mitte.y() - lang / 2, lang, lang)
            maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, name)

    def _nummeriere(self, maler: QPainter, farbe: QColor):
        """Nummern der Ecken, innen neben dem Griff."""
        ecken, zeile = self.plan.grundriss_m, self.fontMetrics().height()
        maler.setPen(farbe)
        for i, ecke in enumerate(ecken):
            wege = ecken[[i - 1, (i + 1) % len(ecken)]] - ecke
            wege /= np.linalg.norm(wege, axis=1)[:, None]
            innen = wege.sum(axis=0)
            if np.linalg.norm(innen) < 0.1:  # liegt auf einer geraden Wand
                innen = np.array([wege[0, 1], -wege[0, 0]])
            elif wege[1, 0] * wege[0, 1] - wege[1, 1] * wege[0, 0] < 0:  # springt vor
                innen = -innen
            innen *= zeile / np.linalg.norm(innen)
            ort = self._punkt(GRUND, ecke) + QPointF(innen[0], -innen[1])
            feld = QRectF(ort.x() - zeile, ort.y() - zeile, 2 * zeile, 2 * zeile)
            maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, str(i + 1))

    # Ecken eines freien Grundrisses

    def wand_an(self, ort: QPointF) -> tuple[int, float] | None:
        """Nummer der Wand unter der Maus und Anteil ihrer Laenge; ohne die Stirnwand."""
        if not self.plan.ecken_m or self._bild_an(ort) != GRUND:
            return None
        ecken = [self._punkt(GRUND, e) for e in self.plan.grundriss_m]
        nahe = []
        for nr, (a, b) in enumerate(zip(ecken, ecken[1:], strict=False), 1):
            weg, zu = b - a, ort - a
            anteil = QPointF.dotProduct(zu, weg) / max(QPointF.dotProduct(weg, weg), 1e-9)
            rest = zu - weg * min(max(anteil, 0.0), 1.0)
            nahe.append((np.hypot(rest.x(), rest.y()), nr, anteil))
        weite, nr, anteil = min(nahe)
        return (nr, anteil) if weite <= FANG_PX and 0 < anteil < 1 else None

    def mouseDoubleClickEvent(self, ereignis):
        self._passe_ein()
        if ereignis.button() == Qt.MouseButton.LeftButton and self.auswahl == bauen.SAAL:
            treffer = self._griff_an(ereignis.position())
            if treffer and treffer[0].startswith("ecke"):
                return
            if wand := self.wand_an(ereignis.position()):
                self._zug = None
                self.ecke_gewuenscht.emit(*wand)

    def eckenmenue(self, ort: QPointF) -> QMenu | None:
        """Was sich an einer Ecke oder Wand aendern laesst."""
        self._passe_ein()
        if self.auswahl != bauen.SAAL or not self.plan.ecken_m:
            return None
        menue, treffer = QMenu(self), self._griff_an(ort)
        if treffer and treffer[0].startswith("ecke"):
            nr = int(treffer[0].split()[1])
            aktion = menue.addAction(f"Ecke {nr} löschen", lambda: self.ecke_weg.emit(nr))
            aktion.setEnabled(1 < nr < len(self.plan.ecken_m) and len(self.plan.ecken_m) > 3)
        elif wand := self.wand_an(ort):
            menue.addAction("Ecke hier einfügen", lambda: self.ecke_gewuenscht.emit(*wand))
        else:
            return None
        return menue

    def contextMenuEvent(self, ereignis):
        if menue := self.eckenmenue(QPointF(ereignis.pos())):
            menue.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            menue.popup(ereignis.globalPos())

    # Maus

    def _bild_an(self, ort: QPointF) -> list[int]:
        return GRUND if ort.y() < self._titel_y[1] - self.fontMetrics().height() else RISS

    def _griff_an(self, ort: QPointF) -> tuple[str, bauen.Griff] | None:
        achsen, nahe = self._bild_an(ort), {}
        for name, griff in self._griffe(achsen).items():
            weg = self._punkt(achsen, griff.ort_m[achsen]) - ort
            nahe[name] = np.hypot(weg.x(), weg.y())
        if not nahe or min(nahe.values()) > FANG_PX:
            return None
        name = min(nahe, key=nahe.get)
        return name, self._griffe(achsen)[name]

    def _treffer(self, ort: QPointF) -> tuple[str, str]:
        """Das gewaehlte Teil zuerst, dann Nullpunkt, kleinstes Teil unter der Maus und Saal."""
        achsen, gefunden = self._bild_an(ort), {}
        for name, *formen in self._umrisse():
            punkte = formen[0 if achsen == GRUND else 1]
            if _liegt_an(self._form(achsen, punkte), ort):
                gefunden[name] = np.prod(np.ptp(punkte, axis=0))
        if self.auswahl and self.auswahl[0] == "teil" and self.auswahl[1] in gefunden:
            return self.auswahl
        weg = self._punkt(GRUND, self.null_m) - ort
        if achsen == GRUND and np.hypot(weg.x(), weg.y()) <= FANG_PX:
            return NULLPUNKT
        if gefunden:
            return "teil", min(gefunden, key=gefunden.get)
        saal = self.plan.grundriss_m if achsen == GRUND else self._schnitt_m()
        return bauen.SAAL if _liegt_an(self._form(achsen, saal), ort) else ("", "")

    def mousePressEvent(self, ereignis):
        if ereignis.button() != Qt.MouseButton.LeftButton:
            return
        self._passe_ein()
        ort = ereignis.position()
        if treffer := self._griff_an(ort):
            name, griff = treffer
        else:
            wahl = self._treffer(ort)
            if wahl != (self.auswahl or ("", "")):
                self.angeklickt.emit(*wahl)  # danach kennt `zeige` die neue Auswahl
            name = "nullpunkt" if wahl == NULLPUNKT else "lage"
            griff = self._alle_griffe().get(name) if wahl[0] in ("teil", "nullpunkt") else None
        if griff is not None:
            self._zug = griff, name, self._bild_an(ort), ort

    def mouseMoveEvent(self, ereignis):
        ort = ereignis.position()
        if self._zug is None:
            if not ereignis.buttons() and hasattr(self, "_null"):
                an = self._griff_an(ort) is not None
                self.setCursor(Qt.CursorShape.SizeAllCursor if an else Qt.CursorShape.ArrowCursor)
            return
        griff, name, achsen, anfang = self._zug
        weg = ort - anfang
        if not self._zieht and weg.manhattanLength() <= ZUG_PX:
            return
        self._zieht = True
        weg_m = np.array([weg.x(), -weg.y()]) / self._massstab
        self.gezogen.emit(name, [float(a.richtung[achsen] @ weg_m) for a in griff.achsen])

    def mouseReleaseEvent(self, ereignis):
        if ereignis.button() != Qt.MouseButton.LeftButton:
            return
        zog, self._zug, self._zieht = self._zieht, None, False
        if zog:
            self.losgelassen.emit()
            self.update()


def _liegt_an(form: QPolygonF, ort: QPointF) -> bool:
    """Ob ein Punkt im Vieleck liegt; bei schmalen genuegt die Naehe."""
    kasten = form.boundingRect()
    if min(kasten.width(), kasten.height()) >= FANG_PX:
        return form.containsPoint(ort, Qt.FillRule.OddEvenFill)
    a, b = np.array([[p.x(), p.y()] for p in form]), np.array([ort.x(), ort.y()])
    weg = np.roll(a, -1, axis=0) - a
    anteil = np.sum((b - a) * weg, axis=1) / np.maximum(np.sum(weg**2, axis=1), 1e-9)
    naechste = a + np.clip(anteil, 0, 1)[:, None] * weg
    return bool(np.linalg.norm(naechste - b, axis=1).min() < FANG_PX / 2)
