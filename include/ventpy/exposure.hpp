#pragma once
/**
 * @file exposure.hpp
 * @brief Corrección de los límites de exposición (TWA de 8 h) por jornada.
 *
 * - Chile: Fj del DS 594, Art. 62, y Fa = P/760 sobre 1.000 msnm, con dos
 *   decimales (Art. 63).
 * - Colombia: Brief y Scala, Decreto 1886 de 2015, Art. 39 par. 2.
 * - México: NOM-010-STPS-2014, numeral 10.4.1 b) y c) (misma forma de Brief
 *   y Scala, con rangos de 6 a 12 h al día y 30 a 60 h a la semana).
 * - Perú: el Anexo 15 del DS 024-2016-EM pide corregir y no da el método.
 *
 * Un factor mayor que 1 relajaría el límite: nunca se aplica (criterio de
 * ingeniería, declarado en las notas).
 */

#include <algorithm>
#include <cmath>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/types.hpp"

namespace ventpy {

/// Factor de corrección de un límite TWA por jornada.
struct ShiftFactor {
    double factor = 1.0;             ///< Multiplica el límite TWA (≤ 1)
    std::string method;              ///< chile_fj, brief_scala_daily, brief_scala_weekly o none
    std::string citation;
    std::vector<std::string> notes;
};

namespace detail {

inline void check_hours(double hours_day, std::optional<double> hours_week) {
    if (!(hours_day > 0.0 && hours_day < 24.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: hours_day must be in (0, 24).");
    }
    if (hours_week && !(*hours_week > 0.0 && *hours_week <= 168.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: hours_week must be in (0, 168].");
    }
}

/// Brief y Scala: el menor de los factores diario y semanal que se den.
inline ShiftFactor brief_scala(double hours_day, std::optional<double> hours_week,
                               std::string citation) {
    ShiftFactor r;
    r.citation = std::move(citation);
    const double daily = (8.0 / hours_day) * (24.0 - hours_day) / 16.0;
    r.factor = daily;
    r.method = "brief_scala_daily";
    if (hours_week) {
        const double weekly = (40.0 / *hours_week) * (168.0 - *hours_week) / 128.0;
        if (weekly < daily) {
            r.factor = weekly;
            r.method = "brief_scala_weekly";
        }
        r.notes.push_back("the smaller of the daily and weekly factors is taken "
                          "(engineering criterion)");
    }
    if (r.factor > 1.0) {
        r.factor = 1.0;
        r.notes.push_back("a factor above 1 would relax the limit: 1.0 is used "
                          "(engineering criterion)");
    }
    return r;
}

}  // namespace detail

/**
 * @brief Factor que corrige un límite TWA de 8 h por la jornada real.
 *
 * @param hours_day   Horas de trabajo al día.
 * @param hours_week  Horas a la semana (opcional).
 * @param brief_scala Solo Perú: aplica Brief y Scala como criterio de
 *                    ingeniería, ya que la norma no da método.
 * @throws std::invalid_argument con horas fuera de dominio o fuera de los
 *         rangos que la norma cubre (México 6 a 12 h y 30 a 60 h; Chile con
 *         jornadas de 8 h y más de 48 h semanales).
 */
[[nodiscard]] inline ShiftFactor shift_factor(
    RegulatoryStandard standard,
    double hours_day = 8.0,
    std::optional<double> hours_week = std::nullopt,
    bool brief_scala = false
) {
    detail::check_hours(hours_day, hours_week);
    switch (standard) {
        case RegulatoryStandard::DS132_Chile: {
            ShiftFactor r;
            r.citation = "DS 594, Art. 62 (Fj = 8/h x (24 - h)/16 above 8 h a day; "
                         "0.90 for 8 h days of more than 45 and up to 48 h a week; "
                         "rounded to two decimals)";
            if (hours_day > 8.0) {
                const double fj = (8.0 / hours_day) * (24.0 - hours_day) / 16.0;
                r.factor = std::round(fj * 100.0) / 100.0;
                r.method = "chile_fj";
            } else if (hours_week && *hours_week > 48.0) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: DS 594, Art. 62 gives no factor for "
                    "days of up to 8 h and more than 48 h a week.");
            } else if (hours_week && *hours_week > 45.0 && hours_day == 8.0) {
                r.factor = 0.90;   // inc. 2: «Para una jornada de 8 horas diarias»
                r.method = "chile_fj";
            } else {
                r.method = "none";
            }
            return r;
        }
        case RegulatoryStandard::D1886_Colombia:
            return detail::brief_scala(hours_day, hours_week,
                "Decreto 1886 de 2015, Art. 39 par. 2 (Brief and Scala: daily "
                "(8/hd)(24 - hd)/16, weekly (40/hs)(168 - hs)/128)");
        case RegulatoryStandard::NOM023_Mexico:
        case RegulatoryStandard::NOM032_Mexico:
            if (hours_day < 6.0 || hours_day > 12.0) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: NOM-010-STPS-2014, numeral 10.4.1 b) "
                    "corrects only shifts of 6 to 12 h a day.");
            }
            if (hours_week && (*hours_week < 30.0 || *hours_week > 60.0)) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: NOM-010-STPS-2014, numeral 10.4.1 c) "
                    "corrects only 30 to 60 h a week.");
            }
            return detail::brief_scala(hours_day, hours_week,
                "NOM-010-STPS-2014, numeral 10.4.1 b) and c) (daily factor for 6 "
                "to 12 h, weekly for 30 to 60 h; not for VLE-CT or VLE-P)");
        case RegulatoryStandard::DS024_Peru:
            if (brief_scala) {
                return detail::brief_scala(hours_day, hours_week,
                    "Brief and Scala applied as an engineering criterion: DS "
                    "024-2016-EM, Anexo 15, asks to correct the 8 h TWA limits for "
                    "other shifts and fixes no method");
            }
            {
                ShiftFactor r;
                r.method = "none";
                r.citation = "DS 024-2016-EM, Anexo 15 (8 h TWA limits)";
                if (hours_day != 8.0 || hours_week) {
                    r.notes.push_back(
                        "DS 024-2016-EM, Anexo 15 asks to correct the TWA limits for "
                        "other shifts but fixes no method: factor 1.0 (use "
                        "brief_scala=True as an engineering criterion)");
                }
                return r;
            }
    }
    throw std::invalid_argument("[VentPy] shift_factor: unsupported standard");
}

/// Fa del DS 594, Art. 63: presión barométrica local [mm Hg] / 760, con dos
/// decimales («El factor "Fa" deberá expresarse con dos decimales»). Rige
/// sobre 1.000 msnm y solo para límites en mg/m³.
[[nodiscard]] inline double altitude_factor_chile(double pressure_mmhg) {
    if (!(pressure_mmhg > 0.0 && pressure_mmhg <= 800.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: pressure_mmhg must be in (0, 800].");
    }
    // Mismo redondeo que dust_flow.hpp: sube el segundo decimal si el tercero es 5 o más.
    return std::floor(pressure_mmhg / 760.0 * 100.0 + 0.5) / 100.0;
}

}  // namespace ventpy
