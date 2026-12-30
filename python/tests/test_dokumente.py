# SPDX-License-Identifier: GPL-3.0-or-later
"""Deutsche und englische Fassung der Dokumente gehoeren zusammen; Deutsch ist der Master."""

import re
from pathlib import Path

import pytest

WURZEL = Path(__file__).parents[2]
NUR_DEUTSCH = {"pflichtenheft.md", "validierung.md", "rechenkern.md", "used_skills.md"}
PAARE = {
    WURZEL / f"{name}.md": WURZEL / f"{name}.en.md"
    for name in ("README", "CHANGELOG", "CONTRIBUTING")
} | {
    datei: WURZEL / "docs" / "en" / datei.name
    for datei in sorted((WURZEL / "docs").glob("*.md"))
    if datei.name not in NUR_DEUTSCH
}
BLOCK = re.compile(r"^ *```.*?^ *```$", re.MULTILINE | re.DOTALL)
paare = pytest.mark.parametrize("deutsch", PAARE, ids=lambda datei: datei.stem)


def _lies(datei: Path) -> str:
    return datei.read_text(encoding="utf-8")


def _aufbau(text: str) -> list[str]:
    """Ueberschriften, Listenpunkte und Tabellenzeilen in ihrer Reihenfolge, ohne den Wortlaut."""
    zeilen = BLOCK.sub("", text).split("\n")
    funde = (re.match(r"(#+ |\s*- |\s*\d+\. |\|)", zeile) for zeile in zeilen)
    zahl = [zeile.count("|") if zeile.startswith("|") else "" for zeile in zeilen]
    return [f"{fund[0]}{n}" for fund, n in zip(funde, zahl, strict=True) if fund]


def _code(text: str) -> list[str]:
    """Python-Beispiele ohne Kommentare und Leerraum am Ende."""
    bloecke = [b for b in BLOCK.findall(text) if b.lstrip().startswith("```python")]
    return [re.sub(r"\s*(^|\s)# .*$", "", b, flags=re.MULTILINE) for b in bloecke]


def _anker(text: str) -> set[str]:
    titel = re.findall(r"^#+ (.+)$", BLOCK.sub("", text), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in titel}


@paare
def test_fassungen_verweisen_aufeinander(deutsch):
    englisch = PAARE[deutsch]
    assert englisch.is_file(), f"Englische Fassung fehlt: {englisch.name}"
    for quelle, ziel in ((deutsch, englisch), (englisch, deutsch)):
        verweis = re.search(r"\]\(([^)]+)\)", _lies(quelle).split("\n")[2])[1]
        if verweis.startswith("https:"):  # liegt den Paketen bei, dort gibt es keine Nachbardatei
            assert verweis.endswith(f"/blob/main/{ziel.name}")
        else:
            assert (quelle.parent / verweis).resolve() == ziel.resolve()


@paare
def test_fassungen_haben_denselben_aufbau(deutsch):
    assert _aufbau(_lies(PAARE[deutsch])) == _aufbau(_lies(deutsch))
    assert _code(_lies(PAARE[deutsch])) == _code(_lies(deutsch))


@pytest.mark.parametrize(
    "datei", [*PAARE, *PAARE.values()], ids=lambda d: f"{d.parent.name}-{d.name}"
)
def test_verweise_fuehren_ans_ziel(datei):
    for verweis in re.findall(r"\]\(([^)\s]+)\)", BLOCK.sub("", _lies(datei))):
        if verweis.startswith("http"):
            continue
        pfad, _, anker = verweis.partition("#")
        ziel = datei.parent / pfad if pfad else datei
        assert ziel.exists(), verweis
        if anker:
            assert anker in _anker(_lies(ziel)), verweis
