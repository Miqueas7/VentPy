/**
 * @file energy.hpp
 * @brief Energía y costo de un ventilador en un año del plan (P5).
 *
 * Potencia eléctrica P [kW] = (Q/60) × Δp / η / 1000, con η la eficiencia total
 * (ventilador × motor × transmisión) en el punto de operación del año.
 * Energía [MWh] = P × horas / 1000; costo = energía × 1000 × tarifa.
 *
 * Escenario con variador de frecuencia: si la mina pide menos aire que el que
 * entrega el ventilador, la velocidad baja a N = Q_req / Q y, con la misma red,
 * las leyes de afinidad dan Q ∝ N, Δp ∝ N² y P ∝ N³. Supone la eficiencia
 * constante: a baja velocidad el ahorro real es algo menor.
 *
 * Ninguna norma exige este cálculo: es una proyección (criterio de ingeniería).
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class FanEnergyCalculator {
public:
    [[nodiscard]] static FanEnergyProjection project(const FanEnergyParams& p) {
        validation::require_non_negative(p.q_m3min,
            "q_m3min [m3/min] - Fan airflow at the operating point");
        validation::require_non_negative(p.pressure_pa,
            "pressure_pa [Pa] - Fan pressure at the operating point");
        validation::require_in_range(p.efficiency, 1e-9, 1.0,
            "efficiency [-] - Overall efficiency (fan x motor x drive), above 0 and up to 1");
        validation::require_in_range(p.hours_per_year, 0.0, 8784.0,
            "hours_per_year [h] - Operating hours in the year (at most 8784)");
        validation::require_non_negative(p.tariff_per_kwh,
            "tariff_per_kwh [currency/kWh] - Energy tariff (0 = not given)");
        validation::require_non_negative(p.q_required_m3min,
            "q_required_m3min [m3/min] - Airflow the mine needs that year (0 = not given)");

        FanEnergyProjection r;
        r.power_kw = (p.q_m3min / 60.0) * p.pressure_pa / p.efficiency / 1000.0;
        r.energy_mwh = r.power_kw * p.hours_per_year / 1000.0;
        r.has_cost = p.tariff_per_kwh > 0.0;
        if (r.has_cost) {
            r.cost = r.energy_mwh * 1000.0 * p.tariff_per_kwh;
        } else {
            r.warnings.push_back("No tariff_per_kwh: energy only, cost not computed");
        }

        if (p.q_required_m3min > 0.0 && p.q_m3min > 0.0) {
            if (p.q_required_m3min > p.q_m3min) {
                r.warnings.push_back(
                    "The fan does not deliver the airflow the mine needs that year "
                    "(q_required_m3min above q_m3min): no VFD scenario");
            } else {
                const double n = p.q_required_m3min / p.q_m3min;
                r.has_vfd = true;
                r.vfd_speed_pct = 100.0 * n;
                r.vfd_power_kw = r.power_kw * n * n * n;
                r.vfd_energy_mwh = r.vfd_power_kw * p.hours_per_year / 1000.0;
                r.vfd_cost = r.has_cost ? r.vfd_energy_mwh * 1000.0 * p.tariff_per_kwh : 0.0;
            }
        }
        return r;
    }
};

} // namespace ventpy
