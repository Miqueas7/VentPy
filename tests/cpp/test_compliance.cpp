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

TEST(Compliance, PolvoMetanoVelocidadCalor) {
    DustMeasurement d;
    d.inhalable_mgm3 = 6.0;
    d.hours_day = 12.0;   // Brief y Scala 0,5: el límite baja a 5
    const auto mx = ComplianceCalculator::dust(d, RegulatoryConfig::mexico());
    EXPECT_NEAR(mx[0].limit, 5.0, 1e-9);
    EXPECT_EQ(mx[0].status, S::NonCompliant);
    EXPECT_EQ(ComplianceCalculator::dust(d, RegulatoryConfig::peru())[0].status, S::Compliant);

    const auto cc = RegulatoryConfig::colombia_coal();
    EXPECT_EQ(ComplianceCalculator::methane(MethaneSite::Face, 0.5, true, cc)[0].status,
              S::NonCompliant);   // Art. 162: «menos de 0,5 %»
    EXPECT_EQ(ComplianceCalculator::methane(MethaneSite::StopeReturn, 1.4, false, cc)[0].status,
              S::Compliant);
    EXPECT_EQ(ComplianceCalculator::methane(MethaneSite::Face, 0.6, false,
                                            RegulatoryConfig::peru())[0].status,
              S::NotRegulated);

    const auto v = ComplianceCalculator::air_velocity(4.6, CoalAirway::Production,
                                                      ZoneType::Stope, true, cc);
    EXPECT_EQ(v[1].status, S::NonCompliant);   // tajo de carbón: 4,5 m/s

    HeatInput h;
    h.wet_bulb_c = 25.0;
    h.globe_c = 35.0;
    h.workload = Workload::Moderate;
    const auto ch = ComplianceCalculator::heat(h, RegulatoryConfig::chile());
    EXPECT_NEAR(ch[0].measured, 28.0, 1e-9);
    EXPECT_EQ(ch[0].status, S::NonCompliant);   // 26,7 C
}

TEST(Compliance, AuditoriaNormativa) {
    DustMeasurement d;
    d.respirable_mgm3 = 1.0;
    const auto pe = ComplianceCalculator::dust(d, RegulatoryConfig::peru_coal());
    EXPECT_DOUBLE_EQ(pe[0].limit, 0.9);          // polvo de carbón bituminoso
    EXPECT_EQ(pe[0].status, S::NonCompliant);
    d.respirable_mgm3.reset();
    d.silica_mgm3 = 0.08;
    d.silica_type = SilicaType::Tripoli;
    EXPECT_DOUBLE_EQ(ComplianceCalculator::dust(d, RegulatoryConfig::peru())[0].limit, 0.1);
    const auto cl = ComplianceCalculator::methane(MethaneSite::Face, 1.6, true,
                                                  RegulatoryConfig::chile());
    EXPECT_DOUBLE_EQ(cl[0].limit, 1.5);          // DS 132, Art. 285
    EXPECT_EQ(cl[0].status, S::NonCompliant);
    EXPECT_EQ(ComplianceCalculator::methane(MethaneSite::Face, 1.0, false,
                                            RegulatoryConfig::colombia_coal())[0].status,
              S::NonCompliant);                  // «a partir de» 1,0 %
}
