# SPDX-License-Identifier: GPL-3.0-or-later
"""Kenngroessen und Verfahren in einfachen Worten, fuer Leute, die sie nicht taeglich brauchen.

Richtwerte sind Anhaltspunkte und keine Grenzwerte. Quellen: ISO 3382-1 (T, EDT, C80, D50, Ts, G,
LF), IEC 60268-16 (STI), Dietsch und Kraak 1986 (Echo-Kriterium); die Nachhallzeiten je Nutzung sind
uebliche Planungswerte fuer mittelgrosse Saele.
"""

from dataclasses import dataclass

from akufora import kern
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.texte import zahlentext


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
        _t("Pegel"),
        _t("Wie laut es an einem Platz ist."),
        _t("10 dB mehr klingen etwa doppelt so laut, 3 dB sind gut hörbar. Ziel ist meist, dass "
        "alle Plätze höchstens 3 dB vom Mittel "
        "abweichen."),
    ),
    "t30": Erklaerung(
        _t("Nachhallzeit T30"),
        _t("Wie lange der Raum nachklingt: die Zeit, bis der Schall um 60 dB abgefallen ist, "
        "hochgerechnet aus einem Abfall von 30 dB."),
        _t("Anhalt bei voll besetztem Saal: Sprache 0,8 bis 1,2 s, verstärkte Musik um 1 s, "
        "klassische Musik 1,6 bis 2,2 s. Große Säle liegen höher als kleine."),
    ),
    "t20": Erklaerung(
        _t("Nachhallzeit T20"),
        _t("Wie T30, aber aus den ersten 20 dB des Abfalls hochgerechnet."),
        _t("T20 und T30 sollten ähnlich sein. Weichen sie stark ab, klingt der Raum ungleichmäßig "
        "aus, etwa wegen eines halligen Nebenraums oder Flatterechos."),
    ),
    "edt": Erklaerung(
        _t("Frühe Abklingzeit EDT"),
        _t("Wie hallig der Raum an diesem Platz wirkt: Nachhallzeit aus den ersten 10 dB des "
        "Abfalls."),
        _t("Richtwerte wie bei T30. Deutlich kürzer als T30 heißt: Der Platz bekommt viel "
        "Direktschall und klingt trockener als der Raum insgesamt."),
    ),
    "c50": Erklaerung(
        _t("Deutlichkeitsmaß C50"),
        _t("Klarheit von Sprache: Schall der ersten 50 ms, der beim Verstehen hilft, gegenüber dem "
        "späteren, der verwischt."),
        _t("Über 0 dB gut, über 3 dB sehr gut, unter −3 dB verwaschen. Höher ist für Sprache "
        "besser."),
    ),
    "c80": Erklaerung(
        _t("Klarheitsmaß C80"),
        _t("Durchsichtigkeit von Musik: Schall der ersten 80 ms gegenüber dem späteren."),
        _t("Klassische Musik etwa −2 bis +4 dB, verstärkte Musik besser über +4 dB. Hohe Werte "
        "klingen klar, niedrige verschmelzen."),
    ),
    "d50": Erklaerung(
        _t("Deutlichkeit D50"),
        _t("Anteil des Schalls, der in den ersten 50 ms ankommt. Dieselbe Aussage wie C50, nur als "
        "Zahl von 0 bis 1."),
        _t("Für Sprache über 0,5. Das entspricht C50 über 0 dB."),
    ),
    "ts": Erklaerung(
        _t("Schwerpunktzeit Ts"),
        _t("Wann der Schall im Mittel ankommt. Kleine Werte heißen klar, große hallig."),
        _t("Übliche Säle liegen bei 60 bis 260 ms, für Sprache besser am unteren Ende."),
    ),
    "g": Erklaerung(
        _t("Stärkemaß G"),
        _t("Wie viel lauter der Raum eine Quelle macht, verglichen mit 10 m Abstand im Freien."),
        _t("Übliche Säle liegen bei −2 bis +10 dB. Vor allem für unverstärkte Musik wichtig."),
    ),
    "lf": Erklaerung(
        _t("Seitenschallgrad LF"),
        _t("Anteil des frühen Schalls, der von der Seite kommt. Er lässt Musik breit und umhüllend "
        "wirken."),
        _t("Übliche Säle liegen bei 0,05 bis 0,35. Höher wirkt räumlicher."),
    ),
    "sti": Erklaerung(
        _t("Sprachübertragungsindex STI"),
        _t("Wie gut man Sprache versteht, von 0 (gar nicht) bis 1 (perfekt)."),
        _t("Unter 0,30 schlecht, bis 0,45 schwach, bis 0,60 ausreichend, bis 0,75 gut, darüber "
        "ausgezeichnet. Aussagekräftig ist er erst mit dem Störgeräusch im Saal."),
    ),
    "sprachpegel": Erklaerung(
        _t("Sprachpegel"),
        _t("Wie laut die Sprache an einem Platz ankommt."),
        _t("Er sollte 10 bis 15 dB über dem Störgeräusch liegen, etwa von Lüftung und Publikum."),
    ),
    "echo_sprache": Erklaerung(
        _t("Echo-Kriterium für Sprache"),
        _t("Ob ein später, kräftiger Rückwurf als eigenes Echo auffällt."),
        _t("Über 1,0 hören viele Leute ein Echo. Solche Plätze sind schraffiert. Abhilfe: die "
        "Fläche, von der es kommt, dämpfen oder nicht direkt "
        "anstrahlen."),
    ),
    "echo_musik": Erklaerung(
        _t("Echo-Kriterium für Musik"),
        _t("Wie das Echo-Kriterium für Sprache; Musik verdeckt Echos stärker."),
        _t("Über 1,8 hören viele Leute ein Echo. Solche Plätze sind schraffiert."),
    ),
}  # fmt: skip

WEITERE = {
    "iacc": Erklaerung(
        _t("Ähnlichkeit an beiden Ohren IACC"),
        _t("Wie gleich der Schall an beiden Ohren ist, von 0 (ganz verschieden) bis 1 (gleich). "
        "Früh, die ersten 80 ms: wie breit die Quelle klingt. Spät: wie sehr der Hall umhüllt."),
        _t("Je kleiner, desto räumlicher. Sehr gute Konzertsäle haben früh etwa 0,3 bis 0,4. Unter "
        "Beschallung von vorn ist der Wert höher, für Sprache schadet das nicht. Der Kopf schaut "
        "zur Mitte der Lautsprecher."),
    ),
    "alpha": Erklaerung(
        _t("Absorptionsgrad α"),
        _t("Wie viel Schall eine Fläche schluckt, von 0 (nichts) bis 1 (alles)."),
        _t("Beton 0,02, Parkett 0,05 bis 0,1, schwerer Vorhang oder besetzte Stühle 0,5 bis 0,9. "
        "Hängt stark von der Frequenz ab."),
    ),
    "streugrad": Erklaerung(
        _t("Streugrad"),
        _t("Welcher Teil des zurückgeworfenen Schalls in alle Richtungen geht statt wie im "
        "Spiegel."),
        _t("Glatte Wand 0,05, Publikum und stark gegliederte Flächen 0,3 bis 0,7."),
    ),
    "sabine": Erklaerung(
        _t("Nachhall nach Sabine und Eyring"),
        _t("Schnelle Schätzung aus Raumgröße und Materialien, ganz ohne Rechnung."),
        _t("Beide setzen voraus, dass die Dämpfung gleichmäßig verteilt ist. Sabine passt bei "
        "wenig, Eyring bei viel Dämpfung. Genauer ist „Nachhall und "
        "Kennwerte“."),
    ),
    "abweichung": Erklaerung(
        _t("Standardabweichung"),
        _t("Wie stark die Plätze untereinander abweichen."),
        _t("Rund zwei Drittel der Plätze liegen höchstens so weit vom Mittel. Je kleiner, desto "
        "gleichmäßiger ist der Saal versorgt."),
    ),
}  # fmt: skip

VERFAHRENSNAMEN = {
    "direktschall": _t("Direktschall"),
    "reflexionen": _t("Direktschall und Reflexionen"),
    "energie_zeit_kurve": _t("Nachhall und Kennwerte"),
    "wellen": _t("Bassbereich bis 250 Hz"),
    "impulsantwort": _t("Breitband-Impulsantwort"),
}
_STRAHLEN = (20_000, 100_000, 500_000) if kern.modul else (2_000, 20_000, 100_000)
STRAHLEN = dict(zip((_t("Vorschau"), _t("Standard"), _t("Genau")), _STRAHLEN, strict=True))


def genauigkeitstext(strahlen: int) -> str:
    """Wie in der Auswahl beim Rechnen; andere Zahlen ohne Namen."""
    for name, zahl in STRAHLEN.items():
        if zahl == strahlen:
            return _t("{name} ({strahlen}.000 Strahlen)", name=name, strahlen=strahlen // 1000)
    return _t("{strahlen} Strahlen", strahlen=zahlentext(f"{strahlen:,}"))


#: Verfahren -> was es rechnet, was das Ergebnis aussagt
VERFAHREN = {
    "direktschall": (
        _t("Nur der Schall, der direkt vom Lautsprecher kommt, ohne Raum und Verdeckung."),
        _t("Zeigt, ob die Lautsprecher alle Plätze gleichmäßig abdecken und wie sie sich "
        "überlagern. Dauert Sekunden, gut zum Ausrichten. Sagt nichts über Hall und "
        "Verständlichkeit."),
    ),
    "reflexionen": (
        _t("Direkter Schall und bis zu zwei Reflexionen, mit Verdeckung und Beugung."),
        _t("Zeigt, was die ersten Rückwürfe am Pegel ändern und welche Plätze hinter Säulen oder "
        "Kanten liegen. Ohne Nachhall."),
    ),
    "energie_zeit_kurve": (
        _t("Verfolgt den Schall mit seinen Reflexionen durch den Saal."),
        _t("Zeigt, wie hallig der Raum ist und wie gut Sprache und Musik an jedem Platz ankommen: "
        "Pegel, T30, C80, STI und mehr. Für die meisten Fragen die richtige Wahl. Unter 100 bis "
        "200 Hz ungenau, dafür gibt es „Bassbereich“."),
    ),
    "wellen": (
        _t("Rechnet tiefe Töne als Wellen. Kann Minuten dauern."),
        _t("Zeigt, wo es im Saal dröhnt und wo Bass fehlt, und wie Subwoofer zusammenwirken. Nur "
        "Pegel bis 250 Hz, keine Aussage zur Sprache."),
    ),
    "impulsantwort": (
        _t("Alle Verfahren zusammen, vom Bass bis zu den Höhen. Dauert am längsten."),
        _t("Dieselben Kenngrößen wie „Nachhall und Kennwerte“, aber mit genauerem Bass. Für das "
        "Endergebnis und zum Export als WAV."),
    ),
}  # fmt: skip
ALLE_VERFAHREN = _t(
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


#: Verfahren -> Bildunterschrift
ZUM_BILD = {
    "direktschall": _t("Nur der gerade Weg. Ergebnis: Pegel."),
    "reflexionen": _t("Höchstens zwei Reflexionen. Ergebnis: Pegel."),
    "energie_zeit_kurve": _t("Dazu kommt der Nachhall. Ergebnis: Pegel, T30, C80, STI und mehr."),
    "wellen": _t("Alles als Welle, nur bis 250 Hz. Ergebnis: Pegel."),
    "impulsantwort": _t(
        "Unter 200 Hz als Welle, über 250 Hz als Strahlen, dazwischen überblendet. Ergebnis: alle "
        "Kenngrößen."
    ),
}


def als_html(namen: dict[str, str], bildbreite: int = 0) -> str:
    """Alles zum Nachschlagen. namen: Verfahren -> Name in der Auswahl.

    bildbreite: in Pixeln; dann stehen Bilder mit den Namen "saal", "legende" und denen der
        Verfahren darin, siehe `verfahrensbild`.
    """

    def bild(name: str) -> str:
        return f'<p><img src="{name}" width="{bildbreite}"></p>' if bildbreite else ""

    def absatz(e: Erklaerung, marke: str) -> str:
        return f'<h3><a name="{marke}"></a>{e.titel}</h3><p>{e.was}</p><p>{e.richtwerte}</p>'

    teile = []
    if bildbreite:
        teile.append(_t('<p>Weiter unten: <a href="#verfahren">Verfahren in Bildern</a></p>'))
    teile += [_t("<h2>Kenngrößen</h2><p>Richtwerte sind Anhaltspunkte, keine Grenzwerte.</p>")]
    teile += [absatz(e, marke) for marke, e in {**KENNGROESSEN, **WEITERE}.items()]
    teile.append('<a name="verfahren"></a>' + _t("<h2>Verfahren</h2>"))
    if bildbreite:
        teile += [
            _t(
                "<p>Akufora verfolgt den Schall auf zwei Arten: Mittlere und hohe Töne laufen wie "
                "Strahlen durch den Saal, der Bass breitet sich als Welle aus, läuft um Kanten und "
                "überlagert sich. So entstehen dröhnende und leise Stellen.</p>"
            ),
            bild("saal"),
            _t(
                "<p>Schwarz ist der direkte Weg, orange sind die ersten Reflexionen, grün die "
                "vielen gestreuten Strahlen für den Nachhall, hier drei davon. Gezählt wird, was "
                "durch die Kugel um den Hörplatz geht.</p>"
                "<p>Die Bilder bei den Verfahren zeigen, welche Töne und welcher Teil des Schalls "
                "darin stecken: nach rechts die Zeit nach dem Signal, nach oben die Tonhöhe. Alle "
                "Verfahren gelten an jedem Platz im Saal. Die Zeiten sind Beispiele aus dem "
                "Beispielsaal.</p>"
            ),
            bild("legende"),
        ]
    for name, (was, aussage) in VERFAHREN.items():
        teile.append(f"<h3>{namen[name]}</h3>{bild(name)}")
        teile.append(f"<p><i>{ZUM_BILD[name]}</i></p>" if bildbreite else "")
        teile.append(f"<p>{was}</p><p>{aussage}</p>")
    return "".join(teile)
