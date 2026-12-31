# SPDX-License-Identifier: GPL-3.0-or-later
"""Automatische Sicherung: uebersteht einen Absturz und verschwindet nach dem Speichern."""

import os
import subprocess
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from akufora import lade_projekt  # noqa: E402
from akufora.oberflaeche import sicherung  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora_start.programm import Dateiwunsch  # noqa: E402

ABSTURZ = """
import os, sys
from PySide6.QtWidgets import QApplication
from akufora.oberflaeche.beispiel import beispielprojekt
from akufora.oberflaeche.fenster import Fenster
app = QApplication([])
f = Fenster(beispielprojekt())
if len(sys.argv) > 1:
    assert f.speichere(sys.argv[1])
f._neuer_platz()
f.lege_variante_an("Mit Vorhang")
f.sichere()
f.sicherung.warte()
os._exit(3)
"""


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def f(app):
    f = Fenster()
    yield f
    f.geaendert = False
    f.close()


def stuerze_ab(*argumente):
    lauf = subprocess.run([sys.executable, "-c", ABSTURZ, *map(str, argumente)], timeout=120)
    assert lauf.returncode == 3


def druecke(monkeypatch, text):
    """Ersetzt den Dialog: drueckt den Knopf mit diesem Text; Rueckgabe: Liste der Fragen."""
    fragen = []

    def exec_(frage):
        fragen.append(frage.text())
        next(k for k in frage.buttons() if k.text() == text).click()

    monkeypatch.setattr(QMessageBox, "exec", exec_)
    return fragen


def dateien():
    ordner = sicherung.sicherungsordner()
    return sorted(d.suffix for d in ordner.iterdir()) if ordner.is_dir() else []


def test_nach_einem_absturz_wiederherstellen(f, monkeypatch, tmp_path):
    original = tmp_path / "saal.akufora"
    stuerze_ab(original)
    assert len(lade_projekt(original).varianten) == 0
    fragen = druecke(monkeypatch, "Wiederherstellen")
    f.biete_sicherungen_an()
    assert len(fragen) == 1 and "Beispielsaal" in fragen[0] and str(original) in fragen[0]
    vorher = beispielprojekt()
    assert len(f.grund.punkte_m) == len(vorher.punkte_m) + 1
    assert [v.name for v in f.grund.varianten] == ["Mit Vorhang"]
    assert f.geaendert and "*" in f.windowTitle() and f.pfad == original
    # Bis zum Speichern bleibt die Sicherung liegen, ein zweites Programm sieht sie aber nicht
    assert ".akufora" in dateien() and sicherung.finde() == []
    assert f._speichere() and dateien() == []
    assert len(lade_projekt(original).varianten) == 1


def test_sicherung_spaeter_oder_loeschen(f, monkeypatch):
    stuerze_ab()
    druecke(monkeypatch, "Später")
    f.biete_sicherungen_an()
    assert not f.geaendert and ".akufora" in dateien()
    fragen = druecke(monkeypatch, "Sicherung löschen")
    f.biete_sicherungen_an()
    assert len(fragen) == 1 and "Projektdatei" not in fragen[0]
    assert dateien() == [] and f._ist_leer()


def test_geaendertes_original_wird_nicht_ueberschrieben(f, monkeypatch, tmp_path):
    original = tmp_path / "saal.akufora"
    stuerze_ab(original)
    os.utime(original, (1e9, 1e9))
    fragen = druecke(monkeypatch, "Wiederherstellen")
    f.biete_sicherungen_an()
    assert "seither geändert" in fragen[0] and f.pfad is None and f.geaendert


def test_unlesbare_sicherung_stoert_den_start_nicht(f, monkeypatch):
    ordner = sicherung.sicherungsordner()
    ordner.mkdir(parents=True)
    (ordner / "kaputt.akufora").write_text("nichts", encoding="utf-8")
    (ordner / "halb.neu").write_text("nichts", encoding="utf-8")
    meldungen = []
    monkeypatch.setattr(f, "_melde", meldungen.append)
    druecke(monkeypatch, "Wiederherstellen")
    f.biete_sicherungen_an()
    assert len(meldungen) == 1 and "nicht lesen" in meldungen[0]
    assert dateien() == [".akufora"] and f._ist_leer()


def test_sichert_nur_neue_aenderungen(f):
    f.sichere()
    assert dateien() == []
    f._neuer_platz()
    f.sichere()
    f.sicherung.warte()
    assert ".akufora" in dateien() and ".neu" not in dateien()
    stand = f.sicherung.datei.stat().st_mtime_ns
    f.sichere()
    f.sicherung.warte()
    assert f.sicherung.datei.stat().st_mtime_ns == stand
    f._neuer_platz()
    f.sichere()
    f.sicherung.warte()
    assert len(lade_projekt(f.sicherung.datei).punkte_m) == 2
    f.geaendert = False
    assert dateien() == []


def test_speichern_waehrend_der_sicherung(f, monkeypatch):
    """Was beim Speichern noch geschrieben wird, darf danach nicht liegen bleiben."""
    f._neuer_platz()
    schreibe = type(f.projekt)._schreibe

    def erst_verworfen(projekt, ziel):
        schreibe(projekt, ziel)
        f.geaendert = False

    monkeypatch.setattr(type(f.projekt), "_schreibe", erst_verworfen)
    f.sichere()
    f.sicherung.warte()
    assert dateien() == []


def test_kopie_folgt_dem_projekt_nicht():
    p = beispielprojekt()
    p.varianten.append(p.variante("Zweite"))
    k = sicherung.kopie(p)
    plaetze = len(p.punkte_m)
    p.punkte_m["neu"] = p.varianten[0].punkte_m["neu"] = (1, 1, 1)
    assert len(k.punkte_m) == plaetze and "neu" not in k.varianten[0].punkte_m


def test_fehler_beim_sichern_steht_in_der_statuszeile(app, f):
    f._neuer_platz()
    ordner = sicherung.sicherungsordner()
    ordner.parent.mkdir(parents=True, exist_ok=True)
    ordner.write_text("im Weg", encoding="utf-8")
    f.sichere()
    assert "Sicherung nicht möglich" in f.statusBar().currentMessage()
    assert not f._sicherungswarnung.isHidden()
    ordner.unlink()
    f.sichere()  # versucht es wieder
    f.sicherung.warte()
    assert ".akufora" in dateien()


def test_doppelklick_auf_das_wiederhergestellte_projekt(f, monkeypatch, tmp_path):
    original = tmp_path / "saal.akufora"
    stuerze_ab(original)
    druecke(monkeypatch, "Wiederherstellen")
    f.biete_sicherungen_an()
    wunsch = Dateiwunsch()
    wunsch.fenster, wunsch.pfad = f, str(original)
    monkeypatch.setattr(QMessageBox, "question", lambda *_: pytest.fail("fragt"))
    wunsch.oeffne()
    assert f.geaendert and len(f.grund.varianten) == 1


def test_speichern_zeigt_dass_es_laeuft(f, tmp_path, monkeypatch):
    """Ein Wartefenster; was inzwischen dazukommt, gilt danach noch als ungespeichert."""
    from akufora import Projekt
    from akufora.oberflaeche import fenster, warten

    f.setze_projekt(beispielprojekt())
    texte, echt = [], Projekt.speichere

    def langsam(projekt, pfad, **angaben):
        time.sleep(warten.SOFORT_S + 0.4)
        echt(projekt, pfad, **angaben)

    zeige = warten.Wartefenster.show
    monkeypatch.setattr(Projekt, "speichere", langsam)
    monkeypatch.setattr(
        warten.Wartefenster, "show", lambda w: (texte.append(w.text.text()), zeige(w))
    )
    f._neuer_platz()
    assert f.speichere(tmp_path / "Saal.akufora") and not f.geaendert
    assert texte[0].startswith("Projekt wird gespeichert: Saal.akufora")

    def nebenher(*werte, **angaben):
        f._neuer_platz()  # wie eine Rechnung, die gerade fertig wird
        f.sichere()
        assert f.sicherung._arbeit is None or not f.sicherung._arbeit.is_alive()
        return warten.warte_mit_verlauf(*werte, **angaben)

    monkeypatch.setattr(fenster, "warte_mit_verlauf", nebenher)
    assert f.speichere(tmp_path / "Saal.akufora") and f.geaendert
