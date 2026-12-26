/**
 * @file atkinson.hpp
 * @brief Resistencia de ramal: ecuación de Atkinson + pérdidas por choque.
 *
 * Fuente de las tablas (NO NORMATIVA: bibliografía de ingeniería):
 * McPherson, M.J., "Subsurface Ventilation Engineering",
 * ed. 2009 (SRK): Cap. 5, Tabla 5.1 (p. 5-6) para k; Apéndice A5 (p. 5-26
 * a 5-38) para choque. k tabulado a densidad estándar 1.2 kg/m³
 * (corrección ρ/1.2, ec. 5.9). Conversión imperial: k[kg/m³] × 5.39e-7 =
 * k[lb·min²/ft⁴]. Ductos: valores de ducto NUEVO — McPherson recomienda
 * añadir ~20% por desgaste (VentPy NO lo aplica en silencio).
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <cmath>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/atmosphere.hpp"
#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

/// Tabla k de Atkinson — McPherson (2009), Cap. 5, Tabla 5.1, p. 5-6.
inline const std::vector<FrictionFactorEntry>& atkinson_friction_factors() {
    static const std::vector<FrictionFactorEntry> table = {
        {AirwayLining::SmoothLined, 0.004,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Smooth concrete lined' (rectangular)"},
        {AirwayLining::Shotcrete, 0.0055,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Shotcrete' (rectangular)"},
        {AirwayLining::UnlinedMinorIrreg, 0.009,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Unlined with minor irregularities only'"},
        {AirwayLining::UnlinedTypical, 0.012,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Unlined, typical conditions no major irregularities'"},
        {AirwayLining::UnlinedRough, 0.016,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Unlined, rough or irregular conditions'"},
        {AirwayLining::ArchedDriftBolted, 0.010,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: Metal mines 'Arch-shaped level drifts, rock bolts and mesh'"},
        {AirwayLining::ArchedRampBolted, 0.014,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: Metal mines 'Arch-shaped ramps, rock bolts and mesh'"},
        {AirwayLining::TimberedCribbed, 0.14,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: Coal mines 'Cribbed entries 0.05 to 0.14' - "
         "the conservative end of the range is adopted"},
        {AirwayLining::DuctFabricCollapsible, 0.0037,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Collapsible fabric ducting (forcing systems only)' - "
         "new duct; add ~20% for wear (note 3 of the table)"},
        {AirwayLining::DuctFlexibleSpiral, 0.011,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Flexible ducting with fully stretched spiral "
         "spring reinforcement' - new duct; add ~20% for wear (note 3)"},
        {AirwayLining::DuctFiberglass, 0.0024,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Fibreglass' - new duct (note 3)"},
        {AirwayLining::DuctSteelSpiral, 0.0021,
         "McPherson (2009), Ch. 5, Table 5.1, p. 5-6: 'Spiral wound galvanized steel' - new duct (note 3)"},
    };
    return table;
}

/// Tabla informativa de factores de choque — McPherson (2009), Apéndice A5
/// (p. 5-26 a 5-38). x solo trae valor en los límites exactos; va sin valor
/// donde el factor sale "por fórmula" o es "manual-only" (ver la nota): un
/// 0 se leería como "sin pérdida". NO incluye Manual.
inline const std::vector<ShockFactorEntry>& shock_factors() {
    static const std::vector<ShockFactorEntry> table = {
        {SingularityType::Exit, 1.0,
         "McPherson (2009), App. A5.2(a), p. 5-28",
         "Exact limit of abrupt expansion with A2 -> infinity: X = (1 - A1/A2)^2 -> 1"},
        {SingularityType::Entrance, 0.5,
         "McPherson (2009), App. A5.2(b), p. 5-28",
         "Exact limit of abrupt contraction with A1 -> infinity: X = 0.5(1 - A2/A1)^2 -> 0.5"},
        {SingularityType::Expansion, std::nullopt,
         "McPherson (2009), App. A5.2(a), p. 5-28",
         "By formula: X = (1 - area_ratio)^2 with area_ratio = A1/A2 in (0,1)"},
        {SingularityType::Contraction, std::nullopt,
         "McPherson (2009), App. A5.2(b), p. 5-28",
         "By formula: X = 0.5*(1 - area_ratio)^2 with area_ratio = A2/A1 in (0,1)"},
        {SingularityType::Bend90, std::nullopt,
         "McPherson (2009), Figs. A5.1-A5.2, p. 5-27",
         "Manual-only v1: the source publishes charts, not constants"},
        {SingularityType::Bend45, std::nullopt,
         "McPherson (2009), Fig. A5.3, p. 5-28",
         "Manual-only v1: angle correction X_theta = X90 * k (chart)"},
        {SingularityType::Junction, std::nullopt,
         "McPherson (2009), App. A5.3, p. 5-28",
         "Manual-only: the formula requires the branch velocities of the network"},
    };
    return table;
}

/// k de la tabla para un tipo de labor. @throws si Manual (k lo pone el usuario).
inline double friction_factor_for(AirwayLining lining) {
    if (lining == AirwayLining::Manual) {
        throw std::invalid_argument(
            "Domain error [VentPy]: AirwayLining::Manual requires "
            "atkinson_k > 0 supplied by the user (there is no table value).");
    }
    for (const auto& e : atkinson_friction_factors()) {
        if (e.lining == lining) return e.k;
    }
    throw std::invalid_argument(
        "[VentPy] friction_factor_for: lining with no table entry");
}

/**
 * @brief Resuelve el factor de choque X de una singularidad.
 *
 * - Exit = 1.0 / Entrance = 0.5: límites exactos de las fórmulas de
 *   expansión/contracción brusca (McPherson A5.2, p. 5-28) con A→∞.
 * - Expansion: X = (1 − area_ratio)² con area_ratio = A1/A2 (A5.2.a).
 * - Contraction: X = 0.5·(1 − area_ratio)² con area_ratio = A2/A1 (A5.2.b).
 * - Bend90/Bend45/Junction: MANUAL-ONLY v1: McPherson solo
 *   publica gráficos (Figs. A5.1–A5.3; corrección por ángulo Xθ = X90·k en
 *   A5.3) y la fórmula de junction (A5.3) exige velocidades de ramales que
 *   solo existen en el contexto de la red. Requieren shock_factor_x > 0.
 * @throws std::invalid_argument si falta el dato requerido.
 */
inline double resolve_shock_factor(const AirwaySingularity& s) {
    switch (s.type) {
        case SingularityType::Exit:     return 1.0;
        case SingularityType::Entrance: return 0.5;
        case SingularityType::Expansion:
        case SingularityType::Contraction: {
            if (!(s.area_ratio > 0.0 && s.area_ratio < 1.0)) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: area_ratio (0 < r < 1) is "
                    "required for Expansion/Contraction (McPherson A5.2).");
            }
            const double d = 1.0 - s.area_ratio;
            return s.type == SingularityType::Expansion ? d * d : 0.5 * d * d;
        }
        case SingularityType::Bend90:
        case SingularityType::Bend45:
        case SingularityType::Junction:
        case SingularityType::Manual: {
            validation::require_positive(s.shock_factor_x,
                "shock_factor_x - Manual shock loss factor (Bend/Junction/Manual)");
            return s.shock_factor_x;
        }
    }
    throw std::invalid_argument("[VentPy] resolve_shock_factor: unknown type");
}

/**
 * @brief Calculador de resistencia de ramal (Atkinson + choque).
 *
 * Unidades: API de caudal en m³/min (consistencia VentPy); internamente la
 * ley cuadrática usa Q en m³/s (ΔP = R·(Q/60)²). R en Ns²/m⁸; ΔP en Pa y
 * mm H₂O (1 mm H₂O = 9.80665 Pa). SIN safety_ceil: R y ΔP crudos (spec).
 */
class AtkinsonCalculator {
public:
    [[nodiscard]] static AirwayResistanceResult calculate_resistance(
        const AirwayParams& p, const AtmosphericParams& atm
    ) {
        validation::require_positive(p.length_m,    "length_m [m] - Branch length");
        validation::require_positive(p.perimeter_m, "perimeter_m [m] - Branch perimeter");
        validation::require_positive(p.area_m2,     "area_m2 [m2] - Branch cross-sectional area");

        AirwayResistanceResult r;
        r.airway_id = p.airway_id;
        // Ninguna sección tiene menos perímetro que el círculo de su misma área
        // (P^2 >= 4*pi*A); 2 % de holgura para secciones circulares redondeadas.
        if (p.perimeter_m * p.perimeter_m <
            0.98 * 4.0 * 3.141592653589793 * p.area_m2) {
            r.warnings.push_back(
                "perimeter_m is smaller than the perimeter of a circle with area "
                "area_m2: check the cross-section (the resistance is underestimated)");
        }

        if (p.lining == AirwayLining::Manual) {
            validation::require_positive(p.atkinson_k,
                "atkinson_k [kg/m3] - Manual k factor (AirwayLining::Manual)");
            r.k_used = p.atkinson_k;
            r.biblio_ref = "user-supplied manual k (referred to rho = 1.2 kg/m3)";
        } else {
            r.k_used = friction_factor_for(p.lining);
            for (const auto& e : atkinson_friction_factors())
                if (e.lining == p.lining) { r.biblio_ref = e.biblio_ref; break; }
        }

        const double pressure_kpa = AtmosphereCalculator::local_pressure_kpa(atm);
        r.air_density_kg_m3 = AtmosphereCalculator::calculate_density_from_pressure_kpa(
            pressure_kpa, atm.dry_bulb_temp_c);

        // McPherson ec. 5.9: R = (k_1.2 · L · per / A³) · ρ/1.2
        r.k_corrected = r.k_used * r.air_density_kg_m3 / 1.2;
        r.r_friction = r.k_corrected * p.length_m * p.perimeter_m /
                       (p.area_m2 * p.area_m2 * p.area_m2);

        // Choque: R_x = X·ρ/(2A²) (McPherson ec. 5.18)
        for (const AirwaySingularity& s : p.singularities) {
            const double x = resolve_shock_factor(s);
            r.r_shock += x * r.air_density_kg_m3 /
                         (2.0 * p.area_m2 * p.area_m2);
        }
        r.r_total = r.r_friction + r.r_shock;
        return r;
    }

    [[nodiscard]] static AirwayResistanceResult calculate(
        const AirwayParams& p, const AtmosphericParams& atm, double q_m3min,
        const RegulatoryConfig& config = RegulatoryConfig::peru()
    ) {
        validation::require_non_negative(q_m3min,
            "q_m3min [m3/min] - Branch airflow");
        AirwayResistanceResult r = calculate_resistance(p, atm);
        r.q_m3min = q_m3min;
        const double q_m3s = q_m3min / 60.0;
        r.velocity_mps = q_m3s / p.area_m2;
        r.pressure_drop_pa = r.r_total * q_m3s * q_m3s;
        r.pressure_drop_mmh2o = r.pressure_drop_pa / 9.80665;

        const double v_mpm = r.velocity_mps * 60.0;
        if (q_m3min > 0.0) {
            if (const auto fuera = airway_velocity_out_of_range(v_mpm, config)) {
                std::ostringstream oss;
                oss << "Velocity " << v_mpm << " m/min " << *fuera;
                r.warnings.push_back(oss.str());
            }
        }
        return r;
    }
};

} // namespace ventpy
