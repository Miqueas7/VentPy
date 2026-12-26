/**
 * @file test_gas_forecast.cpp
 * @brief Pronóstico de gases a corto plazo con el suavizado de Holt (P6).
 *
 * Varianza del pronóstico a h pasos (Hyndman y Athanasopoulos, FPP):
 *   σ²[1 + (h−1)(α² + αβh + β²h(2h−1)/6)]
 *   α 0.5, β 0.2, h 3 -> 1 + 2 × (0.25 + 0.3 + 0.1) = 2.3
 */
#include <gtest/gtest.h>
#include <cmath>
#include <stdexcept>
#include <vector>
#include "ventpy/gas_forecast.hpp"

using namespace ventpy;

namespace {
std::vector<double> line(int n, double a, double b) {
    std::vector<double> v;
    for (int i = 0; i < n; ++i) v.push_back(a + b * i);
    return v;
}
std::vector<double> noisy(int n) {
    std::vector<double> v;
    for (int i = 0; i < n; ++i) v.push_back(20.0 + 0.5 * i + 3.0 * std::sin(1.7 * i));
    return v;
}
} // namespace

TEST(GasForecast, VarianceFactorOfHolt) {
    EXPECT_NEAR(GasForecaster::variance_factor(0.5, 0.2, 1), 1.0, 1e-12);
    EXPECT_NEAR(GasForecaster::variance_factor(0.5, 0.2, 3), 2.3, 1e-12);
}

TEST(GasForecast, ExactLineIsExtendedWithoutBand) {
    const auto r = GasForecaster::forecast(line(20, 10.0, 2.0), 5, 0.95);
    ASSERT_EQ(r.forecast.size(), 5u);
    EXPECT_NEAR(r.forecast[0], 50.0, 1e-9);     // 10 + 2 × 20
    EXPECT_NEAR(r.forecast[4], 58.0, 1e-9);
    EXPECT_NEAR(r.trend, 2.0, 1e-9);
    EXPECT_NEAR(r.sigma, 0.0, 1e-9);
    EXPECT_NEAR(r.upper[4], r.forecast[4], 1e-9);
}

TEST(GasForecast, ConstantSeriesStaysFlat) {
    const auto r = GasForecaster::forecast(std::vector<double>(15, 12.0), 3, 0.95);
    for (double f : r.forecast) EXPECT_NEAR(f, 12.0, 1e-9);
}

TEST(GasForecast, BandWidensWithTheHorizonAndStaysAboveZero) {
    const auto r = GasForecaster::forecast(noisy(60), 10, 0.95);
    EXPECT_GT(r.sigma, 0.0);
    EXPECT_GE(r.alpha, 0.05);
    EXPECT_LE(r.alpha, 0.95);
    for (size_t h = 1; h < r.forecast.size(); ++h) {
        EXPECT_GT(r.upper[h] - r.forecast[h], r.upper[h - 1] - r.forecast[h - 1]);
        EXPECT_GE(r.lower[h], 0.0);
        EXPECT_LE(r.lower[h], r.forecast[h]);
    }
}

TEST(GasForecast, FallingSeriesIsClippedAtZero) {
    const auto r = GasForecaster::forecast(line(12, 6.0, -0.5), 12, 0.95);
    EXPECT_DOUBLE_EQ(r.forecast.back(), 0.0);
    EXPECT_DOUBLE_EQ(r.lower.back(), 0.0);
}

TEST(GasForecast, InvalidInputsAreErrors) {
    EXPECT_THROW((void)GasForecaster::forecast(line(11, 1.0, 1.0), 3, 0.95),
                 std::invalid_argument);
    EXPECT_THROW((void)GasForecaster::forecast(line(20, 1.0, 1.0), 21, 0.95),
                 std::invalid_argument);
    EXPECT_THROW((void)GasForecaster::forecast(line(20, 1.0, 1.0), 0, 0.95),
                 std::invalid_argument);
    EXPECT_THROW((void)GasForecaster::forecast(line(20, 1.0, 1.0), 3, 0.4),
                 std::invalid_argument);
    auto v = line(20, 1.0, 1.0);
    v[3] = -1.0;
    EXPECT_THROW((void)GasForecaster::forecast(v, 3, 0.95), std::invalid_argument);
}
