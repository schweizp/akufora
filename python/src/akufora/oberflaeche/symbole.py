# SPDX-License-Identifier: GPL-3.0-or-later
"""Symbole fuer Werkzeugleiste, Menues und Projektbaum, in der Schriftfarbe des Farbschemas.

Die Zeichnungen liegen als SVG in `daten/symbole`: 24er Raster, Linien 1,5 breit und so gelegt, dass
sie bei 16 und 32 Pixeln genau auf Pixel fallen. Statt einer Farbe steht dort `currentColor`.
"""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from akufora.oberflaeche.englisch import ENGLISCH
from akufora.oberflaeche.sprache import uebersetze as _t

ORDNER = Path(__file__).parents[1] / "daten" / "symbole"
#: Uebliche Groessen bei Skalierung 100 bis 300 %; dazwischen verkleinert Qt die naechste
GROESSEN_PX = (16, 20, 24, 28, 32, 40, 48, 64)


#: Befehle des Fensters nach ihrer Beschriftung, ohne "&" und "…"
BEFEHLE = {
    "Neu": "neu", "Öffnen": "oeffnen", "Speichern": "speichern",
    "Raummodell importieren": "importieren",
    "Grundriss aus DXF-Plan": "importieren",
    "Anlage aus EASE Focus importieren (XLD)": "importieren",
    "Rückgängig": "rueckgaengig", "Wiederholen": "wiederholen", "Ausschneiden": "ausschneiden",
    "Kopieren": "kopieren", "Einfügen": "einfuegen", "Verdoppeln": "verdoppeln",
    "Umbenennen": "umbenennen", "Löschen": "loeschen",
    "Delays vorschlagen": "delays", "Ausrichtung vorschlagen": "ausrichten",
    "Temperatur und Feuchte": "luft", "Gezeigtes Ergebnis neu berechnen": "neu-berechnen",
    "Veraltete Ergebnisse neu berechnen": "neu-berechnen",
    "Alle Ergebnisse neu berechnen": "neu-berechnen",
    "Offene Rechnungen starten": "rechnen",
    "Lautsprecher": "lautsprecher", "Line-Array": "line-array", "Sub-Array": "sub-array",
    "Hörplatz": "hoerplatz", "Publikumsfläche als Rechteck": "publikumsflaeche",
    "Publikumsfläche auf ganzem Boden": "publikumsflaeche",
    "Schnittebene, waagrecht": "schnitt-waagrecht", "Schnittebene, senkrecht": "schnitt-senkrecht",
    "Material zuweisen": "material", "Im Bild ausblenden": "ausblenden", "Blick von hier": "blick",
    "Hier anhören": "anhoeren", "Karten nebeneinander": "vergleich",
    "Neue Variante": "varianten", "Mit Ergebnissen kopieren": "kopieren",
    "Neuer Ordner für Lautsprecher": "oeffnen", "Ordner bearbeiten": "umbenennen",
    "An gemessene Nachhallzeit anpassen": "material",
    "Kennwerte als Tabelle (CSV)": "tabelle", "Lautsprecher verwalten": "datenbank",
    "Materialien verwalten": "datenbank", "Am Hörplatz anhören": "anhoeren",
    "Diagramme und Bilder": "diagramme", "Report erstellen (PDF)": "report",
    "Tabelle (CSV)": "tabelle", "Impulsantworten als WAV": "exportieren",
    "Impulsantworten als SOFA": "exportieren", "3D-Modell (glTF)": "exportieren",
    "Saal bauen": "baumodus", "Akustik rechnen": "akustikmodus", "Raster": "raster",
    "Nullpunkt auf die Mittellinie": "nullpunkt", "Abstand messen": "messen",
    "Publikumsflächen in Ohrhöhe": "ohrhoehe", "Dach durchsichtig": "dach",
    "Anleitung (im Browser)": "hilfe", "Einstellungen": "einstellungen",
}  # fmt: skip


def befehlssymbol(text: str) -> str | None:
    """Symbol zu einer Beschriftung in der Sprache der Oberflaeche."""
    return _befehle().get(_schlicht(text))


def _schlicht(text: str) -> str:
    return text.replace("&", "").removesuffix(" …")


@lru_cache
def _befehle() -> dict[str, str]:
    paare = ((_schlicht(deutsch), deutsch) for deutsch in (*BEFEHLE, *ENGLISCH))
    return {_schlicht(_t(text)): BEFEHLE[name] for name, text in paare if name in BEFEHLE}


#: Arten der Teile des Saals (`bauen.ARTEN`) heissen wie ihre Symbole
ZWEIGE = {
    _t("Raum"): "saal", _t("Materialien"): "material", _t("Lautsprecher"): "lautsprecher",
    _t("Hörplätze"): "hoerplatz", _t("Publikumsflächen"): "publikumsflaeche",
    _t("Schnittebenen"): "schnitt-waagrecht", _t("Ergebnisse"): "karte",
}  # fmt: skip


def symbol(name: str, schalter: bool = False) -> QIcon:
    """Symbol in den Farben des jetzigen Farbschemas; wechselt es, neu holen.

    schalter: fuer Knoepfe zum Ein- und Ausschalten, eingeschaltet in deren Schriftfarbe. Nur dort:
        Als eingeschaltet zeichnet Qt auch aufgeklappte Zweige und angehakte Menueeintraege.
    """
    palette, gruppe = QGuiApplication.palette(), QPalette.ColorGroup
    rolle = QPalette.ColorRole
    schrift = palette.color(gruppe.Active, rolle.WindowText)
    gewaehlt, an = palette.color(gruppe.Active, rolle.HighlightedText), schrift
    if _stil() == "windows11":
        # Gewaehltes hinterlegt dieser Stil nur grau, Eingeschaltetes mit der Akzentfarbe. Darauf
        # schreibt er im hellen Schema weiss, im dunklen schwarz
        dunkel = schrift.lightnessF() > 0.5
        gewaehlt, an = schrift, QColor("black" if dunkel else "white")
    gesperrt = palette.color(gruppe.Disabled, rolle.WindowText)
    farben = [f.name() for f in (schrift, gesperrt, gewaehlt)]
    return _symbol(name, *farben, an.name() if schalter else "")


@lru_cache(maxsize=512)
def _symbol(name: str, normal: str, gesperrt: str, gewaehlt: str, an: str = "") -> QIcon:
    svg = (ORDNER / f"{name}.svg").read_text(encoding="utf-8")
    bild, modus, stand = QIcon(), QIcon.Mode, QIcon.State
    farben = [
        (modus.Normal, stand.Off, normal),
        (modus.Disabled, stand.Off, gesperrt),
        (modus.Selected, stand.Off, gewaehlt),
    ]
    if an:
        farben += [(modus.Normal, stand.On, an), (modus.Active, stand.On, an)]
        farben += [(modus.Disabled, stand.On, gesperrt)]
    for m, s, farbe in farben:
        for groesse in GROESSEN_PX:
            bild.addPixmap(_zeichne(svg, farbe, groesse), m, s)
    bild.setIsMask(True)  # macOS faerbt es in seinen Menues selbst
    return bild


def _stil() -> str:
    return QApplication.style().objectName().lower()


def _zeichne(svg: str, farbe: str, groesse_px: int) -> QPixmap:
    bild = QPixmap(groesse_px, groesse_px)
    bild.fill(QColor(Qt.GlobalColor.transparent))
    stift = QPainter(bild)
    QSvgRenderer(QByteArray(svg.replace("currentColor", farbe).encode())).render(stift)
    stift.end()
    return bild
