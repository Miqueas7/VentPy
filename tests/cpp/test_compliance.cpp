/**
 * @file test_compliance.cpp
 * @brief Verificación de cumplimiento normativo por tema y norma.
 */

#include <gtest/gtest.h>

#include "ventpy/compliance.hpp"

using namespace ventpy;
using S = ComplianceStatus;

TEST(Compliance, BalanceAforosPanelReingreso) {
    const auto peru = RegulatoryConfig::peru();
    EXPECT_EQ(ComplianceCalculator::air_balance(1000.0, 905.0, peru)[0].status, S::Compliant);
    EXPECT_EQ(ComplianceCalculator::air_balance(1000.0, 880.0, peru)[0].status, S::NonCompliant);
    EXPECT_EQ(ComplianceCalculator::air_balance(1000.0, 860.0, RegulatoryConfig::chile())[0].status,
              S::Compliant);
    EXPECT_EQ(ComplianceCalculator::air_balance(std::nullopt, 800.0, peru)[0].status,
              S::InsufficientData);
    EXPECT_EQ(ComplianceCalculator::survey_interval(SurveyKind::General, 6.1, std::nullopt,
                                                    std::nullopt, peru)[0].status,
              S::NonCompliant);
    EXPECT_EQ(ComplianceCalculator::main_fan_panel(2831.0, false, peru)[0].status,
              S::NonCompliant);
    const auto col = ComplianceCalculator::reentry(20.0, true, Initiation::Other, true,
                                                   std::nullopt, RegulatoryConfig::colombia());
    EXPECT_EQ(col[0].status, S::NonCompliant);   // falla: 30 min
}

TEST(Compliance, EscapeAmbienteAuxiliar) {
    ExhaustMeasurement e;
    e.co_ppm = 500.0;   // Perú: «por debajo de» 500
    EXPECT_EQ(ComplianceCalculator::diesel_exhaust(e, RegulatoryConfig::peru())[0].status,
              S::NonCompliant);
    e.co_ppm = 100.0;
    EXPECT_EQ(ComplianceCalculator::diesel_exhaust(e, RegulatoryConfig::mexico_coal())[0].status,
              S::NonCompliant);   // NOM-032: 0,0025 %
    AmbientDieselMeasurement a;
    a.co_ppm = 41.0;
    EXPECT_EQ(ComplianceCalculator::diesel_ambient(a, RegulatoryConfig::chile())[0].status,
              S::NonCompliant);
    AuxVentilationInput x;
    x.duct_to_face_m = 30.0;
    EXPECT_EQ(ComplianceCalculator::auxiliary_ventilation(x, RegulatoryConfig::mexico())[0].status,
              S::NonCompliant);   // «menor de 30 m»
    EXPECT_EQ(ComplianceCalculator::auxiliary_ventilation(x, RegulatoryConfig::chile())[0].status,
              S::Compliant);
}
