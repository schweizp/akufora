# SPDX-License-Identifier: GPL-3.0-or-later
"""Wer darf was, und kommt jede Datei unveraendert zurueck?"""

import asyncio
import io
import json
import os
import re
import threading
import tracemalloc
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from akufora_web import anmeldung
from akufora_web.app import erstelle_app
from akufora_web.datenbank import Basis, Sitzung, jetzt, stelle_um, verbinde
from akufora_web.einstellungen import Einstellungen
from akufora_web.verwaltung import konto

GEHEIM = "sehr geheimes Wort"
ADRESSE = "https://akufora.test"


def projektdatei(name="Stadtsaal", dateien=None, **mehr) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as archiv:
        kopf = {"format": "akufora-projekt", "version": 1, "name": name, "programmversion": "0.1.3"}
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
    return Einstellungen(
        datenbank=adresse or f"sqlite:///{tmp_path / 'web.db'}",
        ablage=tmp_path / "ablage",
        adresse=ADRESSE,
        frei_min_byte=0,
    )


class Haus:
    """Eine laufende Plattform mit den Konten chef (Verwaltung), anna, ben und carl."""

    def __init__(self, einstellungen):
        self.einstellungen = einstellungen
        self.app = erstelle_app(einstellungen)
        with self.app.state.sitzungen() as db:
            for name in ("chef", "anna", "ben", "carl"):
                konto(db, name, name.title(), name == "chef", GEHEIM)

    def fremd(self) -> TestClient:
        return TestClient(self.app, base_url=ADRESSE)

    def als(self, name) -> TestClient:
        c = self.fremd()
        assert c.post("/api/anmeldung", json={"name": name, "passwort": GEHEIM}).status_code == 200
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


def mit_ansicht(saal="saal_0.glb", **mehr) -> bytes:
    karte = {"titel": "Pegel", "text": "dB(A)", "modell": "karte_0.glb", "legende": "legende_0.png"}
    stand = {"name": "Saal", "saal": saal, "karten": [karte]}
    kopf = {"format": "akufora-ansicht", "version": 1, "staende": [stand]} | mehr
    dateien = {"web/saal_0.glb": b"glTF saal", "web/karte_0.glb": b"glTF karte"}
    dateien |= {"web/legende_0.png": b"PNG", "web/geheim.h5": b"x", "lautsprecher/0.h5": b"Messung"}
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
    modell = ben.get(f"{pfad}/ansicht/saal_0.glb")
    assert modell.content == b"glTF saal" and modell.headers["content-type"] == "model/gltf-binary"
    assert ben.get(f"{pfad}/ansicht/legende_0.png").headers["content-type"] == "image/png"
    assert ben.get(f"{pfad}/datei").status_code == 403
    assert lade_hoch(ben, p).status_code == 403
    for name in ("geheim.h5", "ansicht.json", "saal_9.glb", "..%2Flautsprecher%2F0.h5", "0.h5"):
        assert ben.get(f"{pfad}/ansicht/{name}").status_code == 404, name
    assert ben.get(f"{p}/fassungen/{ohne['id']}/ansicht").status_code == 404
    assert [r["benutzer"]["name"] for r in ben.get(p).json()["rechte"]] == ["ben"]
    assert ben.delete(f"{p}/rechte/ben").status_code == 204


@pytest.mark.parametrize(
    "inhalt",
    [
        mit_ansicht(saal="../projekt.json"),
        mit_ansicht(saal="saal_7.glb"),  # genannt, aber nicht dabei
        mit_ansicht(version=99),
        mit_ansicht(staende=5),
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
    assert (a["nummer"], b["nummer"], a["programmversion"]) == (1, 2, "0.1.3")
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


def archiv(dateien) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, inhalt in dateien:
            z.writestr(name, inhalt)
    return puffer.getvalue()


def test_kleine_datei_belegt_nicht_viel_speicher(haus):
    c = haus.als("anna")
    p = neues_projekt(c)
    listen = '{"format":"akufora-projekt","a":[' + "[]," * 3_000_000 + "0]}"
    viele = [(f"{i}", "") for i in range(120_000)]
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


def test_stillstand_gibt_das_hochladen_frei(haus, monkeypatch):
    monkeypatch.setattr("akufora_web.app.STILLE_S", 0.2)
    c = haus.als("anna")
    p = neues_projekt(c)
    schluessel = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
    gesendet = []

    async def empfange():
        if not gesendet:
            gesendet.append(1)
            return {"type": "http.request", "body": b"PK", "more_body": True}
        await asyncio.sleep(30)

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
