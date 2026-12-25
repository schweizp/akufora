// SPDX-License-Identifier: GPL-3.0-or-later
// Raeume fuer die Tests.
#pragma once

#include <vector>

#include "raumakustik/geometrie.hpp"

/// Je Grundrisskante eine Wand, dann Boden und Decke; Grundriss gegen den Uhrzeigersinn.
inline std::vector<raumakustik::Polygon> extrusion(
    const std::vector<raumakustik::Vektor>& grundriss, double hoehe, raumakustik::Vektor ort = {}) {
    using raumakustik::Vektor;
    std::vector<Vektor> unten, oben;
    for (const Vektor& p : grundriss) {
        unten.push_back(p + ort);
        oben.push_back(p + ort + Vektor{0, 0, hoehe});
    }
    std::vector<raumakustik::Polygon> flaechen;
    for (std::size_t i = 0; i < unten.size(); ++i) {
        const std::size_t j = (i + 1) % unten.size();
        flaechen.emplace_back(std::vector<Vektor>{unten[j], unten[i], oben[i], oben[j]});
    }
    flaechen.emplace_back(unten);
    flaechen.emplace_back(std::vector<Vektor>(oben.rbegin(), oben.rend()));
    return flaechen;
}
