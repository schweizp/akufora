# SPDX-License-Identifier: GPL-3.0-or-later
"""Anwendung von Qt und die Projektdatei, mit der sie gestartet wurde."""

import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QTimer
from PySide6.QtWidgets import QApplication


class Dateiwunsch:
    """Von aussen gewuenschte Projektdatei; wartet, falls es das Fenster noch nicht gibt."""

    def __init__(self):
        self.fenster = None
        self.pfad = ""

    def oeffne(self):
        if self.fenster is None or not self.pfad:
            return
        pfad, self.pfad = self.pfad, ""
        offen = self.fenster.pfad  # nach einem Absturz womoeglich gerade wiederhergestellt
        if self.fenster.geaendert and offen and offen == Path(pfad).absolute():
            return
        if self.fenster._darf_verwerfen():
            self.fenster.lade(pfad)


class Programm(QApplication):
    """Oeffnet Projektdateien, die macOS bei einem Doppelklick als Ereignis meldet."""

    def __init__(self, argumente: list[str]):
        self.wunsch = Dateiwunsch()
        super().__init__(argumente)
        self.setApplicationName("Akufora")

    def event(self, ereignis: QEvent) -> bool:
        if ereignis.type() != QEvent.Type.FileOpen:
            return super().event(ereignis)
        self.wunsch.pfad = ereignis.file()
        QTimer.singleShot(0, self.wunsch.oeffne)
        return True


def symboldatei() -> Path | None:
    """Das Programmsymbol liegt im fertigen Programm, sonst nur im Repository."""
    if hasattr(sys, "_MEIPASS"):
        datei = Path(sys._MEIPASS, "akufora.ico")
    else:
        datei = Path(__file__).resolve().parents[3] / "installation/akufora.ico"
    return datei if datei.is_file() else None
