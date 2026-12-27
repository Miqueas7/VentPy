/**
 * @file test_exposure.cpp
 * @brief Corrección de límites por jornada (DS 594 Art. 62, Brief y Scala,
 *        NOM-010 10.4.1).
 */

#include <gtest/gtest.h>
#include <stdexcept>

#include "ventpy/exposure.hpp"

using namespace ventpy;

TEST(Exposure, ChileFj) {
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::DS132_Chile, 12.0).factor, 0.5);
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::DS132_Chile, 9.0).factor, 0.83);
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::DS132_Chile, 8.0, 48.0).factor, 0.9);
    EXPECT_THROW((void)shift_factor(RegulatoryStandard::DS132_Chile, 8.0, 50.0),
                 std::invalid_argument);
    // Art. 62 inc. 2: el 0,90 es solo «para una jornada de 8 horas diarias».
    const auto corta = shift_factor(RegulatoryStandard::DS132_Chile, 7.0, 46.0);
    EXPECT_DOUBLE_EQ(corta.factor, 1.0);
    EXPECT_EQ(corta.method, "none");
}

TEST(Exposure, ChileFaConDosDecimales) {
    // DS 594, Art. 63: «El factor "Fa" deberá expresarse con dos decimales»
    EXPECT_DOUBLE_EQ(altitude_factor_chile(600.0), 0.79);   // 0.7895 sin redondear
    EXPECT_DOUBLE_EQ(altitude_factor_chile(456.0), 0.6);
    EXPECT_THROW((void)altitude_factor_chile(0.0), std::invalid_argument);
}

TEST(Exposure, BriefScalaYNom010) {
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::D1886_Colombia, 12.0, 48.0).factor, 0.5);
    EXPECT_NEAR(shift_factor(RegulatoryStandard::NOM023_Mexico, 10.0).factor, 0.7, 1e-12);
    EXPECT_THROW((void)shift_factor(RegulatoryStandard::NOM032_Mexico, 13.0),
                 std::invalid_argument);
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::DS024_Peru, 12.0).factor, 1.0);
    EXPECT_DOUBLE_EQ(shift_factor(RegulatoryStandard::DS024_Peru, 12.0, std::nullopt, true).factor,
                     0.5);
}
