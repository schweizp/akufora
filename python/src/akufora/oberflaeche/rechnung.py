# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechnet im eigenen Prozess: Das Fenster bleibt bedienbar, Abbrechen wirkt sofort."""

import multiprocessing
import pickle
import shutil
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from akufora import fortschritt, webansicht
from akufora.kalibrierung import Kalibrierung
from akufora.materialeinfluss import Materialeinfluss
from akufora.oberflaeche.bearbeiten import KLEINSTER_RADIUS_M, RADIUS_M, sabine_s
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Ergebnis, Projekt
from akufora.sammelimport import Sammelergebnis, importiere_sammlung
from akufora.texte import zahlentext
from akufora.wellenfilm import Wellenfilm

STUECK_BYTES = 64 * 2**20  # auf einmal durchs Rohr: Windows nimmt hoechstens 4 GB an
ENDE_S = 5.0  # so lange darf der Prozess nach seinem Ergebnis noch aufraeumen


def empfangsradius_m(projekt: Projekt, flaeche: str | None = None, schnitt: str | None = None):
    """Radius, mit dem keine Empfangskugel eine Raumflaeche schneidet, hoechstens 1 m.

    ValueError, wenn ein Platz naeher als 0,2 m an einer Flaeche liegt.
    """
    if projekt.raum is None:
        raise ValueError(_t("Diese Rechnung braucht einen Raum."))
    if flaeche or schnitt:
        punkte = projekt._ort(flaeche, schnitt).punkte_m
    else:
        punkte = np.array(list(projekt.punkte_m.values()), dtype=float)
    abstand = min(f.entfernung_m(punkte).min() for f in projekt.raum.flaechen)
    if abstand < KLEINSTER_RADIUS_M - 1e-9:
        text = zahlentext(f"{abstand:.2f}")
        if schnitt:
            raise ValueError(
                _t(
                    "Die Schnittebene „{schnitt}“ reicht bis {text} m an eine Wand, den Boden oder "
                    "einen Einbau heran. Für dieses Verfahren braucht es mindestens 0,2 m: Ebene "
                    "links anklicken und unter Eigenschaften „Abstand zu Flächen“ eintragen.",
                    schnitt=schnitt,
                    text=text,
                )
            )
        raise ValueError(
            _t(
                "Ein Hörplatz liegt nur {text} m von einer Wand, dem Boden oder einem Einbau "
                "entfernt. Für dieses Verfahren braucht es mindestens 0,2 m.",
                text=text,
            )
        )
    return min(RADIUS_M, 0.99 * float(abstand))


def bytes_je_platz(projekt: Projekt, verfahren: str) -> float:
    """Ungefaehrer Speicherbedarf eines Ergebnisses je Hoerplatz.

    Die Kurven laufen rund anderthalb Nachhallzeiten: je ms und Terz 4 Byte, bei der
    Impulsantwort 4 Byte je Abtastwert (48 kHz). Reine Pegel zaehlen kaum.
    """
    if verfahren not in {"energie_zeit_kurve", "impulsantwort"} or projekt.raum is None:
        return 28 * 8
    dauer_s = 1.5 * (sabine_s(projekt.rechenraum) or 2.0)
    return dauer_s * (48_000 * 4 if verfahren == "impulsantwort" else 1000 * 28 * 4)


def pruefe_abstand(projekt: Projekt, flaeche: str | None = None, schnitt: str | None = None):
    """ValueError mit den Namen, wenn ein Platz genau auf einem Lautsprecher liegt."""
    if flaeche or schnitt:
        punkte, namen = projekt._ort(flaeche, schnitt).punkte_m, None
    else:
        punkte, namen = np.array(list(projekt.punkte_m.values()), dtype=float), [*projekt.punkte_m]
    for box, quelle in projekt.aktive_quellen().items():
        treffer = np.flatnonzero((punkte == np.asarray(quelle.position_m)).all(axis=1))
        if len(treffer):
            platz = (
                _t("Der Hörplatz „{namen}“", namen=namen[treffer[0]]) if namen else _t("Ein Platz")
            )
            platz += "" if namen else _t(" von „{wert}“", wert=flaeche or schnitt)
            wen = _t("Bitte einen von beiden") if namen else _t("Bitte den Lautsprecher")
            raise ValueError(
                _t(
                    "{platz} liegt genau auf dem Lautsprecher „{box}“. {wen} verschieben.",
                    platz=platz,
                    box=box,
                    wen=wen,
                )
            )


def _kopie(projekt: Projekt, ergebnisse: dict) -> Projekt:
    """Fuer den anderen Prozess, ohne die Varianten mit ihren Ergebnissen."""
    return replace(projekt, ergebnisse=ergebnisse, varianten=[])


def _rechne(projekt: Projekt, name: str, angaben: dict) -> Ergebnis:
    return projekt.berechne(name, **angaben)


def _berichte(projekt: Projekt, pfad: Path, angaben: dict) -> Path:
    # Die Kopie hat bei Boxdaten eine andere Pruefsumme; alle Ergebnisse hier sind aktuell
    for name, e in projekt.ergebnisse.items():
        projekt.ergebnisse[name] = replace(e, eingabe=projekt.eingabe_zu(e))
    if (einfluss := projekt.materialeinfluss) is not None:
        projekt.materialeinfluss = replace(einfluss, eingabe=projekt.pruefsumme())
    projekt.erstelle_report(pfad, list(projekt.ergebnisse), **angaben)
    return pfad


def _importiere(quellen: list[Path], ersetzen: bool, ablage: Path) -> Sammelergebnis:
    return importiere_sammlung(quellen, ersetzen=ersetzen, ablage=ablage)


def _sende(rohr, wert):
    """Felder gehen einzeln und in Stuecken: weniger Speicher, und die Groesse ist egal."""
    felder = []
    kopf = pickle.dumps(wert, protocol=5, buffer_callback=felder.append)
    felder = [feld.raw() for feld in felder]
    rohr.send(("fertig", (kopf, [feld.nbytes for feld in felder])))
    for feld in felder:
        for ab in range(0, feld.nbytes, STUECK_BYTES):
            rohr.send_bytes(feld[ab : ab + STUECK_BYTES])


def _empfange(rohr, kopf: bytes, groessen: list[int]):
    felder = []
    for groesse in groessen:
        feld, ab = bytearray(groesse), 0
        while ab < groesse:
            ab += rohr.recv_bytes_into(feld, ab)
        felder.append(feld)
    return pickle.loads(kopf, buffers=felder)


def _fuehre_aus(rohr, aufgabe, werte):
    fortschritt.empfange(lambda schritt, anteil: rohr.send(("stand", (schritt, anteil))))
    try:
        _sende(rohr, aufgabe(*werte))
    except MemoryError:
        rohr.send(("fehler", _t("Der Arbeitsspeicher reicht für diese Rechnung nicht aus.")))
    except Exception as fehler:
        rohr.send(("fehler", fehlertext(fehler)))


class _Auftrag:
    """Eine Aufgabe im eigenen Prozess; sie bekommt Kopien der Werte vom Zeitpunkt des Starts."""

    wort = _t("Die Rechnung")

    def __init__(self, name: str, aufgabe, *werte):
        self.name = name
        self.stand: tuple[str, float | None] = ("", None)  # Schritt und Anteil, laut `abfrage`
        umgebung = multiprocessing.get_context("spawn")  # auf allen Systemen gleich
        self._rohr, anderes = umgebung.Pipe(duplex=False)
        self._prozess = umgebung.Process(
            target=_fuehre_aus, args=(anderes, aufgabe, werte), daemon=True
        )
        self._prozess.start()
        anderes.close()

    def abfrage(self):
        """Rueckgabe der Aufgabe, None, solange sie laeuft.

        Scheitert sie, folgt ein RuntimeError mit dem Grund.
        """
        lebt = self._prozess.is_alive()  # vor dem Blick ins Rohr, sonst ginge ein Ergebnis verloren
        try:
            art, inhalt = "stand", self.stand
            while art == "stand":
                self.stand = inhalt
                if self._rohr.poll():
                    art, inhalt = self._rohr.recv()
                elif lebt:
                    return None
                else:
                    raise EOFError
            if art == "fertig":
                inhalt = _empfange(self._rohr, *inhalt)
        except (EOFError, OSError):
            self._prozess.join(ENDE_S)
            code = self._prozess.exitcode
            self._rohr.close()
            raise RuntimeError(
                _t("{wort} ist abgestürzt (Code {code}).", wort=self.wort, code=code)
            ) from None
        self._prozess.join(ENDE_S)
        self._rohr.close()
        if art == "fehler":
            raise RuntimeError(inhalt)
        return inhalt

    def brich_ab(self):
        self._prozess.terminate()
        self._prozess.join(ENDE_S)
        self._rohr.close()


class Rechnung(_Auftrag):
    """Laufende Rechnung `Projekt.berechne(name, **angaben)`.

    Es gilt der Stand des Projekts beim Start. Aendert es sich danach, ist das Ergebnis veraltet.
    """

    def __init__(self, projekt: Projekt, name: str, **angaben):
        self.projekt = projekt
        # Schon hier: Nach dem Kopieren ergaeben Boxdaten eine andere Pruefsumme
        self._eingabe = projekt.pruefsumme(angaben.get("flaeche"), angaben.get("schnitt"))
        super().__init__(name, _rechne, _kopie(projekt, {}), name, angaben)

    def abfrage(self) -> Ergebnis | None:
        """Legt das fertige Ergebnis auch im Projekt ab."""
        ergebnis = super().abfrage()
        if ergebnis is not None:
            ergebnis = replace(ergebnis, eingabe=self._eingabe)
            self.projekt.ergebnisse[self.name] = ergebnis
            self.projekt.offen.pop(self.name, None)
        return ergebnis


class Reportlauf(_Auftrag):
    """Schreibt den Report mit den genannten, noch aktuellen Ergebnissen; Rueckgabe: sein Pfad.

    Die Rohdaten der Flaechen, oft mehrere GB, braucht er nicht: Sie bleiben hier.
    """

    def __init__(self, projekt: Projekt, pfad: Path, ergebnisse: list[str], **angaben):
        wahl = {name: projekt.ergebnisse[name] for name in ergebnisse}
        kopie = _kopie(projekt, wahl).ohne_rohdaten()
        kopie.materialeinfluss = projekt.aktueller_materialeinfluss()
        super().__init__(_t("Report"), _berichte, kopie, pfad, angaben)


def berichte(projekt: Projekt, sprache: str) -> dict[int, bytes]:
    """Reports aller Staende fuer `webansicht.erstelle`; wartet, bis sie fertig sind.

    Fuer einen Nebenfaden: Gezeichnet wird im eigenen Prozess, das Fenster zeichnet ja auch.
    """
    fertige = {}
    for nr in webansicht.mit_report(projekt):
        stand = [projekt, *projekt.varianten][nr]
        namen = [n for n in stand.ergebnisse if stand.ist_aktuell(n)]
        for name in namen:  # Dateien von 0.1.1 und frueher haben noch keine fertigen Kennwerte
            if stand.ergebnisse[name].mit_nachhall:
                stand.werte_aus(name)
        with tempfile.TemporaryDirectory(prefix="akufora-", ignore_cleanup_errors=True) as ordner:
            titel = webansicht.reporttitel(projekt, nr)
            lauf = Reportlauf(
                stand, Path(ordner) / "report.pdf", namen, titel=titel, sprache=sprache
            )
            try:
                while (pfad := lauf.abfrage()) is None:
                    time.sleep(0.05)
            except RuntimeError as fehler:
                raise ValueError(
                    _t("{was}: fehlgeschlagen\n\n{fehler}", was=_t("Report"), fehler=fehler)
                ) from fehler
            fertige[nr] = pfad.read_bytes()
    return fertige


def _passe_an(projekt: Projekt, gemessen_s: dict[float, float], angaben: dict) -> Kalibrierung:
    return projekt.kalibriere(gemessen_s, **angaben)


class Anpassungslauf(_Auftrag):
    """Passt Materialien an eine gemessene Nachhallzeit an; Rueckgabe: `Kalibrierung`.

    projekt: Stand beim Start; das Ergebnis gilt fuer ihn, auch wenn sich danach etwas aendert.
    """

    def __init__(self, projekt: Projekt, gemessen_s: dict[float, float], **angaben):
        self.projekt = projekt.variante(projekt.name)
        super().__init__(
            _t("Anpassung an die Messung"), _passe_an, self.projekt, gemessen_s, angaben
        )


def _rechne_einfluss(projekt: Projekt, angaben: dict) -> Materialeinfluss:
    return projekt.berechne_materialeinfluss(**angaben)


class Einflusslauf(_Auftrag):
    """`Projekt.berechne_materialeinfluss`; das Ergebnis gilt fuer den Stand beim Start."""

    def __init__(self, projekt: Projekt, **angaben):
        self.projekt, self._eingabe = projekt, projekt.pruefsumme()
        name = _t("Einfluss geschätzter Materialwerte")
        super().__init__(name, _rechne_einfluss, _kopie(projekt, {}), angaben)

    def abfrage(self) -> Materialeinfluss | None:
        """Legt das fertige Ergebnis auch im Projekt ab."""
        ergebnis = super().abfrage()
        if ergebnis is not None:
            ergebnis = replace(ergebnis, eingabe=self._eingabe)
            self.projekt.materialeinfluss = ergebnis
        return ergebnis


def _rechne_film(projekt: Projekt, angaben: dict) -> Wellenfilm:
    return projekt.berechne_wellenfilm(**angaben)


class Filmlauf(_Auftrag):
    """`Projekt.berechne_wellenfilm`; der Film bleibt nicht im Projekt."""

    def __init__(self, projekt: Projekt, **angaben):
        self.projekt = projekt
        name = _t("Wellenausbreitung als Animation")
        super().__init__(name, _rechne_film, _kopie(projekt, {}), angaben)


class Importlauf(_Auftrag):
    """Nimmt Dateien in die Benutzerdatenbank auf; Rueckgabe: `Sammelergebnis`.

    Nach einem Abbruch bleiben die schon aufgenommenen Eintraege in der Datenbank.
    """

    wort = _t("Der Import")

    def __init__(self, quellen: list[Path], ersetzen: bool = False):
        self._ablage = Path(tempfile.mkdtemp(prefix="akufora-"))
        super().__init__(_t("Import"), _importiere, quellen, ersetzen, self._ablage)

    def abfrage(self) -> Sammelergebnis | None:
        try:
            ergebnis = super().abfrage()
        except RuntimeError:
            self._raeume_auf()
            raise
        if ergebnis is not None:
            self._raeume_auf()
        return ergebnis

    def brich_ab(self):
        super().brich_ab()
        self._raeume_auf()

    def _raeume_auf(self):
        shutil.rmtree(self._ablage, ignore_errors=True)
