# SPDX-License-Identifier: GPL-3.0-or-later
"""Pythons Speicherbereinigung nur im Hauptfaden.

Von selbst laeuft sie in dem Faden, der gerade Speicher anfordert. Findet sie in einem Nebenfaden
(Import, Sicherung, Beugung) ein altes Fenster, loescht sie dessen Qt-Objekte dort. Das duerfen sie
nur im Hauptfaden, sonst stuerzt das Programm irgendwann ab.
"""

import gc

from PySide6.QtCore import QCoreApplication, QTimer

NAME, ABSTAND_MS = "akufora-aufraeumen", 1000


def nur_im_hauptfaden():
    """Schaltet um; aufzurufen im Hauptfaden, mehrfach unschaedlich."""
    gc.disable()
    app = QCoreApplication.instance()
    if app.findChild(QTimer, NAME) is None:
        takt = QTimer(app, objectName=NAME, interval=ABSTAND_MS)
        takt.timeout.connect(raeume_auf)
        takt.start()


def raeume_auf():
    """Bereinigt, was nach Pythons eigenen Schwellen faellig ist."""
    for stufe in (2, 1, 0):
        schwelle = gc.get_threshold()[stufe]
        if schwelle and gc.get_count()[stufe] > schwelle:
            gc.collect(stufe)
            return
