// SPDX-License-Identifier: GPL-3.0-or-later
// Stufe 4: Zeitschritte der FDTD im Bass.
//
// Verfahren und Vorbereitung wie python/src/raumakustik/fdtd.py. Ein Schritt braucht je Ebene
// x = const nur diese Ebene und ihre Nachbarn. Deshalb laufen mehrere Zeitschritte dicht
// hintereinander durch den Raum, solange die Ebenen noch im Cache liegen. Das Ergebnis ist Bit fuer
// Bit dasselbe wie Schritt fuer Schritt, unabhaengig von der Zahl der Threads.
#pragma once

#include <array>
#include <cstdint>
#include <memory>
#include <span>
#include <vector>

namespace raumakustik {

/// Resonanzkreise aller Wandseiten aus demselben Material, siehe `_Kreise` in fdtd.py.
template <class Zahl>
struct Wandkreise {
    std::span<const std::int64_t> zellen;  // (W), Zellen in Ecken kommen mehrfach vor
    std::span<const Zahl> faktor;          // (W) Druckaenderung je Aenderung von h
    std::span<const Zahl> a1, a2, b1, b2;  // (K) Filter je Kreis
};

/// Schwinger, siehe `_schwingerfunktion` in fdtd.py; alle Felder (W).
struct Wandschwinger {
    std::span<const std::int64_t> zellen;
    std::span<const double> faktor, k_alt, k_druck, feder;
};

/// Zellen sind Nummern im Feld der Form `form`, einschliesslich einer Randzelle je Seite.
/// Zellen auf dem Rand sind nicht erlaubt. Die Felder werden kopiert.
template <class Zahl>
struct Wellenaufbau {
    std::array<std::int64_t, 3> form{};
    std::array<Zahl, 3> quadrat{};    // Quadrat der Courant-Zahl je Achse
    std::span<const Zahl> k;          // (form) 1 / (1 + Verlust); 0: Zelle gehoert nicht dazu
    std::span<const Zahl> wand;       // (form) Summe von quadrat ueber die Seiten ohne Nachbar
    std::span<const std::int64_t> geschnitten;  // (G) Zellen mit eigenen Gewichten je Nachbar
    std::span<const Zahl> nachbarn;   // (6, G) Gewichte: -x, +x, -y, +y, -z, +z
    std::span<const Zahl> zeit;       // (G) 2 / (1 + Verlust)
    std::vector<Wandkreise<Zahl>> kreise;
    std::vector<Wandschwinger> schwinger;
    std::span<const std::int64_t> quellzellen;     // (Q)
    std::span<const std::int64_t> empfangszellen;  // (E)
};

/// Druckfelder und Zustaende einer Rechnung; beginnt in Ruhe. Zahl: float oder double.
template <class Zahl>
class Wellenrechnung {
public:
    /// Wirft std::invalid_argument, wenn Felder nicht zusammenpassen.
    explicit Wellenrechnung(const Wellenaufbau<Zahl>& aufbau);
    ~Wellenrechnung();
    Wellenrechnung(const Wellenrechnung&) = delete;
    Wellenrechnung& operator=(const Wellenrechnung&) = delete;

    /// Rechnet anregung.size() / Q Schritte weiter.
    /// anregung: (Schritte, Q) Druck, der nach jedem Schritt dazukommt.
    /// druck: (aufgerundet Schritte / jeder, E), der Druck vor jedem jeder-ten Schritt.
    /// threads: 0 nimmt alle Prozessorkerne.
    void rechne(std::int64_t schritte, std::span<const double> anregung, std::span<Zahl> druck,
                std::int64_t jeder = 1, int threads = 0);

private:
    struct Inneres;
    std::unique_ptr<Inneres> inneres_;
};

extern template class Wellenrechnung<float>;
extern template class Wellenrechnung<double>;

}  // namespace raumakustik
