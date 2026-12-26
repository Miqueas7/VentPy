/**
 * @file thermal_flow.hpp
 * @brief Cálculo de caudal por carga térmica (Q_termico).
 *
 * Normativa (Perú, preset por defecto): DS 024-2016-EM, Art. 252.d (mod.
 * DS 023-2017-EM): velocidad mínima de 30 m/min cuando la temperatura seca de
 * la labor está entre 24 y 29°C — único criterio de ventilación térmica
 * citable de la norma vigente. Art. 104 + Anexo 13: remisión a evaluación de
 * estrés térmico (WBGT) cuando la temperatura del aire lo amerite (> 29°C
 * aquí; v1 NO calcula WBGT).
 *
 * La cita emitida en `regulation_ref` sigue a `config.standard()` a través de
 * `regulation_reference` (normativa.hpp). El DS 132 chileno no fija un
 * criterio de ventilación térmica (su Art. 143 remite al DS 594, Arts. 96 a
 * 98, índice TGBH): el piso de 30 m/min se sigue exigiendo —es el resultado
 * conservador y el caudal no cambia— pero la cita lo declara criterio de
 * ingeniería en vez de atribuirlo al DS 132.
 *
 * `target_effective_temp_c` (default 28°C) y `constants::MAX_EFFECTIVE_TEMP_C`
 * (30°C) son objetivos INGENIERILES heredados del derogado DS 055-2010-EM:
 * la norma vigente no fija una temperatura efectiva máxima (verificación
 * negativa: no existe valor normado).
 *
 * Modelo:
 * - Autocompresión: el aire se calienta al descender
 *   (`inlet_temp_bottom = dry_bulb + auto_compression × profundidad/100`).
 * - VRT (temperatura virgen de roca) en profundidad: puramente informativo;
 *   si supera `target + 10°C` se advierte recomendar estudio geotérmico.
 *   `heat_from_rock_kw` v1 = 0 (requiere modelo de transferencia roca-aire —
 *   extensión fuera de alcance; el usuario puede aproximarlo sumándolo a
 *   `heat_from_equipment_kw`/`heat_from_oxidation_kw`).
 * - Carga total = equipos + oxidación (+0 de roca v1). La autocompresión NO
 *   es una fuente de calor en kW: reduce el ΔT disponible (es un cambio de
 *   temperatura del aire de ingreso, no una carga generada en la labor).
 * - ΔT disponible = objetivo − temperatura de entrada. Si ≤ 0.5°C (piso
 *   documentado): infactible por autocompresión ⇒ q_thermal = 0 y
 *   advertencia FUERTE (se requiere refrigeración mecánica) — nunca un
 *   caudal absurdo por división cercana a cero.
 * - Balance sensible: Q = carga_total / (ρ_sitio × cp × ΔT), con
 *   `cp = constants::AIR_CP_KJ_KG_K` y ρ del sitio (mismo ternario
 *   presión/altitud + bulbo seco que atkinson.hpp/ventilador.hpp).
 * - Criterio Art. 252.d: si la temperatura de entrada ∈ [24, 29]°C y hay
 *   sección de labor, se exige además 30 m/min (`face_area × 0.5 × 60`); el
 *   caudal final es el máximo entre balance y este piso. La cita del
 *   Art. 252.d aparece en `regulation_ref` siempre que la temperatura esté en
 *   ese rango, gobierne o no el resultado (documenta la aplicabilidad real
 *   del criterio, no solo cuándo domina numéricamente).
 * - Si la temperatura de entrada > 29°C: advertencia de remisión al Art. 104
 *   + Anexo 13 (estrés térmico WBGT; v1 no lo calcula).
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <algorithm>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/atmosphere.hpp"
#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class ThermalFlowCalculator {
public:
    [[nodiscard]] static ThermalFlowResult calculate(
        const ThermalParams& p, const AtmosphericParams& atm,
        const RegulatoryConfig& config
    ) {
        validate(p, atm);

        ThermalFlowResult r;

        // Autocompresión: temperatura de entrada al fondo de la labor.
        const double inlet_temp_bottom = atm.dry_bulb_temp_c +
            p.auto_compression_c_per_100m * p.depth_below_surface_m / 100.0;
        r.inlet_temp_c = inlet_temp_bottom;
        r.target_temp_c = p.target_effective_temp_c;
        r.heat_from_autocompression_kw = 0.0;  // reduce ΔT, no es carga en kW
        r.heat_from_rock_kw = 0.0;             // v1: sin modelo roca-aire
        r.heat_from_other_kw = 0.0;
        r.heat_from_equipment_kw = p.heat_from_equipment_kw;
        r.heat_from_oxidation_kw = p.heat_from_oxidation_kw;
        r.total_heat_load_kw = p.heat_from_equipment_kw + p.heat_from_oxidation_kw +
            r.heat_from_rock_kw;

        r.delta_t_available = p.target_effective_temp_c - inlet_temp_bottom;

        // VRT en profundidad: informativo (heat_from_rock_kw permanece 0 en v1).
        const double vrt_at_depth = p.virgin_rock_temp_c +
            p.geothermal_gradient_c_per_100m * p.depth_below_surface_m / 100.0;
        if (vrt_at_depth > p.target_effective_temp_c + 10.0) {
            std::ostringstream oss;
            oss << "Virgin rock temperature projected at depth ("
                << vrt_at_depth << " C) exceeds the target + 10 C ("
                << (p.target_effective_temp_c + 10.0)
                << " C): a detailed geothermal study is recommended";
            r.warnings.push_back(oss.str());
        }

        // Tolerancia FP sustractiva antes del ceil: absorbe artefactos de
        // punto flotante sin usar round y sin poder JAMÁS sobre-reportar:
        // ceil(x−eps) ≤ ceil(x); lo máximo que "resta" es < 1e-9 m³/min,
        // por debajo de precisión instrumental.
        constexpr double FP_TOL = 1e-9;

        if (r.delta_t_available <= 0.5) {
            // Piso documentado: infactible por autocompresión — nunca un
            // caudal absurdo por división cercana a cero. Pero el piso legal
            // de velocidad del Art. 252.d (30 m/min con temperatura seca en
            // [24,29] C) NUNCA se descarta: si aplica, sigue siendo exigible
            // aunque el balance térmico sensible sea infactible.
            r.ventilation_feasible = false;
            const bool in_252d_range_infeasible = inlet_temp_bottom >= 24.0;
            if (in_252d_range_infeasible && p.face_area_m2 > 0.0) {
                r.q_thermal = std::max(0.0,
                    safety_ceil(p.face_area_m2 * 0.5 * 60.0 - FP_TOL));
                // sobre 29 C el piso ya no es del Art. 252.d: criterio de ingeniería
                r.regulation_ref = regulation_reference(
                    inlet_temp_bottom <= 29.0
                        ? RegulatoryTopic::ThermalInfeasibleWithFloor
                        : RegulatoryTopic::ThermalInfeasibleNoFloor, config);
                if (inlet_temp_bottom > 29.0) {
                    r.warnings.push_back(
                        "Above 29 C the 30 m/min velocity floor is kept as an "
                        "engineering criterion (the standard sets it for 24 to 29 C)");
                }
            } else {
                r.q_thermal = 0.0;
                r.regulation_ref = regulation_reference(
                    RegulatoryTopic::ThermalInfeasibleNoFloor, config);
            }
            std::ostringstream oss;
            oss << "INFEASIBLE due to autocompression: inlet temperature ("
                << inlet_temp_bottom << " C) leaves an available DT ("
                << r.delta_t_available
                << " C) that is too low (<= 0.5 C) - mechanical "
                   "refrigeration is required; ventilation alone cannot "
                   "reach the target of " << p.target_effective_temp_c
                << " C";
            r.warnings.push_back(oss.str());

            // I2: la remisión al Art. 104 + Anexo 13 (estrés térmico WBGT)
            // aplica por temperatura de entrada, independiente de si el
            // balance térmico es factible o no.
            if (inlet_temp_bottom > 29.0) {
                std::ostringstream oss2;
                oss2 << "Inlet temperature (" << inlet_temp_bottom
                    << " C) exceeds 29 C: refer to a WBGT heat stress "
                       "assessment ("
                    << regulation_reference(
                           RegulatoryTopic::ThermalStressReferral, config)
                    << "; not computed by this calculator)";
                r.warnings.push_back(oss2.str());
            }
            return r;
        }

        // Cerca del piso el caudal se dispara (Q ~ 1/ΔT): se calcula, pero se avisa.
        if (r.delta_t_available < 2.0) {
            std::ostringstream oss;
            oss << "Small temperature margin (" << r.delta_t_available
                << " C between the inlet and the target): the airflow grows "
                   "steeply as the margin closes; consider mechanical refrigeration";
            r.warnings.push_back(oss.str());
        }

        // ρ de sitio: mismo ternario presión/altitud + dry_bulb que
        // atkinson.hpp/ventilador.hpp.
        const double pressure_kpa = AtmosphereCalculator::local_pressure_kpa(atm);
        const double site_density_kg_m3 =
            AtmosphereCalculator::calculate_density_from_pressure_kpa(
                pressure_kpa, atm.dry_bulb_temp_c);

        // Balance sensible: Q [m³/s] = carga_total / (ρ × cp × ΔT).
        const double q_balance_m3s = r.total_heat_load_kw /
            (site_density_kg_m3 * constants::AIR_CP_KJ_KG_K * r.delta_t_available);
        const double q_balance = safety_ceil(q_balance_m3s * 60.0 - FP_TOL);

        // Sobre 29 C el Art. 252.d ya no fija velocidad, pero aire más caliente no
        // puede pedir menos caudal: el piso sigue como criterio de ingeniería.
        const bool in_252d_range = inlet_temp_bottom >= 24.0;
        double q_thermal = q_balance;
        std::string regulation_ref =
            regulation_reference(RegulatoryTopic::ThermalBalance, config);

        if (in_252d_range && p.face_area_m2 > 0.0) {
            const double q_for_velocity_raw = p.face_area_m2 * 0.5 * 60.0;
            const double q_for_velocity = safety_ceil(q_for_velocity_raw - FP_TOL);
            q_thermal = std::max(q_balance, q_for_velocity);
            if (inlet_temp_bottom <= 29.0) {   // sobre 29 C el piso no es del Art. 252.d
                regulation_ref = regulation_reference(
                    RegulatoryTopic::ThermalWithVelocityFloor, config);
            } else if (q_for_velocity > q_balance) {   // el aviso solo si el piso manda
                r.warnings.push_back(
                    "Above 29 C the 30 m/min velocity floor is kept as an engineering "
                    "criterion (the standard sets it for 24 to 29 C)");
            }
        }

        // Clamp cosmetico: evita -0.0 cuando la carga/generacion es 0
        // (safety_ceil(-FP_TOL) puede devolver -0.0).
        r.q_thermal = std::max(0.0, q_thermal);
        r.regulation_ref = regulation_ref;
        if (p.face_area_m2 > 0.0) {
            r.resulting_velocity_mps = (r.q_thermal / 60.0) / p.face_area_m2;
        }

        if (inlet_temp_bottom > 29.0) {
            std::ostringstream oss;
            oss << "Inlet temperature (" << inlet_temp_bottom
                << " C) exceeds 29 C: refer to a WBGT heat stress "
                   "assessment ("
                << regulation_reference(
                       RegulatoryTopic::ThermalStressReferral, config)
                << "; not computed by this calculator)";
            r.warnings.push_back(oss.str());
        }

        return r;
    }

    /**
     * @brief Temperaturas de la labor para el caudal que llega ese año (P2).
     *
     * Roca virgen = roca de superficie + gradiente × profundidad; aire de
     * ingreso con autocompresión; calentamiento = calor / (ρ × Q × cp).
     * Franjas de 24 y 29 °C, las mismas de `calculate`. Es una proyección:
     * sobre 29 °C remite a la evaluación de estrés térmico, no declara
     * incumplimiento.
     */
    [[nodiscard]] static ThermalProjection project(
        const ThermalParams& p, const AtmosphericParams& atm,
        double q_supplied_m3min, const RegulatoryConfig& config
    ) {
        validate(p, atm);
        validation::require_positive(q_supplied_m3min,
            "q_supplied_m3min [m3/min] - Airflow that reaches the working");

        ThermalProjection r;
        const double depth_100m = p.depth_below_surface_m / 100.0;
        r.rock_temp_c = p.virgin_rock_temp_c + p.geothermal_gradient_c_per_100m * depth_100m;
        r.inlet_temp_c = atm.dry_bulb_temp_c + p.auto_compression_c_per_100m * depth_100m;
        const double density = AtmosphereCalculator::calculate_density_from_pressure_kpa(
            AtmosphereCalculator::local_pressure_kpa(atm), atm.dry_bulb_temp_c);
        r.heat_rise_c = (p.heat_from_equipment_kw + p.heat_from_oxidation_kw) /
            (density * q_supplied_m3min / 60.0 * constants::AIR_CP_KJ_KG_K);
        r.air_temp_c = r.inlet_temp_c + r.heat_rise_c;

        if (r.air_temp_c > 29.0) {
            r.band = "above 29 C";
            r.regulation_ref = regulation_reference(RegulatoryTopic::ThermalStressReferral, config);
        } else if (r.air_temp_c >= 24.0) {
            r.band = "24-29 C";
            r.regulation_ref = regulation_reference(RegulatoryTopic::ThermalWithVelocityFloor, config);
        } else {
            r.band = "below 24 C";
            r.regulation_ref = regulation_reference(RegulatoryTopic::ThermalBalance, config);
        }
        if (r.rock_temp_c > r.air_temp_c) {
            std::ostringstream oss;
            oss << std::fixed << std::setprecision(1) << "Virgin rock (" << r.rock_temp_c << " C) is hotter than the estimated air ("
                << r.air_temp_c << " C): the rock adds heat this estimate leaves out, so the "
                   "air temperature is a lower bound";
            r.warnings.push_back(oss.str());
        }
        return r;
    }

private:
    static void validate(const ThermalParams& p, const AtmosphericParams& atm) {
        validation::require_non_negative(p.heat_from_equipment_kw,
            "heat_from_equipment_kw [kW] - Heat from equipment");
        validation::require_non_negative(p.heat_from_oxidation_kw,
            "heat_from_oxidation_kw [kW] - Heat from mineral oxidation");
        validation::require_non_negative(p.depth_below_surface_m,
            "depth_below_surface_m [m] - Depth");
        validation::require_non_negative(p.geothermal_gradient_c_per_100m,
            "geothermal_gradient_c_per_100m [C/100m] - Geothermal gradient");
        validation::require_non_negative(p.auto_compression_c_per_100m,
            "auto_compression_c_per_100m [C/100m] - Autocompression");
        validation::require_positive(p.target_effective_temp_c,
            "target_effective_temp_c [C] - Target temperature");
        validation::require_in_range(p.target_effective_temp_c, 0.0,
            constants::TARGET_TEMP_MAX_C,
            "target_effective_temp_c [C] - Target temperature");
        validation::require_in_range(p.virgin_rock_temp_c,
            constants::ROCK_TEMP_MIN_C, constants::ROCK_TEMP_MAX_C,
            "virgin_rock_temp_c [C] - Virgin rock temperature");
        // se valida aquí porque la temperatura de entrada se usa antes que la densidad
        validation::require_in_range(atm.dry_bulb_temp_c,
            constants::AIR_TEMP_MIN_C, constants::AIR_TEMP_MAX_C,
            "dry_bulb_temp_c [C] - Intake air temperature");
        validation::require_non_negative(p.face_area_m2,
            "face_area_m2 [m2] - Cross-section of the working");
    }
};

} // namespace ventpy
