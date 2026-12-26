/**
 * @file test_thermal_projection.cpp
 * @brief Proyección de la temperatura de roca y del aire para un caudal dado (P2).
 *
 * Valores esperados calculados aparte, con la misma densidad de sitio que
 * test_thermal_flow.cpp: rho(2500 m, 12 C) = 0.912315903449939, cp = 1.005.
 *   calentamiento = calor / (rho × Q/60 × cp)
 *   450 kW, 3000 m3/min -> 9.815924337976215 C
 *   450 kW, 6000 m3/min -> 4.907962168988107 C
 */
#include <gtest/gtest.h>
#include <stdexcept>
#include <string>
#include "ventpy/thermal_flow.hpp"

using namespace ventpy;

namespace {
ThermalParams deep_level() {
    ThermalParams p;
    p.virgin_rock_temp_c = 25.0;
    p.geothermal_gradient_c_per_100m = 1.0;
    p.depth_below_surface_m = 800.0;
    p.auto_compression_c_per_100m = 0.98;
    p.heat_from_equipment_kw = 400.0;
    p.heat_from_oxidation_kw = 50.0;
    return p;
}
AtmosphericParams atm_2500_12C() {
    AtmosphericParams a; a.altitude_masl = 2500.0; a.dry_bulb_temp_c = 12.0; return a;
}
bool has_warning(const ThermalProjection& r, const std::string& text) {
    for (const auto& w : r.warnings) if (w.find(text) != std::string::npos) return true;
    return false;
}
} // namespace

TEST(ThermalProjection, RockInletHeatAndAirTemperatures) {
    const auto r = ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 3000.0, RegulatoryConfig::peru());
    EXPECT_NEAR(r.rock_temp_c, 33.0, 1e-12);
    EXPECT_NEAR(r.inlet_temp_c, 19.84, 1e-12);
    EXPECT_NEAR(r.heat_rise_c, 9.815924337976215, 1e-9);
    EXPECT_NEAR(r.air_temp_c, 29.655924337976215, 1e-9);
}

TEST(ThermalProjection, AboveTwentyNineRefersToHeatStress) {
    const auto r = ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 3000.0, RegulatoryConfig::peru());
    EXPECT_EQ(r.band, "above 29 C");
    EXPECT_EQ(r.regulation_ref, regulation_reference(
        RegulatoryTopic::ThermalStressReferral, RegulatoryConfig::peru()));
}

TEST(ThermalProjection, MoreAirflowDropsToTheVelocityFloorBand) {
    const auto r = ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 6000.0, RegulatoryConfig::peru());
    EXPECT_NEAR(r.air_temp_c, 24.747962168988107, 1e-9);
    EXPECT_EQ(r.band, "24-29 C");
    EXPECT_EQ(r.regulation_ref, regulation_reference(
        RegulatoryTopic::ThermalWithVelocityFloor, RegulatoryConfig::peru()));
}

TEST(ThermalProjection, CoolAirIsBelowTwentyFour) {
    ThermalParams p = deep_level();
    p.depth_below_surface_m = 0.0;
    p.heat_from_equipment_kw = 0.0;
    p.heat_from_oxidation_kw = 0.0;
    const auto r = ThermalFlowCalculator::project(
        p, atm_2500_12C(), 3000.0, RegulatoryConfig::peru());
    EXPECT_NEAR(r.air_temp_c, 12.0, 1e-12);
    EXPECT_NEAR(r.heat_rise_c, 0.0, 1e-12);
    EXPECT_EQ(r.band, "below 24 C");
    EXPECT_EQ(r.regulation_ref, regulation_reference(
        RegulatoryTopic::ThermalBalance, RegulatoryConfig::peru()));
}

TEST(ThermalProjection, BandEdgesAreInclusiveOfTheFloorRange) {
    ThermalParams p = deep_level();
    p.depth_below_surface_m = 0.0;
    p.heat_from_equipment_kw = 0.0;
    p.heat_from_oxidation_kw = 0.0;
    AtmosphericParams a = atm_2500_12C();
    a.dry_bulb_temp_c = 24.0;
    EXPECT_EQ(ThermalFlowCalculator::project(p, a, 3000.0, RegulatoryConfig::peru()).band,
              "24-29 C");
    a.dry_bulb_temp_c = 29.0;
    EXPECT_EQ(ThermalFlowCalculator::project(p, a, 3000.0, RegulatoryConfig::peru()).band,
              "24-29 C");
}

TEST(ThermalProjection, HotterRockMeansTheAirIsALowerBound) {
    const auto r = ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 3000.0, RegulatoryConfig::peru());
    EXPECT_TRUE(has_warning(r, "lower bound"));
    ThermalParams cold = deep_level();
    cold.virgin_rock_temp_c = 5.0;   // roca a 13 C, aire a 29.7 C
    const auto c = ThermalFlowCalculator::project(
        cold, atm_2500_12C(), 3000.0, RegulatoryConfig::peru());
    EXPECT_FALSE(has_warning(c, "lower bound"));
}

TEST(ThermalProjection, CitationFollowsTheStandard) {
    const auto r = ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 3000.0, RegulatoryConfig::chile());
    EXPECT_NE(r.regulation_ref.find("DS 594"), std::string::npos);
}

TEST(ThermalProjection, SuppliedAirflowMustBePositive) {
    EXPECT_THROW(ThermalFlowCalculator::project(
        deep_level(), atm_2500_12C(), 0.0, RegulatoryConfig::peru()),
        std::invalid_argument);
    ThermalParams bad = deep_level();
    bad.heat_from_equipment_kw = -1.0;
    EXPECT_THROW(ThermalFlowCalculator::project(
        bad, atm_2500_12C(), 3000.0, RegulatoryConfig::peru()),
        std::invalid_argument);
}
