// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/raytracing.hpp"

#include <embree4/rtcore.h>
#include <oneapi/tbb/info.h>
#include <oneapi/tbb/parallel_pipeline.h>
#include <oneapi/tbb/task_arena.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <memory>
#include <numbers>
#include <stdexcept>
#include <vector>

namespace akufora {

namespace {

constexpr double kRestenergie = 1e-8;      // Strahl endet, wenn er in allen Baendern 80 dB verlor
constexpr int kPruefabstand = 8;           // Restenergie nur nach jeder achten Reflexion pruefen
constexpr int kAusserhalbMax = 1000;       // mehr Reflexionen ausserhalb eines Paars zaehlt niemand
constexpr std::size_t kStrahlenJeBlock = 64;

/// SplitMix64 (S. Vigna, gemeinfrei): kleiner Zustand, daher eine Folge je Strahl.
class Zufall {
public:
    Zufall(std::uint64_t startwert, std::uint64_t strahl)
        : zustand_(mische(startwert) ^ mische(~strahl)) {}

    /// Gleichverteilt in [0, 1).
    double operator()() {
        zustand_ += 0x9e3779b97f4a7c15u;
        return static_cast<double>(mische(zustand_) >> 11) * 0x1.0p-53;
    }

    /// Gleichverteilt auf der Einheitskugel.
    Vektor richtung() {
        const double z = 2 * (*this)() - 1;
        const double winkel = 2 * std::numbers::pi * (*this)();
        const double r = std::sqrt(std::max(0.0, 1 - z * z));
        return {r * std::cos(winkel), r * std::sin(winkel), z};
    }

private:
    static std::uint64_t mische(std::uint64_t z) {
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9u;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebu;
        return z ^ (z >> 31);
    }
    std::uint64_t zustand_;
};

/// Findet die Empfangskugeln, in deren Naehe ein Strahl vorbeikommt.
class Kugeln {
public:
    Kugeln(std::span<const Vektor> punkte, double radius) : punkte_(punkte), radius_(radius) {
        if (punkte.size() <= kOhneBaum) {
            return;
        }
        Vektor summe;
        for (const Vektor& p : punkte) {
            summe = summe + p;
        }
        mitte_ = (1.0 / static_cast<double>(punkte.size())) * summe;
        geraet_.reset(rtcNewDevice(nullptr));
        if (!geraet_) {
            throw std::runtime_error("Embree startet nicht");
        }
        RTCGeometry geometrie = rtcNewGeometry(geraet_.get(), RTC_GEOMETRY_TYPE_USER);
        rtcSetGeometryUserPrimitiveCount(geometrie, static_cast<unsigned>(punkte.size()));
        rtcSetGeometryUserData(geometrie, this);
        rtcSetGeometryBoundsFunction(geometrie, &Kugeln::grenzen, nullptr);
        rtcSetGeometryOccludedFunction(geometrie, &Kugeln::merke);
        rtcCommitGeometry(geometrie);
        szene_.reset(rtcNewScene(geraet_.get()));
        rtcSetSceneFlags(szene_.get(), RTC_SCENE_FLAG_ROBUST);
        rtcAttachGeometry(szene_.get(), geometrie);
        rtcReleaseGeometry(geometrie);
        rtcCommitScene(szene_.get());
        if (rtcGetDeviceError(geraet_.get()) != RTC_ERROR_NONE) {
            throw std::runtime_error("Embree meldet einen Fehler bei den Empfangskugeln");
        }
    }
    Kugeln(const Kugeln&) = delete;
    Kugeln& operator=(const Kugeln&) = delete;

    /// Nummern in gefunden, aufsteigend; darunter auch Kugeln, die der Strahl knapp verfehlt.
    void suche(const Vektor& ort, const Vektor& richtung, double weite,
               std::vector<unsigned>& gefunden) const {
        gefunden.clear();
        if (!szene_) {
            for (unsigned i = 0; i < punkte_.size(); ++i) {
                gefunden.push_back(i);
            }
            return;
        }
        Frage frage{{}, &gefunden};
        rtcInitRayQueryContext(&frage.kontext);
        RTCOccludedArguments argumente;
        rtcInitOccludedArguments(&argumente);
        argumente.context = &frage.kontext;
        argumente.flags = RTC_RAY_QUERY_FLAG_INCOHERENT;
        const Vektor lokal = ort - mitte_;
        RTCRay r{};
        r.org_x = static_cast<float>(lokal.x);
        r.org_y = static_cast<float>(lokal.y);
        r.org_z = static_cast<float>(lokal.z);
        r.dir_x = static_cast<float>(richtung.x);
        r.dir_y = static_cast<float>(richtung.y);
        r.dir_z = static_cast<float>(richtung.z);
        r.tfar = static_cast<float>(weite) + static_cast<float>(kZugabeM);
        r.mask = 0xffffffffu;
        rtcOccluded1(szene_.get(), &r, &argumente);
        std::sort(gefunden.begin(), gefunden.end());
    }

private:
    static constexpr std::size_t kOhneBaum = 8;
    static constexpr double kZugabeM = 1e-3;  // groesser als die Rundung von Embree
    struct Frage {
        RTCRayQueryContext kontext;
        std::vector<unsigned>* gefunden;
    };
    struct Freigabe {
        void operator()(RTCDevice g) const { rtcReleaseDevice(g); }
        void operator()(RTCScene s) const { rtcReleaseScene(s); }
    };

    static void grenzen(const RTCBoundsFunctionArguments* a) {
        const auto& ich = *static_cast<const Kugeln*>(a->geometryUserPtr);
        const Vektor p = ich.punkte_[a->primID] - ich.mitte_;
        const double r = ich.radius_ + kZugabeM;
        *a->bounds_o = {static_cast<float>(p.x - r), static_cast<float>(p.y - r),
                        static_cast<float>(p.z - r), 0.0f,
                        static_cast<float>(p.x + r), static_cast<float>(p.y + r),
                        static_cast<float>(p.z + r), 0.0f};
    }
    // Meldet nie einen Treffer, dadurch besucht Embree alle Kugeln am Weg
    static void merke(const RTCOccludedFunctionNArguments* a) {
        if (a->valid[0] != 0) {
            reinterpret_cast<const Frage*>(a->context)->gefunden->push_back(a->primID);
        }
    }

    std::span<const Vektor> punkte_;
    double radius_;
    Vektor mitte_;
    std::unique_ptr<RTCDeviceTy, Freigabe> geraet_;
    std::unique_ptr<RTCSceneTy, Freigabe> szene_;
};

/// Treffer eines Blocks, bis er mit dem Eintragen an der Reihe ist.
struct Block {
    struct Eintrag {
        std::size_t punkt;
        std::int64_t schritt;
        double quer;  // Faktor fuer den seitlichen Anteil
    };
    std::vector<Eintrag> eintraege;
    std::vector<double> energie;  // B Werte je Eintrag
    std::int64_t verloren = 0;
};

class Verfolger {
public:
    Verfolger(const Raum& raum, const Strahlauftrag& auftrag, const Kurven& kurven)
        : raum_(raum), a_(auftrag), k_(kurven), kugeln_(auftrag.punkte_m, auftrag.radius_m),
          baender_(auftrag.baender.size()),
          flaechen_(raum.flaechen().size()),
          paare_(flaechen_ ? auftrag.pendel.size() / flaechen_ : 0),
          max_weg_((static_cast<double>(kurven.schritte) * auftrag.aufloesung_s -
                    auftrag.start_s) * auftrag.schallgeschwindigkeit_m_s),
          volumen_(4.0 / 3 * std::numbers::pi * std::pow(auftrag.radius_m, 3)) {
        for (const double d : a_.daempfung_db_m) {
            abnahme_.push_back(-d * std::numbers::ln10 / 10);
        }
    }

    Block rechne(std::size_t von, std::size_t bis) const {
        Block block;
        std::vector<unsigned> gefunden;
        std::vector<double> energie(baender_);
        std::vector<int> ausserhalb(paare_);
        for (std::size_t i = von; i < bis; ++i) {
            verfolge(i, block, gefunden, energie, ausserhalb);
        }
        return block;
    }

    void trage_ein(const Block& block) const {
        const double* werte = block.energie.data();
        for (const Block::Eintrag& e : block.eintraege) {
            const auto zeile = (static_cast<std::int64_t>(e.punkt) * k_.schritte + e.schritt) *
                               k_.baender_gesamt;
            double* ziel = k_.energie.data() + zeile;
            for (std::size_t b = 0; b < baender_; ++b) {
                ziel[a_.baender[b]] += werte[b];
            }
            if (!k_.seitlich.empty()) {
                ziel = k_.seitlich.data() + zeile;
                for (std::size_t b = 0; b < baender_; ++b) {
                    ziel[a_.baender[b]] += werte[b] * e.quer;
                }
            }
            werte += baender_;
        }
    }

private:
    void verfolge(std::size_t nummer, Block& block, std::vector<unsigned>& gefunden,
                  std::vector<double>& energie, std::vector<int>& ausserhalb) const {
        Zufall zufall(a_.startwert, nummer);
        Vektor ort = a_.ort_m[nummer], richtung = a_.richtung[nummer];
        const double* anfang = a_.energie.data() + nummer * baender_;
        std::copy_n(anfang, baender_, energie.begin());
        std::fill(ausserhalb.begin(), ausserhalb.end(), 0);
        double weg = 0;
        int spiegelungen = 0;  // -1, sobald einmal gestreut wurde
        for (std::int64_t reflexionen = 1;; ++reflexionen) {
            const Treffer treffer = raum_.naechste_flaeche(ort, richtung);
            if (zaehlt(spiegelungen, ausserhalb)) {
                kugeln_.suche(ort, richtung, treffer.weite_m, gefunden);
                for (const unsigned punkt : gefunden) {
                    empfange(punkt, ort, richtung, treffer.weite_m, weg, energie, block);
                }
            }
            if (treffer.flaeche < 0) {
                ++block.verloren;
                return;
            }

            const auto nr = static_cast<std::size_t>(treffer.flaeche);
            const Vektor& normale = raum_.flaechen()[nr].normale();
            ort = ort + treffer.weite_m * richtung;
            weg += treffer.weite_m;
            const bool diffus = zufall() < a_.streugrad[nr];
            const double* alpha = a_.absorption.data() + nr * baender_;
            for (std::size_t b = 0; b < baender_; ++b) {
                energie[b] *= 1 - alpha[b];
            }
            if (!a_.gewichte.empty()) {
                const double* gewicht =
                    a_.gewichte.data() + ((diffus ? flaechen_ : 0) + nr) * baender_;
                for (std::size_t b = 0; b < baender_; ++b) {
                    energie[b] *= gewicht[b];
                }
            }
            if (diffus) {  // nach Lambert: Normale plus Punkt auf der Einheitskugel
                do {
                    richtung = normale + zufall.richtung();
                } while (betrag(richtung) < 1e-9);
                spiegelungen = -1;
            } else {
                richtung = richtung - (2 * skalar(richtung, normale)) * normale;
                spiegelungen = spiegelungen < 0 ? -1 : spiegelungen + 1;
            }
            richtung = (1 / betrag(richtung)) * richtung;
            for (std::size_t p = 0; p < paare_; ++p) {
                ausserhalb[p] =
                    std::min(ausserhalb[p] + a_.pendel[p * flaechen_ + nr], kAusserhalbMax);
            }
            if (weg >= max_weg_ || (reflexionen % kPruefabstand == 0 && leise(anfang, energie, weg))) {
                return;
            }
        }
    }

    /// Ob der Weg nicht schon aus Spiegelquellen oder Pendelwegen kommt.
    bool zaehlt(int spiegelungen, const std::vector<int>& ausserhalb) const {
        if (spiegelungen >= 0 && spiegelungen <= a_.spiegelordnung) {
            return false;
        }
        return paare_ == 0 || spiegelungen < a_.pendel_ab_ordnung ||
               *std::min_element(ausserhalb.begin(), ausserhalb.end()) > 1;
    }

    void empfange(unsigned punkt, const Vektor& ort, const Vektor& richtung, double weite,
                  double weg, const std::vector<double>& energie, Block& block) const {
        const Vektor her = a_.punkte_m[punkt] - ort;
        const double mitte = skalar(her, richtung);
        const double halb2 = a_.radius_m * a_.radius_m - (skalar(her, her) - mitte * mitte);
        if (halb2 <= 0) {
            return;
        }
        const double halb = std::sqrt(halb2);
        const double von = std::max(mitte - halb, 0.0), bis = std::min(mitte + halb, weite);
        const double gesamt = weg + (von + bis) / 2;
        if (!(bis > von) || gesamt >= max_weg_) {
            return;
        }
        const double zeit = a_.start_s + gesamt / a_.schallgeschwindigkeit_m_s;
        const auto schritt = std::min(static_cast<std::int64_t>(zeit / a_.aufloesung_s),
                                      k_.schritte - 1);
        double quer = 0;
        if (!a_.querachse.empty()) {
            quer = skalar(richtung, a_.querachse[punkt]);
        }
        block.eintraege.push_back({punkt, schritt, quer * quer});
        const double anteil = (bis - von) / volumen_;
        for (std::size_t b = 0; b < baender_; ++b) {
            block.energie.push_back(energie[b] * anteil * std::exp(abnahme_[b] * gesamt));
        }
    }

    bool leise(const double* anfang, const std::vector<double>& energie, double weg) const {
        for (std::size_t b = 0; b < baender_; ++b) {
            if (energie[b] * std::exp(abnahme_[b] * weg) > anfang[b] * kRestenergie) {
                return false;
            }
        }
        return true;
    }

    const Raum& raum_;
    const Strahlauftrag& a_;
    const Kurven& k_;
    Kugeln kugeln_;
    std::size_t baender_, flaechen_, paare_;
    double max_weg_, volumen_;
    std::vector<double> abnahme_;  // je Band und Meter, Exponent zur Basis e
};

void pruefe(const Raum& raum, const Strahlauftrag& a, const Kurven& k) {
    const std::size_t n = a.ort_m.size(), b = a.baender.size(), p = a.punkte_m.size();
    const std::size_t f = raum.flaechen().size();
    const auto verlange = [](bool ok, const char* was) {
        if (!ok) {
            throw std::invalid_argument(was);
        }
    };
    verlange(k.schritte > 0 && k.baender_gesamt > 0, "Kurven brauchen Zeitschritte und Baender");
    const auto groesse = p * static_cast<std::size_t>(k.schritte * k.baender_gesamt);
    verlange(a.richtung.size() == n && a.energie.size() == n * b, "Felder der Strahlen passen nicht");
    verlange(a.absorption.size() == f * b && a.streugrad.size() == f &&
                 (a.gewichte.empty() || a.gewichte.size() == 2 * f * b) &&
                 a.pendel.size() % f == 0,
             "Felder der Flaechen passen nicht");
    verlange(a.daempfung_db_m.size() == b, "Daempfung passt nicht zu den Baendern");
    verlange(k.energie.size() == groesse, "Kurven passen nicht zu den Hoerplaetzen");
    verlange(a.querachse.empty() == k.seitlich.empty() &&
                 (a.querachse.empty() || (a.querachse.size() == p && k.seitlich.size() == groesse)),
             "Querachse und seitliche Kurven gehoeren zusammen");
    verlange(std::all_of(a.baender.begin(), a.baender.end(),
                         [&](std::int64_t x) { return x >= 0 && x < k.baender_gesamt; }),
             "Band gibt es nicht");
    verlange(a.radius_m > 0 && a.aufloesung_s > 0 && a.schallgeschwindigkeit_m_s > 0 &&
                 a.start_s >= 0 && a.threads >= 0,
             "Radius, Aufloesung und Schallgeschwindigkeit muessen groesser 0 sein");
}

}  // namespace

std::int64_t verfolge(const Raum& raum, const Strahlauftrag& auftrag, const Kurven& kurven) {
    pruefe(raum, auftrag, kurven);
    const Verfolger verfolger(raum, auftrag, kurven);
    const int threads =
        auftrag.threads > 0 ? auftrag.threads : oneapi::tbb::info::default_concurrency();
    std::int64_t verloren = 0;
    std::size_t naechster = 0;
    std::size_t fertig = 0;
    const std::size_t anzahl = auftrag.ort_m.size();
    using oneapi::tbb::filter_mode;
    using oneapi::tbb::make_filter;
    // Rechnen gleichzeitig, eintragen der Reihe nach. Die Zahl der offenen Bloecke ist begrenzt,
    // damit wartende Treffer nicht den Speicher fuellen
    oneapi::tbb::task_arena(threads).execute([&] {
        oneapi::tbb::parallel_pipeline(
            2 * static_cast<std::size_t>(threads),
            make_filter<void, std::size_t>(filter_mode::serial_in_order,
                                           [&](oneapi::tbb::flow_control& fluss) -> std::size_t {
                                               const std::size_t von = naechster;
                                               if (von >= anzahl) {
                                                   fluss.stop();
                                                   return 0;
                                               }
                                               naechster += kStrahlenJeBlock;
                                               return von;
                                           }) &
                make_filter<std::size_t, std::shared_ptr<Block>>(
                    filter_mode::parallel,
                    [&](std::size_t von) {
                        return std::make_shared<Block>(
                            verfolger.rechne(von, std::min(von + kStrahlenJeBlock, anzahl)));
                    }) &
                make_filter<std::shared_ptr<Block>, void>(
                    filter_mode::serial_in_order, [&](const std::shared_ptr<Block>& block) {
                        verfolger.trage_ein(*block);
                        verloren += block->verloren;
                        fertig = std::min(fertig + kStrahlenJeBlock, anzahl);
                        if (auftrag.fortschritt) {
                            auftrag.fortschritt(static_cast<std::int64_t>(fertig));
                        }
                    }));
    });
    return verloren;
}

}  // namespace akufora
