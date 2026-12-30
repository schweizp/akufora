# SPDX-License-Identifier: GPL-3.0-or-later
"""Das Aenderungsprotokoll nennt die aktuelle Version zuerst; es liegt den Paketen bei."""

import re
from pathlib import Path

import akufora


def test_aktuelle_version_steht_oben():
    text = (Path(__file__).parents[2] / "CHANGELOG.md").read_text(encoding="utf-8")
    versionen = re.findall(r"^## ([\d.]*\d)", text, re.MULTILINE)
    assert versionen[0] == akufora.__version__ and len(set(versionen)) == len(versionen)
