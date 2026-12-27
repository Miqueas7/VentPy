#pragma once
/**
 * @file heat_stress.hpp
 * @brief Carga térmica por norma: índice (TGBH o temperatura efectiva) y
 *        su límite.
 *
 * - Chile: DS 594, Art. 96 (TGBH y límites por carga y régimen de trabajo).
 * - México: NOM-015-STPS-2001, numeral 9.4.1 (índice) y Tabla 1 (límites).
 * - Perú: DS 024-2016-EM, Art. 104, y su Guía N.º 2 (TGBH, Tabla 1 con valor
 *   límite y nivel de acción).
 * - Colombia: Decreto 1886 de 2015, Art. 217 (te = 0,7 th + 0,3 ts − V) y
 *   Art. 218 (tiempo de permanencia).
 */

#include <cmath>
#include <limits>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/types.hpp"

namespace ventpy {

/// Carga de trabajo (régimen metabólico) que fija la columna de la tabla.
enum class Workload { Light, Moderate, Heavy, VeryHeavy };

/// Índice de carga térmica de una medición.
struct HeatIndexResult {
    double index_c = 0.0;     ///< TGBH o temperatura efectiva [°C]
    std::string index_name;   ///< wbgt o effective_temperature
    std::string citation;
};

/// Límite de carga térmica; NaN donde la norma no lo da.
struct HeatLimitResult {
    double limit_c = std::numeric_limits<double>::quiet_NaN();
    double action_level_c = std::numeric_limits<double>::quiet_NaN();
    double max_hours = std::numeric_limits<double>::quiet_NaN();  ///< Solo Colombia
    bool allowed = true;      ///< false: la tabla no admite esa carga en ese régimen
    std::string citation;
    std::vector<std::string> notes;
};

/**
 * @brief Índice de carga térmica según la norma.
 *
 * TGBH bajo techo = 0,7 TBH + 0,3 TG; al sol = 0,7 TBH + 0,2 TG + 0,1 TBS
 * (Chile, México y Perú). Colombia: te = 0,7 th + 0,3 ts − V, con V la
 * velocidad del aire [m/s].
 *
 * @throws std::invalid_argument si falta un dato que el índice necesita.
 */
[[nodiscard]] inline HeatIndexResult heat_index(
    RegulatoryStandard standard,
    double wet_bulb_c,
    std::optional<double> globe_c = std::nullopt,
    std::optional<double> dry_bulb_c = std::nullopt,
    std::optional<double> air_velocity_ms = std::nullopt,
    bool solar = false
) {
    for (const auto temp : {std::optional<double>{wet_bulb_c}, globe_c, dry_bulb_c}) {
        if (temp && !(*temp >= -50.0 && *temp <= 70.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: temperatures must be between -50 and 70 C.");
        }
    }
    HeatIndexResult r;
    if (standard == RegulatoryStandard::D1886_Colombia) {
        if (!dry_bulb_c || !air_velocity_ms) {
            throw std::invalid_argument(
                "Domain error [VentPy]: the effective temperature of Decreto 1886 "
                "de 2015 (Art. 217) needs dry_bulb_c and air_velocity_ms.");
        }
        if (!(*air_velocity_ms >= 0.0)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: air_velocity_ms must be >= 0.");
        }
        r.index_c = 0.7 * wet_bulb_c + 0.3 * *dry_bulb_c - *air_velocity_ms;
        r.index_name = "effective_temperature";
        r.citation = "Decreto 1886 de 2015, Art. 217 (te = 0.7 th + 0.3 ts - V)";
        return r;
    }
    if (!globe_c) {
        throw std::invalid_argument(
            "Domain error [VentPy]: the WBGT index needs globe_c.");
    }
    if (solar && !dry_bulb_c) {
        throw std::invalid_argument(
            "Domain error [VentPy]: the outdoor WBGT index (solar) needs dry_bulb_c.");
    }
    r.index_c = solar ? 0.7 * wet_bulb_c + 0.2 * *globe_c + 0.1 * *dry_bulb_c
                      : 0.7 * wet_bulb_c + 0.3 * *globe_c;
    r.index_name = "wbgt";
    switch (standard) {
        case RegulatoryStandard::DS132_Chile:
            r.citation = "DS 594, Art. 96 (WBGT = 0.7 TBH + 0.3 TG; in the sun "
                         "0.7 TBH + 0.2 TG + 0.1 TBS)";
            break;
        case RegulatoryStandard::NOM023_Mexico:
        case RegulatoryStandard::NOM032_Mexico:
            r.citation = "NOM-015-STPS-2001, numeral 9.4.1 (Itgbh = 0.7 tbhn + 0.3 tg;"
                         " in the sun 0.7 tbhn + 0.2 tg + 0.1 ts)";
            break;
        case RegulatoryStandard::DS024_Peru:
            r.citation = "DS 024-2016-EM, Art. 104, Guía N.º 2 (TGBHi = 0.7 TBH + "
                         "0.3 TG; TGBHe = 0.7 TBH + 0.2 TG + 0.1 TA)";
            break;
        case RegulatoryStandard::D1886_Colombia:
            break;   // ya devuelto arriba
    }
    return r;
}

/// Carga de trabajo de Chile por gasto metabólico [kcal/h] (DS 594, Art. 96):
/// liviana < 375, moderada 375 a 450, pesada > 450.
[[nodiscard]] inline Workload workload_from_metabolic_chile(double kcal_h) {
    if (!(kcal_h > 0.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: metabolic rate must be > 0 kcal/h.");
    }
    if (kcal_h < 375.0) return Workload::Light;
    if (kcal_h <= 450.0) return Workload::Moderate;
    return Workload::Heavy;
}

/**
 * @brief Límite de carga térmica para una carga y una fracción de trabajo.
 *
 * Chile y México: el régimen es el de la tabla con fracción de trabajo igual
 * o mayor a la dada (100, 75, 50 o 25 %), el más exigente. Perú: los rangos
 * 75–100, 50–75, 25–50 y 0–25 % de la Tabla 1 de la Guía N.º 2; en el borde
 * rige el rango más exigente. Colombia: tiempo de permanencia del Art. 218
 * por la temperatura efectiva `index_c`; entre dos valores rige la fila
 * superior.
 *
 * @param work_fraction  Fracción del ciclo trabajando, en (0, 1].
 * @param index_c        Índice medido (obligatorio en Colombia).
 * @throws std::invalid_argument con datos fuera de dominio o una carga que la
 *         tabla de la norma no trae.
 */
[[nodiscard]] inline HeatLimitResult heat_limit(
    RegulatoryStandard standard,
    Workload workload,
    double work_fraction = 1.0,
    std::optional<double> index_c = std::nullopt
) {
    if (!(work_fraction > 0.0 && work_fraction <= 1.0)) {
        throw std::invalid_argument(
            "Domain error [VentPy]: work_fraction must be in (0, 1].");
    }
    constexpr double NA = std::numeric_limits<double>::quiet_NaN();
    const int col = static_cast<int>(workload);
    // Perú, fila 0 = 75-100 %; en el borde rige el rango más exigente (el de más trabajo).
    const int row = work_fraction >= 0.75 ? 0 : work_fraction >= 0.50 ? 1
                  : work_fraction >= 0.25 ? 2 : 3;
    HeatLimitResult r;

    switch (standard) {
        case RegulatoryStandard::DS132_Chile:
        case RegulatoryStandard::NOM023_Mexico:
        case RegulatoryStandard::NOM032_Mexico: {
            if (workload == Workload::VeryHeavy) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: the WBGT table of this standard has no "
                    "very heavy workload (light, moderate or heavy).");
            }
            // Chile y México: la fracción exacta de la tabla es su régimen
            // (0,75 → 75/25); por encima, el régimen siguiente.
            const int reg = work_fraction > 0.75 ? 0 : work_fraction > 0.50 ? 1
                          : work_fraction > 0.25 ? 2 : 3;
            static const double chile[4][3] = {
                {30.0, 26.7, 25.0}, {30.6, 28.0, 25.9},
                {31.4, 29.4, 27.9}, {32.2, 31.1, 30.0}};
            static const double mexico[4][3] = {
                {30.0, 26.7, 25.0}, {30.6, 27.8, 25.9},
                {31.7, 29.4, 27.8}, {32.2, 31.1, 30.0}};
            const bool cl = standard == RegulatoryStandard::DS132_Chile;
            r.limit_c = (cl ? chile : mexico)[reg][col];
            r.citation = cl
                ? "DS 594, Art. 96 (WBGT limits by workload and work-rest regime: "
                  "continuous, 75/25, 50/50 and 25/75)"
                : "NOM-015-STPS-2001, Tabla 1 (WBGT limits by workload and work-rest "
                  "regime: 100, 75, 50 and 25%; above 32.2 C only momentary "
                  "exposure, numeral 7.3.5)";
            if (work_fraction != 1.0 && work_fraction != 0.75 &&
                work_fraction != 0.50 && work_fraction != 0.25) {
                r.notes.push_back("work-rest regime of the table with a work "
                                  "fraction equal to or above the given one "
                                  "(engineering criterion)");
            }
            return r;
        }
        case RegulatoryStandard::DS024_Peru: {
            static const double limit[4][4] = {
                {31.0, 28.0, NA, NA}, {31.0, 29.0, 27.5, NA},
                {32.0, 30.0, 29.0, 28.0}, {32.5, 31.5, 30.5, 30.0}};
            static const double action[4][4] = {
                {28.0, 25.0, NA, NA}, {28.5, 26.0, 24.0, NA},
                {29.5, 27.0, 25.5, 24.5}, {30.0, 29.0, 28.0, 27.0}};
            r.limit_c = limit[row][col];
            r.action_level_c = action[row][col];
            r.allowed = !std::isnan(r.limit_c);
            r.citation = "DS 024-2016-EM, Art. 104 and Anexo 13 (Guía N.º 2, Tabla 1: "
                         "WBGT limit value and action level by workload and work "
                         "fraction)";
            if (!r.allowed) {
                r.notes.push_back("the table does not allow this workload with "
                                  "this work fraction");
            }
            return r;
        }
        case RegulatoryStandard::D1886_Colombia: {
            if (!index_c) {
                throw std::invalid_argument(
                    "Domain error [VentPy]: Decreto 1886 de 2015 (Art. 218) gives "
                    "the stay time by effective temperature: give index_c.");
            }
            const double te = *index_c;
            r.citation = "Decreto 1886 de 2015, Art. 218 (stay time: 28 C no "
                         "limit, 29 C 6 h, 30 C 4 h, 31 C 2 h, 32 C 0 h)";
            r.limit_c = 32.0;
            // Hasta 28 C el Art. 218 no limita la permanencia: infinito, no 8 h.
            r.max_hours = te <= 28.0 ? std::numeric_limits<double>::infinity()
                        : te <= 29.0 ? 6.0 : te <= 30.0 ? 4.0 : te <= 31.0 ? 2.0 : 0.0;
            r.allowed = r.max_hours > 0.0;
            if (te > 28.0 && std::fmod(te, 1.0) != 0.0) {
                r.notes.push_back("between two values of the table the upper row "
                                  "applies (engineering criterion)");
            }
            if (te > 31.0) {
                r.notes.push_back("above 31 C only rescue teams (Art. 218)");
            }
            (void)row;
            return r;
        }
    }
    throw std::invalid_argument("[VentPy] heat_limit: unsupported standard");
}

}  // namespace ventpy
