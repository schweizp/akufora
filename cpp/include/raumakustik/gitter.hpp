// SPDX-License-Identifier: GPL-3.0-or-later
// Aufbau des FDTD-Gitters: Schnitte achsparalleler Linien mit dem Raum und Wandflaeche je Zellseite.
// Verfahren wie `Gitter` in python/src/raumakustik/fdtd.py.
#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "raumakustik/geometrie.hpp"

namespace raumakustik {

/// Linien laengs einer Achse an allen Paaren aus x und y. Das sind die Orte in m auf den beiden
/// anderen Achsen, in deren Reihenfolge und aufsteigend.
struct Linienschar {
    int achse = 2;
    std::span<const double> x_m;
    std::span<const double> y_m;
};

struct Schnittpunkt {
    std::int64_t linie = 0;  // Nummer in x_m mal Laenge von y_m plus Nummer in y_m
    double ort_m = 0.0;      // laengs der Achse
    double normale = 0.0;    // Betrag der Flaechennormale laengs der Achse
};

/// Alle Schnittpunkte mit den Flaechen, geordnet nach Linie und Ort.
std::vector<Schnittpunkt> schnitte(const Raum& raum, const Linienschar& linien);

/// Mittel ueber senkrechte Linien, je Zelle gleich viele. Ziele der Form (X, Y, Z), dabei ist X * Y
/// * je_x * je_y die Zahl der Linien. `anteil`: Anteil der Linien im Raum; `unterseite`: Anteil, der
/// die Unterseite der Zelle im Raum durchstoesst. Die unterste Zelle beginnt bei unten_m.
void linienanteile(const Raum& raum, std::span<const double> x_m, std::span<const double> y_m,
                   std::int64_t je_x, std::int64_t je_y, double unten_m, double zelle_m,
                   std::int64_t zellen_z, std::span<double> anteil, std::span<double> unterseite);

/// Je Punkt die naechste der Flaechen `nummern`, ohne Flaechen -1. Bei gleichem Abstand (1e-9 m)
/// gilt die erste. nah_m: Bis zu diesem Abstand genuegt die Suche in der Naehe.
void naechste_zum_punkt(const Raum& raum, std::span<const Vektor> punkte,
                        std::span<const std::int64_t> nummern, double nah_m,
                        std::span<std::int64_t> ergebnis);

}  // namespace raumakustik
