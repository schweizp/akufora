# SPDX-License-Identifier: GPL-3.0-or-later
"""Eigenschaften des gewaehlten Objekts zum Ansehen und Aendern."""

from dataclasses import replace
from datetime import date, datetime

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QWidget,
)

from akufora.direktschall import Quelle
from akufora.gehaeuse import kennungen_von
from akufora.geometrie import Raum
from akufora.gruppe import Gruppe, LineArray
from akufora.materialien import aus_oktaven
from akufora.oberflaeche import bauen, bearbeiten, besetzung
from akufora.oberflaeche.bearbeiten import (
    DURCHSICHTIG,
    FELDER,
    PEGELHINWEIS,
    RAUM,
    SUMME_DB,
    boden_unter,
    lies_zahl,
    mittelwert,
    nullpunktbezug_m,
    schichten,
)
from akufora.oberflaeche.dialoge import (
    OKTAVEN,
    Typwahl,
    ergebnisgroessentext,
    kurzliste,
    rechenzeittext,
    zahlenfeld,
)
from akufora.oberflaeche.erklaerungen import VERFAHRENSNAMEN, genauigkeitstext, hinweis
from akufora.oberflaeche.felder import Auswahl, Formular, Ganzzahlfeld, Tafel, px, reihe_ein
from akufora.oberflaeche.filterdialog import filtertext
from akufora.oberflaeche.gehaeusedialog import masstext
from akufora.oberflaeche.karte import flaechenwerte
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.publikumsbau import KLEINSTE_M, Rechteck
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.publikum import Publikumsflaeche
from akufora.saalplan import Saalplan, Teil
from akufora.schnitt import Schnittebene
from akufora.texte import zahlentext

GRENZE_M = 1e5
NULL_WEIT_M = 1e7  # Modelle in Landeskoordinaten liegen weit weg von ihrem Nullpunkt
SICHTBARKEIT = {"sichtbar": 1.0, "durchsichtig": DURCHSICHTIG, "ausgeblendet": 0.0}
TAFELN = {
    "boxen": _t("Boxen der Gruppe"),
    "elemente": _t("Elemente des Line-Arrays"),
    "ecken": _t("Eckpunkte"),
}
ABSTANDHINWEIS = _t(
    "So weit bleiben die Plätze von Wänden, Boden, Decke und Einbauten weg.\n"
    "Nachhall und Kennwerte brauchen mindestens 0,2 m. Mehr Abstand, bis 1 m, gibt ruhigere "
    "Werte."
)
ALLE = -1  # statt der Nummer eines Elements
ERGEBNISSE = ("ergebnisse", "")  # Auswahl: alle Ergebnisse zusammen, wie `bearbeiten.RAUM`
GROESSTE = 3  # so viele Ergebnisse nennt die Uebersicht einzeln
OHNE_ROHDATEN = _t(
    "Dieses Projekt kam ohne die Rohdaten der Flächen. Karten und Kennwerte sind vollständig, für "
    "Impulsantworten und Kurven einzelner Plätze das Ergebnis links mit Rechtsklick neu berechnen."
)


class Eigenschaften(QScrollArea):
    """Meldet Wuensche als Signale; das Fenster aendert das Projekt und ruft wieder `zeige`."""

    geaendert = Signal(str, str, object, str)  # Art, Name, neues Objekt, Name der Eigenschaft
    umbenannt = Signal(str, str, str)  # Art, alter und neuer Name
    streugrad = Signal(str, float)
    umgruppieren_gewuenscht = Signal()
    material_gewuenscht = Signal(str)
    box_gewuenscht = Signal(str, str)  # Art und Name
    box_import_gewuenscht = Signal(str)
    gehaeuse_gewuenscht = Signal(str, str)  # Art und Name
    ordner_gewuenscht = Signal(str)  # Ordner im Projektbaum bearbeiten
    einschalten_gewuenscht = Signal(bool)  # nur das Gewaehlte oder alle Lautsprecher
    besetzung_gewuenscht = Signal(str, str)  # Name der Flaeche und Wahl, siehe `besetzung`
    sichtbarkeit_gewuenscht = Signal(str, float)  # Schicht und Deckkraft
    platzblick_gewuenscht = Signal(str)
    filter_gewuenscht = Signal(str, str, int)  # Art, Name, Nummer des Elements oder `ALLE`
    bau_gewuenscht = Signal()  # in den Baumodus wechseln
    wand_gewuenscht = Signal(str)  # Teil, dessen Wand im Bild gewaehlt werden soll
    fehler = Signal(str)

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setWidgetResizable(True)
        self.setAccessibleName(_t("Eigenschaften"))
        self.felder: dict[str, QWidget] = {}
        self._offen: list[tuple] = []  # Wuensche, die noch auf das Ende des Ereignisses warten
        self.sichtbarkeit: dict[str, float] = {}  # Deckkraft je Schicht, setzt das Fenster
        self.raumfehler = Raum.pruefe  # das Fenster setzt eines, das sich das Ergebnis merkt
        self.staende = list  # Projekt und Varianten, setzt das Fenster
        self.dateistand = lambda: ""  # Groesse der Projektdatei als Text, setzt das Fenster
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
        self._form = Formular(inhalt)
        art, name = auswahl or ("", "")
        if art == "schicht":
            self._schicht(projekt, name)
        elif art == "ordner":
            self._ordner(projekt, name)
        elif art in FELDER:
            self._objekt(projekt, art, name)
        elif art in {"saal", "teil"}:
            self._bauteil(projekt.saalplan, art, name)
        elif art == "nullpunkt":
            self._nullpunkt(projekt, art, name)
        elif art == RAUM[0]:
            self._raum(projekt)
        elif art == "ergebnis":
            self._ergebnis(projekt, name)
        elif art == ERGEBNISSE[0]:
            self._ergebnisse(projekt)
        else:
            text = _t("Links oder im 3D-Bild ein Objekt wählen, um es zu ändern.")
            self._form.addRow(Beschriftung(text, wordWrap=True))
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

    def _textzeile(self, schluessel: str, text: str, wert: str):
        """Nur zum Nachsehen und Kopieren."""
        feld = Beschriftung(wert, wordWrap=True)
        feld.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._zeile(schluessel, text, feld)

    def _ergebnis(self, projekt: Projekt, name: str):
        """Womit, wie lange und wie gross."""
        e = projekt.ergebnisse[name]
        self._textzeile("verfahren", _t("Verfahren"), VERFAHRENSNAMEN[e.verfahren])
        ort = e.flaeche or e.schnitt or _t("Hörplätze")
        plaetze = _t("{ort}, {anzahl} Plätze", ort=ort, anzahl=zahlentext(f"{e.platzzahl:,}"))
        self._textzeile("ort", _t("Ort"), plaetze)
        if e.raster_m is not None:
            raster = zahlentext(f"{e.raster_m:g}") + " m"
            jetzt = None
            if e.flaeche in projekt.publikum or e.schnitt in projekt.schnitte:
                jetzt = projekt.raster_m(e.flaeche, e.schnitt)
            if jetzt not in (None, e.raster_m):
                jetzt = zahlentext(f"{jetzt:g}")
                raster = _t("{raster}, jetzt eingestellt: {jetzt} m", raster=raster, jetzt=jetzt)
            self._textzeile("raster", _t("Raster"), raster)
        if strahlen := e.angaben.get("strahlen"):
            self._textzeile("genauigkeit", _t("Genauigkeit"), genauigkeitstext(strahlen))
        self._textzeile("rechenzeit", _t("Rechenzeit"), rechenzeittext(e.rechenzeit_s))
        groesse = ergebnisgroessentext(*projekt.groesse_in_datei(name))
        self._textzeile("groesse", _t("Größe in der Datei"), groesse)
        version = e.programmversion or "?"
        if e.fertig_um:
            zeit = datetime.fromisoformat(e.fertig_um).astimezone()  # hiesige Uhrzeit
            stand = _t(
                "{zeit:%d.%m.%Y, %H:%M:%S} Uhr, Version {version}", zeit=zeit, version=version
            )
        else:  # Dateien bis 0.2.0
            tag = date.fromisoformat(e.datum)
            stand = _t("{tag:%d.%m.%Y}, Version {version}", tag=tag, version=version)
        self._textzeile("gerechnet", _t("Fertig gerechnet"), stand)
        if not e.mit_rohdaten:
            self._form.addRow(Beschriftung(OHNE_ROHDATEN, wordWrap=True))

    def _ergebnisse(self, projekt: Projekt):
        """Rechenzeit und Speicherbedarf aller Varianten zusammen."""
        staende = self.staende() or [projekt]
        alle = {(p.name, n): (p, e) for p in staende for n, e in p.ergebnisse.items()}
        if not alle:
            self._form.addRow(Beschriftung(_t("Hier ist noch nichts gerechnet."), wordWrap=True))
            return
        zeiten = [e.rechenzeit_s for _, e in alle.values()]
        bekannt = [t for t in zeiten if t is not None]
        dauer = rechenzeittext(sum(bekannt) if bekannt else None)
        if bekannt and len(bekannt) < len(zeiten):
            fehlen = len(zeiten) - len(bekannt)
            dauer = _t("{dauer}, {fehlen} ohne Angabe", dauer=dauer, fehlen=fehlen)
        groessen = {k: p.groesse_in_datei(k[1]) for k, (p, _) in alle.items()}
        summe = sum(g for g, _ in groessen.values())
        self._textzeile("anzahl", _t("Ergebnisse"), str(len(alle)))
        self._textzeile("rechenzeit", _t("Rechenzeit"), dauer)
        genau = all(g for _, g in groessen.values())
        self._textzeile("groesse", _t("Speicherbedarf"), ergebnisgroessentext(summe, genau))
        if datei := self.dateistand():
            self._textzeile("datei", _t("Projektdatei"), datei)
        grosse = sorted(groessen, key=lambda k: -groessen[k][0])[:GROESSTE]
        zeilen = []
        for stand, name in grosse:
            wo = f" ({stand})" if len(staende) > 1 else ""
            zeilen.append(f"{ergebnisgroessentext(*groessen[stand, name])}: {name}{wo}")
        self._textzeile("groesste", _t("Am größten"), "\n".join(zeilen))
        text = _t(
            "Nicht mehr gebrauchte Ergebnisse links anklicken und löschen, das macht die Datei "
            "beim nächsten Speichern kleiner."
        )
        if len(staende) > 1:
            text = _t("Alle Varianten zusammen.") + " " + text
        self._form.addRow(Beschriftung(text, wordWrap=True))

    def _raum(self, projekt: Projekt):
        """Masse des Raums zum Nachsehen; aendern lassen sie sich nur im Baumodus."""
        raum, plan = projekt.raum, projekt.saalplan
        if raum is None:
            text = _t(
                "Noch kein Raum. Oben „Saal bauen“ wählen oder unter Datei ein Modell importieren."
            )
            self._form.addRow(Beschriftung(text, wordWrap=True))
            return
        zeile = self._textzeile

        def zahl(schluessel, text, wert, einheit="m", stellen=2):
            zeile(schluessel, text, zahlentext(f"{wert:,.{stellen}f}") + f" {einheit}")

        if plan is None:
            ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
            laenge, breite, hoehe = np.ptp(ecken, axis=0)
            zahl("laenge", _t("Länge (x)"), laenge)
            zahl("breite", _t("Breite (y)"), breite)
            zahl("hoehe", _t("Höhe (z)"), hoehe)
        else:
            self._saalmasse(plan, zeile, zahl)
        if fehler := self.raumfehler(raum):
            zeile("huelle", _t("Hülle"), "\n".join([_t("offen"), *fehler]))
        else:
            zahl("volumen", _t("Volumen"), raum.volumen_m3, "m³", 0)
            zeile("huelle", _t("Hülle"), _t("geschlossen"))
        zahl("oberflaeche", _t("Raumoberfläche"), sum(f.flaeche_m2 for f in raum.flaechen), "m²", 0)
        zeile("flaechen", _t("Flächen"), str(len(raum.flaechen)))
        if plan is None:
            text = _t(
                "Größte Maße des Raums aus dem 3D-Modell. Seine Form lässt sich nur im "
                "Ursprungsprogramm ändern, danach neu importieren. „Saal bauen“ oben beginnt "
                "stattdessen einen neuen Saal."
            )
            self._form.addRow(Beschriftung(text, wordWrap=True))
            return
        text = _t("Hier nur zum Nachsehen. Maße und Teile ändern geht im Modus „Saal bauen“.")
        self._form.addRow(Beschriftung(text, wordWrap=True))
        self._knopf("bauen", _t("Saal bauen"), lambda: self._spaeter(self.bau_gewuenscht))

    def _saalmasse(self, plan: Saalplan, zeile, zahl):
        laenge, breite = bauen.grundmasse(plan)
        trapez = not plan.ecken_m and plan.breite_hinten_m is not None
        form = _t("trapezförmig") if trapez else _t("rechteckig")
        if plan.ecken_m:
            form = _t("frei, {anzahl} Ecken", anzahl=len(plan.ecken_m))
        zeile("grundriss", _t("Grundriss"), form)
        zahl("laenge", _t("Größte Länge") if plan.ecken_m else _t("Länge"), laenge)
        zahl("breite", _t("Größte Breite") if plan.ecken_m else _t("Breite"), breite)
        if trapez:
            zahl("hinten", _t("Breite hinten"), plan.breite_hinten_m)
        zahl("grundflaeche", _t("Grundfläche"), bauen.grundflaeche_m2(plan), "m²", 1)
        zeile("dach", _t("Decke"), bauen.DAECHER[plan.dach])
        zahl("hoehe", _t("Niedrigste Stelle") if plan.dach else _t("Höhe"), plan.hoehe_m)
        if plan.dach:
            zahl("first", _t("Höchste Stelle"), plan.first_m)
        if plan.teile:
            zeile("teile", _t("Teile"), ", ".join(t.name for t in plan.teile))

    def _namensfeld(self, art: str, name: str):
        feld = QLineEdit(name)
        feld.editingFinished.connect(
            lambda: (
                feld.text().strip() != name
                and self._spaeter(self.umbenannt, art, name, feld.text())
            )
        )
        self._zeile("name", _t("Name"), feld)

    def _objekt(self, projekt: Projekt, art: str, name: str):
        self._art, self._name = art, name
        self._wert = getattr(projekt, FELDER[art])[name]
        self._namensfeld(art, name)
        if art in {"quelle", "gruppe"}:
            self._einschalten(_t("Nur diesen"), _t("Nur diesen Lautsprecher einschalten (Solo)"))
        {
            "quelle": self._quelle, "platz": self._platz, "flaeche": self._flaeche,
            "schnitt": self._schnitt, "gruppe": self._gruppe,
        }[art]()  # fmt: skip

    def _ordner(self, projekt: Projekt, name: str):
        """Ordner im Projektbaum: Name, was darin liegt und das gemeinsame Einschalten."""
        self._namensfeld("ordner", name)
        self._einschalten(_t("Nur diese"), _t("Nur die Lautsprecher in diesem Ordner einschalten"))
        namen = projekt.lautsprecherordner()[name]
        self._textzeile("darin", _t("Lautsprecher"), "\n".join(namen))
        self._knopf(
            "ordner", _t("Ordner bearbeiten …"),
            lambda: self._spaeter(self.ordner_gewuenscht, name),
        )  # fmt: skip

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
            self._spaeter(self.fehler, fehlertext(fehler))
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
        self._winkel("azimut_grad", _t("Drehung"))
        self._winkel("elevation_grad", _t("Neigung"))
        self._winkel("rollen_grad", _t("Rollen"))
        self._ansteuerung()

    def _einschalten(self, nur: str, hinweis: str):
        """Zwei Knoepfe: nur das Gewaehlte oder alle Lautsprecher einschalten."""
        zeile = QWidget()
        reihe = QHBoxLayout(zeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        for schluessel, text, was, solo in (
            ("solo", nur, hinweis, True),
            ("alle_an", _t("Alle"), _t("Alle Lautsprecher einschalten"), False),
        ):
            knopf = QPushButton(text)
            knopf.setToolTip(klar(was))
            knopf.setAccessibleName(was)
            knopf.clicked.connect(
                lambda _=False, s=solo: self._spaeter(self.einschalten_gewuenscht, s)
            )
            reihe.addWidget(knopf)
            self.felder[schluessel] = knopf
        self._form.addRow(_t("Einschalten"), zeile)

    def _box(self):
        """Typ und Pegel, bei Gruppen gemeinsam fuer alle Boxen."""
        objekt, alle = self._wert, bearbeiten.boxen(self._wert)
        typen = kurzliste(bearbeiten.boxtypen())
        typ = Typwahl(typen)
        muster = {id(q.richtcharakteristik) for q in alle}
        q = alle[0]
        jetzt = [i for i, m in enumerate(typen.values()) if len(muster) == 1 and id(m) in muster]
        if not jetzt:  # die Kopie im Projekt, auch ohne Eintrag in der Datenbank
            name = q.lautsprecher.name if q.lautsprecher else _t("eigene Richtcharakteristik")
            typ.insertItem(
                0,
                _t(
                    "{muster} (im Projekt)", muster=name if len(muster) == 1 else _t("verschiedene")
                ),
                None,
            )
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
        self._zeile("typ", _t("Typ"), typ)
        if namen := dict.fromkeys(
            b.lautsprecher.hersteller.strip() for b in alle if b.lautsprecher
        ):
            text = ", ".join(filter(None, namen)) or _t("nicht angegeben")
            self._textzeile("hersteller", _t("Hersteller"), text)
        name = self._name
        self._knopf(
            "datenbank", _t("Aus der Datenbank wählen …"),
            lambda: self._spaeter(self.box_gewuenscht, self._art, name),
        )  # fmt: skip
        importieren = QPushButton(_t("Lautsprecherdaten importieren …"))
        importieren.clicked.connect(lambda: self._spaeter(self.box_import_gewuenscht, self._name))
        self._form.addRow(importieren)
        if len(muster) == 1 and q.lautsprecher and kennungen_von(q.lautsprecher):
            text = masstext(self._projekt.gehaeuse_von(q.lautsprecher))
            self._zeile("masse", _t("Gehäuse"), Beschriftung(text, wordWrap=True))
            self._knopf(
                "gehaeuse", _t("Gehäuse und 3D-Modell …"),
                lambda: self._spaeter(self.gehaeuse_gewuenscht, self._art, name),
            )  # fmt: skip
        pegel = {float(b.pegel_1m_db) if np.ndim(b.pegel_1m_db) == 0 else None for b in alle}
        if len(pegel) == 1 and None not in pegel:
            je_terz = pegel.pop()
            self._zahl(
                "pegel",
                _t("Pegel in 1 m") if len(alle) == 1 else _t("Pegel je Box"),
                je_terz + SUMME_DB,
                lambda x: bearbeiten.mit_boxen(
                    objekt, lambda b: replace(b, pegel_1m_db=x - SUMME_DB)
                ),
                0,
                200,
                stellen=1,
                schritt=1,
                einheit="dB(A)",
            )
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
            "verstaerkung", _t("Verstärkung"), objekt.verstaerkung_db,
            lambda x: replace(objekt, verstaerkung_db=x), -100, 60, stellen=1, schritt=1,
            einheit="dB",
        )  # fmt: skip
        self._zahl(
            "verzoegerung", _t("Verzögerung"), 1e3 * objekt.verzoegerung_s,
            lambda x: replace(objekt, verzoegerung_s=x / 1e3), 0, 5000, einheit="ms",
        )  # fmt: skip
        polung = QCheckBox(_t("umgekehrt"), checked=objekt.invertiert)
        polung.toggled.connect(
            lambda an: self._aendere("polung", lambda: replace(objekt, invertiert=an))
        )
        self._zeile("polung", _t("Polarität"), polung)
        texte = "\n".join(filtertext(f) for f in objekt.filter) or _t("keine")
        self._form.addRow(_t("Filter"), Beschriftung(texte, wordWrap=True))
        self._knopf("filter", _t("EQ und Weichen …"), lambda: self._wuensche_filter(ALLE))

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
        self._knopf(
            "platzblick", _t("Blick von hier"), lambda: self.platzblick_gewuenscht.emit(name)
        )

    def _gruppe(self):
        if isinstance(self._wert, LineArray):
            self._line_array()
            return
        g: Gruppe = self._wert
        self._box()
        self._ort(g.position_m, lambda ort: replace(g, position_m=ort))
        self._winkel("azimut_grad", _t("Drehung"))
        self._ansteuerung()
        self._form.addRow(Beschriftung(_t("Boxen, Orte ab dem Nullpunkt der Gruppe, x ist vorne:"),
                                 wordWrap=True))  # fmt: skip
        namen, boxen = list(g.quellen), list(g.quellen.values())
        zeilen = [
            [*(zahlentext(f"{x:.2f}") for x in q.position_m), _grad(q.azimut_grad),
             zahlentext(f"{q.verstaerkung_db:.1f}"), zahlentext(f"{1e3 * q.verzoegerung_s:.2f}"),
             _t("ja") if q.invertiert else _t("nein")]
            for q in boxen
        ]  # fmt: skip

        def setze(i, j, text):
            q = boxen[i]
            if j == 6:
                if text.strip().casefold() not in {_t("ja"), _t("nein")}:
                    raise ValueError(_t("Umgepolt: bitte ja oder nein eintragen."))
                neu = {"invertiert": text.strip().casefold() == _t("ja")}
            elif j < 3:
                neu = {"position_m": (*q.position_m[:j], lies_zahl(text), *q.position_m[j + 1 :])}
            elif j == 5:
                if (zeit := lies_zahl(text)) < 0:
                    raise ValueError(_t("Die Verzögerung darf nicht negativ sein."))
                neu = {"verzoegerung_s": zeit / 1e3}
            else:
                neu = {("azimut_grad", "verstaerkung_db")[j - 3]: lies_zahl(text)}
            return replace(g, quellen={**g.quellen, namen[i]: replace(q, **neu)})

        koepfe = [
            _t("x in m"),
            _t("y in m"),
            _t("z in m"),
            _t("Drehung"),
            _t("Gain dB"),
            _t("Delay ms"),
            _t("umgepolt"),
        ]
        self._tafel("boxen", koepfe, zeilen, setze, namen)

    def _line_array(self):
        a: LineArray = self._wert
        self._box()
        anzahl = Ganzzahlfeld(minimum=1, maximum=64, value=a.anzahl)
        anzahl.setKeyboardTracking(False)
        anzahl.valueChanged.connect(
            lambda n: self._aendere("anzahl", lambda: bearbeiten.mit_anzahl(a, n))
        )
        self._zeile("anzahl", _t("Elemente"), anzahl)
        self._zahl("hoehe", _t("Elementhöhe"), a.hoehe_m, lambda x: replace(a, hoehe_m=x), 0.05, 3,
                   stellen=3, schritt=0.01, einheit="m")  # fmt: skip
        self._ort(a.position_m, lambda ort: replace(a, position_m=ort))
        self.felder["z"].setToolTip(_t("Vordere Oberkante des obersten Elements"))
        self._winkel("azimut_grad", _t("Drehung"))
        self._winkel("neigung_grad", _t("Neigung oben"))
        unten = zahlentext(f"{a.unterkante_m:.2f}")
        self._form.addRow(_t("Unterkante"), Beschriftung(_t("{unten} m hoch", unten=unten)))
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

        self._form.addRow(
            Beschriftung(_t("Elemente von oben, Winkel zum Element darüber:"), wordWrap=True)
        )
        tafel = self._tafel(
            "elemente", [_t("Winkel"), _t("Neigung"), _t("Gain dB"), _t("Filter")], zeilen, setze
        )
        self._knopf(
            "elementfilter", _t("Filter des gewählten Elements …"),
            lambda: self._wuensche_filter(max(tafel.currentRow(), 0)),
        )  # fmt: skip
        erlaubt = QLineEdit("; ".join(_grad(w) for w in a.erlaubte_splay_grad or ()))
        erlaubt.setPlaceholderText(_t("alle, sonst z. B. 0; 1; 2,5; 5"))
        erlaubt.setToolTip(_t("Winkel, die das Flugwerk zulässt. Andere lehnt das Programm ab."))

        def setze_erlaubte():
            neu = _winkelliste(erlaubt.text())
            return replace(a, erlaubte_splay_grad=neu)

        erlaubt.editingFinished.connect(
            lambda: erlaubt.isModified() and self._aendere("erlaubt", setze_erlaubte)
        )
        self._zeile("erlaubt", _t("Flugwerk"), erlaubt)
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
            return replace(f, **angaben)

        self._besetzung(f)
        self._zahl("hoehe", _t("Ohrhöhe"), f.hoehe_m, lambda x: neu(hoehe_m=x), 0, 3, einheit="m")
        self._zahl(
            "raster", _t("Raster"), f.raster_m, lambda x: neu(raster_m=x), 0.1, 20, einheit="m"
        )
        groesse = _t(
            "{flaeche_m2} m², {punkte_m} Plätze",
            flaeche_m2=zahlentext(f"{f.flaeche_m2:.0f}"),
            punkte_m=len(f.punkte_m),
        )
        self._form.addRow(_t("Größe"), Beschriftung(groesse))
        if r := Rechteck.aus(f.ecken_m):
            self._rechteck(r, lambda **masse: neu(ecken_m=r.mit(**masse).ecken_m))
        self._form.addRow(
            Beschriftung(_t("Auch im 3D-Bild: an den Würfeln ziehen."), wordWrap=True)
        )
        self._kennwerte()
        self._ecken(f.ecken_m, lambda ecken: neu(ecken_m=ecken))

    def _besetzung(self, f: Publikumsflaeche):
        """Womit im Umriss gerechnet wird; ohne Raum ist das ohne Bedeutung."""
        p, name = self._projekt, self._name
        if p.raum is None:
            return
        wahl, jetzt = Auswahl(), besetzung.kennung(f.material)
        wahl.addItem(_t("Wie der Boden"), besetzung.WIE_BODEN)
        for kennung, text in besetzung.STUHLREIHEN.items():
            wahl.addItem(text, kennung)
        if jetzt == besetzung.ANDERES:
            wahl.addItem(f.material.name, "jetzt")
            wahl.setCurrentIndex(wahl.count() - 1)
        else:
            wahl.setCurrentIndex(wahl.findData(jetzt))
        wahl.addItem(_t("Anderes Material …"), besetzung.ANDERES)
        wahl.setToolTip(_t("Womit Akufora innerhalb der Fläche rechnet, statt mit dem Boden"))
        wahl.activated.connect(
            lambda nr: (
                wahl.itemData(nr) != "jetzt"
                and self._spaeter(self.besetzung_gewuenscht, name, wahl.itemData(nr))
            )
        )
        self._zeile("besetzung", _t("Besetzung"), wahl)
        text = ""
        if name in p.ohne_boden():
            text = _t(
                "Achtung: Darunter liegt kein freier Boden, das Material lässt sich nicht "
                "einsetzen. Fläche verschieben oder „Wie der Boden“ wählen."
            )
        elif besetzung.auf_blankem_boden(p.raum, f):
            text = _t(
                "Achtung: Gerechnet wird mit dem blanken Boden. Das gilt nur für den leeren Saal "
                "ohne Stühle."
            )
        elif f.material is not None:
            text = f"{f.material.name}, {besetzung.alphatext(f.material)}"
        if text:
            feld = Beschriftung(text, wordWrap=True)
            self.felder["besetzungstext"] = feld
            self._form.addRow(feld)

    def _rechteck(self, r: Rechteck, setze):
        """Masse einer rechteckigen Publikumsflaeche; ihre Mitte bleibt dabei stehen."""
        x, y, _ = r.mitte_m
        self._zahl("laenge", _t("Länge"), r.laenge_m, lambda w: setze(laenge_m=w), KLEINSTE_M, 1000,
                   einheit="m")  # fmt: skip
        self._zahl("breite", _t("Breite"), r.breite_m, lambda w: setze(breite_m=w),
                   KLEINSTE_M, 1000, einheit="m")  # fmt: skip
        self._zahl("mitte x", _t("Mitte x"), x, lambda w: setze(mitte_m=(w, y)), einheit="m")
        self._zahl("mitte y", _t("Mitte y"), y, lambda w: setze(mitte_m=(x, w)), einheit="m")
        if r.waagrecht:
            self._zahl("drehung", _t("Drehung"), r.drehung_grad, lambda w: setze(drehung_grad=w),
                       -180, 180, einheit="°")  # fmt: skip
            self.felder["drehung"].setToolTip(_t("Richtung der Länge, 0° ist längs der x-Achse"))

    def _kennwerte(self):
        """Boden und Kennwerte einer Publikumsflaeche, nur zum Lesen."""
        p = self._projekt
        if boden := boden_unter(p.raum, self._wert):
            schicht = schichten(p.raum)
            alpha = {n: mittelwert(schicht[n].material.absorptionsgrad) for n in boden}
            texte = [f"{n} (α = {zahlentext(f'{a:.2f}')})" for n, a in alpha.items()]
            feld = Beschriftung(", ".join(texte), wordWrap=True)
            feld.setToolTip(_t("Schicht unter dem Publikum, Absorptionsgrad bei 500 Hz und 1 kHz"))
            self._form.addRow(_t("Boden"), feld)
        alle = flaechenwerte(p, self._name, self._gegen)
        if not alle:
            text = _t(
                "Noch keine Kennwerte: rechts unter Orte „{name}“ wählen und rechnen.",
                name=self._name,
            )
            self._form.addRow(Beschriftung(text, wordWrap=True))
        for name, zeilen in alle.items():
            tafel, titel = QWidget(), Beschriftung(name, wordWrap=True)
            gitter = QGridLayout(tafel)
            gitter.setContentsMargins(0, 0, 0, 6)
            gitter.setVerticalSpacing(2)
            gitter.setColumnStretch(0, 1)
            schrift = titel.font()
            schrift.setBold(True)
            titel.setFont(schrift)
            gitter.addWidget(titel, 0, 0, 1, 3)
            if zeilen is None:
                gitter.addWidget(Beschriftung(_t("Veraltet, bitte neu rechnen.")), 1, 0, 1, 3)
            for i, zeile in enumerate(
                [("", _t("Mittel"), _t("Bereich")), *zeilen] if zeilen else []
            ):
                for j, text in enumerate(zeile):
                    feld = Beschriftung(text, wordWrap=j == 0)
                    feld.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    if i:
                        feld.setToolTip(klar(hinweis(zeile[0].split()[0])))
                    if j:
                        feld.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
                    gitter.addWidget(feld, i + 1, j)
            self._form.addRow(tafel)

    def _ecken(self, ecken_m: np.ndarray, setze):
        def lies(i, j, text):
            ecken = ecken_m.copy()
            ecken[i, j] = lies_zahl(text)
            return setze(ecken)

        self._form.addRow(Beschriftung(_t("Eckpunkte am Boden")))
        zeilen = [[zahlentext(f"{x:.2f}") for x in ecke] for ecke in ecken_m]
        tafel = self._tafel("ecken", [_t("x in m"), _t("y in m"), _t("z in m")], zeilen, lies)
        tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        dazu, weg, knoepfe = (
            QPushButton(_t("Ecke einfügen")),
            QPushButton(_t("Ecke löschen")),
            QWidget(),
        )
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
            self._zahl(
                "hoehe", _t("Höhe z"), s.hoehe_m, lambda x: replace(s, hoehe_m=x), einheit="m"
            )
        else:
            for feld, text in (("von_m", _t("Von")), ("bis_m", _t("Bis"))):
                for i, achse in enumerate("xy"):
                    ort = getattr(s, feld)
                    self._zahl(
                        f"{feld} {achse}", f"{text} {achse}", ort[i], einheit="m",
                        setze=lambda x, f=feld, o=ort, i=i: replace(
                            s, **{f: (*o[:i], x, *o[i + 1 :])}
                        ),
                    )  # fmt: skip
        self._zahl("raster", _t("Raster"), s.raster_m, lambda x: replace(s, raster_m=x), 0.05, 20,
                   einheit="m")  # fmt: skip
        self._zahl("abstand", _t("Abstand zu Flächen"), s.abstand_m,
                   lambda x: replace(s, abstand_m=x), 0, 5, einheit="m")  # fmt: skip
        self.felder["abstand"].setToolTip(ABSTANDHINWEIS)
        if s.abstand_m < bearbeiten.KLEINSTER_RADIUS_M:
            text = _t("Unter 0,2 m Abstand lassen sich Nachhall und Kennwerte nicht rechnen.")
            self._form.addRow(Beschriftung(text, wordWrap=True))
        hinweis = Beschriftung(
            _t("Verschieben auch im 3D-Bild: am Würfel der Ebene ziehen."), wordWrap=True
        )
        self._form.addRow(hinweis)

    def _nullpunkt(self, projekt: Projekt, art: str, name: str):
        """Lage ab der Mitte der Stirnwand; gemeldet wird sie als neues Objekt (x, y)."""
        self._art, self._name = art, name
        x, y = (-nullpunktbezug_m(projekt)).tolist()
        plan = projekt.saalplan
        self._zahl("laengs", _t("Ab der Stirnwand") if plan else _t("Ab vorderem Rand"), x,
                   lambda w: (w, y), -NULL_WEIT_M, NULL_WEIT_M, schritt=0.5,
                   einheit="m")  # fmt: skip
        self._zahl("quer", _t("Rechts der Mitte"), y, lambda w: (x, w),
                   -NULL_WEIT_M, NULL_WEIT_M, schritt=0.5, einheit="m")  # fmt: skip
        knopf = self._knopf(
            "mittig", _t("Auf die Mittellinie"), lambda: self._aendere("mittig", lambda: (x, 0.0))
        )
        knopf.setEnabled(abs(y) > 5e-5)
        text = _t("Ab hier zählen alle Koordinaten: x nach hinten, y nach rechts, z nach oben. ")
        text += _t(
            "Beim Verschieben bleibt alles an seinem Platz, nur die Zahlen ändern sich, auch "
        )
        text += _t("in den Varianten. Ergebnisse bleiben gültig.")
        if not plan:
            text += _t(" Der vordere Rand ist der mit dem kleinsten x.")
        self._form.addRow(Beschriftung(text, wordWrap=True))

    # Baumodus

    def _bauteil(self, plan: Saalplan, art: str, name: str):
        self._art, self._name = art, name
        if art == "saal":
            self._wert = plan
            self._saal(plan)
            return
        teil = self._wert = bauen.finde(plan, name)
        feld = QLineEdit(name)
        feld.setToolTip(_t("So heißt später die Schicht, der ein Material zugewiesen wird"))
        feld.editingFinished.connect(
            lambda: (
                feld.text().strip() != name
                and self._spaeter(self.umbenannt, art, name, feld.text())
            )
        )
        self._zeile("name", _t("Name"), feld)
        self._form.addRow(_t("Art"), Beschriftung(bauen.ARTEN[teil.art][0]))
        for schluessel, wert in teil.masse.items():
            self._teilmass(plan, teil, schluessel, wert)

    def _saal(self, plan: Saalplan):
        von, bis = bauen.SAALMASS_M

        def mass(schluessel, text, wert, feld):
            self._zahl(schluessel, text, wert, lambda x: bauen.setze_masse(plan, **{feld: x}),
                       von, bis, schritt=0.5, einheit="m")  # fmt: skip

        frei = QCheckBox(_t("frei, mit einzelnen Ecken"), checked=bool(plan.ecken_m))
        frei.setToolTip(
            _t("Zurück zum Rechteck gelten wieder Länge und Breite von vorher")
            if plan.ecken_m
            else _t(
                "Für L-förmige, schräge oder verwinkelte Säle. Beginnt mit dem jetzigen Grundriss"
            )
        )
        frei.toggled.connect(
            lambda an: self._aendere("frei", plan.mit_ecken if an else plan.ohne_ecken)
        )
        self._zeile("frei", _t("Grundriss"), frei)
        if plan.ecken_m:
            self._saalecken(plan)
        else:
            mass("laenge", _t("Länge"), plan.laenge_m, "laenge_m")
            mass("breite", _t("Breite"), plan.breite_m, "breite_m")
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
        gitter.addWidget(Beschriftung("x, m"), 0, 1)
        gitter.addWidget(Beschriftung("y, m"), 0, 2)
        for nr, ort in enumerate(plan.ecken_m, 1):
            gitter.addWidget(Beschriftung(str(nr)), nr, 0)
            for i, achse in enumerate("xy"):
                von, bis = -weit * i - null[i], weit - null[i]
                feld = zahlenfeld(ort[i] - null[i], von, bis, schritt=0.5)
                feld.setMinimumWidth(px(self, 74))
                feld.setMaximumWidth(px(self, 90))
                feld.setAccessibleName(_t("Ecke {nr} {achse} in m", nr=nr, achse=achse))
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
                self._eckknopf(
                    plan,
                    gitter,
                    nr,
                    3,
                    "+",
                    _t("Neue Ecke zwischen {nr} und {nr2}", nr=nr, nr2=nr + 1),
                    lambda nr=nr: plan.fuege_ecke_ein(nr),
                )
            if 1 < nr < letzte:
                weg = self._eckknopf(plan, gitter, nr, 4, "−", _t("Ecke {nr} löschen", nr=nr),
                                     lambda nr=nr: plan.loesche_ecke(nr))  # fmt: skip
                weg.setEnabled(letzte > 3)
        self._form.addRow(inhalt)
        text = _t(
            "x zählt nach hinten, y nach rechts, beide ab dem Nullpunkt. Ecke 1 ist das linke "
        )
        text += _t(
            "Ende der Stirnwand, die letzte das rechte; beide lassen sich nur seitlich schieben."
        )
        self._form.addRow(Beschriftung(text, wordWrap=True))

    def _eckknopf(self, plan, gitter, zeile: int, spalte: int, zeichen: str, text: str, baue):
        knopf = QToolButton(text=zeichen, toolTip=text)
        knopf.setAccessibleName(text)
        # Mit der Zahl der Ecken ist jeder Druck ein eigener Schritt fuer Rueckgaengig
        schluessel = _t(
            "{zeichen}{zeile} von {ecken_m}",
            zeichen=zeichen,
            zeile=zeile,
            ecken_m=len(plan.ecken_m),
        )
        knopf.clicked.connect(lambda: self._aendere(schluessel, baue))
        self.felder[f"{zeichen}{zeile}"] = knopf
        gitter.addWidget(knopf, zeile, spalte)
        return knopf

    def _hinten(self, plan: Saalplan, mass):
        trapez = plan.breite_hinten_m is not None
        haken = QCheckBox(_t("anders breit als vorn"), checked=trapez)
        haken.toggled.connect(
            lambda an: self._aendere(
                "trapez", lambda: replace(plan, breite_hinten_m=plan.breite_m if an else None)
            )
        )
        self._zeile("trapez", _t("Hinten"), haken)
        if trapez:
            mass("hinten", _t("Breite hinten"), plan.breite_hinten_m, "breite_hinten_m")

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
        self._zeile("dach", _t("Decke"), dach)
        mass("hoehe", _t("Niedrigste Stelle") if plan.dach else _t("Höhe"), plan.hoehe_m, "hoehe_m")
        if plan.dach:
            mass("first", _t("Höchste Stelle"), plan.first_m, "first_m")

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
            self._zeile(schluessel, _t("Wand"), feld)
            self._knopf(
                "wand_im_bild",
                _t("Wand im Bild wählen"),
                lambda: self._spaeter(self.wand_gewuenscht, teil.name),
            ).setToolTip(
                _t("Dann im Grundriss, im Längsschnitt oder im 3D-Bild auf die Wand klicken")
            )
        elif schluessel == "rund":
            feld = QCheckBox(_t("rund"), checked=wert)
            feld.toggled.connect(lambda an: self._aendere(schluessel, lambda: setze(an)))
            self._zeile(schluessel, _t("Form"), feld)
        elif schluessel not in ("abstand_m", "ende_m") or teil.art != "rang" or seite != "hinten":
            text, von, bis = bauen.MASSE[schluessel]
            if (
                plan.ecken_m
                and seite not in (None, "vorn")
                and schluessel in ("abstand_m", "ende_m")
            ):
                text = _t("Abstand von Ecke {seite}", seite=int(seite) + (schluessel == "ende_m"))
            if teil.art == "wandfeld":  # was ein Feld bedeutet, haengt an Art und Wand
                if schluessel == "abstand_m" and seite in ("vorn", "hinten"):
                    text = _t("Abstand von links")
                text = _t("Breite") if schluessel == "laenge_m" else text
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
        self._zeile("name", _t("Schicht"), feld)
        self._form.addRow(_t("Fläche"), Beschriftung(f"{zahlentext(f'{s.flaeche_m2:,.0f}')} m²"))
        anzeige = Auswahl()
        for wort, deckkraft in SICHTBARKEIT.items():
            anzeige.addItem(wort, deckkraft)
        anzeige.setCurrentIndex(anzeige.findData(self.sichtbarkeit.get(name, 1.0)))
        anzeige.setToolTip(_t("Betrifft nur das Bild, gerechnet wird immer mit der Fläche"))
        anzeige.currentIndexChanged.connect(
            lambda _: self._spaeter(self.sichtbarkeit_gewuenscht, name, anzeige.currentData())
        )
        self._zeile("anzeige", _t("Anzeige"), anzeige)
        text = Beschriftung(s.materialtext, wordWrap=True)
        self._form.addRow(_t("Material"), text)
        knopf = QPushButton(_t("Material zuweisen …"))
        knopf.clicked.connect(lambda: self._spaeter(self.material_gewuenscht, name))
        self.felder["material"] = knopf
        self._form.addRow(knopf)
        self._knopf(
            "umgruppieren", _t("Flächen umgruppieren …"),
            lambda: self._spaeter(self.umgruppieren_gewuenscht),
        ).setToolTip(_t("Einzelne Flächen in eine andere oder neue Schicht legen"))  # fmt: skip
        if s.zugewiesen:
            alpha = np.broadcast_to(s.material.absorptionsgrad, 28)
            zeilen = [f"{f} Hz: {zahlentext(f'{alpha[nr]:.2f}')}" for f, nr in OKTAVEN.items()]
            self._form.addRow(_t("Absorption"), Beschriftung("\n".join(zeilen)))
        else:
            hinweis = _t("Bis dahin rechnet das Programm mit Absorptionsgrad 0,10.")
            self._form.addRow(Beschriftung(hinweis, wordWrap=True))
        streu = zahlenfeld(mittelwert(s.material.streugrad), 0, 1, schritt=0.05)
        streu.setToolTip(
            _t("0,05 für glatte Flächen, 0,3 bis 0,7 für Publikum und starke Gliederung")
        )
        streu.valueChanged.connect(lambda x: self._spaeter(self.streugrad, name, x))
        self._zeile("streugrad", _t("Streugrad"), streu)
        if np.ndim(s.material.streugrad) and np.ptp(s.material.streugrad) > 0:
            hinweis = _t("Je Terz verschieden, hier das Mittel bei 500 Hz und 1 kHz. ")
            hinweis += _t("Eine Änderung gilt für alle Terzen.")
            self._form.addRow(Beschriftung(hinweis, wordWrap=True))
        if s.material.eintrag and s.zugewiesen:
            text = s.material.eintrag.herkunft
            text += _t(", aus Oktaven übertragen") if aus_oktaven(s.material) else ""
            quelle = Beschriftung(text, wordWrap=True)
            quelle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._form.addRow(_t("Quelle"), quelle)


def _winkelliste(text: str) -> tuple[float, ...] | None:
    teile = text.replace("°", " ").replace(";", " ").split()
    return tuple(lies_zahl(t) for t in teile) or None


def _grad(wert: float) -> str:
    return zahlentext(f"{wert:.2f}".rstrip("0").rstrip("."))
