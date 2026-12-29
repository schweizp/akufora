// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/spiegelquellen.hpp"

#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <iterator>
#include <numbers>
#include <stdexcept>
#include <utility>

namespace akufora {

namespace {

using Index = std::int64_t;
constexpr double kPi = std::numbers::pi;

void verlange(bool ok, const char* was) {
    if (!ok) {
        throw std::invalid_argument(was);
    }
}

/// Findet die gueltigen Folgen von Reflexionen einer Quelle zu allen Punkten.
class Bildsuche {
public:
    Bildsuche(const Raum& raum, const Vektor& quelle, std::span<const Vektor> punkte)
        : raum_(raum), quelle_(quelle), punkte_(punkte) {
        const auto& flaechen = raum.flaechen();
        for (const Polygon& f : flaechen) {
            Vektor unten = f.ecken_m()[0], oben = unten;
            for (const Vektor& e : f.ecken_m()) {
                unten = {std::min(unten.x, e.x), std::min(unten.y, e.y), std::min(unten.z, e.z)};
                oben = {std::max(oben.x, e.x), std::max(oben.y, e.y), std::max(oben.z, e.z)};
            }
            const Vektor mitte = 0.5 * (unten + oben);
            double radius = 0;
            for (const Vektor& e : f.ecken_m()) {
                radius = std::max(radius, betrag(e - mitte));
            }
            const Vektor zugabe{2 * kEbenheitM, 2 * kEbenheitM, 2 * kEbenheitM};
            huellen_.push_back({unten - zugabe, oben + zugabe, mitte, radius + 2 * kEbenheitM});
        }
        vor_.assign(flaechen.size(), {});
        oneapi::tbb::parallel_for(std::size_t{0}, flaechen.size(), [&](std::size_t i) {
            for (std::size_t j = 0; j < flaechen.size(); ++j) {
                const auto& ecken = flaechen[j].ecken_m();
                if (std::any_of(ecken.begin(), ecken.end(), [&](const Vektor& e) {
                        return flaechen[i].abstand_m(e) > kEpsEbeneM;
                    })) {
                    vor_[i].push_back(static_cast<Index>(j));
                }
            }
        });
    }

    std::vector<Spiegelbild> suche(int ordnung) const {
        std::vector<Spiegelbild> ergebnis;
        std::vector<Index> folge;
        std::vector<Vektor> bilder{quelle_};
        nimm(folge, bilder, ergebnis);
        if (ordnung == 0) {
            return ergebnis;
        }
        // Je erster Flaeche und Ordnung; so bleibt die Reihenfolge fest
        using Gruppen = std::vector<std::vector<Spiegelbild>>;
        std::vector<Gruppen> teile(raum_.flaechen().size());
        oneapi::tbb::parallel_for(std::size_t{0}, teile.size(), [&](std::size_t i) {
            teile[i].resize(static_cast<std::size_t>(ordnung));
            std::vector<Index> folge_hier;
            std::vector<Vektor> bilder_hier{quelle_};
            erweitere(static_cast<Index>(i), ordnung, folge_hier, bilder_hier, teile[i]);
        });
        for (std::size_t k = 0; k < static_cast<std::size_t>(ordnung); ++k) {
            for (Gruppen& teil : teile) {
                std::move(teil[k].begin(), teil[k].end(), std::back_inserter(ergebnis));
            }
        }
        return ergebnis;
    }

private:
    struct Huelle {
        Vektor unten, oben, mitte;
        double radius;
    };

    const Polygon& flaeche(Index nr) const {
        return raum_.flaechen()[static_cast<std::size_t>(nr)];
    }
    const Huelle& huelle(Index nr) const { return huellen_[static_cast<std::size_t>(nr)]; }

    /// Haengt die Flaeche nr an die Folge und sucht von dort weiter.
    void erweitere(Index nr, int ordnung, std::vector<Index>& folge, std::vector<Vektor>& bilder,
                   std::vector<std::vector<Spiegelbild>>& ergebnis) const {
        const double abstand = flaeche(nr).abstand_m(bilder.back());
        if (!(abstand > kEpsEbeneM) || (!folge.empty() && !im_kegel(folge.back(), nr, bilder.back()))) {
            return;
        }
        const Vektor bild = bilder.back() - (2 * abstand) * flaeche(nr).normale();
        folge.push_back(nr);
        bilder.push_back(bild);
        nimm(folge, bilder, ergebnis[folge.size() - 1]);
        if (static_cast<int>(folge.size()) < ordnung) {
            for (const Index naechste : vor_[static_cast<std::size_t>(nr)]) {
                erweitere(naechste, ordnung, folge, bilder, ergebnis);
            }
        }
        folge.pop_back();
        bilder.pop_back();
    }

    /// Schall vom Bildort verlaesst die letzte Flaeche nur in dem Kegel um ihre Kugel.
    bool im_kegel(Index letzte, Index nr, const Vektor& bild) const {
        const Vektor achse = huelle(letzte).mitte - bild, ziel = huelle(nr).mitte - bild;
        const double weit_a = betrag(achse), weit_z = betrag(ziel);
        double winkel = std::acos(
            std::clamp(skalar(achse, ziel) / std::max(weit_a * weit_z, 1e-30), -1.0, 1.0));
        for (const auto& [radius, weite] :
             {std::pair{huelle(letzte).radius, weit_a}, std::pair{huelle(nr).radius, weit_z}}) {
            winkel -= radius < weite ? std::asin(radius / weite) : kPi;
        }
        return winkel < 1e-6;
    }

    void nimm(const std::vector<Index>& folge, const std::vector<Vektor>& bilder,
              std::vector<Spiegelbild>& ergebnis) const {
        std::vector<Index> gehoert;
        std::vector<Vektor> weg(folge.size() + 2);
        for (std::size_t p = 0; p < punkte_.size(); ++p) {
            if (gueltig(folge, bilder, punkte_[p], weg)) {
                gehoert.push_back(static_cast<Index>(p));
            }
        }
        if (!gehoert.empty()) {
            ergebnis.push_back({folge, bilder.back(), std::move(gehoert)});
        }
    }

    /// Verfolgt den Schallweg vom Empfaenger zurueck zur Quelle.
    bool gueltig(const std::vector<Index>& folge, const std::vector<Vektor>& bilder,
                 const Vektor& punkt, std::vector<Vektor>& weg) const {
        weg[0] = punkt;
        for (std::size_t k = folge.size(), i = 1; k > 0; --k, ++i) {
            const Polygon& f = flaeche(folge[k - 1]);
            const Vektor& ort = weg[i - 1];
            const double hier = f.abstand_m(ort);
            if (!(hier > -kEpsEbeneM)) {
                return false;
            }
            const double vorne = std::max(hier, 0.0);
            const Vektor treffer =
                ort + (vorne / (vorne - f.abstand_m(bilder[k]))) * (bilder[k] - ort);
            const Huelle& h = huelle(folge[k - 1]);
            if (!(treffer.x >= h.unten.x && treffer.x <= h.oben.x && treffer.y >= h.unten.y &&
                  treffer.y <= h.oben.y && treffer.z >= h.unten.z && treffer.z <= h.oben.z) ||
                !f.enthaelt(treffer)) {
                return false;
            }
            weg[i] = treffer;
        }
        weg[folge.size() + 1] = quelle_;
        for (std::size_t i = 0; i + 1 < weg.size(); ++i) {
            if (!raum_.freie_sicht(weg[i], weg[i + 1])) {
                return false;
            }
        }
        return true;
    }

    const Raum& raum_;
    Vektor quelle_;
    std::span<const Vektor> punkte_;
    std::vector<Huelle> huellen_;
    // vor_[i]: Flaechen, die zumindest teilweise auf der Innenseite von Flaeche i liegen
    std::vector<std::vector<Index>> vor_;
};

}  // namespace

std::vector<Spiegelbild> spiegelbilder(const Raum& raum, const Vektor& quelle,
                                       std::span<const Vektor> punkte, int ordnung) {
    verlange(ordnung >= 0, "Ordnung darf nicht negativ sein");
    return Bildsuche(raum, quelle, punkte).suche(ordnung);
}

void bandenergie_kohaerent(const Schallanteile& a, std::span<double> energie) {
    const std::size_t anteile = a.filter.size(), baender = a.teilbreite_hz.size();
    verlange(baender > 0 && a.teilmitte_hz.size() % baender == 0 && energie.size() % baender == 0,
             "Felder der Baender passen nicht");
    const std::size_t teile = a.teilmitte_hz.size() / baender, punkte = energie.size() / baender;
    verlange(a.zeit_s.size() == anteile * punkte && a.druck.size() == anteile * punkte * baender,
             "Druck und Zeiten passen nicht zu den Plaetzen");
    verlange(teile > 0 && a.gang.size() % (baender * teile) == 0 &&
                 std::all_of(a.filter.begin(), a.filter.end(),
                             [&](Index f) {
                                 return f >= 0 && static_cast<std::size_t>(f) * baender * teile <
                                                      a.gang.size();
                             }),
             "Filter gibt es nicht");
    // Je Teilbaender-Paar zweier Anteile: 2 Re(A_i conj(A_j)) sinc(Breite (t_i - t_j)), dabei
    // A = Druck * Filter * exp(-2 pi j f t). Der Sinus der Differenz folgt aus sin und cos beider
    oneapi::tbb::parallel_for(std::size_t{0}, punkte, [&](std::size_t p) {
        std::vector<std::size_t> aktiv;
        std::vector<double> re, im, sinus, kosinus, zeit, summe;
        for (std::size_t b = 0; b < baender; ++b) {
            aktiv.clear();
            for (std::size_t i = 0; i < anteile; ++i) {
                if (a.druck[(i * punkte + p) * baender + b] != 0.0) {
                    aktiv.push_back(i);
                }
            }
            const std::size_t n = aktiv.size();
            const double je_s = kPi * a.teilbreite_hz[b];
            re.resize(n * teile);
            im.resize(n * teile);
            sinus.resize(n);
            kosinus.resize(n);
            zeit.resize(n);
            summe.resize(n);
            for (std::size_t i = 0; i < n; ++i) {
                const std::size_t nr = aktiv[i] * punkte + p;
                zeit[i] = a.zeit_s[nr] * je_s;
                sinus[i] = std::sin(zeit[i]);
                kosinus[i] = std::cos(zeit[i]);
                const std::complex<double> druck = a.druck[nr * baender + b];
                const auto gang = static_cast<std::size_t>(a.filter[aktiv[i]]);
                for (std::size_t t = 0; t < teile; ++t) {
                    const double phase = -2 * kPi * a.teilmitte_hz[b * teile + t] * a.zeit_s[nr];
                    const std::complex<double> wert =
                        druck * a.gang[(gang * baender + b) * teile + t] * std::polar(1.0, phase);
                    re[t * n + i] = wert.real();
                    im[t * n + i] = wert.imag();
                }
            }
            double ganz = 0;
            for (std::size_t i = 0; i < n; ++i) {
                double* __restrict s = summe.data();
                std::fill_n(s, i, 0.0);
                for (std::size_t t = 0; t < teile; ++t) {
                    const double* __restrict r = re.data() + t * n;
                    const double* __restrict m = im.data() + t * n;
                    const double ri = r[i], mi = m[i];
                    ganz += ri * ri + mi * mi;
                    for (std::size_t j = 0; j < i; ++j) {
                        s[j] += ri * r[j] + mi * m[j];
                    }
                }
                double kreuz = 0;
                for (std::size_t j = 0; j < i; ++j) {
                    const double x = zeit[i] - zeit[j];
                    const double sinc = std::abs(x) < 1e-4
                                            ? 1 - x * x / 6
                                            : (sinus[i] * kosinus[j] - kosinus[i] * sinus[j]) / x;
                    kreuz += s[j] * sinc;
                }
                ganz += 2 * kreuz;
            }
            energie[p * baender + b] += ganz / static_cast<double>(teile);
        }
    });
}

void spektrum_kohaerent(const Spektrumanteile& a, std::span<std::complex<double>> summe) {
    constexpr std::size_t kSpur = 8;     // Frequenzen, deren Zeiger zusammen weiterdrehen
    constexpr std::size_t kBlock = 1024;  // danach beginnen sie wieder mit dem genauen Winkel
    const std::size_t anteile = a.filter.size(), frequenzen = a.band.size();
    verlange(frequenzen > 0 && a.gewicht.size() == frequenzen && summe.size() % frequenzen == 0,
             "Felder der Frequenzen passen nicht");
    const std::size_t punkte = summe.size() / frequenzen;
    if (anteile * punkte == 0) {
        return;
    }
    verlange(a.zeit_s.size() == anteile * punkte && a.druck.size() % (anteile * punkte) == 0,
             "Druck und Zeiten passen nicht zu den Plaetzen");
    const std::size_t baender = a.druck.size() / (anteile * punkte);
    verlange(std::is_sorted(a.band.begin(), a.band.end()) && a.band.front() >= 0 &&
                 static_cast<std::size_t>(a.band.back()) + 1 < baender,
             "band muss aufsteigen und einen Nachbarn haben");
    verlange(std::is_sorted(a.filter.begin(), a.filter.end()) && a.filter.front() >= 0 &&
                 (static_cast<std::size_t>(a.filter.back()) + 1) * frequenzen <= a.gang.size(),
             "filter muss aufsteigen und in gang liegen");
    oneapi::tbb::parallel_for(std::size_t{0}, punkte, [&](std::size_t p) {
        std::vector<std::size_t> aktiv;
        for (std::size_t n = 0; n < anteile; ++n) {
            const auto ab = a.druck.begin() + static_cast<std::ptrdiff_t>((n * punkte + p) * baender);
            if (std::any_of(ab, ab + static_cast<std::ptrdiff_t>(baender),
                            [](const std::complex<double>& d) { return d != 0.0; })) {
                aktiv.push_back(n);
            }
        }
        std::array<double, kBlock + kSpur> re, im;
        const auto lege_ab = [&](std::size_t filter, std::size_t von, std::size_t bis) {
            const std::complex<double>* gang = a.gang.data() + filter * frequenzen;
            std::complex<double>* ziel = summe.data() + p * frequenzen;
            for (std::size_t k = von; k < bis; ++k) {
                const double r = re[k - von], i = im[k - von];
                ziel[k] += std::complex<double>(r * gang[k].real() - i * gang[k].imag(),
                                                r * gang[k].imag() + i * gang[k].real());
            }
        };
        for (std::size_t von = 0; von < frequenzen;) {
            // Ein Abschnitt liegt ganz zwischen zwei Baendern
            const auto band = static_cast<std::size_t>(a.band[von]);
            std::size_t bis = std::min(von + kBlock, frequenzen);
            bis = static_cast<std::size_t>(
                std::upper_bound(a.band.begin() + static_cast<std::ptrdiff_t>(von),
                                 a.band.begin() + static_cast<std::ptrdiff_t>(bis), a.band[von]) -
                a.band.begin());
            re.fill(0);
            im.fill(0);
            for (std::size_t nr = 0; nr < aktiv.size(); ++nr) {
                const std::size_t lage = aktiv[nr] * punkte + p;
                const std::complex<double> d0 = a.druck[lage * baender + band];
                const std::complex<double> dd = a.druck[lage * baender + band + 1] - d0;
                const double je_hz = -2 * kPi * a.zeit_s[lage];
                std::array<double, kSpur> zr, zi;
                for (std::size_t j = 0; j < kSpur; ++j) {
                    const double f = a.beginn_hz + static_cast<double>(von + j) * a.abstand_hz;
                    zr[j] = std::cos(je_hz * f);
                    zi[j] = std::sin(je_hz * f);
                }
                const double winkel = je_hz * a.abstand_hz * static_cast<double>(kSpur);
                const double dreh_r = std::cos(winkel), dreh_i = std::sin(winkel);
                const double r0 = d0.real(), i0 = d0.imag(), dr = dd.real(), di = dd.imag();
                std::size_t k = von;
                for (; k + kSpur <= bis; k += kSpur) {
                    const double* __restrict g = a.gewicht.data() + k;
                    double* __restrict sr = re.data() + (k - von);
                    double* __restrict si = im.data() + (k - von);
                    for (std::size_t j = 0; j < kSpur; ++j) {
                        const double ar = r0 + g[j] * dr, ai = i0 + g[j] * di;
                        sr[j] += ar * zr[j] - ai * zi[j];
                        si[j] += ar * zi[j] + ai * zr[j];
                        const double alt = zr[j];
                        zr[j] = alt * dreh_r - zi[j] * dreh_i;
                        zi[j] = alt * dreh_i + zi[j] * dreh_r;
                    }
                }
                for (std::size_t j = 0; k + j < bis; ++j) {
                    const double g = a.gewicht[k + j];
                    const double ar = r0 + g * dr, ai = i0 + g * di;
                    re[k + j - von] += ar * zr[j] - ai * zi[j];
                    im[k + j - von] += ar * zi[j] + ai * zr[j];
                }
                const auto filter = a.filter[aktiv[nr]];
                if (nr + 1 == aktiv.size() || a.filter[aktiv[nr + 1]] != filter) {
                    lege_ab(static_cast<std::size_t>(filter), von, bis);
                    re.fill(0);
                    im.fill(0);
                }
            }
            von = bis;
        }
    });
}

}  // namespace akufora
