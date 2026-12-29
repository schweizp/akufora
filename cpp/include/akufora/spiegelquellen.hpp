// SPDX-License-Identifier: GPL-3.0-or-later
// Stufe 2: Suche der Spiegelquellen und phasenrichtige Summe der Schallanteile.
// Verfahren wie python/src/akufora/spiegelquellen.py und `_bandpegel` in direktschall.py.
#pragma once

#include <complex>
#include <cstdint>
#include <span>
#include <vector>

#include "akufora/geometrie.hpp"

namespace akufora {

struct Spiegelbild {
    std::vector<std::int64_t> folge;   // Flaechen ab der Quelle
    Vektor ort_m;
    std::vector<std::int64_t> punkte;  // die es hoeren, aufsteigend; nie leer
};

/// Alle hoerbaren Bilder, nach Ordnung und Folge sortiert. Trifft ein Weg genau eine Kante, koennen
/// mehrere Folgen denselben Ort ergeben.
std::vector<Spiegelbild> spiegelbilder(const Raum& raum, const Vektor& quelle,
                                       std::span<const Vektor> punkte, int ordnung);

/// Schallanteile fuer `bandenergie_kohaerent`: N Anteile, P Plaetze, B Baender, G Filter, T
/// Teilbaender.
struct Schallanteile {
    std::span<const std::complex<double>> druck;  // (N, P, B)
    std::span<const double> zeit_s;               // (N, P)
    std::span<const std::int64_t> filter;         // (N), Nummer in gang
    std::span<const std::complex<double>> gang;   // (G, B, T) Frequenzgang der Filter
    std::span<const double> teilmitte_hz;         // (B, T)
    std::span<const double> teilbreite_hz;        // (B)
};

/// Bandmittel des Quadrats der Summe aller Anteile, addiert in energie (P, B).
void bandenergie_kohaerent(const Schallanteile& anteile, std::span<double> energie);

/// Schallanteile fuer `spektrum_kohaerent`: N Anteile, P Plaetze, B Baender, G Filter und F
/// Frequenzen beginn_hz + k * abstand_hz. Zwischen den Baendern verlaeuft der Druck gerade:
/// (1 - gewicht) * druck[band] + gewicht * druck[band + 1].
struct Spektrumanteile {
    std::span<const std::complex<double>> druck;  // (N, P, B)
    std::span<const double> zeit_s;               // (N, P)
    std::span<const std::int64_t> filter;         // (N), Nummer in gang
    std::span<const std::complex<double>> gang;   // (G, F) Frequenzgang der Filter
    std::span<const std::int64_t> band;           // (F), aufsteigend, hoechstens B - 2
    std::span<const double> gewicht;              // (F)
    double beginn_hz = 0;
    double abstand_hz = 0;
};

/// Phasenrichtige Summe aller Anteile je Platz und Frequenz, addiert in summe (P, F).
void spektrum_kohaerent(const Spektrumanteile& anteile, std::span<std::complex<double>> summe);

}  // namespace akufora
