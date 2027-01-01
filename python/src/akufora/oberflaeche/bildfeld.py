# SPDX-License-Identifier: GPL-3.0-or-later
"""Gezeichnete Diagramme und Karten zum Ansehen, Heranholen und Verschieben."""

import math
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from akufora.ausschnitt import LUPE_MAX, Ausschnitt, Stelle
from akufora.oberflaeche import einstellungen
from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.felder import Formular
from akufora.oberflaeche.klartext import Beschriftung, Meldung, klar
from akufora.oberflaeche.sprache import uebersetze as _t

RASTE = 1.2  # Faktor je Raste des Mausrads
ACHSEN_MAX = 200.0  # so weit laesst sich eine Achse hoechstens heranholen
PAUSE_MS = 150  # nach der letzten Bewegung zeichnet das Programm neu
ZUG_PX = 5  # kuerzer ist es ein Klick mit unruhiger Hand
PFEILE = {
    Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
    Qt.Key.Key_Down: (0, -1), Qt.Key.Key_Up: (0, 1),
}  # fmt: skip
Grenzen = tuple[float, float]


class Bildfeld(Beschriftung):
    """Zeigt ein Bild so gross, wie das Fenster es erlaubt."""

    def __init__(self):
        super().__init__(alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True)
        self.setMinimumSize(480, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.bild = QPixmap()

    def zeige(self, bild: QPixmap):
        self.bild = bild
        self._passe_an()

    def zeige_text(self, text: str):
        self.bild = QPixmap()
        self.setText(text)

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._passe_an()

    def _passe_an(self):
        if self.bild.isNull():
            return
        dichte = self.devicePixelRatioF()
        platz = (self.size() * dichte).boundedTo(self.bild.size())
        art = Qt.AspectRatioMode.KeepAspectRatio
        klein = self.bild.scaled(platz, art, Qt.TransformationMode.SmoothTransformation)
        klein.setDevicePixelRatio(dichte)
        self.setPixmap(klein)


class _Zug(NamedTuple):
    """ort: wo die Maus gedrueckt wurde, feld: Zeichenflaeche dort; x, y: Grenzen dabei."""

    ort: QPointF
    feld: QRectF | None
    x: Grenzen
    y: Grenzen


class Zoomfeld(Bildfeld):
    """Mausrad holt heran, Ziehen verschiebt, ein Doppelklick zeigt wieder alles.

    Ueber der Beschriftung einer Achse wirkt das Mausrad nur auf diese. Bis das Programm neu
    gezeichnet hat, verschiebt und streckt das Feld das vorhandene Bild. Unter dem Zeiger stehen
    die Werte, ein Ring zeigt den abgelesenen Punkt.
    """

    ausschnitt_neu = Signal()  # mit `wunsch` neu zeichnen
    sicht_neu = Signal()  # ein Bild oder ein Text ist da

    def __init__(self):
        super().__init__()
        self.sicht: Ausschnitt | None = None  # des gezeigten Bildes
        self._wunsch: tuple[Grenzen, Grenzen] | None = None  # None: alles
        self._wofuer = None
        self._scharf = QPixmap()  # das Bild, aus dem die Vorschau entsteht
        self._zug: _Zug | None = None
        self._zieht = False
        self._takt = QTimer(self, singleShot=True, interval=PAUSE_MS)
        self._takt.timeout.connect(self.ausschnitt_neu)
        self.setMouseTracking(True)
        self.stelle: Stelle | None = None  # was gerade abgelesen wird

    def beginne(self, wofuer):
        """Vor dem Zeichnen: Bei einem anderen Bild gilt der bisherige Ausschnitt nicht mehr."""
        if wofuer != self._wofuer:
            self._wofuer, self._wunsch = wofuer, None

    def wunsch(self) -> Ausschnitt:
        """Was zu zeichnen ist, fuer `ausgabe.zeichne`."""
        return Ausschnitt(*(self._wunsch or (None, None)))

    def zeige(self, bild: QPixmap, sicht: Ausschnitt | None = None):
        """sicht: der Ausschnitt, nachdem damit gezeichnet wurde."""
        self._takt.stop()
        self.sicht = sicht
        super().zeige(bild)
        self._sicht_steht()

    def zeige_text(self, text: str):
        self._takt.stop()
        self.sicht = self._zug = None
        super().zeige_text(text)
        self._sicht_steht()

    def _sicht_steht(self):
        mit = self.sicht is not None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if mit else Qt.FocusPolicy.NoFocus)
        self._zeige_stelle(None)
        self.sicht_neu.emit()

    def _passe_an(self):
        super()._passe_an()
        self._scharf = self.pixmap()
        if not self.bild.isNull():
            self._zeige_vorschau()

    # Rechnen auf den Achsen, logarithmische wie im Bild

    def _hin(self, grenzen: Grenzen, waagrecht: bool) -> Grenzen:
        log = waagrecht and self.sicht.log_x
        return tuple(math.log10(w) for w in grenzen) if log else tuple(grenzen)

    def _zurueck(self, grenzen: Grenzen, waagrecht: bool) -> Grenzen:
        log = waagrecht and self.sicht.log_x
        return tuple(10**w for w in grenzen) if log else tuple(grenzen)

    def _jetzt(self) -> tuple[Grenzen, Grenzen]:
        return self._wunsch or (self.sicht.x, self.sicht.y)

    def _felder(self) -> list[QRectF]:
        """Zeichenflaechen in Punkten dieses Feldes."""
        bild = self._scharf.deviceIndependentSize()
        b, h = bild.width(), bild.height()
        links, oben = (self.width() - b) / 2, (self.height() - h) / 2
        return [
            QRectF(links + l_ * b, oben + (1 - o) * h, (r - l_) * b, (o - u) * h)
            for l_, u, r, o in self.sicht.felder
        ]

    def _wo(self, ort: QPointF) -> tuple[QRectF, bool, bool] | None:
        """Zeichenflaeche und ob sich dort x und y aendern; neben ihr nur die nahe Achse."""
        if self.sicht is None:
            return None
        for feld in self._felder():
            if feld.contains(ort):
                return feld, True, not self.sicht.fest_y
        if self.sicht.gekoppelt:
            return None
        for feld in reversed(self._felder()):
            if feld.left() <= ort.x() <= feld.right() and ort.y() > feld.bottom():
                return feld, True, False
        for feld in self._felder():
            if feld.top() <= ort.y() <= feld.bottom() and ort.x() < feld.left():
                return feld, False, not self.sicht.fest_y
        return None

    def vergroessere(self, faktor: float, ort: QPointF | None = None):
        """Um einen Punkt des Feldes, ohne Angabe um die Mitte."""
        if self.sicht is None:
            return
        wo = self._wo(ort or self._felder()[0].center())
        if wo is None:
            return
        feld, mit_x, mit_y = wo
        ort = ort or feld.center()
        anteile = (ort.x() - feld.left()) / feld.width(), (feld.bottom() - ort.y()) / feld.height()
        ganz, hoechstens = (self.sicht.ganz_x, self.sicht.ganz_y), ACHSEN_MAX
        if self.sicht.lupe:
            hoechstens = LUPE_MAX
        neu = []
        for nr, (jetzt, alles, mit) in enumerate(
            zip(self._jetzt(), ganz, (mit_x, mit_y), strict=True)
        ):
            if not mit:
                neu.append(jetzt)
                continue
            (a, b), g = self._hin(jetzt, nr == 0), self._hin(alles, nr == 0)
            laenge, voll = b - a, g[1] - g[0]
            soll = min(max(laenge / faktor, voll / hoechstens), max(voll, laenge))
            a += anteile[nr] * (laenge - soll)  # der Punkt unter der Maus bleibt, wo er ist
            neu.append(self._zurueck(_im_ganzen((a, a + soll), g), nr == 0))
        self._zeige_bald(*neu)

    def verschiebe(self, x: float, y: float):
        """Um Anteile des Ausschnitts nach rechts und oben."""
        if self.sicht is None:
            return
        self._verschiebe_ab(self._jetzt(), x, y)

    def _verschiebe_ab(self, ab: tuple[Grenzen, Grenzen], x: float, y: float):
        weg, ganz, neu = (
            (x, 0 if self.sicht.fest_y else y),
            (self.sicht.ganz_x, self.sicht.ganz_y),
            [],
        )
        for nr in range(2):
            a, b = self._hin(ab[nr], nr == 0)
            um = weg[nr] * (b - a)
            neu.append(
                self._zurueck(_im_ganzen((a + um, b + um), self._hin(ganz[nr], nr == 0)), nr == 0)
            )
        self._zeige_bald(*neu)

    def setze(self, x: Grenzen | None, y: Grenzen | None):
        """Feste Grenzen, auch weiter als ueblich; None laesst eine Achse, wie sie ist."""
        jetzt = self._jetzt()
        self._wunsch = x or jetzt[0], y or jetzt[1]
        self.ausschnitt_neu.emit()

    def zeige_alles(self):
        if self._wunsch is not None:
            self._wunsch = None
            self.ausschnitt_neu.emit()

    def _zeige_bald(self, x: Grenzen, y: Grenzen):
        if (x, y) == self._jetzt():
            return
        self._zeige_stelle(None)
        ganz = Ausschnitt(x, y, self.sicht.ganz_x, self.sicht.ganz_y).ganz
        self._wunsch = None if ganz else (x, y)
        self._zeige_vorschau(None if not ganz else (self.sicht.ganz_x, self.sicht.ganz_y))
        self._takt.start()

    def _zeige_vorschau(self, neu: tuple[Grenzen, Grenzen] | None = None):
        """Streckt das letzte Bild innerhalb der Zeichenflaechen auf die neuen Grenzen."""
        neu = neu or self._wunsch
        if self.sicht is None or neu is None or not self.sicht.felder:
            return
        alt = self.sicht.x, self.sicht.y
        if neu == alt:
            self.setPixmap(self._scharf)
            return
        anteile = []  # Anfang und Laenge des alten Bildes, gemessen am neuen Ausschnitt
        for nr in range(2):
            (a0, a1), (n0, n1) = self._hin(alt[nr], nr == 0), self._hin(neu[nr], nr == 0)
            anteile.append(((a0 - n0) / (n1 - n0), (a1 - a0) / (n1 - n0)))
        (links, breit), (unten, hoch) = anteile
        bild, dichte = QPixmap(self._scharf), self._scharf.devicePixelRatio()
        rand = QPointF(
            (self.width() - self._scharf.deviceIndependentSize().width()) / 2,
            (self.height() - self._scharf.deviceIndependentSize().height()) / 2,
        )
        maler = QPainter(bild)
        for feld in self._felder():
            feld = feld.translated(-rand)
            ziel = QRectF(
                feld.left() + links * feld.width(),
                feld.bottom() - (unten + hoch) * feld.height(),
                breit * feld.width(), hoch * feld.height(),
            )  # fmt: skip
            quelle = QRectF(feld.topLeft() * dichte, feld.size() * dichte)
            maler.setClipRect(feld)
            maler.fillRect(feld, Qt.GlobalColor.white)
            maler.drawPixmap(ziel, self._scharf, quelle)
        maler.end()
        self.setPixmap(bild)

    # Ablesen

    def _bildrahmen(self) -> QRectF:
        """Wo das Bild in diesem Feld liegt."""
        bild = QRectF(QPointF(), self._scharf.deviceIndependentSize())
        bild.moveCenter(QRectF(self.rect()).center())
        return bild

    def lies(self, ort: QPointF) -> Stelle | None:
        """Werte an einem Punkt des Feldes; None, solange das Bild nur eine Vorschau ist."""
        bild = self._bildrahmen()
        if self.sicht is None or self._takt.isActive() or not bild.contains(ort):
            return None
        return self.sicht.lies(
            (ort.x() - bild.left()) / bild.width(), (bild.bottom() - ort.y()) / bild.height(),
            1 / bild.width(), 1 / bild.height(),
        )  # fmt: skip

    def _zeige_stelle(self, stelle: Stelle | None, global_ort=None):
        if stelle is None and self.stelle is None:
            return
        self.stelle = stelle
        if stelle is None:
            QToolTip.hideText()
        else:
            QToolTip.showText(global_ort, klar(stelle.text), self)
        self.update()

    def leaveEvent(self, ereignis):
        super().leaveEvent(ereignis)
        self._zeige_stelle(None)

    def paintEvent(self, ereignis):
        super().paintEvent(ereignis)
        if self.stelle is None or self.stelle.ort is None:
            return
        bild, (x, y) = self._bildrahmen(), self.stelle.ort
        mitte = QPointF(bild.left() + x * bild.width(), bild.bottom() - y * bild.height())
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        for farbe, breite in (("white", 4), ("#191919", 1.6)):  # auf jeder Farbe zu sehen
            maler.setPen(QPen(QColor(farbe), breite))
            maler.drawEllipse(mitte, 6, 6)
        maler.end()

    # Maus und Tasten

    def wheelEvent(self, ereignis):
        if self._wo(ereignis.position()) is None:
            super().wheelEvent(ereignis)
            return
        self.vergroessere(RASTE ** einstellungen.radschritte(ereignis), ereignis.position())
        ereignis.accept()

    def mousePressEvent(self, ereignis):
        super().mousePressEvent(ereignis)
        if self.sicht is None or ereignis.button() != Qt.MouseButton.LeftButton:
            return
        wo = self._wo(ereignis.position())
        innen = wo is not None and wo[0].contains(ereignis.position())
        self._zug = _Zug(ereignis.position(), wo[0] if innen else None, *self._jetzt())
        self._zieht = False

    def mouseMoveEvent(self, ereignis):
        super().mouseMoveEvent(ereignis)
        if not ereignis.buttons():
            self._zeige_stelle(self.lies(ereignis.position()), ereignis.globalPosition().toPoint())
        if self._zug is None or not ereignis.buttons() & Qt.MouseButton.LeftButton:
            return
        weg = ereignis.position() - self._zug.ort
        self._zieht = self._zieht or weg.manhattanLength() > ZUG_PX
        if self._zieht and (feld := self._zug.feld) is not None:
            self._verschiebe_ab(
                (self._zug.x, self._zug.y), -weg.x() / feld.width(), weg.y() / feld.height()
            )

    def mouseReleaseEvent(self, ereignis):
        super().mouseReleaseEvent(ereignis)
        if ereignis.button() != Qt.MouseButton.LeftButton:
            return
        zug, self._zug = self._zug, None
        if zug is not None and not self._zieht:
            self.klick(ereignis.position())

    def klick(self, ort: QPointF):
        """Linke Taste ohne Ziehen; fuer abgeleitete Felder."""

    def mouseDoubleClickEvent(self, ereignis):
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self.zeige_alles()

    def keyPressEvent(self, ereignis):
        taste = ereignis.key()
        if self.sicht is None:
            super().keyPressEvent(ereignis)
        elif taste in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self.vergroessere(1.25 if taste == Qt.Key.Key_Plus else 0.8)
        elif taste == Qt.Key.Key_0:
            self.zeige_alles()
        elif taste in PFEILE and self._wunsch is not None:
            self.verschiebe(*(0.1 * w for w in PFEILE[taste]))
        else:
            super().keyPressEvent(ereignis)

    def contextMenuEvent(self, ereignis):
        if self.sicht is None:
            return
        menue = QMenu(self)
        menue.addAction(_t("Ganz zeigen"), self.zeige_alles).setEnabled(self._wunsch is not None)
        if self.sicht.name_x or self.sicht.name_y:
            menue.addAction(_t("Achsen einstellen …"), self.stelle_achsen_ein)
        menue.exec(ereignis.globalPos())
        menue.deleteLater()

    def stelle_achsen_ein(self):
        dialog = Achsendialog(self.sicht, self)
        if dialog.exec():
            self.setze(*dialog.grenzen())


def _im_ganzen(grenzen: Grenzen, ganz: Grenzen) -> Grenzen:
    """Verschoben, sodass kein leerer Rand hereinkommt; was weiter ist, umfasst alles."""
    (a, b), (g0, g1) = grenzen, ganz
    laenge = b - a
    if laenge > (g1 - g0) * (1 - 1e-9):
        a = min(max(a, g1 - laenge), g0)
    else:
        a = min(max(a, g0), g1 - laenge)
    return a, a + laenge


class Achsendialog(_Dialog):
    """Anfang und Ende der Achsen als Zahlen."""

    def __init__(self, sicht: Ausschnitt, eltern=None):
        super().__init__(_t("Achsen einstellen"), eltern)
        self._ganz = sicht.ganz_x, sicht.ganz_y
        self.felder = []
        form = Formular()
        for name, jetzt, ganz, log in (
            (sicht.name_x, sicht.x, sicht.ganz_x, sicht.log_x),
            (sicht.name_y, sicht.y, sicht.ganz_y, False),
        ):
            if not name:
                self.felder.append(None)
                continue
            laenge = ganz[1] - ganz[0]
            stellen = min(max(2 - math.floor(math.log10(laenge)), 0), 8)
            schritt = 10.0 ** (math.floor(math.log10(laenge)) - 1)
            kleinster = 1.0 if log else -1e6
            paar = [zahlenfeld(w, kleinster, 1e6, stellen, schritt) for w in jetzt]
            paar[0].setAccessibleName(_t("{achse}, von", achse=name))
            paar[1].setAccessibleName(_t("{achse}, bis", achse=name))
            reihe = QHBoxLayout()
            for teil in (Beschriftung(_t("von")), paar[0], Beschriftung(_t("bis")), paar[1]):
                reihe.addWidget(teil)
            form.addRow(name, reihe)
            self.felder.append(paar)
        zurueck = self.knoepfe.addButton(_t("Übliche"), QDialogButtonBox.ButtonRole.ResetRole)
        zurueck.clicked.connect(self._setze_zurueck)
        aufbau = QVBoxLayout(self)
        aufbau.addLayout(form)
        if sicht.gekoppelt:
            hinweis = _t("Beide Achsen behalten denselben Maßstab, der Ausschnitt wächst dafür.")
            aufbau.addWidget(Beschriftung(hinweis, wordWrap=True))
        aufbau.addWidget(self.knoepfe)

    def _setze_zurueck(self):
        for paar, ganz in zip(self.felder, self._ganz, strict=True):
            for feld, wert in zip(paar or (), ganz, strict=False):
                feld.setValue(wert)

    def grenzen(self) -> tuple[Grenzen | None, Grenzen | None]:
        return tuple(paar and (paar[0].value(), paar[1].value()) for paar in self.felder)

    def accept(self):
        if any(g is not None and not g[0] < g[1] for g in self.grenzen()):
            Meldung.warning(
                self, self.windowTitle(), _t("Das Ende einer Achse muss über dem Anfang liegen.")
            )
            return
        super().accept()


class Sichtknoepfe(QWidget):
    """Achsen einstellen und zurueck zum ganzen Bild, nur solange es etwas zu tun gibt."""

    def __init__(self, feld: Zoomfeld):
        super().__init__()
        self._feld = feld
        self.achsen = QPushButton(_t("Achsen …"), autoDefault=False)
        self.achsen.setToolTip(
            _t(
                "Anfang und Ende der Achsen festlegen. Im Bild holt das Mausrad heran, über der "
                "Beschriftung einer Achse nur diese. Ziehen verschiebt, ein Doppelklick zeigt "
                "wieder alles."
            )
        )
        self.achsen.clicked.connect(lambda: feld.stelle_achsen_ein())
        self.ganz = QPushButton(_t("Ganz zeigen"), autoDefault=False)
        self.ganz.setToolTip(_t("Zurück zum ganzen Bild"))
        self.ganz.clicked.connect(lambda: feld.zeige_alles())
        reihe = QHBoxLayout(self)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(self.achsen)
        reihe.addWidget(self.ganz)
        feld.sicht_neu.connect(self._zeige)
        self._zeige()

    def _zeige(self):
        sicht = self._feld.sicht
        self.achsen.setVisible(sicht is not None and bool(sicht.name_x or sicht.name_y))
        self.ganz.setVisible(sicht is not None and not sicht.ganz)
