# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog zum XLD-Import: Messdaten je Modell und Lage der Anlage im Raum."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.gruppe import LineArray
from akufora.import_xld import XldLautsprecher
from akufora.oberflaeche import bearbeiten
from akufora.oberflaeche.dialoge import _Dialog, frage_box, kurzliste, zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, Ganzzahlfeld, Tafel, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.texte import zahlentext

AUSLASSEN = _t("nicht importieren")
AUS_MESSDATEN = 0.0  # Wert des Pegelfelds, wenn die Messdaten den Pegel bestimmen
VORGABE_DBA = 94 + bearbeiten.SUMME_DB  # nur ein Platzhalter
KOEPFE = [
    _t("Modell in der Datei"),
    _t("Anzahl"),
    _t("Messdaten"),
    "",
    _t("Maximalpegel in 1 m"),
    _t("Elemente"),
    _t("Höhe je Element"),
]


class Anlagenangaben(_Dialog):
    """lies: Lautsprecher der Datei bei gegebenem Ursprung und gegebener Drehung.

    importiere_box: fragt nach einer Messdatei fuer ein Modell und liefert die Kennung in der
        Benutzerdatenbank oder None.
    """

    def __init__(
        self,
        datei: str,
        lies: Callable[..., list[XldLautsprecher]],
        projekt: Projekt,
        importiere_box: Callable[[str], str | None],
        eltern=None,
    ):
        super().__init__(_t("{name} importieren", name=Path(datei).name), eltern)
        self._lies, self._projekt, self._importiere_box = lies, projekt, importiere_box
        self._typen: dict[str, object] = {}
        modelle = [e.modell for e in lies()]
        self.modelle = list(dict.fromkeys(modelle))
        self.tafel = Tafel(len(self.modelle), len(KOEPFE))
        self.tafel.setAccessibleName(_t("Lautsprecher der Datei"))
        self.tafel.setHorizontalHeaderLabels(KOEPFE)
        self.tafel.verticalHeader().hide()
        self.tafel.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tafel.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.typ, self.pegel, self.elemente, self.hoehe = [], [], [], []
        for zeile, modell in enumerate(self.modelle):
            self.tafel.setItem(zeile, 0, QTableWidgetItem(modell))
            self.tafel.setItem(zeile, 1, QTableWidgetItem(str(modelle.count(modell))))
            knoepfe = QWidget()
            reihe = QHBoxLayout(knoepfe)
            reihe.setContentsMargins(0, 0, 0, 0)
            for text, hinweis, ziel in (
                (
                    _t("Datenbank …"),
                    _t("Unter allen importierten Lautsprechern suchen"),
                    self._waehle_box,
                ),
                (_t("Datei …"), _t("Messdaten aus SOFA oder CSV importieren"), self._hole_box),
            ):
                knopf = QPushButton(text)
                knopf.setToolTip(klar(hinweis))
                knopf.setAccessibleName(f"{hinweis}: {modell}")
                knopf.setAutoDefault(False)
                knopf.clicked.connect(lambda _=False, z=zeile, ziel=ziel: ziel(z))
                reihe.addWidget(knopf)
            pegel = zahlenfeld(VORGABE_DBA, AUS_MESSDATEN, 200, stellen=1, schritt=1,
                               einheit="dB(A)")  # fmt: skip
            pegel.setToolTip(bearbeiten.PEGELHINWEIS)
            pegel.setSpecialValueText(_t("aus Messdaten"))
            felder = (
                Auswahl(), knoepfe, pegel, Ganzzahlfeld(minimum=1, maximum=64),
                zahlenfeld(0.28, 0.05, 3, stellen=3, schritt=0.01, einheit="m"),
            )  # fmt: skip
            for spalte, feld in enumerate(felder, 2):
                feld.setAccessibleName(f"{KOEPFE[spalte] or _t('Messdaten importieren')}: {modell}")
                self.tafel.setCellWidget(zeile, spalte, feld)
            self.typ.append(felder[0])
            self.pegel.append(pegel)
            self.elemente.append(felder[3])
            self.hoehe.append(felder[4])
            felder[0].currentIndexChanged.connect(self._zeige)
            felder[3].valueChanged.connect(self._zeige)
        kopf = self.tafel.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        self.ursprung = [zahlenfeld(0, -10_000, 10_000, einheit="m") for _ in range(3)]
        self.drehung = zahlenfeld(0, -360, 360, stellen=1, schritt=5, einheit="°")
        reihe = QHBoxLayout()
        for feld, achse in zip(self.ursprung, "xyz", strict=True):
            feld.setPrefix(f"{achse}  ")
            feld.setAccessibleName(_t("Nullpunkt {achse}", achse=achse))
            reihe.addWidget(feld)
        for feld in (*self.ursprung, self.drehung):
            feld.valueChanged.connect(self._zeige)
        self.lage = Beschriftung(wordWrap=True)
        self.ersetzen = QCheckBox()
        self.ersetzen.toggled.connect(self._zeige)
        form = Formular()
        form.addRow(_t("Dieser Punkt der Datei wird zum Nullpunkt"), reihe)
        form.addRow(_t("Drehung gegen den Uhrzeigersinn"), self.drehung)
        form.addRow(_t("Lage"), self.lage)
        spalte = QVBoxLayout(self)
        hinweis = _t(
            "XLD nennt Ort, Ausrichtung, Delay, Gain und EQ jeder Box, aber keine Messdaten. "
            "Bitte je Modell angeben, womit gerechnet wird. Bei Line-Arrays steht nur ein Eintrag "
            "in der Datei: Zahl und Höhe der Elemente hier eintragen, die Winkel danach in den "
            "Eigenschaften."
        )
        spalte.addWidget(Beschriftung(hinweis, wordWrap=True))
        spalte.addWidget(self.tafel, 1)
        spalte.addLayout(form)
        spalte.addWidget(self.ersetzen)
        spalte.addWidget(self.knoepfe)
        setze_groesse(self, 960, 480)
        self._lade_typen()
        for typ, modell in zip(self.typ, self.modelle, strict=True):
            _setze(typ, bearbeiten.passender_typ(modell, self._typen))
        self._zeige()

    def _lade_typen(self):
        """Fuellt die Auswahl der Messdaten neu, die gewaehlten bleiben."""
        arrays = {
            _t("wie „{name}“", name=name): g for name, g in self._projekt.gruppen.items()
            if isinstance(g, LineArray)
        }  # fmt: skip
        self._typen = {**bearbeiten.boxtypen(), **arrays, AUSLASSEN: None}
        for wahl in self.typ:
            alt = wahl.currentText()
            wahl.blockSignals(True)
            wahl.clear()
            wahl.addItems(list(kurzliste(self._typen)))
            if alt in self._typen:
                _setze(wahl, alt)
            wahl.blockSignals(False)

    def _hole_box(self, zeile: int):
        kennung = self._importiere_box(self.modelle[zeile])
        if kennung is None:
            return
        self._lade_typen()
        self._setze_box(zeile, kennung)

    def _waehle_box(self, zeile: int):
        """Aus der Datenbank; dort lassen sich auch neue Lautsprecher importieren."""
        if (kennung := frage_box(self)) is not None:
            self._lade_typen()
            self._setze_box(zeile, kennung)

    def _setze_box(self, zeile: int, kennung: str):
        _setze(self.typ[zeile], next(t for t, k in self._typen.items() if k == kennung))
        self._zeige()

    def angaben(self) -> dict:
        """ursprung_m und drehung_grad fuer `lies_xld`."""
        return {
            "ursprung_m": tuple(feld.value() for feld in self.ursprung),
            "drehung_grad": self.drehung.value(),
        }

    def boxen(self) -> dict[str, object]:
        """Vorlage je Modell fuer `lade_xld`."""
        return {
            modell: bearbeiten.xld_vorlage(
                self._typen[self.typ[z].currentText()],
                self.pegel[z].value() - bearbeiten.SUMME_DB,
                self.elemente[z].value(),
                self.hoehe[z].value(),
            )
            for z, modell in enumerate(self.modelle)
        }

    def _zeige(self, *_):
        """Welche Felder gelten, wo die Anlage steht und ob sich so importieren laesst."""
        arrays, dabei = set(), set()
        for z, modell in enumerate(self.modelle):
            text = self.typ[z].currentText()
            typ, einfach = self._typen[text], text in bearbeiten.EINFACH
            fertig = typ is None or isinstance(typ, LineArray)
            if einfach != self.pegel[z].isEnabled() or not einfach:
                self.pegel[z].setValue(VORGABE_DBA if einfach else AUS_MESSDATEN)
            self.pegel[z].setEnabled(einfach)
            self.elemente[z].setEnabled(not fertig)
            array = not fertig and self.elemente[z].value() > 1
            self.hoehe[z].setEnabled(array)
            if typ is not None:
                dabei.add(modell)
            if array or isinstance(typ, LineArray):
                arrays.add(modell)
        anlage = [e for e in self._lies(**self.angaben()) if e.modell in dabei]
        gekippt = [e.name for e in anlage if e.modell in arrays and e.rollen_grad]
        vergeben = {*self._projekt.quellen, *self._projekt.gruppen}
        doppelt = [e.name for e in anlage if e.name in vergeben]
        self.ersetzen.setVisible(bool(doppelt))
        self.ersetzen.setText(
            _t("Im Projekt schon vorhandene ersetzen: {doppelt}", doppelt=_liste(doppelt))
        )
        text = lagetext(anlage, self._projekt)
        if gekippt:
            text += _t(
                "\nLine-Arrays lassen sich nicht seitlich kippen: {gekippt}",
                gekippt=_liste(gekippt),
            )
        self.lage.setText(text)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            bool(anlage) and not gekippt and (not doppelt or self.ersetzen.isChecked())
        )


def _setze(wahl: Auswahl, text: str):
    if wahl.findText(text) < 0:  # eine grosse Datenbank steht nicht in der Liste
        wahl.addItem(text)
    wahl.setCurrentText(text)


def lagetext(anlage: list[XldLautsprecher], projekt: Projekt) -> str:
    """Ausdehnung der Anlage und des Raums, dazu die Lautsprecher ausserhalb."""
    if not anlage:
        return _t("Kein Lautsprecher zum Importieren gewählt.")
    orte = np.array([e.position_m for e in anlage])
    text = _t("Anlage: {orte}", orte=_ausdehnung(orte))
    if projekt.raum is None:
        return text
    text += _t(
        "\nRaum: {wert}",
        wert=_ausdehnung(np.concatenate([f.ecken_m for f in projekt.raum.flaechen])),
    )
    innen = projekt.raum.enthaelt(orte)
    if innen.all():
        return _t(
            "{text}\nAlle {anlage} Lautsprecher liegen im Raum.", text=text, anlage=len(anlage)
        )
    aussen = [e.name for e, drin in zip(anlage, innen, strict=True) if not drin]
    return _t(
        "{text}\nAußerhalb des Raums ({aussen} von {anlage}): {aussen2}",
        text=text,
        aussen=len(aussen),
        anlage=len(anlage),
        aussen2=_liste(aussen),
    )


def _ausdehnung(orte_m: np.ndarray) -> str:
    grenzen = zip("xyz", orte_m.min(axis=0), orte_m.max(axis=0), strict=True)
    return (
        ", ".join(
            _t(
                "{achse} {a} bis {b}",
                achse=achse,
                a=zahlentext(f"{a:.1f}"),
                b=zahlentext(f"{b:.1f}"),
            )
            for achse, a, b in grenzen
        )
        + " m"
    )


def _liste(namen: list[str], hoechstens: int = 6) -> str:
    mehr = (
        _t(" und {namen} weitere", namen=len(namen) - hoechstens) if len(namen) > hoechstens else ""
    )
    return ", ".join(namen[:hoechstens]) + mehr
