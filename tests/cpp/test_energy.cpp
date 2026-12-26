/**
 * @file test_energy.cpp
 * @brief Energía y costo de un ventilador en un año, con el escenario de variador (P5).
 *
 * P = (Q/60) × Δp / η / 1000; energía = P × horas / 1000; costo = energía × 1000 × tarifa.
 *   6000 m³/min, 2000 Pa, η 0.8 -> 250 kW; 8760 h -> 2190 MWh; 0.10/kWh -> 219 000
 * Variador (leyes de afinidad): N = Q_req / Q; P × N³.
 *   Q_req 4800 -> N 0.8 -> 128 kW, 1121.28 MWh, 112 128
 */
#include <gtest/gtest.h>
#include <stdexcept>
#include <string>
#include "ventpy/energy.hpp"

using namespace ventpy;

namespace {
FanEnergyParams fan_250kw() {
    FanEnergyParams p;
    p.q_m3min = 6000.0;
    p.pressure_pa = 2000.0;
    p.efficiency = 0.8;
    p.hours_per_year = 8760.0;
    return p;
}
bool has_warning(const FanEnergyProjection& r, const std::string& text) {
    for (const auto& w : r.warnings) if (w.find(text) != std::string::npos) return true;
    return false;
}
} // namespace

TEST(FanEnergy, PowerAndEnergyFromTheOperatingPoint) {
    const auto r = FanEnergyCalculator::project(fan_250kw());
    EXPECT_NEAR(r.power_kw, 250.0, 1e-9);
    EXPECT_NEAR(r.energy_mwh, 2190.0, 1e-9);
    EXPECT_FALSE(r.has_cost);
    EXPECT_FALSE(r.has_vfd);
}

TEST(FanEnergy, CostWithATariff) {
    FanEnergyParams p = fan_250kw();
    p.tariff_per_kwh = 0.10;
    const auto r = FanEnergyCalculator::project(p);
    EXPECT_TRUE(r.has_cost);
    EXPECT_NEAR(r.cost, 219000.0, 1e-6);
}

TEST(FanEnergy, NoTariffWarnsThatTheCostIsMissing) {
    const auto r = FanEnergyCalculator::project(fan_250kw());
    EXPECT_TRUE(has_warning(r, "tariff_per_kwh"));
}

TEST(FanEnergy, VfdScenarioFollowsTheAffinityLaws) {
    FanEnergyParams p = fan_250kw();
    p.tariff_per_kwh = 0.10;
    p.q_required_m3min = 4800.0;
    const auto r = FanEnergyCalculator::project(p);
    EXPECT_TRUE(r.has_vfd);
    EXPECT_NEAR(r.vfd_speed_pct, 80.0, 1e-9);
    EXPECT_NEAR(r.vfd_power_kw, 128.0, 1e-9);
    EXPECT_NEAR(r.vfd_energy_mwh, 1121.28, 1e-9);
    EXPECT_NEAR(r.vfd_cost, 112128.0, 1e-6);
}

TEST(FanEnergy, RequiredAboveDeliveredHasNoVfdScenario) {
    FanEnergyParams p = fan_250kw();
    p.q_required_m3min = 6500.0;
    const auto r = FanEnergyCalculator::project(p);
    EXPECT_FALSE(r.has_vfd);
    EXPECT_TRUE(has_warning(r, "does not deliver"));
}

TEST(FanEnergy, StoppedFanUsesNoEnergy) {
    FanEnergyParams p = fan_250kw();
    p.q_m3min = 0.0;
    const auto r = FanEnergyCalculator::project(p);
    EXPECT_DOUBLE_EQ(r.power_kw, 0.0);
    EXPECT_DOUBLE_EQ(r.energy_mwh, 0.0);
}

TEST(FanEnergy, InvalidInputsAreErrors) {
    FanEnergyParams p = fan_250kw();
    p.efficiency = 0.0;
    EXPECT_THROW((void)FanEnergyCalculator::project(p), std::invalid_argument);
    p = fan_250kw();
    p.efficiency = 1.2;
    EXPECT_THROW((void)FanEnergyCalculator::project(p), std::invalid_argument);
    p = fan_250kw();
    p.hours_per_year = 9000.0;
    EXPECT_THROW((void)FanEnergyCalculator::project(p), std::invalid_argument);
    p = fan_250kw();
    p.pressure_pa = -1.0;
    EXPECT_THROW((void)FanEnergyCalculator::project(p), std::invalid_argument);
    p = fan_250kw();
    p.tariff_per_kwh = -0.1;
    EXPECT_THROW((void)FanEnergyCalculator::project(p), std::invalid_argument);
}
