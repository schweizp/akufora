# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigenschaften des gewaehlten Objekts zum Ansehen und Aendern."""

from dataclasses import replace

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from raumakustik.benutzerdatenbank import Benutzerdatenbank
from raumakustik.direktschall import Quelle, kugel, niere
from raumakustik.oberflaeche.bearbeiten import FELDER, mittelwert, schichten
from raumakustik.oberflaeche.dialoge import OKTAVEN, zahlenfeld
from raumakustik.projekt import Projekt
from raumakustik.publikum import Publikumsflaeche
from raumakustik.schnitt import Schnittebene
from raumakustik.texte import zahlentext

GRENZE_M = 1e5
EINFACH = {"Kugel (ungerichtet)": kugel, "Niere (einfach)": niere}


class Eigenschaften(QScrollArea):
    """Meldet Wuensche als Signale; das Fenster aendert das Projekt und ruft wieder `zeige`."""

    geaendert = Signal(str, str, object, str)  # Art, Name, neues Objekt, Name der Eigenschaft
    umbenannt = Signal(str, str, str)  # Art, alter und neuer Name
    streugrad = Signal(str, float)
    material_gewuenscht = Signal(str)
    box_import_gewuenscht = Signal(str)
    fehler = Signal(str)

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setWidgetResizable(True)
        self.felder: dict[str, QWidget] = {}
        self.zeige(None, None)

    def zeige(self, projekt: Projekt | None, auswahl: tuple[str, str] | None):
        vorher = next((n for n, f in self.felder.items() if f.hasFocus()), None)
        gleich = getattr(self, "_auswahl", None) == auswahl
        self._auswahl, self.felder = auswahl, {}
        inhalt = QWidget()
        self._form = QFormLayout(inhalt)
        art, name = auswahl or ("", "")
        if art == "schicht":
            self._schicht(projekt, name)
        elif art in FELDER:
            self._objekt(projekt, art, name)
        else:
            text = "Links oder im 3D-Bild ein Objekt wählen, um es zu ändern."
            self._form.addRow(QLabel(text, wordWrap=True))
        self.setWidget(inhalt)
        if gleich and vorher in self.felder:  # weiter mit Tabulator oder Pfeiltasten
            self.felder[vorher].setFocus()

    def _objekt(self, projekt: Projekt, art: str, name: str):
        self._art, self._name = art, name
        self._wert = getattr(projekt, FELDER[art])[name]
        feld = QLineEdit(name)
        feld.editingFinished.connect(
            lambda: (
                feld.text().strip() != name
                and self._spaeter(self.umbenannt, art, name, feld.text())
            )
        )
        self._zeile("name", "Name", feld)
        {
            "quelle": self._quelle, "platz": self._platz, "flaeche": self._flaeche,
            "schnitt": self._schnitt, "gruppe": self._gruppe,
        }[art]()  # fmt: skip

    def _zeile(self, schluessel: str, text: str, feld: QWidget) -> QWidget:
        self.felder[schluessel] = feld
        self._form.addRow(text, feld)
        return feld

    def _spaeter(self, signal, *werte):
        """Erst nach dem Ereignis: Danach entstehen die Felder neu, auch das ausloesende."""
        QTimer.singleShot(0, lambda: signal.emit(*werte))

    def _aendere(self, schluessel: str, baue):
        try:
            neu = baue()
        except ValueError as fehler:
            self._spaeter(self.fehler, str(fehler))
            return
        self._spaeter(self.geaendert, self._art, self._name, neu, schluessel)

    def _zahl(self, schluessel, text, wert, setze, von=-GRENZE_M, bis=GRENZE_M, **angaben):
        feld = self._zeile(schluessel, text, zahlenfeld(wert, von, bis, **angaben))
        feld.valueChanged.connect(lambda x: self._aendere(schluessel, lambda: setze(x)))

    def _ort(self, ort_m, setze):
        for i, achse in enumerate("xyz"):
            self._zahl(
                achse, achse, ort_m[i], einheit="m",
                setze=lambda x, i=i: setze((*ort_m[:i], x, *ort_m[i + 1 :])),
            )  # fmt: skip

    def _quelle(self):
        q: Quelle = self._wert
        typ = QComboBox()
        for text, muster in EINFACH.items():
            typ.addItem(text, muster)
        for kennung, angaben in Benutzerdatenbank().lautsprecher().items():
            typ.addItem(" ".join(filter(None, (angaben["hersteller"], angaben["name"]))), kennung)
        jetzt = next((i for i, m in enumerate(EINFACH.values()) if m is q.richtcharakteristik), -1)
        if jetzt < 0:  # die Kopie im Projekt, auch ohne Eintrag in der Datenbank
            name = q.lautsprecher.name if q.lautsprecher else "eigene Richtcharakteristik"
            typ.insertItem(0, f"{name} (im Projekt)", None)
            jetzt = 0
        typ.setCurrentIndex(jetzt)
        typ.currentIndexChanged.connect(
            lambda _: self._aendere("typ", lambda: _mit_typ(q, typ.currentData()))
        )
        self._zeile("typ", "Typ", typ)
        importieren = QPushButton("Lautsprecherdaten importieren …")
        importieren.clicked.connect(lambda: self._spaeter(self.box_import_gewuenscht, self._name))
        self._form.addRow(importieren)
        self._ort(tuple(q.position_m), lambda ort: replace(q, position_m=ort))
        for feld, text in (
            ("azimut_grad", "Drehung"), ("elevation_grad", "Neigung"), ("rollen_grad", "Rollen")
        ):  # fmt: skip
            self._zahl(
                feld, text, getattr(q, feld), lambda x, f=feld: replace(q, **{f: x}), -360, 360,
                stellen=1, schritt=1, einheit="°",
            )  # fmt: skip
        if np.ndim(q.pegel_1m_db) == 0:
            self._zahl(
                "pegel", "Pegel in 1 m", q.pegel_1m_db, lambda x: replace(q, pegel_1m_db=x),
                0, 200, stellen=1, schritt=1, einheit="dB",
            )  # fmt: skip
        self._zahl(
            "verstaerkung", "Verstärkung", q.verstaerkung_db,
            lambda x: replace(q, verstaerkung_db=x), -100, 60, stellen=1, schritt=1, einheit="dB",
        )  # fmt: skip
        self._zahl(
            "verzoegerung", "Verzögerung", 1e3 * q.verzoegerung_s,
            lambda x: replace(q, verzoegerung_s=x / 1e3), 0, 5000, einheit="ms",
        )  # fmt: skip
        polung = QCheckBox("umgekehrt", checked=q.invertiert)
        polung.toggled.connect(
            lambda an: self._aendere("polung", lambda: replace(q, invertiert=an))
        )
        self._zeile("polung", "Polarität", polung)
        if q.filter:
            self._form.addRow(QLabel(f"{len(q.filter)} Filter, nur in Python zu ändern"))

    def _platz(self):
        self._ort(tuple(self._wert), lambda ort: ort)

    def _gruppe(self):
        anzahl = len(self._wert.elemente())
        text = f"Gruppe mit {anzahl} Lautsprechern, nur in Python zu ändern."
        self._form.addRow(QLabel(text, wordWrap=True))

    def _flaeche(self):
        f: Publikumsflaeche = self._wert

        def neu(**angaben):
            alt = {"ecken_m": f.ecken_m, "hoehe_m": f.hoehe_m, "raster_m": f.raster_m}
            return Publikumsflaeche(**{**alt, **angaben})

        self._zahl("hoehe", "Ohrhöhe", f.hoehe_m, lambda x: neu(hoehe_m=x), 0, 3, einheit="m")
        self._zahl("raster", "Raster", f.raster_m, lambda x: neu(raster_m=x), 0.1, 20, einheit="m")
        groesse = f"{zahlentext(f'{f.flaeche_m2:.0f}')} m², {len(f.punkte_m)} Plätze"
        self._form.addRow("Größe", QLabel(groesse))
        self._ecken(f.ecken_m, lambda ecken: neu(ecken_m=ecken))

    def _ecken(self, ecken_m: np.ndarray, setze):
        tafel = QTableWidget(len(ecken_m), 3)
        tafel.setHorizontalHeaderLabels(["x in m", "y in m", "z in m"])
        tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tafel.setMinimumHeight(170)
        for i, ecke in enumerate(ecken_m):
            for j, x in enumerate(ecke):
                tafel.setItem(i, j, QTableWidgetItem(zahlentext(f"{x:.2f}")))

        def lies(i, j):
            text = tafel.item(i, j).text().replace("\N{MINUS SIGN}", "-").replace(",", ".")
            ecken = ecken_m.copy()
            try:
                ecken[i, j] = float(text)
            except ValueError:
                raise ValueError(f"„{tafel.item(i, j).text()}“ ist keine Zahl.") from None
            return setze(ecken)

        tafel.cellChanged.connect(lambda i, j: self._aendere(f"ecke {i} {j}", lambda: lies(i, j)))
        self.felder["ecken"] = tafel
        self._form.addRow(QLabel("Eckpunkte am Boden"))
        self._form.addRow(tafel)
        dazu, weg, knoepfe = QPushButton("Ecke einfügen"), QPushButton("Ecke löschen"), QWidget()
        reihe = QHBoxLayout(knoepfe)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(dazu)
        reihe.addWidget(weg)

        def fuege_ein():
            i = max(tafel.currentRow(), 0)
            mitte = (ecken_m[i] + ecken_m[(i + 1) % len(ecken_m)]) / 2
            return setze(np.insert(ecken_m, i + 1, mitte, axis=0))

        dazu.clicked.connect(lambda: self._aendere("ecke dazu", fuege_ein))
        weg.setEnabled(len(ecken_m) > 3)
        weg.clicked.connect(
            lambda: self._aendere(
                "ecke weg", lambda: setze(np.delete(ecken_m, max(tafel.currentRow(), 0), axis=0))
            )
        )
        self._form.addRow(knoepfe)

    def _schnitt(self):
        s: Schnittebene = self._wert
        if s.hoehe_m is not None:
            self._zahl("hoehe", "Höhe z", s.hoehe_m, lambda x: replace(s, hoehe_m=x), einheit="m")
        else:
            for feld, text in (("von_m", "Von"), ("bis_m", "Bis")):
                for i, achse in enumerate("xy"):
                    ort = getattr(s, feld)
                    self._zahl(
                        f"{feld} {achse}", f"{text} {achse}", ort[i], einheit="m",
                        setze=lambda x, f=feld, o=ort, i=i: replace(
                            s, **{f: (*o[:i], x, *o[i + 1 :])}
                        ),
                    )  # fmt: skip
        self._zahl("raster", "Raster", s.raster_m, lambda x: replace(s, raster_m=x), 0.05, 20,
                   einheit="m")  # fmt: skip

    def _schicht(self, projekt: Projekt, name: str):
        s = schichten(projekt.raum)[name]
        self._form.addRow("Schicht", QLabel(name, wordWrap=True))
        self._form.addRow("Fläche", QLabel(f"{zahlentext(f'{s.flaeche_m2:,.0f}')} m²"))
        text = QLabel(s.materialtext, wordWrap=True)
        self._form.addRow("Material", text)
        knopf = QPushButton("Material zuweisen …")
        knopf.clicked.connect(lambda: self._spaeter(self.material_gewuenscht, name))
        self.felder["material"] = knopf
        self._form.addRow(knopf)
        if s.zugewiesen:
            alpha = np.broadcast_to(s.material.absorptionsgrad, 28)
            zeilen = [f"{f} Hz: {zahlentext(f'{alpha[nr]:.2f}')}" for f, nr in OKTAVEN.items()]
            self._form.addRow("Absorption", QLabel("\n".join(zeilen)))
        else:
            hinweis = "Bis dahin rechnet das Programm mit Absorptionsgrad 0,10."
            self._form.addRow(QLabel(hinweis, wordWrap=True))
        streu = zahlenfeld(mittelwert(s.material.streugrad), 0, 1, schritt=0.05)
        streu.setToolTip("0,05 für glatte Flächen, 0,3 bis 0,7 für Publikum und starke Gliederung")
        streu.valueChanged.connect(lambda x: self._spaeter(self.streugrad, name, x))
        self._zeile("streugrad", "Streugrad", streu)
        if np.ndim(s.material.streugrad) and np.ptp(s.material.streugrad) > 0:
            hinweis = "Je Terz verschieden, hier das Mittel bei 500 Hz und 1 kHz. "
            hinweis += "Eine Änderung gilt für alle Terzen."
            self._form.addRow(QLabel(hinweis, wordWrap=True))
        if s.material.eintrag and s.zugewiesen:
            quelle = QLabel(s.material.eintrag.herkunft, wordWrap=True)
            quelle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._form.addRow("Quelle", quelle)


def _mit_typ(q: Quelle, typ) -> Quelle:
    """Andere Box am selben Ort; typ: Kennung in der Benutzerdatenbank oder `kugel`, `niere`."""
    if typ is None:
        return q
    if callable(typ):
        pegel = q.pegel_1m_db if np.ndim(q.pegel_1m_db) == 0 else 94.0
        return replace(q, richtcharakteristik=typ, lautsprecher=None, pegel_1m_db=pegel)
    box = Benutzerdatenbank().lade_lautsprecher(typ)
    return replace(
        q, richtcharakteristik=box.richtcharakteristik, lautsprecher=box,
        pegel_1m_db=box.pegel_1m_db,
    )  # fmt: skip
