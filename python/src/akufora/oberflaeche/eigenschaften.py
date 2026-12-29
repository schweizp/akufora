# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigenschaften des gewaehlten Objekts zum Ansehen und Aendern."""

from dataclasses import replace

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QWidget,
)

from akufora.direktschall import Quelle
from akufora.gruppe import Gruppe, LineArray
from akufora.materialien import aus_oktaven
from akufora.oberflaeche import bauen, bearbeiten
from akufora.oberflaeche.bearbeiten import (
    DURCHSICHTIG,
    FELDER,
    PEGELHINWEIS,
    SUMME_DB,
    boden_unter,
    lies_zahl,
    mittelwert,
    nullpunktbezug_m,
    schichten,
)
from akufora.oberflaeche.dialoge import OKTAVEN, Typwahl, kurzliste, zahlenfeld
from akufora.oberflaeche.erklaerungen import hinweis
from akufora.oberflaeche.felder import Auswahl, Ganzzahlfeld, Tafel, px, reihe_ein
from akufora.oberflaeche.filterdialog import filtertext
from akufora.oberflaeche.karte import flaechenwerte
from akufora.oberflaeche.publikumsbau import KLEINSTE_M, Rechteck
from akufora.projekt import Projekt
from akufora.publikum import Publikumsflaeche
from akufora.saalplan import Saalplan, Teil
from akufora.schnitt import Schnittebene
from akufora.texte import zahlentext

GRENZE_M = 1e5
NULL_WEIT_M = 1e7  # Modelle in Landeskoordinaten liegen weit weg von ihrem Nullpunkt
SICHTBARKEIT = {"sichtbar": 1.0, "durchsichtig": DURCHSICHTIG, "ausgeblendet": 0.0}
TAFELN = {
    "boxen": "Boxen der Gruppe", "elemente": "Elemente des Line-Arrays", "ecken": "Eckpunkte",
}  # fmt: skip
ABSTANDHINWEIS = (
    "So weit bleiben die Plätze von Wänden, Boden, Decke und Einbauten weg.\n"
    "Nachhall und Kennwerte brauchen mindestens 0,2 m. Mehr Abstand, bis 1 m, gibt ruhigere "
    "Werte."
)
ALLE = -1  # statt der Nummer eines Elements


class Eigenschaften(QScrollArea):
    """Meldet Wuensche als Signale; das Fenster aendert das Projekt und ruft wieder `zeige`."""

    geaendert = Signal(str, str, object, str)  # Art, Name, neues Objekt, Name der Eigenschaft
    umbenannt = Signal(str, str, str)  # Art, alter und neuer Name
    streugrad = Signal(str, float)
    umgruppieren_gewuenscht = Signal()
    material_gewuenscht = Signal(str)
    box_gewuenscht = Signal(str, str)  # Art und Name
    box_import_gewuenscht = Signal(str)
    sichtbarkeit_gewuenscht = Signal(str, float)  # Schicht und Deckkraft
    platzblick_gewuenscht = Signal(str)
    filter_gewuenscht = Signal(str, str, int)  # Art, Name, Nummer des Elements oder `ALLE`
    wand_gewuenscht = Signal(str)  # Teil, dessen Wand im Bild gewaehlt werden soll
    fehler = Signal(str)

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setWidgetResizable(True)
        self.setAccessibleName("Eigenschaften")
        self.felder: dict[str, QWidget] = {}
        self._offen: list[tuple] = []  # Wuensche, die noch auf das Ende des Ereignisses warten
        self.sichtbarkeit: dict[str, float] = {}  # Deckkraft je Schicht, setzt das Fenster
        self.zeige(None, None)

    def zeige(
        self,
        projekt: Projekt | None,
        auswahl: tuple[str, str] | None,
        gegen: Projekt | None = None,
    ):
        """gegen: Variante, zu der die Kennwerte einer Publikumsflaeche den Unterschied nennen."""
        self._projekt, self._gegen = projekt, gegen
        vorher = next((n for n, f in self.felder.items() if f.hasFocus()), None)
        gleich = getattr(self, "_auswahl", None) == auswahl
        blatt = self.verticalScrollBar().value()
        zellen = {
            n: (f.currentRow(), f.currentColumn(), f.verticalScrollBar().value())
            for n, f in self.felder.items()
            if isinstance(f, QTableWidget)
        }
        self._auswahl, self.felder = auswahl, {}
        inhalt = QWidget()
        self._form = QFormLayout(inhalt)
        art, name = auswahl or ("", "")
        if art == "schicht":
            self._schicht(projekt, name)
        elif art in FELDER:
            self._objekt(projekt, art, name)
        elif art in {"saal", "teil"}:
            self._bauteil(projekt.saalplan, art, name)
        elif art == "nullpunkt":
            self._nullpunkt(projekt, art, name)
        else:
            text = "Links oder im 3D-Bild ein Objekt wählen, um es zu ändern."
            self._form.addRow(QLabel(text, wordWrap=True))
        self.setWidget(inhalt)
        reihe_ein(self, inhalt)
        if gleich and vorher in self.felder:  # weiter mit Tabulator oder Pfeiltasten
            self.felder[vorher].setFocus()
        if gleich:
            for n, (zeile, spalte, stelle) in zellen.items():
                if n in self.felder and 0 <= zeile < self.felder[n].rowCount():
                    self.felder[n].setCurrentCell(zeile, spalte)
                    self.felder[n].verticalScrollBar().setValue(stelle)
            inhalt.adjustSize()  # sonst kennt der Rollbalken seine Laenge noch nicht
            self.verticalScrollBar().setValue(blatt)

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
        self._offen.append((signal, werte))
        QTimer.singleShot(0, self.erledige)

    def erledige(self):
        """Meldet alles Aufgeschobene."""
        while self._offen:
            signal, werte = self._offen.pop(0)
            signal.emit(*werte)

    def uebernimm_eingabe(self):
        """Uebernimmt eine getippte Zahl, die noch niemand mit Enter bestaetigt hat.

        Nur ausserhalb von Ereignissen der Felder: Danach entstehen sie neu.
        """
        feld = self.focusWidget()
        if feld is None or not feld.hasFocus():
            return
        name = next((n for n, f in self.felder.items() if f is feld), None)
        feld.clearFocus()
        self.erledige()
        if name in self.felder:
            self.felder[name].setFocus()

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
        self._box()
        self._ort(tuple(q.position_m), lambda ort: replace(q, position_m=ort))
        self._winkel("azimut_grad", "Drehung")
        self._winkel("elevation_grad", "Neigung")
        self._winkel("rollen_grad", "Rollen")
        self._ansteuerung()

    def _box(self):
        """Typ und Pegel, bei Gruppen gemeinsam fuer alle Boxen."""
        objekt, alle = self._wert, bearbeiten.boxen(self._wert)
        typen = kurzliste(bearbeiten.boxtypen())
        typ = Typwahl(typen)
        muster = {id(q.richtcharakteristik) for q in alle}
        q = alle[0]
        jetzt = [i for i, m in enumerate(typen.values()) if len(muster) == 1 and id(m) in muster]
        if not jetzt:  # die Kopie im Projekt, auch ohne Eintrag in der Datenbank
            name = q.lautsprecher.name if q.lautsprecher else "eigene Richtcharakteristik"
            typ.insertItem(0, f"{name if len(muster) == 1 else 'verschiedene'} (im Projekt)", None)
        typ.setCurrentIndex(jetzt[0] if jetzt else 0)
        typ.currentIndexChanged.connect(
            lambda _: self._aendere(
                "typ",
                lambda: (
                    objekt
                    if typ.currentData() is None
                    else bearbeiten.mit_typ(objekt, typ.currentData())
                ),
            )
        )
        self._zeile("typ", "Typ", typ)
        name = self._name
        self._knopf(
            "datenbank", "Aus der Datenbank wählen …",
            lambda: self._spaeter(self.box_gewuenscht, self._art, name),
        )  # fmt: skip
        importieren = QPushButton("Lautsprecherdaten importieren …")
        importieren.clicked.connect(lambda: self._spaeter(self.box_import_gewuenscht, self._name))
        self._form.addRow(importieren)
        pegel = {float(b.pegel_1m_db) if np.ndim(b.pegel_1m_db) == 0 else None for b in alle}
        if len(pegel) == 1 and None not in pegel:
            je_terz = pegel.pop()
            self._zahl(
                "pegel", "Pegel in 1 m" if len(alle) == 1 else "Pegel je Box", je_terz + SUMME_DB,
                lambda x: bearbeiten.mit_boxen(
                    objekt, lambda b: replace(b, pegel_1m_db=x - SUMME_DB)
                ),
                0, 200, stellen=1, schritt=1, einheit="dB(A)",
            )  # fmt: skip
            self.felder["pegel"].setToolTip(PEGELHINWEIS)

    def _winkel(self, feld: str, text: str):
        objekt = self._wert
        self._zahl(
            feld, text, getattr(objekt, feld), lambda x: replace(objekt, **{feld: x}), -360, 360,
            stellen=1, schritt=1, einheit="°",
        )  # fmt: skip

    def _ansteuerung(self):
        """Pegel, Zeit, Polaritaet und Filter; heissen bei Quelle, Line-Array und Gruppe gleich."""
        objekt = self._wert
        self._zahl(
            "verstaerkung", "Verstärkung", objekt.verstaerkung_db,
            lambda x: replace(objekt, verstaerkung_db=x), -100, 60, stellen=1, schritt=1,
            einheit="dB",
        )  # fmt: skip
        self._zahl(
            "verzoegerung", "Verzögerung", 1e3 * objekt.verzoegerung_s,
            lambda x: replace(objekt, verzoegerung_s=x / 1e3), 0, 5000, einheit="ms",
        )  # fmt: skip
        polung = QCheckBox("umgekehrt", checked=objekt.invertiert)
        polung.toggled.connect(
            lambda an: self._aendere("polung", lambda: replace(objekt, invertiert=an))
        )
        self._zeile("polung", "Polarität", polung)
        texte = "\n".join(filtertext(f) for f in objekt.filter) or "keine"
        self._form.addRow("Filter", QLabel(texte, wordWrap=True))
        self._knopf("filter", "EQ und Weichen …", lambda: self._wuensche_filter(ALLE))

    def _knopf(self, schluessel: str, text: str, ziel) -> QPushButton:
        knopf = QPushButton(text)
        knopf.clicked.connect(lambda: ziel())
        self.felder[schluessel] = knopf
        self._form.addRow(knopf)
        return knopf

    def _wuensche_filter(self, element: int):
        self._spaeter(self.filter_gewuenscht, self._art, self._name, element)

    def _platz(self):
        self._ort(tuple(self._wert), lambda ort: ort)
        name = self._name
        self._knopf("platzblick", "Blick von hier", lambda: self.platzblick_gewuenscht.emit(name))

    def _gruppe(self):
        if isinstance(self._wert, LineArray):
            self._line_array()
            return
        g: Gruppe = self._wert
        self._box()
        self._ort(g.position_m, lambda ort: replace(g, position_m=ort))
        self._winkel("azimut_grad", "Drehung")
        self._ansteuerung()
        self._form.addRow(QLabel("Boxen, Orte ab dem Nullpunkt der Gruppe, x ist vorne:",
                                 wordWrap=True))  # fmt: skip
        namen, boxen = list(g.quellen), list(g.quellen.values())
        zeilen = [
            [*(zahlentext(f"{x:.2f}") for x in q.position_m), _grad(q.azimut_grad),
             zahlentext(f"{q.verstaerkung_db:.1f}"), zahlentext(f"{1e3 * q.verzoegerung_s:.2f}"),
             "ja" if q.invertiert else "nein"]
            for q in boxen
        ]  # fmt: skip

        def setze(i, j, text):
            q = boxen[i]
            if j == 6:
                if text.strip().casefold() not in {"ja", "nein"}:
                    raise ValueError("Umgepolt: bitte ja oder nein eintragen.")
                neu = {"invertiert": text.strip().casefold() == "ja"}
            elif j < 3:
                neu = {"position_m": (*q.position_m[:j], lies_zahl(text), *q.position_m[j + 1 :])}
            elif j == 5:
                if (zeit := lies_zahl(text)) < 0:
                    raise ValueError("Die Verzögerung darf nicht negativ sein.")
                neu = {"verzoegerung_s": zeit / 1e3}
            else:
                neu = {("azimut_grad", "verstaerkung_db")[j - 3]: lies_zahl(text)}
            return replace(g, quellen={**g.quellen, namen[i]: replace(q, **neu)})

        koepfe = ["x in m", "y in m", "z in m", "Drehung", "Gain dB", "Delay ms", "umgepolt"]
        self._tafel("boxen", koepfe, zeilen, setze, namen)

    def _line_array(self):
        a: LineArray = self._wert
        self._box()
        anzahl = Ganzzahlfeld(minimum=1, maximum=64, value=a.anzahl)
        anzahl.setKeyboardTracking(False)
        anzahl.valueChanged.connect(
            lambda n: self._aendere("anzahl", lambda: bearbeiten.mit_anzahl(a, n))
        )
        self._zeile("anzahl", "Elemente", anzahl)
        self._zahl("hoehe", "Elementhöhe", a.hoehe_m, lambda x: replace(a, hoehe_m=x), 0.05, 3,
                   stellen=3, schritt=0.01, einheit="m")  # fmt: skip
        self._ort(a.position_m, lambda ort: replace(a, position_m=ort))
        self.felder["z"].setToolTip("Vordere Oberkante des obersten Elements")
        self._winkel("azimut_grad", "Drehung")
        self._winkel("neigung_grad", "Neigung oben")
        unten = zahlentext(f"{a.unterkante_m:.2f}")
        self._form.addRow("Unterkante", QLabel(f"{unten} m hoch"))
        gains = a.gain_je_element_db or (0.0,) * a.anzahl
        folgen = a.filter_je_element or ((),) * a.anzahl
        zeilen = [
            [_grad(a.splay_grad[i - 1]) if i else None, (_grad(neigung),),
             zahlentext(f"{gains[i]:.1f}"), (str(len(folgen[i]) or "–"),)]
            for i, neigung in enumerate(a.neigungen_grad)
        ]  # fmt: skip

        def setze(i, j, text):
            wert = lies_zahl(text)
            return bearbeiten.mit_element(a, i, **{"splay_grad" if j == 0 else "gain_db": wert})

        self._form.addRow(QLabel("Elemente von oben, Winkel zum Element darüber:", wordWrap=True))
        tafel = self._tafel("elemente", ["Winkel", "Neigung", "Gain dB", "Filter"], zeilen, setze)
        self._knopf(
            "elementfilter", "Filter des gewählten Elements …",
            lambda: self._wuensche_filter(max(tafel.currentRow(), 0)),
        )  # fmt: skip
        erlaubt = QLineEdit("; ".join(_grad(w) for w in a.erlaubte_splay_grad or ()))
        erlaubt.setPlaceholderText("alle, sonst z. B. 0; 1; 2,5; 5")
        erlaubt.setToolTip("Winkel, die das Flugwerk zulässt. Andere lehnt das Programm ab.")

        def setze_erlaubte():
            neu = _winkelliste(erlaubt.text())
            return replace(a, erlaubte_splay_grad=neu)

        erlaubt.editingFinished.connect(
            lambda: erlaubt.isModified() and self._aendere("erlaubt", setze_erlaubte)
        )
        self._zeile("erlaubt", "Flugwerk", erlaubt)
        self._ansteuerung()

    def _tafel(self, schluessel, koepfe, zeilen, setze, namen=None) -> QTableWidget:
        """Tabelle zum Aendern; ein Tupel ist nur zu lesen, None bleibt leer.

        setze(zeile, spalte, text) liefert das neue Objekt.
        """
        tafel = Tafel(len(zeilen), len(koepfe))
        tafel.setHorizontalHeaderLabels(koepfe)
        tafel.setVerticalHeaderLabels(namen or [str(i + 1) for i in range(len(zeilen))])
        for i, zeile in enumerate(zeilen):
            for j, text in enumerate(zeile):
                fest = text is None or isinstance(text, tuple)
                feld = QTableWidgetItem((text or ("–",))[0] if fest else text)
                if fest:
                    tafel.sperre(feld)
                tafel.setItem(i, j, feld)
        tafel.resizeColumnsToContents()
        tafel.setMinimumHeight(px(tafel, min(34 + 31 * len(zeilen), 300)))
        tafel.setAccessibleName(TAFELN[schluessel])
        tafel.cellChanged.connect(
            lambda i, j: self._aendere(
                f"{schluessel} {i} {j}", lambda: setze(i, j, tafel.item(i, j).text())
            )
        )
        self.felder[schluessel] = tafel
        self._form.addRow(tafel)
        return tafel

    def _flaeche(self):
        f: Publikumsflaeche = self._wert

        def neu(**angaben):
            alt = {"ecken_m": f.ecken_m, "hoehe_m": f.hoehe_m, "raster_m": f.raster_m}
            return Publikumsflaeche(**{**alt, **angaben})

        self._zahl("hoehe", "Ohrhöhe", f.hoehe_m, lambda x: neu(hoehe_m=x), 0, 3, einheit="m")
        self._zahl("raster", "Raster", f.raster_m, lambda x: neu(raster_m=x), 0.1, 20, einheit="m")
        groesse = f"{zahlentext(f'{f.flaeche_m2:.0f}')} m², {len(f.punkte_m)} Plätze"
        self._form.addRow("Größe", QLabel(groesse))
        if r := Rechteck.aus(f.ecken_m):
            self._rechteck(r, lambda **masse: neu(ecken_m=r.mit(**masse).ecken_m))
        self._form.addRow(QLabel("Auch im 3D-Bild: an den Würfeln ziehen.", wordWrap=True))
        self._kennwerte()
        self._ecken(f.ecken_m, lambda ecken: neu(ecken_m=ecken))

    def _rechteck(self, r: Rechteck, setze):
        """Masse einer rechteckigen Publikumsflaeche; ihre Mitte bleibt dabei stehen."""
        x, y, _ = r.mitte_m
        self._zahl("laenge", "Länge", r.laenge_m, lambda w: setze(laenge_m=w), KLEINSTE_M, 1000,
                   einheit="m")  # fmt: skip
        self._zahl("breite", "Breite", r.breite_m, lambda w: setze(breite_m=w), KLEINSTE_M, 1000,
                   einheit="m")  # fmt: skip
        self._zahl("mitte x", "Mitte x", x, lambda w: setze(mitte_m=(w, y)), einheit="m")
        self._zahl("mitte y", "Mitte y", y, lambda w: setze(mitte_m=(x, w)), einheit="m")
        if r.waagrecht:
            self._zahl("drehung", "Drehung", r.drehung_grad, lambda w: setze(drehung_grad=w),
                       -180, 180, einheit="°")  # fmt: skip
            self.felder["drehung"].setToolTip("Richtung der Länge, 0° ist längs der x-Achse")

    def _kennwerte(self):
        """Boden und Kennwerte einer Publikumsflaeche, nur zum Lesen."""
        p = self._projekt
        if boden := boden_unter(p.raum, self._wert):
            schicht = schichten(p.raum)
            alpha = {n: mittelwert(schicht[n].material.absorptionsgrad) for n in boden}
            texte = [f"{n} (α = {zahlentext(f'{a:.2f}')})" for n, a in alpha.items()]
            feld = QLabel(", ".join(texte), wordWrap=True)
            feld.setToolTip("Schicht unter dem Publikum, Absorptionsgrad bei 500 Hz und 1 kHz")
            self._form.addRow("Boden", feld)
        alle = flaechenwerte(p, self._name, self._gegen)
        if not alle:
            text = f"Noch keine Kennwerte: rechts unter Orte „{self._name}“ wählen und rechnen."
            self._form.addRow(QLabel(text, wordWrap=True))
        for name, zeilen in alle.items():
            tafel, titel = QWidget(), QLabel(name, wordWrap=True)
            gitter = QGridLayout(tafel)
            gitter.setContentsMargins(0, 0, 0, 6)
            gitter.setVerticalSpacing(2)
            gitter.setColumnStretch(0, 1)
            schrift = titel.font()
            schrift.setBold(True)
            titel.setFont(schrift)
            gitter.addWidget(titel, 0, 0, 1, 3)
            if zeilen is None:
                gitter.addWidget(QLabel("Veraltet, bitte neu rechnen."), 1, 0, 1, 3)
            for i, zeile in enumerate([("", "Mittel", "Bereich"), *zeilen] if zeilen else []):
                for j, text in enumerate(zeile):
                    feld = QLabel(text, wordWrap=j == 0)
                    feld.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    if i:
                        feld.setToolTip(hinweis(zeile[0].split()[0]))
                    if j:
                        feld.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
                    gitter.addWidget(feld, i + 1, j)
            self._form.addRow(tafel)

    def _ecken(self, ecken_m: np.ndarray, setze):
        def lies(i, j, text):
            ecken = ecken_m.copy()
            ecken[i, j] = lies_zahl(text)
            return setze(ecken)

        self._form.addRow(QLabel("Eckpunkte am Boden"))
        zeilen = [[zahlentext(f"{x:.2f}") for x in ecke] for ecke in ecken_m]
        tafel = self._tafel("ecken", ["x in m", "y in m", "z in m"], zeilen, lies)
        tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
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
        self._zahl("abstand", "Abstand zu Flächen", s.abstand_m,
                   lambda x: replace(s, abstand_m=x), 0, 5, einheit="m")  # fmt: skip
        self.felder["abstand"].setToolTip(ABSTANDHINWEIS)
        if s.abstand_m < bearbeiten.KLEINSTER_RADIUS_M:
            text = "Unter 0,2 m Abstand lassen sich Nachhall und Kennwerte nicht rechnen."
            self._form.addRow(QLabel(text, wordWrap=True))
        hinweis = QLabel("Verschieben auch im 3D-Bild: am Würfel der Ebene ziehen.", wordWrap=True)
        self._form.addRow(hinweis)

    def _nullpunkt(self, projekt: Projekt, art: str, name: str):
        """Lage ab der Mitte der Stirnwand; gemeldet wird sie als neues Objekt (x, y)."""
        self._art, self._name = art, name
        x, y = (-nullpunktbezug_m(projekt)).tolist()
        plan = projekt.saalplan
        self._zahl("laengs", "Ab der Stirnwand" if plan else "Ab vorderem Rand", x,
                   lambda w: (w, y), -NULL_WEIT_M, NULL_WEIT_M, schritt=0.5,
                   einheit="m")  # fmt: skip
        self._zahl("quer", "Rechts der Mitte", y, lambda w: (x, w),
                   -NULL_WEIT_M, NULL_WEIT_M, schritt=0.5, einheit="m")  # fmt: skip
        knopf = self._knopf(
            "mittig", "Auf die Mittellinie", lambda: self._aendere("mittig", lambda: (x, 0.0))
        )
        knopf.setEnabled(abs(y) > 5e-5)
        text = "Ab hier zählen alle Koordinaten: x nach hinten, y nach rechts, z nach oben. "
        text += "Beim Verschieben bleibt alles an seinem Platz, nur die Zahlen ändern sich, auch "
        text += "in den Varianten. Ergebnisse bleiben gültig."
        if not plan:
            text += " Der vordere Rand ist der mit dem kleinsten x."
        self._form.addRow(QLabel(text, wordWrap=True))

    # Baumodus

    def _bauteil(self, plan: Saalplan, art: str, name: str):
        self._art, self._name = art, name
        if art == "saal":
            self._wert = plan
            self._saal(plan)
            return
        teil = self._wert = bauen.finde(plan, name)
        feld = QLineEdit(name)
        feld.setToolTip("So heißt später die Schicht, der ein Material zugewiesen wird")
        feld.editingFinished.connect(
            lambda: (
                feld.text().strip() != name
                and self._spaeter(self.umbenannt, art, name, feld.text())
            )
        )
        self._zeile("name", "Name", feld)
        self._form.addRow("Art", QLabel(bauen.ARTEN[teil.art][0]))
        for schluessel, wert in teil.masse.items():
            self._teilmass(plan, teil, schluessel, wert)

    def _saal(self, plan: Saalplan):
        von, bis = bauen.SAALMASS_M

        def mass(schluessel, text, wert, feld):
            self._zahl(schluessel, text, wert, lambda x: bauen.setze_masse(plan, **{feld: x}),
                       von, bis, schritt=0.5, einheit="m")  # fmt: skip

        frei = QCheckBox("frei, mit einzelnen Ecken", checked=bool(plan.ecken_m))
        frei.setToolTip(
            "Zurück zum Rechteck gelten wieder Länge und Breite von vorher"
            if plan.ecken_m
            else "Für L-förmige, schräge oder verwinkelte Säle. Beginnt mit dem jetzigen Grundriss"
        )
        frei.toggled.connect(
            lambda an: self._aendere("frei", plan.mit_ecken if an else plan.ohne_ecken)
        )
        self._zeile("frei", "Grundriss", frei)
        if plan.ecken_m:
            self._saalecken(plan)
        else:
            mass("laenge", "Länge", plan.laenge_m, "laenge_m")
            mass("breite", "Breite", plan.breite_m, "breite_m")
            self._hinten(plan, mass)
        self._decke(plan, mass)

    def _saalecken(self, plan: Saalplan):
        """Tabelle der Ecken ab dem Nullpunkt; die beiden an der Stirnwand bleiben an ihr."""
        weit, letzte = bauen.GROESSTE_LAGE_M, len(plan.ecken_m)
        null = self._projekt.nullpunkt_m
        inhalt = QWidget()
        gitter = QGridLayout(inhalt)
        gitter.setContentsMargins(0, 0, 0, 0)
        gitter.setHorizontalSpacing(px(self, 4))
        gitter.setColumnStretch(5, 1)
        gitter.addWidget(QLabel("x, m"), 0, 1)
        gitter.addWidget(QLabel("y, m"), 0, 2)
        for nr, ort in enumerate(plan.ecken_m, 1):
            gitter.addWidget(QLabel(str(nr)), nr, 0)
            for i, achse in enumerate("xy"):
                von, bis = -weit * i - null[i], weit - null[i]
                feld = zahlenfeld(ort[i] - null[i], von, bis, schritt=0.5)
                feld.setMinimumWidth(px(self, 74))
                feld.setMaximumWidth(px(self, 90))
                feld.setAccessibleName(f"Ecke {nr} {achse} in m")
                feld.setEnabled(i == 1 or 1 < nr < letzte)
                schluessel = f"{achse}{nr}"
                feld.valueChanged.connect(
                    lambda wert, nr=nr, i=i, ort=ort, schluessel=schluessel: self._aendere(
                        schluessel,
                        lambda: plan.setze_ecke(
                            nr, *(round(wert + null[j], 4) if j == i else ort[j] for j in (0, 1))
                        ),
                    )
                )
                self.felder[schluessel] = feld
                gitter.addWidget(feld, nr, i + 1)
            if nr < letzte:
                self._eckknopf(plan, gitter, nr, 3, "+", f"Neue Ecke zwischen {nr} und {nr + 1}",
                               lambda nr=nr: plan.fuege_ecke_ein(nr))  # fmt: skip
            if 1 < nr < letzte:
                weg = self._eckknopf(plan, gitter, nr, 4, "−", f"Ecke {nr} löschen",
                                     lambda nr=nr: plan.loesche_ecke(nr))  # fmt: skip
                weg.setEnabled(letzte > 3)
        self._form.addRow(inhalt)
        text = "x zählt nach hinten, y nach rechts, beide ab dem Nullpunkt. Ecke 1 ist das linke "
        text += (
            "Ende der Stirnwand, die letzte das rechte; beide lassen sich nur seitlich schieben."
        )
        self._form.addRow(QLabel(text, wordWrap=True))

    def _eckknopf(self, plan, gitter, zeile: int, spalte: int, zeichen: str, text: str, baue):
        knopf = QToolButton(text=zeichen, toolTip=text)
        knopf.setAccessibleName(text)
        # Mit der Zahl der Ecken ist jeder Druck ein eigener Schritt fuer Rueckgaengig
        schluessel = f"{zeichen}{zeile} von {len(plan.ecken_m)}"
        knopf.clicked.connect(lambda: self._aendere(schluessel, baue))
        self.felder[f"{zeichen}{zeile}"] = knopf
        gitter.addWidget(knopf, zeile, spalte)
        return knopf

    def _hinten(self, plan: Saalplan, mass):
        trapez = plan.breite_hinten_m is not None
        haken = QCheckBox("anders breit als vorn", checked=trapez)
        haken.toggled.connect(
            lambda an: self._aendere(
                "trapez", lambda: replace(plan, breite_hinten_m=plan.breite_m if an else None)
            )
        )
        self._zeile("trapez", "Hinten", haken)
        if trapez:
            mass("hinten", "Breite hinten", plan.breite_hinten_m, "breite_hinten_m")

    def _decke(self, plan: Saalplan, mass):
        dach = Auswahl()
        for kennung, text in bauen.DAECHER.items():
            dach.addItem(text, kennung)
        dach.setCurrentIndex(dach.findData(plan.dach))
        dach.currentIndexChanged.connect(
            lambda _: self._aendere(
                "dach", lambda: bauen.setze_masse(plan, dach=dach.currentData())
            )
        )
        self._zeile("dach", "Decke", dach)
        mass("hoehe", "Niedrigste Stelle" if plan.dach else "Höhe", plan.hoehe_m, "hoehe_m")
        if plan.dach:
            mass("first", "Höchste Stelle", plan.first_m, "first_m")

    def _teilmass(self, plan: Saalplan, teil: Teil, schluessel: str, wert):
        def setze(neu):
            return replace(teil, masse={**teil.masse, schluessel: neu})

        seite = teil.masse.get("seite")
        if schluessel == "seite":
            feld = Auswahl()
            for kennung in plan.waende:
                if teil.art == "wandfeld" or kennung != "vorn":
                    feld.addItem(bauen.wandname(plan, kennung), kennung)
            feld.setCurrentIndex(feld.findData(wert))
            feld.currentIndexChanged.connect(
                lambda _: self._aendere(
                    schluessel, lambda: plan.passe_an_wand(setze(feld.currentData()))
                )
            )
            self._zeile(schluessel, "Wand", feld)
            self._knopf(
                "wand_im_bild",
                "Wand im Bild wählen",
                lambda: self._spaeter(self.wand_gewuenscht, teil.name),
            ).setToolTip("Dann im Grundriss, im Längsschnitt oder im 3D-Bild auf die Wand klicken")
        elif schluessel == "rund":
            feld = QCheckBox("rund", checked=wert)
            feld.toggled.connect(lambda an: self._aendere(schluessel, lambda: setze(an)))
            self._zeile(schluessel, "Form", feld)
        elif schluessel not in ("abstand_m", "ende_m") or teil.art != "rang" or seite != "hinten":
            text, von, bis = bauen.MASSE[schluessel]
            if (
                plan.ecken_m
                and seite not in (None, "vorn")
                and schluessel in ("abstand_m", "ende_m")
            ):
                text = f"Abstand von Ecke {int(seite) + (schluessel == 'ende_m')}"
            if teil.art == "wandfeld":  # was ein Feld bedeutet, haengt an Art und Wand
                if schluessel == "abstand_m" and seite in ("vorn", "hinten"):
                    text = "Abstand von links"
                text = "Breite" if schluessel == "laenge_m" else text
            self._zahl(schluessel, text, wert, setze, von, bis,
                       schritt=0.5 if bis > 60 else 0.1, einheit="m")  # fmt: skip

    def _schicht(self, projekt: Projekt, name: str):
        s = schichten(projekt.raum)[name]
        feld = QLineEdit(name)
        feld.editingFinished.connect(
            lambda: (
                feld.text().strip() != name
                and self._spaeter(self.umbenannt, "schicht", name, feld.text())
            )
        )
        self._zeile("name", "Schicht", feld)
        self._form.addRow("Fläche", QLabel(f"{zahlentext(f'{s.flaeche_m2:,.0f}')} m²"))
        anzeige = Auswahl()
        for wort, deckkraft in SICHTBARKEIT.items():
            anzeige.addItem(wort, deckkraft)
        anzeige.setCurrentIndex(anzeige.findData(self.sichtbarkeit.get(name, 1.0)))
        anzeige.setToolTip("Betrifft nur das Bild, gerechnet wird immer mit der Fläche")
        anzeige.currentIndexChanged.connect(
            lambda _: self._spaeter(self.sichtbarkeit_gewuenscht, name, anzeige.currentData())
        )
        self._zeile("anzeige", "Anzeige", anzeige)
        text = QLabel(s.materialtext, wordWrap=True)
        self._form.addRow("Material", text)
        knopf = QPushButton("Material zuweisen …")
        knopf.clicked.connect(lambda: self._spaeter(self.material_gewuenscht, name))
        self.felder["material"] = knopf
        self._form.addRow(knopf)
        self._knopf(
            "umgruppieren", "Flächen umgruppieren …",
            lambda: self._spaeter(self.umgruppieren_gewuenscht),
        ).setToolTip("Einzelne Flächen in eine andere oder neue Schicht legen")  # fmt: skip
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
            text = s.material.eintrag.herkunft
            text += ", aus Oktaven übertragen" if aus_oktaven(s.material) else ""
            quelle = QLabel(text, wordWrap=True)
            quelle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._form.addRow("Quelle", quelle)


def _winkelliste(text: str) -> tuple[float, ...] | None:
    teile = text.replace("°", " ").replace(";", " ").split()
    return tuple(lies_zahl(t) for t in teile) or None


def _grad(wert: float) -> str:
    return zahlentext(f"{wert:.2f}".rstrip("0").rstrip("."))
