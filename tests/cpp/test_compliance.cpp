/**
 * @file test_compliance.cpp
 * @brief Verificación de cumplimiento normativo por tema y norma.
 */

#include <gtest/gtest.h>

#include <map>
#include <string>
#include <utility>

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
    // DS 132, Arts. 274 y 285: son del Título V (minas de carbón); con chile() no rigen.
    for (bool antes : {false, true}) {
        const auto cl = ComplianceCalculator::methane(MethaneSite::Face, 2.1, antes,
                                                      RegulatoryConfig::chile());
        EXPECT_EQ(cl[0].status, S::NotRegulated);
        EXPECT_NE(cl[0].citation.find("Título V"), std::string::npos);
    }
    // DS 132, Art. 141: los 30 m rigen «en las galerías en desarrollo», no en tajos.
    AuxVentilationInput x;
    x.duct_to_face_m = 40.0;
    x.working = WorkingKind::Stope;
    EXPECT_EQ(ComplianceCalculator::auxiliary_ventilation(x, RegulatoryConfig::chile())[0].status,
              S::NotRegulated);
    x.working = WorkingKind::Development;
    EXPECT_EQ(ComplianceCalculator::auxiliary_ventilation(x, RegulatoryConfig::chile())[0].status,
              S::NonCompliant);
    EXPECT_EQ(ComplianceCalculator::methane(MethaneSite::Face, 1.0, false,
                                            RegulatoryConfig::colombia_coal())[0].status,
              S::NonCompliant);                  // «a partir de» 1,0 %
}

namespace {

// Invariantes de toda comprobación: identificada, citada y con el margen del
// lado de su estado (cumple => margen >= 0; no cumple => margen <= 0).
int revisar(const std::vector<ComplianceCheck>& checks) {
    for (const auto& c : checks) {
        EXPECT_FALSE(c.topic.empty());
        EXPECT_FALSE(c.check.empty()) << c.topic;
        if (c.status != S::InsufficientData)
            EXPECT_FALSE(c.citation.empty()) << c.topic << " " << c.check;
        if (!std::isnan(c.margin)) {
            if (c.status == S::Compliant) EXPECT_GE(c.margin, 0.0) << c.topic << " " << c.check;
            if (c.status == S::NonCompliant) EXPECT_LE(c.margin, 0.0) << c.topic << " " << c.check;
        }
        if (c.status == S::Compliant || c.status == S::NonCompliant)
            EXPECT_FALSE(c.comparison.empty()) << c.topic << " " << c.check;
    }
    return static_cast<int>(checks.size());
}

std::vector<RegulatoryConfig> los_presets() {
    return {RegulatoryConfig::peru(),        RegulatoryConfig::chile(),
            RegulatoryConfig::colombia(),    RegulatoryConfig::mexico(),
            RegulatoryConfig::chile_small_mining(), RegulatoryConfig::peru_coal(),
            RegulatoryConfig::colombia_coal(), RegulatoryConfig::mexico_coal(),
            RegulatoryConfig::chile_coal()};
}

}  // namespace

TEST(Compliance, BarridoDeTemasPorNorma) {
    using C = ComplianceCalculator;
    const std::vector<std::optional<double>> valores = {std::nullopt, 0.1, 5.0, 5000.0};
    const std::vector<std::optional<bool>> banderas = {std::nullopt, true, false};
    int n = 0;
    for (const auto& cfg : los_presets()) {
        n += revisar(C::air_balance(1000.0, 950.0, cfg));
        n += revisar(C::air_balance(1000.0, 700.0, cfg));
        for (auto kind : {SurveyKind::InletOutlet, SurveyKind::General})
            for (const auto& v : valores) {
                n += revisar(C::survey_interval(kind, v, v, 4000.0, cfg));
                n += revisar(C::survey_interval(kind, v, std::nullopt, std::nullopt, cfg));
            }
        for (const auto& q : valores)
            for (const auto& b : banderas) n += revisar(C::main_fan_panel(q, b, cfg));
        for (const auto& m : valores)
            for (const auto& g : banderas)
                for (auto ini : {Initiation::Fuse, Initiation::Other})
                    for (bool misfire : {false, true})
                        n += revisar(C::reentry(m, g, ini, misfire, g, cfg));
        for (const auto& v : valores) {
            n += revisar(C::diesel_exhaust({v, v, v, v, v}, cfg));
            n += revisar(C::diesel_ambient({v, v, v, v}, cfg));
            for (auto w : {WorkingKind::Development, WorkingKind::Preparation, WorkingKind::Stope})
                for (const auto& b : banderas) {
                    AuxVentilationInput a;
                    a.single_access = b;
                    a.advance_m = v;
                    a.has_auxiliary_fan = b;
                    a.duct_to_face_m = v;
                    a.working = w;
                    a.emergency_pipe_to_face_m = v;
                    n += revisar(C::auxiliary_ventilation(a, cfg));
                }
            for (auto st : {SilicaType::Quartz, SilicaType::Cristobalite, SilicaType::Tridymite,
                            SilicaType::Tripoli})
                for (bool antracita : {false, true}) {
                    DustMeasurement d;
                    d.inhalable_mgm3 = v;
                    d.respirable_mgm3 = v;
                    d.silica_mgm3 = v;
                    d.silica_type = st;
                    d.anthracite = antracita;
                    d.altitude_masl = 3500.0;
                    n += revisar(C::dust(d, cfg));
                }
            const std::optional<double> ch4 = v ? std::optional<double>(*v / 2.0) : std::nullopt;
            for (auto site : {MethaneSite::Face, MethaneSite::StopeReturn, MethaneSite::MainReturn})
                for (bool antes : {false, true}) n += revisar(C::methane(site, ch4, antes, cfg));
            for (const auto& cat : std::vector<std::optional<CoalCategory>>{
                     std::nullopt, CoalCategory::I, CoalCategory::II, CoalCategory::III})
                for (const auto& b : banderas)
                    n += revisar(C::methane_monitoring(v, b, cat, b, b, ch4, cfg));
            const std::optional<double> vel = v ? std::optional<double>(*v / 10.0) : std::nullopt;
            for (auto zona : {ZoneType::DevelopmentFace, ZoneType::Stope})
                for (bool diesel : {false, true}) {
                    n += revisar(C::air_velocity(vel, std::nullopt, zona, diesel, cfg));
                    n += revisar(C::air_velocity(vel, CoalAirway::Production, zona, diesel, cfg, true));
                }
            for (auto gas : {GasType::CO, GasType::CO2, GasType::NO2, GasType::SO2, GasType::H2S,
                             GasType::CH4, GasType::NO, GasType::O2})
                for (const std::optional<int> veces : {std::optional<int>{}, std::optional<int>{5}}) {
                    GasExposureMeasurement g;
                    g.gas = gas;
                    g.twa = v;
                    g.stel = v;
                    g.peak = v;
                    g.lowest = v;
                    g.hours_day = 10.0;
                    g.excursions_per_day = veces;
                    g.min_gap_min = v;
                    n += revisar(C::gas_exposure(g, cfg));
                }
            DustMeasurement total;
            total.total_mgm3 = v;
            total.altitude_masl = 3500.0;
            n += revisar(C::dust(total, cfg));
            const std::optional<double> temp = v ? std::optional<double>(10.0 + *v / 250.0)
                                                 : std::nullopt;
            for (const auto& wl : std::vector<std::optional<Workload>>{
                     std::nullopt, Workload::Light, Workload::Heavy}) {
                HeatInput h;
                h.wet_bulb_c = temp;
                h.globe_c = temp;
                h.dry_bulb_c = temp;
                h.air_velocity_ms = 1.0;
                h.metabolic_kcalh = 250.0;
                h.exposure_hours = 6.0;
                h.workload = wl;
                n += revisar(C::heat(h, cfg));
            }
        }
    }
    EXPECT_GT(n, 1000);
}

TEST(Compliance, MedidasNegativasSeRechazan) {
    using C = ComplianceCalculator;
    for (const auto& cfg : los_presets()) {
        EXPECT_ANY_THROW((void)C::air_balance(-1.0, 900.0, cfg));
        EXPECT_ANY_THROW((void)C::main_fan_panel(-1.0, true, cfg));
        AuxVentilationInput a;
        a.single_access = true;
        a.advance_m = -5.0;
        EXPECT_ANY_THROW((void)C::auxiliary_ventilation(a, cfg));
        DustMeasurement d;
        d.respirable_mgm3 = -0.1;
        d.inhalable_mgm3 = -0.1;
        EXPECT_ANY_THROW((void)C::dust(d, cfg));
        DustMeasurement t;
        t.total_mgm3 = -1.0;
        EXPECT_ANY_THROW((void)C::dust(t, cfg));
        for (auto gas : {GasType::CO, GasType::O2, GasType::CH4}) {
            GasExposureMeasurement g;
            g.gas = gas;
            g.twa = -1.0;
            EXPECT_ANY_THROW((void)C::gas_exposure(g, cfg));
            g.twa.reset();
            g.excursions_per_day = -1;
            EXPECT_ANY_THROW((void)C::gas_exposure(g, cfg));
        }
        EXPECT_THROW((void)C::methane_monitoring(-1.0, true, CoalCategory::II, true, true,
                                                 0.6, cfg),
                     std::invalid_argument);
    }
}

// DS 132, Título V (minas de carbón): Art. 274 por sitio, Art. 285 antes de tronar.
TEST(Compliance, ChileCarbonMetano) {
    using C = ComplianceCalculator;
    const auto cc = RegulatoryConfig::chile_coal();
    EXPECT_EQ(C::methane(MethaneSite::Face, 2.0, false, cc)[0].status, S::Compliant);
    EXPECT_EQ(C::methane(MethaneSite::Face, 2.1, false, cc)[0].status, S::NonCompliant);
    EXPECT_EQ(C::methane(MethaneSite::MainReturn, 0.8, false, cc)[0].status, S::NonCompliant);
    const auto antes = C::methane(MethaneSite::Face, 1.5, true, cc)[0];
    EXPECT_EQ(antes.status, S::Compliant);   // «no supere» 1,5 %
    EXPECT_NE(antes.citation.find("Art. 285"), std::string::npos);
    EXPECT_EQ(C::methane(MethaneSite::Face, 1.6, true, cc)[0].status, S::NonCompliant);
    const auto general = C::methane(MethaneSite::Face, 1.0, false, RegulatoryConfig::chile())[0];
    EXPECT_EQ(general.status, S::NotRegulated);
    EXPECT_NE(general.notes.find("use chile-coal"), std::string::npos);
}

// DS 594, Art. 66: «Carbón Bituminoso < 5% Cuarzo» 1,7 mg/m³ (fracción respirable), × Fj × Fa.
TEST(Compliance, ChileCarbonPolvo) {
    using C = ComplianceCalculator;
    const auto cc = RegulatoryConfig::chile_coal();
    DustMeasurement d;
    d.respirable_mgm3 = 1.8;
    auto r = C::dust(d, cc)[0];
    EXPECT_DOUBLE_EQ(r.limit, 1.7);
    EXPECT_EQ(r.status, S::NonCompliant);
    EXPECT_NE(r.citation.find("DS 594, Art. 66"), std::string::npos);
    EXPECT_EQ(r.citation.find("DS 024"), std::string::npos);
    d.altitude_masl = 3500.0;
    d.hours_day = 10.0;
    const auto general = C::dust(d, RegulatoryConfig::chile())[0];   // 2,4 × Fj × Fa
    EXPECT_NEAR(C::dust(d, cc)[0].limit, general.limit * 1.7 / 2.4, 1e-12);
    d.anthracite = true;   // el DS 594 no tiene fila de antracita
    r = C::dust(d, cc)[0];
    EXPECT_EQ(r.status, S::NotRegulated);
    EXPECT_NE(r.citation.find("DS 594, Art. 66"), std::string::npos);
}

TEST(Compliance, ChileCarbonVelocidadEsLaDelArt138) {
    const auto v = ComplianceCalculator::air_velocity(0.2, std::nullopt, ZoneType::Stope, true,
                                                      RegulatoryConfig::chile_coal());
    EXPECT_DOUBLE_EQ(v[0].limit, 15.0);
    EXPECT_DOUBLE_EQ(v[1].limit, 150.0);
    EXPECT_NE(v[0].citation.find("Art. 138"), std::string::npos);
}

namespace {
std::map<std::string, ComplianceCheck> por_check(const std::vector<ComplianceCheck>& v) {
    std::map<std::string, ComplianceCheck> m;
    for (const auto& c : v) m[c.check] = c;
    return m;
}
}  // namespace

// Decreto 1886 de 2015, Art. 60: lecturas de metano según la categoría del Art. 58.
TEST(Compliance, MonitoreoMetanoColombia) {
    using C = ComplianceCalculator;
    const auto cc = RegulatoryConfig::colombia_coal();
    auto sin_cat = C::methane_monitoring(60.0, false, std::nullopt, true, true, 0.2, cc);
    ASSERT_EQ(sin_cat.size(), 1u);
    EXPECT_EQ(sin_cat[0].status, S::InsufficientData);
    EXPECT_NE(sin_cat[0].notes.find("coal_category"), std::string::npos);

    auto i = por_check(C::methane_monitoring(300.0, std::nullopt, CoalCategory::I, true,
                                             false, std::nullopt, cc));
    EXPECT_EQ(i["at_shift_start"].status, S::Compliant);
    EXPECT_EQ(i["before_blasting"].status, S::NonCompliant);
    EXPECT_EQ(i["interval"].status, S::NotRegulated);   // num. 1 no fija intervalo
    EXPECT_NE(i["at_shift_start"].citation.find("Art. 60 num. 1"), std::string::npos);

    auto ii = por_check(C::methane_monitoring(120.0, std::nullopt, CoalCategory::II, true,
                                              true, std::nullopt, cc));
    EXPECT_EQ(ii["interval"].status, S::Compliant);
    EXPECT_DOUBLE_EQ(ii["interval"].limit, 120.0);
    EXPECT_EQ(por_check(C::methane_monitoring(121.0, std::nullopt, CoalCategory::II, true, true,
                                              std::nullopt, cc))["interval"].status,
              S::NonCompliant);
    auto falta = por_check(C::methane_monitoring(std::nullopt, std::nullopt, CoalCategory::II,
                                                 std::nullopt, true, std::nullopt, cc));
    EXPECT_EQ(falta["interval"].status, S::InsufficientData);
    EXPECT_EQ(falta["at_shift_start"].status, S::InsufficientData);

    auto iii = por_check(C::methane_monitoring(std::nullopt, false, CoalCategory::III, true,
                                               std::nullopt, std::nullopt, cc));
    EXPECT_EQ(iii["continuous"].status, S::NonCompliant);
    EXPECT_EQ(iii["at_shift_start"].status, S::Compliant);
    EXPECT_NE(iii["continuous"].citation.find("Art. 60 num. 3"), std::string::npos);
    EXPECT_EQ(iii.count("before_blasting"), 0u);
}

// DS 132, Art. 279: «por lo menos cada treinta (30) minutos»; Art. 285 antes de tronar.
TEST(Compliance, MonitoreoMetanoChile) {
    using C = ComplianceCalculator;
    const auto cc = RegulatoryConfig::chile_coal();
    auto r = por_check(C::methane_monitoring(30.0, std::nullopt, std::nullopt, std::nullopt,
                                             true, std::nullopt, cc));
    EXPECT_EQ(r["interval"].status, S::Compliant);
    EXPECT_NE(r["interval"].citation.find("Art. 279"), std::string::npos);
    EXPECT_EQ(r["before_blasting"].status, S::Compliant);
    EXPECT_NE(r["before_blasting"].citation.find("Art. 285"), std::string::npos);
    EXPECT_EQ(C::methane_monitoring(31.0, std::nullopt, std::nullopt, std::nullopt, true,
                                    std::nullopt, cc)[0].status, S::NonCompliant);
    EXPECT_EQ(C::methane_monitoring(std::nullopt, true, std::nullopt, std::nullopt, true,
                                    std::nullopt, cc)[0].status, S::InsufficientData);
}

// DS 024-2016-EM, Art. 259 b): en zona gaseada (> 0,5 %) el metano cada hora.
TEST(Compliance, MonitoreoMetanoPeru) {
    using C = ComplianceCalculator;
    const auto pc = RegulatoryConfig::peru_coal();
    auto f = [&](std::optional<double> intervalo, std::optional<double> ch4) {
        return C::methane_monitoring(intervalo, std::nullopt, std::nullopt, std::nullopt,
                                     std::nullopt, ch4, pc);
    };
    EXPECT_EQ(f(60.0, 0.6)[0].status, S::Compliant);
    EXPECT_EQ(f(61.0, 0.6)[0].status, S::NonCompliant);
    EXPECT_NE(f(61.0, 0.6)[0].citation.find("Art. 259 lit. b"), std::string::npos);
    EXPECT_EQ(f(240.0, 0.5)[0].status, S::NotRegulated);   // «superior a» 0,5 %
    EXPECT_EQ(f(60.0, std::nullopt)[0].status, S::InsufficientData);
    EXPECT_EQ(f(std::nullopt, 0.6)[0].status, S::InsufficientData);
}

// NOM-032-STPS-2008: 8.2.13.2 (inicio, durante y fin de turno) y 7.10 a) y b) antes de disparar.
TEST(Compliance, MonitoreoMetanoMexico) {
    using C = ComplianceCalculator;
    auto r = por_check(C::methane_monitoring(90.0, std::nullopt, std::nullopt, false, true,
                                             std::nullopt, RegulatoryConfig::mexico_coal()));
    EXPECT_EQ(r["at_shift_start"].status, S::NonCompliant);
    EXPECT_NE(r["at_shift_start"].citation.find("8.2.13.2"), std::string::npos);
    EXPECT_EQ(r["before_blasting"].status, S::Compliant);
    EXPECT_NE(r["before_blasting"].citation.find("7.10"), std::string::npos);
    EXPECT_EQ(r["interval"].status, S::NotRegulated);
}

TEST(Compliance, MonitoreoMetanoFueraDelCarbonNoRegulado) {
    using C = ComplianceCalculator;
    const std::pair<RegulatoryConfig, const char*> casos[] = {
        {RegulatoryConfig::peru(), "use peru-coal"},
        {RegulatoryConfig::chile(), "use chile-coal"},
        {RegulatoryConfig::chile_small_mining(), "use chile-coal"},
        {RegulatoryConfig::colombia(), "use colombia-coal"},
        {RegulatoryConfig::mexico(), "use mexico-coal"}};
    for (const auto& [cfg, nota] : casos) {
        const auto r = C::methane_monitoring(30.0, true, CoalCategory::III, true, true, 2.0, cfg);
        ASSERT_EQ(r.size(), 1u);
        EXPECT_EQ(r[0].status, S::NotRegulated);
        EXPECT_NE(r[0].notes.find(nota), std::string::npos) << nota;
    }
}

namespace {

const ComplianceCheck& fila(const std::vector<ComplianceCheck>& checks, const std::string& name) {
    for (const auto& c : checks)
        if (c.check == name) return c;
    ADD_FAILURE() << "falta la fila " << name;
    static const ComplianceCheck vacia;
    return vacia;
}

}  // namespace

TEST(ComplianceGases, ChileFjCorrigeElLpp) {
    GasExposureMeasurement g;
    g.gas = GasType::CO;
    g.twa = 32.0;
    g.hours_day = 10.0;   // Fj = 8/10 x 14/16 = 0,70 -> 44 x 0,70 = 30,8 ppm
    const auto r = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::chile());
    const auto& twa = fila(r, "twa");
    EXPECT_NEAR(twa.limit, 30.8, 1e-9);
    EXPECT_EQ(twa.unit, "ppm");
    EXPECT_EQ(twa.status, S::NonCompliant);
    EXPECT_NE(twa.citation.find("Art. 66"), std::string::npos);
    EXPECT_NE(twa.citation.find("Art. 62"), std::string::npos);
    EXPECT_EQ(fila(r, "stel").status, S::NotRegulated);      // el CO no tiene LPT
    EXPECT_EQ(fila(r, "ceiling").status, S::NotRegulated);   // ni límite absoluto (Art. 61)
    // pequeña minería usa la misma tabla
    EXPECT_NEAR(fila(ComplianceCalculator::gas_exposure(g, RegulatoryConfig::chile_small_mining()),
                     "twa").limit, 30.8, 1e-9);
}

TEST(ComplianceGases, ColombiaBriefScala) {
    GasExposureMeasurement g;
    g.gas = GasType::H2S;
    g.twa = 0.6;
    g.stel = 4.0;
    g.hours_day = 12.0;   // (8/12)(12/16) = 0,5 -> 1 ppm x 0,5
    const auto r = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::colombia());
    EXPECT_NEAR(fila(r, "twa").limit, 0.5, 1e-9);
    EXPECT_EQ(fila(r, "twa").status, S::NonCompliant);
    EXPECT_NE(fila(r, "twa").citation.find("par. 2"), std::string::npos);
    EXPECT_DOUBLE_EQ(fila(r, "stel").limit, 5.0);            // el STEL no se corrige
    EXPECT_EQ(fila(r, "stel").status, S::Compliant);
    g.gas = GasType::SO2;                                   // solo STEL
    EXPECT_EQ(fila(ComplianceCalculator::gas_exposure(g, RegulatoryConfig::colombia()), "twa")
                  .status, S::NotRegulated);
}

TEST(ComplianceGases, PeruSinMetodoYMexicoNom010) {
    GasExposureMeasurement g;
    g.gas = GasType::NO2;
    g.twa = 2.9;
    g.hours_day = 12.0;
    const auto pe = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::peru());
    EXPECT_DOUBLE_EQ(fila(pe, "twa").limit, 3.0);            // Perú: factor 1,0 con nota
    EXPECT_EQ(fila(pe, "twa").status, S::Compliant);
    EXPECT_NE(fila(pe, "twa").notes.find("no method"), std::string::npos);
    g.gas = GasType::CO;
    g.twa = 18.0;
    g.hours_day = 10.0;   // NOM-010 10.4.1: 0,7 -> 17,5 ppm
    const auto mx = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::mexico());
    EXPECT_NEAR(fila(mx, "twa").limit, 17.5, 1e-9);
    EXPECT_EQ(fila(mx, "twa").status, S::NonCompliant);
    g.peak = 60.0;        // NOM-032, 8.1.12.13: nadie expuesto sobre 50 ppm
    const auto mc = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::mexico_coal());
    EXPECT_DOUBLE_EQ(fila(mc, "ceiling").limit, 50.0);
    EXPECT_EQ(fila(mc, "ceiling").status, S::NonCompliant);
}

TEST(ComplianceGases, ExcursionesChileYStel) {
    GasExposureMeasurement g;
    g.gas = GasType::CO;
    g.peak = 230.0;       // sin LPT: 5 x 44 = 220
    g.excursions_per_day = 5;
    g.min_gap_min = 45.0;
    const auto cl = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::chile());
    EXPECT_DOUBLE_EQ(fila(cl, "excursion_peak").limit, 220.0);
    EXPECT_EQ(fila(cl, "excursion_peak").status, S::NonCompliant);
    EXPECT_NE(fila(cl, "excursion_peak").citation.find("Art. 60"), std::string::npos);
    EXPECT_DOUBLE_EQ(fila(cl, "excursions_per_day").limit, 4.0);
    EXPECT_EQ(fila(cl, "excursions_per_day").status, S::NonCompliant);
    EXPECT_DOUBLE_EQ(fila(cl, "excursion_gap").limit, 60.0);
    EXPECT_EQ(fila(cl, "excursion_gap").status, S::NonCompliant);
    g.gas = GasType::NO2; // con LPT: el exceso no pasa el LPT (5 ppm)
    g.peak = 6.0;
    EXPECT_DOUBLE_EQ(fila(ComplianceCalculator::gas_exposure(g, RegulatoryConfig::chile()),
                          "excursion_peak").limit, 5.0);
    // Perú, Colombia y México: 4 por jornada y 60 min solo para gases con STEL.
    g.excursions_per_day = 4;
    g.min_gap_min = 60.0;
    for (const auto& cfg : {RegulatoryConfig::peru(), RegulatoryConfig::colombia(),
                            RegulatoryConfig::mexico()}) {
        g.gas = GasType::CO2;
        const auto r = ComplianceCalculator::gas_exposure(g, cfg);
        EXPECT_EQ(fila(r, "excursions_per_day").status, S::Compliant);
        EXPECT_EQ(fila(r, "excursion_gap").status, S::Compliant);
        EXPECT_EQ(fila(r, "excursion_peak").status, S::NotRegulated);
        g.gas = GasType::CO;   // sin STEL
        EXPECT_EQ(fila(ComplianceCalculator::gas_exposure(g, cfg), "excursions_per_day").status,
                  S::NotRegulated);
    }
    // sin datos de excursión no salen filas de excursión
    GasExposureMeasurement solo;
    solo.twa = 10.0;
    EXPECT_EQ(ComplianceCalculator::gas_exposure(solo, RegulatoryConfig::chile()).size(), 3u);
}

TEST(ComplianceGases, OxigenoYMetano) {
    GasExposureMeasurement g;
    g.gas = GasType::O2;
    g.lowest = 19.0;
    g.peak = 23.0;
    const auto pe = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::peru());
    ASSERT_EQ(pe.size(), 2u);
    EXPECT_DOUBLE_EQ(fila(pe, "min").limit, 19.5);
    EXPECT_EQ(fila(pe, "min").status, S::NonCompliant);
    EXPECT_DOUBLE_EQ(fila(pe, "ceiling").limit, 22.5);
    EXPECT_EQ(fila(pe, "ceiling").status, S::NonCompliant);
    EXPECT_EQ(fila(pe, "min").unit, "%");
    EXPECT_EQ(fila(ComplianceCalculator::gas_exposure(g, RegulatoryConfig::chile()), "ceiling")
                  .status, S::NotRegulated);
    // NOM-023: el texto fija 18 % (NOM-010, Tabla I.1, nota D), no 19,5 %
    const auto mx = ComplianceCalculator::gas_exposure(g, RegulatoryConfig::mexico());
    EXPECT_DOUBLE_EQ(fila(mx, "min").limit, 18.0);
    EXPECT_EQ(fila(mx, "min").status, S::Compliant);
    g.lowest.reset();
    EXPECT_EQ(fila(ComplianceCalculator::gas_exposure(g, RegulatoryConfig::colombia()), "min")
                  .status, S::InsufficientData);

    GasExposureMeasurement m;
    m.gas = GasType::CH4;
    m.twa = 0.3;
    for (const auto& cfg : los_presets()) {
        const auto r = ComplianceCalculator::gas_exposure(m, cfg);
        // con preajuste de carbón el CH4 va siempre al tema methane (248ae35)
        if (!cfg.coal() && lmp_for(cfg.standard(), GasType::CH4).unit == ConcentrationUnit::PPM) {
            EXPECT_GT(r.size(), 1u);   // límite higiénico (Anexo 15, NOM-010)
            continue;
        }
        ASSERT_EQ(r.size(), 1u);   // % de explosividad: tema methane
        EXPECT_EQ(r[0].status, S::NotRegulated);
        EXPECT_NE(r[0].notes.find("methane"), std::string::npos);
    }
}

TEST(ComplianceGases, PolvoTotalChile) {
    DustMeasurement d;
    d.total_mgm3 = 6.0;
    d.hours_day = 10.0;   // Fj 0,70 -> 8 x 0,70 = 5,6
    const auto cl = ComplianceCalculator::dust(d, RegulatoryConfig::chile());
    ASSERT_EQ(cl.size(), 1u);   // sin respirable: no agrega una fila vacía
    EXPECT_EQ(cl[0].check, "total");
    EXPECT_NEAR(cl[0].limit, 5.6, 1e-9);
    EXPECT_EQ(cl[0].status, S::NonCompliant);
    EXPECT_NE(cl[0].citation.find("Art. 66"), std::string::npos);
    d.hours_day = 8.0;
    d.altitude_masl = 3000.0;   // Fa < 1
    EXPECT_LT(ComplianceCalculator::dust(d, RegulatoryConfig::chile())[0].limit, 8.0);
    for (const auto& cfg : {RegulatoryConfig::peru(), RegulatoryConfig::colombia(),
                            RegulatoryConfig::mexico()}) {
        const auto r = ComplianceCalculator::dust(d, cfg);
        ASSERT_EQ(r.size(), 1u);
        EXPECT_EQ(r[0].check, "total");
        EXPECT_EQ(r[0].status, S::NotRegulated);
    }
    // sin total_mgm3 no aparece la fila
    DustMeasurement resp;
    resp.respirable_mgm3 = 1.0;
    for (const auto& c : ComplianceCalculator::dust(resp, RegulatoryConfig::chile()))
        EXPECT_NE(c.check, "total");
}

// Revisión final 0.5.1: un dato de carbón con un preset general no cambia el veredicto,
// pero la fila lo dice para que nadie crea que se aplicó.
TEST(Compliance, DatoDeCarbonConPresetGeneralDejaNota) {
    using C = ComplianceCalculator;
    DustMeasurement d;
    d.respirable_mgm3 = 1.0;
    d.anthracite = true;
    const std::vector<std::pair<RegulatoryConfig, std::string>> casos = {
        {RegulatoryConfig::peru(), "peru-coal"},
        {RegulatoryConfig::mexico(), "mexico-coal"},
        {RegulatoryConfig::chile(), "chile-coal"}};
    for (const auto& [cfg, preset] : casos) {
        auto r = por_check(C::dust(d, cfg))["respirable"];
        EXPECT_EQ(r.status, S::Compliant) << preset;   // el veredicto no cambia
        EXPECT_NE(r.notes.find("anthracite applies only with " + preset), std::string::npos)
            << preset << ": " << r.notes;
    }
    auto pc = por_check(C::dust(d, RegulatoryConfig::peru_coal()))["respirable"];
    EXPECT_DOUBLE_EQ(pc.limit, 0.4);
    EXPECT_EQ(pc.notes.find("applies only"), std::string::npos);

    for (const auto& cfg : {RegulatoryConfig::peru(), RegulatoryConfig::chile(),
                            RegulatoryConfig::mexico_coal(), RegulatoryConfig::chile_coal()}) {
        const auto v = C::air_velocity(0.5, CoalAirway::Production, ZoneType::DevelopmentFace,
                                       true, cfg);
        EXPECT_NE(v[0].notes.find("coal_airway applies only with colombia"), std::string::npos)
            << v[0].notes;
    }
    const auto co = C::air_velocity(0.5, CoalAirway::Production, ZoneType::DevelopmentFace,
                                    true, RegulatoryConfig::colombia_coal());
    EXPECT_EQ(co[0].notes.find("applies only"), std::string::npos);
}

// Art. 60 num. 3: la Categoría III pide monitoreo continuo; un intervalo dado queda
// como fila no regulada, igual que en la Categoría I.
TEST(Compliance, MonitoreoMetanoColombiaCategoriaIIIConIntervalo) {
    const auto iii = por_check(ComplianceCalculator::methane_monitoring(
        30.0, true, CoalCategory::III, true, std::nullopt, std::nullopt,
        RegulatoryConfig::colombia_coal()));
    ASSERT_EQ(iii.count("interval"), 1u);
    EXPECT_EQ(iii.at("interval").status, S::NotRegulated);
    EXPECT_DOUBLE_EQ(iii.at("interval").measured, 30.0);
    EXPECT_NE(iii.at("interval").citation.find("Art. 60 num. 3"), std::string::npos);
    EXPECT_NE(iii.at("interval").citation.find("continuous"), std::string::npos);
    const auto sin = por_check(ComplianceCalculator::methane_monitoring(
        std::nullopt, true, CoalCategory::III, true, std::nullopt, std::nullopt,
        RegulatoryConfig::colombia_coal()));
    EXPECT_EQ(sin.count("interval"), 0u);
}

// DS 594, Art. 66: notas (3) polvo total y (4) fracción respirable; no hay fracción inhalable.
TEST(Compliance, ChileInhalableCitaLoQueFijaLaNorma) {
    DustMeasurement d;
    d.inhalable_mgm3 = 5.0;
    const auto r = por_check(ComplianceCalculator::dust(d, RegulatoryConfig::chile()))["inhalable"];
    EXPECT_EQ(r.status, S::NotRegulated);
    EXPECT_NE(r.citation.find("no inhalable fraction"), std::string::npos) << r.citation;
    EXPECT_EQ(r.citation.find("VentPy"), std::string::npos);
    EXPECT_EQ(r.notes.find("VentPy"), std::string::npos);
}

// Sin ningún valor de polvo, Perú y México piden las dos fracciones, no solo la inhalable.
TEST(Compliance, PolvoSinDatosPideRespirableEInhalable) {
    for (const auto& cfg : {RegulatoryConfig::peru(), RegulatoryConfig::mexico(),
                            RegulatoryConfig::peru_coal()}) {
        const auto r = por_check(ComplianceCalculator::dust(DustMeasurement{}, cfg));
        ASSERT_EQ(r.count("inhalable"), 1u);
        ASSERT_EQ(r.count("respirable"), 1u);
        EXPECT_EQ(r.at("inhalable").status, S::InsufficientData);
        EXPECT_EQ(r.at("respirable").status, S::InsufficientData);
    }
}
