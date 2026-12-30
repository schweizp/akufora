# SPDX-License-Identifier: GPL-3.0-or-later
"""Vorschlaege fuer Delays und Ausrichtung zeigen und uebernehmen, siehe `akufora.anlagenhilfe`."""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QTableWidgetItem,
    QVBoxLayout,
)

from akufora.anlagenhilfe import Abdeckung, Delayvorschlag
from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, Tafel, px, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf
from akufora.projekt import Projekt
from akufora.texte import zahlentext

NACH_MS = 10.0
ALLE_FLAECHEN = _t("Alle Publikumsflächen")
HOERPLAETZE = _t("Hörplätze")
BEZUG, ANPASSEN, LASSEN = _t("Bezug"), _t("Delay anpassen"), _t("unverändert")
GRENZEN = _t(
    "Gerechnet mit dem Direktschall von 1 bis 4 kHz, ohne Reflexionen. Der Vorschlag ist ein "
    "Anfang, er ersetzt das Einmessen und Hören im Saal nicht."
)


def klingende(projekt: Projekt) -> list[str]:
    """Lautsprecher und Gruppen, die nicht stumm sind."""
    aktive = projekt.aktive_quellen()
    gruppen = [g for g in projekt.gruppen if any(e in aktive for e in projekt._elemente(g))]
    return [*(n for n in projekt.quellen if n in aktive), *gruppen]


def _zahl(wert: float, stellen: int = 1) -> str:
    return zahlentext(f"{round(wert, stellen) + 0.0:.{stellen}f}")


class _Vorschlag(_Dialog):
    """Plaetze waehlen, Tabelle der Lautsprecher, Ergebnis darunter; rechnet bei jeder Eingabe neu.

    neue: Name -> geaenderter Lautsprecher, zum Uebernehmen.
    """

    KOEPFE: tuple[str, ...] = ()

    def __init__(self, titel: str, erklaerung: str, projekt: Projekt, namen, eltern=None):
        super().__init__(titel, eltern)
        self.projekt, self.namen, self.neue = projekt, list(namen), {}
        self.plaetze = Auswahl()
        if len(projekt.publikum) > 1:
            self.plaetze.addItem(ALLE_FLAECHEN, None)
        for name in projekt.publikum:
            self.plaetze.addItem(name, (name,))
        if projekt.punkte_m:
            self.plaetze.addItem(HOERPLAETZE, ())
        self.tafel = Tafel(len(self.namen), len(self.KOEPFE))
        self.tafel.setHorizontalHeaderLabels(self.KOEPFE)
        self.tafel.setAccessibleName(titel)
        self.tafel.verticalHeader().hide()
        self.tafel.setWordWrap(True)
        self.tafel.horizontalHeader().setStretchLastSection(True)
        self.stand = Beschriftung(wordWrap=True)
        self.angaben = Formular()
        self.angaben.addRow(_t("Plätze"), self.plaetze)
        spalte = QVBoxLayout(self)
        spalte.addWidget(Beschriftung(erklaerung, wordWrap=True))
        spalte.addLayout(self.angaben)
        spalte.addWidget(self.tafel, 1)
        spalte.addWidget(self.stand)
        spalte.addWidget(Beschriftung(GRENZEN, wordWrap=True))
        spalte.addWidget(self.knoepfe)
        self.ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(_t("Übernehmen"))
        setze_groesse(self, 780, 460)

    def _setze(self, zeile: int, spalte: int, text: str):
        feld = QTableWidgetItem(text)
        feld.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.tafel.setItem(zeile, spalte, feld)

    def rechne(self):
        self.neue = {}
        try:
            text = self._schlage_vor()
        except ValueError as fehler:
            text = fehlertext(fehler)
            self._leere()
        self.stand.setText(text)
        self._passe_spalten_an()
        self.tafel.resizeRowsToContents()
        self.ok.setEnabled(bool(self.neue))

    def _passe_spalten_an(self):
        """Mit Luft: Qt rechnet Haekchen und Auswahlfelder sonst zu knapp."""
        self.tafel.resizeColumnsToContents()
        for spalte in range(self.tafel.columnCount() - 1):
            felder = [self.tafel.cellWidget(z, spalte) for z in range(self.tafel.rowCount())]
            breite = max((f.sizeHint().width() for f in felder if f), default=0)
            breite = max(breite, self.tafel.columnWidth(spalte))
            self.tafel.setColumnWidth(spalte, breite + px(self, 14))

    def _schlage_vor(self) -> str:
        """Fuellt Tabelle und `neue`, Rueckgabe ist der Text darunter."""
        raise NotImplementedError

    def _leere(self):
        raise NotImplementedError


class Delays(_Vorschlag):
    KOEPFE = (
        _t("Lautsprecher"),
        _t("Aufgabe"),
        _t("Delay bisher"),
        _t("Vorschlag"),
        _t("Kommt nach dem Bezug an"),
    )

    def __init__(self, projekt: Projekt, eltern=None):
        super().__init__(
            _t("Delays vorschlagen"),
            _t("Bezug ist die Hauptanlage. Die Lautsprecher mit „Delay anpassen“ kommen danach "
            "an, so bleibt der Schall für die Zuhörer "
            "vorne."),
            projekt, klingende(projekt), eltern,
        )  # fmt: skip
        self.nach = zahlenfeld(NACH_MS, 0, 50, 1, 1, "ms")
        self.nach.setToolTip(_t("Üblich sind 5 bis 20 ms, bei 0 ms treffen alle gleichzeitig ein"))
        self.angaben.addRow(_t("Später als der Bezug um"), self.nach)
        objekte = {**projekt.quellen, **projekt.gruppen}
        self.objekte = {n: objekte[n] for n in self.namen}
        # Verzoegerte sind Stuetzen; ohne solche ist der erste Lautsprecher der Bezug
        kleinste = min((o.verzoegerung_s for o in self.objekte.values()), default=0.0)
        gleich = len({o.verzoegerung_s for o in self.objekte.values()}) == 1
        self.aufgaben: list[Auswahl] = []
        for i, (name, objekt) in enumerate(self.objekte.items()):
            wahl = Auswahl()
            wahl.addItems([BEZUG, ANPASSEN, LASSEN])
            wahl.setAccessibleName(_t("Aufgabe von {name}", name=name))
            bezug = i == 0 if gleich else objekt.verzoegerung_s == kleinste
            wahl.setCurrentText(BEZUG if bezug else ANPASSEN)
            wahl.currentIndexChanged.connect(self.rechne)
            self.aufgaben.append(wahl)
            self._setze(i, 0, name)
            self.tafel.setCellWidget(i, 1, wahl)
            self._setze(i, 2, f"{_zahl(1e3 * objekt.verzoegerung_s)} ms")
        self.plaetze.currentIndexChanged.connect(self.rechne)
        self.nach.valueChanged.connect(self.rechne)
        self.rechne()

    def _mit(self, aufgabe: str) -> list[str]:
        return [
            n for n, w in zip(self.namen, self.aufgaben, strict=True) if w.currentText() == aufgabe
        ]

    def _leere(self):
        for i in range(len(self.namen)):
            self._setze(i, 3, "")
            self._setze(i, 4, "")

    def _schlage_vor(self) -> str:
        self._leere()
        bezug, andere = self._mit(BEZUG), self._mit(ANPASSEN)
        if not bezug:
            return _t("Mindestens ein Lautsprecher muss „Bezug“ sein.")
        if not andere:
            return _t("Mindestens ein Lautsprecher braucht die Aufgabe „Delay anpassen“.")
        vorschlaege = warte_auf(
            self, _t("Delays werden berechnet"), self.projekt.schlage_delays_vor,
            bezug, andere, self.plaetze.currentData(), self.nach.value(),
        )  # fmt: skip
        for name, v in vorschlaege.items():
            zeile = self.namen.index(name)
            self._setze(zeile, 4, _wirkung(v))
            if v.delay_s is None:
                self._setze(zeile, 3, _t("keiner"))
                continue
            self._setze(zeile, 3, f"{_zahl(1e3 * v.delay_s)} ms")
            if abs(v.delay_s - self.objekte[name].verzoegerung_s) > 5e-5:
                self.neue[name] = replace(self.objekte[name], verzoegerung_s=v.delay_s)
        if self.neue:
            return ""
        return _t("Es gibt nichts zu ändern.")


def _wirkung(v: Delayvorschlag) -> str:
    if v.delay_s is None:
        return v.hinweis
    von, bis = (_zahl(1e3 * s) for s in (v.von_s, v.bis_s))
    plaetze = _t("{plaetze} Plätzen", plaetze=v.plaetze) if v.plaetze > 1 else _t("1 Platz")
    zeit = f"{von} ms" if von == bis else _t("{von} bis {bis} ms", von=von, bis=bis)
    text = _t("{zeit} an {plaetze}", zeit=zeit, plaetze=plaetze)
    return f"{text}. {v.hinweis}" if v.hinweis else text


class Ausrichtung(_Vorschlag):
    KOEPFE = (
        _t("Ausrichten"),
        _t("Azimut bisher"),
        _t("Vorschlag"),
        _t("Neigung bisher"),
        _t("Vorschlag"),
    )

    def __init__(self, projekt: Projekt, eltern=None):
        da = klingende(projekt)
        super().__init__(
            _t("Ausrichtung vorschlagen"),
            _t("Sucht für die angehakten Lautsprecher die Richtung, bei der der Pegel auf allen "
            "Plätzen möglichst gleich und dabei hoch ist. Orte und Pegel bleiben."),
            projekt, [n for n in projekt.quellen if n in da], eltern,
        )  # fmt: skip
        self._bleiben = [n for n in projekt.gruppen if n in da]
        for i, name in enumerate(self.namen):
            q = projekt.quellen[name]
            feld = QTableWidgetItem(name)
            feld.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
                          | Qt.ItemFlag.ItemIsSelectable)  # fmt: skip
            feld.setCheckState(Qt.CheckState.Checked)
            self.tafel.setItem(i, 0, feld)
            self._setze(i, 1, f"{_zahl(q.azimut_grad)}°")
            self._setze(i, 3, f"{_zahl(q.elevation_grad)}°")
        self.rechne()
        self.tafel.itemChanged.connect(lambda f: f.column() == 0 and self.rechne())
        self.plaetze.currentIndexChanged.connect(self.rechne)

    def _leere(self):
        for i in range(len(self.namen)):
            self._setze(i, 2, "")
            self._setze(i, 4, "")

    def _schlage_vor(self) -> str:
        self._leere()
        an = Qt.CheckState.Checked
        namen = [n for i, n in enumerate(self.namen) if self.tafel.item(i, 0).checkState() == an]
        if not namen:
            return _t("Mindestens einen Lautsprecher anhaken.")
        v = warte_auf(
            self, _t("Ausrichtung wird gesucht"), self.projekt.schlage_ausrichtung_vor,
            namen, self.plaetze.currentData(),
        )  # fmt: skip
        for name, q in v.quellen.items():
            zeile = self.namen.index(name)
            self._setze(zeile, 2, f"{_zahl(q.azimut_grad)}°")
            self._setze(zeile, 4, f"{_zahl(q.elevation_grad)}°")
            if q != self.projekt.quellen[name]:
                self.neue[name] = q
        if self.neue:
            text = _t(
                "Bisher: {vorher}\nMit dem Vorschlag: {nachher}",
                vorher=_abdeckung(v.vorher),
                nachher=_abdeckung(v.nachher),
            )
        else:
            text = _t(
                "Keine bessere Richtung gefunden. Bisher: {vorher}", vorher=_abdeckung(v.vorher)
            )
        if self._bleiben:
            text += _t(
                "\nLine-Arrays und Gruppen bleiben, wie sie sind, zählen aber mit: "
            ) + ", ".join(self._bleiben)
        return text


def _abdeckung(a: Abdeckung) -> str:
    return _t(
        "{spanne_db} dB Unterschied zwischen lauten und leisen Plätzen, im Mittel {mittel_db} dB",
        spanne_db=_zahl(a.spanne_db),
        mittel_db=_zahl(a.mittel_db),
    )
