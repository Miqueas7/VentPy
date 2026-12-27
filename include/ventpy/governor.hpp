/**
 * @file governor.hpp
 * @brief Motor robusto de cálculo de demanda de ventilación.
 *
 * El "Governor" implementa la lógica de negocio central:
 *
 * Para un FRENTE DE DESARROLLO (Development Face):
 *   Q_total = max(Q_Per, Q_Eq, Q_Exp, Q_Dust, Q_Thermal) + Fugas
 *   El caudal gobernante es el MAYOR de todos los factores.
 *
 * Para la MINA TOTAL (General Mine):
 *   Q_total = Σ(Q_zonas) con sumatoria inteligente de todos los sectores.
 *   Con el DS 024 el total sigue el Anexo 38: Q_T1 = Q_Tr + Q_Ma + Q_Te +
 *   Q_Eq y Q_Fu = 15 % de Q_T1. La voladura no entra si hay equipos diésel
 *   y, si no los hay, rige max(Q_total, Q_Ex = A × V × N).
 *
 * Velocidad en el frente: advierte bajo el mínimo (`get_min_velocity`) y
 * sobre el máximo de la norma (`max_air_velocity_mpm`), sin recortar el
 * caudal requerido.
 *
 * Características robustas:
 * - Correcciones atmosféricas automáticas por altitud
 * - Cálculo de emisiones y dilución por contaminante
 * - Verificación de velocidad mínima
 * - Factor de seguridad configurable
 * - Generación de advertencias automáticas
 *
 * Perú: DS 024-2016-EM, Arts. 246 a 252 y Anexo 38
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/atmosphere.hpp"
#include "ventpy/diesel_flow.hpp"
#include "ventpy/blasting_flow.hpp"
#include "ventpy/leakage_flow.hpp"
#include "ventpy/methane.hpp"
#include "ventpy/personnel_flow.hpp"
#include "ventpy/dust_flow.hpp"
#include "ventpy/thermal_flow.hpp"
#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"

namespace ventpy {

/**
 * @brief Parámetros de entrada completos para el cálculo.
 */
struct VentilationInput {
    ZoneType zone_type = ZoneType::DevelopmentFace;

    // Parámetros atmosféricos (requerido para cálculos precisos)
    AtmosphericParams atmospheric;

    // Geometría de la labor
    /// Section of the working [m2]; 0 = not given (no minimum-velocity airflow)
    double face_area_m2 = 0.0;
    /// Correct the airflow per person and per HP of the standard by air
    /// density at altitude. No standard implemented asks for it.
    bool altitude_correction = false;
    double face_length_m = 100.0;   ///< Longitud de la labor [m]

    // Personal (opcional)
    std::optional<PersonnelParams> personnel;

    // Equipos diésel (opcional)
    std::optional<DieselFleet> diesel_fleet;
    /// Factor de simultaneidad [0-1]. Ninguna norma implementada lo prevé
    /// (con el DS 024, Q_Eq = 3 × HP × Dm × Fu ya lo incluye): con < 1,0 el
    /// Q_Eq queda bajo la norma y el resultado lo advierte.
    double simultaneity_factor = 1.0;

    // Total de mina con el DS 024 (Anexo 38). Sin estos datos el término
    // vale 0 y el resultado advierte que el total no lo incluye.
    /// T de Q_Ma = T × u: producción [t métricas húmedas por guardia]
    std::optional<double> production_t_per_shift;
    /// Consumo de madera [% de la producción] que fija u (Anexo 38 lit. b)
    std::optional<double> timber_consumption_pct;
    /// N de Q_Te = Vm × A × N: niveles con temperatura seca > 23 °C
    /// (A = `face_area_m2`, área promedio de labor; Vm = 30 m/min)
    std::optional<int> hot_levels;

    // Explosivos (opcional: aplica en frentes ciegos)
    std::optional<BlastingParams> blasting_params;

    // Polvo (opcional)
    std::optional<DustParams> dust_params;
    // Carga térmica (opcional)
    std::optional<ThermalParams> thermal_params;

    // Sistema de ductos (opcional: para cálculo de fugas)
    std::optional<DuctParams> duct_params;

    // Factor de fugas simple (si no se especifican duct_params)
    std::optional<double> leakage_factor;

    // Factor de seguridad adicional (>= 1.0; menor es un error)
    double safety_factor = 1.0;

    /// Mina de carbón con una norma general: solo cambia el máximo en tajos
    /// con el Decreto 1886 (Art. 56 par. 2: 4,5 m/s) y el resultado avisa qué
    /// preset de carbón usar. Con un preset de carbón no hace falta.
    bool coal_mine = false;

    /// Metano medido en la labor [% vol]. Con peru-coal, sobre 0,5 % la zona
    /// es gaseada y el caudal por persona se dobla (Art. 259 a); con
    /// colombia-coal y mexico-coal, sobre 1,0 %, y con chile-coal sobre 2 %, solo avisa.
    std::optional<double> ch4_percent;
    /// CO en el escape diésel [ppm]. Con colombia y colombia-coal fija el factor
    /// por HP (Decreto 1886 de 2015, Art. 54 par. 2: 4 si ≤ 800 ppm, 6 si
    /// ≤ 1.200); el Art. 54 es del capítulo general y rige en toda mina
    /// subterránea con maquinaria diésel.
    std::optional<double> diesel_exhaust_co_ppm;
    /// Vía de carbón para la velocidad mínima del Decreto 1886, Art. 56.
    std::optional<CoalAirway> coal_airway;

    // Notas del ingeniero
    std::string notes;

    // === Compatibilidad con API anterior ===
    std::optional<int>    num_workers;      ///< Deprecated: usar personnel
    std::optional<double> altitude_masl;    ///< Deprecated: usar atmospheric
};

/**
 * @brief Motor robusto de cálculo de demanda de ventilación.
 */
class VentilationGovernor {
public:
    /**
     * @brief Constructor con configuración normativa.
     */
    explicit VentilationGovernor(const RegulatoryConfig& config)
        : config_(config) {}

    /**
     * @brief Calcula la demanda total de ventilación (método principal).
     *
     * @param input Parámetros de entrada completos
     * @return Resultado detallado con desglose para auditoría
     */
    [[nodiscard]] VentilationDemandResult calculateTotalDemand(
        const VentilationInput& input
    ) const {
        validation::require_non_negative(input.face_area_m2,
            "face_area_m2 [m2] - Cross-section of the working");
        validation::require_finite(input.safety_factor, "safety_factor");
        if (input.safety_factor < 1.0) {
            throw std::invalid_argument(
                "Domain error [VentPy]: parameter 'safety_factor' must be >= 1.");
        }
        validation::require_positive(input.simultaneity_factor,
                                     "simultaneity_factor");
        validation::require_in_range(input.simultaneity_factor, 0.0, 1.0,
                                     "simultaneity_factor");
        if (input.num_workers.value_or(0) < 0 ||
            (input.personnel && input.personnel->num_workers < 0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: parameter 'num_workers' must be >= 0.");
        }
        if (input.ch4_percent)
            validation::require_in_range(*input.ch4_percent, 0.0, 100.0,
                                         "ch4_percent [% vol]");
        if (input.diesel_exhaust_co_ppm)
            validation::require_non_negative(*input.diesel_exhaust_co_ppm,
                                             "diesel_exhaust_co_ppm [ppm]");

        VentilationDemandResult result;
        result.zone_type = input.zone_type;
        result.standard = config_.standard();
        result.notes = input.notes;
        result.face_area_m2 = input.face_area_m2;
        result.safety_factor_applied = input.safety_factor;

        // Resolver parámetros con compatibilidad hacia atrás
        AtmosphericParams atm = resolve_atmospheric(input);
        PersonnelParams personnel = resolve_personnel(input);

        // Total de mina con el DS 024: rige el Anexo 38.
        const bool annex38 = input.zone_type == ZoneType::GeneralMine &&
                             config_.standard() == RegulatoryStandard::DS024_Peru;
        const bool has_diesel = input.diesel_fleet.has_value() &&
                                !input.diesel_fleet->empty();
        // ANFO u otros agentes de voladura: velocidad mínima del Art. 248.
        const bool blasting_agents = input.blasting_params.has_value() &&
            is_blasting_agent(input.blasting_params->explosive_type);

        // === 1. Correcciones atmosféricas ===
        result.atmospheric = AtmosphereCalculator::calculate_all(atm);

        // === 2. Caudal por Personal (Q_Per) ===
        if (personnel.num_workers > 0) {
            auto per_result = PersonnelFlowCalculator::calculate_full(
                personnel,
                atm,
                input.zone_type,
                0.0,  // the minimum velocity is a term of its own (Q_Vel)
                config_,
                has_diesel,
                blasting_agents,
                input.altitude_correction
            );
            // DS 024-2016-EM, Art. 259 a): zona gaseada, el doble por persona.
            if (gassy_peru_coal(input)) {
                per_result.q_personnel *= 2.0;
                per_result.flow_per_person_corrected *= 2.0;
                per_result.regulation_ref =
                    "DS 024-2016-EM, Art. 259 a) (gassy zone: twice the airflow "
                    "per person of Art. 258 a)";
            }
            result.q_personnel_m3min = per_result.q_personnel;
            result.personnel = per_result;
        }
        add_coal_warnings(result, input);

        // === 3. Caudal por Equipos Diésel (Q_Eq) ===
        if (has_diesel) {
            auto diesel_result = DieselFlowCalculator::calculate_full(
                input.diesel_fleet.value(),
                atm,
                input.simultaneity_factor,
                diesel_config(input, result),
                input.altitude_correction
            );
            result.q_diesel_m3min = diesel_result.q_diesel;
            result.diesel = diesel_result;
            for (const auto& w : diesel_result.warnings)
                result.warnings.push_back("Q_Eq: " + w);
            if (input.simultaneity_factor < 1.0) {
                std::ostringstream oss;
                oss << "Simultaneity factor " << input.simultaneity_factor
                    << " < 1: Q_Eq falls below the minimum of the standard ("
                    << regulation_reference(RegulatoryTopic::DieselHpFactor,
                                            config_)
                    << ", which makes no provision for simultaneity)";
                result.warnings.push_back(oss.str());
            }
        }

        // === 4. Caudal por Explosivos (Q_Exp) ===
        if (input.blasting_params.has_value()) {
            BlastingParams blast = input.blasting_params.value();
            // Completar parámetros si faltan
            if (blast.face_area_m2 <= 0) blast.face_area_m2 = input.face_area_m2;
            if (blast.face_length_m <= 0) blast.face_length_m = input.face_length_m;

            if (annex38 && has_diesel) {
                result.warnings.push_back(
                    "DS 024-2016-EM, Anexo 38 num. 1: with diesel equipment, "
                    "blasting is not included in the mine total");
            } else if (annex38) {
                if (blast.face_area_m2 <= 0) {
                    blast.face_area_m2 = ASSUMED_AREA_M2;
                    result.warnings.push_back(assumed_area_warning("Q_Ex"));
                }
                auto blast_result = BlastingFlowCalculator::calculate_annex38(blast);
                result.q_blasting_m3min = blast_result.q_blasting;
                result.blasting = blast_result;
            } else if (blast.empirical_dilution) {
                auto blast_result =
                    BlastingFlowCalculator::calculate_empirical(blast, config_);
                result.q_blasting_m3min = blast_result.q_blasting;
                result.blasting = blast_result;
            } else {
                // Dilución por contaminante con corrección de altitud.
                auto blast_result =
                    BlastingFlowCalculator::calculate_full(blast, atm, config_);
                result.q_blasting_m3min = blast_result.q_blasting;
                result.blasting = blast_result;
            }
        }

        // === 4b. Caudal por Polvo (Q_polvo) ===
        if (input.dust_params.has_value()) {
            DustParams dust = input.dust_params.value();
            if (dust.face_area_m2 <= 0) dust.face_area_m2 = input.face_area_m2;
            auto dust_result = DustFlowCalculator::calculate(dust, config_, atm);
            result.q_dust_m3min = dust_result.q_dust;
            for (const auto& w : dust_result.warnings)
                result.warnings.push_back("Q_Dust: " + w);
            result.dust = std::move(dust_result);
        }

        // === 4c. Caudal por Carga Térmica (Q_termico) ===
        if (input.thermal_params.has_value()) {
            ThermalParams thermal = input.thermal_params.value();
            if (thermal.face_area_m2 <= 0) thermal.face_area_m2 = input.face_area_m2;
            auto thermal_result = ThermalFlowCalculator::calculate(thermal, atm, config_);
            result.q_thermal_m3min = thermal_result.q_thermal;
            for (const auto& w : thermal_result.warnings)
                result.warnings.push_back("Q_Thermal: " + w);
            result.thermal = std::move(thermal_result);
        }

        // === 4d. Madera y temperatura del Anexo 38 (total de mina peruano) ===
        apply_annex38_terms(result, input, annex38);

        // === 4e. Minimum velocity x section (faces with a given section) ===
        // Only where the standard sets a minimum: NOM-023-STPS-2012 does so
        // where diesel machinery operates (numeral 8.4.4 b) and Decreto 1886
        // only for coal airways (Art. 56, with coal_airway).
        if (input.zone_type != ZoneType::GeneralMine && input.face_area_m2 > 0.0 &&
            min_air_velocity_mpm(config_.standard(), has_diesel,
                                 blasting_agents, input.coal_airway).has_value()) {
            constexpr double FP_TOL = 1e-9;
            // La demanda sale de la mínima de la norma; la de ingeniería por tipo de
            // labor queda solo como aviso de velocidad.
            result.q_velocity_m3min = safety_ceil(
                *min_air_velocity_mpm(config_.standard(), has_diesel, blasting_agents,
                                      input.coal_airway) *
                input.face_area_m2 - FP_TOL);
        }

        // Under Decreto 1886 and NOM-023 the dilution of every blasting gas
        // to its limit is a re-entry condition, not a simultaneous demand:
        // it is reported and left out. The empirical formula does count.
        const bool blasting_info_only =
            result.q_blasting_m3min > 0.0 && !annex38 &&
            !input.blasting_params->empirical_dilution &&
            (config_.standard() == RegulatoryStandard::D1886_Colombia ||
             config_.standard() == RegulatoryStandard::NOM023_Mexico ||
             config_.standard() == RegulatoryStandard::NOM032_Mexico);
        if (blasting_info_only) {
            result.warnings.push_back(
                "Q_Exp = " +
                std::to_string(std::lround(result.q_blasting_m3min)) +
                " m3/min (dilution of blasting gases to their limits) is not "
                "included in the demand: under this standard it is a re-entry "
                "condition (engineering criterion); set empirical_dilution to "
                "count the empirical formula instead");
        }

        // === 5. Lógica de Selección (Governor) ===
        double q_governing = select_governing_flow(
            result, input.zone_type, annex38, blasting_info_only);
        result.q_governing_m3min = q_governing;

        // === 6. Aplicar factor de seguridad ===
        if (input.safety_factor > 1.0) {
            q_governing *= input.safety_factor;
            std::ostringstream fs;   // to_string escribía «1.250000»
            fs << "Safety factor " << input.safety_factor << " applied";
            result.warnings.push_back(fs.str());
        }

        // === 7. Caudal por Fugas (Q_Fug) ===
        if (q_governing > 0.0) {
            LeakageFlowResult leak_result;

            if (input.duct_params.has_value()) {
                leak_result = LeakageFlowCalculator::calculate_full(
                    q_governing, input.duct_params.value(), config_);
            } else {
                leak_result = LeakageFlowCalculator::calculate(
                    q_governing, input.leakage_factor, config_);
            }

            result.q_leakage_m3min = leak_result.q_leakage;
            result.q_at_fan_m3min = leak_result.q_at_fan;
            result.leakage = leak_result;

            // Caudal total = caudal en ventilador
            // 90 x 1.1 = 99.00000000000001: sin la holgura el techo daba 100
            result.q_total_m3min = safety_ceil(leak_result.q_at_fan - 1e-9);
        }

        // Anexo 38 num. 2: sin diésel rige el mayor entre el total con fugas
        // y Q_Ex, que no lleva fugas.
        if (annex38) {
            const double q_ex = result.q_blasting_m3min * input.safety_factor;
            if (q_ex > result.q_total_m3min) {
                // El desglose sigue al total: gobierna Q_Ex, sin fugas.
                result.q_governing_m3min = result.q_blasting_m3min;
                result.q_leakage_m3min = 0.0;
                result.leakage.reset();
                result.q_at_fan_m3min = q_ex;
                result.q_total_m3min = safety_ceil(q_ex - 1e-9);
                result.governing_factor = "blasting (Q_Ex, Anexo 38)";
            }
        }

        // === 8. Conversiones ===
        result.q_total_m3s = result.q_total_m3min * constants::M3MIN_TO_M3S;
        result.q_total_cfm = result.q_total_m3min * constants::M3MIN_TO_CFM;

        // === 9. Verificar velocidad en el frente ===
        if (input.face_area_m2 > 0) {
            result.velocity_at_face_mps = result.q_governing_m3min /
                                          60.0 / input.face_area_m2;

            const double min_vel = get_min_velocity(
                input.zone_type, config_.standard(), has_diesel, blasting_agents,
                input.coal_airway);
            // El total de mina no lleva límites de velocidad. La tolerancia
            // evita que 144 / 60 / 12 = 0,19999… incumpla 0,20 m/s.
            const bool labor = input.zone_type != ZoneType::GeneralMine;
            const auto norm_min = min_air_velocity_mpm(
                config_.standard(), has_diesel, blasting_agents, input.coal_airway);
            // La bandera sigue a la norma; la mínima de ingeniería solo avisa.
            result.velocity_ok = !labor || !norm_min ||
                result.velocity_at_face_mps >= *norm_min / 60.0 - 1e-9;

            if (labor && result.velocity_at_face_mps < min_vel - 1e-9) {
                // Si la mínima de la norma es la que rige, se cita; si rige
                // el valor por tipo de labor, se declara criterio.
                const bool by_norm = norm_min && *norm_min / 60.0 >= min_vel;
                std::ostringstream oss;
                // dos decimales: 15.25 frente a una mínima de 15.24 debe leerse
                oss << "Velocity "
                    << std::round(result.velocity_at_face_mps * 6000.0) / 100.0
                    << " m/min < minimum " << min_vel * 60.0 << " m/min ("
                    << (by_norm
                            ? regulation_reference(
                                  RegulatoryTopic::AirVelocityLimits, config_)
                            : std::string("engineering criterion by type of "
                                          "working"))
                    << ")";
                result.warnings.push_back(oss.str());
            }

            // Solo advierte: el caudal requerido no se recorta.
            const auto max_mpm = max_air_velocity_mpm(
                config_.standard(),
                (input.coal_mine || config_.coal()) &&
                    input.zone_type == ZoneType::Stope);
            const double v_mpm = result.velocity_at_face_mps * 60.0;
            if (input.zone_type != ZoneType::GeneralMine && max_mpm &&
                v_mpm > *max_mpm + 1e-9) {   // justo en el límite no es sobre el límite
                result.velocity_ok = false;
                result.warnings.push_back(
                    "Velocity " + std::to_string(std::lround(v_mpm)) +
                    " m/min > maximum " + std::to_string(std::lround(*max_mpm)) +
                    " m/min (" +
                    regulation_reference(RegulatoryTopic::AirVelocityLimits,
                                         config_) +
                    "): enlarge the cross-section or split the airflow");
            }
        }

        // Con preset de carbón las reglas de carbón ya rigen; con la norma general
        // se avisa qué preset usar.
        if (input.coal_mine && !config_.coal()) {
            result.warnings.push_back(
                config_.standard() == RegulatoryStandard::D1886_Colombia
                    ? "Coal mine: only the 4.5 m/s maximum in stopes is applied "
                      "(Decreto 1886 de 2015, Art. 56 par. 2); use the "
                      "colombia-coal standard for the other coal rules"
                    : config_.standard() == RegulatoryStandard::NOM023_Mexico
                    ? "Coal mine: underground coal mines fall under "
                      "NOM-032-STPS-2008 (numeral 8.1.10.1: 3 m3/min per worker and "
                      "6 m3/min per brake HP; NOM-023-STPS-2012 excludes them, "
                      "numeral 2.2 b); this result uses the NOM-023 factors - use "
                      "the mexico-coal standard"
                    : config_.standard() == RegulatoryStandard::DS024_Peru
                    ? "Coal mine: this result uses the general DS 024-2016-EM "
                      "factors; use the peru-coal standard (Arts. 258 and 259)"
                    : "Coal mine: DS 132, Título V (coal mines) sets no airflow of "
                      "its own (Art. 266), but its methane rules (Arts. 274, 279 and "
                      "285) apply only with the chile-coal standard");
        }

        // === 10. Generar advertencias adicionales ===
        generate_warnings(result, atm);

        return result;
    }

    /**
     * @brief Acceso a la configuración normativa.
     */
    [[nodiscard]] const RegulatoryConfig& config() const noexcept {
        return config_;
    }

private:
    const RegulatoryConfig config_;

    /// DS 024-2016-EM, Art. 259: con más de 0,5 % de metano la zona es gaseada.
    [[nodiscard]] bool gassy_peru_coal(const VentilationInput& input) const {
        return config_.coal() && config_.standard() == RegulatoryStandard::DS024_Peru &&
               input.ch4_percent && *input.ch4_percent > 0.5;
    }

    /// Configuración del caudal diésel: con cualquier preset de Colombia el
    /// factor por HP sale del CO del escape (Decreto 1886 de 2015, Art. 54
    /// par. 2, del capítulo general: no es solo para carbón).
    [[nodiscard]] RegulatoryConfig diesel_config(
        const VentilationInput& input, VentilationDemandResult& result) const {
        if (!(config_.standard() == RegulatoryStandard::D1886_Colombia &&
              input.diesel_exhaust_co_ppm)) {
            return config_;
        }
        const double co = *input.diesel_exhaust_co_ppm;
        if (co <= 800.0) {
            result.warnings.push_back(
                "Q_Eq: 4 m3/min per HP (Decreto 1886 de 2015, Art. 54 par. 2 num. 2:"
                " exhaust CO <= 0.08%)");
            return config_.with_diesel_hp_factor(4.0);
        }
        if (co > 1200.0) {
            result.warnings.push_back(
                "Q_Eq: exhaust CO " + std::to_string(std::lround(co)) +
                " ppm > 0.12%: Decreto 1886 de 2015, Art. 54 par. 2 fixes no factor"
                " above 0.12% CO; 6 m3/min per HP applied (engineering criterion)");
        }
        return config_;
    }

    /// Avisos del metano y de los datos de carbón que la norma activa no usa.
    void add_coal_warnings(VentilationDemandResult& result,
                           const VentilationInput& input) const {
        const bool colombia = config_.standard() == RegulatoryStandard::D1886_Colombia;
        if (input.ch4_percent) {
            const double ch4 = *input.ch4_percent;
            std::ostringstream oss;
            oss << ch4;
            if (!config_.coal()) {
                result.warnings.push_back(
                    "ch4_percent is used only with a coal standard (peru-coal, "
                    "chile-coal, colombia-coal, mexico-coal): ignored");
            } else if (gassy_peru_coal(input)) {
                result.warnings.push_back(
                    "Gassy zone: methane " + oss.str() + "% > 0.5% - airflow per "
                    "person doubled (DS 024-2016-EM, Art. 259 a); measure the "
                    "methane of the return air every hour (Art. 259 b); if there is "
                    "an explosion hazard, remove it at once (c) and evacuate the "
                    "mine until conditions are normal (d)");
            } else if (config_.standard() != RegulatoryStandard::DS024_Peru) {
                // Límite del frente: 1,0 % en Colombia y México, 2 % en Chile (Art. 274).
                const auto [limit, ref] = MethaneCalculator::limit(MethaneSite::Face, config_);
                if (ch4 > limit) {
                    std::ostringstream lim;
                    lim << std::fixed << std::setprecision(1) << limit;
                    result.warnings.push_back("Methane " + oss.str() + "% > " + lim.str() +
                                              "% at the face (" + ref + ")");
                }
            }
        }
        if (input.diesel_exhaust_co_ppm && !colombia) {
            result.warnings.push_back(
                "diesel_exhaust_co_ppm sets the diesel factor only with "
                "Decreto 1886 de 2015 (colombia, colombia-coal; Art. 54 par. 2): "
                "ignored");
        }
        if (input.coal_airway && !colombia) {
            result.warnings.push_back(
                "coal_airway applies only under Decreto 1886 de 2015 (Art. 56): "
                "ignored");
        }
        if (config_.coal() && colombia && !input.coal_airway &&
            input.zone_type != ZoneType::GeneralMine) {
            result.warnings.push_back(
                "coal_airway not given: no minimum velocity of Decreto 1886 de "
                "2015, Art. 56 is applied (give the coal airway of the working)");
        }
    }

    // Área promedio que se supone, con aviso, cuando un término del Anexo 38
    // la necesita (Q_Ex = A x V x N, Q_Te = Vm x A x N) y no se dio.
    static constexpr double ASSUMED_AREA_M2 = 12.0;

    [[nodiscard]] static std::string assumed_area_warning(const char* term) {
        return std::string("face_area_m2 not given: 12 m2 assumed for ") + term +
               " (engineering criterion); give the average area of workings";
    }

    /**
     * @brief Resuelve parámetros atmosféricos con compatibilidad.
     */
    [[nodiscard]] static AtmosphericParams resolve_atmospheric(
        const VentilationInput& input
    ) {
        AtmosphericParams atm = input.atmospheric;

        // Compatibilidad: si se usó altitude_masl directamente
        if (input.altitude_masl.has_value() && atm.altitude_masl == 0.0) {
            atm.altitude_masl = input.altitude_masl.value();
        }

        return atm;
    }

    /**
     * @brief Resuelve parámetros de personal con compatibilidad.
     */
    [[nodiscard]] static PersonnelParams resolve_personnel(
        const VentilationInput& input
    ) {
        if (input.personnel.has_value()) {
            return input.personnel.value();
        }

        // Compatibilidad: si se usó num_workers directamente
        PersonnelParams personnel;
        if (input.num_workers.has_value()) {
            personnel.num_workers = input.num_workers.value();
            personnel.activity = ActivityLevel::Moderate;
        }
        return personnel;
    }

    /**
     * @brief Selecciona el caudal gobernante según tipo de zona.
     */
    [[nodiscard]] double select_governing_flow(
        VentilationDemandResult& result,
        ZoneType zone_type,
        bool annex38,
        bool blasting_info_only
    ) const {
        double q_per = result.q_personnel_m3min;
        double q_eq = result.q_diesel_m3min;
        double q_exp = blasting_info_only ? 0.0 : result.q_blasting_m3min;
        double q_vel = result.q_velocity_m3min;
        double q_dust = result.q_dust_m3min;
        double q_thermal = result.q_thermal_m3min;

        double q_governing = 0.0;

        switch (zone_type) {
            case ZoneType::DevelopmentFace:
            case ZoneType::Stope:
            case ZoneType::Ramp: {
                // Personnel is always added to diesel (DS 132 Art. 132,
                // NOM-023 numeral 8.4.4 a); that sum is compared with the
                // other criteria and with the minimum velocity.
                const double q_occupancy = q_per + q_eq;
                q_governing = std::max(
                    {q_occupancy, q_exp, q_dust, q_thermal, q_vel});

                // Identificar cuál gobierna
                if (q_governing == q_occupancy && q_occupancy > 0) {
                    result.governing_factor =
                        q_eq <= 0 ? "personnel (Q_Per)"
                        : q_per <= 0 ? "diesel (Q_Eq)"
                        : "personnel + diesel (Q_Per + Q_Eq)";
                } else if (q_governing == q_vel && q_vel > 0) {
                    result.governing_factor = "minimum air velocity (Q_Vel)";
                } else if (q_governing == q_exp && q_exp > 0) {
                    result.governing_factor = "blasting (Q_Exp)";
                } else if (q_governing == q_dust && q_dust > 0) {
                    result.governing_factor = "dust (Q_Dust)";
                } else if (q_governing == q_thermal && q_thermal > 0) {
                    result.governing_factor = "thermal (Q_Thermal)";
                } else {
                    result.governing_factor = "none";
                }
                break;
            }

            case ZoneType::GeneralMine:
                // Sumatoria de todos los requerimientos. Con el Anexo 38:
                // Q_Ex no se suma (se compara después con el total), entra
                // Q_Ma, y Q_Te y el balance térmico responden al mismo
                // concepto (aire para la temperatura de confort, Art. 252
                // lit. d), así que rige el mayor de los dos, sin sumarlos.
                // El polvo sigue sumando como criterio de ingeniería.
                if (annex38) {
                    q_governing = q_per + q_eq + result.q_timber_m3min +
                                  std::max(q_thermal, result.q_temperature_m3min) +
                                  q_dust;
                } else {
                    q_governing = q_per + q_eq + q_exp + q_dust + q_thermal;
                }
                result.governing_factor = "summation (mine total)";
                break;
        }

        return q_governing;
    }

    /**
     * @brief Términos Q_Ma y Q_Te del DS 024-2016-EM, Anexo 38 (total de mina).
     *
     * - Q_Ma = T × u (lit. b): T = producción en t métricas húmedas por
     *   guardia; u según el consumo de madera (`timber_production_factor`).
     * - Q_Te = Vm × A × N (lit. c): Vm = 30 m/min (tabla del anexo, labores
     *   con temperatura seca de 24 a 29 °C; la definición de N dice «mayor a
     *   23 °C»), A = área promedio de labor (`face_area_m2`), N = niveles con
     *   temperatura mayor a 23 °C.
     *
     * Sin sus datos el término vale 0 y el resultado advierte que el total no
     * lo incluye. Fuera del total de mina peruano los datos se ignoran con
     * una advertencia.
     */
    void apply_annex38_terms(
        VentilationDemandResult& result,
        const VentilationInput& input,
        bool annex38
    ) const {
        const bool has_production = input.production_t_per_shift.has_value();
        const bool has_timber = input.timber_consumption_pct.has_value();
        if (has_production != has_timber) {
            throw std::invalid_argument(
                "Domain error [VentPy]: Q_Ma (DS 024-2016-EM, Anexo 38 "
                "lit. b) requires production_t_per_shift and "
                "timber_consumption_pct together.");
        }
        const bool has_hot_levels = input.hot_levels.has_value();

        if (!annex38) {
            if (has_production || has_hot_levels) {
                result.warnings.push_back(
                    "Q_Ma and Q_Te (DS 024-2016-EM, Anexo 38) apply only to the "
                    "mine total under DS 024: ignored");
            }
            return;
        }

        if (has_production) {
            validation::require_non_negative(*input.production_t_per_shift,
                "production_t_per_shift [t/shift] - Production (T in Q_Ma)");
            const double u = timber_production_factor(*input.timber_consumption_pct);
            // Tolerancia FP sustractiva (mismo patrón que caudal_polvo.hpp):
            // 100 × 0,6 no debe redondear a 61 por un artefacto binario.
            constexpr double FP_TOL = 1e-9;
            result.q_timber_m3min = std::max(
                0.0, safety_ceil(*input.production_t_per_shift * u - FP_TOL));
        } else {
            result.warnings.push_back(
                "DS 024-2016-EM, Anexo 38 lit. b: the total does not include Q_Ma "
                "(timber consumption); production_t_per_shift and "
                "timber_consumption_pct are missing");
        }

        if (has_hot_levels) {
            validation::require_non_negative(
                static_cast<double>(*input.hot_levels),
                "hot_levels - Levels with temperature > 23 C (N in Q_Te)");
            double area = input.face_area_m2;
            if (*input.hot_levels > 0 && area <= 0) {
                area = ASSUMED_AREA_M2;
                result.warnings.push_back(assumed_area_warning("Q_Te"));
            }
            constexpr double VM_MPM = 30.0;  // Anexo 38 lit. c; Art. 252 lit. d
            result.q_temperature_m3min =
                safety_ceil(VM_MPM * area * *input.hot_levels);
        } else {
            result.warnings.push_back(
                "DS 024-2016-EM, Anexo 38 lit. c: the total does not include Q_Te "
                "(temperature in workings); hot_levels is missing");
        }
    }

    /**
     * @brief Genera advertencias basadas en los resultados.
     */
    void generate_warnings(
        VentilationDemandResult& result,
        const AtmosphericParams& atm
    ) const {
        // Advertencia por altitud extrema
        if (atm.altitude_masl > 4500.0) {
            result.warnings.push_back(
                "EXTREME ALTITUDE (>" + std::to_string(static_cast<int>(atm.altitude_masl)) +
                " m a.s.l.): check working conditions");
        }

        // Advertencia si no hay caudal calculado
        if (result.q_total_m3min <= 0.0) {
            result.warnings.push_back(
                "No airflow demand calculated. "
                "Check the input parameters.");
        }

        // Advertencia por fugas elevadas
        if (result.leakage.has_value() &&
            result.leakage->total_leakage_factor > 0.30) {
            result.warnings.push_back(
                "High leakage (" +
                std::to_string(static_cast<int>(result.leakage->total_leakage_factor * 100)) +
                "%): check the duct system");
        }
    }
};

} // namespace ventpy
