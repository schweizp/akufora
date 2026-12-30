# SPDX-License-Identifier: GPL-3.0-or-later
"""Grundriss eines Saals aus einem DXF-Plan uebernehmen: Umriss und Stirnwand waehlen."""

from dataclasses import replace

import numpy as np
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from akufora import planumriss
from akufora.geometrie import Raum
from akufora.import_dxf import Planzeichnung
from akufora.oberflaeche import bauen
from akufora.oberflaeche.dialoge import EINHEITEN, LISTE_MAX, _Dialog, _einheitswahl, zahlenfeld
from akufora.oberflaeche.farben import Textfeld
from akufora.oberflaeche.felder import Auswahl, Formular, px, setze_groesse, warnfarbe
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.planbild import Planbild, kleinster_um, wand_an
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.saalplan import Saalplan
from akufora.texte import zahlentext

ABWEICHUNG_M = 0.05  # kleinere Vorspruenge stoeren nur, akustisch zaehlen sie nicht
NACHGEZEICHNET = _t("Nachgezeichnet")
WAEHLEN = _t(
    "In den Saal klicken wählt seinen Umriss. Dann die Wand anklicken, an der die Bühne liegt: Sie "
    "wird zur Stirnwand. Das Mausrad vergrößert, Ziehen verschiebt den Plan."
)
KEIN_UMRISS = _t(
    "Hier gibt es keinen geschlossenen Umriss. „Umriss nachzeichnen“ geht immer: Ecken der Reihe "
    "nach anklicken."
)
ZEICHNEN = _t(
    "Ecken des Saals der Reihe nach anklicken, sie rasten an Linienenden ein. Die erste Ecke noch "
    "einmal anklicken (oder Eingabetaste) schließt den Umriss. Rücktaste nimmt eine Ecke zurück, "
    "Esc bricht ab."
)


class Plandialog(_Dialog):
    """Nach OK stehen in `plan` und `raum` der Saal; ersetzt: was er ersetzt, fuer den Hinweis.

    schichten: ihre Namen, siehe `Saalplan`.
    """

    def __init__(
        self,
        zeichnung: Planzeichnung,
        datei: str,
        hoehe_m: float = 6.0,
        einheit_m: float | None = None,
        ersetzt: str = "",
        eltern=None,
        schichten: tuple = bauen.SCHICHTEN,
    ):
        super().__init__(_t("Grundriss aus {datei}", datei=datei), eltern)
        self.plan: Saalplan | None = None
        self._schichten = schichten
        self.raum: Raum | None = None
        self._zeichnung = zeichnung
        self._gezeichnet: list[np.ndarray] = []
        self._umrisse: list[tuple[str, np.ndarray]] = []  # Layer und Ecken, der groesste zuerst
        self._nr: int | None = None  # gewaehlter Umriss
        self._baue(ersetzt)
        self._stelle_einheit(einheit_m or zeichnung.einheit_m)
        self.einheit.currentIndexChanged.connect(self._neue_einheit)
        self._neue_einheit()

    def _baue(self, ersetzt: str):
        linien = self._zeichnung.linien
        self.bild = Planbild(linien)
        self.bild.angeklickt.connect(self._klicke)
        self.bild.gezeichnet.connect(self._nimm_gezeichneten)
        self.bild.zeichnet_neu.connect(self._zeige)
        self.hinweis = Beschriftung(WAEHLEN, wordWrap=True)
        ganz = QPushButton(_t("Alles zeigen"), autoDefault=False)
        ganz.clicked.connect(self.bild.passe_ein)
        self.umriss, self.stirnwand = Auswahl(), Auswahl()
        self.umriss.setAccessibleName(_t("Umriss"))
        self.stirnwand.setAccessibleName(_t("Stirnwand"))
        self.umriss.currentIndexChanged.connect(lambda i: self._waehle(self.umriss.itemData(i)))
        self.stirnwand.currentIndexChanged.connect(
            lambda i: self._setze_stirnwand(self.stirnwand.itemData(i))
        )
        self.nachzeichnen = QPushButton(
            _t("Umriss nachzeichnen"), checkable=True, autoDefault=False
        )
        self.nachzeichnen.setToolTip(
            _t("Wenn die Wände im Plan keinen geschlossenen Umriss ergeben")
        )
        self.nachzeichnen.clicked.connect(
            lambda an: self.bild.beginne_zug() if an else self.bild.beende_zug()
        )
        self.einheit, self.einheitstext = _einheitswahl(), Beschriftung(wordWrap=True)
        self.genauigkeit = zahlenfeld(ABWEICHUNG_M, 0.01, 2, schritt=0.05, einheit="m")
        self.genauigkeit.setToolTip(
            _t("Kleinere Vorsprünge und Nischen fallen weg, Bogen bekommen weniger Ecken")
        )
        self.genauigkeit.valueChanged.connect(lambda _: self._waehle(self._nr))
        self.hoehe = zahlenfeld(6, *bauen.SAALMASS_M, schritt=0.5, einheit="m")
        self.hoehe.setToolTip(
            _t("Steht nicht im Plan. Dächer und schräge Decken danach im Fenster")
        )
        self.hoehe.valueChanged.connect(lambda _: self._zeige())
        self.layer = QListWidget()
        self.layer.setAccessibleName(_t("Layer des Plans"))
        for name in sorted(linien, key=str.casefold):
            eintrag = QListWidgetItem(name, self.layer)
            eintrag.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                             | Qt.ItemFlag.ItemIsSelectable)  # fmt: skip
            eintrag.setCheckState(Qt.CheckState.Checked)
        self.layer.itemChanged.connect(self._schalte_layer)
        self.stand = Textfeld()

        form = Formular()
        form.addRow(_t("Einheit"), self.einheit)
        form.addRow(self.einheitstext)
        form.addRow(_t("Umriss"), self.umriss)
        form.addRow("", self.nachzeichnen)
        form.addRow(_t("Stirnwand"), self.stirnwand)
        form.addRow(_t("Vereinfachen bis"), self.genauigkeit)
        form.addRow(_t("Höhe des Saals"), self.hoehe)
        rechts = QVBoxLayout()
        rechts.addLayout(form)
        rechts.addWidget(Beschriftung(_t("Layer im Bild")))
        rechts.addWidget(self.layer, 1)
        rechts.addWidget(self.stand)
        if ersetzt:
            rechts.addWidget(Beschriftung(ersetzt, wordWrap=True))
        links, fuss = QVBoxLayout(), QHBoxLayout()
        links.addWidget(self.bild, 1)
        fuss.addWidget(self.hinweis, 1)
        fuss.addWidget(ganz, alignment=Qt.AlignmentFlag.AlignTop)
        links.addLayout(fuss)
        spalten = QHBoxLayout()
        spalten.addLayout(links, 1)
        spalten.addLayout(rechts)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setText(_t("Übernehmen"))
        ganzes = QVBoxLayout(self)
        ganzes.addLayout(spalten, 1)
        ganzes.addWidget(self.knoepfe)
        for feld in (self.umriss, self.stirnwand, self.layer):
            feld.setMinimumWidth(px(self, 250))
            feld.setMaximumWidth(px(self, 320))
        self.stand.setMaximumWidth(px(self, 420))
        setze_groesse(self, 1050, 700)

    # Einheit

    def _stelle_einheit(self, einheit_m: float | None):
        if einheit_m is None:
            punkte = np.concatenate([z for n in self._zeichnung.linien.values() for z in n])
            weite = float(np.ptp(np.percentile(punkte, [1, 99], axis=0), axis=0).max())
            einheit_m = planumriss.rate_einheit_m(weite)
            self.einheitstext.setText(
                _t("Die Zeichnung nennt keine Einheit, diese ist geschätzt. Bitte die Maße prüfen.")
            )
        self.einheitstext.setVisible(bool(self.einheitstext.text()))
        nr = next((i for i, w in enumerate(EINHEITEN.values()) if np.isclose(w, einheit_m)), -1)
        if nr < 0:  # etwa Dezimeter
            self.einheit.addItem(zahlentext(f"{einheit_m:g} m"), einheit_m)
            nr = self.einheit.count() - 1
        self.einheit.setCurrentIndex(nr)

    @property
    def einheit_m(self) -> float:
        return self.einheit.currentData()

    def _neue_einheit(self):
        """Die Einheit entscheidet auch, welche Linienenden zusammengehoeren."""
        gefunden = self._zeichnung.grundrisse(self.einheit_m)
        alle = [(name, ecken) for name, zuege in gefunden.items() for ecken in zuege]
        self._umrisse = [(NACHGEZEICHNET, e) for e in self._gezeichnet]
        self._umrisse += sorted(alle, key=lambda u: -abs(planumriss.flaeche(u[1])))
        self._fuelle_umrisse()
        if self._gezeichnet:
            self._waehle(0)
        else:
            self._waehle(planumriss.rate_umriss(e * self.einheit_m for _, e in self._umrisse))

    # Umriss

    def _fuelle_umrisse(self):
        with QSignalBlocker(self.umriss):
            self.umriss.clear()
            for nr, (name, ecken) in enumerate(self._umrisse[:LISTE_MAX]):
                self.umriss.addItem(self._umrisstext(name, ecken), nr)
            self.umriss.setEnabled(bool(self._umrisse))
            self.umriss.setPlaceholderText(_t("keiner gefunden"))

    def _umrisstext(self, name: str, ecken: np.ndarray) -> str:
        inhalt = abs(planumriss.flaeche(ecken)) * self.einheit_m**2
        return f"{name}, {zahlentext(f'{inhalt:,.0f}')} m²"

    def _waehle(self, nr: int | None):
        """Waehlt einen Umriss; dieselbe Nummer rechnet ihn mit neuen Angaben."""
        alt, self._nr = self._nr, nr
        vorher = self._stirnmitte() if nr == alt else None
        self.bild.umriss = self.bild.stirnwand = None
        moegliche = []
        if nr is not None:
            with QSignalBlocker(self.umriss):
                if self.umriss.findData(nr) < 0:
                    self.umriss.addItem(self._umrisstext(*self._umrisse[nr]), nr)
                self.umriss.setCurrentIndex(self.umriss.findData(nr))
            ecken_m = self._umrisse[nr][1] * self.einheit_m
            ecken_m = planumriss.vereinfache(ecken_m, self.genauigkeit.value())
            self.bild.umriss = ecken_m / self.einheit_m
            if len(ecken_m) >= 3:
                moegliche = planumriss.stirnwaende(ecken_m)
                self.bild.stirnwand = planumriss.rate_stirnwand(ecken_m)
                if vorher is not None and moegliche:  # die gewaehlte bleibt
                    orte = self.bild.umriss
                    mitten = (orte + np.roll(orte, -1, axis=0))[moegliche] / 2
                    naechste = np.argmin(np.linalg.norm(mitten - vorher, axis=1))
                    self.bild.stirnwand = moegliche[int(naechste)]
        with QSignalBlocker(self.stirnwand):
            self.stirnwand.clear()
            for wand in moegliche:
                a, b = ecken_m[wand], ecken_m[(wand + 1) % len(ecken_m)]
                laenge = zahlentext(f"{np.linalg.norm(b - a):,.2f}")
                self.stirnwand.addItem(
                    _t("Wand {wand}, {laenge} m", wand=wand + 1, laenge=laenge), wand
                )
            self.stirnwand.setCurrentIndex(self.stirnwand.findData(self.bild.stirnwand))
            self.stirnwand.setEnabled(bool(moegliche))
        self._zeige()

    def _stirnmitte(self) -> np.ndarray | None:
        ecken, wand = self.bild.umriss, self.bild.stirnwand
        return None if wand is None else (ecken[wand] + ecken[(wand + 1) % len(ecken)]) / 2

    def _setze_stirnwand(self, wand: int):
        self.bild.stirnwand = wand
        with QSignalBlocker(self.stirnwand):
            self.stirnwand.setCurrentIndex(self.stirnwand.findData(wand))
        self._zeige()

    def _klicke(self, ort: np.ndarray, fang: float):
        if self.bild.umriss is not None:
            wand = wand_an(self.bild.umriss, ort, fang)
            if wand is not None:
                if self.stirnwand.findData(wand) >= 0:
                    self._setze_stirnwand(wand)
                else:
                    self.hinweis.setText(
                        _t(
                            "Diese Wand kann nicht die Stirnwand sein, der Saal reicht über sie "
                            "hinaus."
                        )
                    )
                return
        nummern = [
            i for i, (n, _) in enumerate(self._umrisse)
            if n in self.bild.sichtbar or n == NACHGEZEICHNET
        ]  # fmt: skip
        nr = kleinster_um([self._umrisse[i][1] for i in nummern], ort)
        if nr is None:
            self.hinweis.setText(KEIN_UMRISS)
        else:
            self._waehle(nummern[nr])

    def _nimm_gezeichneten(self, ecken: np.ndarray):
        if planumriss.flaeche(ecken) < 0:
            ecken = ecken[::-1]
        self._gezeichnet.insert(0, ecken)
        self._umrisse.insert(0, (NACHGEZEICHNET, ecken))
        self._nr = None
        self._fuelle_umrisse()
        self._waehle(0)

    def _schalte_layer(self, *_):
        eintraege = [self.layer.item(i) for i in range(self.layer.count())]
        an = Qt.CheckState.Checked
        self.bild.sichtbar = {e.text() for e in eintraege if e.checkState() == an}
        self.bild.update()

    # Ergebnis

    def _zeige(self):
        """Hinweis, Masse und ob sich der Umriss uebernehmen laesst."""
        zeichnet = self.bild.zug is not None
        self.nachzeichnen.setChecked(zeichnet)
        self.hinweis.setText(ZEICHNEN if zeichnet else WAEHLEN if self._umrisse else KEIN_UMRISS)
        self.plan, fehler = None, ""
        if self.bild.stirnwand is not None and not zeichnet:
            try:
                plan = planumriss.saalplan_aus(
                    self.bild.umriss * self.einheit_m, self.bild.stirnwand, self.hoehe.value()
                )
                self.plan = replace(plan, schichten=self._schichten)
            except ValueError as grund:
                fehler = f"{fehlertext(grund)}."
        self._melde(self._masse() if self.plan else fehler, bool(fehler))
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(self.plan is not None)
        self.bild.update()

    def _masse(self) -> str:
        plan = self.plan
        volumen = planumriss.flaeche(plan.grundriss_m) * plan.hoehe_m
        return _t(
            "{plan}\n{ecken_m} Ecken, Volumen {volumen} m³",
            plan=bauen.saaltext(plan),
            ecken_m=len(plan.ecken_m),
            volumen=zahlentext(f"{volumen:,.0f}"),
        )

    def _melde(self, text: str, warnt: bool = False):
        palette = self.palette()
        if warnt:
            palette.setColor(QPalette.ColorRole.WindowText, warnfarbe(palette))
        self.stand.setPalette(palette)
        self.stand.setText(text)

    def accept(self):
        if self.plan is None:
            return
        try:
            self.raum, _ = bauen.baue(self.plan, {})
        except ValueError as fehler:  # etwa zwei Waende, die sich fast beruehren
            self._melde(
                _t(
                    "{fehler}. Vielleicht hilft ein größerer Wert bei „Vereinfachen bis“.",
                    fehler=fehlertext(fehler),
                ),
                True,
            )
            return
        super().accept()
