# SPDX-License-Identifier: GPL-3.0-or-later
"""Haelt den Rechner wach, solange gerechnet wird. Der Bildschirm darf ausgehen.

Klappt es nicht, wird trotzdem gerechnet; dann gelten die Energieeinstellungen des Systems.
"""

import ctypes
import os
import subprocess
import sys
from contextlib import suppress

_DAUERHAFT, _SYSTEM = 0x80000000, 0x00000001  # ES_CONTINUOUS, ES_SYSTEM_REQUIRED


def befehl(system: str, prozess: int) -> list[str] | None:
    """Programm, das wach haelt und sich mit dem genannten Prozess beendet; None: keins noetig."""
    if system == "darwin":
        return ["caffeinate", "-i", "-w", str(prozess)]
    if system.startswith("linux"):
        wer = ["--who=Akufora", "--why=Berechnung", "--what=idle:sleep"]
        return ["systemd-inhibit", *wer, "tail", f"--pid={prozess}", "-f", "/dev/null"]
    return None


class Wachhalter:
    def __init__(self):
        self._helfer: subprocess.Popen | None = None

    def halte(self, wach: bool):
        """Immer aus demselben Faden aufrufen, Windows merkt es sich je Faden."""
        if sys.platform == "win32":
            zustand = _DAUERHAFT | (_SYSTEM if wach else 0)
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(zustand))
            return
        if self._helfer is not None:
            self._helfer.terminate()
            self._helfer.wait()
            self._helfer = None
        zeile = befehl(sys.platform, os.getpid())
        if wach and zeile:
            # Das Linux-Paket stellt eigene Bibliotheken voran, das Systemprogramm braucht seine
            umgebung = dict(os.environ)
            umgebung.pop("LD_LIBRARY_PATH", None)
            if vorher := umgebung.get("LD_LIBRARY_PATH_ORIG"):
                umgebung["LD_LIBRARY_PATH"] = vorher
            still = subprocess.DEVNULL
            with suppress(OSError):
                self._helfer = subprocess.Popen(
                    zeile, env=umgebung, stdin=still, stdout=still, stderr=still
                )
