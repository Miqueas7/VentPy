/**
 * @file test_heat_stress.cpp
 * @brief Carga térmica por norma: TGBH y temperatura efectiva.
 */

#include <gtest/gtest.h>
#include <stdexcept>

#include "ventpy/heat_stress.hpp"

using namespace ventpy;

TEST(HeatStress, IndiceYLimites) {
    EXPECT_NEAR(heat_index(RegulatoryStandard::DS132_Chile, 25.0, 35.0).index_c, 28.0, 1e-12);
    EXPECT_NEAR(heat_index(RegulatoryStandard::D1886_Colombia, 26.0, std::nullopt, 32.0, 1.0)
                    .index_c, 26.8, 1e-12);
    EXPECT_DOUBLE_EQ(heat_limit(RegulatoryStandard::DS132_Chile, Workload::Moderate, 1.0).limit_c,
                     26.7);
    EXPECT_DOUBLE_EQ(heat_limit(RegulatoryStandard::DS024_Peru, Workload::Moderate, 0.6)
                         .action_level_c, 26.0);
    EXPECT_FALSE(heat_limit(RegulatoryStandard::DS024_Peru, Workload::Heavy, 0.9).allowed);
    EXPECT_DOUBLE_EQ(heat_limit(RegulatoryStandard::D1886_Colombia, Workload::Light, 1.0, 29.4)
                         .max_hours, 4.0);
    EXPECT_THROW((void)heat_limit(RegulatoryStandard::NOM023_Mexico, Workload::VeryHeavy, 1.0),
                 std::invalid_argument);
}
