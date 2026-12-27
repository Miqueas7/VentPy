#pragma once
/**
 * @file compliance.hpp
 * @brief Verificación de cumplimiento normativo: una comprobación por tema,
 *        con su límite, su margen y la cita del artículo.
 *
 * Donde la norma no fija el valor, la comprobación queda `NotRegulated` y la
 * cita lo declara; un dato que falta da `InsufficientData`, nunca un
 * cumplimiento. El margen es (límite − medido)/límite en los máximos y
 * (medido − límite)/límite en los mínimos: negativo cuando no cumple.
 */

#include <cmath>
#include <limits>
#include <optional>
#include <string>
#include <vector>

#include "ventpy/regulations.hpp"
#include "ventpy/types.hpp"

namespace ventpy {

enum class ComplianceStatus { Compliant, NonCompliant, NotRegulated, InsufficientData };

/// Una comprobación: medido frente al límite de la norma.
struct ComplianceCheck {
    std::string topic;
    std::string check;
    double measured = std::numeric_limits<double>::quiet_NaN();
    double limit = std::numeric_limits<double>::quiet_NaN();
    std::string unit;
    std::string comparison;   ///< <=, <, >= o required
    ComplianceStatus status = ComplianceStatus::InsufficientData;
    double margin = std::numeric_limits<double>::quiet_NaN();
    std::string citation;
    std::string notes;
};

/// Aforo de entradas y salidas principales, o control general de la mina.
enum class SurveyKind { InletOutlet, General };

/// Sistema de iniciación de la voladura (el DS 132, Art. 585, distingue la guía corriente).
enum class Initiation { Fuse, Other };

namespace detail {

inline bool is_mexico(RegulatoryStandard s) {
    return s == RegulatoryStandard::NOM023_Mexico || s == RegulatoryStandard::NOM032_Mexico;
}

/// Comprobación de un máximo (`strict`: la norma dice «menor que»).
inline ComplianceCheck check_max(std::string topic, std::string check,
                                 std::optional<double> measured, double limit,
                                 std::string unit, bool strict, std::string citation,
                                 std::string notes = "") {
    ComplianceCheck c;
    c.topic = std::move(topic);
    c.check = std::move(check);
    c.limit = limit;
    c.unit = std::move(unit);
    c.comparison = strict ? "<" : "<=";
    c.citation = std::move(citation);
    c.notes = std::move(notes);
    if (!measured || std::isnan(*measured)) return c;
    c.measured = *measured;
    c.margin = (limit - *measured) / limit;
    const bool ok = strict ? *measured < limit : *measured <= limit + 1e-9;
    c.status = ok ? ComplianceStatus::Compliant : ComplianceStatus::NonCompliant;
    return c;
}

/// Comprobación de un mínimo.
inline ComplianceCheck check_min(std::string topic, std::string check,
                                 std::optional<double> measured, double limit,
                                 std::string unit, std::string citation,
                                 std::string notes = "") {
    ComplianceCheck c;
    c.topic = std::move(topic);
    c.check = std::move(check);
    c.limit = limit;
    c.unit = std::move(unit);
    c.comparison = ">=";
    c.citation = std::move(citation);
    c.notes = std::move(notes);
    if (!measured || std::isnan(*measured)) return c;
    c.measured = *measured;
    c.margin = (*measured - limit) / limit;
    c.status = *measured >= limit - 1e-9 ? ComplianceStatus::Compliant
                                         : ComplianceStatus::NonCompliant;
    return c;
}

/// Comprobación sí/no (un requisito que se cumple o no).
inline ComplianceCheck check_required(std::string topic, std::string check,
                                      std::optional<bool> met, std::string citation,
                                      std::string notes = "") {
    ComplianceCheck c;
    c.topic = std::move(topic);
    c.check = std::move(check);
    c.comparison = "required";
    c.citation = std::move(citation);
    c.notes = std::move(notes);
    if (!met) return c;
    c.measured = *met ? 1.0 : 0.0;
    c.limit = 1.0;
    c.status = *met ? ComplianceStatus::Compliant : ComplianceStatus::NonCompliant;
    return c;
}

inline ComplianceCheck not_regulated(std::string topic, std::string check,
                                     std::optional<double> measured, std::string unit,
                                     std::string citation, std::string notes = "") {
    ComplianceCheck c;
    c.topic = std::move(topic);
    c.check = std::move(check);
    if (measured) c.measured = *measured;
    c.unit = std::move(unit);
    c.status = ComplianceStatus::NotRegulated;
    c.citation = std::move(citation);
    c.notes = std::move(notes);
    return c;
}

}  // namespace detail

/**
 * @brief Comprobaciones de cumplimiento por tema. Cada función devuelve una
 *        o más comprobaciones; ninguna lanza por un dato que falta.
 */
class ComplianceCalculator {
public:
    /// Balance de aire: |ingreso − salida| / ingreso. Perú ≤ 10 % (DS 024,
    /// Art. 252 c); Chile ≤ 15 % (DS 132, Art. 139). La base del porcentaje
    /// (el ingreso) es criterio de ingeniería: ninguna norma la fija.
    [[nodiscard]] static std::vector<ComplianceCheck> air_balance(
        std::optional<double> q_in_m3min, std::optional<double> q_out_m3min,
        const RegulatoryConfig& config) {
        const std::string topic = "air_balance", check = "balance";
        const std::string basis = "percentage of the intake airflow (engineering "
                                  "criterion: the standard does not fix the basis)";
        std::optional<double> diff;
        if (q_in_m3min && q_out_m3min && *q_in_m3min > 0.0) {
            diff = std::abs(*q_in_m3min - *q_out_m3min) / *q_in_m3min * 100.0;
        }
        const auto s = config.standard();
        if (s == RegulatoryStandard::DS024_Peru) {
            return {detail::check_max(topic, check, diff, 10.0, "%", false,
                "DS 024-2016-EM, Art. 252 lit. c (difference between intakes and "
                "returns not above 10%)", basis)};
        }
        if (s == RegulatoryStandard::DS132_Chile && !config.small_mining()) {
            return {detail::check_max(topic, check, diff, 15.0, "%", false,
                "DS 132, Art. 139 (losses not above 15%)", basis)};
        }
        return {detail::not_regulated(topic, check, diff, "%",
            config.small_mining()
                ? "DS 132, Art. 628 (Título XV) sets airflow surveys and no loss limit"
                : regulation_name(config) + " sets no air balance tolerance")};
    }

    /**
     * @brief Intervalo entre aforos.
     *
     * Perú: evaluación integral semestral (DS 024, Art. 252). Chile: aforo de
     * entradas y salidas cada 3 meses y control general cada 6 (DS 132,
     * Art. 139); pequeña minería de más de 1.000 t/mes, 3 y 12 meses
     * (Art. 628); hasta 1.000 t/mes la norma no fija intervalo. Colombia:
     * cada semana (Decreto 1886, Art. 57), contado en días.
     */
    [[nodiscard]] static std::vector<ComplianceCheck> survey_interval(
        SurveyKind kind, std::optional<double> months_elapsed,
        std::optional<double> days_elapsed, std::optional<double> production_tpm,
        const RegulatoryConfig& config) {
        const std::string topic = "survey_interval", check = "interval";
        const auto s = config.standard();
        const bool general = kind == SurveyKind::General;
        if (s == RegulatoryStandard::DS024_Peru) {
            if (!general) {
                return {detail::not_regulated(topic, check, months_elapsed, "months",
                    "DS 024-2016-EM sets the half-yearly comprehensive evaluation "
                    "(Art. 252) and no separate intake and return survey interval")};
            }
            return {detail::check_max(topic, check, months_elapsed, 6.0, "months", false,
                "DS 024-2016-EM, Art. 252 (half-yearly comprehensive evaluation)")};
        }
        if (s == RegulatoryStandard::DS132_Chile) {
            if (config.small_mining()) {
                if (!production_tpm) {
                    ComplianceCheck c = detail::check_max(topic, check, std::nullopt,
                        general ? 12.0 : 3.0, "months", false,
                        "DS 132, Art. 628 (operations above 1000 t/month)",
                        "give production_tpm: up to 1000 t/month the interval is not fixed");
                    return {c};
                }
                if (*production_tpm <= 1000.0) {
                    return {detail::not_regulated(topic, check, months_elapsed, "months",
                        "DS 132, Art. 628: up to 1000 t/month the standard asks to "
                        "ventilate and wait, and fixes no survey interval")};
                }
                return {detail::check_max(topic, check, months_elapsed,
                    general ? 12.0 : 3.0, "months", false,
                    general ? "DS 132, Art. 628 (annual general control above 1000 t/month)"
                            : "DS 132, Art. 628 (quarterly intake and return survey "
                              "above 1000 t/month)")};
            }
            return {detail::check_max(topic, check, months_elapsed,
                general ? 6.0 : 3.0, "months", false,
                general ? "DS 132, Art. 139 (half-yearly general survey of the mine)"
                        : "DS 132, Art. 139 (quarterly survey of main intakes and returns)")};
        }
        if (s == RegulatoryStandard::D1886_Colombia) {
            return {detail::check_max(topic, check, days_elapsed, 7.0, "days", false,
                "Decreto 1886 de 2015, Art. 57 (weekly airflow measurement)")};
        }
        return {detail::not_regulated(topic, check, months_elapsed, "months",
            regulation_name(config) + " sets no survey interval")};
    }

    /// Panel de control en ventiladores principales de 2.831 m³/min o más
    /// (100.000 cfm): DS 024-2016-EM, Art. 251.
    [[nodiscard]] static std::vector<ComplianceCheck> main_fan_panel(
        std::optional<double> fan_q_m3min, std::optional<bool> has_control_panel,
        const RegulatoryConfig& config) {
        const std::string topic = "main_fan_panel", check = "control_panel";
        if (config.standard() != RegulatoryStandard::DS024_Peru) {
            return {detail::not_regulated(topic, check, fan_q_m3min, "m3/min",
                regulation_name(config) + " requires no control panel by fan size")};
        }
        const std::string ref = "DS 024-2016-EM, Art. 251 (control panel on main fans "
                                "of 2831 m3/min - 100000 cfm - or more)";
        if (!fan_q_m3min) return {detail::check_required(topic, check, std::nullopt, ref)};
        if (*fan_q_m3min < 2831.0) {
            ComplianceCheck c = detail::check_required(topic, check, true, ref,
                "fan below 2831 m3/min: no control panel required");
            c.measured = *fan_q_m3min;
            c.limit = 2831.0;
            c.unit = "m3/min";
            return {c};
        }
        ComplianceCheck c = detail::check_required(topic, check, has_control_panel, ref);
        c.unit = "m3/min";
        c.measured = *fan_q_m3min;
        c.limit = 2831.0;
        return {c};
    }

    /**
     * @brief Reingreso tras la voladura.
     *
     * Perú: sin tiempo, con gases y polvo bajo el Anexo 15 (DS 024, Art. 240);
     * tiro fallado 30 min (Art. 237 h). Chile: 30 min con guía corriente
     * (DS 132, Art. 585); con otro sistema la norma no fija tiempo. Colombia:
     * 15 min y gases dentro de los VLP (Decreto 1886, Art. 157); falla, 30 min
     * (Art. 158). México: 30 min y sin humo (NOM-023, 8.6.9 g; NOM-032, 7.10 s).
     */
    [[nodiscard]] static std::vector<ComplianceCheck> reentry(
        std::optional<double> minutes_since_blast, std::optional<bool> gases_below_limits,
        Initiation initiation, bool misfire, std::optional<bool> no_smoke,
        const RegulatoryConfig& config) {
        const std::string topic = "reentry";
        std::vector<ComplianceCheck> out;
        const auto s = config.standard();
        switch (s) {
            case RegulatoryStandard::DS024_Peru:
                out.push_back(misfire
                    ? detail::check_min(topic, "wait_time", minutes_since_blast, 30.0, "min",
                        "DS 024-2016-EM, Art. 237 lit. h (30 min after a misfire)")
                    : detail::not_regulated(topic, "wait_time", minutes_since_blast, "min",
                        "DS 024-2016-EM, Art. 240 fixes no waiting time: re-entry only "
                        "with gases and dust below Anexo 15"));
                out.push_back(detail::check_required(topic, "gases", gases_below_limits,
                    "DS 024-2016-EM, Art. 240 (gases and dust below the limits of Art. "
                    "110 / Anexo 15)"));
                break;
            case RegulatoryStandard::DS132_Chile:
                out.push_back(initiation == Initiation::Fuse
                    ? detail::check_min(topic, "wait_time", minutes_since_blast, 30.0, "min",
                        "DS 132, Art. 585 (30 min after the blast with safety fuse)")
                    : detail::not_regulated(topic, "wait_time", minutes_since_blast, "min",
                        "DS 132, Art. 585 fixes the 30 min only with safety fuse; for "
                        "other initiation systems the standard fixes no time"));
                if (gases_below_limits) {
                    out.push_back(detail::check_required(topic, "gases", gases_below_limits,
                        "DS 132, Art. 156 (gas detection before re-entry)"));
                }
                break;
            case RegulatoryStandard::D1886_Colombia:
                out.push_back(misfire
                    ? detail::check_min(topic, "wait_time", minutes_since_blast, 30.0, "min",
                        "Decreto 1886 de 2015, Art. 158 (30 min after a misfire)")
                    : detail::check_min(topic, "wait_time", minutes_since_blast, 15.0, "min",
                        "Decreto 1886 de 2015, Art. 157 (re-entry no earlier than 15 min)"));
                out.push_back(detail::check_required(topic, "gases", gases_below_limits,
                    "Decreto 1886 de 2015, Art. 157 (gases within the VLP)"));
                break;
            case RegulatoryStandard::NOM023_Mexico:
            case RegulatoryStandard::NOM032_Mexico: {
                const bool coal = s == RegulatoryStandard::NOM032_Mexico;
                const std::string ref = coal
                    ? "NOM-032-STPS-2008, numeral 7.10 s) (inspection after 30 min from "
                      "the blast)"
                    : "NOM-023-STPS-2012, numeral 8.6.9 g) (inspection no earlier than 30 "
                      "min after the blast and with no smoke)";
                out.push_back(detail::check_min(topic, "wait_time", minutes_since_blast,
                                                30.0, "min", ref));
                if (no_smoke || !coal) {
                    out.push_back(detail::check_required(topic, "no_smoke", no_smoke, ref));
                }
                break;
            }
        }
        return out;
    }

private:
    [[nodiscard]] static std::string regulation_name(const RegulatoryConfig& config) {
        switch (config.standard()) {
            case RegulatoryStandard::DS024_Peru:     return "DS 024-2016-EM";
            case RegulatoryStandard::DS132_Chile:    return "DS 132";
            case RegulatoryStandard::D1886_Colombia: return "Decreto 1886 de 2015";
            case RegulatoryStandard::NOM023_Mexico:  return "NOM-023-STPS-2012";
            case RegulatoryStandard::NOM032_Mexico:  return "NOM-032-STPS-2008";
        }
        return "the standard";
    }
};

}  // namespace ventpy
