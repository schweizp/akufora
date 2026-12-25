// SPDX-License-Identifier: GPL-3.0-or-later
// Python-Anbindung des Kerns als Modul raumakustik._kern. Punkte sind Felder der Form (N, 3).
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <optional>

#include "raumakustik/geometrie.hpp"
#include "raumakustik/raytracing.hpp"

namespace py = pybind11;
using raumakustik::Polygon;
using raumakustik::Raum;
using raumakustik::Vektor;

namespace {
using Punkte = py::array_t<double, py::array::c_style | py::array::forcecast>;
using Nummern = py::array_t<std::int64_t, py::array::c_style | py::array::forcecast>;
static_assert(sizeof(Vektor) == 3 * sizeof(double));

std::span<const Vektor> punkte(const Punkte& feld) {
    if (feld.ndim() != 2 || feld.shape(1) != 3) {
        throw py::value_error("Punkte brauchen die Form (N, 3)");
    }
    return {reinterpret_cast<const Vektor*>(feld.data()), static_cast<std::size_t>(feld.shape(0))};
}

using Felder = py::array_t<double, py::array::c_style | py::array::forcecast>;
using Arten = py::array_t<std::int16_t, py::array::c_style | py::array::forcecast>;
using Ziel = py::array_t<double, py::array::c_style>;  // nie umwandeln, sonst ginge es verloren

template <class T, int Flags>
std::span<const T> feld(const py::array_t<T, Flags>& f) {
    return {f.data(), static_cast<std::size_t>(f.size())};
}

std::span<double> ziel(Ziel& f) {
    return {f.mutable_data(), static_cast<std::size_t>(f.size())};
}

// numpy speichert bool als ein Byte
std::span<std::uint8_t> bytes(py::array_t<bool>& feld) {
    static_assert(sizeof(bool) == 1);
    return {reinterpret_cast<std::uint8_t*>(feld.mutable_data()),
            static_cast<std::size_t>(feld.size())};
}
}  // namespace

PYBIND11_MODULE(_kern, m) {
    m.doc() = "Rechenkern in C++: Geometrie, Strahl-Schnitte und Ray Tracing";
    py::class_<Raum>(m, "Raum")
        .def(py::init([](const std::vector<Punkte>& ecken) {
                 std::vector<Polygon> flaechen;
                 for (const Punkte& e : ecken) {
                     const auto p = punkte(e);
                     flaechen.emplace_back(std::vector<Vektor>(p.begin(), p.end()));
                 }
                 return Raum(std::move(flaechen));
             }),
             py::arg("ecken_m"))
        .def_property_readonly("volumen_m3", &Raum::volumen_m3)
        .def_property_readonly("flaechen_m2",
                               [](const Raum& r) {
                                   std::vector<double> werte;
                                   for (const Polygon& f : r.flaechen()) {
                                       werte.push_back(f.flaeche_m2());
                                   }
                                   return py::array_t<double>(py::cast(werte));
                               })
        .def_property_readonly("normalen",
                               [](const Raum& r) {
                                   py::array_t<double> werte(
                                       {static_cast<py::ssize_t>(r.flaechen().size()),
                                        py::ssize_t{3}});
                                   auto* ziel = reinterpret_cast<Vektor*>(werte.mutable_data());
                                   for (const Polygon& f : r.flaechen()) {
                                       *ziel++ = f.normale();
                                   }
                                   return werte;
                               })
        .def(
            "freie_sicht",
            [](const Raum& r, const Punkte& von, const Punkte& nach) {
                const auto a = punkte(von), b = punkte(nach);
                py::array_t<bool> ergebnis(static_cast<py::ssize_t>(a.size()));
                const auto ziel = bytes(ergebnis);
                {
                    py::gil_scoped_release frei;
                    r.freie_sicht(a, b, ziel);
                }
                return ergebnis;
            },
            py::arg("von_m"), py::arg("nach_m"))
        .def(
            "naechste_flaeche",
            [](const Raum& r, const Punkte& ort, const Punkte& richtung) {
                const auto a = punkte(ort), b = punkte(richtung);
                const auto anzahl = static_cast<py::ssize_t>(a.size());
                py::array_t<std::int64_t> flaeche(anzahl);
                py::array_t<double> weite(anzahl);
                {
                    const std::span<std::int64_t> f(flaeche.mutable_data(), a.size());
                    const std::span<double> w(weite.mutable_data(), a.size());
                    py::gil_scoped_release frei;
                    r.naechste_flaeche(a, b, f, w);
                }
                return py::make_tuple(flaeche, weite);
            },
            py::arg("ort_m"), py::arg("richtung"))
        .def(
            "enthaelt",
            [](const Raum& r, const Nummern& nummer, const Punkte& punkte_m) {
                const auto p = punkte(punkte_m);
                const std::span<const std::int64_t> nr(nummer.data(),
                                                       static_cast<std::size_t>(nummer.size()));
                py::array_t<bool> ergebnis(static_cast<py::ssize_t>(p.size()));
                const auto ziel = bytes(ergebnis);
                {
                    py::gil_scoped_release frei;
                    r.enthaelt(nr, p, ziel);
                }
                return ergebnis;
            },
            py::arg("nummer"), py::arg("punkte_m"))
        .def(
            "verfolge",
            [](const Raum& r, const Punkte& ort, const Punkte& richtung, const Felder& energie,
               const Felder& absorption, const Felder& streugrad,
               const std::optional<Felder>& gewichte, const Felder& daempfung,
               const Nummern& baender, const Punkte& punkte_m, Ziel kurve,
               std::optional<Ziel> seitlich, const std::optional<Punkte>& querachse,
               const Arten& pendel, double radius, double c, double start, double aufloesung,
               int spiegelordnung, int pendel_ab_ordnung, std::uint64_t startwert, int threads) {
                if (kurve.ndim() != 3 || kurve.shape(0) != punkte_m.shape(0)) {
                    throw py::value_error("kurve braucht die Form (Punkte, Schritte, Baender)");
                }
                raumakustik::Strahlauftrag a;
                a.ort_m = punkte(ort);
                a.richtung = punkte(richtung);
                a.energie = feld(energie);
                a.absorption = feld(absorption);
                a.streugrad = feld(streugrad);
                if (gewichte) {
                    a.gewichte = feld(*gewichte);
                }
                a.daempfung_db_m = feld(daempfung);
                a.baender = feld(baender);
                a.punkte_m = punkte(punkte_m);
                if (querachse) {
                    a.querachse = punkte(*querachse);
                }
                a.pendel = feld(pendel);
                a.radius_m = radius;
                a.schallgeschwindigkeit_m_s = c;
                a.start_s = start;
                a.aufloesung_s = aufloesung;
                a.spiegelordnung = spiegelordnung;
                a.pendel_ab_ordnung = pendel_ab_ordnung;
                a.startwert = startwert;
                a.threads = threads;
                raumakustik::Kurven k;
                k.energie = ziel(kurve);
                if (seitlich) {
                    k.seitlich = ziel(*seitlich);
                }
                k.schritte = kurve.shape(1);
                k.baender_gesamt = kurve.shape(2);
                py::gil_scoped_release frei;
                return raumakustik::verfolge(r, a, k);
            },
            "Addiert die Energie der Strahlen in kurve und seitlich; Rueckgabe: Zahl der verlorenen",
            py::kw_only(), py::arg("ort_m"), py::arg("richtung"), py::arg("energie"),
            py::arg("absorption"), py::arg("streugrad"), py::arg("gewichte"),
            py::arg("daempfung_db_m"), py::arg("baender"), py::arg("punkte_m"),
            py::arg("kurve").noconvert(), py::arg("seitlich").noconvert(), py::arg("querachse"),
            py::arg("pendel"), py::arg("radius_m"), py::arg("schallgeschwindigkeit_m_s"),
            py::arg("start_s"), py::arg("aufloesung_s"), py::arg("spiegelordnung"),
            py::arg("pendel_ab_ordnung"), py::arg("startwert"), py::arg("threads"));
}
