# SPDX-License-Identifier: GPL-3.0-or-later
"""Oberflaeche auf Englisch: Woerterbuecher vollstaendig, Fenster ohne deutsche Reste."""

import ast
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from string import Formatter

import pytest

pytest.importorskip("PySide6")

import akufora  # noqa: E402
from akufora import saalplan, texte  # noqa: E402
from akufora.materialien import lade_materialien  # noqa: E402
from akufora.oberflaeche import merkliste, sprache  # noqa: E402
from akufora.oberflaeche.englisch import ENGLISCH  # noqa: E402
from akufora.oberflaeche.englisch_kern import MELDUNGEN  # noqa: E402
from akufora_start import systemsprache  # noqa: E402

PAKET = Path(akufora.__file__).parent
OHNE = {"selbsttest.py", "englisch.py", "englisch_kern.py", "__init__.py", "symbole.py"}
DEUTSCH = re.compile(
    r"[äöüÄÖÜß„]|\b(der|die|das|und|oder|nicht|kein|keine|mit|von|bis|ist|sind|wird|Platz|Ort|Saal|"
    r"Raum|Decke|Boden|Wand|Lautsprecher|Datei|Ergebnis|Terz|Schnitt|Publikum|Pegel|Karte|Werte)\b"
)


def worte(text):
    return set(re.findall(r"[^\W\d_]{4,}", text))


NUR_DEUTSCH = set().union(*map(worte, [*ENGLISCH, *texte.ENGLISCH]))
NUR_DEUTSCH -= set().union(*map(worte, [*ENGLISCH.values(), *texte.ENGLISCH.values()]))


def baum(datei):
    """Syntaxbaum mit einem Verweis auf den Elternknoten in `eltern`."""
    wurzel = ast.parse(datei.read_text(encoding="utf-8"))
    for knoten in ast.walk(wurzel):
        for kind in ast.iter_child_nodes(knoten):
            kind.eltern = knoten
    return wurzel


def aufrufe():
    for datei in sorted((PAKET / "oberflaeche").glob("*.py")):
        for k in ast.walk(baum(datei)):
            if isinstance(k, ast.Call) and getattr(k.func, "id", "") == "_t":
                yield datei.name, k


def felder(text):
    return sorted({name for _, name, _, _ in Formatter().parse(text) if name is not None})


def test_woerterbuch_passt_zum_programm():
    im_code = set()
    for datei, k in aufrufe():
        if not isinstance(k.args[0], ast.Constant):
            assert datei == "symbole.py", ast.unparse(k)
            continue
        text = k.args[0].value
        im_code.add(text)
        if k.keywords:
            assert felder(text) == sorted(w.arg for w in k.keywords), text
    assert im_code - {t for t in im_code if t not in ENGLISCH} == set(ENGLISCH)
    assert not im_code - set(ENGLISCH)
    for deutsch, englisch in ENGLISCH.items():
        assert felder(deutsch) == felder(englisch), deutsch
        assert not DEUTSCH.search(re.sub(r"\{.*?\}", "", englisch)), englisch
        rand = [re.sub(r"\S(.*\S)?", "x", t, flags=re.DOTALL) for t in (deutsch, englisch)]
        assert rand[0] == rand[1], deutsch  # Leerzeichen und Umbrueche am Rand


def test_kein_deutscher_text_ohne_uebersetzung():
    """Texte mit Umlauten stehen in `_t`, ausser wo sie nur Schluessel sind."""
    reste = []
    for datei in sorted((PAKET / "oberflaeche").glob("*.py")):
        if datei.name in OHNE:
            continue
        for k in ast.walk(baum(datei)):
            if not isinstance(k, ast.Constant) or not isinstance(k.value, str):
                continue
            if not re.search("[äöüÄÖÜß„]", k.value):
                continue
            oben, eltern = k, []
            while oben := getattr(oben, "eltern", None):
                eltern.append(oben)
            if isinstance(eltern[0], ast.Expr):  # Docstring
                continue
            namen = {getattr(e.func, "id", getattr(e.func, "attr", "")) for e in eltern
                     if isinstance(e, ast.Call)}  # fmt: skip
            ziele = {getattr(e.targets[0], "id", "") for e in eltern if isinstance(e, ast.Assign)}
            in_klammern = getattr(getattr(eltern[0], "value", None), "id", "")
            if not (namen & {"_t", "_dock"} or "BEREICHE" in ziele or in_klammern == "docks"):
                reste.append((datei.name, k.lineno, k.value))
    assert not reste


def test_meldungen_des_kerns_gibt_es():
    im_kern = set()
    for datei in PAKET.glob("*.py"):
        for k in ast.walk(baum(datei)):
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                im_kern.add(k.value)
            elif isinstance(k, ast.JoinedStr):
                teile = (v.value if isinstance(v, ast.Constant) else "{}" for v in k.values)
                im_kern.add("".join(teile))
    assert not set(MELDUNGEN) - im_kern
    for deutsch, englisch in MELDUNGEN.items():
        anzahl = deutsch.count("{}")
        assert set(felder(englisch)) <= {str(i) for i in range(anzahl)}, deutsch
        assert not DEUTSCH.search(re.sub(r"\S*[_\[.]\S+", "", englisch)), englisch


def test_kerntext(monkeypatch):
    offen = (
        "FDTD braucht eine geschlossene Hülle: 3 Kanten ohne passende Nachbarfläche (Lücke oder "
    )
    offen += "Normale); Normalen zeigen nach außen"
    assert sprache.kerntext(offen) == offen
    monkeypatch.setenv(texte.UMGEBUNG, "en")
    assert sprache.kerntext(offen) == (
        "FDTD needs a closed hull: 3 edges without a matching neighbour (gap or normal); "
        "Normals point outwards"
    )
    assert sprache.kerntext("Den Namen 'Rang' gibt es schon") == "The name 'Rang' already exists"
    assert sprache.kerntext("Ganz unbekannt") == "Ganz unbekannt"
    assert texte.uebersetze("Karten") == "Maps" and texte.zahlentext("1.5") == "1.5"
    with texte.textsprache("de"):  # ausdruecklich gewaehlt, etwa im Report
        assert texte.zahlentext("1.5") == "1,5"


@pytest.mark.parametrize(
    "wahl, system, erwartet",
    [
        (None, "de-AT", "de"), (None, "en-US", "en"), (None, "fr-FR", "en"),
        ("de", "en-US", "de"), ("en", "de-AT", "en"), ("system", "de-CH", "de"),
        ("xx", "en-US", "en"),
    ],
)  # fmt: skip
def test_sprache_beim_start(monkeypatch, wahl, system, erwartet):
    class System:
        def uiLanguages(self):
            return [system]

    monkeypatch.setattr(systemsprache.sys, "platform", "linux")
    monkeypatch.setattr(systemsprache.QLocale, "system", lambda: System())
    if wahl:
        merkliste.merke_einstellungen({"sprache": wahl})
    monkeypatch.setenv(texte.UMGEBUNG, "")
    sprache.stelle_ein()
    assert texte.grundsprache() == erwartet
    monkeypatch.setenv(texte.UMGEBUNG, "de")  # von aussen gesetzt
    sprache.stelle_ein()
    assert texte.grundsprache() == "de"


def test_sprache_unter_macos(monkeypatch, tmp_path):
    """Dort zaehlt, was in den Systemeinstellungen steht, auch wenn Qt etwas anderes meldet."""

    class System:
        def uiLanguages(self):
            return ["en-US"]

    monkeypatch.setattr(systemsprache.sys, "platform", "darwin")
    monkeypatch.setattr(systemsprache.QLocale, "system", lambda: System())
    monkeypatch.setattr(systemsprache.Path, "home", lambda: tmp_path)
    ordner = tmp_path / "Library/Preferences"
    ordner.mkdir(parents=True)

    def schreibe(name, sprachen):
        (ordner / f"{name}.plist").write_bytes(
            plistlib.dumps({"AppleLanguages": sprachen}, fmt=plistlib.FMT_BINARY)
        )

    assert systemsprache.systemsprache() == "en"  # ohne Einstellungen wie Qt
    schreibe(".GlobalPreferences", ["de-DE", "en-DE"])
    assert systemsprache.systemsprache() == "de"
    schreibe(systemsprache.KENNUNG, ["en"])  # eigene Wahl fuer Akufora
    assert systemsprache.systemsprache() == "en"
    (ordner / f"{systemsprache.KENNUNG}.plist").write_bytes(b"kaputt")
    assert systemsprache.systemsprache() == "de"


def test_flaechennamen(monkeypatch):
    assert sprache.flaechenname("Saal Wand 1") == "Saal Wand 1"
    monkeypatch.setenv(texte.UMGEBUNG, "en")
    namen = {"Saal Wand 1": "Hall wall 1", "Balcony Oberseite": "Balcony top", "Boden": "Floor"}
    assert {n: sprache.flaechenname(n) for n in (*namen, "Tuer 3")} == {**namen, "Tuer 3": "Tuer 3"}


def test_schichtnamen_bleiben_im_plan():
    plan = saalplan.Saalplan()
    assert "schichten" not in plan.als_json()
    englisch = saalplan.Saalplan(schichten=("Floor", "Walls", "Ceiling", " top"))
    gelesen = saalplan.saalplan_aus_json(json.loads(json.dumps(englisch.als_json())))
    assert gelesen == englisch


_FENSTER = Path(__file__).with_name("englisches_fenster.py")


def test_fenster_auf_englisch(tmp_path):
    """Im eigenen Prozess: Viele Texte entstehen beim Laden der Module."""
    umgebung = os.environ | {texte.UMGEBUNG: "en", "QT_QPA_PLATFORM": "offscreen"}
    lauf = subprocess.run(
        [sys.executable, str(_FENSTER), str(tmp_path)],
        env=umgebung, capture_output=True, text=True, encoding="utf-8", timeout=100,
    )  # fmt: skip
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    gefunden = json.loads((tmp_path / "texte.json").read_text(encoding="utf-8"))
    assert len(gefunden) > 500
    assert {"Calculate", "Loudspeakers", "Listening positions"} <= set(gefunden)
    aus_der_datenbank = set()  # dort bleiben die Namen der Quelle
    for e in lade_materialien().values():
        aus_der_datenbank |= {e.name, e.kategorie, e.hersteller, e.bemerkung}
    lang = tuple(t for t in aus_der_datenbank if len(t) > 12)
    reste = []
    for text in set(gefunden) - aus_der_datenbank - {"Sprache / Language", "Deutsch"}:
        if not any(t in text for t in lang) and (DEUTSCH.search(text) or worte(text) & NUR_DEUTSCH):
            reste.append(text)
    assert not reste
