# SPDX-License-Identifier: GPL-3.0-or-later
"""Hochladen auf die Web-Plattform, gegen einen kleinen Server auf diesem Rechner."""

import hashlib
import json
import os
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QWidget,
)

from akufora import Projekt, Quelle, lade_projekt  # noqa: E402
from akufora.benutzerdatenbank import benutzerordner  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.oberflaeche import hochladen, merkliste, plattform  # noqa: E402
from akufora.oberflaeche.dialoge import Weitergabe  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.plattform import (  # noqa: E402
    Abgebrochen,
    Plattform,
    Plattformfehler,
    bereinige_adresse,
)

GEHEIM = "sehr geheimes Wort"


class Server(ThreadingHTTPServer):
    """Antwortet wie web/server; `stoerung` ersetzt die Antwort auf einen Weg durch ihren Status."""

    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Antwort)
        self.adresse = f"http://127.0.0.1:{self.server_port}"
        self.projekte = [
            {"id": "a", "name": "Saal", "rolle": "besitzen", "besitzer": ["Anna"], "fassungen": 1},
            {"id": "b", "name": "Fremder Saal", "rolle": "lesen"},
        ]
        self.leitung_s = 0  # je 200 kB beim Empfangen
        self.pause_s, self.fordert, self.code, self.anlegen = 0, None, None, True
        self.fassungen, self.datei = [], b""
        self.stoerung, self.anfragen, self.dateien, self.koepfe = {}, [], [], []

    def handle_error(self, *_):
        """Beim Abbrechen reisst die Verbindung ab, das ist so gewollt."""


def leihe(nr, name) -> dict:
    return {"benutzer": {"id": nr, "anzeigename": name}, "seit": "2026-12-30T20:04:45.334056Z"}


def fassung(kennung, nr=2, name="Ben", datei=b"") -> dict:
    return {
        "id": "f1", "nummer": 4, "benutzer": {"id": nr, "anzeigename": name}, "kennung": kennung,
        "sha256": hashlib.sha256(datei).hexdigest(), "groesse_byte": len(datei),
        "dateiname": "saal.akufora",
    }  # fmt: skip


class Antwort(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _antworte(self):
        s, teile = self.server, urlsplit(self.path)
        rest, stuecke = int(self.headers.get("Content-Length") or 0), []
        while rest:
            stuecke.append(self.rfile.read(min(rest, 200_000)))
            rest -= len(stuecke[-1])
            time.sleep(s.leitung_s if len(stuecke[-1]) == 200_000 else 0)
        inhalt = b"".join(stuecke)
        weg = f"{self.command} {teile.path.removeprefix('/api')}"
        s.anfragen.append(weg)
        s.koepfe.append(dict(self.headers))
        angemeldet = "akufora=schluessel" in self.headers.get("Cookie", "")
        time.sleep(s.pause_s)
        status, wert, mehr = 200, None, {}
        if weg in s.stoerung:
            status = s.stoerung[weg]
            mehr = {"Location": "/api/projekte"} if status == 302 else {}
        elif weg == "POST /anmeldung":
            daten = json.loads(inhalt)
            code = daten.pop("code", None)
            if daten == {"name": "anna", "passwort": GEHEIM} and code != s.code:
                status = 428
            elif daten == {"name": "anna", "passwort": GEHEIM}:
                wert = {"id": 1, "name": "anna", "anzeigename": "Anna", "anlegen": s.anlegen}
                mehr = {"Set-Cookie": "akufora=schluessel; HttpOnly; Path=/; SameSite=strict"}
            else:
                status = 401
        elif not angemeldet:
            status = 401
        elif weg == "GET /projekte":
            wert = s.projekte
        elif weg == "POST /projekte":
            s.projekte.append({"id": "neu", "rolle": "besitzen", **json.loads(inhalt)})
            status, wert = 201, s.projekte[-1]
        elif weg == "GET /projekte/neu":
            wert = {"fassungen": []}
        elif weg in ("GET /projekte/a", "PUT /projekte/a/ausleihe"):
            if self.command == "PUT":
                s.projekte[0]["ausleihe"] = leihe(1, "Anna")
            wert = s.projekte[0] | {"fassungen": s.fassungen}
        elif weg == "GET /projekte/a/fassungen/f1/datei":
            self.send_response(200)
            self.send_header("Content-Length", str(len(s.datei)))
            self.end_headers()
            self.wfile.write(s.datei)
            return
        elif weg.endswith("/fassungen"):
            s.dateien.append((weg, parse_qs(teile.query), inhalt))
            status, wert = 201, {"id": "f1", "nummer": 1}
        else:
            status = 204
        daten = b"" if wert is None else json.dumps(wert).encode()
        self.send_response(status)
        if status == 401 and s.fordert:
            self.send_header("WWW-Authenticate", s.fordert)
        for name, text in mehr.items():
            self.send_header(name, text)
        if status != 204:
            self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    do_GET = do_POST = do_PUT = do_DELETE = _antworte


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def server(app):
    s = Server()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


@pytest.fixture
def anna(server):
    p = Plattform(server.adresse)
    p.melde_an("anna", GEHEIM)
    return p


@pytest.fixture
def f(app, monkeypatch):
    f = Fenster()
    p = Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2)))
    p.quellen = {"L": Quelle((1, 3, 3))}
    f.setze_projekt(p)
    f.meldungen, f.fertig = [], []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: f.meldungen.append(a[2]))
    monkeypatch.setattr(hochladen, "zeige_fertig", lambda _, adresse: f.fertig.append(adresse))
    yield f
    f.geaendert = False
    f.close()


def bediene(monkeypatch, tue=lambda dialog, ziel: True):
    """Bestaetigt den Dialog zum Hochladen, nachdem tue(dialog, Webziel) ihn ausgefuellt hat.

    Rueckgabe: je Aufruf, was darin gewaehlt war. Der Ersatz laesst den Dialog am
    Leben, das echte exec gibt ihn danach frei: siehe `test_hochladen_mit_echtem_dialog`.
    """
    gezeigt = []

    def exec_(dialog):
        ziel = dialog.findChild(hochladen.Webziel)
        ergebnis = tue(dialog, ziel)
        texte = [ziel.ziel.itemText(i) for i in range(ziel.ziel.count())]
        gezeigt.append({"projekt": ziel.projekt, "web": dialog.web.isChecked(), "texte": texte})
        return ergebnis

    monkeypatch.setattr(Weitergabe, "exec", exec_)
    return gezeigt


def warte_auf_dialog(f, tue):
    """Ruft tue(), sobald der Dialog zum Hochladen offen ist."""
    if isinstance(QApplication.activeModalWidget(), Weitergabe):
        tue()
    else:
        QTimer.singleShot(20, f, lambda: warte_auf_dialog(f, tue))


@pytest.mark.parametrize(
    "eingabe, adresse",
    [
        (" akufora.example.org ", "https://akufora.example.org"),
        ("https://akufora.example.org/#/projekt/1", "https://akufora.example.org"),
        ("https://wer:was@akufora.example.org:8443/x", "https://akufora.example.org:8443"),
        ("http://localhost:8000", "http://localhost:8000"),
        ("http://[::1]:8000", "http://[::1]:8000"),
    ],
)
def test_adresse(eingabe, adresse):
    assert bereinige_adresse(eingabe) == adresse


@pytest.mark.parametrize(
    "eingabe", ["", "http://akufora.example.org", "http://localhost.example.org", "file:///C:/x"]
)
def test_unsichere_adresse(eingabe):
    with pytest.raises(ValueError):
        bereinige_adresse(eingabe)


def test_uebertragung_ist_unveraendert(server, anna, tmp_path):
    datei = tmp_path / "Säle & mehr.akufora"
    datei.write_bytes(os.urandom(3_000_000))
    schritte = []
    anna.lade_hoch("a", datei, "Bühne + 2 % & Höhe", lambda *s: schritte.append(s) or True)
    ((weg, angaben, inhalt),) = server.dateien
    assert weg == "POST /projekte/a/fassungen" and inhalt == datei.read_bytes()
    assert angaben == {"dateiname": [datei.name], "kommentar": ["Bühne + 2 % & Höhe"]}
    assert schritte[-1] == (3_000_000, 3_000_000)
    assert "Origin" not in server.koepfe[-1]


def test_langsame_leitung_mit_fortschrittsfenster(server, anna, tmp_path, monkeypatch):
    """Das Fenster arbeitet beim Zeichnen Ereignisse ab; ueber HTTP/2 stockte dadurch alles."""
    # Stockt es, dann fuer immer; grosszuegig, damit ein langsamer Rechner nicht dafuer gilt
    monkeypatch.setattr(plattform, "STILLE_MS", 10_000)
    datei, server.leitung_s = tmp_path / "x.akufora", 0.02
    datei.write_bytes(os.urandom(20_000_000))
    eltern = QWidget()
    eltern.show()
    with hochladen._Fortschritt(eltern, "Hochladen", "Server prüft") as f:
        anna.lade_hoch("a", datei, "", f.zeige)
        assert f.fenster.value() == 1000 and f.fenster.labelText() == "Server prüft"
    ((_, _, inhalt),) = server.dateien
    assert inhalt == datei.read_bytes()
    eltern.close()


def test_wartet_auf_die_pruefung_des_servers(server, anna, tmp_path, monkeypatch):
    """Alles ist abgeschickt, nur die Antwort dauert: Das ist kein Abriss der Verbindung."""
    monkeypatch.setattr(plattform, "STILLE_MS", 400)
    datei, server.pause_s = tmp_path / "x.akufora", 1.5
    datei.write_bytes(os.urandom(1_000_000))
    anna.lade_hoch("a", datei)
    assert len(server.dateien) == 1
    # Ohne Ende wartet es aber auch dann nicht, und beim Abholen gilt die kurze Grenze
    monkeypatch.setattr(plattform, "PRUEFUNG_MS", 400)
    with pytest.raises(Plattformfehler, match="abgerissen oder zu langsam"):
        anna.lade_hoch("a", datei)
    monkeypatch.setattr(plattform, "PRUEFUNG_MS", 60_000)
    with pytest.raises(Plattformfehler, match="abgerissen oder zu langsam"):
        anna.projekte()


def test_fortschritt_kommt_nie_aus_der_uebertragung(server, anna, tmp_path, monkeypatch):
    """Weder beim Senden noch beim Empfangen: Der Aufrufer darf Ereignisse abarbeiten."""
    server.leitung_s = 0.01
    server.datei = os.urandom(8_000_000)
    datei = tmp_path / "x.akufora"
    datei.write_bytes(server.datei)
    rufer = []

    def fortschritt(*_):
        rahmen, namen = sys._getframe(1), []
        while rahmen is not None:
            namen.append(rahmen.f_code.co_name)
            rahmen = rahmen.f_back
        rufer.append(namen[:3])
        return True

    anna.lade_hoch("a", datei, fortschritt=fortschritt)
    f = fassung("k", datei=server.datei)
    anna.lade_herunter("a", f, tmp_path / "zurueck", fortschritt)
    assert rufer and all(n[0] == "zeige" and not {"melde", "lies"} & set(n) for n in rufer)


def test_nur_projekte_mit_recht(anna):
    assert [p["id"] for p in anna.projekte()] == ["a"]


def test_abbrechen(server, anna, tmp_path):
    datei = tmp_path / "x.akufora"
    datei.write_bytes(bytes(20_000_000))
    server.pause_s = 0.5
    with pytest.raises(Abgebrochen):
        anna.lade_hoch("a", datei, fortschritt=lambda *_: False)
    datei.unlink()  # nichts haelt sie mehr offen


def test_folgt_keiner_weiterleitung(server, anna):
    server.stoerung["GET /projekte"] = 302
    davor = len(server.anfragen)
    with pytest.raises(Plattformfehler):
        anna.projekte()
    assert len(server.anfragen) == davor + 1


@pytest.mark.parametrize("art", ["Negotiate", "NTLM", 'Basic realm="x"'])
def test_keine_anmeldung_von_selbst(server, art):
    """Windows gaebe dem Server sonst ungefragt den Nachweis des angemeldeten Benutzers."""
    server.stoerung["POST /anmeldung"], server.fordert = 401, art
    with pytest.raises(Plattformfehler):
        Plattform(server.adresse).melde_an("anna", GEHEIM)
    assert len(server.koepfe) == 1 and "Authorization" not in server.koepfe[0]


@pytest.mark.parametrize(
    "wert", [None, 5, {}, ["x"], [{"id": 1, "name": "a", "rolle": "besitzen"}], [{"id": "a"}]]
)
def test_unerwartete_antwort(server, anna, wert):
    server.projekte = wert
    with pytest.raises(Plattformfehler):
        anna.projekte()


def test_tief_verschachtelte_antwort(server, anna, monkeypatch):
    monkeypatch.setattr(json, "dumps", lambda _: "[" * 200_000)
    with pytest.raises(Plattformfehler):
        anna.projekte()


def test_riesige_oder_endlose_antwort(server, anna, monkeypatch):
    monkeypatch.setattr(plattform, "ANTWORT_MAX_BYTE", 100_000)
    server.projekte = ["x" * 5_000_000]
    with pytest.raises(Plattformfehler):
        anna.projekte()
    monkeypatch.setattr(plattform, "FRIST_MS", 300)
    server.pause_s = 2
    beginn = time.monotonic()
    with pytest.raises(Plattformfehler):
        anna.projekte()
    assert time.monotonic() - beginn < 1.5


def test_kein_server(app):
    with pytest.raises(Plattformfehler) as fehler:
        Plattform("http://127.0.0.1:9").melde_an("anna", GEHEIM)
    assert fehler.value.status == 0


def test_anmeldung_merkt_sich_kein_passwort(server):
    dialog = hochladen.Anmeldung()
    assert not dialog.ok.isEnabled()
    dialog.adresse.setText(server.adresse)
    dialog.name.setText("anna")
    dialog.passwort.setText("falsches Wort")
    dialog.accept()
    assert dialog.plattform is None and dialog.meldung.text() and dialog.ok.isEnabled()
    dialog.passwort.setText(GEHEIM)
    dialog.accept()
    assert dialog.plattform.ich["anzeigename"] == "Anna" and not dialog.passwort.text()
    assert merkliste.plattform() == (server.adresse, "anna")
    assert GEHEIM not in (benutzerordner() / "fenster.json").read_text(encoding="utf-8")


def test_anmeldung_mit_zweitem_faktor(server):
    server.code = "123456"
    dialog = hochladen.Anmeldung()
    dialog.adresse.setText(server.adresse)
    dialog.name.setText("anna")
    dialog.passwort.setText("falsches Wort")
    dialog.accept()
    assert not dialog.formular.isRowVisible(dialog.code)
    dialog.passwort.setText(GEHEIM)
    dialog.accept()
    # Erst jetzt kommt das Feld dazu, das Passwort bleibt stehen
    assert dialog.plattform is None and dialog.formular.isRowVisible(dialog.code)
    assert dialog.passwort.text() == GEHEIM and not dialog.ok.isEnabled()
    erste = dialog.meldung.text()
    dialog.code.setText("999999")
    dialog.accept()
    assert dialog.plattform is None and dialog.meldung.text() != erste
    dialog.code.setText("123456")
    dialog.accept()
    assert dialog.plattform is not None and not dialog.code.text() + dialog.passwort.text()


def test_ohne_recht_zum_anlegen(f, server, monkeypatch):
    server.anlegen = False
    server.projekte[0] |= {"name": "Anderer Saal", "rolle": "bearbeiten"}
    f.plattform = Plattform(server.adresse)
    f.plattform.melde_an("anna", GEHEIM)

    def tue(dialog, ziel):
        ok = dialog.knoepfe.buttons()[0]
        assert not ok.isEnabled() and not ziel.formular.isRowVisible(ziel.name)
        ziel.ziel.setCurrentIndex(1)
        assert ok.isEnabled()
        return True

    bediene(monkeypatch, tue)
    f._lade_hoch()
    assert [d[0] for d in server.dateien] == ["POST /projekte/a/fassungen"] and not f.meldungen


def test_neue_fassung_im_gleichnamigen_projekt(f, anna, server, monkeypatch, tmp_path):
    f.plattform = anna
    gezeigt = bediene(monkeypatch)
    f._lade_hoch()
    assert gezeigt[-1]["projekt"]["id"] == "a" and gezeigt[-1]["web"]
    ((weg, _, inhalt),) = server.dateien
    assert weg == "POST /projekte/a/fassungen"
    assert f.fertig == [f"{server.adresse}/#/projekt/a"] and not f.meldungen
    (tmp_path / "x.zip").write_bytes(inhalt)
    with zipfile.ZipFile(tmp_path / "x.zip") as archiv:
        assert {"projekt.json", "web/ansicht.json"} <= set(archiv.namelist())
    assert f.pfad is None  # das geoeffnete Projekt bleibt, wie es war


def test_fremdes_projekt_wird_nicht_vorgewaehlt(f, anna, server, monkeypatch):
    """Sonst bekaeme die Datei, wer ein gleichnamiges Projekt freigibt."""
    server.projekte[0] |= {"rolle": "bearbeiten", "besitzer": ["Mallory"]}
    f.plattform = anna
    gezeigt = bediene(monkeypatch, lambda *_: False)
    f._lade_hoch()
    assert gezeigt[-1]["projekt"] is None and "Mallory" in gezeigt[-1]["texte"][1]


def test_neues_projekt(f, anna, server, monkeypatch):
    f.plattform = anna

    def tue(dialog, ziel):
        ok = dialog.knoepfe.buttons()[0]
        ziel.ziel.setCurrentIndex(0)
        ziel.name.setText(" ")
        assert not ok.isEnabled()
        ziel.name.setText("Neuer Saal")
        ziel.kommentar.setText(" Erste Fassung ")
        assert ok.isEnabled()
        return True

    bediene(monkeypatch, tue)
    f._lade_hoch()
    assert server.projekte[-1]["name"] == "Neuer Saal"
    ((weg, angaben, _),) = server.dateien
    assert weg == "POST /projekte/neu/fassungen" and angaben["kommentar"] == ["Erste Fassung"]


@pytest.mark.parametrize("neu", [False, True])
def test_hochladen_mit_echtem_dialog(f, anna, server, neu):
    """Ohne Ersatz fuer exec: Der Dialog ist beim Uebertragen schon zu und freigegeben."""
    f.plattform = anna

    def druecke():
        dialog = QApplication.activeModalWidget()
        ziel = dialog.findChild(hochladen.Webziel)
        if neu:
            ziel.ziel.setCurrentIndex(0)
            ziel.name.setText("Neuer Saal")
        ziel.kommentar.setText("Delays")
        ziel.behalten.setChecked(True)
        dialog.knoepfe.buttons()[0].click()

    QTimer.singleShot(0, f, lambda: warte_auf_dialog(f, druecke))
    f._lade_hoch()
    ((weg, angaben, _),) = server.dateien
    assert weg == f"POST /projekte/{'neu' if neu else 'a'}/fassungen"
    assert angaben["kommentar"] == ["Delays"] and ("behalten" in angaben) != neu
    assert f.fertig and not f.meldungen


def test_kein_leeres_projekt_nach_fehlschlag(f, anna, server, monkeypatch):
    f.plattform = anna
    server.stoerung["POST /projekte/neu/fassungen"] = 503
    bediene(monkeypatch, lambda _, ziel: ziel.ziel.setCurrentIndex(0) or True)
    f._lade_hoch()
    assert len(f.meldungen) == 1 and not f.fertig
    assert server.anfragen[-1] == "DELETE /projekte/neu"


def test_zu_gross_faellt_vor_der_uebertragung_auf(f, anna, server, monkeypatch):
    f.plattform = anna
    server.stoerung["GET /platz"] = 413
    bediene(monkeypatch)
    f._lade_hoch()
    assert len(f.meldungen) == 1 and not server.dateien


def test_abgelaufene_sitzung_fragt_neu(f, anna, server, monkeypatch):
    f.plattform = anna
    server.stoerung["GET /projekte"] = 401
    gefragt = []
    monkeypatch.setattr(hochladen.Anmeldung, "exec", lambda _: gefragt.append(1) and None)
    f._lade_hoch()
    assert gefragt and not f.meldungen and not server.dateien


def test_abmelden(f, anna, server, monkeypatch):
    f.plattform = anna

    def tue(_, ziel):
        ziel._wechsle()
        return False

    bediene(monkeypatch, tue)
    monkeypatch.setattr(hochladen.Anmeldung, "exec", lambda _: False)
    f._lade_hoch()
    assert server.anfragen[-1] == "DELETE /anmeldung" and f.plattform is None


@pytest.fixture
def auf_der_plattform(server, tmp_path):
    """Fassung 4 von Ben im Projekt a, samt Datei."""
    p = Projekt("Saal", quader(20, 12, 6, Material("Putz", 0.2)))
    p.speichere(tmp_path / "ben.akufora")
    server.datei = (tmp_path / "ben.akufora").read_bytes()
    server.fassungen = [fassung(p.herkunft[-1], datei=server.datei)]
    server.projekte[0]["kennung"] = p.herkunft[-1]
    return p.herkunft[-1]


def oeffne(f, monkeypatch, ziel, tue):
    monkeypatch.setattr(hochladen.Webauswahl, "exec", lambda d: tue(d) or d.result())
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ziel), ""))
    f._oeffne_web()


def waehle(dialog, name="Saal"):
    zeilen = [p["name"] for p in dialog.projekte]
    dialog.liste.setCurrentItem(dialog.liste.topLevelItem(zeilen.index(name)))


def test_zum_bearbeiten_oeffnen_und_zurueck(
    f, anna, server, monkeypatch, tmp_path, auf_der_plattform
):
    f.plattform = anna
    ziel = tmp_path / "meins.akufora"

    def tue(dialog):
        assert not dialog.ok.isEnabled() and not dialog.ansehen.isEnabled()
        waehle(dialog)
        assert dialog.ok.isEnabled() and not dialog.anfragen.isEnabled()
        dialog.ok.click()

    oeffne(f, monkeypatch, ziel, tue)
    assert f.pfad == ziel and ziel.read_bytes() == server.datei and not f.meldungen
    # Erst ausleihen, dann holen
    laeufe = [a for a in server.anfragen if "/a" in a and "anmeldung" not in a]
    assert laeufe == ["PUT /projekte/a/ausleihe", "GET /projekte/a/fassungen/f1/datei"]
    assert f.grund.herkunft == [auf_der_plattform]
    # Beim Hochladen ist es vorgewaehlt, auch unter anderem Namen
    f.grund.name = "Ganz anders"
    assert f.speichere(ziel) and f.grund.herkunft[0] == auf_der_plattform
    gezeigt = bediene(monkeypatch, lambda _, z: z.behalten.setChecked(True) or True)
    f._lade_hoch()
    assert gezeigt[-1]["projekt"]["id"] == "a" and not f.meldungen
    ((_, angaben, inhalt),) = server.dateien
    assert angaben["behalten"] == ["true"]
    (tmp_path / "x.akufora").write_bytes(inhalt)
    herkunft = lade_projekt(tmp_path / "x.akufora").herkunft
    assert herkunft[0] == auf_der_plattform and f.grund.herkunft == herkunft


def test_belegtes_projekt(f, anna, server, monkeypatch, tmp_path, auf_der_plattform):
    f.plattform = anna
    server.projekte[0]["ausleihe"] = leihe(2, "Ben")
    ziel = tmp_path / "x.akufora"
    monkeypatch.setattr(QInputDialog, "getText", lambda *_: ("Bitte bis Freitag", True))

    def tue(dialog):
        waehle(dialog)
        assert "Ben seit" in dialog.hinweis.text() and "26" in dialog.hinweis.text()
        assert not dialog.ok.isEnabled() and dialog.anfragen.isEnabled()
        dialog.anfragen.click()
        assert not dialog.anfragen.isEnabled()
        dialog.ansehen.click()

    oeffne(f, monkeypatch, ziel, tue)
    assert "PUT /projekte/a/anfrage" in server.anfragen and f.pfad == ziel
    assert "PUT /projekte/a/ausleihe" not in server.anfragen

    def hochladen_geht_nicht(dialog, webziel):
        webziel.ziel.setCurrentIndex(1)
        assert not dialog.knoepfe.buttons()[0].isEnabled() and "Ben" in webziel.hinweis.text()
        return False

    bediene(monkeypatch, hochladen_geht_nicht)
    f._lade_hoch()
    # Ist es bei mir, steht da, wer wartet
    wartet = {"benutzer": {"id": 2, "anzeigename": "Ben"}, "nachricht": "Bitte bis Freitag"}
    server.projekte[0] |= {"ausleihe": leihe(1, "Anna"), "anfragen": [wartet]}

    def zeigt_anfrage(_, webziel):
        webziel.ziel.setCurrentIndex(1)
        assert "Bitte bis Freitag" in webziel.hinweis.text()
        return False

    bediene(monkeypatch, zeigt_anfrage)
    f._lade_hoch()


def test_fehlende_aenderungen_fallen_vor_der_uebertragung_auf(
    f, anna, server, monkeypatch, auf_der_plattform
):
    f.plattform = anna
    bediene(monkeypatch)
    f._lade_hoch()
    assert not server.dateien and "Ben" in f.meldungen[0]
    server.fassungen[0]["benutzer"]["id"] = 1  # die eigene von einem anderen Rechner
    f._lade_hoch()
    assert len(server.dateien) == 1 and len(f.meldungen) == 1


@pytest.mark.parametrize("fehler", ["falsch", "zu lang", "zu kurz", "404"])
def test_missglueckt_das_holen_bleibt_nichts_belegt(
    f, anna, server, monkeypatch, tmp_path, auf_der_plattform, fehler
):
    f.plattform = anna
    ziel, vorher = tmp_path / "x.akufora", f.grund
    ziel.write_bytes(b"meine alte Datei")
    gut = server.datei
    if fehler == "404":
        server.stoerung["GET /projekte/a/fassungen/f1/datei"] = 404
    server.datei = {"falsch": gut[:-1] + b"x", "zu lang": gut + b"x", "zu kurz": gut[:-1]}.get(
        fehler, gut
    )

    def tue(dialog):
        waehle(dialog)
        dialog.ok.click()

    oeffne(f, monkeypatch, ziel, tue)
    assert len(f.meldungen) == 1 and server.anfragen[-1] == "DELETE /projekte/a/ausleihe"
    assert ziel.read_bytes() == b"meine alte Datei" and f.grund is vorher


def test_nur_lesen(f, anna, server, monkeypatch, tmp_path):
    f.plattform = anna
    server.projekte[1]["fassungen"] = 1

    def tue(dialog):
        waehle(dialog, "Fremder Saal")
        assert not dialog.ok.isEnabled() and dialog.ansehen.isEnabled()

    oeffne(f, monkeypatch, tmp_path / "x.akufora", tue)
