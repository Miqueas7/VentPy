/**
 * @file test_methane.cpp
 * @brief Metano: emisión, caudal de dilución y concentración proyectada (P4).
 *
 * E = t/día / 1440 × m³/t; Q = E × k × 100 / (c_lím − c_ingreso) (balance de
 * masa de NIOSH IC 9486). Límites leídos en el texto de cada norma (12/26/2026).
 *   2400 t/día × 6 m³/t -> E = 10 m³/min
 */
#include <gtest/gtest.h>
#include <stdexcept>
#include <string>
#include "ventpy/methane.hpp"

using namespace ventpy;

namespace {
MethaneParams face_10m3min() {
    MethaneParams p;
    p.production_t_day = 2400.0;
    p.specific_emission_m3_t = 6.0;
    p.site = MethaneSite::Face;
    return p;
}
bool has_warning(const MethaneProjection& r, const std::string& text) {
    for (const auto& w : r.warnings) if (w.find(text) != std::string::npos) return true;
    return false;
}
} // namespace

TEST(Methane, EmissionAndDilutionAtAColombianFace) {
    const auto r = MethaneCalculator::project(face_10m3min(), RegulatoryConfig::colombia());
    EXPECT_NEAR(r.emission_m3min, 10.0, 1e-12);
    EXPECT_DOUBLE_EQ(r.limit_pct, 1.0);
    EXPECT_NEAR(r.q_dilution_m3min, 1000.0, 1e-9);
    EXPECT_NE(r.regulation_ref.find("Art. 53"), std::string::npos);
    EXPECT_FALSE(r.has_supplied);
}

TEST(Methane, PeakFactorAndIntakeMethaneRaiseTheAirflow) {
    MethaneParams p = face_10m3min();
    p.peak_factor = 1.5;
    EXPECT_NEAR(MethaneCalculator::project(p, RegulatoryConfig::colombia()).q_dilution_m3min,
                1500.0, 1e-9);
    p.peak_factor = 1.0;
    p.intake_ch4_pct = 0.2;
    EXPECT_NEAR(MethaneCalculator::project(p, RegulatoryConfig::colombia()).q_dilution_m3min,
                1250.0, 1e-9);
}

TEST(Methane, MeanEmissionWarnsAboutPeaks) {
    EXPECT_TRUE(has_warning(
        MethaneCalculator::project(face_10m3min(), RegulatoryConfig::colombia()), "peak"));
    MethaneParams p = face_10m3min();
    p.peak_factor = 1.5;
    EXPECT_FALSE(has_warning(MethaneCalculator::project(p, RegulatoryConfig::colombia()), "peak"));
}

TEST(Methane, LimitsBySiteAndStandard) {
    auto limit = [](MethaneSite site, const RegulatoryConfig& c) {
        MethaneParams p = face_10m3min();
        p.site = site;
        return MethaneCalculator::project(p, c).limit_pct;
    };
    EXPECT_DOUBLE_EQ(limit(MethaneSite::StopeReturn, RegulatoryConfig::colombia()), 1.5);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::MainReturn, RegulatoryConfig::colombia()), 1.0);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::Face, RegulatoryConfig::mexico()), 1.0);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::StopeReturn, RegulatoryConfig::mexico()), 1.5);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::MainReturn, RegulatoryConfig::mexico()), 1.5);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::Face, RegulatoryConfig::chile()), 2.0);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::StopeReturn, RegulatoryConfig::chile()), 0.75);
    EXPECT_DOUBLE_EQ(limit(MethaneSite::MainReturn, RegulatoryConfig::chile()), 0.75);
    for (auto site : {MethaneSite::Face, MethaneSite::StopeReturn, MethaneSite::MainReturn}) {
        EXPECT_DOUBLE_EQ(limit(site, RegulatoryConfig::peru()), 0.5);
    }
}

TEST(Methane, CitationsNameTheArticle) {
    MethaneParams p = face_10m3min();
    EXPECT_NE(MethaneCalculator::project(p, RegulatoryConfig::mexico()).regulation_ref.find(
        "NOM-032-STPS-2008"), std::string::npos);
    EXPECT_NE(MethaneCalculator::project(p, RegulatoryConfig::chile()).regulation_ref.find(
        "Art. 274"), std::string::npos);
    EXPECT_NE(MethaneCalculator::project(p, RegulatoryConfig::peru()).regulation_ref.find(
        "Art. 259"), std::string::npos);
    p.site = MethaneSite::StopeReturn;   // DS 132 no fija el retorno de tajo
    EXPECT_NE(MethaneCalculator::project(p, RegulatoryConfig::chile()).regulation_ref.find(
        "engineering criterion"), std::string::npos);
}

TEST(Methane, SuppliedAirflowGivesConcentrationCoverageAndCategory) {
    MethaneParams p = face_10m3min();
    p.q_supplied_m3min = 1250.0;
    const auto ok = MethaneCalculator::project(p, RegulatoryConfig::colombia());
    EXPECT_TRUE(ok.has_supplied);
    EXPECT_NEAR(ok.concentration_pct, 0.8, 1e-12);
    EXPECT_NEAR(ok.coverage_pct, 125.0, 1e-9);
    EXPECT_FALSE(ok.in_deficit);
    EXPECT_EQ(ok.category.rfind("III", 0), 0u);
    EXPECT_NE(ok.category.find("indicative"), std::string::npos);
    p.q_supplied_m3min = 800.0;
    const auto short_air = MethaneCalculator::project(p, RegulatoryConfig::colombia());
    EXPECT_NEAR(short_air.concentration_pct, 1.25, 1e-12);
    EXPECT_TRUE(short_air.in_deficit);
}

TEST(Methane, ColombianCategoriesAndNoneElsewhere) {
    MethaneParams p;
    p.production_t_day = 1440.0;
    p.specific_emission_m3_t = 1.0;   // 1 m³/min
    p.q_supplied_m3min = 1000.0;      // 0.1 %
    EXPECT_EQ(MethaneCalculator::project(p, RegulatoryConfig::colombia()).category.rfind("II ", 0),
              0u);
    p.specific_emission_m3_t = 0.0;
    EXPECT_EQ(MethaneCalculator::project(p, RegulatoryConfig::colombia()).category.rfind("I ", 0),
              0u);
    EXPECT_EQ(MethaneCalculator::project(p, RegulatoryConfig::mexico()).category, "");
}

TEST(Methane, CalibrationFromAMeasuredReturn) {
    // 1200 m³/min × (0.9 − 0.1) % = 9.6 m³/min, sobre 2400 t/día = 1.6667 t/min
    EXPECT_NEAR(MethaneCalculator::specific_emission(2400.0, 1200.0, 0.9, 0.1), 5.76, 1e-12);
}

TEST(Methane, InvalidInputs) {
    MethaneParams p = face_10m3min();
    p.intake_ch4_pct = 1.0;           // ya en el límite: nada lo diluye
    EXPECT_THROW(MethaneCalculator::project(p, RegulatoryConfig::colombia()),
                 std::invalid_argument);
    p = face_10m3min();
    p.peak_factor = 0.9;
    EXPECT_THROW(MethaneCalculator::project(p, RegulatoryConfig::colombia()),
                 std::invalid_argument);
    p = face_10m3min();
    p.specific_emission_m3_t = -1.0;
    EXPECT_THROW(MethaneCalculator::project(p, RegulatoryConfig::colombia()),
                 std::invalid_argument);
    EXPECT_THROW((void)MethaneCalculator::specific_emission(0.0, 1200.0, 0.9, 0.1),
                 std::invalid_argument);
    EXPECT_THROW((void)MethaneCalculator::specific_emission(2400.0, 1200.0, 0.1, 0.2),
                 std::invalid_argument);
}
