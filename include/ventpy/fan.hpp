/**
 * @file fan.hpp
 * @brief Curva de ventilador, punto de operación y margen de stall.
 *
 * Fuente (NO NORMATIVA): McPherson (2009), Cap. 10 "Fans":
 * ec. (10.28) sec. 10.4.1: la presión del ventilador escala con la densidad a
 * igual caudal volumétrico (curvas de catálogo referidas a rated_density,
 * default 1.2 kg/m³); característica de stall de axiales sec. 10.1 (zona
 * inestable a la izquierda del pico de presión). Diseño por semejanza con las
 * leyes del ventilador (sec. 10.4): Q ∝ n·d³, P ∝ ρ·n²·d², kW ∝ ρ·n³·d⁵ y la
 * eficiencia igual; las curvas escaladas son referenciales, no del fabricante.
 *
 * Capa: types → atmosphere → atkinson → red → ventilador.
 * SIN safety_ceil: puntos de equilibrio crudos. Nunca se extrapola la curva
 * en silencio.
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <algorithm>
#include <cmath>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/network.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class FanCalculator {
public:
    /**
     * @brief Presión de la curva a densidad de sitio (interpolación lineal).
     * @throws std::invalid_argument fuera del rango del catálogo o curva inválida.
     */
    [[nodiscard]] static double pressure_at(
        const FanCurve& curve, double q_m3min, double air_density_kg_m3
    ) {
        validate_curve(curve);
        validation::require_positive(air_density_kg_m3,
            "air_density_kg_m3 [kg/m3] - Air density");
        const auto& pts = curve.points;
        if (q_m3min < pts.front().q_m3min || q_m3min > pts.back().q_m3min) {
            std::ostringstream oss;
            oss << "Domain error [VentPy]: q_m3min = " << q_m3min
                << " outside the catalog range [" << pts.front().q_m3min
                << ", " << pts.back().q_m3min << "] of fan '"
                << curve.fan_id << "' (no extrapolation).";
            throw std::invalid_argument(oss.str());
        }
        const double factor = air_density_kg_m3 / curve.rated_density_kg_m3;
        for (size_t i = 0; i + 1 < pts.size(); ++i) {
            if (q_m3min <= pts[i + 1].q_m3min) {
                const double t = (q_m3min - pts[i].q_m3min) /
                                 (pts[i + 1].q_m3min - pts[i].q_m3min);
                const double p_cat = pts[i].pressure_pa +
                    t * (pts[i + 1].pressure_pa - pts[i].pressure_pa);
                return p_cat * factor;   // McPherson ec. 10.28
            }
        }
        throw std::logic_error("[VentPy] pressure_at: unreachable");
    }

    /**
     * @brief Punto de operación contra resistencia de sistema: P(Q) = R·(Q/60)².
     * Bisección sobre el rango del catálogo (precisión interna 1e-6 m³/min).
     */
    [[nodiscard]] static FanOperatingResult operating_point(
        const FanCurve& curve, double r_system_ns2m8,
        const AtmosphericParams& atm, const FanOperatingParams& params = {}
    ) {
        validate_curve(curve);
        validation::require_positive(r_system_ns2m8,
            "r_system_ns2m8 [Ns2/m8] - System resistance");
        validate_params(params);

        FanOperatingResult r;
        r.fan_id = curve.fan_id;
        r.air_density_kg_m3 = site_density(atm);
        r.density_factor = r.air_density_kg_m3 / curve.rated_density_kg_m3;
        r.biblio_ref = BIBLIO;

        const double q_lo = curve.points.front().q_m3min;
        const double q_hi = curve.points.back().q_m3min;
        auto f = [&](double q) {
            return pressure_at(curve, q, r.air_density_kg_m3) -
                   r_system_ns2m8 * (q / 60.0) * (q / 60.0);
        };
        const double f_lo = f(q_lo), f_hi = f(q_hi);
        if (!(f_lo > 0.0 && f_hi < 0.0)) {
            r.warnings.push_back(f_lo < 0.0
                ? "No intersection within the catalog: system resistance too high "
                  "(the operating point would fall BEFORE the first point of the curve)"
                : "No intersection within the catalog: system resistance too low "
                  "(the operating point would fall BEYOND the last point)");
            assess_stall(r, curve, params);   // pico informativo igual
            return r;                          // converged=false, in_curve_range=false
        }
        double lo = q_lo, hi = q_hi;
        while (hi - lo > 1e-6) {
            const double mid = 0.5 * (lo + hi);
            (f(mid) > 0.0 ? lo : hi) = mid;
        }
        r.q_m3min = 0.5 * (lo + hi);
        r.pressure_pa = r_system_ns2m8 * (r.q_m3min / 60.0) * (r.q_m3min / 60.0);
        r.in_curve_range = true;
        r.converged = true;
        assess_stall(r, curve, params);
        return r;
    }

    /**
     * @brief Punto de operación del ventilador DENTRO de una red: punto fijo
     * con sub-relajación sobre NetworkSolver::solve (iteración externa:
     * viable porque cada solve usa presión fija).
     *
     * El fan_pressure_pa declarado en el ramal se IGNORA (lo gobierna la
     * curva); se advierte si venía > 0. El clamp del caudal al rango del
     * catálogo es solo estabilizador interno: si la ITERACIÓN FINAL queda
     * fuera de rango, in_curve_range = false con advertencia.
     */
    [[nodiscard]] static FanOperatingResult operating_point_in_network(
        const NetworkDefinition& network, const std::string& fan_branch_id,
        const FanCurve& curve, const AtmosphericParams& atm,
        const SolverParams& solver_params = {},
        const FanOperatingParams& params = {},
        const RegulatoryConfig& config = RegulatoryConfig::peru()
    ) {
        validate_curve(curve);
        validate_params(params);

        int fan_idx = -1;
        for (size_t i = 0; i < network.branches.size(); ++i)
            if (network.branches[i].branch_id == fan_branch_id)
                fan_idx = static_cast<int>(i);
        if (fan_idx < 0) {
            throw std::invalid_argument(
                "Domain error [VentPy]: fan_branch_id '" + fan_branch_id +
                "' does not exist in the network.");
        }

        FanOperatingResult r;
        r.fan_id = curve.fan_id;
        r.air_density_kg_m3 = site_density(atm);
        r.density_factor = r.air_density_kg_m3 / curve.rated_density_kg_m3;
        r.biblio_ref = BIBLIO;

        NetworkDefinition net = network;
        if (net.branches[fan_idx].fan_pressure_pa > 0.0) {
            r.warnings.push_back(
                "The fan_pressure_pa declared on branch '" + fan_branch_id +
                "' is ignored: the fan curve governs it.");
        }

        const double q_lo = curve.points.front().q_m3min;
        const double q_hi = curve.points.back().q_m3min;
        // Arranque: presión del punto medio del catálogo (a densidad de sitio)
        double p_fan = pressure_at(curve, 0.5 * (q_lo + q_hi),
                                   r.air_density_kg_m3);
        double q_prev = 0.0;
        double q_raw = 0.0;
        double p_used = p_fan;
        NetworkSolveResult last_net;
        for (int it = 1; it <= params.max_iterations; ++it) {
            r.iterations = it;
            net.branches[fan_idx].fan_pressure_pa = p_fan;
            p_used = p_fan;                      // la presión que este solve consume
            last_net = NetworkSolver::solve(net, atm, solver_params, config);
            if (!last_net.converged) break;   // red no balanceó: abortar auditable
            q_raw = std::abs(last_net.branches[fan_idx].q_m3min);
            const double q_clamped = std::clamp(q_raw, q_lo, q_hi);
            const double p_target =
                pressure_at(curve, q_clamped, r.air_density_kg_m3);
            p_fan += params.under_relaxation * (p_target - p_fan);
            if (it > 1 && std::abs(q_raw - q_prev) <= solver_params.tolerance_m3min) {
                // Cierre real curva-red: |Δq| pequeño no basta si p_fan sigue
                // lejos de la presion que la curva exige en q_raw (posible con
                // sub-relajacion extrema: p_fan casi no se mueve, pero el
                // sistema es sensible y el flujo si se mueve lo suficiente
                // para que Δq caiga bajo tolerancia sin haber llegado al
                // equilibrio). Solo se exige el residual si q_raw cae dentro
                // del catalogo (fuera de rango ya se reporta aparte).
                const bool q_in_range = (q_raw >= q_lo && q_raw <= q_hi);
                const double residual_pa = std::abs(p_used - p_target);
                if (!q_in_range || residual_pa <= FAN_RESIDUAL_TOL_PA) {
                    r.converged = true;
                    break;
                }
            }
            q_prev = q_raw;
        }
        r.network = last_net;
        r.q_m3min = q_raw;
        // presión del ÚLTIMO solve — trazable con network embebido (auditoría)
        r.pressure_pa = p_used;
        // Signo ANTES del abs, sobre la última red resuelta: si la red fuerza
        // flujo to->from por el ramal del ventilador, las fan laws no aplican
        // (curva definida para flujo from->to) y el punto no es válido.
        if (last_net.converged &&
            last_net.branches[fan_idx].q_m3min < 0.0) {
            r.warnings.push_back(
                "REVERSED FLOW in the fan branch '" + fan_branch_id +
                "': the network forces flow against the fan direction - the operating "
                "point is NOT physically valid (the curve does not apply to reverse flow).");
            r.converged = false;
        }
        r.in_curve_range = r.converged && q_raw >= q_lo && q_raw <= q_hi;
        if (!r.converged) {
            r.warnings.push_back(
                "The fan-network fixed point DID NOT CONVERGE (or the inner network "
                "did not balance). Results are NOT reliable.");
        } else if (!r.in_curve_range) {
            r.warnings.push_back(
                "The operating point fell OUTSIDE the catalog range "
                "(a stabilizing clamp was used): check the fan selection.");
        }
        assess_stall(r, curve, params);
        return r;
    }

    /**
     * @brief La curva llevada a otro diámetro y otra velocidad (leyes del ventilador).
     * Con a = n/n0 y b = d/d0: Q×a·b³, P×a²·b², kW×a³·b⁵; la eficiencia no cambia.
     * @throws std::invalid_argument sin diámetro o velocidad de catálogo.
     */
    [[nodiscard]] static FanCurve scale_curve(
        const FanCurve& curve, double diameter_m, double speed_rpm
    ) {
        validate_curve(curve);
        require_catalog_size(curve);
        validation::require_positive(diameter_m, "diameter_m [m] - Fan diameter");
        validation::require_positive(speed_rpm, "speed_rpm [rpm] - Fan speed");
        return scaled(curve, speed_rpm / curve.speed_rpm, diameter_m / curve.diameter_m);
    }

    /**
     * @brief Diámetro y velocidad que llevan la familia al punto de trabajo (Q, P).
     *
     * Libre: el punto de máxima eficiencia de la curva de diseño cae en (Q, P).
     * Con el diámetro fijo, los puntos semejantes se mueven por P ∝ Q²; con la
     * velocidad fija, por P ∝ Q^(2/3). Se toma el cruce más a la derecha (el
     * lado estable de la curva). Todas las curvas de la familia se escalan igual.
     * @throws std::invalid_argument entradas inválidas o punto inalcanzable.
     */
    [[nodiscard]] static FanDesignResult design(
        const std::vector<FanCurve>& family, double q_m3min, double pressure_pa,
        const FanDesignParams& params = {}
    ) {
        if (family.empty()) {
            throw std::invalid_argument(
                "Domain error [VentPy]: the fan family needs at least one curve.");
        }
        for (const FanCurve& c : family) {
            validate_curve(c);
            require_catalog_size(c);
            if (c.points.front().efficiency <= 0.0) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: fan '" + c.fan_id + "' has no efficiency; "
                    "the design needs the efficiency of every catalog point.");
            }
        }
        validation::require_positive(q_m3min, "q_m3min [m3/min] - Duty airflow");
        validation::require_positive(pressure_pa, "pressure_pa [Pa] - Duty pressure");
        validation::require_non_negative(params.diameter_m, "diameter_m [m] - Fixed diameter");
        validation::require_non_negative(params.speed_rpm, "speed_rpm [rpm] - Fixed speed");
        validation::require_non_negative(params.air_density_kg_m3,
            "air_density_kg_m3 [kg/m3] - Air density of the duty pressure");
        for (double kw : params.motors_kw)
            validation::require_positive(kw, "motors_kw [kW] - Motor power");
        if (params.diameter_m > 0.0 && params.speed_rpm > 0.0) {
            throw std::invalid_argument(
                "Domain error [VentPy]: fix the diameter or the speed, not both "
                "(the other one is what the design finds).");
        }

        FanDesignResult r;
        r.design_index = design_curve(family, params.design_fan_id);
        const FanCurve& base = family[r.design_index];
        r.fan_id = base.fan_id;
        r.q_m3min = q_m3min;
        r.pressure_pa = pressure_pa;
        r.air_density_kg_m3 = params.air_density_kg_m3 > 0.0
            ? params.air_density_kg_m3 : base.rated_density_kg_m3;
        r.biblio_ref = BIBLIO_DESIGN;
        // la presión pedida, llevada a la densidad del catálogo (P ∝ ρ)
        const double p_cat = pressure_pa * base.rated_density_kg_m3 / r.air_density_kg_m3;

        size_t bep = 0;
        for (size_t i = 1; i < base.points.size(); ++i)
            if (base.points[i].efficiency > base.points[bep].efficiency) bep = i;
        r.efficiency_bep = base.points[bep].efficiency;

        double a = 1.0, b = 1.0;   // a = n/n0, b = d/d0
        if (params.diameter_m > 0.0) {
            b = params.diameter_m / base.diameter_m;
            const double q = crossing(scaled(base, 1.0, b), q_m3min, p_cat, 2.0, "diameter",
                                      pressure_pa, r.air_density_kg_m3);
            a = q_m3min / q;
        } else if (params.speed_rpm > 0.0) {
            a = params.speed_rpm / base.speed_rpm;
            const double q = crossing(scaled(base, a, 1.0), q_m3min, p_cat, 2.0 / 3.0, "speed",
                                      pressure_pa, r.air_density_kg_m3);
            b = std::cbrt(q_m3min / q);
        } else {
            const double s = std::sqrt(p_cat / base.points[bep].pressure_pa);   // a·b
            b = std::sqrt(q_m3min / base.points[bep].q_m3min / s);
            a = s / b;
        }
        r.diameter_m = base.diameter_m * b;
        r.speed_rpm = base.speed_rpm * a;
        for (const FanCurve& c : family)
            r.curves.push_back(scale_curve(c, r.diameter_m, r.speed_rpm));

        const FanCurve& d = r.curves[r.design_index];
        r.efficiency = interpolate(d, q_m3min, &FanCurvePoint::efficiency);
        r.shaft_power_kw = (q_m3min / 60.0) * pressure_pa / r.efficiency / 1000.0;
        r.warnings.push_back(
            "Curves scaled by similarity (fan laws): referential, not the manufacturer's.");

        size_t peak = 0;
        for (size_t i = 1; i < d.points.size(); ++i)
            if (d.points[i].pressure_pa > d.points[peak].pressure_pa) peak = i;
        if (peak > 0 && q_m3min <= d.points[peak].q_m3min) {
            r.warnings.push_back(
                "STALL ZONE: the duty point is at or to the left of the pressure peak "
                "of the scaled curve (McPherson Ch. 10, sec. 10.1)");
        }
        if (!params.motors_kw.empty()) {
            for (double kw : params.motors_kw)
                if (kw >= r.shaft_power_kw && (r.motor_kw == 0.0 || kw < r.motor_kw))
                    r.motor_kw = kw;
            if (r.motor_kw == 0.0) {
                std::ostringstream oss;
                oss << "No motor in the list covers the shaft power of "
                    << r.shaft_power_kw << " kW";
                r.warnings.push_back(oss.str());
            }
        }
        return r;
    }

private:
    static constexpr const char* BIBLIO_DESIGN =
        "McPherson (2009), Ch. 10 'Fans': sec. 10.4 (fan laws, similarity), "
        "eq. 10.28 (density)";

    static void require_catalog_size(const FanCurve& c) {
        if (!(c.diameter_m > 0.0) || !(c.speed_rpm > 0.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: fan '" + c.fan_id + "' needs the catalog "
                "diameter_m and speed_rpm to be scaled.");
        }
    }

    static FanCurve scaled(const FanCurve& c, double a, double b) {
        FanCurve s = c;
        s.diameter_m = c.diameter_m * b;
        s.speed_rpm = c.speed_rpm * a;
        for (FanCurvePoint& p : s.points) {
            p.q_m3min *= a * b * b * b;
            p.pressure_pa *= a * a * b * b;
            p.power_kw *= a * a * a * b * b * b * b * b;
        }
        return s;
    }

    static double interpolate(const FanCurve& c, double q, double FanCurvePoint::*field) {
        const auto& pts = c.points;
        for (size_t i = 0; i + 1 < pts.size(); ++i) {
            if (q <= pts[i + 1].q_m3min) {
                const double t = (q - pts[i].q_m3min) / (pts[i + 1].q_m3min - pts[i].q_m3min);
                return pts[i].*field + t * (pts[i + 1].*field - pts[i].*field);
            }
        }
        return pts.back().*field;
    }

    /// Caudal de la curva donde la cruza P = p_d·(q/q_d)^m: el cruce más a la derecha.
    static double crossing(const FanCurve& c, double q_d, double p_d, double m,
                           const char* fixed, double p_site, double rho_site) {
        const auto& pts = c.points;
        auto g = [&](double q) {
            return interpolate(c, q, &FanCurvePoint::pressure_pa) - p_d * std::pow(q / q_d, m);
        };
        for (size_t i = pts.size() - 1; i > 0; --i) {
            double lo = pts[i - 1].q_m3min, hi = pts[i].q_m3min;
            if (!(g(lo) >= 0.0 && g(hi) <= 0.0)) continue;
            for (int it = 0; it < 200 && hi - lo > 1e-14 * hi; ++it) {
                const double mid = 0.5 * (lo + hi);
                (g(mid) > 0.0 ? lo : hi) = mid;
            }
            return 0.5 * (lo + hi);
        }
        std::ostringstream oss;
        oss << "Domain error [VentPy]: with the " << fixed << " fixed, the duty point ("
            << q_d << " m3/min, " << p_site << " Pa at " << rho_site
            << " kg/m3) cannot be reached: its similarity "
            << "line does not cross the curve of fan '" << c.fan_id
            << "' within the catalog.";
        throw std::invalid_argument(oss.str());
    }

    static int design_curve(const std::vector<FanCurve>& family, const std::string& id) {
        if (!id.empty()) {
            for (size_t i = 0; i < family.size(); ++i)
                if (family[i].fan_id == id) return static_cast<int>(i);
            throw std::invalid_argument(
                "Domain error [VentPy]: design_fan_id '" + id + "' is not in the family.");
        }
        int best = 0;
        double best_eta = -1.0;
        for (size_t i = 0; i < family.size(); ++i)
            for (const FanCurvePoint& p : family[i].points)
                if (p.efficiency > best_eta) {
                    best_eta = p.efficiency;
                    best = static_cast<int>(i);
                }
        return best;
    }

    static constexpr const char* BIBLIO =
        "McPherson (2009), Ch. 10 'Fans': eq. 10.28 (fan laws, density); "
        "stall characteristic sec. 10.1";

    // [Pa] ingenieril: cierre real curva-red (evita convergencia espuria por
    // sub-relajacion extrema). El solo-Δq puede caer bajo tolerancia mientras
    // p_fan sigue lejos de la presion que la curva exige en ese caudal.
    static constexpr double FAN_RESIDUAL_TOL_PA = 1.0;

    static void validate_params(const FanOperatingParams& p) {
        validation::require_non_negative(p.stall_margin,
            "stall_margin - Stall margin in airflow");
        validation::require_in_range(p.under_relaxation, 1e-9, 1.0,
            "under_relaxation");
        validation::require_positive_int(p.max_iterations,
            "max_iterations - Fixed-point iterations");
    }

    /// Pico del catálogo y semántica de stall. El índice del pico no depende
    /// de la densidad (factor común a toda la curva).
    static void assess_stall(FanOperatingResult& r, const FanCurve& curve,
                             const FanOperatingParams& params) {
        r.stall_margin_required = params.stall_margin;
        size_t peak = 0;
        for (size_t i = 1; i < curve.points.size(); ++i)
            if (curve.points[i].pressure_pa > curve.points[peak].pressure_pa)
                peak = i;
        r.q_peak_m3min = curve.points[peak].q_m3min;
        r.pressure_peak_pa = curve.points[peak].pressure_pa * r.density_factor;

        if (peak == 0) {
            // Curva monótona decreciente: sin zona inestable en catálogo, pero
            // sin punto de operación no hay veredicto
            r.stall_ok = r.converged;
            if (r.converged) {
                r.stall_margin_actual =
                    (r.q_m3min - r.q_peak_m3min) / r.q_peak_m3min;
            }
            r.warnings.push_back(
                "Monotonically decreasing curve within the catalog: no observable "
                "stall zone (peak at the first point)");
            return;
        }
        if (!r.converged) return;   // sin punto de operación no hay veredicto
        r.stall_margin_actual = (r.q_m3min - r.q_peak_m3min) / r.q_peak_m3min;
        r.stall_ok = r.q_m3min >= r.q_peak_m3min * (1.0 + params.stall_margin);
        if (r.q_m3min <= r.q_peak_m3min) {
            std::ostringstream oss;
            oss << "STALL ZONE: the operating point (" << r.q_m3min
                << " m3/min) is at or to the left of the peak ("
                << r.q_peak_m3min << " m3/min) - unstable operation "
                << "(McPherson Ch. 10, sec. 10.1)";
            r.warnings.push_back(oss.str());
        } else if (!r.stall_ok) {
            std::ostringstream oss;
            oss << "Insufficient stall margin: "
                << (r.stall_margin_actual * 100.0) << "% < "
                << (params.stall_margin * 100.0) << "% required";
            r.warnings.push_back(oss.str());
        }
    }

    static void validate_curve(const FanCurve& c) {
        if (c.points.size() < 2) {
            throw std::invalid_argument(
                "Domain error [VentPy]: FanCurve requires at least 2 "
                "catalog points.");
        }
        validation::require_positive(c.rated_density_kg_m3,
            "rated_density_kg_m3 [kg/m3] - Reference density of the curve");
        for (size_t i = 0; i < c.points.size(); ++i) {
            validation::require_non_negative(c.points[i].pressure_pa,
                "pressure_pa [Pa] - Pressure of the catalog point");
            validation::require_positive(c.points[i].q_m3min,
                "q_m3min [m3/min] - Airflow of the catalog point");
            if (i > 0 && !(c.points[i].q_m3min > c.points[i - 1].q_m3min)) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: FanCurve points must "
                    "be strictly increasing in airflow.");
            }
            validation::require_in_range(c.points[i].efficiency, 0.0, 1.0,
                "efficiency - Fan efficiency as a fraction (0.78 for 78 %)");
            validation::require_non_negative(c.points[i].power_kw,
                "power_kw [kW] - Shaft power of the catalog point");
            if ((c.points[i].efficiency > 0.0) != (c.points.front().efficiency > 0.0) ||
                (c.points[i].power_kw > 0.0) != (c.points.front().power_kw > 0.0)) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: fan '" + c.fan_id + "' gives efficiency or "
                    "power_kw on some points only (a 0 counts as not given): give it on "
                    "every point or on none.");
            }
        }
    }

    /// ρ de sitio — mismo criterio que AtkinsonCalculator (presión dada u
    /// obtenida de la altitud, con temperatura de bulbo seco).
    [[nodiscard]] static double site_density(const AtmosphericParams& atm) {
        const double pressure_kpa = AtmosphereCalculator::local_pressure_kpa(atm);
        return AtmosphereCalculator::calculate_density_from_pressure_kpa(
            pressure_kpa, atm.dry_bulb_temp_c);
    }
};

} // namespace ventpy
