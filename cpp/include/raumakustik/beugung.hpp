// SPDX-License-Identifier: GPL-3.0-or-later
// Beugung an Kanten: Suche der Kanten und der freien Wege ueber eine oder zwei Kanten.
//
// Verfahren und Toleranzen wie python/src/raumakustik/beugung.py (dort beschrieben), auch die
// Reihenfolge der Ergebnisse. Den Beugungskoeffizienten rechnet Python.
#pragma once

#include <array>
#include <cstdint>
#include <span>
#include <vector>

#include "raumakustik/geometrie.hpp"

namespace raumakustik {

/// Paar von Polygonkanten, zwischen deren Flaechen mehr als 180 Grad frei sind.
struct Kantenpaar {
    std::int64_t erste, zweite;  // Nummern der Strecken
    double von_m, laenge_m;      // gemeinsames Stueck ab dem Anfang der ersten
    double oeffnung;             // freier Winkel im Bogenmass
};

/// Strecken `anfang` bis `ende` mit der Normale ihrer Flaeche; alle laenger als 0.
std::vector<Kantenpaar> finde_kantenpaare(std::span<const Vektor> anfang,
                                          std::span<const Vektor> ende,
                                          std::span<const Vektor> normale);

/// Kanten wie `Kanten` in beugung.py, alle Felder (K).
struct Beugungskanten {
    std::span<const Vektor> anfang_m, richtung;
    std::span<const double> laenge_m;
    std::span<const Vektor> flaeche, normale;
    std::span<const double> oeffnung;
    std::span<const std::int64_t> ebenen;          // (K, 2)
    std::span<const std::int64_t> ebene_je_flaeche;  // (F)
};

/// Was die Plaetze ohne Beugung hoeren: je Zeile die Ebenen der Reflexionen (-1: keine, hinten)
/// und je Platz, ob dieser Schall ankommt. Fehlende Zeilen: nirgends.
struct Sicht {
    std::span<const std::int64_t> ebenen;  // (Z, 2)
    std::span<const std::uint8_t> hell;    // (Z, P)
};

struct Beugungsweg {
    std::int64_t erste, zweite;  // Kanten, bei nur einer beide gleich
    std::int64_t vor, nach;      // Flaechen der Reflexionen davor und danach, sonst -1
    std::int64_t punkt;
    std::int64_t hell;           // 1: Der Platz hoert den Schall auch ohne Beugung
    // Abgewickelt: Beugungspunkte; Umweg; Abstaende Quelle, Kante, Kante, Platz quer und laengs
    Vektor ort_1, ort_2;
    double umweg_m, quer_1_m, quer_2_m, quer_3_m, laengs_m;
    // Winkel zu Quelle und Platz um die erste und um die zweite Kante; dazu die Winkel der Quelle
    // um die zweite und des Platzes um die erste
    double ein_1, aus_1, ein_2, aus_2, ein_hinten, aus_vorn;
};

/// Alle freien Wege. paare: (N, 2) Kanten, die nacheinander beugen duerfen. zellen: Nummern der
/// Punkte, gruppiert zu benachbarten; zellgroesse: ihre Zahl je Gruppe. ordnung: 0 bis 2.
std::vector<Beugungsweg> beugungswege(const Raum& raum, const Beugungskanten& kanten,
                                      std::span<const std::int64_t> paare, const Vektor& quelle,
                                      std::span<const Vektor> punkte,
                                      std::span<const std::int64_t> zellen,
                                      std::span<const std::int64_t> zellgroesse,
                                      const Sicht& sicht, int ordnung, bool nur_schatten);

}  // namespace raumakustik
