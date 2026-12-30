# SPDX-License-Identifier: GPL-3.0-or-later
"""Hochladen auf die Web-Plattform, gegen einen kleinen Server auf diesem Rechner."""

import json
import os
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import Projekt, Quelle  # noqa: E402
from akufora.benutzerdatenbank import benutzerordner  # noqa: E402
from akufora.geometrie import Material, quader  # noqa: E402
from akufora.oberflaeche import hochladen, merkliste  # noqa: E402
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
            {"id": "a", "name": "Saal", "rolle": "bearbeiten"},
            {"id": "b", "name": "Fremder Saal", "rolle": "lesen"},
        ]
        self.stoerung, self.anfragen, self.dateien, self.koepfe = {}, [], [], []

    def handle_error(self, *_):
        """Beim Abbrechen reisst die Verbindung ab, das ist so gewollt."""


class Antwort(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _antworte(self):
        s, teile = self.server, urlsplit(self.path)
        inhalt = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        weg = f"{self.command} {teile.path.removeprefix('/api')}"
        s.anfragen.append(weg)
        s.koepfe.append(dict(self.headers))
        angemeldet = "akufora=schluessel" in self.headers.get("Cookie", "")
        status, wert, mehr = 200, None, {}
        if weg in s.stoerung:
            status = s.stoerung[weg]
            mehr = {"Location": "/api/projekte"} if status == 302 else {}
        elif weg == "POST /anmeldung":
            if json.loads(inhalt) == {"name": "anna", "passwort": GEHEIM}:
                wert = {"id": 1, "name": "anna", "anzeigename": "Anna"}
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
        elif weg.endswith("/fassungen"):
            s.dateien.append((weg, parse_qs(teile.query), inhalt))
            status, wert = 201, {"id": "f1", "nummer": 1}
        else:
            status = 204
        daten = b"" if wert is None else json.dumps(wert).encode()
        self.send_response(status)
        for name, text in mehr.items():
            self.send_header(name, text)
        if status != 204:
            self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    do_GET = do_POST = do_DELETE = _antworte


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
    """Bestaetigt den Dialog zum Hochladen, nachdem tue(dialog, Webziel) ihn ausgefuellt hat."""
    gezeigt = []

    def exec_(dialog):
        gezeigt.append(dialog)
        return tue(dialog, dialog.findChild(hochladen.Webziel))

    monkeypatch.setattr(Weitergabe, "exec", exec_)
    return gezeigt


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


def test_nur_projekte_mit_recht(anna):
    assert [p["id"] for p in anna.projekte()] == ["a"]


def test_abbrechen(server, anna, tmp_path):
    datei = tmp_path / "x.akufora"
    datei.write_bytes(bytes(20_000_000))
    with pytest.raises(Abgebrochen):
        anna.lade_hoch("a", datei, fortschritt=lambda *_: False)
    datei.unlink()  # nichts haelt sie mehr offen


def test_folgt_keiner_weiterleitung(server, anna):
    server.stoerung["GET /projekte"] = 302
    davor = len(server.anfragen)
    with pytest.raises(Plattformfehler):
        anna.projekte()
    assert len(server.anfragen) == davor + 1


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


def test_neue_fassung_im_gleichnamigen_projekt(f, anna, server, monkeypatch, tmp_path):
    f.plattform = anna
    gezeigt = bediene(monkeypatch)
    f._lade_hoch()
    dialog = gezeigt[-1]
    ziel = dialog.findChild(hochladen.Webziel)
    assert ziel.projekt["id"] == "a" and dialog.web.isChecked()
    ((weg, _, inhalt),) = server.dateien
    assert weg == "POST /projekte/a/fassungen"
    assert f.fertig == [f"{server.adresse}/#/projekt/a"] and not f.meldungen
    (tmp_path / "x.zip").write_bytes(inhalt)
    with zipfile.ZipFile(tmp_path / "x.zip") as archiv:
        assert {"projekt.json", "web/ansicht.json"} <= set(archiv.namelist())
    assert f.pfad is None  # das geoeffnete Projekt bleibt, wie es war


def test_neues_projekt(f, anna, server, monkeypatch):
    f.plattform = anna

    def tue(dialog, ziel):
        ok = dialog.knoepfe.buttons()[0]
        ziel.ziel.setCurrentIndex(0)
        ziel.name.setText(" ")
        assert not ok.isEnabled()
        ziel.name.setText("Neuer Saal")
        assert ok.isEnabled()
        return True

    bediene(monkeypatch, tue)
    f._lade_hoch()
    assert server.projekte[-1]["name"] == "Neuer Saal"
    assert server.dateien[0][0] == "POST /projekte/neu/fassungen"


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
