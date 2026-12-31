# SPDX-License-Identifier: GPL-3.0-or-later
"""Verbindung zur Web-Plattform (web/server): anmelden, Projekte auflisten, hochladen.

Ueber Qt statt ueber Python: So gelten Zertifikate und Proxy des Betriebssystems, auch im
Installationspaket. Das Passwort wird nirgends gespeichert, die Sitzung lebt nur im Speicher.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote, urlencode

from PySide6.QtCore import QEventLoop, QFile, QIODevice, QTimer, QUrl
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkProxyFactory,
    QNetworkReply,
    QNetworkRequest,
)

from akufora import __version__
from akufora.oberflaeche.sprache import uebersetze as _t

STILLE_MS = 30_000  # so lange darf gar nichts ankommen oder abgehen
#: Ist alles abgeschickt, leert sich erst noch der Sendepuffer, dann prueft der Server die Datei
PRUEFUNG_MS = 600_000
ANZEIGE_MS = 50  # so oft erfaehrt der Aufrufer vom Fortschritt
FRIST_MS = 60_000  # alles ausser dem Hochladen, denn so lange ist das Fenster gesperrt
ANTWORT_MAX_BYTE = 16 * 1024**2
DIESER_RECHNER = {"localhost", "127.0.0.1", "::1"}
_FEHLER = QNetworkReply.NetworkError
_VERBINDUNG = {
    _FEHLER.HostNotFoundError: _t("Diese Adresse gibt es nicht, oder das Internet fehlt."),
    _FEHLER.ConnectionRefusedError: _t("Unter dieser Adresse antwortet kein Server."),
    _FEHLER.SslHandshakeFailedError: _t(
        "Die Verbindung ist nicht sicher: Das Zertifikat des Servers stimmt nicht. Es wurde "
        "nichts gesendet."
    ),
}
# Eigene Worte statt der Texte des Servers: So stehen sie auch auf Englisch da
_ANTWORTEN = {
    401: _t("Die Anmeldung ist abgelaufen. Bitte neu anmelden."),
    403: _t("Für dieses Projekt fehlt das Recht zum Bearbeiten."),
    409: _t(
        "Das Projekt ist inzwischen bei jemand anderem in Arbeit, oder es gibt eine neuere Fassung."
    ),
    404: _t("Dieses Projekt gibt es auf der Plattform nicht mehr, oder das Recht dazu fehlt."),
    413: _t("Die Datei ist für die Plattform zu groß. Ohne Ergebnisse ist sie meist viel kleiner."),
    422: _t("Die Plattform kann diese Projektdatei nicht lesen."),
    428: _t("Der Code stimmt nicht oder wurde schon benutzt."),
    429: _t("Zu viele Versuche. Bitte später noch einmal."),
    503: _t("Gerade lädt jemand anderes hoch. Bitte gleich noch einmal."),
    507: _t("Auf dem Server ist nicht genug Platz."),
}


class Plattformfehler(Exception):
    """Grund in Worten fuer Anwender; status ist die Antwort des Servers oder 0."""

    def __init__(self, text: str, status: int = 0):
        super().__init__(text)
        self.status = status


class Abgebrochen(Plattformfehler):
    """Der Nutzer hat die Uebertragung beendet."""


def bereinige_adresse(text: str) -> str:
    """Adresse ohne Pfad; unverschluesselt nur auf diesem Rechner, zum Entwickeln."""
    text = text.strip()
    url = QUrl(text if "://" in text else f"https://{text}")
    if not url.isValid() or not url.host() or url.scheme() not in ("https", "http"):
        raise ValueError(_t("Das ist keine Internetadresse, Beispiel: akufora.beispiel.org"))
    if url.scheme() == "http" and url.host() not in DIESER_RECHNER:
        raise ValueError(_t("Die Adresse muss mit https:// beginnen, sonst ist nichts geschützt."))
    host = f"[{url.host()}]" if ":" in url.host() else url.host()
    port = f":{url.port()}" if url.port() != -1 else ""
    return f"{url.scheme()}://{host}{port}"


class Plattform:
    """Eine Anmeldung an einer Plattform. Alle Aufrufe warten auf die Antwort."""

    def __init__(self, adresse: str):
        self.adresse = bereinige_adresse(adresse)
        self.ich: dict | None = None
        QNetworkProxyFactory.setUseSystemConfiguration(True)
        self._netz = QNetworkAccessManager()

    def melde_an(self, name: str, passwort: str, code: str = ""):
        """Plattformfehler 428, wenn der Code des zweiten Faktors fehlt oder falsch ist."""
        try:
            angaben = {"name": name, "passwort": passwort} | ({"code": code} if code else {})
            ich = self._rufe("POST", "/anmeldung", angaben)
            self.ich = _pruefe(ich, "anzeigename")
        except Plattformfehler as fehler:
            if fehler.status == 401:
                text = _t("Name oder Passwort stimmt nicht.")
                raise Plattformfehler(text, 401) from fehler
            raise

    def melde_ab(self):
        self._rufe("DELETE", "/anmeldung")
        self.ich = None

    def projekte(self, auch_lesen: bool = False) -> list[dict]:
        """Projekte, in die das Konto hochladen darf, das zuletzt geaenderte zuerst.

        auch_lesen: dazu alle, die es nur herunterladen darf.
        """
        liste = self._rufe("GET", "/projekte")
        if not isinstance(liste, list):
            raise _fremd()
        liste = [_pruefe(p, "id", "name", "rolle") for p in liste]
        rollen = _SCHREIBT | {"lesen"} if auch_lesen else _SCHREIBT
        for p in liste:
            _pruefe_arbeitsstand(p)
        return [p for p in liste if p["rolle"] in rollen]

    def projekt(self, kennung: str) -> dict:
        """Ein Projekt samt Fassungen, die neueste zuerst."""
        return _pruefe_projekt(self._rufe("GET", f"/projekte/{quote(kennung)}"))

    def leihe_aus(self, kennung: str) -> dict:
        """Ab jetzt nimmt die Plattform nur noch von diesem Konto neue Fassungen an."""
        return _pruefe_projekt(self._rufe("PUT", f"/projekte/{quote(kennung)}/ausleihe"))

    def gib_zurueck(self, kennung: str):
        self._rufe("DELETE", f"/projekte/{quote(kennung)}/ausleihe")

    def frage_an(self, kennung: str, nachricht: str):
        """Sagt der Person, bei der das Projekt liegt, dass jemand darauf wartet."""
        weg = f"/projekte/{quote(kennung)}/anfrage"
        self._rufe("PUT", weg, {"nachricht": nachricht[:500]})

    def ist_meins(self, projekt: dict) -> bool:
        """Ob das Projekt an dieses Konto ausgeliehen ist."""
        leihe = projekt.get("ausleihe")
        return leihe is not None and leihe["benutzer"]["id"] == self.ich.get("id")

    def pruefe_herkunft(self, projekt: dict, herkunft: list[str]):
        """Vor der Uebertragung dieselbe Pruefung wie am Server, siehe `Projekt.herkunft`."""
        for f in projekt["fassungen"]:
            if not f["kennung"] or f["kennung"] in herkunft:
                return
            if f["benutzer"]["id"] != self.ich.get("id"):
                text = _t(
                    "In deinem Projekt fehlen Änderungen aus Fassung {nummer} von {name}. Öffne "
                    "die neueste Fassung von der Plattform und übertrage deine Änderungen dorthin, "
                    "oder lade deinen Stand als neues Projekt hoch.",
                    nummer=f["nummer"],
                    name=f["benutzer"]["anzeigename"],
                )
                raise Plattformfehler(text, 409)

    def lade_herunter(
        self,
        projekt: str,
        fassung: dict,
        ziel: Path,
        fortschritt: Callable[[int, int], bool] = lambda fertig, gesamt: True,
    ):
        """Schreibt die Projektdatei nach ziel; bei Fehlern bleibt dort nichts Halbes liegen."""
        weg = f"/projekte/{quote(projekt)}/fassungen/{quote(fassung['id'])}/datei"
        teil = QFile(str(ziel))
        if not teil.open(QIODevice.OpenModeFlag.WriteOnly):
            raise Plattformfehler(teil.errorString())
        summe, gesamt = hashlib.sha256(), fassung["groesse_byte"]

        def nimm(stueck: bytes):
            summe.update(stueck)
            if teil.write(stueck) != len(stueck):
                raise Plattformfehler(teil.errorString())

        try:
            self._rufe("GET", weg, None, fortschritt, (nimm, gesamt))
            if summe.hexdigest() != fassung["sha256"]:
                raise Plattformfehler(_t("Die Datei ist unvollständig angekommen."))
        except BaseException:
            teil.close()
            teil.remove()
            raise
        teil.close()

    def neues_projekt(self, name: str) -> str:
        return _pruefe(self._rufe("POST", "/projekte", {"name": name}), "id")["id"]

    def entferne_leeres(self, projekt: str):
        """Loescht ein Projekt nur, wenn nichts darin liegt."""
        stand = _pruefe(self._rufe("GET", f"/projekte/{quote(projekt)}"))
        if stand.get("fassungen") == []:
            self._rufe("DELETE", f"/projekte/{quote(projekt)}")

    def pruefe_platz(self, groesse_byte: int):
        """Vor der Uebertragung, damit niemand umsonst wartet."""
        self._rufe("GET", f"/platz?groesse_byte={groesse_byte}")

    def lade_hoch(
        self,
        projekt: str,
        pfad: Path,
        kommentar: str = "",
        fortschritt: Callable[[int, int], bool] = lambda fertig, gesamt: True,
        behalten: bool = False,
    ) -> dict:
        """Neue Fassung; fortschritt(fertig, gesamt) in Byte gibt False zurueck zum Abbrechen.

        behalten: Das Projekt bleibt ausgeliehen, sonst ist es danach wieder frei.
        """
        angaben = {"dateiname": pfad.name, "kommentar": kommentar}
        angaben |= {"behalten": "true"} if behalten else {}
        datei = QFile(str(pfad))
        if not datei.open(QIODevice.OpenModeFlag.ReadOnly):
            raise Plattformfehler(datei.errorString())
        try:
            weg = f"/projekte/{quote(projekt)}/fassungen?{urlencode(angaben, quote_via=quote)}"
            return self._rufe("POST", weg, datei, fortschritt)
        finally:
            datei.close()

    def seite(self, projekt: str) -> str:
        """Adresse des Projekts im Browser."""
        return f"{self.adresse}/#/projekt/{quote(projekt, safe='')}"

    def _rufe(
        self, art: str, weg: str, inhalt: dict | QFile | None = None, fortschritt=None, datei=None
    ):
        """datei: (nimm(stueck), Groesse in Byte), wenn die Antwort eine Datei statt JSON ist."""
        anfrage = QNetworkRequest(QUrl(f"{self.adresse}/api{weg}"))
        anfrage.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, f"Akufora/{__version__}")
        # Passwort und Projekt gehen nur an die eingegebene Adresse, nie an eine Weiterleitung
        anfrage.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        # Qt beantwortete sonst eine Aufforderung des Servers von selbst mit der Windows-Anmeldung
        anfrage.setAttribute(
            QNetworkRequest.Attribute.AuthenticationReuseAttribute,
            QNetworkRequest.LoadControl.Manual,
        )
        inhaltsart = QNetworkRequest.KnownHeaders.ContentTypeHeader
        if isinstance(inhalt, dict):
            anfrage.setHeader(inhaltsart, "application/json")
            inhalt = json.dumps(inhalt).encode()
        elif inhalt is not None:
            anfrage.setHeader(inhaltsart, "application/octet-stream")
        if inhalt is None:
            antwort = self._netz.sendCustomRequest(anfrage, art.encode())
        else:
            antwort = self._netz.sendCustomRequest(anfrage, art.encode(), inhalt)
        abgebrochen = []
        stand = gezeigt = (0, 0)
        zeigt = False

        def melde(fertig: int, gesamt: int):
            nonlocal stand
            if gesamt > 0:
                stand = fertig, gesamt

        def zeige():
            """Nie aus einem Signal der Uebertragung: Ein Fortschrittsfenster arbeitet beim Zeichnen
            Ereignisse ab, mitten in der Uebertragung bliebe sie dadurch stehen."""
            nonlocal gezeigt, zeigt
            fertig, gesamt = stand
            if zeigt or abgebrochen or not gesamt or (stand == gezeigt and fertig >= gesamt):
                return
            zeigt, gezeigt = True, stand
            try:
                weiter = fortschritt(fertig, gesamt)
            finally:
                zeigt = False
            if not weiter and not antwort.isFinished():
                abgebrochen.append(True)
                antwort.abort()

        stille = QTimer(singleShot=True)
        stille.timeout.connect(antwort.abort)
        antwort.uploadProgress.connect(
            lambda fertig, gesamt: stille.start(PRUEFUNG_MS if 0 < gesamt <= fertig else STILLE_MS)
        )
        antwort.downloadProgress.connect(lambda *_: stille.start(STILLE_MS))
        stille.start(STILLE_MS)
        anzeige = QTimer(interval=ANZEIGE_MS)
        if fortschritt is not None:
            anzeige.timeout.connect(zeige)
            anzeige.start()
            if datei is None:
                antwort.uploadProgress.connect(melde)
        gelesen, stoerung = 0, []

        def lies():
            """Holt gleich ab, was da ist; so bleibt auch eine grosse Datei nicht im Speicher."""
            nonlocal gelesen
            status = antwort.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            stueck = antwort.readAll().data()
            if status != 200 or not stueck or stoerung or abgebrochen:
                return
            gelesen += len(stueck)
            try:
                if gelesen > datei[1]:
                    raise _fremd()
                datei[0](stueck)
            except Plattformfehler as fehler:
                stoerung.append(fehler)
                antwort.abort()
                return
            melde(gelesen, datei[1])

        if datei is not None:
            antwort.readyRead.connect(lies)
        else:
            antwort.downloadProgress.connect(
                lambda da, _: antwort.abort() if da > ANTWORT_MAX_BYTE else None
            )
        frist = QTimer(singleShot=True)
        frist.timeout.connect(antwort.abort)
        if fortschritt is None:
            frist.start(FRIST_MS)
        schleife = QEventLoop()
        antwort.finished.connect(schleife.quit)
        if not antwort.isFinished():
            arten = QEventLoop.ProcessEventsFlag
            schleife.exec(arten.AllEvents if fortschritt else arten.ExcludeUserInputEvents)
        anzeige.stop()
        if fortschritt is not None:
            zeige()  # der letzte Stand, wenn es schneller ging
        try:
            if abgebrochen:
                raise Abgebrochen(_t("Die Übertragung wurde abgebrochen."))
            if datei is not None:
                lies()
                if stoerung:
                    raise stoerung[0]
            return self._werte_aus(antwort, datei is not None)
        finally:
            frist.stop()
            stille.stop()
            antwort.deleteLater()

    def _werte_aus(self, antwort: QNetworkReply, ist_datei: bool = False):
        status = antwort.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0
        if status == 0:
            grund = _VERBINDUNG.get(
                antwort.error(), _t("Die Verbindung zum Server ist abgerissen oder zu langsam.")
            )
            raise Plattformfehler(grund)
        if status == 401:
            self.ich = None
        if 200 <= status < 300 and antwort.error() == _FEHLER.NoError:
            if status == 204 or ist_datei:
                return None
            try:
                return json.loads(antwort.readAll().data())
            except (ValueError, RecursionError):
                pass  # eine andere Seite unter dieser Adresse
        elif status in _ANTWORTEN:
            raise Plattformfehler(_ANTWORTEN[status], status)
        raise _fremd(status)


_SCHREIBT = {"bearbeiten", "besitzen"}


def _fremd(status: int = 200) -> Plattformfehler:
    text = _t(
        "Unter dieser Adresse antwortet keine Akufora-Plattform, oder sie ist gestört "
        "(Antwort {status}).",
        status=status,
    )
    return Plattformfehler(text, status)


def _pruefe(wert, *texte: str) -> dict:
    """Der Server ist fremd: Nur weiterverwenden, was die erwartete Form hat."""
    if not isinstance(wert, dict) or not all(isinstance(wert.get(t), str) for t in texte):
        raise _fremd()
    return wert


def _pruefe_person(wert) -> dict:
    _pruefe(wert, "anzeigename")
    if not isinstance(wert.get("id"), int):
        raise _fremd()
    return wert


def _pruefe_arbeitsstand(projekt: dict):
    """Ausleihe und Anfragen; ein aelterer Server kennt sie nicht."""
    leihe, anfragen = projekt.setdefault("ausleihe", None), projekt.setdefault("anfragen", [])
    if leihe is not None:
        _pruefe_person(_pruefe(leihe, "seit").get("benutzer"))
    if not isinstance(anfragen, list):
        raise _fremd()
    for a in anfragen:
        _pruefe_person(_pruefe(a, "nachricht").get("benutzer"))


def _pruefe_projekt(wert) -> dict:
    fassungen = _pruefe(wert, "id", "name", "rolle").get("fassungen")
    _pruefe_arbeitsstand(wert)
    if not isinstance(fassungen, list):
        raise _fremd()
    for f in fassungen:
        _pruefe(f, "id", "sha256", "dateiname").setdefault("kennung", "")
        _pruefe(f, "kennung")
        _pruefe_person(f.get("benutzer"))
        if not isinstance(f.get("nummer"), int) or not isinstance(f.get("groesse_byte"), int):
            raise _fremd()
    return wert
