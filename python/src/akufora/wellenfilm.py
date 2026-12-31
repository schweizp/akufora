# SPDX-License-Identifier: GPL-3.0-or-later
"""Animation der Wellenausbreitung in einer Schnittebene, aus der FDTD (Pflichtenheft, "Kann").

Alle Lautsprecher geben zugleich einen kurzen Puls (Ricker, Mitte bei f_max_hz / 2) ab, mit ihrem
Pegel, Delay, EQ und ihrer Polung. Vereinfacht, damit der Puls kurz bleibt: Pegel und
Richtwirkung gelten fuer den ganzen Puls wie bei seiner Mittenfrequenz. Fuer Pegel im Bass ist
`fdtd.wellenfeld` da, die Animation zeigt nur, wohin der Schall laeuft.
"""

import io
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft, rfftfreq

from akufora import fortschritt
from akufora.baender import terzwerte_bei
from akufora.direktschall import Quelle
from akufora.fdtd import _fernfeld, _Wellenrechnung, multipolanteile
from akufora.filter import frequenzgang
from akufora.geometrie import Raum
from akufora.luft import Luft
from akufora.marken import Marke, nummern, zeichne_marken
from akufora.schnitt import Schnittebene, Schnittraster
from akufora.texte import uebersetze, zahlentext

BILDRATE_HZ = 1000.0  # mindestens so viele Bilder je Sekunde Schall
DAUER_S = 0.05, 0.5
OHR_M = 1.2  # Hoehe der waagrechten Ebene ohne eigene Angabe
KONTRAST = 0.65  # Exponent der Farbskala: Auch leise Reflexionen bleiben sichtbar
HELLIGKEIT = 99.0  # Perzentil des Betrags in der ersten Zeit, ab dem die Farbe voll ist
FARBEN = "RdBu_r"
GIF_S = 0.04  # Standzeit eines Bildes; GIF kennt nur Hundertstelsekunden
_TEXT, _NEBENTEXT, _AUSSEN = "#191919", "#666666", "#ffffff"


@dataclass(frozen=True, eq=False)
class Wellenfilm:
    """Schalldruck an den Punkten einer Schnittebene, ein Bild je Zeitpunkt.

    druck_pa: (Bilder, Punkte), nan an Punkten ausserhalb des Raums.
    zeit_s: (Bilder,), 0 ist die Mitte des Pulses an einem Lautsprecher ohne Delay.
    """

    druck_pa: np.ndarray
    zeit_s: np.ndarray
    raster: Schnittraster
    quellen: dict[str, Quelle]
    f_max_hz: float
    schallgeschwindigkeit_m_s: float
    titel: str = ""
    symbole: Mapping = field(default_factory=dict)


def uebliche_dauer_s(raum: Raum, luft: Luft | None = None) -> float:
    """Reicht fuer anderthalb Wege quer durch den Raum, auf 10 ms gerundet."""
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    weg_m = np.linalg.norm(np.ptp(ecken, axis=0))
    dauer_s = 1.5 * weg_m / (luft or Luft()).schallgeschwindigkeit_m_s
    return round(float(np.clip(dauer_s, *DAUER_S)), 2)


def uebliche_ebenen(raum: Raum) -> dict[str, Schnittebene]:
    """Ebenen ohne eigene Angabe: "waagrecht" in Ohrhoehe, "laengs" und "quer" durch die Mitte."""
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    unten, oben = ecken.min(axis=0), ecken.max(axis=0)
    (x, y, _), hoehe = (unten + oben) / 2, oben[2] - unten[2]
    in_x = Schnittebene(von_m=(unten[0], y), bis_m=(oben[0], y))
    in_y = Schnittebene(von_m=(x, unten[1]), bis_m=(x, oben[1]))
    laengs, quer = (in_x, in_y) if np.ptp(ecken[:, 0]) >= np.ptp(ecken[:, 1]) else (in_y, in_x)
    waagrecht = Schnittebene(hoehe_m=float(unten[2] + min(OHR_M, hoehe / 2)))
    return {"waagrecht": waagrecht, "laengs": laengs, "quer": quer}


def wellenfilm(
    quellen: Mapping[str, Quelle],
    raum: Raum,
    ebene: Schnittebene,
    dauer_s: float | None = None,
    f_max_hz: float = 250.0,
    luft: Luft | None = None,
    kerne: int | None = None,
    **angaben,
) -> Wellenfilm:
    """Rechnet die Animation; angaben: titel und symbole von `Wellenfilm`.

    dauer_s: ohne Angabe `uebliche_dauer_s`.
    f_max_hz: Der Puls reicht bis etwa hierhin. Hoeher heisst kuerzere Wellen und laenger rechnen.
    """
    if not quellen:
        raise ValueError("Mindestens eine Quelle nötig")
    luft = luft or Luft()
    dauer_s = uebliche_dauer_s(raum, luft) if dauer_s is None else dauer_s
    if not DAUER_S[0] <= dauer_s <= DAUER_S[1]:
        raise ValueError("Die Dauer muss zwischen 0,05 und 0,5 s liegen")
    fortschritt.melde("Raumgitter")
    c = luft.schallgeschwindigkeit_m_s
    feinheit_m = max(0.05, c / f_max_hz / 6)
    raster = replace(ebene, raster_m=feinheit_m, abstand_m=0.0).raster(raum)
    vorlauf_s = 3 / f_max_hz  # Mitte des Pulses, siehe `_Wellenrechnung.puls`
    rechnung = _Wellenrechnung(
        raum, raster.punkte_m, dauer_s + vorlauf_s, f_max_hz, luft=luft,
        abtastrate_hz=BILDRATE_HZ, luecken=True,
    )  # fmt: skip
    strahler, signale = _signale(list(quellen.values()), rechnung)
    antwort = rechnung.antwort_gemeinsam(strahler, signale, signale[0], kerne)
    zeit_s = np.arange(antwort.druck.shape[1]) * antwort.zeitschritt_s - vorlauf_s
    ab = max(int(np.searchsorted(zeit_s, 0.0)) - 1, 0)
    return Wellenfilm(
        antwort.druck[:, ab:].T.astype(np.float32), zeit_s[ab:], raster, dict(quellen), f_max_hz,
        c, **angaben,
    )  # fmt: skip


def _signale(quellen, rechnung: _Wellenrechnung) -> tuple[list, np.ndarray]:
    """Strahler (Ort, Multipol oder None) und ihre Zeitsignale (Strahler, Zeitschritte) in Pa."""
    dt, f_mitte = rechnung.dt, rechnung.f_max_hz / 2
    laengstes_s = max(q.verzoegerung_s for q in quellen)
    # Platz dahinter: Das Spektrum ist periodisch, Filter klingen nach
    laenge = next_fast_len(rechnung.schritte + int(np.ceil((laengstes_s + 0.5) / dt)), real=True)
    f = rfftfreq(laenge, dt)[1:]
    puls = rfft(rechnung.puls(laenge))[1:]
    strahler, signale = [], []
    for q in quellen:
        pegel = terzwerte_bei(q.pegel_1m_db, np.array([f_mitte]))[0] + q.verstaerkung_db
        spektrum = puls * 2e-5 * 10 ** (pegel / 20) * (-1 if q.invertiert else 1)
        spektrum = spektrum * frequenzgang(q.filter, f)
        spektrum = spektrum * np.exp(-2j * np.pi * f * q.verzoegerung_s)
        anteile, _ = multipolanteile(q, np.array([f_mitte]))
        staerkster = max(np.abs(a).max() for a in anteile)
        for grad, anteil in enumerate(anteile):
            fern = spektrum * _fernfeld(grad, f, rechnung.luft.schallgeschwindigkeit_m_s)
            for nr, wert in enumerate(anteil[:, 0]):
                if abs(wert) < 1e-3 * staerkster:
                    continue
                ganz = np.zeros(laenge // 2 + 1, dtype=complex)
                ganz[1:] = fern * wert
                if grad == 2:  # nur hier bleibt der Puls bei 0 Hz endlich
                    ganz[0] = ganz[1].real
                strahler.append((q.position_m, np.eye(len(anteil))[nr] if grad else None))
                signale.append(irfft(ganz, laenge)[: rechnung.schritte])
    return strahler, np.array(signale)


class Filmbild:
    """Zeichnet die Bilder eines `Wellenfilm`, alle in derselben Groesse und Farbskala."""

    def __init__(self, film: Wellenfilm, breite_px: int = 960, dpi: int = 120):
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.collections import LineCollection
        from matplotlib.figure import Figure
        from matplotlib.ticker import FuncFormatter, MaxNLocator

        self.film = film
        raster = film.raster
        kanten = raster.lage_m(raster.kanten_m)
        unten, oben = kanten.min(axis=(0, 1)), kanten.max(axis=(0, 1))
        spanne = np.maximum(oben - unten, 0.1)
        rand = 0.03 * spanne.max()
        unten, oben, spanne = unten - rand, oben + rand, spanne + 2 * rand

        breite = breite_px / dpi
        feld = breite - 0.75 - 0.25  # Platz fuer die Beschriftung links und rechts
        hoehe = float(np.clip(feld * spanne[1] / spanne[0], 1.2, 1.1 * breite))
        oben_inch, unten_inch = 0.75, 1.05
        gesamt = 2 * round((hoehe + oben_inch + unten_inch) * dpi / 2) / dpi
        self.figur = Figure((breite, gesamt), dpi=dpi, facecolor="white")
        self.leinwand = FigureCanvasAgg(self.figur)
        achse = self.figur.add_axes(
            (0.75 / breite, unten_inch / gesamt, feld / breite, hoehe / gesamt)
        )
        achse.set_aspect("equal")
        achse.set_xlim(unten[0], oben[0])
        achse.set_ylim(unten[1], oben[1])
        for eine in (achse.xaxis, achse.yaxis):
            eine.set_major_locator(MaxNLocator(8, steps=[1, 2, 5, 10], min_n_ticks=2))
            eine.set_major_formatter(FuncFormatter(lambda x, _: zahlentext(f"{x:g}")))
        for text, setze in zip(
            raster.achsennamen, (achse.set_xlabel, achse.set_ylabel), strict=True
        ):
            setze(text, color=_NEBENTEXT, fontsize=8)
        achse.tick_params(colors=_NEBENTEXT, labelsize=8)
        for seite in achse.spines.values():
            seite.set_visible(False)

        self._lege_gitter_an()
        self._voll = self._volle_farbe()
        self._bild = achse.imshow(
            self._farbwerte(0), cmap=FARBEN, vmin=-1, vmax=1, origin="lower",
            extent=self._rahmen, interpolation="bilinear", zorder=1, animated=True,
        )  # fmt: skip
        self._bild.cmap.set_bad(_AUSSEN)
        achse.set_xlim(unten[0], oben[0])
        achse.set_ylim(unten[1], oben[1])
        self._linien = LineCollection(kanten, colors=_TEXT, linewidths=1.0, zorder=2, animated=True)
        achse.add_collection(self._linien)
        self._zeit = self.figur.text(
            0.75 / breite, 1 - 0.55 / gesamt, "", color=_NEBENTEXT, fontsize=9, animated=True
        )
        if film.titel:
            self.figur.text(
                0.75 / breite, 1 - 0.3 / gesamt, film.titel, color=_TEXT, fontsize=11,
                fontweight="bold", parse_math=False,
            )  # fmt: skip
        self._zeichne_skala(breite, gesamt)
        self.leinwand.draw()
        vorher = set(achse.get_children())
        self._setze_marken(achse)
        self._obenauf = [k for k in achse.get_children() if k not in vorher]
        for kind in self._obenauf:
            kind.set_animated(True)
        self.leinwand.draw()
        self._grund = self.leinwand.copy_from_bbox(self.figur.bbox)
        self._achse = achse

    def __len__(self) -> int:
        return len(self.film.zeit_s)

    def _lege_gitter_an(self):
        """Zeile und Spalte jedes Rasterpunkts; die Zellen der Ebene sind alle gleich gross."""
        raster = self.film.raster
        ecken = raster.lage_m(raster.zellen_m)
        schritt = ecken[0, 2] - ecken[0, 0]
        ab = ecken[:, 0].min(axis=0)
        self._spalte, self._zeile = np.round((ecken[:, 0] - ab) / schritt).astype(int).T
        self._form = self._zeile.max() + 1, self._spalte.max() + 1
        bis = ab + schritt * self._form[::-1]
        self._rahmen = ab[0], bis[0], ab[1], bis[1]

    def _volle_farbe(self) -> float:
        """Druck fuer die volle Farbe: Die erste Welle soll kraeftig sein, nicht nur die Box."""
        film = self.film
        spaetestens = max(q.verzoegerung_s for q in film.quellen.values()) + 0.03
        frueh = np.abs(film.druck_pa[film.zeit_s <= max(spaetestens, film.zeit_s[0])])
        frueh = frueh[np.isfinite(frueh)]
        voll = float(np.percentile(frueh, HELLIGKEIT)) if len(frueh) else 0.0
        return voll or 1.0

    def _farbwerte(self, nr: int) -> np.ndarray:
        bild = np.full(self._form, np.nan)
        druck = np.clip(self.film.druck_pa[nr] / self._voll, -1, 1)
        bild[self._zeile, self._spalte] = np.sign(druck) * np.abs(druck) ** KONTRAST
        return np.ma.masked_invalid(bild)

    def _setze_marken(self, achse):
        film, orte = self.film, {}
        nr = nummern(list(film.quellen), film.symbole)
        for name, quelle in film.quellen.items():
            if (symbol := film.symbole.get(name)) is not None:
                name = symbol.beschriftung
            ort = film.raster.lage_m(np.asarray(quelle.position_m, dtype=float))
            abseits = film.raster.abstand_m(quelle.position_m) > 0.5
            eintrag = orte.setdefault(tuple(np.round(ort, 2) + 0.0), ({}, abseits))
            eintrag[0][nr[name]] = name
        zeichne_marken(
            achse, [Marke(tuple(n.items()), ort, False, ab) for ort, (n, ab) in orte.items()]
        )

    def _zeichne_skala(self, breite: float, gesamt: float):
        skala = self.figur.add_axes((0.75 / breite, 0.36 / gesamt, 1.8 / breite, 0.1 / gesamt))
        skala.imshow(np.linspace(-1, 1, 201)[None], cmap=FARBEN, aspect="auto")
        skala.set_axis_off()
        text = uebersetze(
            "blau Unterdruck, weiß Ruhe, rot Überdruck; Puls bis {f} Hz",
            f=zahlentext(f"{self.film.f_max_hz:g}"),
        )
        self.figur.text(2.65 / breite, 0.35 / gesamt, text, color=_NEBENTEXT, fontsize=8)

    def zeittext(self, nr: int) -> str:
        zeit_s = max(float(self.film.zeit_s[nr]), 0.0)
        weg_m = zeit_s * self.film.schallgeschwindigkeit_m_s
        return uebersetze(
            "{zeit} ms nach dem Puls, Schallweg {weg} m",
            zeit=zahlentext(f"{1000 * zeit_s:.0f}"), weg=zahlentext(f"{weg_m:.1f}"),
        )  # fmt: skip

    def rgba(self, nr: int) -> np.ndarray:
        """Bild als Feld (Hoehe, Breite, 4) mit Werten von 0 bis 255."""
        self._bild.set_data(self._farbwerte(nr))
        self._zeit.set_text(self.zeittext(nr))
        self.leinwand.restore_region(self._grund)
        for kind in (self._bild, self._linien, *self._obenauf):
            self._achse.draw_artist(kind)
        self.figur.draw_artist(self._zeit)
        return np.asarray(self.leinwand.buffer_rgba()).copy()


def bildnummern(film: Wellenfilm, tempo: float) -> list[int]:
    """Welche Bilder bei GIF_S Standzeit laufen; tempo: Zeitlupe, 40 heisst 40-mal langsamer."""
    schritt_s, ende = GIF_S / tempo, film.zeit_s[-1]
    zeiten = np.arange(film.zeit_s[0], ende + 1e-9, schritt_s)
    return np.abs(film.zeit_s[:, None] - zeiten).argmin(axis=0).tolist()


def _palette() -> np.ndarray:
    """Farben (N, 3) fuer alle Bilder eines GIF: die Farbskala und Grau fuer die Schrift.

    Eine gemeinsame Palette flimmert nicht, und weniger Farben geben kleinere Dateien.
    """
    from matplotlib import colormaps

    skala = np.round(255 * colormaps[FARBEN](np.linspace(0, 1, 49))[:, :3])
    grau = np.linspace(0, 255, 12)[:, None].repeat(3, axis=1)
    return np.concatenate([skala, grau]).astype(np.uint8)


def speichere_gif(
    film: Wellenfilm,
    ziel: str | Path | io.BytesIO,
    tempo: float = 40.0,
    breite_px: int = 720,
    melde: Callable[[float], None] = lambda anteil: None,
):
    """Animiertes GIF in Endlosschleife; laeuft in Browsern, PowerPoint und Impress."""
    from PIL import Image

    zeichner = Filmbild(film, breite_px, dpi=90)
    bilder = bildnummern(film, tempo)

    def gemalt(nr: int):
        return Image.fromarray(zeichner.rgba(nr)[..., :3])

    palette = Image.new("P", (1, 1))
    palette.putpalette(_palette().tobytes())

    def folge() -> Iterator:
        for i, nr in enumerate(bilder):
            melde(i / len(bilder))
            yield gemalt(nr).quantize(palette=palette, dither=Image.Dither.NONE)

    alle = folge()
    erstes = next(alle)
    erstes.save(
        ziel, format="GIF", save_all=True, append_images=alle, duration=round(1000 * GIF_S), loop=0
    )
