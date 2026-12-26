/**
 * @file test_trend.cpp
 * @brief Recta de tendencia por mínimos cuadrados con intervalo de predicción.
 *
 * Valores de referencia calculados a mano (x = 0..4, y = 100, 98, 97, 94, 93):
 * pendiente -1,8; intercepto 100; R² 0,975904; s = 0,516398; en x = 6 el ajuste
 * es 89,2 ± 3,182446 · s · √(1 + 1/5 + 16/10). Cuantiles t de las tablas de Student.
 */

#include <cmath>
#include <stdexcept>
#include <vector>

#include <gtest/gtest.h>

#include "ventpy/trend.hpp"

using namespace ventpy;

namespace {
const std::vector<double> X{0, 1, 2, 3, 4};
const std::vector<double> Y{100, 98, 97, 94, 93};
}  // namespace

TEST(StudentT, QuantilesMatchTheTables) {
    EXPECT_NEAR(student_t_quantile(0.975, 1), 12.7062047, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.975, 2), 4.3026527, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.975, 3), 3.1824463, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.975, 10), 2.2281389, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.975, 30), 2.0422725, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.95, 5), 2.0150484, 1e-6);
    EXPECT_NEAR(student_t_quantile(0.995, 8), 3.3553873, 1e-6);
}

TEST(Trend, FitMatchesTheHandCalculation) {
    const auto trend = TrendCalculator::fit(X, Y);
    EXPECT_EQ(trend.n, 5u);
    EXPECT_NEAR(trend.slope, -1.8, 1e-12);
    EXPECT_NEAR(trend.intercept, 100.0, 1e-12);
    EXPECT_NEAR(trend.r_squared, 0.9759036144578317, 1e-12);
    EXPECT_NEAR(trend.residual_std, 0.5163977794943186, 1e-12);
    EXPECT_NEAR(trend.t_critical, 3.1824463, 1e-6);
    EXPECT_DOUBLE_EQ(trend.confidence, 0.95);
}

TEST(Trend, PredictionIntervalOfANewGauging) {
    const auto p = TrendCalculator::fit(X, Y).predict(6.0);
    EXPECT_DOUBLE_EQ(p.x, 6.0);
    EXPECT_NEAR(p.fit, 89.2, 1e-12);
    EXPECT_NEAR(p.low, 86.4500520945129, 1e-6);
    EXPECT_NEAR(p.high, 91.94994790548711, 1e-6);
}

TEST(Trend, TheBandIsNarrowestAtTheMeanAndWidensAway) {
    const auto trend = TrendCalculator::fit(X, Y);
    const auto at_mean = trend.predict(2.0), far = trend.predict(8.0);
    EXPECT_LT(at_mean.high - at_mean.low, far.high - far.low);
}

TEST(Trend, AHigherConfidenceGivesAWiderBand) {
    const auto p95 = TrendCalculator::fit(X, Y, 0.95).predict(6.0);
    const auto p99 = TrendCalculator::fit(X, Y, 0.99).predict(6.0);
    EXPECT_LT(p95.high - p95.low, p99.high - p99.low);
    EXPECT_DOUBLE_EQ(p95.fit, p99.fit);
}

TEST(Trend, CrossingOfALevel) {
    const auto trend = TrendCalculator::fit(X, Y);
    ASSERT_TRUE(trend.crossing(95.0).has_value());
    EXPECT_NEAR(*trend.crossing(95.0), 5.0 / 1.8, 1e-12);
    const auto flat = TrendCalculator::fit({0, 1, 2}, {90, 90, 90});
    EXPECT_FALSE(flat.crossing(100.0).has_value());   // never reaches it
    EXPECT_DOUBLE_EQ(flat.r_squared, 1.0);            // a perfect (flat) fit
    EXPECT_DOUBLE_EQ(flat.predict(5.0).low, 90.0);
}

TEST(Trend, InvalidInputsAreRejected) {
    EXPECT_THROW((void)TrendCalculator::fit({0, 1}, {1, 2}), std::invalid_argument);        // < 3
    EXPECT_THROW((void)TrendCalculator::fit({0, 1, 2}, {1, 2}), std::invalid_argument);     // sizes
    EXPECT_THROW((void)TrendCalculator::fit({1, 1, 1}, {1, 2, 3}), std::invalid_argument);  // same x
    EXPECT_THROW((void)TrendCalculator::fit({0, 1, NAN}, {1, 2, 3}), std::invalid_argument);
    EXPECT_THROW((void)TrendCalculator::fit(X, Y, 1.0), std::invalid_argument);
    EXPECT_THROW((void)TrendCalculator::fit(X, Y, 0.4), std::invalid_argument);
    EXPECT_THROW((void)TrendCalculator::fit(X, Y).predict(INFINITY), std::invalid_argument);
}
