# SPDX-License-Identifier: GPL-3.0-or-later
"""Wer darf was, und kommt jede Datei unveraendert zurueck?"""

import asyncio
import io
import json
import logging
import os
import re
import struct
import threading
import time
import tracemalloc
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update

from akufora_web import anmeldung
from akufora_web.app import erstelle_app
from akufora_web.datenbank import Basis, Benutzer, Sitzung, jetzt, stelle_um, verbinde
from akufora_web.einstellungen import Einstellungen
from akufora_web.verwaltung import konto

GEHEIM = "sehr geheimes Wort"
ADRESSE = "https://akufora.test"
GEHEIMNIS = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # aus RFC 6238: 12345678901234567890


def code(versatz=0, geheimnis=GEHEIMNIS) -> str:
    return anmeldung.einmalcode(geheimnis, int(time.time()) // 30 + versatz)


def projektdatei(name="Stadtsaal", dateien=None, **mehr) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as archiv:
        kopf = {"format": "akufora-projekt", "version": 1, "name": name, "programmversion": "0.2.0"}
        archiv.writestr("projekt.json", json.dumps(kopf | mehr))
        for datei, inhalt in (dateien or {}).items():
            archiv.writestr(datei, inhalt)
    return puffer.getvalue()


@pytest.fixture
def einstellungen(tmp_path):
    """SQLite, oder PostgreSQL wie im Betrieb, wenn AKUFORA_WEB_TESTDATENBANK gesetzt ist."""
    adresse = os.environ.get("AKUFORA_WEB_TESTDATENBANK")
    if adresse:
        maschine = verbinde(adresse)
        with maschine.begin() as v:
            v.execute(text("DROP SCHEMA public CASCADE"))
            v.execute(text("CREATE SCHEMA public"))
        maschine.dispose()
    yield Einstellungen(
        datenbank=adresse or f"sqlite:///{tmp_path / 'web.db'}",
        ablage=tmp_path / "ablage",
        adresse=ADRESSE,
        frei_min_byte=0,
    )
    while Haus.offen:  # PostgreSQL nimmt nur 100 Verbindungen auf einmal an
        Haus.offen.pop().dispose()


class Haus:
    """Eine laufende Plattform mit den Konten chef (Verwaltung), anna, ben und carl."""

    offen = []

    def __init__(self, einstellungen):
        self.einstellungen = einstellungen
        self.app = erstelle_app(einstellungen)
        with self.app.state.sitzungen() as db:
            self.offen.append(db.get_bind())
            for name in ("chef", "anna", "ben", "carl"):
                konto(db, name, name.title(), name == "chef", GEHEIM, anlegen=name != "carl")
            db.scalar(select(Benutzer).where(Benutzer.name == "chef")).totp = GEHEIMNIS
            db.commit()

    def fremd(self) -> TestClient:
        return TestClient(self.app, base_url=ADRESSE)

    def als(self, name) -> TestClient:
        c = self.fremd()
        daten = {"name": name, "passwort": GEHEIM}
        if name == "chef":
            with self.app.state.sitzungen() as db:  # auch zweimal in derselben halben Minute
                db.execute(text("UPDATE benutzer SET totp_zuletzt = 0"))
                db.commit()
            daten["code"] = code()
        assert c.post("/api/anmeldung", json=daten).status_code == 200
        return c


@pytest.fixture
def haus(einstellungen):
    return Haus(einstellungen)


def test_platz_vor_dem_hochladen(einstellungen):
    haus = Haus(replace(einstellungen, datei_max_byte=50))
    c = haus.als("anna")
    assert c.get("/api/platz?groesse_byte=50").status_code == 204
    assert c.get("/api/platz?groesse_byte=51").status_code == 413
    assert haus.fremd().get("/api/platz?groesse_byte=1").status_code == 401


def neues_projekt(c, name="Saal") -> str:
    antwort = c.post("/api/projekte", json={"name": name})
    assert antwort.status_code == 201
    return f"/api/projekte/{antwort.json()['id']}"


def lade_hoch(c, p, inhalt=None, **angaben):
    angaben = {"dateiname": "saal.akufora"} | angaben
    return c.post(f"{p}/fassungen", params=angaben, content=inhalt or projektdatei())


def test_ohne_anmeldung_ist_nichts_zu_sehen(haus):
    c = haus.fremd()
    offen = {("GET", "/api/zustand"), ("POST", "/api/anmeldung"), ("DELETE", "/api/anmeldung")}
    geprueft = 0
    for weg in haus.app.routes:
        for art in weg.methods - {"HEAD"}:
            if (art, weg.path) in offen:
                continue
            pfad = re.sub(r"\{[a-z_]+\}", "1", weg.path)
            assert c.request(art, pfad, params={"dateiname": "x"}).status_code == 401, (art, pfad)
            geprueft += 1
    assert geprueft >= 15
    assert c.get("/api/zustand").json() == {"bereit": True}


def test_anmelden_und_abmelden(haus):
    c = haus.fremd()
    falsch = c.post("/api/anmeldung", json={"name": "anna", "passwort": "falsch"})
    unbekannt = c.post("/api/anmeldung", json={"name": "niemand", "passwort": "falsch"})
    assert falsch.status_code == unbekannt.status_code == 401
    assert falsch.json() == unbekannt.json()
    antwort = c.post("/api/anmeldung", json={"name": " Anna ", "passwort": GEHEIM})
    keks = antwort.headers["set-cookie"].lower()
    assert keks.startswith("__host-akufora=")
    for teil in ("httponly", "secure", "samesite=strict", "path=/"):
        assert teil in keks
    assert c.get("/api/ich").json()["anzeigename"] == "Anna"
    wert = dict(c.cookies)
    with haus.app.state.sitzungen() as db:  # der Schluessel selbst steht nicht in der Datenbank
        assert db.scalars(select(Sitzung.schluessel)).one() not in wert.values()
    assert c.delete("/api/anmeldung").status_code == 204
    c.cookies.update(wert)
    assert c.get("/api/ich").status_code == 401  # auch ein kopiertes Cookie gilt nicht mehr


def test_abgelaufene_sitzung(haus):
    c = haus.als("anna")
    with haus.app.state.sitzungen() as db:
        db.scalars(select(Sitzung)).one().gueltig_bis = jetzt()
        db.commit()
    assert c.get("/api/ich").status_code == 401


def test_durchprobieren_wird_gebremst(haus):
    c = haus.fremd()
    for _ in range(20):
        c.post("/api/anmeldung", json={"name": "anna", "passwort": "falsch"})
    richtig = c.post("/api/anmeldung", json={"name": "anna", "passwort": GEHEIM})
    assert richtig.status_code == 429


def test_bremse_vergisst(monkeypatch):
    uhr = [0.0]
    monkeypatch.setattr(anmeldung.time, "monotonic", lambda: uhr[0])
    bremse = anmeldung.Bremse(2, 10.0)
    assert bremse.beginne("a")
    assert bremse.beginne("a")
    assert not bremse.beginne("a") and bremse.beginne("b")
    uhr[0] = 11.0
    assert bremse.beginne("a")


def test_anfragen_von_fremden_seiten(haus):
    c = haus.als("anna")
    for herkunft in ("https://boese.test", "https://licht.akufora.test", "null"):
        antwort = c.post("/api/projekte", json={"name": "x"}, headers={"Origin": herkunft})
        assert antwort.status_code == 403
    eigene = c.post("/api/projekte", json={"name": "x"}, headers={"Origin": ADRESSE})
    assert eigene.status_code == 201


def test_passwort_aendern_beendet_andere_sitzungen(haus):
    hier, dort = haus.als("anna"), haus.als("anna")
    neu = "ein anderes langes Wort"
    pfad = "/api/ich/passwort"
    assert hier.put(pfad, json={"bisher": "falsch", "neu": neu}).status_code == 403
    assert hier.put(pfad, json={"bisher": GEHEIM, "neu": "kurz"}).status_code == 422
    assert hier.put(pfad, json={"bisher": GEHEIM, "neu": neu}).status_code == 204
    assert hier.get("/api/ich").status_code == 200
    assert dort.get("/api/ich").status_code == 401


def test_konten_nur_durch_die_verwaltung(haus):
    chef, anna = haus.als("chef"), haus.als("anna")
    neu = {"name": "dora", "anzeigename": "Dora", "passwort": GEHEIM}
    assert anna.get("/api/benutzer").status_code == 403
    assert anna.post("/api/benutzer", json=neu).status_code == 403
    assert chef.post("/api/benutzer", json=neu).status_code == 201
    assert chef.post("/api/benutzer", json=neu).status_code == 409
    assert chef.post("/api/benutzer", json=neu | {"name": "../x"}).status_code == 422
    liste = chef.get("/api/benutzer")
    assert "passwort" not in liste.text and "argon2" not in liste.text
    nummern = {b["name"]: b["id"] for b in liste.json()}
    assert (
        anna.patch(f"/api/benutzer/{nummern['anna']}", json={"verwaltung": True}).status_code == 403
    )
    assert chef.patch(f"/api/benutzer/{nummern['anna']}", json={"aktiv": False}).status_code == 200
    assert anna.get("/api/ich").status_code == 401
    assert chef.patch(f"/api/benutzer/{nummern['chef']}", json={"aktiv": False}).status_code == 409


def test_rechte_je_projekt(haus):
    anna, ben, carl, chef = (haus.als(n) for n in ("anna", "ben", "carl", "chef"))
    p = neues_projekt(anna)
    f = lade_hoch(anna, p).json()
    datei = f"{p}/fassungen/{f['id']}/datei"
    recht = {"rolle": "lesen"}
    for fremd in (ben, chef):  # auch die Verwaltung sieht fremde Projekte nicht
        assert fremd.get(p).status_code == fremd.get(datei).status_code == 404
        assert fremd.get("/api/projekte").json() == []
        assert lade_hoch(fremd, p).status_code == 404
        assert fremd.put(f"{p}/rechte/ben", json=recht).status_code == 404
    assert anna.put(f"{p}/rechte/ben", json=recht).status_code == 200
    assert anna.put(f"{p}/rechte/carl", json={"rolle": "bearbeiten"}).status_code == 200
    assert ben.get(datei).status_code == 200
    assert lade_hoch(ben, p).status_code == 403
    assert ben.patch(p, json={"name": "y"}).status_code == 403
    assert lade_hoch(carl, p).status_code == 201
    assert carl.put(f"{p}/rechte/carl", json={"rolle": "besitzen"}).status_code == 403
    assert carl.delete(f"{p}/fassungen/{f['id']}").status_code == 403
    assert carl.delete(p).status_code == 403
    assert ben.delete(f"{p}/rechte/ben").status_code == 204  # selbst austreten
    assert ben.get(p).status_code == 404
    # Immer bleibt jemand, dem das Projekt gehoert
    assert anna.delete(f"{p}/rechte/anna").status_code == 409
    assert anna.put(f"{p}/rechte/anna", json=recht).status_code == 409
    assert anna.get(p).json()["rolle"] == "besitzen"


def modell(name="", **mehr) -> bytes:
    kopf = json.dumps({"nodes": [{"name": name}], "meshes": []} | mehr).encode()
    laenge = 20 + len(kopf)
    return struct.pack("<4sIII4s", b"glTF", 2, laenge, len(kopf), b"JSON") + kopf


def bild(breite=10, hoehe=10) -> bytes:
    return struct.pack(">8sI4sII", b"\x89PNG\r\n\x1a\n", 13, b"IHDR", breite, hoehe)


def mit_ansicht(saal="saal_0.glb", modell_=None, bild_=None, **mehr) -> bytes:
    karte = {"titel": "Pegel", "text": "dB(A)", "modell": "karte_0.glb", "legende": "legende_0.png"}
    stand = {"name": "Saal", "saal": saal, "karten": [karte]}
    kopf = {"format": "akufora-ansicht", "version": 1, "staende": [stand]} | mehr
    dateien = {"web/saal_0.glb": modell_ or modell("saal"), "web/karte_0.glb": modell()}
    dateien |= {
        "web/legende_0.png": bild_ or bild(),
        "web/geheim.h5": b"x",
        "lautsprecher/0.h5": b"Messung",
    }
    return projektdatei(dateien=dateien | {"web/ansicht.json": json.dumps(kopf)})


def test_nur_ansehen(haus):
    """Ein Veranstalter sieht den Saal, bekommt aber keine Projektdatei mit Messdaten."""
    anna, ben = haus.als("anna"), haus.als("ben")
    p = neues_projekt(anna)
    f = lade_hoch(anna, p, mit_ansicht()).json()
    ohne = lade_hoch(anna, p).json()
    assert f["ansicht"] and not ohne["ansicht"]
    pfad = f"{p}/fassungen/{f['id']}"
    assert ben.get(f"{pfad}/ansicht").status_code == 404
    assert ben.get(f"{pfad}/ansicht/saal_0.glb").status_code == 404
    anna.put(f"{p}/rechte/ben", json={"rolle": "ansehen"})
    stand = ben.get(f"{pfad}/ansicht").json()["staende"][0]
    assert stand["saal"] == "saal_0.glb" and stand["karten"][0]["modell"] == "karte_0.glb"
    saal = ben.get(f"{pfad}/ansicht/saal_0.glb")
    assert saal.content == modell("saal") and saal.headers["content-type"] == "model/gltf-binary"
    assert ben.get(f"{pfad}/ansicht/legende_0.png").headers["content-type"] == "image/png"
    assert ben.get(f"{pfad}/datei").status_code == 403
    assert lade_hoch(ben, p).status_code == 403
    for name in ("geheim.h5", "ansicht.json", "saal_9.glb", "..%2Flautsprecher%2F0.h5", "0.h5"):
        assert ben.get(f"{pfad}/ansicht/{name}").status_code == 404, name
    assert ben.get(f"{p}/fassungen/{ohne['id']}/ansicht").status_code == 404
    gesehen = ben.get(p)
    assert [r["benutzer"]["name"] for r in gesehen.json()["rechte"]] == ["ben"]
    assert "anna" not in gesehen.text.lower() and "saal.akufora" not in gesehen.text
    assert ben.get("/api/projekte").json()[0]["besitzer"] == []
    assert anna.get("/api/projekte").json()[0]["besitzer"] == ["Anna"]
    assert ben.delete(f"{p}/rechte/ben").status_code == 204


def mit_report(report="report_0.pdf", inhalt=b"%PDF-1.7 Bericht", **karte) -> bytes:
    stand = {"name": "Saal", "saal": "saal_0.glb", "karten": [karte] if karte else []}
    kopf = {"format": "akufora-ansicht", "version": 1, "staende": [stand | {"report": report}]}
    dateien = {"web/saal_0.glb": modell("saal"), "web/report_0.pdf": inhalt}
    dateien |= {"web/karte_0.glb": modell(), "web/ansicht.json": json.dumps(kopf)}
    return projektdatei(dateien=dateien)


def test_report_erst_ab_lesen(haus):
    """Er nennt Absorptionsgrade, die von Herstellern stammen koennen."""
    anna, ben = haus.als("anna"), haus.als("ben")
    p = neues_projekt(anna)
    f = lade_hoch(anna, p, mit_report()).json()
    pfad = f"{p}/fassungen/{f['id']}/ansicht"
    assert anna.get(pfad).json()["staende"][0]["report"] == "report_0.pdf"
    report = anna.get(f"{pfad}/report_0.pdf")
    assert report.content == b"%PDF-1.7 Bericht"
    assert report.headers["content-type"] == "application/pdf"
    assert report.headers["content-disposition"] == "attachment"
    assert anna.get(f"{pfad}/report_1.pdf").status_code == 404
    assert ben.get(f"{pfad}/report_0.pdf").status_code == 404
    anna.put(f"{p}/rechte/ben", json={"rolle": "ansehen"})
    assert "report" not in ben.get(pfad).json()["staende"][0]
    assert ben.get(f"{pfad}/report_0.pdf").status_code == 403
    assert ben.get(f"{pfad}/saal_0.glb").status_code == 200
    anna.put(f"{p}/rechte/ben", json={"rolle": "lesen"})
    assert ben.get(f"{pfad}/report_0.pdf").status_code == 200


@pytest.mark.parametrize(
    "inhalt",
    [
        mit_report(inhalt=b"<html><script>"),
        mit_report(report="report_7.pdf"),  # genannt, aber nicht dabei
        mit_report(report="saal_0.glb"),
        mit_report(report="../projekt.json"),
        # Als Bild ausgegeben, kaemen auch Leute ohne das Recht an den Namen
        mit_report(titel="", text="", modell="karte_0.glb", legende="report_0.pdf"),
        mit_ansicht(saal="../projekt.json"),
        mit_ansicht(saal="saal_7.glb"),  # genannt, aber nicht dabei
        mit_ansicht(version=99),
        mit_ansicht(staende=5),
        mit_ansicht(modell_=b"kein Modell"),
        mit_ansicht(modell_=modell(nodes=[{}] * 6000)),
        mit_ansicht(modell_=modell(nodes=[{"children": [0, 0]}])),
        mit_ansicht(modell_=modell(images=[{"uri": "/api/ich"}])),
        mit_ansicht(modell_=modell(extensionsUsed=["EXT_mesh_gpu_instancing"])),
        mit_ansicht(bild_=bild(100_000, 100_000)),
    ],
)
def test_unlesbare_ansicht(haus, inhalt):
    anna = haus.als("anna")
    antwort = lade_hoch(anna, neues_projekt(anna), inhalt)
    assert antwort.status_code == 422 and "3D-Ansicht" in antwort.json()["detail"]


def test_fassung_nur_ueber_ihr_projekt(haus):
    """Wer ein eigenes Projekt hat, kommt damit nicht an Dateien eines fremden."""
    anna, ben = haus.als("anna"), haus.als("ben")
    f = lade_hoch(anna, neues_projekt(anna)).json()["id"]
    eigenes = neues_projekt(ben)
    assert ben.get(f"{eigenes}/fassungen/{f}/datei").status_code == 404
    assert ben.delete(f"{eigenes}/fassungen/{f}").status_code == 404


def test_fassungen_bleiben_unveraendert(haus):
    anna = haus.als("anna")
    p = neues_projekt(anna)
    eins, zwei = projektdatei("Eins"), projektdatei("Zwei")
    a = lade_hoch(anna, p, eins, dateiname="Größe ä.akufora", kommentar="erster Stand").json()
    b = lade_hoch(anna, p, zwei).json()
    assert (a["nummer"], b["nummer"], a["programmversion"]) == (1, 2, "0.2.0")
    assert [f["nummer"] for f in anna.get(p).json()["fassungen"]] == [2, 1]
    antwort = anna.get(f"{p}/fassungen/{a['id']}/datei")
    assert antwort.content == eins
    assert antwort.headers["content-disposition"].startswith("attachment")
    assert "Gr%C3%B6%C3%9Fe" in antwort.headers["content-disposition"]
    teil = anna.get(f"{p}/fassungen/{b['id']}/datei", headers={"Range": "bytes=4-9"})
    assert teil.status_code == 206 and teil.content == zwei[4:10]
    kurz = anna.get("/api/projekte").json()[0]
    assert kurz["fassungen"] == 2 and kurz["geaendert"] == b["hochgeladen"]
    assert anna.delete(f"{p}/fassungen/{b['id']}").status_code == 204
    assert lade_hoch(anna, p).json()["nummer"] == 2
    assert anna.delete(p).status_code == 204
    assert not [d for d in haus.einstellungen.ablage.rglob("*") if d.is_file()]


@pytest.mark.parametrize(
    "inhalt",
    [
        b"kein Archiv",
        projektdatei(format="anderes"),
        projektdatei()[:-30],
        projektdatei().replace(b"projekt.json", b"projekt.txt "),
    ],
)
def test_andere_dateien_werden_abgelehnt(haus, inhalt):
    anna = haus.als("anna")
    p = neues_projekt(anna)
    antwort = lade_hoch(anna, p, inhalt)
    assert antwort.status_code == 422 and "Projektdatei" in antwort.json()["detail"]
    assert anna.get(p).json()["fassungen"] == []
    assert not [d for d in haus.einstellungen.ablage.rglob("*") if d.is_file()]


def test_aufgeblaehtes_archiv(haus, monkeypatch):
    monkeypatch.setattr("akufora_web.ablage.STRUKTUR_MAX_BYTE", 1000)
    anna = haus.als("anna")
    antwort = lade_hoch(anna, neues_projekt(anna), projektdatei(beschreibung="0" * 100_000))
    assert antwort.status_code == 422 and "umfangreich" in antwort.json()["detail"]


@pytest.mark.parametrize(
    ("grenze", "status"),
    [
        ({"datei_max_byte": 50}, 413),
        ({"ablage_max_byte": 50}, 507),
        ({"frei_min_byte": 2**60}, 507),
    ],
)
def test_platz_ist_begrenzt(einstellungen, grenze, status):
    haus = Haus(replace(einstellungen, **grenze))
    anna = haus.als("anna")
    assert lade_hoch(anna, neues_projekt(anna)).status_code == status


def test_browserseiten(einstellungen, tmp_path):
    (tmp_path / "seiten/assets").mkdir(parents=True)
    (tmp_path / "seiten/index.html").write_text("<p>Start</p>")
    (tmp_path / "seiten/assets/a-1.js").write_text("1")
    c = Haus(replace(einstellungen, seiten=tmp_path / "seiten")).fremd()
    start = c.get("/")
    assert "Start" in start.text and start.headers["cache-control"] == "no-store"
    assert "script-src 'self'" in start.headers["content-security-policy"]
    assert "immutable" in c.get("/assets/a-1.js").headers["cache-control"]
    assert c.get("/api/projekte").status_code == 401
    assert c.get("/api/gibtesnicht").status_code == 404
    for pfad in ("/../web.db", "/%2e%2e/web.db", "/..%5cweb.db"):  # nichts ausserhalb der Seiten
        assert c.get(pfad).status_code == 404


def test_zwei_uebertragungen_zugleich(haus):
    """Jede wird entweder ganz angenommen oder klar abgewiesen; Nummern bleiben eindeutig."""
    anna = haus.als("anna")
    p = neues_projekt(anna)
    gross = projektdatei(beschreibung=os.urandom(3_000_000).hex())
    with TestClient(haus.app, base_url=ADRESSE) as c, ThreadPoolExecutor(4) as pool:
        c.cookies.update(dict(anna.cookies))
        status = [a.status_code for a in pool.map(lambda _: lade_hoch(c, p, gross), range(8))]
    assert set(status) <= {201, 503} and 201 in status
    nummern = [f["nummer"] for f in anna.get(p).json()["fassungen"]]
    assert sorted(nummern) == list(range(1, status.count(201) + 1))


def test_tabellen_passen_zum_programm(einstellungen):
    maschine = verbinde(einstellungen.datenbank)
    stelle_um(maschine)
    stelle_um(maschine)  # ein zweiter Start aendert nichts
    with maschine.connect() as v:
        assert compare_metadata(MigrationContext.configure(v), Basis.metadata) == []


def archiv(dateien, art=zipfile.ZIP_DEFLATED) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", art) as z:
        for name, inhalt in dateien:
            z.writestr(name, inhalt)
    return puffer.getvalue()


def test_kleine_datei_belegt_nicht_viel_speicher(haus):
    c = haus.als("anna")
    p = neues_projekt(c)
    listen = '{"format":"akufora-projekt","a":[' + "[]," * 2_000_000 + "0]}"
    viele = [(f"{i}", "") for i in range(8_000)]
    for inhalt in (archiv([("projekt.json", listen)]), archiv(viele)):
        tracemalloc.start()
        try:
            antwort = lade_hoch(c, p, inhalt)
            spitze = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert antwort.status_code == 422 and "umfangreich" in antwort.json()["detail"]
        assert spitze < 60e6
    assert not list(haus.einstellungen.ablage.glob("*.teil"))


def test_grosse_anfragen_ohne_konto(haus):
    c = haus.fremd()
    assert c.post("/api/anmeldung", content=b"x" * 100_000).status_code == 413
    assert c.post("/api/anmeldung", content=iter([b"x"])).status_code == 411


def test_bremse_haelt_auch_bei_vielen_zugleich(haus, monkeypatch):
    laufend, hoechstens, sperre = [0], [0], threading.Lock()
    pruefe = anmeldung._argon.verify

    class Zaehler:
        def verify(self, *a):
            with sperre:
                laufend[0] += 1
                hoechstens[0] = max(laufend[0], hoechstens[0])
            try:
                return pruefe(*a)
            finally:
                with sperre:
                    laufend[0] -= 1

    monkeypatch.setattr(anmeldung, "_argon", Zaehler())
    falsch = {"name": "anna", "passwort": "falsch"}
    with haus.fremd() as c, ThreadPoolExecutor(30) as faeden:
        antworten = faeden.map(lambda _: c.post("/api/anmeldung", json=falsch), range(40))
        zahlen = [a.status_code for a in antworten]
    assert zahlen.count(401) == 20 and zahlen.count(429) == 20
    assert hoechstens[0] <= 2


def test_gelungene_anmeldungen_zaehlen_nicht(haus):
    for _ in range(25):
        haus.als("anna")


def test_anschluss():
    a = anmeldung.anschluss
    assert a("2001:db8:1:2:3::4") == a("2001:db8:1:2:ffff::1") != a("2001:db8:1:3::1")
    assert a("::ffff:192.0.2.1") == a("192.0.2.1") != a("192.0.2.2")
    assert a("testclient") == "testclient"


@pytest.mark.parametrize("name", ["Setup.exe", "a/b.akufora", "a\0.akufora", ".akufora", ""])
def test_nur_projektdateien_als_name(haus, name):
    c = haus.als("anna")
    assert lade_hoch(c, neues_projekt(c), dateiname=name).status_code == 422


def test_steuerzeichen(haus):
    c = haus.als("anna")
    for name in ("a\0b", "a\x1bb", "a\u202eb"):
        assert c.post("/api/projekte", json={"name": name}).status_code == 422
    assert c.post("/api/projekte", json={"name": "Säle", "beschreibung": "a\nb"}).status_code == 201


@pytest.mark.parametrize("pause", [30, 0.05], ids=["stillstand", "troepfelnd"])
def test_wer_nicht_sendet_gibt_das_hochladen_frei(haus, monkeypatch, pause):
    monkeypatch.setattr("akufora_web.app.STILLE_S", 0.2)
    c = haus.als("anna")
    p = neues_projekt(c)
    schluessel = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
    gesendet = []

    async def empfange():
        if gesendet:
            await asyncio.sleep(pause)
        gesendet.append(1)
        return {"type": "http.request", "body": b"P", "more_body": True}

    antworten = []

    async def sende(nachricht):
        antworten.append(nachricht)

    kopf = {"host": "akufora.test", "content-length": "1000", "cookie": schluessel}
    anfrage = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
        "scheme": "https", "path": f"{p}/fassungen", "raw_path": f"{p}/fassungen".encode(),
        "query_string": b"dateiname=a.akufora", "root_path": "", "client": ("192.0.2.1", 1),
        "server": ("akufora.test", 443),
        "headers": [(k.encode(), v.encode()) for k, v in kopf.items()],
    }  # fmt: skip
    asyncio.run(asyncio.wait_for(haus.app(anfrage, empfange, sende), 10))
    assert antworten[0]["status"] == 400
    assert lade_hoch(c, p).status_code == 201


@pytest.mark.parametrize("art", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_nur_begrenzbare_packarten(haus, art):
    c = haus.als("anna")
    kopf = json.dumps({"format": "akufora-projekt", "programmversion": "1"})
    antwort = lade_hoch(c, neues_projekt(c), archiv([("projekt.json", kopf)], art))
    assert antwort.status_code == 422


def test_lange_programmversion(haus):
    c = haus.als("anna")
    p = neues_projekt(c)
    assert lade_hoch(c, p, projektdatei(programmversion="1\0" * 99)).json()["programmversion"] == (
        "1" * 20
    )
    assert lade_hoch(c, p, projektdatei(programmversion=["x"])).json()["programmversion"] == ""


@pytest.mark.parametrize(
    "art, weg",
    [
        ("PUT", "/api/projekte/x/rechte/fassungen"),
        ("PATCH", "/api/projekte/fassungen"),
        ("POST", "/api/anmeldung?x=/fassungen"),
        ("POST", "/api/projekte/x/y/fassungen"),
    ],
)
def test_groessengrenze_ohne_umweg(haus, art, weg):
    assert haus.fremd().request(art, weg, content=b"x" * 100_000).status_code == 413


def laufende(haus, wege, schluessel):
    """Beginnt Abrufe, deren Empfaenger nach dem Anfang nichts mehr abnimmt."""

    async def hole(weg):
        async def empfange():
            if not getattr(empfange, "gelesen", False):
                empfange.gelesen = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.sleep(30)

        async def sende(nachricht):
            if nachricht["type"] == "http.response.body" and nachricht.get("body"):
                await asyncio.sleep(30)

        kopf = {"host": "akufora.test", "cookie": schluessel}
        await haus.app(
            {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
                "scheme": "https", "path": weg, "raw_path": weg.encode(), "query_string": b"",
                "root_path": "", "client": ("192.0.2.1", 1), "server": ("akufora.test", 443),
                "headers": [(k.encode(), v.encode()) for k, v in kopf.items()],
            },
            empfange,
            sende,
        )  # fmt: skip

    return [asyncio.ensure_future(hole(w)) for w in wege]


@pytest.mark.parametrize("ziel", ["datei", "ansicht/saal_0.glb"])
def test_langsame_empfaenger_halten_niemanden_auf(haus, ziel):
    c = haus.als("anna")
    p = neues_projekt(c)
    f = lade_hoch(c, p, mit_ansicht()).json()["id"]
    schluessel = "; ".join(f"{k}={v}" for k, v in c.cookies.items())

    async def ablauf():
        laeuft = laufende(haus, [f"{p}/fassungen/{f}/{ziel}"] * 25, schluessel)
        await asyncio.sleep(1.5)
        assert not any(a.done() for a in laeuft)
        frei = await asyncio.wait_for(asyncio.to_thread(c.get, "/api/ich"), 5)
        for a in laeuft:
            a.cancel()
        await asyncio.gather(*laeuft, return_exceptions=True)
        return frei.status_code

    assert asyncio.run(ablauf()) == 200


def test_viele_anfragen_zugleich(haus):
    c = haus.als("anna")
    p = neues_projekt(c)
    wege = ["/api/ich", "/api/projekte", p] * 50
    beginn = time.monotonic()
    with c, ThreadPoolExecutor(150) as faeden:
        zahlen = {a.status_code for a in faeden.map(c.get, wege)}
    assert zahlen == {200} and time.monotonic() - beginn < 20


def zwischen(monkeypatch, ziel, name, tue):
    """Fuehrt tue() einmal aus, unmittelbar nachdem ziel.name fertig ist."""
    vorher, offen = getattr(ziel, name), [tue]

    def danach(*a, **k):
        ergebnis = vorher(*a, **k)
        if offen:
            offen.pop()()
        return ergebnis

    monkeypatch.setattr(ziel, name, danach)


def test_ruecksetzen_gewinnt_gegen_laufende_anmeldung(haus, monkeypatch):
    chef, fremd = haus.als("chef"), haus.fremd()
    anna = next(b["id"] for b in chef.get("/api/benutzer").json() if b["name"] == "anna")
    neu = {"passwort": "ein ganz neues Wort"}
    setze = lambda: chef.patch(f"/api/benutzer/{anna}", json=neu)  # noqa: E731
    zwischen(monkeypatch, anmeldung, "pruefe", setze)
    alt = {"name": "anna", "passwort": GEHEIM}
    assert fremd.post("/api/anmeldung", json=alt).status_code == 401
    assert fremd.post("/api/anmeldung", json=alt | neu).status_code == 200


def test_ruecksetzen_gewinnt_gegen_laufenden_wechsel(haus, monkeypatch):
    chef, dieb = haus.als("chef"), haus.als("anna")
    anna = next(b["id"] for b in chef.get("/api/benutzer").json() if b["name"] == "anna")
    neu = {"passwort": "ein ganz neues Wort"}
    zwischen(
        monkeypatch, anmeldung, "stimmt", lambda: chef.patch(f"/api/benutzer/{anna}", json=neu)
    )
    wechsel = {"bisher": GEHEIM, "neu": "das Wort des Diebes"}
    assert dieb.put("/api/ich/passwort", json=wechsel).status_code == 401
    richtig = {"name": "anna"} | neu
    assert haus.fremd().post("/api/anmeldung", json=richtig).status_code == 200


def test_gesperrtes_konto_legt_nichts_mehr_ab(haus, monkeypatch):
    chef, anna = haus.als("chef"), haus.als("anna")
    p = neues_projekt(anna)
    nr = next(b["id"] for b in chef.get("/api/benutzer").json() if b["name"] == "anna")
    from akufora_web import ablage

    sperre = lambda: chef.patch(f"/api/benutzer/{nr}", json={"aktiv": False})  # noqa: E731
    zwischen(monkeypatch, ablage, "lies_ansicht", sperre)
    assert lade_hoch(anna, p).status_code == 401
    assert not list(haus.einstellungen.ablage.rglob("*.akufora"))


@pytest.mark.skipif(
    not os.environ.get("AKUFORA_WEB_TESTDATENBANK"), reason="SQLite kennt keine Zeilensperren"
)
def test_entzogenes_recht_wirkt_sofort(haus):
    """Ben wartet auf die Sperre des Projekts, waehrend ihm Anna das Recht nimmt."""
    anna, ben = haus.als("anna"), haus.als("ben")
    p = neues_projekt(anna)
    anna.put(f"{p}/rechte/ben", json={"rolle": "besitzen"})
    kennung = p.rsplit("/", 1)[1]
    with haus.app.state.sitzungen() as db, ThreadPoolExecutor(1) as faden:
        db.execute(text("SELECT id FROM projekt WHERE id = :k FOR UPDATE"), {"k": kennung})
        loescht = faden.submit(ben.delete, p)
        time.sleep(1)
        db.execute(
            text("DELETE FROM recht WHERE projekt_id = :k AND benutzer_id = "
                 "(SELECT id FROM benutzer WHERE name = 'ben')"), {"k": kennung},
        )  # fmt: skip
        db.commit()
        assert loescht.result(10).status_code == 404
    assert anna.get(p).status_code == 200


def test_fremde_sperren_niemanden_aus(haus, monkeypatch):
    monkeypatch.setattr(anmeldung, "pruefe", lambda db, name, wort: None)
    app = haus.app
    falsch = {"name": "anna", "passwort": "falsch"}
    for i in range(6):
        c = TestClient(app, base_url=ADRESSE, client=(f"192.0.2.{i}", 1))
        for _ in range(20):
            c.post("/api/anmeldung", json=falsch)
    monkeypatch.undo()
    fremd = TestClient(app, base_url=ADRESSE, client=("192.0.2.99", 1))
    richtig = {"name": "anna", "passwort": GEHEIM}
    assert fremd.post("/api/anmeldung", json=richtig).status_code == 429


def test_vertrauter_anschluss_bleibt_offen(haus, monkeypatch):
    haus.als("anna")  # von "testclient"
    for i in range(6):
        c = TestClient(haus.app, base_url=ADRESSE, client=(f"192.0.2.{i}", 1))
        with monkeypatch.context() as m:
            m.setattr(anmeldung, "pruefe", lambda db, name, wort: None)
            for _ in range(20):
                c.post("/api/anmeldung", json={"name": "anna", "passwort": "falsch"})
    haus.als("anna")


def test_namen_raten_wird_gebremst(haus):
    c = haus.als("anna")
    p = neues_projekt(c)
    recht = {"rolle": "lesen"}
    zahlen = [c.put(f"{p}/rechte/x{i}", json=recht).status_code for i in range(35)]
    assert zahlen.count(404) == 30 and zahlen[-1] == 429


def test_zahl_der_projekte(haus, monkeypatch):
    monkeypatch.setattr("akufora_web.app.PROJEKTE_MAX", 2)
    c = haus.als("anna")
    zahlen = [c.post("/api/projekte", json={"name": "x"}).status_code for _ in range(3)]
    assert zahlen == [201, 201, 409]


def test_protokoll_ohne_dateinamen():
    from akufora_web.app import _ohne_angaben

    werte = ("192.0.2.1:1", "POST", "/api/x?dateiname=geheim", "1.1", 201)
    zeile = logging.LogRecord("a", 20, "", 0, "%s %s %s %s %d", werte, None)
    assert _ohne_angaben(zeile) and zeile.getMessage() == "192.0.2.1:1 POST /api/x 1.1 201"


@pytest.mark.parametrize(
    "zeit_s, erwartet",
    [
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
        (20000000000, "353130"),
    ],
)
def test_einmalcodes_nach_rfc_6238(zeit_s, erwartet):
    assert anmeldung.einmalcode(GEHEIMNIS, zeit_s // 30) == erwartet


def test_einmalcode_gilt_kurz_und_nur_einmal(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 3000.0)
    gut = [s for s in range(95, 106) if anmeldung.loese_ein(GEHEIMNIS, code(s - 100)) == s]
    assert gut == [99, 100, 101]
    assert anmeldung.loese_ein(GEHEIMNIS, code(), zuletzt=100) is None
    assert anmeldung.loese_ein(GEHEIMNIS, code()[:3] + " " + code()[3:]) == 100
    for falsch in ("", "ä", "٠٠٠٠٠٠", "1" * 20):
        assert anmeldung.loese_ein(GEHEIMNIS, falsch) is None


def test_anmelden_mit_zweitem_faktor(haus):
    c, daten = haus.fremd(), {"name": "chef", "passwort": GEHEIM}
    ohne = c.post("/api/anmeldung", json=daten)
    assert ohne.status_code == 428 and "set-cookie" not in ohne.headers
    assert c.post("/api/anmeldung", json=daten | {"code": code(5)}).status_code == 428
    # Ein falsches Passwort verraet nicht, dass es den zweiten Faktor gibt
    falsch = daten | {"passwort": "falsch", "code": code()}
    assert c.post("/api/anmeldung", json=falsch).status_code == 401
    assert c.get("/api/ich").status_code == 401
    benutzt = daten | {"code": code()}
    gut = c.post("/api/anmeldung", json=benutzt)
    assert gut.status_code == 200 and gut.json()["zweiter_faktor"] is True
    assert GEHEIMNIS not in gut.text and "totp" not in gut.text
    assert haus.fremd().post("/api/anmeldung", json=benutzt).status_code == 428


def test_codes_durchprobieren_wird_gebremst(haus):
    daten = {"name": "chef", "passwort": GEHEIM, "code": "000000"}
    zahlen = []
    for i in range(12):  # auch von wechselnden Anschluessen
        c = TestClient(haus.app, base_url=ADRESSE, client=(f"192.0.2.{i}", 1))
        zahlen.append(c.post("/api/anmeldung", json=daten).status_code)
    assert zahlen == [428] * 10 + [429] * 2
    assert c.post("/api/anmeldung", json=daten | {"code": code()}).status_code == 429


def test_faktor_einrichten_und_entfernen(haus):
    anna, handy = haus.als("anna"), haus.als("anna")
    weg = "/api/ich/zweiter-faktor"
    neu = anna.get(weg).json()
    assert neu["geheimnis"] in neu["adresse"] and neu["bild"].startswith("data:image/svg+xml")
    assert anna.get("/api/ich").json()["zweiter_faktor"] is False  # erst nach der Bestaetigung
    daten = {"passwort": GEHEIM, "geheimnis": neu["geheimnis"]}
    daten["code"] = code(geheimnis=neu["geheimnis"])
    assert anna.put(weg, json=daten | {"passwort": "falsch"}).status_code == 403
    assert anna.put(weg, json=daten | {"code": "12"}).status_code == 428
    assert anna.put(weg, json=daten | {"geheimnis": "KURZ"}).status_code == 422
    assert anna.get("/api/ich").json()["zweiter_faktor"] is False
    assert anna.put(weg, json=daten).json()["ich"]["zweiter_faktor"] is True
    assert handy.get("/api/ich").status_code == 401  # andere Geraete sind abgemeldet
    assert anna.put(weg, json=daten).status_code == 409
    ab = {"passwort": GEHEIM, "code": daten["code"]}
    assert anna.post(f"{weg}/entfernen", json=ab).status_code == 428  # schon benutzt
    ab["code"] = code(1, neu["geheimnis"])
    assert anna.post(f"{weg}/entfernen", json=ab | {"passwort": "falsch"}).status_code == 403
    assert anna.post(f"{weg}/entfernen", json=ab).json()["zweiter_faktor"] is False
    haus.als("anna")


def test_verwaltung_nur_mit_zweitem_faktor(haus):
    chef, anna = haus.als("chef"), haus.als("anna")
    nummern = {b["name"]: b["id"] for b in chef.get("/api/benutzer").json()}
    hoch = chef.patch(f"/api/benutzer/{nummern['anna']}", json={"verwaltung": True})
    assert hoch.json()["verwaltung"] is True
    neu = {"name": "dora", "anzeigename": "Dora", "passwort": GEHEIM}
    for antwort in (
        anna.get("/api/benutzer"),
        anna.post("/api/benutzer", json=neu),
        anna.patch(f"/api/benutzer/{nummern['ben']}", json={"aktiv": False}),
    ):
        assert antwort.status_code == 403 and "zweiten Faktor" in antwort.json()["detail"]
    # Den eigenen nur mit Passwort und Code, den von anderen etwa nach Handyverlust
    ohne = {"zweiter_faktor": False}
    assert chef.patch(f"/api/benutzer/{nummern['chef']}", json=ohne).status_code == 409
    vorschlag = anna.get("/api/ich/zweiter-faktor").json()["geheimnis"]
    daten = {"passwort": GEHEIM, "geheimnis": vorschlag, "code": code(geheimnis=vorschlag)}
    assert anna.put("/api/ich/zweiter-faktor", json=daten).status_code == 200
    assert anna.get("/api/benutzer").status_code == 200
    ziel = f"/api/benutzer/{nummern['anna']}"
    assert chef.patch(ziel, json={"zweiter_faktor": True}).status_code == 422
    assert chef.patch(ziel, json=ohne).json()["zweiter_faktor"] is False
    assert anna.get("/api/ich").status_code == 401
    # Ein neues Passwort allein nimmt den zweiten Faktor nicht weg
    with haus.app.state.sitzungen() as db:
        konto(db, "chef", None, False, GEHEIM)
        assert db.get(Benutzer, nummern["chef"]).zweiter_faktor
        konto(db, "chef", None, False, GEHEIM, ohne_faktor=True)
        assert not db.get(Benutzer, nummern["chef"]).zweiter_faktor


def test_recht_projekte_anzulegen(haus):
    chef, carl, anna = haus.als("chef"), haus.als("carl"), haus.als("anna")
    assert carl.get("/api/ich").json()["anlegen"] is False
    assert carl.post("/api/projekte", json={"name": "x"}).status_code == 403
    # In freigegebenen Projekten arbeitet das Konto wie bisher
    p = neues_projekt(anna)
    anna.put(f"{p}/rechte/carl", json={"rolle": "bearbeiten"})
    assert lade_hoch(carl, p).status_code == 201
    nr = carl.get("/api/ich").json()["id"]
    assert chef.patch(f"/api/benutzer/{nr}", json={"anlegen": True}).status_code == 200
    neues_projekt(carl)
    dora = {"name": "dora", "anzeigename": "Dora", "passwort": GEHEIM}
    assert chef.post("/api/benutzer", json=dora).json()["anlegen"] is False


def test_umstellung_behaelt_das_recht(tmp_path):
    from alembic import command
    from alembic.config import Config

    from akufora_web import datenbank

    maschine = verbinde(f"sqlite:///{tmp_path / 'alt.db'}")
    angaben = Config()
    ordner = os.path.join(os.path.dirname(datenbank.__file__), "umstellungen")
    angaben.set_main_option("script_location", ordner)
    with maschine.begin() as v:
        angaben.attributes["connection"] = v
        command.upgrade(angaben, "0002")
        v.execute(
            text("INSERT INTO benutzer (name, anzeigename, passwort, verwaltung, aktiv, erstellt)"
                 " VALUES ('alt', 'Alt', 'x', true, true, '2026-12-30')")
        )  # fmt: skip
    stelle_um(maschine)
    with maschine.begin() as v:
        assert v.execute(text("SELECT anlegen, totp, totp_zuletzt FROM benutzer")).one() == (
            1, None, 0,
        )  # fmt: skip


def teams_projekt(haus):
    """Anna besitzt es, Ben darf bearbeiten, Carl nur lesen."""
    anna, ben, carl = haus.als("anna"), haus.als("ben"), haus.als("carl")
    p = neues_projekt(anna)
    anna.put(f"{p}/rechte/ben", json={"rolle": "bearbeiten"})
    anna.put(f"{p}/rechte/carl", json={"rolle": "lesen"})
    return p, anna, ben, carl


def datei(*herkunft) -> bytes:
    return projektdatei(herkunft=[z * 32 for z in herkunft])


def test_nur_eine_person_arbeitet_am_projekt(haus):
    p, anna, ben, carl = teams_projekt(haus)
    assert anna.get(p).json()["ausleihe"] is None
    seit = ben.put(f"{p}/ausleihe").json()["ausleihe"]["seit"]
    assert ben.put(f"{p}/ausleihe").json()["ausleihe"]["seit"] == seit  # noch einmal schadet nicht
    for c in (anna, carl):
        assert c.get(p).json()["ausleihe"]["benutzer"]["name"] == "ben"
        assert c.get("/api/projekte").json()[0]["ausleihe"]["benutzer"]["anzeigename"] == "Ben"
    assert anna.put(f"{p}/ausleihe").status_code == 409
    assert carl.put(f"{p}/ausleihe").status_code == 403
    assert carl.delete(f"{p}/ausleihe").status_code == 403
    assert lade_hoch(anna, p).status_code == 409  # auch wer besitzt
    assert not list(haus.einstellungen.ablage.rglob("*.akufora"))
    assert lade_hoch(ben, p, behalten=True).status_code == 201
    assert anna.get(p).json()["ausleihe"]["seit"] == seit
    assert lade_hoch(ben, p).status_code == 201  # danach ist es frei
    assert anna.get(p).json()["ausleihe"] is None
    # Eine vergessene Ausleihe beendet, wer besitzt, sonst niemand
    anna.put(f"{p}/ausleihe")
    assert ben.delete(f"{p}/ausleihe").status_code == 409
    anna.delete(f"{p}/ausleihe")
    ben.put(f"{p}/ausleihe")
    assert anna.delete(f"{p}/ausleihe").status_code == 204
    assert anna.put(f"{p}/ausleihe").status_code == 200
    fremd = haus.als("chef")
    for art in ("PUT", "DELETE"):
        assert fremd.request(art, f"{p}/ausleihe").status_code == 404


def test_gleichzeitig_ausleihen(haus):
    p, anna, ben, _ = teams_projekt(haus)
    for _ in range(5):
        with ThreadPoolExecutor(2) as faeden:
            zahlen = sorted(faeden.map(lambda c: c.put(f"{p}/ausleihe").status_code, (anna, ben)))
        assert zahlen == [200, 409]
        anna.delete(f"{p}/ausleihe")


def test_ausleihe_waehrend_der_uebertragung(haus, monkeypatch):
    from akufora_web import ablage

    p, anna, ben, _ = teams_projekt(haus)
    zwischen(monkeypatch, ablage, "lies_ansicht", lambda: ben.put(f"{p}/ausleihe"))
    assert lade_hoch(anna, p).status_code == 409
    assert not list(haus.einstellungen.ablage.rglob("*.akufora"))


def test_anfragen(haus):
    p, anna, ben, carl = teams_projekt(haus)
    text_ = {"nachricht": "Brauche es bis Freitag"}
    assert ben.put(f"{p}/anfrage", json=text_).status_code == 409  # es ist ja frei
    anna.put(f"{p}/ausleihe")
    assert anna.put(f"{p}/anfrage", json=text_).status_code == 409
    assert carl.put(f"{p}/anfrage", json=text_).status_code == 403
    assert ben.put(f"{p}/anfrage", json={"nachricht": "x" * 501}).status_code == 422
    ben.put(f"{p}/anfrage", json={})
    assert ben.put(f"{p}/anfrage", json=text_).status_code == 204
    for liste in (anna.get(p).json(), anna.get("/api/projekte").json()[0]):
        (eine,) = liste["anfragen"]
        assert eine["benutzer"]["name"] == "ben" and eine["nachricht"] == text_["nachricht"]
    assert carl.get(p).json()["anfragen"] == []
    # Sie bleibt nach dem Zurueckgeben, bis Ben das Projekt holt
    anna.delete(f"{p}/ausleihe")
    assert len(ben.get(p).json()["anfragen"]) == 1
    assert ben.put(f"{p}/ausleihe").json()["anfragen"] == []
    ben.delete(f"{p}/ausleihe")
    anna.put(f"{p}/ausleihe")
    ben.put(f"{p}/anfrage", json=text_)
    assert ben.delete(f"{p}/anfrage").status_code == 204
    assert anna.get(p).json()["anfragen"] == []


def test_ohne_recht_keine_ausleihe(haus):
    p, anna, ben, _ = teams_projekt(haus)
    ben.put(f"{p}/ausleihe")
    anna.put(f"{p}/rechte/ben", json={"rolle": "lesen"})
    assert anna.get(p).json()["ausleihe"] is None
    anna.put(f"{p}/ausleihe")
    anna.put(f"{p}/rechte/ben", json={"rolle": "bearbeiten"})
    ben.put(f"{p}/anfrage", json={})
    assert ben.delete(f"{p}/rechte/ben").status_code == 204
    assert anna.get(p).json()["anfragen"] == []
    # Wer nur ansieht, erfaehrt nicht, bei wem es liegt
    anna.put(f"{p}/rechte/ben", json={"rolle": "ansehen"})
    for stand in (ben.get(p).json(), ben.get("/api/projekte").json()[0]):
        assert stand["ausleihe"] is None and stand["anfragen"] == []
    assert "Anna" not in ben.get("/api/projekte").text
    ben.put(f"{p}/ausleihe")
    assert anna.delete(p).status_code == 204  # samt Ausleihe


def test_fehlende_aenderungen_fallen_auf(haus):
    p, anna, ben, _ = teams_projekt(haus)
    assert lade_hoch(anna, p, datei("a")).json()["kennung"] == "a" * 32
    assert lade_hoch(ben, p, datei("a", "b")).status_code == 201
    # Anna geht noch von ihrer ersten Fassung aus
    fehlt = lade_hoch(anna, p, datei("a", "c"))
    assert fehlt.status_code == 409 and "neueren Fassung" in fehlt.json()["detail"]
    assert lade_hoch(anna, p, projektdatei()).status_code == 409  # ohne Angabe ebenso
    assert lade_hoch(anna, p, datei("a", "b", "d")).status_code == 201
    # Nur eigene Fassungen dazwischen: Sie weiss, was sie getan hat
    assert lade_hoch(anna, p, datei("a", "b", "e")).status_code == 201
    assert anna.get("/api/projekte").json()[0]["kennung"] == "e" * 32
    assert lade_hoch(anna, p, projektdatei(herkunft=["<b>"])).status_code == 422
    assert lade_hoch(ben, p, datei("a", "b", "d", "e", "f")).status_code == 201


def test_fassungen_ohne_kennung_sperren_niemanden_aus(haus):
    p, anna, ben, _ = teams_projekt(haus)
    assert lade_hoch(anna, p, projektdatei()).status_code == 201  # Akufora bis 0.1.2
    assert lade_hoch(ben, p, datei("b")).status_code == 201


FAKTOR, NOTFALL = "/api/ich/zweiter-faktor", "/api/ich/notfallcodes"


def mit_notfallcodes(haus, name="anna"):
    """Richtet den zweiten Faktor ein; Browser, Geheimnis und Notfallcodes."""
    c = haus.als(name)
    geheimnis = c.get(FAKTOR).json()["geheimnis"]
    daten = {"passwort": GEHEIM, "geheimnis": geheimnis, "code": code(geheimnis=geheimnis)}
    return c, geheimnis, c.put(FAKTOR, json=daten).json()["codes"]


def melde_an(haus, name, code_):
    c = haus.fremd()
    daten = {"name": name, "passwort": GEHEIM, "code": code_}
    return c, c.post("/api/anmeldung", json=daten)


def test_handy_verloren(haus):
    alt, geheimnis, codes = mit_notfallcodes(haus)
    assert len(set(codes)) == 10 and all(re.fullmatch(r"([A-Z2-7]{4}-?){3}", c) for c in codes)
    assert alt.get("/api/ich").json()["notfallcodes"] == 10
    with haus.app.state.sitzungen() as db:  # in der Datenbank stehen nur Streuwerte
        gespeichert = db.execute(text("SELECT streuwert FROM notfallcode")).scalars().all()
    assert len(gespeichert) == 10 and all(len(s) == 64 for s in gespeichert)
    ohne_passwort = {"name": "anna", "passwort": "falsch", "code": codes[0]}
    assert haus.fremd().post("/api/anmeldung", json=ohne_passwort).status_code == 401
    # Klein, mit Leerzeichen, mit 0 statt O: alles gut
    c, antwort = melde_an(haus, "anna", codes[0].lower().replace("-", " ").replace("o", "0"))
    assert antwort.status_code == 200
    assert antwort.json()["notfall"] is True and antwort.json()["notfallcodes"] == 9
    assert melde_an(haus, "anna", codes[0])[1].status_code == 428  # gilt nur einmal
    # Das alte Handy entfernen: mit Passwort, aber ohne weiteren Code
    assert c.post(f"{FAKTOR}/entfernen", json={"passwort": "falsch"}).status_code == 403
    weg = c.post(f"{FAKTOR}/entfernen", json={"passwort": GEHEIM}).json()
    assert (weg["zweiter_faktor"], weg["notfall"], weg["notfallcodes"]) == (False, False, 0)
    assert alt.get("/api/ich").status_code == 401  # auch auf dem verlorenen Handy
    neu = c.get(FAKTOR).json()["geheimnis"]
    daten = {"passwort": GEHEIM, "geheimnis": neu, "code": code(geheimnis=neu)}
    frisch = c.put(FAKTOR, json=daten).json()["codes"]
    assert melde_an(haus, "anna", codes[1])[1].status_code == 428
    assert melde_an(haus, "anna", code(1, geheimnis))[1].status_code == 428
    assert melde_an(haus, "anna", frisch[0])[1].status_code == 200


def test_notfall_gilt_nur_kurz_und_nur_in_dieser_sitzung(haus):
    alt, _, codes = mit_notfallcodes(haus)
    c, _ = melde_an(haus, "anna", codes[0])
    ohne = {"passwort": GEHEIM}
    assert alt.get("/api/ich").json()["notfall"] is False
    assert alt.post(f"{FAKTOR}/entfernen", json=ohne).status_code == 428
    assert alt.post(NOTFALL, json=ohne).status_code == 428
    with haus.app.state.sitzungen() as db:
        db.execute(update(Sitzung).values(notfall_bis=jetzt()))
        db.commit()
    assert c.get("/api/ich").json()["notfall"] is False
    assert c.post(f"{FAKTOR}/entfernen", json=ohne).status_code == 428
    assert c.post(f"{FAKTOR}/entfernen", json=ohne | {"code": codes[1]}).status_code == 200


def test_notfallcodes_erneuern(haus):
    anna, geheimnis, alte = mit_notfallcodes(haus)
    assert haus.als("ben").post(NOTFALL, json={"passwort": GEHEIM}).status_code == 409
    daten = {"passwort": GEHEIM, "code": code(1, geheimnis)}
    neue = anna.post(NOTFALL, json=daten).json()
    assert neue["ich"]["notfallcodes"] == 10 and not set(neue["codes"]) & set(alte)
    assert melde_an(haus, "anna", alte[0])[1].status_code == 428
    # Codes anderer helfen nicht
    mit_notfallcodes(haus, "ben")
    assert melde_an(haus, "ben", neue["codes"][0])[1].status_code == 428
    # Hilft die Verwaltung, verfallen sie auch
    chef, nr = haus.als("chef"), anna.get("/api/ich").json()["id"]
    konten = chef.get("/api/benutzer")
    assert "notfall" not in konten.text
    chef.patch(f"/api/benutzer/{nr}", json={"zweiter_faktor": False})
    with haus.app.state.sitzungen() as db:
        assert db.scalar(text(f"SELECT count(*) FROM notfallcode WHERE benutzer_id = {nr}")) == 0


def test_notfallcode_gilt_auch_gleichzeitig_nur_einmal(haus):
    _, _, codes = mit_notfallcodes(haus)
    with ThreadPoolExecutor(2) as faeden:
        zahlen = faeden.map(lambda _: melde_an(haus, "anna", codes[0])[1].status_code, range(2))
        assert sorted(zahlen) == [200, 428]


def test_notfallcodes_durchprobieren_wird_gebremst(haus):
    _, _, codes = mit_notfallcodes(haus)
    zahlen = [melde_an(haus, "anna", "AAAA-AAAA-AAAA")[1].status_code for _ in range(10)]
    assert zahlen == [428] * 10 and melde_an(haus, "anna", codes[0])[1].status_code == 429
