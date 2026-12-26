/**
 * @file blasting_flow.hpp
 * @brief Cálculo robusto de caudal para dilución de gases de voladura (Q_Exp).
 *
 * El cálculo considera múltiples criterios:
 *
 * 1. DILUCIÓN DE CO A SU LÍMITE DE 8 h:
 *    - CO es el gas más crítico post-voladura
 *    - Q = V_CO / (TWA × t) con el TWA de la norma configurada (Perú 25 ppm)
 *
 * 2. DILUCIÓN DE NOx A SU LÍMITE DE 8 h:
 *    - Gases nitrosos son muy tóxicos
 *    - Se considera como NO2 para cálculo conservador (Perú 3 ppm,
 *      Chile 2,6, Colombia y México 0,2)
 *
 * 3. RECAMBIO VOLUMÉTRICO:
 *    - Renovar el volumen de la labor n veces
 *    - n = factor de recambio (típico 3-5)
 *    - Q = (S × L × n) / t
 *
 * 4. VELOCIDAD MÍNIMA DE BARRIDO:
 *    - 0.3 m/s por defecto (criterio de ingeniería), nunca menos que la
 *      mínima de la norma: Perú 25 m/min con ANFO u otros agentes de voladura
 *      y 20 m/min con dinamita (Art. 248)
 *    - Q = S × v × 60
 *
 * 5. TIEMPO DE DILUCIÓN:
 *    - 30 min por defecto: criterio de ingeniería, ninguna norma lo fija
 *
 * Referencias normativas (Perú, preset por defecto):
 * - DS 024-2016-EM, Art. 240: reingreso solo con gases bajo el Art. 110
 * - DS 024-2016-EM, Art. 246 lit. c: circuito general dividido en ramales
 * - DS 024-2016-EM, Art. 110 + Anexo 15: TWA CO = 25 ppm, NO2 = 3 ppm
 *
 * La cita emitida en `regulation_ref` sigue a `config.standard()` a través de
 * `regulation_reference` (normativa.hpp). El DS 132 chileno NO fija tiempo de
 * dilución ni volumen de gases por kg: el reingreso tras la tronadura lo
 * gobiernan sus Arts. 156, 571 y 585, y los 30 min son criterio de ingeniería.
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <algorithm>
#include <cmath>
#include <sstream>

#include "ventpy/atmosphere.hpp"
#include "ventpy/gas_limits.hpp"
#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

/**
 * @brief Calculador robusto de caudal para dilución de gases de voladura.
 */
class BlastingFlowCalculator {
public:
    /**
     * @brief Calcula el caudal requerido (versión completa).
     *
     * @param params Parámetros de voladura
     * @param atm Parámetros atmosféricos
     * @param config Configuración normativa
     * @return Resultado detallado con múltiples criterios
     */
    [[nodiscard]] static BlastingFlowResult calculate_full(
        const BlastingParams& params,
        const AtmosphericParams& atm,
        const RegulatoryConfig& config
    ) {
        // --- Validaciones críticas ---
        validation::require_positive(params.explosive_kg,
            "explosive_kg [kg] - Explosive quantity per blast");
        validation::require_non_negative(params.dilution_time_min,
            "dilution_time_min [min] - Dilution time (0 = the one of the configuration)");
        // Sección y longitud son opcionales: en 0 no hay recambio
        // volumétrico ni velocidad de barrido, solo dilución de gases.
        validation::require_non_negative(params.face_area_m2,
            "face_area_m2 [m2] - Face cross-section");
        validation::require_non_negative(params.face_length_m,
            "face_length_m [m] - Length of the working");
        validation::require_non_negative(params.gas_volume_per_kg,
            "gas_volume_per_kg [m3/kg] - Gas volume per kg (0 = estimate)");

        return by_contaminant(
            params,
            AtmosphereCalculator::volume_correction_factor(atm),
            config);
    }

    /**
     * @brief Empirical formula Q = 100 x A x a / (d x t).
     *
     * A = explosive [kg], a = gas volume per kg (`gas_volume_per_kg`, or the
     * default of the configuration, 0.04 m3/kg), d = 0.008 % and t = dilution
     * time [min]. With t = 30 it is Q = 16.67 x A. It is the formula the
     * Chilean and Colombian ventilation guides and theses use.
     */
    [[nodiscard]] static BlastingFlowResult calculate_empirical(
        const BlastingParams& params,
        const RegulatoryConfig& config
    ) {
        validation::require_positive(params.explosive_kg,
            "explosive_kg [kg] - Explosive quantity per blast");
        validation::require_non_negative(params.dilution_time_min,
            "dilution_time_min [min] - Dilution time (0 = the one of the configuration)");
        validation::require_non_negative(params.gas_volume_per_kg,
            "gas_volume_per_kg [m3/kg] - Gas volume per kg (0 = default)");
        const double time_min = dilution_time(params, config);
        constexpr double DILUTION_PCT = 0.008;
        constexpr double FP_TOL = 1e-9;
        const double a = params.gas_volume_per_kg > 0.0
            ? params.gas_volume_per_kg : config.default_gas_volume_per_kg();

        BlastingFlowResult result{};
        result.explosive_type = params.explosive_type;
        result.explosive_kg = params.explosive_kg;
        result.dilution_time_min = time_min;
        result.total_gas_volume_m3 = params.explosive_kg * a;
        result.q_blasting = safety_ceil(
            100.0 * params.explosive_kg * a /
            (DILUTION_PCT * time_min) - FP_TOL);
        result.governing_criterion = "empirical formula (100 x A x a / (d x t))";
        result.regulation_ref =
            "Empirical formula Q = 100 x A x a / (d x t), d = 0.008 % "
            "(engineering criterion)";
        return result;
    }

    /**
     * @brief Versión simplificada (compatibilidad con API anterior).
     *
     * Mismo modelo por contaminante que `calculate_full`, sin corrección por
     * altitud (no recibe atmósfera) y sin los criterios de sección si
     * `face_area_m2` o `face_length_m` vienen en 0.
     *
     * `gas_volume_per_kg` no cambia el caudal: solo fija el volumen total de
     * gases que se reporta. Hasta la 0.2.1 seleccionaba una fórmula que
     * dividía ese volumen entre el tiempo de dilución, sin llevarlo a un
     * límite de exposición, y devolvía caudales del orden de 1 m³/min.
     */
    [[nodiscard]] static BlastingFlowResult calculate(
        const BlastingParams& params,
        const RegulatoryConfig& config
    ) {
        validation::require_positive(params.explosive_kg,
            "explosive_kg [kg] - Explosive quantity per blast");
        validation::require_non_negative(params.dilution_time_min,
            "dilution_time_min [min] - Dilution time (0 = the one of the configuration)");
        validation::require_non_negative(params.gas_volume_per_kg,
            "gas_volume_per_kg [m3/kg] - Gas volume per kg (0 = estimate)");
        return by_contaminant(params, 1.0, config);
    }

    /**
     * @brief Q_Ex del total de mina sin equipos diésel (DS 024-2016-EM,
     *        Anexo 38, num. 2 lit. e): Q_Ex = A × V × N.
     *
     * A es `face_area_m2` (área promedio de labores), N es `blasting_levels`
     * y V es la velocidad mínima del Art. 248: 25 m/min con ANFO u otros
     * agentes de voladura, 20 m/min con dinamita, que es explosivo y no
     * agente. Los tipos sin clasificar (`Custom`, `ElectronicDet`) toman 25,
     * el valor más exigente.
     */
    [[nodiscard]] static BlastingFlowResult calculate_annex38(
        const BlastingParams& params
    ) {
        validation::require_positive(params.face_area_m2,
            "face_area_m2 [m2] - Average area of workings (A in Anexo 38)");
        validation::require_positive_int(params.blasting_levels,
            "blasting_levels - Levels being blasted (N in Anexo 38)");

        const double v_mpm = *min_air_velocity_mpm(
            RegulatoryStandard::DS024_Peru, false,
            is_blasting_agent(params.explosive_type));

        BlastingFlowResult result{};
        result.explosive_type = params.explosive_type;
        result.explosive_kg = params.explosive_kg;
        result.q_for_min_velocity =
            params.face_area_m2 * v_mpm * params.blasting_levels;
        result.q_blasting = safety_ceil(result.q_for_min_velocity);
        result.governing_criterion = "anexo 38 (A x V x N)";
        result.regulation_ref =
            "DS 024-2016-EM, Anexo 38 num. 2 lit. e (Q_Ex = A x V x N; V = " +
            std::to_string(static_cast<int>(v_mpm)) +
            " m/min from Art. 248)";
        return result;
    }

private:
    /// Tiempo de dilución: el dado o, en 0, el de la configuración (30 min
    /// en los cuatro presets; criterio de ingeniería, ninguna norma lo fija).
    [[nodiscard]] static double dilution_time(const BlastingParams& params,
                                              const RegulatoryConfig& config) {
        return params.dilution_time_min > 0.0 ? params.dilution_time_min
                                              : config.max_dilution_time();
    }

    /**
     * @brief Modelo por contaminante: dilución de CO y NOx, recambio
     *        volumétrico y velocidad mínima de barrido.
     *
     * Los dos criterios de sección valen 0 si la sección o la longitud no se
     * dieron.
     */
    [[nodiscard]] static BlastingFlowResult by_contaminant(
        const BlastingParams& params,
        double volume_correction,
        const RegulatoryConfig& config
    ) {
        validation::require_non_negative(params.target_co_ppm,
            "target_co_ppm [ppm] - CO target (0 = the standard's TWA)");
        validation::require_non_negative(params.target_nox_ppm,
            "target_nox_ppm [ppm] - NOx target (0 = the standard's TWA)");

        const double time_min = dilution_time(params, config);
        BlastingFlowResult result;
        result.explosive_type = params.explosive_type;
        result.explosive_kg = params.explosive_kg;
        result.dilution_time_min = time_min;
        result.target_co_ppm = params.target_co_ppm > 0.0
            ? params.target_co_ppm
            : dilution_target_ppm(config.standard(), GasType::CO);
        result.target_nox_ppm = params.target_nox_ppm > 0.0
            ? params.target_nox_ppm
            : dilution_target_ppm(config.standard(), GasType::NO2);

        // --- Obtener factores de gases según tipo de explosivo ---
        auto [co_per_kg, nox_per_kg] = get_gas_factors(params);

        // --- Calcular gases generados ---
        result.co_generated_liters = params.explosive_kg * co_per_kg;
        result.nox_generated_liters = params.explosive_kg * nox_per_kg;

        // Volumen total de gases: el declarado por el usuario o, si no,
        // CO + NOx + otros. Es un dato de auditoría: no entra en el caudal.
        double other_gases = params.explosive_kg * 20.0;  // N2, H2O vapor, etc.
        result.total_gas_volume_m3 = (params.gas_volume_per_kg > 0.0)
            ? params.explosive_kg * params.gas_volume_per_kg
            : (result.co_generated_liters + result.nox_generated_liters +
               other_gases) / 1000.0;

        // Volumen de la labor
        result.face_volume_m3 = params.face_area_m2 * params.face_length_m;

        // --- Criterio 1: Dilución de CO a TLV ---
        result.q_for_co_dilution = calculate_q_for_gas(
            result.co_generated_liters,
            result.target_co_ppm,
            time_min,
            28.01  // PM del CO
        ) * volume_correction;

        // --- Criterio 2: Dilución de NOx a TLV ---
        result.q_for_nox_dilution = calculate_q_for_gas(
            result.nox_generated_liters,
            result.target_nox_ppm,
            time_min,
            46.01  // PM del NO2
        ) * volume_correction;

        // --- Criterio 3: Recambio volumétrico ---
        // Factor de recambio: 3 para labores cortas, 5 para largas
        double exchange_factor = (params.face_length_m > 100) ? 5.0 : 3.0;
        result.q_for_volume_exchange = (result.face_volume_m3 * exchange_factor) /
                                       time_min;

        // --- Criterio 4: Velocidad mínima de barrido ---
        // Nunca menos que la mínima de la norma en un frente con este
        // explosivo. El calculador no conoce la flota: toma la mínima
        // condicionada a diésel (México, 8.4.4 b), la más exigente.
        double min_velocity = std::max(
            params.min_velocity_mps,
            get_min_velocity(ZoneType::DevelopmentFace, config.standard(),
                             true, is_blasting_agent(params.explosive_type)));
        result.q_for_min_velocity = params.face_area_m2 * min_velocity * 60.0;

        // --- Tomar el máximo de todos los criterios ---
        result.q_blasting = std::max({
            result.q_for_co_dilution,
            result.q_for_nox_dilution,
            result.q_for_volume_exchange,
            result.q_for_min_velocity
        });

        // Redondeo de seguridad. La tolerancia absorbe el error de punto flotante
        // de pasar m/min a m/s y de vuelta: 20 m2 x 25 m/min son 500, no 501.
        constexpr double FP_TOL = 1e-9;
        result.q_blasting = safety_ceil(result.q_blasting - FP_TOL);

        // Identificar criterio gobernante
        result.governing_criterion = identify_governing(
            result.q_for_co_dilution,
            result.q_for_nox_dilution,
            result.q_for_volume_exchange,
            result.q_for_min_velocity
        );

        // Referencia normativa
        result.regulation_ref = build_regulation_ref(params, config, result);

        return result;
    }

    /**
     * @brief Obtiene factores de gases según tipo de explosivo.
     *
     * @return Tupla [CO L/kg, NOx L/kg]
     */
    [[nodiscard]] static std::tuple<double, double>
    get_gas_factors(const BlastingParams& params) {
        // Si están especificados manualmente, usarlos
        if (params.co_per_kg_liters > 0 && params.nox_per_kg_liters > 0) {
            return {params.co_per_kg_liters, params.nox_per_kg_liters};
        }

        // Usar valores por tipo de explosivo
        switch (params.explosive_type) {
            case ExplosiveType::ANFO:
                return {constants::ANFO_CO_L_PER_KG, constants::ANFO_NOX_L_PER_KG};
            case ExplosiveType::Emulsion:
                return {constants::EMULSION_CO_L_PER_KG, constants::EMULSION_NOX_L_PER_KG};
            case ExplosiveType::Dynamite:
                return {constants::DYNAMITE_CO_L_PER_KG, constants::DYNAMITE_NOX_L_PER_KG};
            case ExplosiveType::WaterGel:
                return {35.0, 8.0};  // Valores típicos hidrogel
            case ExplosiveType::ElectronicDet:
                return {5.0, 2.0};   // Solo detonadores
            default:
                return {constants::ANFO_CO_L_PER_KG, constants::ANFO_NOX_L_PER_KG};
        }
    }

    /**
     * @brief Calcula Q para diluir un gas a su TLV en tiempo t.
     *
     * Fórmula:
     * La concentración final después de dilución:
     * C = V_gas / (Q × t)
     *
     * Para alcanzar C = TLV:
     * Q = V_gas / (TLV × t)
     *
     * Donde V_gas está en litros y TLV en fracción (ppm / 10^6)
     *
     * @param gas_liters Volumen del gas generado [L]
     * @param tlv_ppm Límite de exposición [ppm]
     * @param time_min Tiempo de dilución [min]
     * @param molecular_weight Peso molecular (no usado en esta simplificación)
     * @return Caudal requerido [m³/min]
     */
    [[nodiscard]] static double calculate_q_for_gas(
        double gas_liters,
        double tlv_ppm,
        double time_min,
        [[maybe_unused]] double molecular_weight
    ) {
        if (gas_liters <= 0 || tlv_ppm <= 0 || time_min <= 0) return 0.0;

        // Q = V_gas / (TLV × t)
        // V_gas en L, queremos Q en m³/min
        // TLV en ppm = partes por millón = fracción × 10^6
        double tlv_fraction = tlv_ppm / 1e6;
        double q_lpm = gas_liters / (tlv_fraction * time_min);
        double q_m3min = q_lpm / 1000.0;

        // Factor de seguridad del 20%
        return q_m3min * 1.2;
    }

    /**
     * @brief Identifica cuál criterio gobierna el cálculo.
     */
    [[nodiscard]] static std::string identify_governing(
        double q_co, double q_nox, double q_vol, double q_vel
    ) {
        double max_q = std::max({q_co, q_nox, q_vol, q_vel});

        if (max_q == q_co) return "CO dilution";
        if (max_q == q_nox) return "NOx dilution";
        if (max_q == q_vol) return "volumetric air change";
        return "minimum velocity";
    }

    /**
     * @brief Construye referencia normativa detallada.
     */
    [[nodiscard]] static std::string build_regulation_ref(
        const BlastingParams& params,
        const RegulatoryConfig& config,
        const BlastingFlowResult& result
    ) {
        std::ostringstream oss;
        oss << regulation_reference(RegulatoryTopic::BlastingDilution, config);

        // Advertencia si el tiempo excede el tope configurado. Ninguna norma
        // implementada fija tiempo de dilución: la etiqueta lo declara.
        if (params.dilution_time_min > config.max_dilution_time()) {
            oss << " [WARNING: t=" << params.dilution_time_min
                << "min > " << config.max_dilution_time() << "min ("
                << regulation_reference(
                       RegulatoryTopic::BlastingDilutionTimeLimit, config)
                << ")]";
        }

        oss << " [Governing: " << result.governing_criterion << "]";

        return oss.str();
    }
};

} // namespace ventpy
