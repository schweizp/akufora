// SPDX-License-Identifier: GPL-3.0-or-later
// Schalldruck hinter schallharten Kanten mit der Uniform Theory of Diffraction (UTD).
//
// Formeln, Annahmen und Quellen wie in python/src/akufora/beugung.py (dort beschrieben): Wer hier
// etwas aendert, aendert auch dort. Laengen in m, Winkel im Bogenmass, Wellenzahlen in 1/m,
// Zeitfaktor exp(j w t).
#pragma once

#include <complex>
#include <span>

namespace akufora {

/// Uebergangsfunktion F(x) von Kouyoumjian und Pathak fuer x >= 0, geht fuer grosse x gegen 1.
std::complex<double> uebergangsfunktion(double x);

/// Koeffizient eines Keils in sqrt(m) je Wellenzahl, siehe `beugungskoeffizient` in Python.
void beugungskoeffizient(double oeffnung, double ein, double aus, double laenge_m, double sinus,
                         std::span<const double> k, double spiegel,
                         std::span<std::complex<double>> ergebnis);

/// Freier Weg ueber eine oder zwei Kanten, abgewickelt; Felder wie `Beugungsweg`.
struct Beugungslage {
    double quer_1_m, quer_2_m, quer_3_m, laengs_m, umweg_m;
    double ein_1, aus_1, ein_2, aus_2, ein_hinten, aus_vorn;
    double oeffnung_1, oeffnung_2;
    bool zweifach, hell;
};

/// Schalldruck am Platz durch Schalldruck am ersten Beugungspunkt, ohne Phase der Laufzeit,
/// Form (Wege, Wellenzahlen).
void beugungsfaktoren(std::span<const Beugungslage> wege, std::span<const double> k,
                      std::span<std::complex<double>> faktor);

}  // namespace akufora
