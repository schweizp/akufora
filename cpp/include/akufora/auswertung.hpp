// SPDX-License-Identifier: GPL-3.0-or-later
// Auswertung von Impulsantworten und Energie-Zeit-Kurven (Pflichtenheft F10), je Platz parallel.
// Formeln und Reihenfolge wie in messung.py, kennwerte.py und echo.py.
#pragma once

#include <cstddef>
#include <cstdint>
#include <span>

namespace akufora {

/// Bandfilter aus Teilfiltern zweiter Ordnung, vorwaerts und rueckwaerts angewandt wie
/// scipy.signal.sosfiltfilt. b0, b1, b2, a1, a2 je (Teilfilter, Band), a0 ist 1; anfang ist der
/// eingeschwungene Zustand (Teilfilter, Band, 2) fuer eine Eingabe von 1.
struct Filterbank {
    std::size_t teilfilter = 0;
    std::size_t baender = 0;
    std::span<const double> koeffizienten;  // (Teilfilter, Band, 5)
    std::span<const double> anfang;         // (Teilfilter, Band, 2)
    std::size_t rand = 0;                   // so viele Werte ergaenzt sich jedes Ende
};

/// Energie je Platz, Zeitschritt und Band: Summe der Quadrate der gefilterten Werte.
/// druck: (P, T); grenzen: aufsteigende Nummern der Abtastwerte (Schritte + 1);
/// energie: (P, Schritte, Band).
void bandenergie_je_schritt(std::span<const double> druck, std::size_t plaetze,
                            const Filterbank& bank, std::span<const std::int64_t> grenzen,
                            std::span<double> energie);

/// Gefilterte Werte mit dem ersten Band der Filterbank, Form wie druck.
void filtere(std::span<const double> druck, std::size_t plaetze, const Filterbank& bank,
             std::span<double> ergebnis);

/// Hoechster Wert des Echo-Kriteriums je Platz und wann er erreicht ist, in s ab der ersten
/// Ankunft; nan ohne Schall. Siehe echo.py. druck: (P, T); beginn_s: erste Ankunft je Platz; das
/// Band ist das erste der Filterbank; dauer_s: dtau; vorlauf_s: so viel vor der Ankunft zaehlt mit.
void echo_kriterium(std::span<const double> druck, std::span<const double> beginn_s,
                    const Filterbank& bank, double abtastrate_hz, double exponent, double dauer_s,
                    double vorlauf_s, std::span<double> wert, std::span<double> zeit_s);

/// T20, T30, EDT, C50, C80, D50 und Ts, Form (7, P, Band); nan, wo nicht auswertbar.
/// energie: (P, Schritte, Band); beginn_s: erste Ankunft je Platz.
void kennwerte(std::span<const double> energie, std::span<const double> beginn_s,
               std::size_t baender, double aufloesung_s, std::span<double> werte);

}  // namespace akufora
