# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer eine eigene Farbskala: Farben ohne Werte, an festen Werten oder als Stufen."""

from collections.abc import Callable, Collection

import numpy as np
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from akufora.farbskala import VORDEFINIERT, Farbskala, _verlauf
from akufora.oberflaeche.bearbeiten import lies_zahl
from akufora.oberflaeche.dialoge import _Dialog
from akufora.oberflaeche.farben import Farbknopf, streifen
from akufora.oberflaeche.felder import Auswahl, Formular, reihe_ein
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.texte import zahlentext

BEREICH, WERTE, STUFEN = "bereich", "werte", "stufen"
ARTEN = {
    BEREICH: _t("Gleichmäßig über den Bereich der Karte"),
    WERTE: _t("An festen Werten, dazwischen fließend"),
    STUFEN: _t("Stufen mit festen Grenzen"),
}
ERKLAERUNG = {
    BEREICH: _t("Passt sich jeder Karte an und eignet sich für alle Größen."),
    WERTE: _t(
        "Jede Farbe gilt genau an ihrem Wert. Darunter und darüber bleibt die äußerste Farbe."
    ),
    STUFEN: _t(
        "Jede Farbe gilt ab ihrem Wert bis zur nächsten. Darunter und darüber bleibt die "
        "äußerste Farbe."
    ),
}
MEISTE_FARBEN = 20


def _text(wert: float) -> str:
    return zahlentext(f"{wert:.10g}")


def _mitte(a: str, b: str) -> str:
    rgb = [[int(f[i : i + 2], 16) for i in (1, 3, 5)] for f in (a, b)]
    return "#" + "".join(f"{(x + y) // 2:02x}" for x, y in zip(*rgb, strict=True))


def einzelfarben(skala: Farbskala | str) -> list[str]:
    """Farben von unten nach oben; aus einem Verlauf von matplotlib sieben Stuetzstellen."""
    farben = skala.farben if isinstance(skala, Farbskala) else VORDEFINIERT[skala]
    if not isinstance(farben, str):
        return list(farben)
    werte = np.round(255 * _verlauf(skala)(np.linspace(0, 1, 7))[:, :3]).astype(int)
    return ["#" + "".join(f"{x:02x}" for x in farbe) for farbe in werte]


class Skalendialog(_Dialog):
    """vorlage: die Skala, mit deren Farben und Werten es beginnt.

    vergeben: Namen anderer Skalen. bereich: Enden fuer neue Werte, passend zur gezeigten Karte.
    """

    def __init__(
        self,
        name: str,
        vorlage: Farbskala | str,
        vergeben: Collection[str],
        bereich: Callable[[], tuple[float, float] | None],
        einheit: str = "",
        eltern=None,
    ):
        super().__init__(_t("Eigene Farbskala"), eltern)
        self._vergeben = {n.casefold() for n in vergeben} | set(VORDEFINIERT)
        self._bereich, self._einheit = bereich, einheit
        self._farben = einzelfarben(vorlage)
        # Ein Wert mehr als Farben: Die obere Grenze der letzten Stufe brauchen nur Stufen
        self._werte = self._verteilt(BEREICH)
        art = BEREICH
        if isinstance(vorlage, Farbskala) and vorlage.werte is not None:
            art = STUFEN if vorlage.stufig else WERTE
            werte = list(vorlage.werte)
            if not vorlage.stufig:
                werte.append(2 * werte[-1] - werte[-2])
            self._werte = [_text(w) for w in werte]
        self.name = QLineEdit(name)
        self.art = Auswahl()
        for kennung, text in ARTEN.items():
            self.art.addItem(text, kennung)
        self.art.setCurrentIndex(self.art.findData(art))
        self.erklaerung, self.hinweis = Beschriftung(wordWrap=True), Beschriftung(wordWrap=True)
        self.erklaerung.setMinimumHeight(3 * self.fontMetrics().height())  # laengster Text
        self.vorschau = Beschriftung()
        umkehren, self.verteilen = (
            QPushButton(_t("Farben umkehren")),
            QPushButton(_t("Aus der Karte")),
        )
        self.verteilen.setToolTip(
            _t("Werte gleichmäßig über den Bereich der gezeigten Karte verteilen")
        )
        umkehren.clicked.connect(self._kehre_um)
        self.verteilen.clicked.connect(self._verteile)

        form = Formular()
        form.addRow(_t("Name"), self.name)
        form.addRow(_t("Farben gelten"), self.art)
        form.addRow(self.erklaerung)
        form.addRow(_t("Vorschau"), self.vorschau)
        knoepfe = QHBoxLayout()
        for knopf in (umkehren, self.verteilen):
            knoepfe.addWidget(knopf)
        knoepfe.addStretch(1)
        self._feld = QScrollArea(widgetResizable=True)
        self._feld.setMinimumHeight(300)
        self._feld.setAccessibleName(_t("Farben und Werte"))
        spalte = QVBoxLayout(self)
        spalte.addLayout(form)
        spalte.addWidget(Beschriftung(_t("Oben steht der höchste Wert, wie in der Legende.")))
        spalte.addWidget(self._feld, 1)
        spalte.addLayout(knoepfe)
        spalte.addWidget(self.hinweis)
        spalte.addWidget(self.knoepfe)
        self.name.textChanged.connect(self._pruefe)
        self.art.currentIndexChanged.connect(self._baue)
        self._baue()

    def skala(self) -> Farbskala:
        """ValueError mit verstaendlichem Text, wenn die Angaben nicht passen."""
        name, art = self.name.text().strip(), self.art.currentData()
        if not name:
            raise ValueError(_t("Die Skala braucht einen Namen."))
        if name.casefold() in self._vergeben:
            raise ValueError(_t("Den Namen „{name}“ gibt es schon.", name=name))
        if art == BEREICH:
            return Farbskala(name, self._farben)
        werte = [lies_zahl(w) for w in self._werte[: len(self._farben) + (art == STUFEN)]]
        if any(a >= b for a, b in zip(werte[:-1], werte[1:], strict=True)):
            raise ValueError(_t("Die Werte müssen von unten nach oben größer werden."))
        return Farbskala(name, self._farben, werte, art == STUFEN)

    def accept(self):
        if self._pruefe():
            super().accept()

    def _pruefe(self, *_) -> bool:
        try:
            skala = self.skala()
        except ValueError as fehler:
            skala, text = None, fehlertext(fehler)
        else:
            text = ""
            self.vorschau.setPixmap(streifen(skala, 240, 18))
        self.hinweis.setText(text)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(skala is not None)
        return skala is not None

    def _baue(self, *_):
        """Eine Zeile je Farbe, die hoechste oben."""
        art, n = self.art.currentData(), len(self._farben)
        self.erklaerung.setText(ERKLAERUNG[art])
        self.verteilen.setEnabled(art != BEREICH)
        inhalt = QWidget()
        gitter = QGridLayout(inhalt)
        self.farbknoepfe, self.wertfelder = {}, {}
        if art == STUFEN:
            gitter.addWidget(Beschriftung("bis"), 0, 1)
            gitter.addWidget(self._wertfeld(n), 0, 2)
            gitter.addWidget(Beschriftung(self._einheit), 0, 3)
        for nr, farbe in reversed(list(enumerate(self._farben))):  # von oben, auch mit Tabulator
            zeile = n - nr
            knopf = self.farbknoepfe[nr] = Farbknopf(farbe)
            knopf.setAccessibleName(_t("Farbe {nr} von unten", nr=nr + 1))
            knopf.geaendert.connect(lambda neue, nr=nr: self._faerbe(nr, neue))
            gitter.addWidget(knopf, zeile, 0)
            if art != BEREICH:
                gitter.addWidget(Beschriftung(_t("ab") if art == STUFEN else _t("bei")), zeile, 1)
                gitter.addWidget(self._wertfeld(nr), zeile, 2)
                gitter.addWidget(Beschriftung(self._einheit), zeile, 3)
            for spalte, (zeichen, tipp, tun, geht) in enumerate(
                (
                    ("+", _t("Farbe darüber einfügen"), self._fuege_ein, n < MEISTE_FARBEN),
                    ("\N{MINUS SIGN}", _t("Farbe entfernen"), self._entferne, n > 2),
                ),
                start=4,
            ):
                klein = QToolButton(text=zeichen, toolTip=tipp, enabled=geht)
                klein.setAccessibleName(_t("{tipp}, Farbe {nr} von unten", tipp=tipp, nr=nr + 1))
                klein.clicked.connect(lambda _=False, tun=tun, nr=nr: tun(nr))
                gitter.addWidget(klein, zeile, spalte)
        gitter.setColumnStretch(2, 1)
        gitter.setRowStretch(n + 1, 1)
        self._feld.setWidget(inhalt)
        reihe_ein(self._feld, inhalt)
        self._pruefe()

    def _wertfeld(self, nr: int) -> QLineEdit:
        feld = self.wertfelder[nr] = QLineEdit(self._werte[nr])
        feld.setAccessibleName(_t("Wert {nr} von unten", nr=nr + 1))

        def merke(text):
            self._werte[nr] = text
            self._pruefe()

        feld.textChanged.connect(merke)
        return feld

    def _faerbe(self, nr: int, farbe: str):
        self._farben[nr] = farbe
        self._pruefe()

    def _zahl(self, nr: int) -> float:
        try:
            return lies_zahl(self._werte[nr])
        except ValueError:
            return np.nan

    def _fuege_ein(self, nr: int):
        """Neue Farbe zwischen dieser und der naechsten, Wert in der Mitte."""
        if nr + 1 < len(self._farben):
            self._farben.insert(nr + 1, _mitte(*self._farben[nr : nr + 2]))
        else:
            self._farben.append(self._farben[nr])
        wert = (self._zahl(nr) + self._zahl(nr + 1)) / 2
        self._werte.insert(nr + 1, _text(wert) if np.isfinite(wert) else "")
        self._baue()

    def _entferne(self, nr: int):
        del self._farben[nr], self._werte[nr]
        self._baue()

    def _kehre_um(self):
        self._farben.reverse()
        self._baue()

    def _verteilt(self, art: str) -> list[str]:
        von, bis = self._bereich() or (0.0, float(len(self._farben)))
        # Werte einer fliessenden Skala reichen bis an ihr Ende, Stufen haben eine Grenze mehr
        n = len(self._farben)
        if art == WERTE:
            schritt = (bis - von) / max(n - 1, 1)
            werte = von + schritt * np.arange(n + 1)
        else:
            werte = np.linspace(von, bis, n + 1)
        stellen = 1 - int(np.floor(np.log10(werte[1] - werte[0])))  # auf 1 bis 10 % der Stufe
        return [_text(np.round(w, max(stellen, 0))) for w in werte]

    def _verteile(self):
        self._werte = self._verteilt(self.art.currentData())
        self._baue()
