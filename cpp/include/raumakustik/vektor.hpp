// SPDX-License-Identifier: GPL-3.0-or-later
// Punkte und Richtungen im Raum, Laengen in m.
#pragma once

#include <cmath>

namespace raumakustik {

struct Vektor {
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;

    constexpr double operator[](int achse) const { return achse == 0 ? x : achse == 1 ? y : z; }

    friend constexpr bool operator==(const Vektor&, const Vektor&) = default;
};

constexpr Vektor operator+(const Vektor& a, const Vektor& b) {
    return {a.x + b.x, a.y + b.y, a.z + b.z};
}
constexpr Vektor operator-(const Vektor& a, const Vektor& b) {
    return {a.x - b.x, a.y - b.y, a.z - b.z};
}
constexpr Vektor operator*(double s, const Vektor& a) { return {s * a.x, s * a.y, s * a.z}; }

constexpr double skalar(const Vektor& a, const Vektor& b) {
    return a.x * b.x + a.y * b.y + a.z * b.z;
}
constexpr Vektor kreuz(const Vektor& a, const Vektor& b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline double betrag(const Vektor& a) { return std::sqrt(skalar(a, a)); }

}  // namespace raumakustik
