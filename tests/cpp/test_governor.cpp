/**
 * @file test_governor.cpp
 * @brief Tests unitarios para el Governor (motor de cálculo total).
 *
 * Verifica la lógica de selección y el cálculo consolidado.
 */

#include <gtest/gtest.h>
#include <cmath>

#include "ventpy/governor.hpp"

using namespace ventpy;

class GovernorTest : public ::testing::Test {
protected:
    RegulatoryConfig default_config;
    VentilationGovernor governor{default_config};
};

// ============================================================================
// Frente de desarrollo: caso completo
// ============================================================================

TEST_F(GovernorTest, DevelopmentFace_FullCalculation) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;

    // Personal: 15 trabajadores a 4200 msnm (Art. 247: 6 m³/min por persona,
    // sin corrección extra por densidad): Q_Per = 15 × 6 = 90.
    // Velocidad mínima con ANFO: 12 m² × 25 m/min (Art. 248) → Q_Vel = 300.
    input.num_workers = 15;
    input.altitude_masl = 4200.0;
    input.face_area_m2 = 12.0;

    // Equipos: un scoop de 150 HP al 85%/70%
    DieselFleet fleet;
    fleet.add_equipment("Scoop ST7", 150.0, 0.85, 0.70);
    input.diesel_fleet = fleet;
    // calculate_full: Q_Eq es la cifra de la norma (Anexo 38, factor HP):
    //   HP_eff = 150 × 0.85 × 0.70 = 89.25 → 89.25 × 3 = 267.75
    //   → Q_Eq = safety_ceil = 268

    // Explosivos: 50 kg ANFO
    BlastingParams blast{
        .explosive_kg = 50.0,
        .gas_volume_per_kg = 0.04,
        .dilution_time_min = 30.0,
        .face_area_m2 = 12.0,
        .face_length_m = 200.0
    };
    input.blasting_params = blast;
    // Dilución de NOx tras la voladura (gobierna dentro de Q_Exp):
    //   50 × 10 = 500 L → 500 / (3e-6 × 30) / 1000 × 1,2 = 6.666,67
    //   × corr_vol(4200 = 1.6876) = 11250.6 → Q_Exp = safety_ceil = 11251

    auto result = governor.calculateTotalDemand(input);

    // Gobernante: max(90 + 268, 11251, 300) = 11251 (voladura)
    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 90.0);
    EXPECT_DOUBLE_EQ(result.q_diesel_m3min, 268.0);
    EXPECT_DOUBLE_EQ(result.q_velocity_m3min, 300.0);
    EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 11251.0);
    EXPECT_EQ(result.governing_factor, "blasting (Q_Exp)");
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 11251.0);

    // Con fugas 15%: 11251 × 1.15 = 12938.65 → ceil = 12939
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 12939.0);

    // Verificar que todos los componentes están presentes
    EXPECT_TRUE(result.personnel.has_value());
    EXPECT_TRUE(result.diesel.has_value());
    EXPECT_TRUE(result.blasting.has_value());
    EXPECT_TRUE(result.leakage.has_value());

    // CFM conversion
    EXPECT_GT(result.q_total_cfm, 0.0);
}

// ============================================================================
// Frente solo con personal (sin equipos ni explosivos)
// ============================================================================

TEST_F(GovernorTest, PersonnelOnly) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 10;
    input.altitude_masl = 2500.0;
    input.face_area_m2 = 12.0;

    auto result = governor.calculateTotalDemand(input);

    // El criterio normativo (10 × 4 m³/min del Art. 247 = 40) queda por
    // debajo de la velocidad mínima (12 m² × 20 m/min del Art. 248 = 240),
    // que es un término propio y no entra en Q_Per.
    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 40.0);
    EXPECT_DOUBLE_EQ(result.q_velocity_m3min, 240.0);
    EXPECT_DOUBLE_EQ(result.q_diesel_m3min, 0.0);
    EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 0.0);

    // Gobernante: max(40, 240) = 240 (velocidad mínima)
    EXPECT_EQ(result.governing_factor, "minimum air velocity (Q_Vel)");
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 240.0);
    // Total: ceil(240 × 1.15) = ceil(276) = 276
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 276.0);

    // Sin sección no hay término de velocidad y gobierna el personal:
    // ceil(40 × 1.15) = 46.
    input.face_area_m2 = 0.0;
    result = governor.calculateTotalDemand(input);
    EXPECT_DOUBLE_EQ(result.q_velocity_m3min, 0.0);
    EXPECT_EQ(result.governing_factor, "personnel (Q_Per)");
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 46.0);
}

// ============================================================================
// Mina total: sumatoria
// ============================================================================

TEST_F(GovernorTest, GeneralMine_Summation) {
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.num_workers = 100;
    input.altitude_masl = 4500.0;  // 6 m³/min por persona

    DieselFleet fleet;
    fleet.add_equipment("Scoop1", 200.0, 0.9, 0.8);
    input.diesel_fleet = fleet;

    auto result = governor.calculateTotalDemand(input);

    // calculate_full, cifras de la norma sin corrección extra por altitud:
    // Q_Per: 100 × 6 (Art. 247, >4000) = 600
    // Q_Eq:  200 × 0.9 × 0.8 = 144 HP efectivos × 3 = 432
    // Q_Exp = 0 (sin explosivos)
    // GeneralMine: Q = 600 + 432 + 0 = 1032
    EXPECT_EQ(result.governing_factor, "summation (mine total)");
    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 600.0);
    EXPECT_DOUBLE_EQ(result.q_diesel_m3min, 432.0);
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 1032.0);
}

// ============================================================================
// Safety ceil: nunca redondea abajo
// ============================================================================

TEST_F(GovernorTest, SafetyCeil_NeverRoundsDown) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 1;
    input.altitude_masl = 0.0;
    // Sección mínima para que Q_Vel (0.1 × 0.25 × 60 = 1.5) no tape la
    // aritmética fraccionaria que este test verifica.
    input.face_area_m2 = 0.1;

    auto result = governor.calculateTotalDemand(input);

    // Q_Per = ceil(1 × 3 × ~1.0) = 3
    // Con fugas: 3.0 × 1.15 = 3.45 → ceil = 4 (nunca 3)
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 4.0);
}

// ============================================================================
// Factor de fugas personalizado
// ============================================================================

TEST_F(GovernorTest, CustomLeakageFactor) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 10;
    input.altitude_masl = 2500.0;
    input.leakage_factor = 0.25;  // 25% fugas
    // Sin sección: no hay término de velocidad mínima y el factor de fugas
    // actúa sobre el criterio normativo.

    auto result = governor.calculateTotalDemand(input);

    // Q_Per = 10 × 4 (Art. 247, >1500) = 40
    // Fugas 25%: 40 × 1.25 = 50
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 50.0);
}

// ============================================================================
// Entrada vacía: sin parámetros
// ============================================================================

TEST_F(GovernorTest, EmptyInput_ReturnsZero) {
    VentilationInput input;
    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_total_m3min, 0.0);
    EXPECT_DOUBLE_EQ(result.q_total_cfm, 0.0);
}

// ============================================================================
// Config inmutable: verificar que el governor preserva la config
// ============================================================================

TEST_F(GovernorTest, ConfigIsPreserved) {
    EXPECT_DOUBLE_EQ(governor.config().min_flow_per_person(), 3.0);
    EXPECT_DOUBLE_EQ(governor.config().diesel_hp_factor(), 3.0);
    EXPECT_DOUBLE_EQ(governor.config().default_leakage_factor(), 0.15);
}

// ============================================================================
// Cableo de dust_params/thermal_params al Governor.
//
// Valores verificados con un cálculo independiente EXACTO ANTES de escribir
// estos tests. Reutiliza resultados ya testeados y en verde de
// test_dust_flow.cpp y test_thermal_flow.cpp: no se rederivan distinto.
// ============================================================================

class GovernorPolvoTermico : public ::testing::Test {
protected:
    RegulatoryConfig default_config;
    VentilationGovernor governor{default_config};
};

// DevelopmentFace, 1 trabajador, altitude 0, face_area_m2 = 0.1 (neutraliza
// el termino de velocidad minima: Q_Vel = 0.1 x 0.25 x 60 = 1.5 < 3 =>
// Q_per = 3, igual que GovernorTest.SafetyCeil_NeverRoundsDown).
// dust_params = caso "SinSupresionYSafetyCeil" de test_dust_flow.cpp:
// 50 mg/s SIN supresion, target 2.9 => q_dust = 1035 (NO se fija face_area
// propio: hereda 0.1 del input, mismo patron que blasting_params).
// q_governing = max(3, 1035) = 1035 (domina polvo).
// total = ceil(1035 x 1.15) = ceil(1190.25) = 1191.
TEST_F(GovernorPolvoTermico, PolvoGobiernaConPisoNeutralizado) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 1;
    input.altitude_masl = 0.0;
    input.face_area_m2 = 0.1;

    DustParams dust;
    dust.dust_generation_rate_mg_s = 50.0;
    dust.water_suppression = false;
    dust.target_concentration_mg_m3 = 2.9;
    // dust.face_area_m2 queda en 0 => el governor lo completa con input.face_area_m2.
    input.dust_params = dust;

    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 3.0);
    EXPECT_DOUBLE_EQ(result.q_dust_m3min, 1035.0);
    EXPECT_EQ(result.governing_factor, "dust (Q_Dust)");
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 1035.0);
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 1191.0);
    ASSERT_TRUE(result.dust.has_value());
    EXPECT_NEAR(result.dust->resulting_velocity_mps, 1035.0 / 60.0 / 0.1, 1e-9);
}

// Regresion: las advertencias de los sub-calculadores deben
// subir al Governor con el prefijo del factor que las origino ("Q_polvo: ",
// "Q_termico: "; ver governor.hpp lineas 171-188). Caso base de polvo
// (DilucionConSupresionExacta de test_dust_flow.cpp) + silica 12% => el
// calculador de polvo advierte remision al Anexo 15; esa advertencia debe
// aparecer en result.warnings prefijada con "Q_polvo: ".
TEST_F(GovernorPolvoTermico, WarningsPrefijadasSubenAlGovernor) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 1;

    DustParams dust;
    dust.dust_generation_rate_mg_s = 50.0;
    dust.target_concentration_mg_m3 = 3.0;
    dust.face_area_m2 = 12.0;
    dust.water_suppression = true;
    dust.suppression_efficiency = 0.7;
    dust.silica_content_percent = 12.0;
    input.dust_params = dust;

    auto result = governor.calculateTotalDemand(input);

    bool aviso = false;
    for (const auto& w : result.warnings) {
        if (w.find("Q_Dust: ") != std::string::npos &&
            w.find("Anexo 15") != std::string::npos) {
            aviso = true;
        }
    }
    EXPECT_TRUE(aviso);
}

// DevelopmentFace, 10 trabajadores, atmospheric.altitude_masl=2500,
// atmospheric.dry_bulb_temp_c=16, face_area_m2 = 12: Q_per = 10 x 4 = 40 y
// Q_vel = 12 m² × 20 m/min del Art. 248 = 240 (igual que
// GovernorTest.PersonnelOnly a altitude=2500).
// thermal_params = caso 4 de test_thermal_flow.cpp
// (BalanceDominaSobre252d): equipos 400 kW + oxidacion 50 kW, depth 900 m,
// autocompresion 0.98, target 28 C, face_area 12 => q_thermal = 9391
// (REUTILIZADO, no rederivado distinto).
// q_governing = max(40, 240, 9391) = 9391 (domina termico).
// total = ceil(9391 x 1.15) = ceil(10799.65) = 10800.
// VRT del caso: virgen 25 + 1.0x900/100 = 34 <= target+10 (38) => sin
// advertencia de estudio geotermico. inlet=24.82 en [24,29] => regulation_ref
// del resultado termico contiene "252" (Art. 252.d aplica).
TEST_F(GovernorPolvoTermico, TermicoGobiernaE2E) {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.num_workers = 10;
    input.atmospheric.altitude_masl = 2500.0;
    input.atmospheric.dry_bulb_temp_c = 16.0;
    input.face_area_m2 = 12.0;

    ThermalParams thermal;
    thermal.virgin_rock_temp_c = 25.0;
    thermal.geothermal_gradient_c_per_100m = 1.0;
    thermal.depth_below_surface_m = 900.0;
    thermal.auto_compression_c_per_100m = 0.98;
    thermal.heat_from_equipment_kw = 400.0;
    thermal.heat_from_oxidation_kw = 50.0;
    thermal.target_effective_temp_c = 28.0;
    thermal.face_area_m2 = 12.0;
    input.thermal_params = thermal;

    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 40.0);
    EXPECT_DOUBLE_EQ(result.q_velocity_m3min, 240.0);
    EXPECT_DOUBLE_EQ(result.q_thermal_m3min, 9391.0);
    EXPECT_EQ(result.governing_factor, "thermal (Q_Thermal)");
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 9391.0);
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 10800.0);
    ASSERT_TRUE(result.thermal.has_value());
    EXPECT_NE(result.thermal->regulation_ref.find("252"), std::string::npos);
    // Sin advertencia de estudio geotermico (VRT 34 <= target+10 = 38).
    for (const auto& w : result.thermal->warnings)
        EXPECT_EQ(w.find("study"), std::string::npos);
}

// GeneralMine: sumatoria de los factores. 10 trabajadores, atmospheric
// altitude=2500/dry_bulb=16, face_area_m2 = 12 (area promedio de labor: A de
// Q_Ex y criterio 252.d termico).
// SIMPLIFICACION documentada: SIN
// flota diesel (q_eq = 0) -- suma de 4 factores en vez de 5, para no
// rederivar aqui el modelo Tier3 de dilucion NOx del diesel.
//   q_per     = 40    (10 x 4 m3/min, Art. 247; en el total de mina no hay
//                       termino de velocidad minima)
//   q_eq      = 0     (sin flota diesel; simplificacion documentada)
//   q_exp     = 300   (DS 024, Anexo 38 num. 2 lit. e, sin diesel:
//                       Q_Ex = A x V x N = 12 x 25 (Art. 248, ANFO) x 1;
//                       no entra en la suma, se compara con el total)
//   q_dust    = 300   (caso A de DilucionConSupresionExacta en
//                       test_dust_flow.cpp: 50 mg/s con supresion 0.7,
//                       target 3.0 => exacto, sin resto)
//   q_thermal = 9391  (mismo caso de test_thermal_flow.cpp que TermicoGobiernaE2E;
//                       sin hot_levels, Q_Te = 0 y rige max(9391, 0))
// suma = 40+0+300+9391 = 9731.
// total = max(ceil(9731 x 1.15), Q_Ex) = max(ceil(11190.65), 300) = 11191.
TEST_F(GovernorPolvoTermico, GeneralMineSumaSinFlota) {
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.num_workers = 10;
    input.atmospheric.altitude_masl = 2500.0;
    input.atmospheric.dry_bulb_temp_c = 16.0;
    input.face_area_m2 = 12.0;

    BlastingParams blast;
    blast.explosive_kg = 50.0;
    blast.gas_volume_per_kg = 0.04;
    blast.dilution_time_min = 30.0;
    input.blasting_params = blast;

    DustParams dust;
    dust.dust_generation_rate_mg_s = 50.0;
    dust.target_concentration_mg_m3 = 3.0;
    dust.face_area_m2 = 12.0;
    dust.water_suppression = true;
    dust.suppression_efficiency = 0.7;
    input.dust_params = dust;

    ThermalParams thermal;
    thermal.virgin_rock_temp_c = 25.0;
    thermal.geothermal_gradient_c_per_100m = 1.0;
    thermal.depth_below_surface_m = 900.0;
    thermal.auto_compression_c_per_100m = 0.98;
    thermal.heat_from_equipment_kw = 400.0;
    thermal.heat_from_oxidation_kw = 50.0;
    thermal.target_effective_temp_c = 28.0;
    thermal.face_area_m2 = 12.0;
    input.thermal_params = thermal;

    // Sin input.diesel_fleet (simplificacion documentada arriba).

    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 40.0);
    EXPECT_DOUBLE_EQ(result.q_velocity_m3min, 0.0);
    EXPECT_DOUBLE_EQ(result.q_diesel_m3min, 0.0);
    EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 300.0);
    EXPECT_DOUBLE_EQ(result.q_dust_m3min, 300.0);
    EXPECT_DOUBLE_EQ(result.q_thermal_m3min, 9391.0);

    EXPECT_EQ(result.governing_factor, "summation (mine total)");
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 9731.0);
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 11191.0);
}

// ============================================================================
// Total de mina con el DS 024: voladura segun el Anexo 38
// ============================================================================

// Con equipos diesel (Anexo 38 num. 1) la voladura no entra en el total:
// mismo caso que GeneralMine_Summation mas un disparo, mismo resultado.
TEST_F(GovernorTest, GeneralMine_Anexo38_ConDieselLaVoladuraNoSuma) {
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.num_workers = 100;
    input.altitude_masl = 4500.0;

    DieselFleet fleet;
    fleet.add_equipment("Scoop1", 200.0, 0.9, 0.8);
    input.diesel_fleet = fleet;

    BlastingParams blast;
    blast.explosive_kg = 50.0;
    blast.dilution_time_min = 30.0;
    input.blasting_params = blast;

    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 0.0);
    EXPECT_FALSE(result.blasting.has_value());
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 1032.0);  // 600 + 432
    bool aviso = false;
    for (const auto& w : result.warnings)
        aviso = aviso || w.find("Anexo 38") != std::string::npos;
    EXPECT_TRUE(aviso);
}

// Sin diesel (Anexo 38 num. 2) rige el mayor entre el total con fugas y
// Q_Ex = A x V x N, que no lleva fugas: 12 m2 x 25 m/min (ANFO) x 3 = 900.
TEST_F(GovernorTest, GeneralMine_Anexo38_SinDieselGobiernaQEx) {
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.face_area_m2 = 12.0;

    BlastingParams blast;
    blast.explosive_kg = 50.0;
    blast.dilution_time_min = 30.0;
    blast.blasting_levels = 3;
    input.blasting_params = blast;

    auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 900.0);
    EXPECT_DOUBLE_EQ(result.q_total_m3min, 900.0);
    EXPECT_EQ(result.governing_factor, "blasting (Q_Ex, Anexo 38)");
    ASSERT_TRUE(result.blasting.has_value());
    EXPECT_NE(result.blasting->regulation_ref.find("Anexo 38"), std::string::npos);
}

// Fuera del DS 024 no hay Anexo 38. Total de mina con 10 trabajadores a
// 0 msnm, 12 m² y un disparo de 50 kg en 30 min.
namespace {
VentilationInput mina_con_disparo() {
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.num_workers = 10;
    input.face_area_m2 = 12.0;
    BlastingParams blast;
    blast.explosive_kg = 50.0;
    blast.dilution_time_min = 30.0;
    input.blasting_params = blast;
    return input;
}

bool avisa_voladura_fuera(const VentilationDemandResult& r) {
    for (const auto& w : r.warnings)
        if (w.rfind("Q_Exp = ", 0) == 0 &&
            w.find("is not included in the demand") != std::string::npos)
            return true;
    return false;
}
}  // namespace

// Chile: el total suma la dilución por contaminante.
TEST(GovernorAnexo38, ChileSumaLaDilucion) {
    VentilationGovernor governor{RegulatoryConfig::chile()};
    auto result = governor.calculateTotalDemand(mina_con_disparo());

    EXPECT_GT(result.q_blasting_m3min, 1000.0);
    EXPECT_DOUBLE_EQ(result.q_personnel_m3min, 30.0);  // 10 × 3 (Art. 138)
    EXPECT_DOUBLE_EQ(result.q_governing_m3min, 30.0 + result.q_blasting_m3min);
    EXPECT_FALSE(avisa_voladura_fuera(result));
}

// Colombia y México: la dilución por contaminante se informa en Q_Exp pero
// no entra en la demanda, y el resultado lo avisa.
TEST(GovernorAnexo38, ColombiaYMexicoInformanLaDilucionSinSumarla) {
    for (const auto& config :
         {RegulatoryConfig::colombia(), RegulatoryConfig::mexico()}) {
        VentilationGovernor governor{config};
        auto result = governor.calculateTotalDemand(mina_con_disparo());

        EXPECT_GT(result.q_blasting_m3min, 1000.0);
        ASSERT_GT(result.q_personnel_m3min, 0.0);
        EXPECT_DOUBLE_EQ(result.q_governing_m3min, result.q_personnel_m3min);
        EXPECT_TRUE(avisa_voladura_fuera(result));
    }
}

// Con la fórmula empírica la voladura sí cuenta:
// 100 × 50 × 0,04 / (0,008 × 30) = 833,3 → 834.
TEST(GovernorAnexo38, ColombiaYMexicoSumanLaFormulaEmpirica) {
    for (const auto& config :
         {RegulatoryConfig::colombia(), RegulatoryConfig::mexico()}) {
        VentilationGovernor governor{config};
        VentilationInput input = mina_con_disparo();
        input.blasting_params->empirical_dilution = true;
        auto result = governor.calculateTotalDemand(input);

        EXPECT_DOUBLE_EQ(result.q_blasting_m3min, 834.0);
        EXPECT_DOUBLE_EQ(result.q_governing_m3min,
                         result.q_personnel_m3min + 834.0);
        EXPECT_FALSE(avisa_voladura_fuera(result));
    }
}

// ============================================================================
// Velocidad maxima en el frente: solo advierte, no cambia el caudal
// ============================================================================

namespace {
VentilationInput frente_con_voladura() {
    VentilationInput input;
    input.zone_type = ZoneType::DevelopmentFace;
    input.atmospheric.altitude_masl = 4200.0;
    input.face_area_m2 = 12.0;
    BlastingParams blast;
    blast.explosive_kg = 50.0;
    blast.dilution_time_min = 30.0;
    input.blasting_params = blast;
    return input;
}

// Con Colombia y México la dilución por contaminante no entra en la demanda:
// el frente rápido se arma con la fórmula empírica y 300 kg,
// 100 × 300 × 0,04 / (0,008 × 30) = 5000 m³/min → 417 m/min en 12 m².
VentilationInput frente_con_voladura_empirica() {
    VentilationInput input = frente_con_voladura();
    input.blasting_params->explosive_kg = 300.0;
    input.blasting_params->empirical_dilution = true;
    return input;
}

bool hay_aviso(const VentilationDemandResult& r, const std::string& texto) {
    for (const auto& w : r.warnings)
        if (w.find("maximum") != std::string::npos &&
            w.find(texto) != std::string::npos) return true;
    return false;
}
}  // namespace

TEST(GovernorVelocidadMaxima, PeruAdvierteSobre250PorMinuto) {
    VentilationGovernor governor{RegulatoryConfig::peru()};
    auto r = governor.calculateTotalDemand(frente_con_voladura());
    ASSERT_GT(r.velocity_at_face_mps * 60.0, 250.0);
    EXPECT_TRUE(hay_aviso(r, "Art. 248"));
}

TEST(GovernorVelocidadMaxima, ColombiaAdvierteSobre360PorMinuto) {
    VentilationGovernor governor{RegulatoryConfig::colombia()};
    auto r = governor.calculateTotalDemand(frente_con_voladura_empirica());
    ASSERT_GT(r.velocity_at_face_mps * 60.0, 360.0);
    EXPECT_TRUE(hay_aviso(r, "Art. 56"));
}

TEST(GovernorVelocidadMaxima, MexicoNoFijaMaxima) {
    VentilationGovernor governor{RegulatoryConfig::mexico()};
    auto r = governor.calculateTotalDemand(frente_con_voladura_empirica());
    ASSERT_GT(r.velocity_at_face_mps * 60.0, 360.0);
    EXPECT_FALSE(hay_aviso(r, ""));
}

TEST(GovernorVelocidadMaxima, BajoElMaximoNoAdvierte) {
    VentilationGovernor governor{RegulatoryConfig::peru()};
    VentilationInput input;
    input.num_workers = 10;
    input.face_area_m2 = 12.0;  // Q_Vel = 240 → 20 m/min
    auto r = governor.calculateTotalDemand(input);
    ASSERT_GT(r.velocity_at_face_mps, 0.0);
    ASSERT_LT(r.velocity_at_face_mps * 60.0, 250.0);
    EXPECT_FALSE(hay_aviso(r, ""));
}

// ============================================================================
// Simultaneidad: por defecto 1,0; menos de 1,0 se advierte
// ============================================================================

namespace {
VentilationInput mina_100hp(double simultaneidad) {
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 1;
    vi.altitude_masl = 0.0;
    vi.face_area_m2 = 1.0;
    vi.simultaneity_factor = simultaneidad;
    DieselFleet f;
    f.add_equipment("E1", 100.0, 1.0, 1.0, EngineEmissionTier::Tier4_Final);
    vi.diesel_fleet = f;
    return vi;
}
}  // namespace

// DS 024-2016-EM, Anexo 38 num. 1 lit. d: Q_Eq = 3 × HP × Dm × Fu =
// 3 × 100 × 1 × 1 = 300 m³/min. Antes el 0,85 por defecto daba 255.
TEST(GovernorSimultaneidad, PorDefectoRespetaLaNorma) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = mina_100hp(1.0);
    EXPECT_DOUBLE_EQ(VentilationInput{}.simultaneity_factor, 1.0);
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_diesel_m3min, 300.0);
    for (const auto& w : r.warnings)
        EXPECT_EQ(w.find("Simultaneity factor"), std::string::npos) << w;
}

TEST(GovernorSimultaneidad, MenorQueUnoAdvierteQueQuedaBajoLaNorma) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    const auto r = g.calculateTotalDemand(mina_100hp(0.85));
    EXPECT_DOUBLE_EQ(r.q_diesel_m3min, 255.0);  // 300 × 0,85
    bool aviso = false;
    for (const auto& w : r.warnings)
        aviso = aviso || (w.find("Simultaneity factor 0.85") != std::string::npos &&
                          w.find("Anexo 38") != std::string::npos);
    EXPECT_TRUE(aviso);
}

// ============================================================================
// DS 024-2016-EM, Anexo 38: Q_Ma (madera) y Q_Te (temperatura) en el total
// ============================================================================

namespace {
// 10 trabajadores a 0 msnm, área promedio 1 m²: Q_Tr = 10 × 3 = 30
// (en el total de mina no hay término de velocidad mínima).
VentilationInput mina_peru_10() {
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 10;
    vi.face_area_m2 = 1.0;
    vi.hot_levels = 0;
    return vi;
}

bool tiene(const VentilationDemandResult& r, const std::string& t) {
    for (const auto& w : r.warnings)
        if (w.find(t) != std::string::npos) return true;
    return false;
}
}  // namespace

// Q_Ma = T × u con T = 100 t/guardia: < 20 % → 0; 20-40 % → 0,60 × 100 = 60;
// 41-70 % → 100; > 70 % → 125 (Anexo 38 lit. b; Art. 252 lit. d).
TEST(GovernorAnexo38Madera, LosCuatroTramos) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    const std::pair<double, double> casos[] = {
        {10.0, 0.0}, {20.0, 60.0}, {40.0, 60.0}, {41.0, 100.0},
        {70.0, 100.0}, {71.0, 125.0}};
    for (const auto& [pct, q_ma] : casos) {
        VentilationInput vi = mina_peru_10();
        vi.production_t_per_shift = 100.0;
        vi.timber_consumption_pct = pct;
        const auto r = g.calculateTotalDemand(vi);
        EXPECT_DOUBLE_EQ(r.q_timber_m3min, q_ma) << pct;
        EXPECT_DOUBLE_EQ(r.q_governing_m3min, 30.0 + q_ma) << pct;
        EXPECT_FALSE(tiene(r, "does not include Q_Ma")) << pct;
    }
}

// Q_T1 = 30 + 60 = 90; Q_Fu = 15 % de Q_T1 = 13,5 (Anexo 38 num. 1 lit. e);
// Q_To = 103,5 → ceil 104. El factor por defecto del preset peruano da
// exactamente el 15 % del total de mina.
TEST(GovernorAnexo38Madera, FugasSonEl15PorCientoDeQT1) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = mina_peru_10();
    vi.production_t_per_shift = 100.0;
    vi.timber_consumption_pct = 30.0;
    const auto r = g.calculateTotalDemand(vi);
    ASSERT_TRUE(r.leakage.has_value());
    EXPECT_DOUBLE_EQ(r.leakage->total_leakage_factor, 0.15);
    EXPECT_DOUBLE_EQ(r.q_leakage_m3min, 0.15 * 90.0);
    EXPECT_DOUBLE_EQ(r.q_total_m3min, 104.0);
}

TEST(GovernorAnexo38Madera, SinDatosAdvierteYValeCero) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = mina_peru_10();
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_timber_m3min, 0.0);
    EXPECT_TRUE(tiene(r, "Anexo 38 lit. b: the total does not include Q_Ma"));
}

TEST(GovernorAnexo38Madera, Validaciones) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput solo_t = mina_peru_10();
    solo_t.production_t_per_shift = 100.0;
    EXPECT_THROW((void)g.calculateTotalDemand(solo_t), std::invalid_argument);
    VentilationInput pct_malo = mina_peru_10();
    pct_malo.production_t_per_shift = 100.0;
    pct_malo.timber_consumption_pct = 120.0;
    EXPECT_THROW((void)g.calculateTotalDemand(pct_malo), std::invalid_argument);
    VentilationInput t_negativa = mina_peru_10();
    t_negativa.production_t_per_shift = -1.0;
    t_negativa.timber_consumption_pct = 30.0;
    EXPECT_THROW((void)g.calculateTotalDemand(t_negativa), std::invalid_argument);
}

// Q_Te = Vm × A × N = 30 × 12 × 2 = 720 (Anexo 38 lit. c). 10 trabajadores a
// 0 msnm: Q_Tr = 10 × 3 = 30 (el total de mina no lleva término de velocidad
// mínima). Q_T1 = 30 + 720 = 750.
TEST(GovernorAnexo38Temperatura, QTeEntraEnElTotal) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = mina_peru_10();
    vi.face_area_m2 = 12.0;
    vi.hot_levels = 2;
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_temperature_m3min, 720.0);
    EXPECT_DOUBLE_EQ(r.q_velocity_m3min, 0.0);
    EXPECT_DOUBLE_EQ(r.q_governing_m3min, 750.0);
    EXPECT_DOUBLE_EQ(r.q_total_m3min, 863.0);  // ceil(750 × 1,15 = 862,5)
    EXPECT_FALSE(tiene(r, "does not include Q_Te"));
}

TEST(GovernorAnexo38Temperatura, SinNivelesAdvierte) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = mina_peru_10();
    vi.hot_levels.reset();
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_temperature_m3min, 0.0);
    EXPECT_TRUE(tiene(r, "Anexo 38 lit. c: the total does not include Q_Te"));
    VentilationInput negativo = mina_peru_10();
    negativo.hot_levels = -1;
    EXPECT_THROW((void)g.calculateTotalDemand(negativo), std::invalid_argument);
}

// Q_Te y el balance térmico responden al mismo concepto: rige el mayor, no
// la suma. Balance térmico del caso TermicoGobiernaE2E: 9391 m³/min.
//   N = 2  → Q_Te = 720   < 9391 → término térmico 9391
//   N = 50 → Q_Te = 18000 > 9391 → término térmico 18000
TEST(GovernorAnexo38Temperatura, RigeElMayorEntreQTeYElBalance) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 10;
    vi.atmospheric.altitude_masl = 2500.0;
    vi.atmospheric.dry_bulb_temp_c = 16.0;
    vi.face_area_m2 = 12.0;  // A de Q_Te
    ThermalParams t;
    t.virgin_rock_temp_c = 25.0;
    t.geothermal_gradient_c_per_100m = 1.0;
    t.depth_below_surface_m = 900.0;
    t.auto_compression_c_per_100m = 0.98;
    t.heat_from_equipment_kw = 400.0;
    t.heat_from_oxidation_kw = 50.0;
    t.target_effective_temp_c = 28.0;
    t.face_area_m2 = 12.0;
    vi.thermal_params = t;

    vi.hot_levels = 2;
    const auto bajo = g.calculateTotalDemand(vi);
    ASSERT_DOUBLE_EQ(bajo.q_thermal_m3min, 9391.0);
    EXPECT_DOUBLE_EQ(bajo.q_temperature_m3min, 720.0);
    EXPECT_DOUBLE_EQ(bajo.q_governing_m3min, bajo.q_personnel_m3min + 9391.0);

    vi.hot_levels = 50;
    const auto alto = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(alto.q_temperature_m3min, 18000.0);
    EXPECT_DOUBLE_EQ(alto.q_governing_m3min, alto.q_personnel_m3min + 18000.0);
}

// Fuera del total de mina peruano los datos se ignoran, con aviso.
TEST(GovernorAnexo38Temperatura, OtrasNormasLosIgnoran) {
    VentilationGovernor g{RegulatoryConfig::chile()};
    VentilationInput vi = mina_peru_10();
    vi.production_t_per_shift = 100.0;
    vi.timber_consumption_pct = 80.0;
    vi.hot_levels = 3;
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_timber_m3min, 0.0);
    EXPECT_DOUBLE_EQ(r.q_temperature_m3min, 0.0);
    EXPECT_TRUE(tiene(r, "ignored"));
}

// ============================================================================
// Velocidad mínima según la norma
// ============================================================================

// México: 15,24 m/min donde opere diésel (NOM-023-STPS-2012, 8.4.4 b).
// 1 trabajador (1,5 → 2 m³/min) y un equipo de 10 HP (21,3 → 22) en 12 m²:
// Q_Vel = ceil(12 × 15,24) = ceil(182,88) = 183, que gobierna. Sin diésel la
// norma no fija mínima y no hay término de velocidad.
TEST(GovernorVelocidadMinima, MexicoConDieselUsa15_24) {
    VentilationGovernor g{RegulatoryConfig::mexico()};
    VentilationInput vi;
    vi.num_workers = 1;
    vi.face_area_m2 = 12.0;
    DieselFleet f;
    f.add_equipment("Jumbo", 10.0, 1.0, 1.0);
    vi.diesel_fleet = f;
    const auto con_diesel = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(con_diesel.q_velocity_m3min, 183.0);
    EXPECT_DOUBLE_EQ(con_diesel.q_governing_m3min, 183.0);
    EXPECT_EQ(con_diesel.governing_factor, "minimum air velocity (Q_Vel)");
    vi.diesel_fleet.reset();
    const auto sin_diesel = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(sin_diesel.q_velocity_m3min, 0.0);
    EXPECT_EQ(sin_diesel.governing_factor, "personnel (Q_Per)");
}

// El total de mina no lleva mínima de velocidad: con el área promedio dada
// (12 m², un equipo Tier 4 Final de 10 HP, 2,4 m/min en Chile) no hay aviso.
// En un tajeo con sección el término Q_Vel cubre la mínima y tampoco lo hay.
TEST(GovernorVelocidadMinima, TotalDeMinaSinAvisoYTajeoCubiertoPorQVel) {
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.face_area_m2 = 12.0;
    DieselFleet f;
    f.add_equipment("Jumbo", 10.0, 1.0, 1.0, EngineEmissionTier::Tier4_Final);
    vi.diesel_fleet = f;

    const auto cl = VentilationGovernor{RegulatoryConfig::chile()}.calculateTotalDemand(vi);
    EXPECT_TRUE(cl.velocity_ok);
    EXPECT_FALSE(tiene(cl, "< minimum"));

    const auto co = VentilationGovernor{RegulatoryConfig::colombia()}.calculateTotalDemand(vi);
    EXPECT_TRUE(co.velocity_ok);
    EXPECT_FALSE(tiene(co, "< minimum"));

    // El mismo equipo en un tajeo de 12 m²: gobierna Q_Vel y no hay aviso.
    // Chile 12 × 15 = 180 (Art. 138 inc. 3). El Decreto 1886 solo fija
    // mínimas para carbón: en Colombia no hay Q_Vel, gobierna el diésel
    // (133 m³/min, 11,1 m/min) y la mínima por tipo de labor queda de aviso.
    vi.zone_type = ZoneType::Stope;
    const auto cl_tajo = VentilationGovernor{RegulatoryConfig::chile()}.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(cl_tajo.q_velocity_m3min, 180.0);
    EXPECT_EQ(cl_tajo.governing_factor, "minimum air velocity (Q_Vel)");
    EXPECT_TRUE(cl_tajo.velocity_ok);
    EXPECT_FALSE(tiene(cl_tajo, "< minimum"));
    const auto co_tajo = VentilationGovernor{RegulatoryConfig::colombia()}.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(co_tajo.q_velocity_m3min, 0.0);
    EXPECT_EQ(co_tajo.governing_factor, "diesel (Q_Eq)");
    EXPECT_TRUE(co_tajo.velocity_ok);   // la bandera sigue a la norma; el criterio avisa
    EXPECT_TRUE(tiene(co_tajo, "(engineering criterion"));
}

// 144 / 60 / 12 = 0,19999… frente a 0,20 m/s no es un incumplimiento:
// 144 trabajadores de 1 m³/min no existen, así que se fija con diésel en
// Colombia hasta dar justo la mínima por tipo de labor.
TEST(GovernorVelocidadMinima, ToleranciaEnElBordeDeLaMinima) {
    VentilationInput vi;
    vi.zone_type = ZoneType::Stope;
    vi.num_workers = 48;   // 48 × 3 m³/min = 144 → 12 m/min en 12 m²
    vi.face_area_m2 = 12.0;
    const auto r = VentilationGovernor{RegulatoryConfig::colombia()}.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_governing_m3min, 144.0);
    EXPECT_TRUE(r.velocity_ok);
    EXPECT_FALSE(tiene(r, "< minimum"));
}

// México sin diésel: la norma no fija mínima y no hay Q_Vel; la mínima por
// tipo de labor queda como aviso de criterio. 1 trabajador: 2 m³/min en 12 m².
TEST(GovernorVelocidadMinima, MexicoSinDieselAvisaPorCriterio) {
    VentilationInput vi;
    vi.zone_type = ZoneType::Stope;
    vi.num_workers = 1;
    vi.face_area_m2 = 12.0;
    const auto r = VentilationGovernor{RegulatoryConfig::mexico()}.calculateTotalDemand(vi);
    EXPECT_TRUE(r.velocity_ok);
    EXPECT_TRUE(tiene(r, "(engineering criterion"));
}

// hot_levels = 0 da Q_Te = 0 y no necesita el área promedio.
TEST(GovernorAnexo38Temperatura, CeroNivelesNoPideSeccion) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 10;
    vi.hot_levels = 0;
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_temperature_m3min, 0.0);
}

// Decreto 1886, Art. 56 par. 2: en tajos de carbón el máximo es 4,5 m/s.
namespace {
VentilationInput tajo_rapido(bool carbon) {
    VentilationInput input;
    input.zone_type = ZoneType::Stope;
    input.num_workers = 1200;   // 1200 x 3 m3/min = 3600 → 300 m/min en 12 m2
    input.face_area_m2 = 12.0;
    input.coal_mine = carbon;
    return input;
}
}  // namespace

TEST(GovernorCarbon, ColombiaTajoDeCarbonTopa270) {
    VentilationGovernor governor{RegulatoryConfig::colombia()};
    auto r = governor.calculateTotalDemand(tajo_rapido(true));
    const double v = r.velocity_at_face_mps * 60.0;
    ASSERT_GT(v, 270.0);
    ASSERT_LT(v, 360.0);
    EXPECT_TRUE(hay_aviso(r, "maximum 270"));
    bool nota = false;
    for (const auto& w : r.warnings) nota = nota || w.find("coal") != std::string::npos;
    EXPECT_TRUE(nota);
}

TEST(GovernorCarbon, SinCarbonRigen360) {
    VentilationGovernor governor{RegulatoryConfig::colombia()};
    auto r = governor.calculateTotalDemand(tajo_rapido(false));
    EXPECT_FALSE(hay_aviso(r, ""));
}

// El aviso de dilución de NO2 del diésel llega al resultado del gobernador
// con el prefijo Q_Eq, y Q_Eq sigue siendo la cifra de la norma.
// México, 300 HP a nivel del mar: norma 300 × 2,13 = 639; NO2 a 0,2 ppm ≈ 8916.
TEST(GovernorAvisos, DieselAvisaNO2ConPrefijo) {
    VentilationGovernor governor{RegulatoryConfig::mexico()};
    VentilationInput input;
    input.zone_type = ZoneType::GeneralMine;
    input.num_workers = 1;
    input.altitude_masl = 0.0;
    DieselFleet fleet;
    fleet.add_equipment("EQ", 300.0, 1.0, 1.0);
    input.diesel_fleet = fleet;

    const auto result = governor.calculateTotalDemand(input);

    EXPECT_DOUBLE_EQ(result.q_diesel_m3min, 639.0);
    bool aviso = false;
    for (const auto& w : result.warnings)
        aviso = aviso || w.rfind("Q_Eq: Diluting exhaust NO2", 0) == 0;
    EXPECT_TRUE(aviso);
}

// ============================================================================
// Frentes: personal + diésel, velocidad mínima como término propio
// ============================================================================

namespace {
// Perú a 0 msnm: 10 trabajadores × 3 = 30 y 100 HP efectivos × 3 = 300.
VentilationInput frente_10_personas_100hp() {
    VentilationInput vi;
    vi.zone_type = ZoneType::DevelopmentFace;
    vi.num_workers = 10;
    DieselFleet f;
    f.add_equipment("E1", 100.0, 1.0, 1.0, EngineEmissionTier::Tier4_Final);
    vi.diesel_fleet = f;
    return vi;
}
}  // namespace

// En un frente el personal se suma al diésel: 30 + 300 = 330.
TEST(GovernorFrente, SumaPersonalYDiesel) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = frente_10_personas_100hp();
    const auto r = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(r.q_personnel_m3min, 30.0);
    EXPECT_DOUBLE_EQ(r.q_diesel_m3min, 300.0);
    EXPECT_DOUBLE_EQ(r.q_governing_m3min, 330.0);
    EXPECT_EQ(r.governing_factor, "personnel + diesel (Q_Per + Q_Eq)");

    // Con uno solo de los dos la etiqueta es la de siempre.
    vi.num_workers.reset();
    EXPECT_EQ(g.calculateTotalDemand(vi).governing_factor, "diesel (Q_Eq)");
}

// Q_Vel = velocidad mínima × sección, solo con sección dada y fuera del total
// de mina. Perú sin agentes de voladura: 20 m/min (Art. 248).
TEST(GovernorFrente, VelocidadMinimaConYSinSeccion) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi = frente_10_personas_100hp();
    EXPECT_DOUBLE_EQ(VentilationInput{}.face_area_m2, 0.0);

    // Sin sección no hay término ni verificación de velocidad.
    const auto sin_seccion = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(sin_seccion.q_velocity_m3min, 0.0);
    EXPECT_DOUBLE_EQ(sin_seccion.velocity_at_face_mps, 0.0);

    // 12 m² × 20 = 240 < 330: sigue gobernando personal + diésel.
    vi.face_area_m2 = 12.0;
    const auto chica = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(chica.q_velocity_m3min, 240.0);
    EXPECT_DOUBLE_EQ(chica.q_personnel_m3min, 30.0);
    EXPECT_DOUBLE_EQ(chica.q_governing_m3min, 330.0);

    // 20 m² × 20 = 400 > 330: gobierna la velocidad mínima.
    vi.face_area_m2 = 20.0;
    const auto grande = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(grande.q_velocity_m3min, 400.0);
    EXPECT_DOUBLE_EQ(grande.q_governing_m3min, 400.0);
    EXPECT_EQ(grande.governing_factor, "minimum air velocity (Q_Vel)");

    // En el total de mina no hay término de velocidad aunque se dé la sección.
    vi.zone_type = ZoneType::GeneralMine;
    const auto mina = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(mina.q_velocity_m3min, 0.0);
    EXPECT_DOUBLE_EQ(mina.q_governing_m3min, 330.0);
}

// ============================================================================
// Corrección por altitud: apagada por defecto
// ============================================================================

// Perú a 4200 msnm: 25 personas × 6 = 150 y 100 HP efectivos × 3 = 300, las
// cifras de la norma. Con la opción: 150 × 1,772 = 265,8 → 266 y
// 300 × 1,6876 = 506,3 → 507.
TEST(GovernorAltitud, CorreccionApagadaPorDefecto) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 25;
    vi.altitude_masl = 4200.0;
    DieselFleet f;
    f.add_equipment("E1", 100.0, 1.0, 1.0, EngineEmissionTier::Tier4_Final);
    vi.diesel_fleet = f;
    EXPECT_FALSE(vi.altitude_correction);

    const auto norma = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(norma.q_personnel_m3min, 150.0);
    EXPECT_DOUBLE_EQ(norma.q_diesel_m3min, 300.0);

    vi.altitude_correction = true;
    const auto corregido = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(corregido.q_personnel_m3min, 266.0);
    EXPECT_DOUBLE_EQ(corregido.q_diesel_m3min, 507.0);
}

// ============================================================================
// Sección no dada: opcional en el frente, 12 m² supuestos en el Anexo 38
// ============================================================================

// En el frente la dilución por contaminante no necesita la sección: sin ella
// no hay recambio volumétrico ni velocidad de barrido, y no es un error.
TEST(GovernorSeccionNoDada, VoladuraEnElFrenteNoLaPide) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::DevelopmentFace;
    BlastingParams b;
    b.explosive_kg = 40.0;
    b.dilution_time_min = 30.0;
    vi.blasting_params = b;
    const auto r = g.calculateTotalDemand(vi);
    ASSERT_TRUE(r.blasting.has_value());
    EXPECT_GT(r.q_blasting_m3min, 0.0);
    EXPECT_DOUBLE_EQ(r.blasting->q_for_min_velocity, 0.0);
    EXPECT_DOUBLE_EQ(r.blasting->q_for_volume_exchange, 0.0);
    EXPECT_FALSE(tiene(r, "assumed"));
}

// Q_Ex = A x V x N y Q_Te = Vm x A x N sí necesitan el área promedio: si no
// se da, se suponen 12 m² con aviso, y el resultado es el de darla.
TEST(GovernorSeccionNoDada, Anexo38Supone12m2ConAviso) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.num_workers = 10;
    vi.hot_levels = 2;
    BlastingParams b;
    b.blasting_levels = 3;
    vi.blasting_params = b;
    const auto supuesto = g.calculateTotalDemand(vi);
    EXPECT_TRUE(tiene(supuesto, "face_area_m2 not given: 12 m2 assumed for Q_Ex"));
    EXPECT_TRUE(tiene(supuesto, "face_area_m2 not given: 12 m2 assumed for Q_Te"));
    EXPECT_DOUBLE_EQ(supuesto.q_temperature_m3min, 720.0);  // 30 x 12 x 2
    EXPECT_DOUBLE_EQ(supuesto.q_blasting_m3min, 900.0);     // 12 x 25 x 3

    vi.face_area_m2 = 12.0;
    const auto dado = g.calculateTotalDemand(vi);
    EXPECT_FALSE(tiene(dado, "assumed"));
    EXPECT_DOUBLE_EQ(dado.q_total_m3min, supuesto.q_total_m3min);
}

// Anexo 38 num. 2: cuando rige Q_Ex, el gobernante es Q_Ex y no lleva fugas;
// el desglose debe cuadrar con el total. Sin trabajadores el gobernante salía
// 0 con un total de 900.
TEST(GovernorAnexo38, CuandoRigeQExElDesgloseCuadra) {
    VentilationGovernor g{RegulatoryConfig::peru()};
    VentilationInput vi;
    vi.zone_type = ZoneType::GeneralMine;
    vi.face_area_m2 = 12.0;
    BlastingParams b;
    b.blasting_levels = 3;
    vi.blasting_params = b;
    const auto sin_gente = g.calculateTotalDemand(vi);
    EXPECT_DOUBLE_EQ(sin_gente.q_total_m3min, 900.0);
    EXPECT_DOUBLE_EQ(sin_gente.q_governing_m3min, 900.0);
    EXPECT_DOUBLE_EQ(sin_gente.q_leakage_m3min, 0.0);

    // 10 trabajadores: 30 + fugas < 900, sigue rigiendo Q_Ex.
    vi.num_workers = 10;
    const auto con_gente = g.calculateTotalDemand(vi);
    EXPECT_EQ(con_gente.governing_factor, "blasting (Q_Ex, Anexo 38)");
    EXPECT_DOUBLE_EQ(con_gente.q_governing_m3min, 900.0);
    EXPECT_DOUBLE_EQ(con_gente.q_leakage_m3min, 0.0);
    EXPECT_DOUBLE_EQ(con_gente.q_total_m3min, 900.0);
}
