/**
 * @file methane.hpp
 * @brief Metano en minas de carbón: emisión y caudal de dilución proyectados (P4).
 *
 * Emisión media E [m³/min] = producción [t/día] / 1440 × emisión específica
 * [m³/t]. La emisión específica se mide (`specific_emission`: caudal de retorno
 * × aumento de metano / producción).
 *
 * Caudal de dilución Q = E × k × 100 / (c_lím − c_ingreso), el balance de masa
 * de NIOSH IC 9486 (Kissell 2006, c = V / nQ). k es el factor de pico: el
 * metano sale por picos y se diluye para ellos; ninguna fuente verificada fija
 * un valor, así que por defecto k = 1 y se avisa.
 *
 * Límites, leídos en el texto de cada norma (12/26/2026):
 * - Colombia, Decreto 1886 de 2015, Art. 53: 1.0 % en frentes de explotación o
 *   avance y en retornos principales; 1.5 % en el retorno de tajos y de frentes
 *   de preparación y desarrollo (se suspenden los trabajos y se evacúa). Art. 58:
 *   categorías I (0 %), II (≤ 0.3 %) y III (> 0.3 %), que fija la autoridad
 *   minera: aquí solo indicativa.
 * - México, NOM-032-STPS-2008, 8.1.4 y 8.1.10.3: 1.0 % en frentes, 1.5 % en
 *   regresos secundarios y generales.
 * - Chile, DS 132, Art. 274: 2 % en frentes de arranque y 0.75 % en galerías de
 *   retorno general. El retorno de tajo no tiene valor propio: 0.75 % como
 *   criterio de ingeniería.
 * - Perú, DS 024-2016-EM, Art. 259: zona «gaseada» sobre 0.5 % en cualquier sitio.
 *
 * Es una proyección (criterio de ingeniería), no un veredicto de cumplimiento.
 *
 * @copyright 2026 VentPy Project
 */
#pragma once

#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>

#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

class MethaneCalculator {
public:
    /// Límite [% vol] y cita de la norma para un sitio.
    [[nodiscard]] static std::pair<double, std::string> limit(
        MethaneSite site, const RegulatoryConfig& config
    ) {
        switch (config.standard()) {
            case RegulatoryStandard::D1886_Colombia:
                if (site == MethaneSite::StopeReturn) {
                    return {1.5, "Decreto 1886 de 2015, Art. 53 (1.5% in the return of stopes "
                                 "and of preparation and development faces: stop work and "
                                 "evacuate)"};
                }
                return {1.0, site == MethaneSite::Face
                    ? "Decreto 1886 de 2015, Art. 53 (1.0% at production or advance faces: "
                      "stop work and evacuate)"
                    : "Decreto 1886 de 2015, Art. 53 (1.0% in the main air returns: stop "
                      "work and evacuate)"};
            case RegulatoryStandard::NOM023_Mexico:
            case RegulatoryStandard::NOM032_Mexico:   // el carbón mexicano lo rige la NOM-032
                if (site == MethaneSite::Face) {
                    return {1.0, "NOM-032-STPS-2008, numerales 8.1.4 a) and b) and 8.1.10.3 "
                                 "(1.0% at the faces)"};
                }
                return {1.5, "NOM-032-STPS-2008, numeral 8.1.4 c) (1.5% in secondary and "
                             "general returns)"};
            case RegulatoryStandard::DS132_Chile:
                if (site == MethaneSite::Face) {
                    return {2.0, "DS 132, Art. 274 (2% at coal-winning faces)"};
                }
                return {0.75, site == MethaneSite::MainReturn
                    ? "DS 132, Art. 274 (0.75% in the general air return drifts)"
                    : "DS 132, Art. 274 sets 0.75% for the general air return drifts and no "
                      "value for a stope return: 0.75% applied as an engineering criterion"};
            case RegulatoryStandard::DS024_Peru:
                return {0.5, "DS 024-2016-EM, Art. 259 (a zone with more than 0.5% methane "
                             "is classified as gassy and its airflow per person doubles)"};
        }
        throw std::invalid_argument("[VentPy] methane: standard with no methane limits");
    }

    /// Emisión específica medida [m³/t] = Q_retorno × (c_ret − c_ing)/100 / (t/día / 1440).
    [[nodiscard]] static double specific_emission(
        double production_t_day, double q_return_m3min,
        double return_ch4_pct, double intake_ch4_pct = 0.0
    ) {
        validation::require_positive(production_t_day,
            "production_t_day [t/day] - Production while the return was measured");
        validation::require_positive(q_return_m3min,
            "q_return_m3min [m3/min] - Measured return airflow");
        validation::require_in_range(intake_ch4_pct, 0.0, 100.0,
            "intake_ch4_pct [%] - Methane of the intake air");
        validation::require_in_range(return_ch4_pct, intake_ch4_pct, 100.0,
            "return_ch4_pct [%] - Methane of the return air (not below the intake)");
        return q_return_m3min * (return_ch4_pct - intake_ch4_pct) / 100.0 /
            (production_t_day / 1440.0);
    }

    [[nodiscard]] static MethaneProjection project(
        const MethaneParams& p, const RegulatoryConfig& config
    ) {
        validation::require_non_negative(p.production_t_day,
            "production_t_day [t/day] - Production");
        validation::require_non_negative(p.specific_emission_m3_t,
            "specific_emission_m3_t [m3/t] - Specific methane emission");
        validation::require_in_range(p.peak_factor, 1.0, 10.0,
            "peak_factor [-] - Peak over mean emission");
        validation::require_non_negative(p.q_supplied_m3min,
            "q_supplied_m3min [m3/min] - Supplied airflow (0 = not given)");

        MethaneProjection r;
        const auto [limit_pct, ref] = limit(p.site, config);
        r.limit_pct = limit_pct;
        r.regulation_ref = ref;
        validation::require_in_range(p.intake_ch4_pct, 0.0, limit_pct - 1e-9,
            "intake_ch4_pct [%] - Methane of the intake air (must be below the limit, "
            "or no airflow can dilute it)");

        r.emission_m3min = p.production_t_day / 1440.0 * p.specific_emission_m3_t;
        const double peak = r.emission_m3min * p.peak_factor;
        r.q_dilution_m3min = peak * 100.0 / (limit_pct - p.intake_ch4_pct);

        if (p.peak_factor == 1.0 && r.emission_m3min > 0.0) {
            r.warnings.push_back(
                "Mean emission (peak_factor 1.0): methane comes in peaks and dilution must "
                "cover them (NIOSH IC 9486); set peak_factor from your measurements");
        }
        if (p.q_supplied_m3min > 0.0) {
            r.has_supplied = true;
            r.concentration_pct = p.intake_ch4_pct + 100.0 * peak / p.q_supplied_m3min;
            r.coverage_pct = r.q_dilution_m3min > 0.0
                ? 100.0 * p.q_supplied_m3min / r.q_dilution_m3min : 0.0;
            r.in_deficit = p.q_supplied_m3min < r.q_dilution_m3min;
            if (config.standard() == RegulatoryStandard::D1886_Colombia) {
                const char* level = r.concentration_pct <= 0.0 ? "I"
                    : r.concentration_pct <= 0.3 ? "II" : "III";
                r.category = std::string(level) + " (indicative: the mining authority "
                    "classifies the mine, Decreto 1886 de 2015, Art. 58)";
            }
        }
        return r;
    }
};

} // namespace ventpy
