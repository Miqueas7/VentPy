/**
 * @file coverage.hpp
 * @brief Análisis de déficit/cobertura: caudal medido vs requerido.
 *
 * Capa superior de la cadena de includes (único header autorizado a incluir
 * governor.hpp). Dos niveles, espejo del patrón calculate/calculate_full:
 *  - compare_zone: puro — requerido ya calculado + medición de campo.
 *  - analyze_survey: orquestador — corre el Governor por zona y agrega.
 *
 * Sustento normativo (Perú, preset por defecto):
 *  - DS 024-2016-EM (mod. DS 023-2017-EM), Art. 252: evaluaciones integrales
 *    semestrales; lit. f) cobertura de la demanda de la mina; lit. g)
 *    cobertura de las demandas por labor.
 *  - DS 024-2016-EM, Art. 248 (original): velocidad 20–250 m/min; con ANFO
 *    u otros agentes de voladura, mínimo 25 m/min.
 *
 * La cita y los límites de velocidad siguen a `config.standard()`
 * (`velocity_limits`): Chile 15–150 m/min (DS 132, Art. 138 inc. 3);
 * Colombia máximo 360 m/min (Decreto 1886, Art. 56 par. 1); México mínimo
 * 15,24 m/min (NOM-023-STPS-2012, 8.4.4 b) y sin máximo. Donde la norma no
 * fija mínima (Colombia fuera del carbón) rige 15 m/min como criterio de
 * ingeniería.
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "ventpy/governor.hpp"
#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

/**
 * @brief Zona del levantamiento: demanda (entrada del Governor) + medición.
 *
 * `input.zone_type` NO puede ser GeneralMine: el total de mina lo calcula
 * el propio análisis (evita doble conteo).
 *
 * El zone_name del ZoneSurvey es el que manda en el informe; el de
 * measurement.zone_name se ignora en la ruta analyze_survey.
 */
struct ZoneSurvey {
    std::string zone_name;
    VentilationInput input;
    ZoneMeasurement measurement;
};

/**
 * @brief Calculador de déficit/cobertura.
 */
class CoverageCalculator {
public:
    /**
     * @brief Nivel puro: compara un requerido ya calculado contra la medición.
     *
     * `config` fija la norma de la cita emitida; su valor por defecto es el
     * preset peruano, igual que el constructor por defecto de
     * `RegulatoryConfig`. La ruta `analyze_survey` propaga la suya.
     *
     * @throws std::invalid_argument si la medición no tiene exactamente una
     *         fuente, o ante cualquier dato fuera de dominio.
     */
    [[nodiscard]] static ZoneCoverageResult compare_zone(
        double q_required_m3min,
        const ZoneMeasurement& measurement,
        const CoverageParams& params = {},
        const RegulatoryConfig& config = RegulatoryConfig::peru(),
        bool diesel = true,
        bool coal_stope = false,
        std::optional<CoalAirway> coal_airway = std::nullopt
    ) {
        (void)velocity_limits(params, config, diesel, coal_stope, coal_airway);  // valida params
        validation::require_positive(q_required_m3min,
            "q_required_m3min [m3/min] - Required airflow of the zone");

        const bool has_direct = measurement.q_measured_m3min.has_value();
        const bool has_stations = !measurement.stations.empty();
        if (has_direct == has_stations) {
            throw std::invalid_argument(
                "Domain error [VentPy]: ZoneMeasurement must have "
                "exactly one source (q_measured_m3min OR stations).");
        }

        ZoneCoverageResult r;
        r.zone_name = measurement.zone_name;
        r.q_required_m3min = q_required_m3min;

        if (has_direct) {
            validation::require_non_negative(*measurement.q_measured_m3min,
                "q_measured_m3min [m3/min] - Measured airflow");
            r.q_measured_m3min = *measurement.q_measured_m3min;
        } else {
            for (const AirflowStation& s : measurement.stations) {
                StationResult sr = evaluate_station(s, params, config, diesel, coal_stope,
                                                    coal_airway);
                r.q_measured_m3min += sr.q_station_m3min;
                r.stations.push_back(std::move(sr));
            }
        }

        r.coverage_ratio = r.q_measured_m3min / q_required_m3min;
        // Area x velocity can land a few ulps under the requirement.
        constexpr double FP_TOL = 1e-9;
        const bool flow_ok = r.q_measured_m3min >= q_required_m3min - FP_TOL;
        // Una estación fuera de los límites de velocidad deja la zona sin cumplir.
        for (const StationResult& sr : r.stations) {
            r.velocity_ok = r.velocity_ok && sr.velocity_ok;
        }
        r.compliant = flow_ok && r.velocity_ok;
        r.deficit_m3min = flow_ok
            ? 0.0
            : safety_ceil(q_required_m3min - r.q_measured_m3min);
        r.near_deficit_warning =
            r.compliant && r.coverage_ratio < 1.0 + params.warning_margin;
        r.overventilated = r.coverage_ratio > params.overventilation_factor;
        r.regulation_ref =
            regulation_reference(RegulatoryTopic::CoverageZone, config);
        return r;
    }

    /**
     * @brief Orquestador: corre el Governor por zona y agrega el balance.
     *
     * Cumplimiento estricto (safety-first): `compliant` exige cobertura
     * global (Art. 252.f) Y todas las zonas cubiertas (Art. 252.g).
     *
     * @throws std::invalid_argument si el levantamiento está vacío, hay
     *         nombres de zona duplicados o alguna zona es GeneralMine.
     */
    [[nodiscard]] static MineCoverageResult analyze_survey(
        const std::vector<ZoneSurvey>& zones,
        const RegulatoryConfig& config,
        const CoverageParams& params = {}
    ) {
        (void)velocity_limits(params, config);  // valida params frente a la norma
        if (zones.empty()) {
            throw std::invalid_argument(
                "Domain error [VentPy]: analyze_survey requires at least "
                "one zone (empty survey).");
        }
        std::set<std::string> names;
        for (const ZoneSurvey& z : zones) {
            if (z.input.zone_type == ZoneType::GeneralMine) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: ZoneType::GeneralMine is not "
                    "valid inside the survey (the mine total is "
                    "computed by the analysis; this avoids double counting).");
            }
            if (!names.insert(z.zone_name).second) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: duplicate zone name in "
                    "the survey: '" + z.zone_name + "'.");
            }
        }

        const VentilationGovernor governor{config};
        MineCoverageResult r;
        std::tie(r.velocity_min_mpm, r.velocity_max_mpm) = velocity_limits(params, config);

        for (const ZoneSurvey& z : zones) {
            VentilationDemandResult demand = governor.calculateTotalDemand(z.input);
            if (demand.q_total_m3min <= 0.0) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: zone '" + z.zone_name +
                    "' generates no airflow demand (q_total = 0) - check "
                    "its VentilationInput (workers/fleet/blasting).");
            }
            // Diésel y carbón de la zona, como en la demanda: NOM-023 8.4.4 b)
            // (mínimo con diésel) y Decreto 1886 Art. 56 par. 2 (tajos de carbón).
            const bool diesel = z.input.diesel_fleet.has_value() &&
                                !z.input.diesel_fleet->empty();
            const bool coal_stope = (z.input.coal_mine || config.coal()) &&
                                    z.input.zone_type == ZoneType::Stope;
            ZoneCoverageResult zr = compare_zone(
                demand.q_total_m3min, z.measurement, params, config,
                diesel, coal_stope, z.input.coal_airway);
            for (const std::string& w : demand.warnings) {
                if (w.rfind("Coal mine:", 0) == 0) {
                    r.warnings.push_back("Zone '" + z.zone_name + "': " + w);
                }
            }
            zr.zone_name = z.zone_name;
            zr.demand = demand;

            r.q_required_total_m3min += zr.q_required_m3min;
            r.q_measured_total_m3min += zr.q_measured_m3min;

            if (zr.deficit_m3min > 0.0) {
                std::ostringstream oss;
                oss << "Zone '" << z.zone_name << "': DEFICIT of "
                    << zr.deficit_m3min << " m3/min (coverage "
                    << (zr.coverage_ratio * 100.0) << "%) - "
                    << regulation_reference(
                           RegulatoryTopic::CoverageZone, config);
                r.warnings.push_back(oss.str());
            } else if (zr.near_deficit_warning) {
                std::ostringstream oss;
                oss << "Zone '" << z.zone_name << "': marginal coverage ("
                    << (zr.coverage_ratio * 100.0)
                    << "%) below the engineering margin";
                r.warnings.push_back(oss.str());
            }
            if (zr.overventilated) {
                std::ostringstream oss;
                oss << "Zone '" << z.zone_name << "': over-ventilated ("
                    << (zr.coverage_ratio * 100.0)
                    << "%) - possible energy waste";
                r.warnings.push_back(oss.str());
            }
            for (const StationResult& sr : zr.stations) {
                if (!sr.warning.empty()) {
                    r.warnings.push_back("Zone '" + z.zone_name + "', " + sr.warning);
                }
            }
            r.zones.push_back(std::move(zr));
        }

        r.coverage_ratio = r.q_measured_total_m3min / r.q_required_total_m3min;
        // misma holgura que en la zona: el veredicto no puede diferir
        r.global_compliant =
            r.q_measured_total_m3min >= r.q_required_total_m3min - 1e-9;
        r.all_zones_compliant = true;
        for (const ZoneCoverageResult& zr : r.zones) {
            if (!zr.compliant) { r.all_zones_compliant = false; break; }
        }
        r.compliant = r.global_compliant && r.all_zones_compliant;
        r.deficit_total_m3min = r.global_compliant
            ? 0.0
            : safety_ceil(r.q_required_total_m3min - r.q_measured_total_m3min);
        r.regulation_ref =
            regulation_reference(RegulatoryTopic::CoverageMine, config);
        return r;
    }

    /**
     * @brief Límites de velocidad efectivos [m/min]: {mínimo, máximo}.
     *
     * Parten de la norma de `config` (`min_air_velocity_mpm`, contando con
     * que puede operar maquinaria diésel, y `max_air_velocity_mpm`). Un valor
     * positivo en `CoverageParams` solo endurece el límite: el mínimo
     * efectivo es el mayor y el máximo efectivo el menor. Sin máximo en la
     * norma ni en `params`, el máximo es +infinito. Sin mínimo en la norma
     * rige 15 m/min (criterio de ingeniería) salvo que `params` fije otro.
     *
     * @throws std::invalid_argument si el mínimo efectivo no es menor que el
     *         máximo efectivo.
     */
    [[nodiscard]] static std::pair<double, double> velocity_limits(
        const CoverageParams& params,
        const RegulatoryConfig& config = RegulatoryConfig::peru(),
        bool diesel = true,
        bool coal_stope = false,
        std::optional<CoalAirway> coal_airway = std::nullopt
    ) {
        validate_params(params);
        const auto norm_min = min_air_velocity_mpm(
            config.standard(), diesel, params.anfo_or_blasting_agents, coal_airway);
        const auto norm_max = max_air_velocity_mpm(config.standard(), coal_stope);

        double v_min = norm_min.value_or(
            params.min_velocity_mpm > 0.0
                ? 0.0
                : constants::MIN_VELOCITY_DEVELOPMENT_MPS * 60.0);
        v_min = std::max(v_min, params.min_velocity_mpm);

        double v_max = norm_max.value_or(std::numeric_limits<double>::infinity());
        if (params.max_velocity_mpm > 0.0) {
            v_max = std::min(v_max, params.max_velocity_mpm);
        }
        if (!(v_min < v_max)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: the effective minimum velocity must "
                "be lower than the effective maximum (check min_velocity_mpm and "
                "max_velocity_mpm against the limits of the standard).");
        }
        return {v_min, v_max};
    }

private:
    /// Valida umbrales del análisis (frontera).
    static void validate_params(const CoverageParams& p) {
        validation::require_non_negative(p.warning_margin,
            "warning_margin - Coverage warning margin");
        if (!(p.overventilation_factor > 1.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: overventilation_factor must be > 1.");
        }
        validation::require_non_negative(p.min_velocity_mpm,
            "min_velocity_mpm [m/min] - Minimum velocity (0 = that of the standard)");
        validation::require_non_negative(p.max_velocity_mpm,
            "max_velocity_mpm [m/min] - Maximum velocity (0 = that of the standard)");
    }

    /// Evalúa una estación: caudal Q = A × v × 60 y velocidad frente a los
    /// límites efectivos de `velocity_limits`; la cita de la advertencia la
    /// fija la norma de `config`.
    [[nodiscard]] static StationResult evaluate_station(
        const AirflowStation& s,
        const CoverageParams& params,
        const RegulatoryConfig& config,
        bool diesel,
        bool coal_stope,
        std::optional<CoalAirway> coal_airway
    ) {
        validation::require_positive(s.area_m2,
            "area_m2 [m2] - Cross-sectional area of the measuring station");
        validation::require_non_negative(s.velocity_mps,
            "velocity_mps [m/s] - Velocity measured at the station");

        StationResult r;
        r.station_id = s.station_id;
        r.area_m2 = s.area_m2;
        r.velocity_mps = s.velocity_mps;
        r.velocity_mpm = s.velocity_mps * 60.0;
        r.q_station_m3min = s.area_m2 * s.velocity_mps * 60.0;

        const auto [min_effective, max_effective] =
            velocity_limits(params, config, diesel, coal_stope, coal_airway);

        // Tolerancia absoluta para el artefacto de punto flotante del
        // roundtrip m/s ↔ m/min (p.ej. 250.0/60.0*60.0 = 250.000000000003).
        // 1e-6 m/min es despreciable frente a la precision de un anemometro
        // (~0.6 m/min); NO relaja el limite configurado.
        constexpr double VEL_TOL_MPM = 1e-6;
        const bool below = r.velocity_mpm < min_effective - VEL_TOL_MPM;
        const bool above = r.velocity_mpm > max_effective + VEL_TOL_MPM;
        // Sin mínimo de la norma ni del usuario, los 15 m/min de ingeniería
        // solo avisan: no dejan la zona en «No cumple».
        const bool engineering_min_only =
            !min_air_velocity_mpm(config.standard(), diesel, false, coal_airway) &&
            params.min_velocity_mpm <= 0.0;
        r.velocity_ok = !above && (!below || engineering_min_only);
        if (below || above) {
            std::ostringstream oss;
            oss << "Station '" << s.station_id << "': velocity "
                << r.velocity_mpm << " m/min outside the range [" << min_effective
                << ", ";
            if (std::isfinite(max_effective)) {
                oss << max_effective;
            } else {
                oss << "no maximum";
            }
            oss << "] ("
                << regulation_reference(
                       RegulatoryTopic::AirVelocityLimits, config);
            // El ANFO sube el mínimo solo con el DS 024 (Art. 248).
            if (params.anfo_or_blasting_agents &&
                config.standard() == RegulatoryStandard::DS024_Peru &&
                r.velocity_mpm < min_effective) {
                oss << "; minimum 25 m/min with ANFO or other blasting agents";
            }
            if (engineering_min_only && below) {
                oss << "; minimum of 15 m/min as an engineering criterion";
            }
            if (below && params.min_velocity_mpm > 0.0 &&
                min_effective == params.min_velocity_mpm) {
                oss << "; minimum " << params.min_velocity_mpm
                    << " m/min set by the user";
            }
            oss << ")";
            r.warning = oss.str();
        }
        return r;
    }
};

} // namespace ventpy
