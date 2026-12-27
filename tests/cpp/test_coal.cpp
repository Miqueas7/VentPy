/**
 * @file test_coal.cpp
 * @brief Reglas de carbón en la demanda (0.5.1): Perú gaseado, Colombia por
 *        CO del escape y por vía (Art. 56), México NOM-032.
 */

#include <gtest/gtest.h>

#include <string>

#include "ventpy/gas_limits.hpp"
#include "ventpy/governor.hpp"
#include "ventpy/methane.hpp"
#include "ventpy/regulations.hpp"

using namespace ventpy;

namespace {
VentilationInput entrada(int workers, double altitud, double area = 0.0) {
    VentilationInput in;
    in.num_workers = workers;
    in.atmospheric.altitude_masl = altitud;
    in.face_area_m2 = area;
    return in;
}

VentilationInput con_flota_y_co(double co_ppm) {
    auto in = entrada(0, 1000.0);
    DieselFleet f;
    f.add_equipment("LHD", 100.0, 1.0, 1.0);
    in.diesel_fleet = f;
    in.diesel_exhaust_co_ppm = co_ppm;
    return in;
}

bool avisa(const VentilationDemandResult& r, const std::string& texto) {
    for (const auto& w : r.warnings)
        if (w.find(texto) != std::string::npos) return true;
    return false;
}
}  // namespace

TEST(Carbon, PeruGaseadoDoblaElEscalado) {
    const VentilationGovernor g(RegulatoryConfig::peru_coal());
    auto in = entrada(10, 2000.0);
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_personnel_m3min, 63.0);
    in.ch4_percent = 0.5;   // «superior a 0,5 %»
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_personnel_m3min, 63.0);
    in.ch4_percent = 0.6;
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_personnel_m3min, 126.0);
}

TEST(Carbon, ColombiaFactorDieselPorCoDelEscape) {
    const VentilationGovernor g(RegulatoryConfig::colombia_coal());
    auto in = entrada(0, 1000.0);
    DieselFleet f;
    f.add_equipment("LHD", 100.0, 1.0, 1.0);
    in.diesel_fleet = f;
    in.diesel_exhaust_co_ppm = 800.0;
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_diesel_m3min, 400.0);
    in.diesel_exhaust_co_ppm = 1200.0;
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_diesel_m3min, 600.0);
}

// El Art. 54 es del capítulo general: rige también con el preset colombia.
TEST(Carbon, ColombiaGeneralTambienUsaElCoDelEscape) {
    const VentilationGovernor g(RegulatoryConfig::colombia());
    const auto r = g.calculateTotalDemand(con_flota_y_co(800.0));
    EXPECT_DOUBLE_EQ(r.q_diesel_m3min, 400.0);
    EXPECT_FALSE(avisa(r, "ignored"));
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(con_flota_y_co(1500.0)).q_diesel_m3min, 600.0);
}

TEST(Carbon, CoDelEscapeFueraDeColombiaSeIgnora) {
    const VentilationGovernor g(RegulatoryConfig::peru());
    const auto r = g.calculateTotalDemand(con_flota_y_co(800.0));
    EXPECT_TRUE(avisa(r, "ignored"));
    auto sin_co = con_flota_y_co(0.0);
    sin_co.diesel_exhaust_co_ppm.reset();
    EXPECT_DOUBLE_EQ(r.q_diesel_m3min, g.calculateTotalDemand(sin_co).q_diesel_m3min);
}

TEST(Carbon, MetanoNom032UnaSolaCitaEnFrentes) {
    const std::string cita =
        "NOM-032-STPS-2008, numerales 8.1.4 and 8.1.10.1 c) (1.0% at the faces)";
    EXPECT_EQ(MethaneCalculator::limit(MethaneSite::Face, RegulatoryConfig::mexico_coal()).second,
              cita);
    EXPECT_EQ(MethaneCalculator::limit(MethaneSite::Face, RegulatoryConfig::mexico()).second,
              cita);
    const auto& ch4 = lmp_for(RegulatoryStandard::NOM032_Mexico, GasType::CH4);
    EXPECT_NE(ch4.regulation_ref.find("numerales 8.1.4 and 8.1.10.1 c)"), std::string::npos);
    EXPECT_EQ(ch4.regulation_ref.find("8.1.10.3"), std::string::npos);
}

TEST(Carbon, ChilePequenaMineriaCitaElArt627EnVelocidad) {
    const auto cita = regulation_reference(RegulatoryTopic::AirVelocityLimits,
                                           RegulatoryConfig::chile_small_mining());
    EXPECT_NE(cita.find("DS 132, Art. 627"), std::string::npos);
    EXPECT_EQ(cita.find("Art. 138"), std::string::npos);
    EXPECT_NE(cita.find("15 and 150 m/min"), std::string::npos);
}

TEST(Carbon, ColombiaVelocidadMinimaPorVia) {
    const VentilationGovernor g(RegulatoryConfig::colombia_coal());
    auto in = entrada(1, 1000.0, 10.0);
    in.coal_airway = CoalAirway::Trolley;
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_velocity_m3min, 600.0);
    in.coal_airway = CoalAirway::AuxDown;
    EXPECT_DOUBLE_EQ(g.calculateTotalDemand(in).q_velocity_m3min, 120.0);
}

// DS 132, Título V: no fija caudales ni velocidades propios (Art. 266 remite al resto
// del reglamento); el preset chile_coal solo marca la mina como de carbón.
TEST(Carbon, ChileCarbonPreset) {
    const auto c = RegulatoryConfig::chile_coal();
    const auto g = RegulatoryConfig::chile();
    EXPECT_TRUE(c.coal());
    EXPECT_FALSE(c.small_mining());
    EXPECT_EQ(c.standard(), RegulatoryStandard::DS132_Chile);
    EXPECT_DOUBLE_EQ(c.min_flow_per_person(), g.min_flow_per_person());
    EXPECT_DOUBLE_EQ(c.flow_above_threshold_3(), g.flow_above_threshold_3());
    EXPECT_DOUBLE_EQ(c.diesel_hp_factor(), g.diesel_hp_factor());
    for (auto t : {RegulatoryTopic::PersonnelFlow, RegulatoryTopic::DieselHpFactor,
                   RegulatoryTopic::AirVelocityLimits}) {
        EXPECT_NE(regulation_reference(t, c).find("Art. 266"), std::string::npos);
        EXPECT_EQ(regulation_reference(t, g).find("Art. 266"), std::string::npos);
    }
}

TEST(Carbon, ChileMinaDeCarbonConNormaGeneralApuntaAChileCoal) {
    auto in = entrada(10, 1000.0);
    in.coal_mine = true;
    EXPECT_TRUE(avisa(VentilationGovernor(RegulatoryConfig::chile()).calculateTotalDemand(in),
                      "chile-coal"));
    EXPECT_FALSE(avisa(
        VentilationGovernor(RegulatoryConfig::chile_coal()).calculateTotalDemand(in),
        "Coal mine:"));
}

// DS 132, Art. 274: frentes de arranque «más de» 2 %; el metano solo avisa sobre ese límite.
TEST(Carbon, ChileCarbonMetanoAvisaSobreElDosPorCiento) {
    const VentilationGovernor g(RegulatoryConfig::chile_coal());
    auto in = entrada(10, 1000.0);
    in.ch4_percent = 1.5;
    auto r = g.calculateTotalDemand(in);
    EXPECT_FALSE(avisa(r, "Methane"));
    EXPECT_FALSE(avisa(r, "ignored"));
    in.ch4_percent = 2.1;
    r = g.calculateTotalDemand(in);
    EXPECT_TRUE(avisa(r, "> 2.0% at the face"));
    EXPECT_TRUE(avisa(r, "Art. 274"));
    // el CO del escape y la vía de carbón no los usa el Título V
    in.diesel_exhaust_co_ppm = 800.0;
    in.coal_airway = CoalAirway::Production;
    r = g.calculateTotalDemand(in);
    EXPECT_TRUE(avisa(r, "diesel_exhaust_co_ppm"));
    EXPECT_TRUE(avisa(r, "coal_airway applies only"));
    EXPECT_DOUBLE_EQ(r.q_personnel_m3min, 30.0);
}

TEST(Carbon, MexicoNom032) {
    const VentilationGovernor g(RegulatoryConfig::mexico_coal());
    const auto r = g.calculateTotalDemand(entrada(10, 1000.0, 10.0));
    EXPECT_DOUBLE_EQ(r.q_personnel_m3min, 30.0);
    EXPECT_DOUBLE_EQ(r.q_velocity_m3min, 300.0);
    EXPECT_EQ(max_air_velocity_mpm(RegulatoryStandard::NOM032_Mexico), 480.0);
}
