// SPDX-License-Identifier: GPL-3.0-or-later
#include "raumakustik/geometrie.hpp"

#include <embree4/rtcore.h>
#include <oneapi/tbb/blocked_range.h>
#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <array>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

namespace raumakustik {

namespace {
constexpr std::size_t kStrahlenJeBlock = 256;
constexpr float kUnendlich = std::numeric_limits<float>::infinity();
}  // namespace

Polygon::Polygon(std::vector<Vektor> ecken_m) : ecken_(std::move(ecken_m)) {
    const std::size_t n = ecken_.size();
    if (n < 3) {
        throw std::invalid_argument("Polygon braucht mindestens 3 Eckpunkte");
    }
    // Doppelter Flaechenvektor (Newell), gilt auch fuer konkave Polygone
    Vektor summe;
    for (std::size_t i = 0; i < n; ++i) {
        summe = summe + kreuz(ecken_[i] - ecken_[0], ecken_[(i + 1) % n] - ecken_[0]);
    }
    const double laenge = betrag(summe);
    if (!(laenge >= 1e-9)) {
        throw std::invalid_argument("Polygon hat keine Flaeche");
    }
    normale_ = {summe.x / laenge, summe.y / laenge, summe.z / laenge};
    flaeche_m2_ = laenge / 2;
    versatz_m_ = skalar(normale_, ecken_[0]);
    for (const Vektor& ecke : ecken_) {
        if (std::abs(skalar(ecke - ecken_[0], normale_)) > kEbenheitM) {
            throw std::invalid_argument("Polygon ist nicht eben");
        }
    }

    int achse = 0;
    for (int i = 1; i < 3; ++i) {
        if (std::abs(normale_[i]) < std::abs(normale_[achse])) {
            achse = i;
        }
    }
    const Vektor quer = kreuz(normale_, {achse == 0 ? 1.0 : 0.0, achse == 1 ? 1.0 : 0.0,
                                         achse == 2 ? 1.0 : 0.0});
    const double q = betrag(quer);
    u_ = {quer.x / q, quer.y / q, quer.z / q};
    v_ = kreuz(normale_, u_);

    kanten_.reserve(n);
    for (std::size_t i = 0; i < n; ++i) {
        const Vektor a = ecken_[i] - ecken_[0], b = ecken_[(i + 1) % n] - ecken_[0];
        const double u = skalar(a, u_), v = skalar(a, v_);
        const double du = skalar(b, u_) - u, dv = skalar(b, v_) - v;
        kanten_.push_back({u, v, du, dv, std::min(v, v + dv) - 2 * kEpsRandM,
                           std::max(v, v + dv) + 2 * kEpsRandM});
    }
}

bool Polygon::enthaelt(const Vektor& punkt) const {
    const Vektor lokal = punkt - ecken_[0];
    const double u = skalar(lokal, u_), v = skalar(lokal, v_);
    bool innen = false;
    for (const Kante& k : kanten_) {
        if (v < k.unten || v > k.oben) {
            continue;
        }
        const double ru = u - k.u, rv = v - k.v;
        // Gerade-Ungerade-Regel: Strahl in Richtung u schneidet die Kante
        if ((rv < 0) != (rv < k.dv) && ((k.du * rv - k.dv * ru > 0) == (k.dv > 0))) {
            innen = !innen;
        }
        const double laenge2 = std::max(k.du * k.du + k.dv * k.dv, 1e-30);
        const double t = std::clamp((ru * k.du + rv * k.dv) / laenge2, 0.0, 1.0);
        const double au = ru - t * k.du, av = rv - t * k.dv;
        if (std::sqrt(au * au + av * av) <= kEpsRandM) {
            return true;
        }
    }
    return innen;
}

double Polygon::entfernung_m(const Vektor& punkt) const {
    const Vektor lokal = punkt - ecken_[0];
    const double u = skalar(lokal, u_), v = skalar(lokal, v_);
    bool innen = false;
    double rand2 = std::numeric_limits<double>::infinity();
    for (const Kante& k : kanten_) {
        const double ru = u - k.u, rv = v - k.v;
        if ((rv < 0) != (rv < k.dv) && ((k.du * rv - k.dv * ru > 0) == (k.dv > 0))) {
            innen = !innen;
        }
        const double laenge2 = std::max(k.du * k.du + k.dv * k.dv, 1e-30);
        const double t = std::clamp((ru * k.du + rv * k.dv) / laenge2, 0.0, 1.0);
        const double au = ru - t * k.du, av = rv - t * k.dv;
        rand2 = std::min(rand2, au * au + av * av);
    }
    const double ebene = abstand_m(punkt);
    return innen ? std::abs(ebene) : std::sqrt(ebene * ebene + rand2);
}

// Embree rechnet mit einfacher Genauigkeit. Es sucht deshalb nur die Flaechen, deren Huellquader
// der Strahl trifft; den Schnitt selbst rechnen die Rueckrufe mit doppelter. Die Zugabe der Quader
// (2 mm) ist viel groesser als der Rundungsfehler. Der liegt bei Orten nahe am Ursprung unter
// 0,1 mm, darum sind alle Orte auf die Mitte des Raums bezogen.
struct Raum::Inneres {
    std::vector<Polygon> flaechen;
    std::vector<std::array<Vektor, 2>> quader;  // unten und oben, mit Zugabe
    Vektor mitte;
    RTCDevice geraet = nullptr;
    RTCScene szene = nullptr;

    struct Sichtfrage {
        RTCRayQueryContext kontext;
        Vektor von, nach;
    };
    struct Trefferfrage {
        RTCRayQueryContext kontext;
        Vektor ort, richtung;
        double weite;
        std::int64_t flaeche;
        bool vorne;
    };

    explicit Inneres(std::vector<Polygon> polygone) : flaechen(std::move(polygone)) {
        if (flaechen.empty()) {
            throw std::invalid_argument("Raum braucht mindestens eine Flaeche");
        }
        constexpr double weit = std::numeric_limits<double>::infinity();
        Vektor unten{weit, weit, weit}, oben{-weit, -weit, -weit};
        const auto erweitere = [](Vektor& u, Vektor& o, const Vektor& p) {
            u = {std::min(u.x, p.x), std::min(u.y, p.y), std::min(u.z, p.z)};
            o = {std::max(o.x, p.x), std::max(o.y, p.y), std::max(o.z, p.z)};
        };
        for (const Polygon& f : flaechen) {
            Vektor u{weit, weit, weit}, o{-weit, -weit, -weit};
            for (const Vektor& ecke : f.ecken_m()) {
                erweitere(u, o, ecke);
            }
            const Vektor zugabe{2 * kEbenheitM, 2 * kEbenheitM, 2 * kEbenheitM};
            quader.push_back({u - zugabe, o + zugabe});
            erweitere(unten, oben, u);
            erweitere(unten, oben, o);
        }
        mitte = 0.5 * (unten + oben);

        geraet = rtcNewDevice(nullptr);
        if (geraet == nullptr) {
            throw std::runtime_error("Embree startet nicht, Fehler " +
                                     std::to_string(static_cast<int>(rtcGetDeviceError(nullptr))));
        }
        RTCGeometry geometrie = rtcNewGeometry(geraet, RTC_GEOMETRY_TYPE_USER);
        rtcSetGeometryUserPrimitiveCount(geometrie, static_cast<unsigned>(flaechen.size()));
        rtcSetGeometryUserData(geometrie, this);
        rtcSetGeometryBoundsFunction(geometrie, &Inneres::grenzen, nullptr);
        rtcSetGeometryOccludedFunction(geometrie, &Inneres::sperrt);
        rtcSetGeometryIntersectFunction(geometrie, &Inneres::trifft);
        rtcCommitGeometry(geometrie);
        szene = rtcNewScene(geraet);
        rtcSetSceneFlags(szene, RTC_SCENE_FLAG_ROBUST);
        rtcAttachGeometry(szene, geometrie);
        rtcReleaseGeometry(geometrie);
        rtcCommitScene(szene);
        if (const RTCError fehler = rtcGetDeviceError(geraet); fehler != RTC_ERROR_NONE) {
            rtcReleaseScene(szene);
            rtcReleaseDevice(geraet);
            throw std::runtime_error("Embree meldet Fehler " +
                                     std::to_string(static_cast<int>(fehler)));
        }
    }
    ~Inneres() {
        rtcReleaseScene(szene);
        rtcReleaseDevice(geraet);
    }
    Inneres(const Inneres&) = delete;
    Inneres& operator=(const Inneres&) = delete;

    static void grenzen(const RTCBoundsFunctionArguments* a) {
        const auto& ich = *static_cast<const Inneres*>(a->geometryUserPtr);
        const auto& [u, o] = ich.quader[a->primID];
        const Vektor unten = u - ich.mitte, oben = o - ich.mitte;
        a->bounds_o->lower_x = std::nextafter(static_cast<float>(unten.x), -kUnendlich);
        a->bounds_o->lower_y = std::nextafter(static_cast<float>(unten.y), -kUnendlich);
        a->bounds_o->lower_z = std::nextafter(static_cast<float>(unten.z), -kUnendlich);
        a->bounds_o->upper_x = std::nextafter(static_cast<float>(oben.x), kUnendlich);
        a->bounds_o->upper_y = std::nextafter(static_cast<float>(oben.y), kUnendlich);
        a->bounds_o->upper_z = std::nextafter(static_cast<float>(oben.z), kUnendlich);
    }

    // Einzelne Strahlen (N = 1), siehe rtcOccluded1 und rtcIntersect1
    static void sperrt(const RTCOccludedFunctionNArguments* a) {
        if (a->valid[0] == 0) {
            return;
        }
        const auto& f = static_cast<const Inneres*>(a->geometryUserPtr)->flaechen[a->primID];
        const auto& frage = *reinterpret_cast<const Sichtfrage*>(a->context);
        const double d_von = f.abstand_m(frage.von), d_nach = f.abstand_m(frage.nach);
        if (!((d_von > kEpsEbeneM && d_nach < -kEpsEbeneM) ||
              (d_von < -kEpsEbeneM && d_nach > kEpsEbeneM))) {
            return;
        }
        const double t = d_von / (d_von - d_nach);
        if (f.enthaelt(frage.von + t * (frage.nach - frage.von))) {
            reinterpret_cast<RTCRay*>(a->ray)->tfar = -kUnendlich;
        }
    }

    static void trifft(const RTCIntersectFunctionNArguments* a) {
        if (a->valid[0] == 0) {
            return;
        }
        const auto& ich = *static_cast<const Inneres*>(a->geometryUserPtr);
        const Polygon& f = ich.flaechen[a->primID];
        auto& frage = *reinterpret_cast<Trefferfrage*>(a->context);
        const double abstand = f.abstand_m(frage.ort);
        const double steigung = skalar(frage.richtung, f.normale());
        const bool vorne = steigung < 0 && abstand > -kEpsEbeneM;
        if (!vorne && !(steigung > 0 && abstand < -kEpsEbeneM)) {
            return;
        }
        // Bei deckungsgleichen Flaechen gewinnt durch den Zuschlag die Vorderseite
        const double t = vorne ? std::max(abstand, 0.0) / -steigung
                               : -abstand / steigung + kEpsEbeneM;
        const auto nr = static_cast<std::int64_t>(a->primID);
        if (t > frage.weite || (t == frage.weite && nr > frage.flaeche)) {
            return;
        }
        const Vektor p = frage.ort + t * frage.richtung;
        const auto& [u, o] = ich.quader[a->primID];
        if (p.x < u.x || p.y < u.y || p.z < u.z || p.x > o.x || p.y > o.y || p.z > o.z ||
            !f.enthaelt(p)) {
            return;
        }
        frage.weite = t;
        frage.flaeche = nr;
        frage.vorne = vorne;
        // Etwas Spielraum, damit gleich weite Flaechen noch verglichen werden
        auto* strahl = reinterpret_cast<RTCRayHit*>(a->rayhit);
        strahl->ray.tfar = std::min(strahl->ray.tfar, static_cast<float>(t * (1 + 1e-6) + 1e-3));
        strahl->hit.geomID = a->geomID;
        strahl->hit.primID = a->primID;
    }

    RTCRay strahl(const Vektor& ort, const Vektor& richtung, float weite) const {
        const Vektor lokal = ort - mitte;
        RTCRay r{};
        r.org_x = static_cast<float>(lokal.x);
        r.org_y = static_cast<float>(lokal.y);
        r.org_z = static_cast<float>(lokal.z);
        r.dir_x = static_cast<float>(richtung.x);
        r.dir_y = static_cast<float>(richtung.y);
        r.dir_z = static_cast<float>(richtung.z);
        r.tfar = weite;
        r.mask = 0xffffffffu;
        return r;
    }
};

Raum::Raum(std::vector<Polygon> flaechen)
    : inneres_(std::make_unique<Inneres>(std::move(flaechen))) {}
Raum::~Raum() = default;
Raum::Raum(Raum&&) noexcept = default;
Raum& Raum::operator=(Raum&&) noexcept = default;

const std::vector<Polygon>& Raum::flaechen() const { return inneres_->flaechen; }

double Raum::volumen_m3() const {
    const Vektor ursprung = flaechen()[0].ecken_m()[0];
    double summe = 0.0;
    for (const Polygon& f : flaechen()) {
        summe += f.flaeche_m2() * skalar(f.normale(), f.ecken_m()[0] - ursprung);
    }
    return -summe / 3;
}

bool Raum::freie_sicht(const Vektor& von, const Vektor& nach) const {
    if (von == nach) {
        return true;
    }
    Inneres::Sichtfrage frage{{}, von, nach};
    rtcInitRayQueryContext(&frage.kontext);
    RTCOccludedArguments argumente;
    rtcInitOccludedArguments(&argumente);
    argumente.context = &frage.kontext;
    argumente.flags = RTC_RAY_QUERY_FLAG_INCOHERENT;
    RTCRay strahl = inneres_->strahl(von, nach - von, 1.0f);
    rtcOccluded1(inneres_->szene, &strahl, &argumente);
    return strahl.tfar >= 0;
}

Treffer Raum::naechste_flaeche(const Vektor& ort, const Vektor& richtung) const {
    Inneres::Trefferfrage frage{
        {}, ort, richtung, std::numeric_limits<double>::infinity(), -1, false};
    rtcInitRayQueryContext(&frage.kontext);
    RTCIntersectArguments argumente;
    rtcInitIntersectArguments(&argumente);
    argumente.context = &frage.kontext;
    argumente.flags = RTC_RAY_QUERY_FLAG_INCOHERENT;
    RTCRayHit strahl{};
    strahl.ray = inneres_->strahl(ort, richtung, kUnendlich);
    strahl.hit.geomID = RTC_INVALID_GEOMETRY_ID;
    rtcIntersect1(inneres_->szene, &strahl, &argumente);
    return {frage.vorne ? frage.flaeche : -1, frage.weite};
}

namespace {
template <class Aufgabe>
void parallel(std::size_t anzahl, const Aufgabe& aufgabe) {
    oneapi::tbb::parallel_for(oneapi::tbb::blocked_range<std::size_t>(0, anzahl, kStrahlenJeBlock),
                              [&](const oneapi::tbb::blocked_range<std::size_t>& teil) {
                                  for (std::size_t i = teil.begin(); i < teil.end(); ++i) {
                                      aufgabe(i);
                                  }
                              });
}

void gleich_lang(std::size_t a, std::size_t b, std::size_t c) {
    if (a != b || a != c) {
        throw std::invalid_argument("Felder sind verschieden lang");
    }
}
}  // namespace

void Raum::freie_sicht(std::span<const Vektor> von, std::span<const Vektor> nach,
                       std::span<std::uint8_t> ergebnis) const {
    gleich_lang(von.size(), nach.size(), ergebnis.size());
    parallel(von.size(), [&](std::size_t i) { ergebnis[i] = freie_sicht(von[i], nach[i]); });
}

void Raum::naechste_flaeche(std::span<const Vektor> ort, std::span<const Vektor> richtung,
                            std::span<std::int64_t> flaeche, std::span<double> weite_m) const {
    gleich_lang(ort.size(), richtung.size(), flaeche.size());
    gleich_lang(ort.size(), richtung.size(), weite_m.size());
    parallel(ort.size(), [&](std::size_t i) {
        const Treffer t = naechste_flaeche(ort[i], richtung[i]);
        flaeche[i] = t.flaeche;
        weite_m[i] = t.weite_m;
    });
}

void Raum::enthaelt(std::span<const std::int64_t> flaeche, std::span<const Vektor> punkte,
                    std::span<std::uint8_t> ergebnis) const {
    gleich_lang(flaeche.size(), punkte.size(), ergebnis.size());
    const auto anzahl = static_cast<std::int64_t>(flaechen().size());
    if (std::any_of(flaeche.begin(), flaeche.end(),
                    [&](std::int64_t nr) { return nr < 0 || nr >= anzahl; })) {
        throw std::out_of_range("Flaeche gibt es nicht");
    }
    parallel(flaeche.size(), [&](std::size_t i) {
        ergebnis[i] = flaechen()[static_cast<std::size_t>(flaeche[i])].enthaelt(punkte[i]);
    });
}

}  // namespace raumakustik
