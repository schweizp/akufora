// SPDX-License-Identifier: GPL-3.0-or-later
// Stufe 3: Energie der Strahlen in Empfangskugeln je Zeitschritt und Terzband.
//
// Verfahren wie python/src/akufora/raytracing.py (dort beschrieben), nur die Zufallszahlen sind
// andere: Jeder Strahl hat seine eigene Folge. Das Ergebnis haengt deshalb nicht von der Zahl der
// Threads ab, auch nicht in der Rundung.
#pragma once

#include <cstdint>
#include <functional>
#include <span>

#include "akufora/geometrie.hpp"

namespace akufora {

/// N Strahlen, B Baender, P Hoerplaetze, F Flaechen, K Paare paralleler Ebenen. Mehrdimensionale
/// Felder liegen zeilenweise hintereinander.
struct Strahlauftrag {
    std::span<const Vektor> ort_m;           // (N)
    std::span<const Vektor> richtung;        // (N), Laenge 1
    std::span<const double> energie;         // (N, B) ohne Luftdaempfung
    std::span<const double> absorption;      // (F, B)
    std::span<const double> streugrad;       // (F), Wahrscheinlichkeit fuer diffuse Reflexion
    std::span<const double> gewichte;        // (2, F, B): nach spiegelnder, nach diffuser; oder leer
    std::span<const double> daempfung_db_m;  // (B)
    std::span<const std::int64_t> baender;   // (B), ihre Stelle in der letzten Achse von kurve
    std::span<const Vektor> punkte_m;        // (P)
    std::span<const Vektor> querachse;       // (P), Achse des Achtermikrofons; oder leer
    std::span<const std::int16_t> pendel;    // (K, F), siehe Pendelwege.art; oder leer
    double radius_m = 1.0;
    double schallgeschwindigkeit_m_s = 343.2;
    double start_s = 0.0;
    double aufloesung_s = 1e-3;
    int spiegelordnung = 2;     // Bis dahin zaehlen rein gespiegelte Wege nicht
    int pendel_ab_ordnung = 0;  // Ab dieser Ordnung zaehlen Pendelwege nicht
    std::uint64_t startwert = 0;
    int threads = 0;  // 0: alle Prozessorkerne
    // Bekommt die Zahl der fertigen Strahlen, nie zweimal gleichzeitig, aber aus beliebigen Threads
    std::function<void(std::int64_t)> fortschritt;
};

/// Ziel der Rechnung, Form (P, schritte, baender_gesamt).
struct Kurven {
    std::span<double> energie;
    std::span<double> seitlich;  // leer ohne querachse
    std::int64_t schritte = 0;
    std::int64_t baender_gesamt = 0;
};

/// Addiert die Energie der Strahlen in kurven; Rueckgabe: Zahl der Strahlen, die verloren gingen.
/// Wirft std::invalid_argument, wenn Felder nicht zusammenpassen.
std::int64_t verfolge(const Raum& raum, const Strahlauftrag& auftrag, const Kurven& kurven);

}  // namespace akufora
