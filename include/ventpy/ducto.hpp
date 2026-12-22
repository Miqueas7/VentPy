/**
 * @file ducto.hpp
 * @brief Dimensionamiento de ducto de ventilación auxiliar.
 *
 * NOTA DE CAPAS: atkinson.hpp es un header de
 * física base (tablas k/X + resistencia de conducto), no un calculador de
 * caudal de demanda; ducto.hpp lo incluye para no duplicar la física. La
 * cadena sigue siendo acíclica: types → atmosphere → atkinson → ducto.
 *
 * Defaults ingenieriles (NO normativos): velocidad máxima
 * de ducto 20 m/s; diámetros comerciales {0.30, 0.40, 0.50, 0.60, 0.76,
 * 0.91, 1.07, 1.22} m (12"–48").
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <algorithm>
#include <cmath>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/atkinson.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class DuctSizingCalculator {
public:
    /// Técnico: menor diámetro comercial con v ≤ vmax y ΔP ≤ presión disponible.
    [[nodiscard]] static DuctSizingResult calculate(
        const DuctSizingParams& p, const AtmosphericParams& atm
    ) {
        DuctSizingResult r = evaluate_options(p, atm, nullptr);
        r.selection_criterion = "technical: smallest feasible commercial diameter";
        for (const DuctOptionResult& o : r.options) {
            if (o.rejection_reason.empty()) {
                r.selected_diameter_m = o.diameter_m;
                r.feasible = true;
                break;                        // lista ascendente ⇒ primero = menor
            }
        }
        if (!r.feasible) {
            r.warnings.push_back(
                "No commercial diameter meets the constraints "
                "(check maximum velocity, available pressure or the list of diameters)");
        }
        return r;
    }

    /**
     * @brief Económico: entre los viables, costo total mínimo.
     *
     * Costo energía = ΔP[Pa]·Q[m³/s]/η [W] → kW × horas × tarifa.
     * Costo capital = duct_cost_per_m_per_m_diam × D × L (lineal en D —
     * simplificación documentada; sin NPV/descuento: fuera de alcance).
     */
    [[nodiscard]] static DuctSizingResult calculate_full(
        const DuctSizingParams& p, const AtmosphericParams& atm,
        const EconomicParams& eco
    ) {
        validation::require_positive(eco.energy_cost_per_kwh,
            "energy_cost_per_kwh [USD/kWh] - Energy tariff");
        validation::require_positive(eco.duct_cost_per_m_per_m_diam,
            "duct_cost_per_m_per_m_diam [USD/(m*m)] - Duct cost");
        validation::require_positive(eco.operating_hours,
            "operating_hours [h] - Operating hours");
        validation::require_in_range(eco.fan_efficiency, 1e-9, 1.0,
            "fan_efficiency");

        DuctSizingResult r = evaluate_options(p, atm, &eco);
        r.selection_criterion = "economic: minimum total cost among feasible options";
        const double q_m3s = p.q_m3min / 60.0;
        double best_cost = 0.0;
        for (DuctOptionResult& o : r.options) {
            o.energy_cost = (o.pressure_drop_pa * q_m3s / eco.fan_efficiency)
                            / 1000.0 * eco.operating_hours * eco.energy_cost_per_kwh;
            o.capital_cost = eco.duct_cost_per_m_per_m_diam * o.diameter_m * p.length_m;
            o.total_cost = o.energy_cost + o.capital_cost;
            if (o.rejection_reason.empty() &&
                (!r.feasible || o.total_cost < best_cost)) {
                r.feasible = true;
                best_cost = o.total_cost;
                r.selected_diameter_m = o.diameter_m;
            }
        }
        if (!r.feasible) {
            r.warnings.push_back(
                "No commercial diameter meets the constraints "
                "(check maximum velocity, available pressure or the list of diameters)");
        }
        return r;
    }

private:
    // El costeo economico (calculate_full) reutiliza este evaluador; evaluate_options es compartido.
    [[nodiscard]] static DuctSizingResult evaluate_options(
        const DuctSizingParams& p, const AtmosphericParams& atm,
        const EconomicParams* eco
    ) {
        validation::require_positive(p.q_m3min,  "q_m3min [m3/min] - Duct airflow");
        validation::require_positive(p.length_m, "length_m [m] - Duct length");
        validation::require_non_negative(p.max_velocity_mps,
            "max_velocity_mps [m/s] - Maximum duct velocity (0 = default)");
        validation::require_non_negative(p.available_pressure_pa,
            "available_pressure_pa [Pa] - Available pressure (0 = no constraint)");
        // Tolerancia FP absoluta en fronteras: evita falsos rechazos por
        // artefactos de punto flotante en los limites de velocidad/presion
        constexpr double V_TOL = 1e-9;   // [m/s]
        constexpr double P_TOL = 1e-6;   // [Pa] absorbe artefacto FP; despreciable (~1e-10 de los ΔP típicos)

        const double vmax = p.max_velocity_mps > 0.0 ? p.max_velocity_mps : 20.0;
        std::vector<double> diams = p.diameters_m.empty()
            ? std::vector<double>{0.30, 0.40, 0.50, 0.60, 0.76, 0.91, 1.07, 1.22}
            : p.diameters_m;
        for (double d : diams)
            validation::require_positive(d, "diameters_m [m] - Commercial diameter");
        std::sort(diams.begin(), diams.end());

        DuctSizingResult r;
        r.biblio_ref = "Physics: McPherson (2009) Ch. 5 (Atkinson); project engineering "
                       "defaults (NOT regulatory)";
        const double q_m3s = p.q_m3min / 60.0;

        for (double d : diams) {
            DuctOptionResult o;
            o.diameter_m = d;
            o.area_m2 = 3.14159265358979323846 * d * d / 4.0;
            o.velocity_mps = q_m3s / o.area_m2;

            AirwayParams a;
            a.airway_id = "duct";
            a.length_m = p.length_m;
            a.perimeter_m = 3.14159265358979323846 * d;
            a.area_m2 = o.area_m2;
            a.lining = p.duct_lining;
            a.atkinson_k = p.atkinson_k;
            a.singularities = p.singularities;
            o.r_total = AtkinsonCalculator::calculate_resistance(a, atm).r_total;
            o.pressure_drop_pa = o.r_total * q_m3s * q_m3s;

            o.velocity_ok = o.velocity_mps <= vmax + V_TOL;
            o.pressure_ok = p.available_pressure_pa <= 0.0 ||
                            o.pressure_drop_pa <= p.available_pressure_pa + P_TOL;
            if (!o.velocity_ok) {
                std::ostringstream oss;
                oss << "velocity " << o.velocity_mps << " m/s > maximum " << vmax;
                o.rejection_reason = oss.str();
            } else if (!o.pressure_ok) {
                std::ostringstream oss;
                oss << "pressure drop " << o.pressure_drop_pa << " Pa > available "
                    << p.available_pressure_pa;
                o.rejection_reason = oss.str();
            }
            (void)eco;   // usado por el costeo economico
            r.options.push_back(std::move(o));
        }
        return r;
    }
};

} // namespace ventpy
