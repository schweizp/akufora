# SPDX-License-Identifier: GPL-3.0-or-later
"""Saal aus Massen und Teilen bauen, mit Grundriss und Laengsschnitt daneben."""

import warnings
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from akufora.geometrie import Raum
from akufora.oberflaeche.bearbeiten import platzhalter, schichten
from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.farben import Textfeld
from akufora.oberflaeche.felder import Auswahl, nebenfarbe, px, setze_groesse, warnfarbe
from akufora.oberflaeche.meldungen import fehlertext
from akufora.saalplan import DACHFORMEN, Saalplan
from akufora.texte import zahlentext

ARTEN = {
    "buehne": ("Bühne", "Podest im Saal"),
    "buehnenhaus": ("Bühnenhaus", "Raum hinter einem Portal in der Stirnwand"),
    "rang": ("Rang", "Freie Platte an Rückwand oder Seite, waagrecht oder ansteigend"),
    "tribuene": ("Tribüne", "Ansteigender Boden, ohne einzelne Stufen"),
    "stuetze": ("Stütze", "Vom Boden bis zur Decke"),
    "wandfeld": ("Feld auf einer Wand", "Anderes Material: Vorhang, Fenster, Tür"),
    "bodenfeld": ("Feld auf dem Boden", "Anderes Material: Bestuhlung, Teppich"),
}
KURZNAMEN = {"wandfeld": "Vorhang", "bodenfeld": "Bestuhlung"}
DAECHER = {
    "": "Eben",
    "sattel": "Satteldach, First längs",
    "sattel_quer": "Satteldach, First quer",
    "pult_hinten": "Schräg, steigt nach hinten",
    "pult_vorn": "Schräg, steigt nach vorn",
}
assert set(DAECHER) == {"", *DACHFORMEN}
SEITEN = {"vorn": "Stirnwand", "hinten": "Rückwand", "links": "Links", "rechts": "Rechts"}
# Feld -> Beschriftung, kleinster und groesster Wert in m
MASSE = {
    "abstand_m": ("Abstand von der Stirnwand", 0, 200),
    "versatz_m": ("Aus der Mitte nach rechts", -100, 100),
    "laenge_m": ("Tiefe", 0.1, 200),
    "breite_m": ("Breite", 0.1, 200),
    "hoehe_m": ("Höhe", 0.05, 60),
    "portalbreite_m": ("Breite des Portals", 0.5, 100),
    "portalhoehe_m": ("Höhe des Portals", 0.5, 60),
    "boden_m": ("Boden liegt auf", 0, 10),
    "vorn_m": ("Oberkante vorn", 0, 60),
    "hinten_m": ("Oberkante hinten", 0, 60),
    "dicke_m": ("Dicke der Platte", 0.05, 5),
    "bruestung_m": ("Höhe der Brüstung", 0, 3),
    "staerke_m": ("Stärke", 0.1, 5),
    "unten_m": ("Unterkante", 0, 60),
}
RECHNE_NACH_MS = 150


class Saalbild(QWidget):
    """Grundriss und Laengsschnitt im selben Massstab; das gewaehlte Teil faellt auf."""

    def __init__(self):
        super().__init__()
        self.plan, self.gewaehlt = Saalplan(), -1
        self.setMinimumSize(px(self, 320), px(self, 300))
        self.setAccessibleName("Grundriss und Längsschnitt")

    def sizeHint(self) -> QSize:
        return QSize(px(self, 520), px(self, 520))

    def zeige(self, plan: Saalplan, gewaehlt: int):
        self.plan, self.gewaehlt = plan, gewaehlt
        self.update()

    def _umrisse(self) -> list[tuple[int, np.ndarray, np.ndarray]]:
        """Nummer, Grundriss und Aufriss der Teile, die sich zeichnen lassen."""
        umrisse = []
        for nr, teil in enumerate(self.plan.teile):
            try:
                umrisse.append((nr, self.plan.umriss_m(teil), self.plan.aufriss_m(teil)))
            except ValueError:  # steht als Meldung unter dem Bild
                continue
        return umrisse

    def _decke_m(self) -> np.ndarray:
        """Deckenlinie im Schnitt durch die Saalmitte."""
        p = self.plan
        tief, hoch, x = p.hoehe_m, max(p.first_m, p.hoehe_m), p.laenge_m
        return np.array({
            "": [(0, tief), (x, tief)], "sattel": [(0, hoch), (x, hoch)],
            "sattel_quer": [(0, tief), (x / 2, hoch), (x, tief)],
            "pult_hinten": [(0, tief), (x, hoch)], "pult_vorn": [(0, hoch), (x, tief)],
        }[p.dach], dtype=float)  # fmt: skip

    def paintEvent(self, _ereignis):
        umrisse, saal, decke = self._umrisse(), self.plan.grundriss_m, self._decke_m()
        schnitt = np.vstack([[(0, 0)], decke, [(self.plan.laenge_m, 0)]])
        plaene = np.vstack([saal, *(u for _, u, _ in umrisse)])
        risse = np.vstack([schnitt, *(a for _, _, a in umrisse)])
        zeile = self.fontMetrics().height()
        rand = zeile
        x0, x1 = plaene[:, 0].min(), plaene[:, 0].max()
        y0, y1 = plaene[:, 1].min(), plaene[:, 1].max()
        z0, z1 = risse[:, 1].min(), risse[:, 1].max()
        frei_b, frei_h = self.width() - 2 * rand, self.height() - 2 * rand - 4 * zeile
        if min(frei_b, frei_h) <= 0:
            return
        s = min(frei_b / (x1 - x0), frei_h / (y1 - y0 + z1 - z0))
        links = (self.width() - s * (x1 - x0)) / 2 - s * x0
        oben = rand + 1.5 * zeile - s * y0
        unten = rand + 3.5 * zeile + s * (y1 - y0) + s * z1

        def grund(punkte):
            return QPolygonF([QPointF(links + s * x, oben + s * y) for x, y in punkte])

        def riss(punkte):
            return QPolygonF([QPointF(links + s * x, unten - s * z) for x, z in punkte])

        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        maler.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        text, grau = palette.color(QPalette.ColorRole.Text), nebenfarbe(palette)
        betont = palette.color(QPalette.ColorRole.Highlight)
        maler.setPen(grau)
        p = self.plan
        laenge, breite = (zahlentext(f"{w:g}") for w in (p.laenge_m, p.breite_m))
        maler.drawText(QPointF(rand, rand + zeile / 2),
                       f"Grundriss, {laenge} × {breite} m, Stirnwand links im Bild")  # fmt: skip
        maler.drawText(QPointF(rand, unten - s * z1 - zeile / 2), "Längsschnitt von der Seite")
        maler.setPen(QPen(text, 2))
        maler.drawPolygon(grund(saal))
        maler.drawPolygon(riss(schnitt))
        for nr, umriss, aufriss in sorted(umrisse, key=lambda u: u[0] == self.gewaehlt):
            farbe = QColor(betont if nr == self.gewaehlt else grau)
            maler.setPen(QPen(farbe, 3 if nr == self.gewaehlt else 1.5))
            farbe.setAlpha(70)
            maler.setBrush(farbe)
            for form in (grund(umriss), riss(aufriss)):
                maler.drawPolygon(form)
            if p.teile[nr].art == "buehnenhaus":  # Durchbruch in der Stirnwand
                for form, bild in zip(p.portal_m(p.teile[nr]), (grund, riss), strict=True):
                    maler.drawPolygon(bild(form))
            maler.setPen(text)
            mitte = grund(umriss).boundingRect().center()
            feld = QRectF(mitte.x() - 100, mitte.y() - zeile, 200, 2 * zeile)
            if nr == self.gewaehlt or s * np.ptp(umriss, axis=0).min() > zeile:
                maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, p.teile[nr].name)


class Saaldialog(_Dialog):
    """Nach OK stehen Plan und Raum in `plan` und `raum`; die Materialien sind Platzhalter."""

    def __init__(self, plan: Saalplan | None = None, eltern=None):
        super().__init__("Saal ändern" if plan else "Saal bauen", eltern)
        self.plan, self.raum = plan or Saalplan(), None
        self._felder: dict = {}
        self.bild = Saalbild()
        self.laenge, self.breite, self.hinten, self.hoehe, self.first = (
            zahlenfeld(w, 1, 200, schritt=0.5, einheit="m") for w in (20, 12, 12, 6, 8)
        )
        self.trapez = QCheckBox("Hinten anders breit als vorn")
        self.dach = Auswahl()
        for kennung, text in DAECHER.items():
            self.dach.addItem(text, kennung)
        self.dach.setAccessibleName("Decke")
        self._form = form = QFormLayout()
        form.addRow("Länge", self.laenge)
        form.addRow("Breite", self.breite)
        form.addRow(self.trapez)
        form.addRow("Breite hinten", self.hinten)
        form.addRow("Decke", self.dach)
        form.addRow("Höhe", self.hoehe)
        form.addRow("Höchste Stelle", self.first)

        self.liste = QListWidget()
        self.liste.setAccessibleName("Teile des Saals")
        self.liste.setMinimumHeight(px(self, 90))
        self.dazu = QPushButton("Teil hinzufügen")
        self._menue = QMenu(self)
        for art, (text, erklaerung) in ARTEN.items():
            aktion = self._menue.addAction(f"{text}: {erklaerung}")
            aktion.triggered.connect(lambda _=False, a=art: self.fuege_ein(a))
        self.dazu.setMenu(self._menue)
        self.weg = QPushButton("Teil löschen")
        self.neu = QPushButton("Neu beginnen")
        self.neu.setToolTip("Setzt alle Maße zurück und entfernt alle Teile")
        for knopf in (self.dazu, self.weg, self.neu):
            knopf.setAutoDefault(False)
        knoepfe = QHBoxLayout()
        knoepfe.addWidget(self.dazu)
        knoepfe.addWidget(self.weg)
        self._teilbereich = QScrollArea(widgetResizable=True, frameShape=QScrollArea.Shape.NoFrame)
        self._teilbereich.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        links = QVBoxLayout()
        links.addLayout(form)
        links.addWidget(QLabel("Teile"))
        links.addWidget(self.liste, 1)
        links.addLayout(knoepfe)
        links.addWidget(self._teilbereich, 2)
        self.stand = Textfeld()
        rechts = QVBoxLayout()
        rechts.addWidget(self.bild, 1)
        rechts.addWidget(self.stand)
        oben = QHBoxLayout()
        oben.addLayout(links)
        oben.addLayout(rechts, 1)
        unten = QHBoxLayout()
        unten.addWidget(self.neu)
        unten.addWidget(self.knoepfe, 1)
        spalte = QVBoxLayout(self)
        spalte.addLayout(oben, 1)
        spalte.addLayout(unten)

        self._takt = QTimer(self, singleShot=True, interval=RECHNE_NACH_MS)
        self._takt.timeout.connect(self.baue)
        for feld in (self.laenge, self.breite, self.hinten, self.hoehe, self.first):
            feld.valueChanged.connect(self._lies_masse)
        self.trapez.toggled.connect(self._schalte_trapez)
        self.dach.currentIndexChanged.connect(self._schalte_dach)
        self.liste.currentRowChanged.connect(self._zeige_teil)
        self.weg.clicked.connect(self.loesche)
        self.neu.clicked.connect(lambda: self._setze(Saalplan()))
        setze_groesse(self, 960, 720)
        self._setze(self.plan)

    def _setze(self, plan: Saalplan):
        self.plan = plan
        werte = {
            self.laenge: plan.laenge_m, self.breite: plan.breite_m, self.hoehe: plan.hoehe_m,
            self.hinten: plan.breite_hinten_m or plan.breite_m, self.first: plan.first_m,
        }  # fmt: skip
        for feld, wert in werte.items():
            with QSignalBlocker(feld):
                feld.setValue(wert)
        with QSignalBlocker(self.trapez), QSignalBlocker(self.dach):
            self.trapez.setChecked(plan.breite_hinten_m is not None)
            self.dach.setCurrentIndex(self.dach.findData(plan.dach))
        self._zeige_zeilen()
        with QSignalBlocker(self.liste):
            self.liste.clear()
            self.liste.addItems([t.name for t in plan.teile])
            self.liste.setCurrentRow(0 if plan.teile else -1)
        self._zeige_teil()
        self.baue()

    def _zeige_zeilen(self):
        self._form.setRowVisible(self.hinten, self.trapez.isChecked())
        self._form.setRowVisible(self.first, bool(self.dach.currentData()))
        text = "Niedrigste Stelle" if self.dach.currentData() else "Höhe"
        self._form.labelForField(self.hoehe).setText(text)

    def _schalte_trapez(self):
        with QSignalBlocker(self.hinten):
            self.hinten.setValue(self.breite.value())
        self._lies_masse()

    def _schalte_dach(self):
        if self.dach.currentData() and self.first.value() <= self.hoehe.value():
            with QSignalBlocker(self.first):
                self.first.setValue(self.hoehe.value() + 2)
        self._lies_masse()

    def _lies_masse(self):
        self._zeige_zeilen()
        self._aendere(
            laenge_m=self.laenge.value(), breite_m=self.breite.value(),
            hoehe_m=self.hoehe.value(), first_m=self.first.value(),
            dach=self.dach.currentData(),
            breite_hinten_m=self.hinten.value() if self.trapez.isChecked() else None,
        )  # fmt: skip

    def _aendere(self, **angaben):
        self.plan = replace(self.plan, **angaben)
        self._takt.start()
        self.bild.zeige(self.plan, self.liste.currentRow())

    # Teile

    def fuege_ein(self, art: str):
        name = grund = KURZNAMEN.get(art, ARTEN[art][0])
        vorhanden, nr = {t.name.casefold() for t in self.plan.teile}, 1
        while name.casefold() in vorhanden:
            nr += 1
            name = f"{grund} {nr}"
        self._aendere(teile=(*self.plan.teile, self.plan.neues_teil(art, name)))
        self.liste.addItem(name)
        self.liste.setCurrentRow(self.liste.count() - 1)

    def loesche(self):
        nr = self.liste.currentRow()
        if nr < 0:
            return
        teile = list(self.plan.teile)
        del teile[nr]
        with QSignalBlocker(self.liste):
            self.liste.takeItem(nr)
        self._aendere(teile=tuple(teile))
        self._zeige_teil()

    def _zeige_teil(self, *_):
        """Felder des gewaehlten Teils."""
        nr = self.liste.currentRow()
        self.weg.setEnabled(nr >= 0)
        self.bild.zeige(self.plan, nr)
        inhalt, self._felder = QWidget(), {}
        form = QFormLayout(inhalt)
        form.setContentsMargins(0, 0, 0, 0)
        if nr < 0:
            hinweis = "Bühne, Rang, Stützen und Felder mit anderem Material kommen hier dazu."
            form.addRow(QLabel(hinweis, wordWrap=True))
            self._teilbereich.setWidget(inhalt)
            return
        teil = self.plan.teile[nr]
        name = QLineEdit(teil.name)
        name.setToolTip("So heißt später die Schicht, der ein Material zugewiesen wird")
        name.textChanged.connect(lambda text: self._setze_teil(name=text))
        form.addRow("Name", name)
        self._felder["name"] = name
        for schluessel, wert in teil.masse.items():
            if schluessel == "seite":
                feld = Auswahl()
                for kennung, text in SEITEN.items():
                    if teil.art == "wandfeld" or kennung != "vorn":
                        feld.addItem(text, kennung)
                feld.setCurrentIndex(feld.findData(wert))
                feld.currentIndexChanged.connect(
                    lambda _, f=feld: (self._setze_mass("seite", f.currentData()),
                                       self._beschrifte(form))
                )  # fmt: skip
                form.addRow("Wand", feld)
            elif schluessel == "rund":
                feld = QCheckBox("Rund")
                feld.setChecked(wert)
                feld.toggled.connect(lambda an: self._setze_mass("rund", an))
                form.addRow(feld)
            else:
                text, von, bis = MASSE[schluessel]
                feld = zahlenfeld(wert, von, bis, schritt=0.5 if bis > 60 else 0.1, einheit="m")
                feld.valueChanged.connect(lambda w, s=schluessel: self._setze_mass(s, w))
                form.addRow(text, feld)
            self._felder[schluessel] = feld
        self._beschrifte(form)
        self._teilbereich.setWidget(inhalt)

    def _beschrifte(self, form: QFormLayout):
        """Was ein Feld bedeutet, haengt an Art und Wand."""
        teil = self.plan.teile[self.liste.currentRow()]
        seite = teil.masse.get("seite")
        if teil.art == "rang":
            form.setRowVisible(self._felder["abstand_m"], seite != "hinten")
        elif teil.art == "wandfeld":
            quer = seite in ("vorn", "hinten")
            abstand = form.labelForField(self._felder["abstand_m"])
            abstand.setText("Abstand von links" if quer else MASSE["abstand_m"][0])
            form.labelForField(self._felder["laenge_m"]).setText("Breite")

    def _setze_mass(self, schluessel: str, wert):
        teil = self.plan.teile[self.liste.currentRow()]
        self._setze_teil(masse={**teil.masse, schluessel: wert})

    def _setze_teil(self, **angaben):
        nr, teile = self.liste.currentRow(), list(self.plan.teile)
        teile[nr] = replace(teile[nr], **angaben)
        self.liste.item(nr).setText(teile[nr].name)
        self._aendere(teile=tuple(teile))

    # Raum

    def baue(self):
        """Baut den Raum neu und sagt darunter, was dabei herauskam."""
        self._takt.stop()
        self.raum, texte = None, []
        try:
            with warnings.catch_warnings(record=True) as hinweise:
                warnings.simplefilter("always")
                self.raum = self.plan.baue(platzhalter)
        except (ValueError, ImportError) as fehler:
            texte = [fehlertext(fehler)]
        else:
            texte = [f"Volumen {zahlentext(f'{self.raum.volumen_m3:,.0f}')} m³"]
            texte += [f"Achtung: {h.message}" for h in hinweise]
            texte += self._verdeckte(self.raum)
        palette = self.palette()
        if self.raum is None or len(texte) > 1:
            palette.setColor(QPalette.ColorRole.WindowText, warnfarbe(palette))
        self.stand.setPalette(palette)
        self.stand.setText("\n".join(texte))
        self.knoepfe.button(self.knoepfe.StandardButton.Ok).setEnabled(self.raum is not None)

    def _verdeckte(self, raum: Raum) -> list[str]:
        da = schichten(raum)
        fehlt = [t.name for t in self.plan.teile if not {t.name, f"{t.name} Oberseite"} & set(da)]
        return [f"Achtung: „{n}“ liegt außerhalb des Saals oder ist verdeckt." for n in fehlt]

    def accept(self):
        self.setFocus()  # uebernimmt eine Zahl, die noch nicht abgeschlossen ist
        self.baue()
        if self.raum is not None:
            super().accept()


def nur_im_raum(plan: Saalplan, raum: Raum) -> list[str]:
    """Schichten, die durch Umgruppieren oder Umbenennen entstanden und beim Neubau wegfallen."""
    return sorted(set(schichten(raum)) - set(schichten(plan.baue(platzhalter))))
