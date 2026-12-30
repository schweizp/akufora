# SPDX-License-Identifier: GPL-3.0-or-later
"""Besetzung einer Publikumsflaeche: Auswahl, Nachfrage beim Anlegen, Hinweis auf blanken Boden."""

from PySide6.QtWidgets import QRadioButton, QVBoxLayout

from akufora.benutzerdatenbank import Benutzerdatenbank
from akufora.geometrie import Material, Raum
from akufora.materialien import KATEGORIE_PUBLIKUM
from akufora.oberflaeche.bearbeiten import boden_unter, mittelwert, schichten
from akufora.oberflaeche.dialoge import Materialwahl, _Dialog
from akufora.oberflaeche.felder import px
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.publikum import Publikumsflaeche
from akufora.texte import zahlentext

#: Dasselbe Gestuehl mit und ohne Personen, damit sich beide Zustaende vergleichen lassen
STUHLREIHEN = {"ptb-456": _t("Besetzte Stuhlreihen"), "ptb-457": _t("Leere Stuhlreihen")}
WIE_BODEN, ANDERES = "", "anderes"
HARTER_BODEN = 0.3  # darunter sitzt auf dem Boden wohl niemand


def alphatext(material: Material) -> str:
    return f"α = {zahlentext(f'{mittelwert(material.absorptionsgrad):.2f}')}"


def bodentext(raum: Raum | None, flaeche: Publikumsflaeche) -> str:
    stoffe = schichten(raum)
    return ", ".join(f"{n} ({alphatext(stoffe[n].material)})" for n in boden_unter(raum, flaeche))


def kennung(material: Material | None) -> str:
    """Welche Auswahl zum Material gehoert."""
    if material is None:
        return WIE_BODEN
    eintrag = material.eintrag
    return eintrag.kennung if eintrag and eintrag.kennung in STUHLREIHEN else ANDERES


def auf_blankem_boden(raum: Raum | None, flaeche: Publikumsflaeche) -> bool:
    """Ob weder die Flaeche noch der Boden darunter Stuehle oder Publikum enthaelt."""
    if flaeche.material is not None or not (boden := boden_unter(raum, flaeche)):
        return False
    stoff = schichten(raum)[boden[0]].material
    bestuhlt = stoff.eintrag is not None and stoff.eintrag.kategorie == KATEGORIE_PUBLIKUM
    return not bestuhlt and mittelwert(stoff.absorptionsgrad) < HARTER_BODEN


def blanke(projekt: Projekt) -> list[str]:
    return [n for n, f in projekt.publikum.items() if auf_blankem_boden(projekt.raum, f)]


def frage_material(wahl: str, name: str, eltern) -> Material | None:
    """Material zur Auswahl; bei `ANDERES` aus der Datenbank, dort None nach Abbrechen."""
    if wahl != ANDERES:
        return Benutzerdatenbank().alle_materialien()[wahl].material()
    dialog = Materialwahl(name, eltern)
    return dialog.eintrag.material() if dialog.exec() and dialog.eintrag else None


class Besetzungsdialog(_Dialog):
    """Fragt beim Anlegen, womit im Umriss gerechnet wird."""

    def __init__(self, boden: str, eltern=None):
        super().__init__(_t("Besetzung der Publikumsfläche"), eltern)
        aufbau = QVBoxLayout(self)
        aufbau.setSpacing(px(self, 8))
        text = _t(
            "Stühle und Publikum schlucken viel mehr Schall als ein blanker Boden. "
            "Womit soll Akufora in dieser Fläche rechnen?"
        )
        aufbau.addWidget(Beschriftung(text, wordWrap=True))
        texte = {
            **STUHLREIHEN,
            ANDERES: _t("Anderes Material aus der Datenbank …"),
            WIE_BODEN: _t("Wie der Boden darunter: {boden}", boden=boden),
        }
        self.wahlen = {k: QRadioButton(text) for k, text in texte.items()}
        for knopf in self.wahlen.values():
            aufbau.addWidget(knopf)
        next(iter(self.wahlen.values())).setChecked(True)
        aufbau.addWidget(
            Beschriftung(
                _t("Später änderbar unter Eigenschaften, je Variante eigens."), wordWrap=True
            )
        )
        aufbau.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 420))

    @property
    def wahl(self) -> str:
        return next(k for k, knopf in self.wahlen.items() if knopf.isChecked())


def frage_besetzung(
    raum: Raum | None, flaeche: Publikumsflaeche, eltern
) -> tuple[bool, Material | None]:
    """Ob die Flaeche angelegt werden soll und mit welchem Material.

    Fragt nur bei blankem Boden; auf Stuehlen und Publikum gilt deren Schicht.
    """
    if not auf_blankem_boden(raum, flaeche):
        return True, None
    dialog = Besetzungsdialog(bodentext(raum, flaeche), eltern)
    while dialog.exec():
        if dialog.wahl == WIE_BODEN:
            return True, None
        if (material := frage_material(dialog.wahl, _t("Publikumsfläche"), eltern)) is not None:
            return True, material
    return False, None
