/**
 * @file test_coal.cpp
 * @brief Reglas de carbón en la demanda (0.5.1): Perú gaseado, Colombia por
 *        CO del escape y por vía (Art. 56), México NOM-032.
 */

#include <gtest/gtest.h>

#include "ventpy/governor.hpp"

using namespace ventpy;

namespace {
VentilationInput entrada(int workers, double altitud, double area = 0.0) {
    VentilationInput in;
    in.num_workers = workers;
    in.atmospheric.altitude_masl = altitud;
    in.face_area_m2 = area;
    return in;
}
}  // namespace

TEST(Carbon, PeruGaseadoDoblaElEscalado) {
    const VentilationGovernor g(RegulatoryConfig::peru_coal());
    auto in = entrada(10, 2000.0);
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_personnel_m3min, 63.0);
    in.ch4_percent = 0.5;   // «superior a 0,5 %»
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_personnel_m3min, 63.0);
    in.ch4_percent = 0.6;
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_personnel_m3min, 126.0);
}

TEST(Carbon, ColombiaFactorDieselPorCoDelEscape) {
    const VentilationGovernor g(RegulatoryConfig::colombia_coal());
    auto in = entrada(0, 1000.0);
    DieselFleet f;
    f.add_equipment("LHD", 100.0, 1.0, 1.0);
    in.diesel_fleet = f;
    in.diesel_exhaust_co_ppm = 800.0;
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_diesel_m3min, 400.0);
    in.diesel_exhaust_co_ppm = 1200.0;
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_diesel_m3min, 600.0);
}

TEST(Carbon, ColombiaVelocidadMinimaPorVia) {
    const VentilationGovernor g(RegulatoryConfig::colombia_coal());
    auto in = entrada(1, 1000.0, 10.0);
    in.coal_airway = CoalAirway::Trolley;
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_velocity_m3min, 600.0);
    in.coal_airway = CoalAirway::AuxDown;
    EXPECT_DOUBLE_EQ(g.calculate_total_demand(in).q_velocity_m3min, 120.0);
}

TEST(Carbon, MexicoNom032) {
    const VentilationGovernor g(RegulatoryConfig::mexico_coal());
    const auto r = g.calculate_total_demand(entrada(10, 1000.0, 10.0));
    EXPECT_DOUBLE_EQ(r.q_personnel_m3min, 30.0);
    EXPECT_DOUBLE_EQ(r.q_velocity_m3min, 300.0);
    EXPECT_EQ(max_air_velocity_mpm(RegulatoryStandard::NOM032_Mexico), 480.0);
}
