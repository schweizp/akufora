# SPDX-License-Identifier: GPL-3.0-or-later
"""Kenngroessen und Verfahren in einfachen Worten, fuer Leute, die sie nicht taeglich brauchen.

Richtwerte sind Anhaltspunkte und keine Grenzwerte. Quellen: ISO 3382-1 (T, EDT, C80, D50, Ts, G,
LF), IEC 60268-16 (STI), Dietsch und Kraak 1986 (Echo-Kriterium); die Nachhallzeiten je Nutzung sind
uebliche Planungswerte fuer mittelgrosse Saele.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Erklaerung:
    """was: ein bis zwei Saetze; richtwerte: woran man das Ergebnis misst."""

    titel: str
    was: str
    richtwerte: str

    @property
    def text(self) -> str:
        return f"{self.was}\n{self.richtwerte}"


KENNGROESSEN = {
    "pegel": Erklaerung(
        "Pegel",
        "Wie laut es an einem Platz ist.",
        "10 dB mehr klingen etwa doppelt so laut, 3 dB sind gut hörbar. Ziel ist meist, dass alle "
        "Plätze höchstens 3 dB vom Mittel abweichen.",
    ),
    "t30": Erklaerung(
        "Nachhallzeit T30",
        "Wie lange der Raum nachklingt: die Zeit, bis der Schall um 60 dB abgefallen ist, "
        "hochgerechnet aus einem Abfall von 30 dB.",
        "Anhalt bei voll besetztem Saal: Sprache 0,8 bis 1,2 s, verstärkte Musik um 1 s, "
        "klassische Musik 1,6 bis 2,2 s. Große Säle liegen höher als kleine.",
    ),
    "t20": Erklaerung(
        "Nachhallzeit T20",
        "Wie T30, aber aus den ersten 20 dB des Abfalls hochgerechnet.",
        "T20 und T30 sollten ähnlich sein. Weichen sie stark ab, klingt der Raum ungleichmäßig "
        "aus, etwa wegen eines halligen Nebenraums oder Flatterechos.",
    ),
    "edt": Erklaerung(
        "Frühe Abklingzeit EDT",
        "Wie hallig der Raum an diesem Platz wirkt: Nachhallzeit aus den ersten 10 dB des Abfalls.",
        "Richtwerte wie bei T30. Deutlich kürzer als T30 heißt: Der Platz bekommt viel "
        "Direktschall und klingt trockener als der Raum insgesamt.",
    ),
    "c50": Erklaerung(
        "Deutlichkeitsmaß C50",
        "Klarheit von Sprache: Schall der ersten 50 ms, der beim Verstehen hilft, gegenüber dem "
        "späteren, der verwischt.",
        "Über 0 dB gut, über 3 dB sehr gut, unter −3 dB verwaschen. Höher ist für Sprache besser.",
    ),
    "c80": Erklaerung(
        "Klarheitsmaß C80",
        "Durchsichtigkeit von Musik: Schall der ersten 80 ms gegenüber dem späteren.",
        "Klassische Musik etwa −2 bis +4 dB, verstärkte Musik besser über +4 dB. Hohe Werte "
        "klingen klar, niedrige verschmelzen.",
    ),
    "d50": Erklaerung(
        "Deutlichkeit D50",
        "Anteil des Schalls, der in den ersten 50 ms ankommt. Dieselbe Aussage wie C50, nur als "
        "Zahl von 0 bis 1.",
        "Für Sprache über 0,5. Das entspricht C50 über 0 dB.",
    ),
    "ts": Erklaerung(
        "Schwerpunktzeit Ts",
        "Wann der Schall im Mittel ankommt. Kleine Werte heißen klar, große hallig.",
        "Übliche Säle liegen bei 60 bis 260 ms, für Sprache besser am unteren Ende.",
    ),
    "g": Erklaerung(
        "Stärkemaß G",
        "Wie viel lauter der Raum eine Quelle macht, verglichen mit 10 m Abstand im Freien.",
        "Übliche Säle liegen bei −2 bis +10 dB. Vor allem für unverstärkte Musik wichtig.",
    ),
    "lf": Erklaerung(
        "Seitenschallgrad LF",
        "Anteil des frühen Schalls, der von der Seite kommt. Er lässt Musik breit und umhüllend "
        "wirken.",
        "Übliche Säle liegen bei 0,05 bis 0,35. Höher wirkt räumlicher.",
    ),
    "sti": Erklaerung(
        "Sprachübertragungsindex STI",
        "Wie gut man Sprache versteht, von 0 (gar nicht) bis 1 (perfekt).",
        "Unter 0,30 schlecht, bis 0,45 schwach, bis 0,60 ausreichend, bis 0,75 gut, darüber "
        "ausgezeichnet. Aussagekräftig ist er erst mit dem Störgeräusch im Saal.",
    ),
    "sprachpegel": Erklaerung(
        "Sprachpegel",
        "Wie laut die Sprache an einem Platz ankommt.",
        "Er sollte 10 bis 15 dB über dem Störgeräusch liegen, etwa von Lüftung und Publikum.",
    ),
    "echo_sprache": Erklaerung(
        "Echo-Kriterium für Sprache",
        "Ob ein später, kräftiger Rückwurf als eigenes Echo auffällt.",
        "Über 1,0 hören viele Leute ein Echo. Solche Plätze sind schraffiert. Abhilfe: die Fläche, "
        "von der es kommt, dämpfen oder nicht direkt anstrahlen.",
    ),
    "echo_musik": Erklaerung(
        "Echo-Kriterium für Musik",
        "Wie das Echo-Kriterium für Sprache; Musik verdeckt Echos stärker.",
        "Über 1,8 hören viele Leute ein Echo. Solche Plätze sind schraffiert.",
    ),
}  # fmt: skip

WEITERE = {
    "alpha": Erklaerung(
        "Absorptionsgrad α",
        "Wie viel Schall eine Fläche schluckt, von 0 (nichts) bis 1 (alles).",
        "Beton 0,02, Parkett 0,05 bis 0,1, schwerer Vorhang oder besetzte Stühle 0,5 bis 0,9. "
        "Hängt stark von der Frequenz ab.",
    ),
    "streugrad": Erklaerung(
        "Streugrad",
        "Welcher Teil des zurückgeworfenen Schalls in alle Richtungen geht statt wie im Spiegel.",
        "Glatte Wand 0,05, Publikum und stark gegliederte Flächen 0,3 bis 0,7.",
    ),
    "sabine": Erklaerung(
        "Nachhall nach Sabine und Eyring",
        "Schnelle Schätzung aus Raumgröße und Materialien, ganz ohne Rechnung.",
        "Beide setzen voraus, dass die Dämpfung gleichmäßig verteilt ist. Sabine passt bei wenig, "
        "Eyring bei viel Dämpfung. Genauer ist „Nachhall und Kennwerte“.",
    ),
    "abweichung": Erklaerung(
        "Standardabweichung",
        "Wie stark die Plätze untereinander abweichen.",
        "Rund zwei Drittel der Plätze liegen höchstens so weit vom Mittel. Je kleiner, desto "
        "gleichmäßiger ist der Saal versorgt.",
    ),
}  # fmt: skip

#: Verfahren -> was es rechnet, was das Ergebnis aussagt
VERFAHREN = {
    "energie_zeit_kurve": (
        "Verfolgt den Schall mit seinen Reflexionen durch den Saal.",
        "Zeigt, wie hallig der Raum ist und wie gut Sprache und Musik an jedem Platz ankommen: "
        "Pegel, T30, C80, STI und mehr. Für die meisten Fragen die richtige Wahl. Unter 100 bis "
        "200 Hz ungenau, dafür gibt es „Bassbereich“.",
    ),
    "direktschall": (
        "Nur der Schall, der direkt vom Lautsprecher kommt, ohne Raum und Verdeckung.",
        "Zeigt, ob die Lautsprecher alle Plätze gleichmäßig abdecken und wie sie sich überlagern. "
        "Dauert Sekunden, gut zum Ausrichten. Sagt nichts über Hall und Verständlichkeit.",
    ),
    "reflexionen": (
        "Direkter Schall und bis zu zwei Reflexionen, mit Verdeckung und Beugung.",
        "Zeigt, was die ersten Rückwürfe am Pegel ändern und welche Plätze hinter Säulen oder "
        "Kanten liegen. Ohne Nachhall.",
    ),
    "wellen": (
        "Rechnet tiefe Töne als Wellen. Kann Minuten dauern.",
        "Zeigt, wo es im Saal dröhnt und wo Bass fehlt, und wie Subwoofer zusammenwirken. Nur "
        "Pegel bis 250 Hz, keine Aussage zur Sprache.",
    ),
    "impulsantwort": (
        "Alle Verfahren zusammen, vom Bass bis zu den Höhen. Dauert am längsten.",
        "Dieselben Kenngrößen wie „Nachhall und Kennwerte“, aber mit genauerem Bass. Für das "
        "Endergebnis und zum Export als WAV.",
    ),
}  # fmt: skip
ALLE_VERFAHREN = (
    "Rechnet alle Verfahren nacheinander, die schnellen zuerst.\n"
    "Gut für die Pause oder über Nacht. Was schon gerechnet und aktuell ist, bleibt. Scheitert "
    "eine Rechnung, geht es mit der nächsten weiter."
)


def zur_verfahrenswahl(verfahren: str) -> str:
    """verfahren: Schluessel aus VERFAHREN oder "alle"."""
    return ALLE_VERFAHREN if verfahren == "alle" else "\n".join(VERFAHREN[verfahren])


def hinweis(name: str) -> str:
    """Text fuer die Maus; name: Schluessel oder Kurzname wie "T30". Leer, wenn unbekannt."""
    e = {**KENNGROESSEN, **WEITERE}.get(name.casefold())
    return "" if e is None else f"{e.titel}\n\n{e.was}\n\n{e.richtwerte}"


def als_html(namen: dict[str, str]) -> str:
    """Alles zum Nachschlagen. namen: Verfahren -> Name in der Auswahl."""

    def absatz(e: Erklaerung, marke: str) -> str:
        return f'<h3><a name="{marke}"></a>{e.titel}</h3><p>{e.was}</p><p>{e.richtwerte}</p>'

    teile = ["<h2>Kenngrößen</h2><p>Richtwerte sind Anhaltspunkte, keine Grenzwerte.</p>"]
    teile += [absatz(e, marke) for marke, e in {**KENNGROESSEN, **WEITERE}.items()]
    teile.append("<h2>Verfahren</h2>")
    for name, (was, aussage) in VERFAHREN.items():
        teile.append(f"<h3>{namen[name]}</h3><p>{was}</p><p>{aussage}</p>")
    return "".join(teile)
