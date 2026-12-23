/**
 * @file test_diesel_flow.cpp
 * @brief Tests unitarios para cálculo de Q_Eq (caudal por equipos diésel).
 *
 * Verifica cumplimiento de DS 024-2016-EM, Art. 246.
 */

#include <gtest/gtest.h>

#include "ventpy/diesel_flow.hpp"

using namespace ventpy;

class DieselFlowTest : public ::testing::Test {
protected:
    RegulatoryConfig default_config;
    DieselFleet fleet;

    void SetUp() override {
        // Flota típica de mina peruana
        fleet.add_equipment("Scoop ST7", 150.0, 0.85, 0.70);
        fleet.add_equipment("Dumper AD30", 300.0, 0.90, 0.60);
    }
};

// --- Cálculo básico con flota de 2 equipos ---
TEST_F(DieselFlowTest, BasicFleetCalculation) {
    auto result = DieselFlowCalculator::calculate(fleet, default_config);

    // Scoop: 150 × 0.85 × 0.70 = 89.25 HP_eff
    // Dumper: 300 × 0.90 × 0.60 = 162.0  HP_eff
    // Total HP_eff = 251.25
    // Q_Eq = 251.25 × 3.0 = 753.75 → safety_ceil = 754 m³/min

    EXPECT_DOUBLE_EQ(result.hp_factor_base, 3.0);
    EXPECT_NEAR(result.total_effective_hp, 251.25, 0.01);
    EXPECT_DOUBLE_EQ(result.q_diesel, 754.0);
    EXPECT_EQ(result.equipment_names.size(), 2u);
}

// --- Flota vacía: caudal cero (válido) ---
TEST_F(DieselFlowTest, EmptyFleet_ReturnsZero) {
    DieselFleet empty_fleet;
    auto result = DieselFlowCalculator::calculate(empty_fleet, default_config);

    EXPECT_DOUBLE_EQ(result.q_diesel, 0.0);
    EXPECT_DOUBLE_EQ(result.total_effective_hp, 0.0);
}

// --- Factor HP personalizado (5 m³/min/HP) ---
TEST_F(DieselFlowTest, CustomHPFactor) {
    RegulatoryConfig custom(
        RegulatoryStandard::DS024_Peru,
        3.0, 1500.0, 4.0, 3000.0, 5.0, 4000.0, 6.0,
        5.0,    // diesel_hp_factor = 5.0 (estándar corporativo)
        30.0, 0.04, 0.15
    );

    auto result = DieselFlowCalculator::calculate(fleet, custom);
    EXPECT_DOUBLE_EQ(result.hp_factor_base, 5.0);
    // 251.25 × 5.0 = 1256.25 → safety_ceil = 1257
    EXPECT_DOUBLE_EQ(result.q_diesel, 1257.0);
}

// --- Equipo con 100% disponibilidad y utilización ---
TEST_F(DieselFlowTest, FullAvailabilityUtilization) {
    DieselFleet single;
    single.add_equipment("Jumbo DD321", 200.0, 1.0, 1.0);

    auto result = DieselFlowCalculator::calculate(single, default_config);
    EXPECT_DOUBLE_EQ(result.total_effective_hp, 200.0);
    EXPECT_DOUBLE_EQ(result.q_diesel, 600.0);  // 200 × 3
}

// --- Validación: HP negativo ---
TEST_F(DieselFlowTest, NegativeHP_ThrowsException) {
    DieselFleet bad_fleet;
    EXPECT_THROW(
        bad_fleet.add_equipment("Bad", -100.0, 0.85, 0.70),
        std::invalid_argument
    );
}

// --- Validación: disponibilidad > 1 ---
TEST_F(DieselFlowTest, AvailabilityOverOne_ThrowsException) {
    DieselFleet bad_fleet;
    EXPECT_THROW(
        bad_fleet.add_equipment("Bad", 100.0, 1.5, 0.70),
        std::invalid_argument
    );
}

// --- Validación: utilización negativa ---
TEST_F(DieselFlowTest, NegativeUtilization_ThrowsException) {
    DieselFleet bad_fleet;
    EXPECT_THROW(
        bad_fleet.add_equipment("Bad", 100.0, 0.85, -0.1),
        std::invalid_argument
    );
}

// --- Referencia normativa ---
TEST_F(DieselFlowTest, ResultContainsRegReference) {
    auto result = DieselFlowCalculator::calculate(fleet, default_config);
    EXPECT_NE(result.regulation_ref.find("Art. 252 lit. e"), std::string::npos);
    EXPECT_NE(result.regulation_ref.find("Anexo 38"), std::string::npos);
}

// La dilución de CO y NOx del escape usa el TWA de la norma configurada
// (Perú: Anexo 15, CO 25 y NO2 3 ppm; México: NOM-010, NO2 0,2 ppm). Con el
// mismo equipo, el caudal por NOx crece en la razón inversa de los TWA:
// 3 / 0,2 = 15.
TEST_F(DieselFlowTest, DilutionTargetsFollowTheStandard) {
    AtmosphericParams atm;
    const auto pe = DieselFlowCalculator::calculate_full(
        fleet, atm, 1.0, RegulatoryConfig::peru());
    const auto mx = DieselFlowCalculator::calculate_full(
        fleet, atm, 1.0, RegulatoryConfig::mexico());
    EXPECT_DOUBLE_EQ(pe.target_co_ppm, 25.0);
    EXPECT_DOUBLE_EQ(pe.target_nox_ppm, 3.0);
    EXPECT_DOUBLE_EQ(mx.target_nox_ppm, 0.2);
    EXPECT_NEAR(mx.q_for_nox_dilution / pe.q_for_nox_dilution, 15.0, 1e-9);
}

// El caudal diésel es siempre el de la norma (factor HP). La dilución de gases
// es una verificación aparte: no entra en q_diesel y avisa cuando lo supera.
//
// 300 HP Tier 3 a nivel del mar, sin DOC:
//   kW = 300 × 0,7457 = 223,71; NOx = 6 g/kWh × 223,71 / 60 = 22,371 g/min
//   NO2 = 0,15 × 22,371 = 3,35565 g/min (f-NO2 de NAEI 2012)
//   gas = 3,35565 / 46,01 × 24,45 = 1,783209 L/min
//   Perú (3 ppm):   1,783209e6 / 3 / 1000 = 594,40 m³/min < 900 de la norma
//   México (0,2 ppm): 594,40 × 15 = 8916,0 m³/min > 639 de la norma
// (× corrección volumétrica ISA a 0 m = 0,99999…, despreciable a 0,05).
TEST(DieselNormaYAvisoNO2, PeruRigeLaNormaSinAviso) {
    DieselFleet f; f.add_equipment("EQ", 300.0, 1.0, 1.0);
    const auto r = DieselFlowCalculator::calculate_full(
        f, AtmosphericParams{}, 1.0, RegulatoryConfig::peru());
    EXPECT_NEAR(r.q_for_nox_dilution, 594.40, 0.05);
    EXPECT_DOUBLE_EQ(r.q_diesel, 900.0);
    EXPECT_TRUE(r.warnings.empty());
    EXPECT_EQ(r.regulation_ref.find("dilution"), std::string::npos);
}

TEST(DieselNormaYAvisoNO2, MexicoRigeLaNormaYAvisaNO2) {
    DieselFleet f; f.add_equipment("EQ", 300.0, 1.0, 1.0);
    const auto r = DieselFlowCalculator::calculate_full(
        f, AtmosphericParams{}, 1.0, RegulatoryConfig::mexico());
    EXPECT_NEAR(r.q_for_nox_dilution, 8916.0, 0.5);
    EXPECT_DOUBLE_EQ(r.q_diesel, 639.0);  // 300 × 2,13 (NOM-023, 8.4.4 a) 2))
    ASSERT_EQ(r.warnings.size(), 1u);
    EXPECT_NE(r.warnings[0].find("NO2"), std::string::npos);
    EXPECT_NE(r.warnings[0].find("0.2 ppm"), std::string::npos);
}

// La fracción de NO2 se ajusta por equipo (p. ej. con un DOC de platino, que
// la sube) y se valida en [0, 1].
TEST(DieselNormaYAvisoNO2, FraccionNO2PorEquipo) {
    DieselEquipment eq; eq.name = "EQ"; eq.horsepower = 300.0;
    DieselFleet base; base.add_equipment(eq);
    eq.no2_fraction_of_nox = 0.45;
    DieselFleet doc; doc.add_equipment(eq);
    AtmosphericParams atm;
    const auto a = DieselFlowCalculator::calculate_full(base, atm, 1.0, RegulatoryConfig::peru());
    const auto b = DieselFlowCalculator::calculate_full(doc, atm, 1.0, RegulatoryConfig::peru());
    EXPECT_NEAR(b.q_for_nox_dilution / a.q_for_nox_dilution, 3.0, 1e-9);
    EXPECT_DOUBLE_EQ(b.q_diesel, a.q_diesel);  // no cambia la cifra de la norma
    eq.no2_fraction_of_nox = 1.5;
    DieselFleet mala;
    EXPECT_THROW(mala.add_equipment(eq), std::invalid_argument);
}

// El factor de la norma nunca baja: al nivel del mar el ISA da una corrección
// volumétrica de 0,99999, que antes dejaba 3 × 0,99999 m³/min por HP.
TEST_F(DieselFlowTest, HpFactorNeverBelowNormAtSeaLevel) {
    AtmosphericParams atm;
    const auto r = DieselFlowCalculator::calculate_full(
        fleet, atm, 1.0, default_config);
    EXPECT_DOUBLE_EQ(r.hp_factor_corrected, 3.0);
}

// La corrección por altitud es opcional; activa, es criterio de ingeniería y
// la cita lo dice.
TEST_F(DieselFlowTest, AltitudeCorrectionDeclaredAsEngineering) {
    AtmosphericParams atm;
    atm.altitude_masl = 2500.0;
    const auto r = DieselFlowCalculator::calculate_full(
        fleet, atm, 1.0, RegulatoryConfig::mexico(), true);
    EXPECT_GT(r.hp_factor_corrected, 2.13);
    EXPECT_NE(r.regulation_ref.find(
                  "altitude correction at 2500 m a.s.l. (engineering criterion)"),
              std::string::npos) << r.regulation_ref;
}

// Sin la opción el factor es el de la norma (NOM-023, 8.4.4 a) 2): 2,13) y la
// cita no menciona la corrección: 251,25 HP efectivos × 2,13 = 535,2 → 536.
TEST_F(DieselFlowTest, SinCorreccionPorAltitudPorDefecto) {
    AtmosphericParams atm;
    atm.altitude_masl = 2500.0;
    const auto r = DieselFlowCalculator::calculate_full(
        fleet, atm, 1.0, RegulatoryConfig::mexico());
    EXPECT_DOUBLE_EQ(r.hp_factor_corrected, 2.13);
    EXPECT_DOUBLE_EQ(r.q_diesel, 536.0);
    EXPECT_EQ(r.regulation_ref.find("altitude correction"), std::string::npos)
        << r.regulation_ref;
}
