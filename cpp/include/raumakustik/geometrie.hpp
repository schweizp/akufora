// SPDX-License-Identifier: GPL-3.0-or-later
// Raumgeometrie aus ebenen Polygonen und Strahl-Schnitte (Pflichtenheft F02, F03).
//
// Koordinaten in m, z zeigt nach oben. Die Eckpunkte einer Flaeche laufen vom Rauminneren aus
// gesehen gegen den Uhrzeigersinn, die Normale zeigt damit nach innen. Toleranzen und Ergebnisse
// wie im Python-Prototyp (python/src/raumakustik/geometrie.py): Wer hier etwas aendert, aendert
// auch dort.
#pragma once

#include <cstdint>
#include <memory>
#include <span>
#include <vector>

#include "raumakustik/vektor.hpp"

namespace raumakustik {

inline constexpr double kEbenheitM = 1e-3;  // zulaessige Abweichung der Ecken von der Ebene
inline constexpr double kEpsEbeneM = 1e-6;  // naeher an der Ebene gilt ein Punkt als auf ihr
inline constexpr double kEpsRandM = 1e-7;   // Polygonrand zaehlt mit dieser Toleranz zur Flaeche

/// Ebene Raumflaeche, auch konkav, ohne Loecher.
class Polygon {
public:
    /// Wirft std::invalid_argument bei weniger als 3 Ecken, ohne Flaeche oder uneben.
    explicit Polygon(std::vector<Vektor> ecken_m);

    const std::vector<Vektor>& ecken_m() const { return ecken_; }
    const Vektor& normale() const { return normale_; }
    double flaeche_m2() const { return flaeche_m2_; }
    /// Lage der Ebene: normale * x = versatz_m.
    double versatz_m() const { return versatz_m_; }

    /// Abstand zur Ebene, positiv auf der Innenseite.
    double abstand_m(const Vektor& punkt) const { return skalar(punkt, normale_) - versatz_m_; }

    /// Ob ein Punkt der Ebene im Polygon oder auf seinem Rand liegt.
    bool enthaelt(const Vektor& punkt) const;

    /// Kuerzeste Entfernung eines beliebigen Punkts zum Polygon selbst (nicht zur Ebene).
    double entfernung_m(const Vektor& punkt) const;

private:
    struct Kante {  // in den Koordinaten u, v der Ebene
        double u, v, du, dv, unten, oben;
    };
    std::vector<Vektor> ecken_;
    std::vector<Kante> kanten_;
    Vektor normale_, u_, v_;
    double flaeche_m2_ = 0.0;
    double versatz_m_ = 0.0;
};

/// Treffer eines Strahls: Flaeche (-1: keine oder nur ihre Rueckseite) und Entfernung.
struct Treffer {
    std::int64_t flaeche = -1;
    double weite_m;  // unendlich, wenn der Strahl ins Freie laeuft
};

/// Sammlung von Polygonen; fuer Tests auch offen. Abfragen sind threadsicher.
class Raum {
public:
    explicit Raum(std::vector<Polygon> flaechen);
    ~Raum();
    Raum(Raum&&) noexcept;
    Raum& operator=(Raum&&) noexcept;

    const std::vector<Polygon>& flaechen() const;

    /// Volumen in m^3 nach dem Gaussschen Satz; nur fuer geschlossene Huellen gueltig.
    double volumen_m3() const;

    /// Ob die Strecke keine Flaeche durchstoesst. Flaechen sperren von beiden Seiten, Endpunkte
    /// auf einer Flaeche sperren nicht.
    bool freie_sicht(const Vektor& von, const Vektor& nach) const;

    /// Naechste Flaeche in einer Richtung der Laenge 1. Bei deckungsgleichen Flaechen gewinnt die
    /// Vorderseite, danach die kleinere Nummer.
    Treffer naechste_flaeche(const Vektor& ort, const Vektor& richtung) const;

    /// Dasselbe fuer viele Strecken und Strahlen, parallel; alle Felder gleich lang.
    /// ergebnis: 1 fuer freie Sicht, sonst 0.
    void freie_sicht(std::span<const Vektor> von, std::span<const Vektor> nach,
                     std::span<std::uint8_t> ergebnis) const;
    void naechste_flaeche(std::span<const Vektor> ort, std::span<const Vektor> richtung,
                          std::span<std::int64_t> flaeche, std::span<double> weite_m) const;
    /// Je Paar aus Flaeche und Punkt ihrer Ebene `Polygon::enthaelt`.
    void enthaelt(std::span<const std::int64_t> flaeche, std::span<const Vektor> punkte,
                  std::span<std::uint8_t> ergebnis) const;

private:
    struct Inneres;
    std::unique_ptr<Inneres> inneres_;
};

}  // namespace raumakustik
