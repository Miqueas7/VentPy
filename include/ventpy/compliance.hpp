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

#include "ventpy/dust_flow.hpp"
#include "ventpy/exposure.hpp"
#include "ventpy/gas_limits.hpp"
#include "ventpy/heat_stress.hpp"
#include "ventpy/methane.hpp"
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

/// Gases medidos en el escape diésel [ppm].
struct ExhaustMeasurement {
    std::optional<double> co_ppm, no2_ppm, nox_ppm, so2_ppm, aldehydes_ppm;
};

/// Gases diésel medidos en el ambiente de la labor [ppm].
struct AmbientDieselMeasurement {
    std::optional<double> co_ppm, nox_ppm, no2_ppm, formaldehyde_ppm;
};

/// Tipo de labor para la distancia del ducto al frente (Perú la fija solo en
/// desarrollo y preparación).
enum class WorkingKind { Development, Preparation, Stope };

/// Ventilación auxiliar de una labor.
struct AuxVentilationInput {
    std::optional<bool> single_access;          ///< Labor de una sola vía (frente ciego)
    std::optional<double> advance_m;            ///< Avance de la labor [m]
    std::optional<bool> has_auxiliary_fan;
    std::optional<double> duct_to_face_m;       ///< Extremo del ducto al frente [m]
    WorkingKind working = WorkingKind::Development;
    std::optional<double> emergency_pipe_to_face_m;  ///< Tubería de emergencia (México)
};

/// Categorías de las labores subterráneas de carbón del Decreto 1886 de 2015,
/// Art. 58: I «no grisutuosos» (el metano no alcanza 0 %), II «débilmente
/// grisutuosos» (≤ 0,3 %) y III «fuertemente grisutuosos» (> 0,3 %). Las fija
/// la autoridad minera.
enum class CoalCategory { I, II, III };

/// Forma de la sílice cristalina respirable (cambia el límite).
enum class SilicaType { Quartz, Cristobalite, Tridymite, Tripoli };

/// Medición de polvo [mg/m³] con su jornada. NaN o vacío = no se midió.
struct DustMeasurement {
    std::optional<double> inhalable_mgm3;
    std::optional<double> respirable_mgm3;
    std::optional<double> silica_mgm3;
    std::optional<double> total_mgm3;   ///< Solo Chile: polvo total no especificado (DS 594, Art. 66)
    double hours_day = 8.0;
    std::optional<double> hours_week;
    double altitude_masl = 0.0;   ///< Solo Chile: Fa sobre 1.000 msnm (DS 594, Art. 63)
    /// Carbón: antracita. Perú y México carbón: 0,4 en vez de 0,9 (bituminoso); Chile
    /// carbón: el DS 594 solo tiene bituminoso (1,7), con antracita queda no regulado;
    /// Colombia remite a la ACGIH. Con Perú, México o Chile general no cambia nada (lo dice la nota).
    bool anthracite = false;
    SilicaType silica_type = SilicaType::Quartz;
};

/// Medición de carga térmica.
struct HeatInput {
    std::optional<double> wet_bulb_c;
    std::optional<double> globe_c;
    std::optional<double> dry_bulb_c;
    std::optional<double> air_velocity_ms;
    std::optional<double> metabolic_kcalh;   ///< Solo Chile: fija la carga si no se da workload
    std::optional<double> exposure_hours;    ///< Solo Colombia: tiempo de permanencia
    bool solar = false;
    std::optional<Workload> workload;
    double work_fraction = 1.0;
};

/// Exposición a un gas, en la unidad de su tabla: ppm; % para el O2 y para el CH4
/// cuando la tabla de la norma lo da en % (Chile, Colombia).
/// Vacío = no se midió.
struct GasExposureMeasurement {
    GasType gas = GasType::CO;
    std::optional<double> twa;      ///< Promedio ponderado de la jornada
    std::optional<double> stel;     ///< Promedio de 15 min
    std::optional<double> peak;     ///< Lectura más alta (techo, excesos; máximo de O2)
    std::optional<double> lowest;   ///< Lectura más baja (solo O2)
    double hours_day = 8.0;
    std::optional<double> hours_week;
    std::optional<int> excursions_per_day;   ///< Excesos sobre el TWA en la jornada
    std::optional<double> min_gap_min;       ///< Menor intervalo entre excesos [min]
};

namespace detail {

inline bool is_mexico(RegulatoryStandard s) {
    return s == RegulatoryStandard::NOM023_Mexico || s == RegulatoryStandard::NOM032_Mexico;
}

/// Una medición negativa no existe (salvo una temperatura): error, nunca un cumplimiento.
inline void require_physical(const ComplianceCheck& c, double measured) {
    if (c.unit != "C" && measured < 0.0) {
        throw std::invalid_argument("Domain error [VentPy]: " + c.topic + " " + c.check +
                                    " must be >= 0 " + c.unit + ".");
    }
}

inline void require_non_negative(std::optional<double> v, const char* what) {
    if (v && *v < 0.0) {
        throw std::invalid_argument(std::string("Domain error [VentPy]: ") + what +
                                    " must be >= 0.");
    }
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
    require_physical(c, *measured);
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
    require_physical(c, *measured);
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

/// Preajuste de carbón de la misma norma (para decir dónde aplica un dato de carbón).
inline const char* coal_preset(RegulatoryStandard s) {
    return s == RegulatoryStandard::DS024_Peru ? "peru-coal"
         : s == RegulatoryStandard::DS132_Chile ? "chile-coal"
         : s == RegulatoryStandard::D1886_Colombia ? "colombia-coal"
         : "mexico-coal";
}

inline void add_note(ComplianceCheck& c, const std::string& note) {
    c.notes += (c.notes.empty() ? "" : "; ") + note;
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
        detail::require_non_negative(q_in_m3min, "air_balance q_in_m3min");
        detail::require_non_negative(q_out_m3min, "air_balance q_out_m3min");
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
        if (s == RegulatoryStandard::NOM032_Mexico) {
            return {detail::check_max(topic, check, days_elapsed, 7.0, "days", false,
                "NOM-032-STPS-2008, numeral 8.1.11.1 (airflow measured at least once a "
                "week)")};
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
        detail::require_non_negative(fan_q_m3min, "fan_q_m3min");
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
                        "DS 024-2016-EM, Art. 237 lit. h (30 min after a misfire in "
                        "non-electric blasting)")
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
                        "Decreto 1886 de 2015, Art. 158, as amended by Decreto 944 de 2022, "
                        "Art. 17 (30 min after a misfire)")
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

    /**
     * @brief Gases del escape diésel. Perú: CO bajo 500 ppm y NO2 ≤ 100 ppm
     * (DS 024, Art. 254 c y d). Chile: CO 2.000 y NOx 1.000 ppm (DS 132,
     * Art. 135 b). México: CO 0,25 %, NO2 0,10 %, SO2 0,10 % y aldehídos
     * 0,001 % (NOM-023, 8.11.6 e); carbón, CO 0,0025 % tal como lo escribe la
     * NOM-032 (13.5.15 e). Colombia no fija límites de escape.
     */
    [[nodiscard]] static std::vector<ComplianceCheck> diesel_exhaust(
        const ExhaustMeasurement& m, const RegulatoryConfig& config) {
        const std::string topic = "diesel_exhaust";
        const auto s = config.standard();
        struct Row { const char* check; std::optional<double> value; };
        const Row rows[] = {{"co", m.co_ppm}, {"no2", m.no2_ppm}, {"nox", m.nox_ppm},
                            {"so2", m.so2_ppm}, {"aldehydes", m.aldehydes_ppm}};
        std::vector<ComplianceCheck> out;
        for (const Row& r : rows) {
            if (!r.value) continue;
            const std::string gas = r.check;
            std::optional<double> lim;
            bool strict = false;
            std::string ref, notes;
            if (s == RegulatoryStandard::DS024_Peru) {
                if (gas == "co") { lim = 500.0; strict = true;
                    ref = "DS 024-2016-EM, Art. 254 lit. c (CO in the exhaust below 500 ppm)"; }
                if (gas == "no2") { lim = 100.0;
                    ref = "DS 024-2016-EM, Art. 254 lit. d (NO2 in the exhaust not above 100 ppm)"; }
            } else if (s == RegulatoryStandard::DS132_Chile) {
                if (gas == "co") { lim = 2000.0;
                    ref = "DS 132, Art. 135 lit. b (stop the equipment if CO in the exhaust exceeds 2000 ppm)"; }
                if (gas == "nox") { lim = 1000.0;
                    ref = "DS 132, Art. 135 lit. b (stop the equipment if NOx in the exhaust exceeds 1000 ppm)"; }
            } else if (detail::is_mexico(s)) {
                const bool coal = s == RegulatoryStandard::NOM032_Mexico;
                ref = coal ? "NOM-032-STPS-2008, numeral 13.5.15 e) (fortnightly exhaust "
                             "measurement within 30 cm)"
                           : "NOM-023-STPS-2012, numeral 8.11.6 e) (monthly exhaust "
                             "measurement within 30 cm)";
                if (gas == "co") {
                    lim = coal ? 25.0 : 2500.0;
                    if (coal) notes = "CO 0.0025% (25 ppm) as printed in the standard";
                }
                if (gas == "no2" || gas == "so2") lim = 1000.0;   // 0,10 %
                if (gas == "aldehydes") lim = 10.0;               // 0,001 %
                if (!lim) ref.clear();
            }
            if (lim) {
                out.push_back(detail::check_max(topic, gas, r.value, *lim, "ppm", strict,
                                                ref, notes));
            } else {
                out.push_back(detail::not_regulated(topic, gas, r.value, "ppm",
                    s == RegulatoryStandard::D1886_Colombia
                        ? "Decreto 1886 de 2015 fixes no exhaust limits (the exhaust CO "
                          "only sets the diesel factor, Art. 54 par. 2)"
                        : regulation_name(config) + " fixes no exhaust limit for this gas"));
            }
        }
        if (out.empty()) {
            ComplianceCheck c;
            c.topic = topic;
            c.check = "co";
            c.unit = "ppm";
            c.notes = "no exhaust gas given";
            out.push_back(c);
        }
        return out;
    }

    /**
     * @brief Gases diésel en el ambiente de la labor. Perú: CO 25 y NO2 3 ppm
     * (DS 024, Art. 254 e, con el Anexo 15). Chile: CO 40, NOx 20 y aldehído
     * fórmico 1,6 ppm (DS 132, Art. 135 a). México carbón: CO 50 ppm
     * (NOM-032, 8.1.12.13). Colombia y la NOM-023: los límites generales de
     * `gas_limits`.
     */
    [[nodiscard]] static std::vector<ComplianceCheck> diesel_ambient(
        const AmbientDieselMeasurement& m, const RegulatoryConfig& config) {
        const std::string topic = "diesel_ambient";
        const auto s = config.standard();
        struct Row { const char* check; std::optional<double> value; };
        const Row rows[] = {{"co", m.co_ppm}, {"nox", m.nox_ppm}, {"no2", m.no2_ppm},
                            {"formaldehyde", m.formaldehyde_ppm}};
        std::vector<ComplianceCheck> out;
        for (const Row& r : rows) {
            if (!r.value) continue;
            const std::string gas = r.check;
            std::optional<double> lim;
            std::string ref;
            if (s == RegulatoryStandard::DS024_Peru) {
                if (gas == "co") lim = 25.0;
                if (gas == "no2") lim = 3.0;
                ref = "DS 024-2016-EM, Art. 254 lit. e (suspend the equipment if the "
                      "workplace exceeds the TWA of Anexo 15)";
            } else if (s == RegulatoryStandard::DS132_Chile) {
                if (gas == "co") lim = 40.0;
                if (gas == "nox") lim = 20.0;
                if (gas == "formaldehyde") lim = 1.6;
                ref = "DS 132, Art. 135 lit. a (stop the equipment if the workplace "
                      "exceeds CO 40, NOx 20 or formaldehyde 1.6 ppm)";
            } else if (s == RegulatoryStandard::NOM032_Mexico && gas == "co") {
                lim = 50.0;
                ref = "NOM-032-STPS-2008, numeral 8.1.12.13 (no personnel exposed above "
                      "50 ppm CO)";
            }
            if (lim) {
                out.push_back(detail::check_max(topic, gas, r.value, *lim, "ppm", false, ref));
            } else {
                out.push_back(detail::not_regulated(topic, gas, r.value, "ppm",
                    regulation_name(config) + " fixes no diesel stop limit for this gas "
                    "in the workplace (compare with gas_limits)"));
            }
        }
        if (out.empty()) {
            ComplianceCheck c;
            c.topic = topic;
            c.check = "co";
            c.unit = "ppm";
            c.notes = "no workplace gas given";
            out.push_back(c);
        }
        return out;
    }

    /**
     * @brief Ventilación auxiliar. Perú: obligatoria en labores de una vía con
     * más de 60 m de avance; ducto a 15 m o menos del frente en desarrollo y
     * preparación (DS 024, Art. 246 f). Chile: tubería a 30 m o menos en las
     * galerías en desarrollo (DS 132, Art. 141; en tajos no rige). Colombia:
     * obligatoria en frentes ciegos de más de 10 m (Decreto 1886, Art. 61
     * num. 4). México: ducto a menos de 30 m y tubería
     * de emergencia a menos de 5 m (NOM-023, 8.4.4 c y e); la NOM-032 no fija
     * distancias (8.1.10.18).
     */
    [[nodiscard]] static std::vector<ComplianceCheck> auxiliary_ventilation(
        const AuxVentilationInput& in, const RegulatoryConfig& config) {
        const std::string topic = "auxiliary_ventilation";
        const auto s = config.standard();
        detail::require_non_negative(in.advance_m, "advance_m");
        std::vector<ComplianceCheck> out;

        if (in.single_access || in.advance_m || in.has_auxiliary_fan) {
            const char* req = "auxiliary_fan_required";
            std::optional<double> threshold;
            std::string ref;
            if (s == RegulatoryStandard::DS024_Peru) {
                threshold = 60.0;
                ref = "DS 024-2016-EM, Art. 246 lit. f (auxiliary ventilation in "
                      "single-access workings advanced more than 60 m)";
            } else if (s == RegulatoryStandard::D1886_Colombia) {
                threshold = 10.0;
                ref = "Decreto 1886 de 2015, Art. 55 (ventilation by diffusion is "
                      "prohibited beyond 10 m: auxiliary ventilation in longer blind faces; "
                      "Art. 61 num. 4 for Category III)";
            }
            if (!threshold) {
                out.push_back(detail::not_regulated(topic, req, in.advance_m, "m",
                    regulation_name(config) + " fixes no advance from which auxiliary "
                    "ventilation is required"));
            } else if (!in.single_access || !in.advance_m) {
                out.push_back(detail::check_required(topic, req, std::nullopt, ref,
                    "give single_access and advance_m"));
            } else if (!*in.single_access || *in.advance_m <= *threshold) {
                ComplianceCheck c = detail::check_required(topic, req, true, ref,
                    s == RegulatoryStandard::DS024_Peru
                        ? "not required at this advance unless environmental conditions "
                          "require it (Art. 246 lit. f)"
                        : "not required by the standard at this advance");
                c.measured = *in.advance_m;
                c.limit = *threshold;
                c.unit = "m";
                out.push_back(c);
            } else {
                ComplianceCheck c = detail::check_required(topic, req, in.has_auxiliary_fan, ref);
                out.push_back(c);
            }
        }

        if (in.duct_to_face_m) {
            const char* chk = "duct_to_face";
            if (s == RegulatoryStandard::DS024_Peru && in.working != WorkingKind::Stope) {
                out.push_back(detail::check_max(topic, chk, in.duct_to_face_m, 15.0, "m", false,
                    "DS 024-2016-EM, Art. 246 lit. f (ducts not farther than 15 m from "
                    "the face in development and preparation)"));
            } else if (s == RegulatoryStandard::DS132_Chile && in.working != WorkingKind::Stope) {
                out.push_back(detail::check_max(topic, chk, in.duct_to_face_m, 30.0, "m", false,
                    "DS 132, Art. 141 (end of the duct not farther than 30 m from the face)"));
            } else if (s == RegulatoryStandard::NOM023_Mexico) {
                out.push_back(detail::check_max(topic, chk, in.duct_to_face_m, 30.0, "m", true,
                    "NOM-023-STPS-2012, numeral 8.4.4 c) (duct less than 30 m from the face)"));
            } else {
                out.push_back(detail::not_regulated(topic, chk, in.duct_to_face_m, "m",
                    s == RegulatoryStandard::DS024_Peru
                        ? "DS 024-2016-EM, Art. 246 lit. f fixes the 15 m only in "
                          "development and preparation, not in stopes"
                    : s == RegulatoryStandard::DS132_Chile
                        ? "DS 132, Art. 141 fixes the 30 m only in development drifts, "
                          "not in stopes"
                    : s == RegulatoryStandard::D1886_Colombia
                        ? "Decreto 1886 de 2015 fixes no duct distance to the face (Art. "
                          "55 tolerates diffusion only up to 10 m)"
                        : "NOM-032-STPS-2008, numeral 8.1.10.18, fixes no duct distance "
                          "to the face"));
            }
        }

        if (in.emergency_pipe_to_face_m) {
            const char* chk = "emergency_pipe_to_face";
            if (s == RegulatoryStandard::NOM023_Mexico) {
                out.push_back(detail::check_max(topic, chk, in.emergency_pipe_to_face_m, 5.0,
                    "m", true,
                    "NOM-023-STPS-2012, numeral 8.4.4 e) (emergency pipe less than 5 m "
                    "from the face)"));
            } else {
                out.push_back(detail::not_regulated(topic, chk, in.emergency_pipe_to_face_m,
                    "m", regulation_name(config) + " fixes no emergency pipe distance"));
            }
        }

        if (out.empty()) {
            ComplianceCheck c;
            c.topic = topic;
            c.check = "duct_to_face";
            c.unit = "m";
            c.notes = "no auxiliary ventilation data given";
            out.push_back(c);
        }
        return out;
    }

    /// Polvo inhalable, respirable y sílice con el límite corregido por jornada
    /// (México NOM-010, 10.4.1; Chile Fj y Fa del DS 594). Perú no da método:
    /// el límite queda sin corregir y la nota lo dice. Colombia remite a la ACGIH.
    /// Chile carbón: el polvo respirable es el «Carbón Bituminoso < 5% Cuarzo»
    /// del DS 594, Art. 66 (1,7 mg/m³); el DS 594 no tiene fila de antracita.
    [[nodiscard]] static std::vector<ComplianceCheck> dust(
        const DustMeasurement& in, const RegulatoryConfig& config) {
        const std::string topic = "dust";
        detail::require_non_negative(in.inhalable_mgm3, "dust inhalable_mgm3");
        detail::require_non_negative(in.respirable_mgm3, "dust respirable_mgm3");
        detail::require_non_negative(in.silica_mgm3, "dust silica_mgm3");
        detail::require_non_negative(in.total_mgm3, "dust total_mgm3");
        const auto s = config.standard();
        std::vector<ComplianceCheck> out;
        const bool any = in.inhalable_mgm3 || in.respirable_mgm3 || in.silica_mgm3 ||
                         in.total_mgm3;
        if (s == RegulatoryStandard::D1886_Colombia) {
            const std::string ref = "Decreto 1886 de 2015, Art. 74 (refers to the ACGIH TLVs "
                                    "and fixes no value)";
            if (in.respirable_mgm3 || !in.total_mgm3) {
                out.push_back(detail::not_regulated(topic, "respirable", in.respirable_mgm3,
                    "mg/m3", ref));
            }
            if (in.total_mgm3) {
                out.push_back(detail::not_regulated(topic, "total", in.total_mgm3, "mg/m3", ref));
            }
            return out;
        }
        const ShiftFactor sf = shift_factor(s, in.hours_day, in.hours_week);
        std::string shift_note;
        if (sf.factor != 1.0) {
            shift_note = "limit x " + std::to_string(sf.factor).substr(0, 4) +
                         " for the shift (" + sf.citation + ")";
        }
        for (const auto& n : sf.notes) shift_note += (shift_note.empty() ? "" : "; ") + n;
        const double f = sf.factor;
        // la antracita solo cuenta con el preajuste de carbón: con el general se avisa
        const auto con_nota = [&](std::vector<ComplianceCheck> v) {
            if (in.anthracite && !config.coal()) {
                for (auto& c : v) {
                    if (c.check == "respirable") {
                        detail::add_note(c, std::string("anthracite applies only with ") +
                                                detail::coal_preset(s));
                    }
                }
            }
            return v;
        };

        if (s == RegulatoryStandard::DS132_Chile) {
            AtmosphericParams atm;
            atm.altitude_masl = in.altitude_masl;
            const double fa = DustFlowCalculator::respirable_limit_mg_m3(config, atm) / 2.4;
            std::string note = shift_note;
            if (fa != 1.0) {
                note += std::string(note.empty() ? "" : "; ") + "limit x Fa " +
                        std::to_string(fa).substr(0, 4) + " (DS 594, Art. 63)";
            }
            if (in.inhalable_mgm3) {
                // DS 594, Art. 66: notas (3) polvo total y (4) fracción respirable, ninguna inhalable.
                out.push_back(detail::not_regulated(topic, "inhalable", in.inhalable_mgm3,
                    "mg/m3", "DS 594, Art. 66 fixes total dust (note 3) and the respirable "
                    "fraction (note 4), no inhalable fraction",
                    "give the value as total_mgm3 or respirable_mgm3"));
            }
            if ((in.respirable_mgm3 || !any) && config.coal() && in.anthracite) {
                out.push_back(detail::not_regulated(topic, "respirable", in.respirable_mgm3,
                    "mg/m3", "DS 594, Art. 66 lists bituminous coal with less than 5% quartz "
                    "(1.7 mg/m3) and no anthracite value"));
            } else if ((in.respirable_mgm3 || !any) && config.coal()) {
                // DS 594, Art. 66: «Carbón Bituminoso < 5% Cuarzo» 1,7 mg/m³, nota (4) fracción respirable.
                out.push_back(detail::check_max(topic, "respirable", in.respirable_mgm3,
                    1.7 * f * fa, "mg/m3", false,
                    "DS 594, Art. 66 (bituminous coal with less than 5% quartz, respirable "
                    "fraction, 1.7 mg/m3, corrected by Fj and Fa)",
                    note + (note.empty() ? "" : "; ") +
                        "bituminous coal assumed; with 5% quartz or more compare the silica"));
            } else if (in.respirable_mgm3 || !any) {
                out.push_back(detail::check_max(topic, "respirable", in.respirable_mgm3,
                    2.4 * f * fa, "mg/m3", false,
                    "DS 594, Art. 66 (respirable dust 2.4 mg/m3, corrected by Fj and Fa)",
                    note));
            }
            if (in.silica_mgm3) {
                // DS 594, Art. 66: cuarzo y tierra de trípoli 0,08; cristobalita y tridimita 0,04.
                const bool half = in.silica_type == SilicaType::Cristobalite ||
                                  in.silica_type == SilicaType::Tridymite;
                out.push_back(detail::check_max(topic, "silica", in.silica_mgm3,
                    (half ? 0.04 : 0.08) * f * fa, "mg/m3", false,
                    half ? "DS 594, Art. 66 (respirable cristobalite or tridymite 0.04 mg/m3, "
                           "corrected by Fj and Fa)"
                         : "DS 594, Art. 66 (respirable quartz or tripoli earth 0.08 mg/m3, "
                           "corrected by Fj and Fa)", note));
            }
            if (in.total_mgm3) {
                // DS 594, Art. 66: «Polvos no Especificados (Total)» 8 mg/m3, nota (3).
                out.push_back(detail::check_max(topic, "total", in.total_mgm3, 8.0 * f * fa,
                    "mg/m3", false,
                    "DS 594, Art. 66 (non-specified dust, total, 8 mg/m3, corrected by Fj and "
                    "Fa; note 3: free of asbestos and with less than 1% free crystalline "
                    "silica)", note));
            }
            return con_nota(out);
        }

        const bool mx = detail::is_mexico(s);
        const std::string inh_ref = mx
            ? "NOM-010-STPS-2014, Tabla I.1, fila 609 (inhalable dust 10 mg/m3)"
            : "DS 024-2016-EM, Anexo 15 (inhalable dust 10 mg/m3)";
        const std::string resp_ref = mx
            ? "NOM-010-STPS-2014, Tabla I.1, fila 609 (respirable dust 3 mg/m3)"
            : "DS 024-2016-EM, Art. 111 (respirable dust 3 mg/m3)";
        const bool tripoli = in.silica_type == SilicaType::Tripoli;
        const std::string sil_ref = mx
            ? "NOM-010-STPS-2014, Tabla I.1, filas 668 to 670 (respirable crystalline "
              "silica: quartz, cristobalite and tripoli 0.025 mg/m3)"
            : tripoli
                ? "DS 024-2016-EM, Anexo 15, row 50 (respirable crystalline silica, tripoli, "
                  "0.1 mg/m3 TWA)"
                : "DS 024-2016-EM, Anexo 15, rows 47 to 49 (respirable cristobalite, quartz "
                  "and tridymite 0.05 mg/m3)";
        if (in.inhalable_mgm3 || !any) {
            out.push_back(detail::check_max(topic, "inhalable", in.inhalable_mgm3, 10.0 * f,
                "mg/m3", false, inh_ref, shift_note));
        }
        // sin ningún valor se piden las dos fracciones, no solo la inhalable
        if ((in.respirable_mgm3 || !any) && config.coal()) {
            // Polvo de carbón: el límite propio de la tabla, no el de polvo respirable general.
            const double lim = in.anthracite ? 0.4 : 0.9;
            const std::string ref = mx
                ? "NOM-010-STPS-2014, Tabla I.1, filas 143 and 144 (respirable coal dust: "
                  "anthracite 0.4 mg/m3, bituminous or lignite 0.9 mg/m3)"
                : "DS 024-2016-EM, Anexo 15, rows 42 and 43 (coal dust: anthracite 0.4 mg/m3, "
                  "bituminous 0.9 mg/m3 TWA; fraction not stated, evaluated as respirable)";
            std::string note = in.anthracite ? shift_note
                : "bituminous coal assumed: set anthracite for 0.4 mg/m3";
            if (!in.anthracite && !shift_note.empty()) note += "; " + shift_note;
            out.push_back(detail::check_max(topic, "respirable", in.respirable_mgm3, lim * f,
                "mg/m3", false, ref, note));
        } else if (in.respirable_mgm3 || !any) {
            out.push_back(detail::check_max(topic, "respirable", in.respirable_mgm3, 3.0 * f,
                "mg/m3", false, resp_ref, shift_note));
        }
        if (in.silica_mgm3) {
            out.push_back(detail::check_max(topic, "silica", in.silica_mgm3,
                (tripoli && !mx ? 0.1 : *silica_limit_mg_m3(s)) * f, "mg/m3", false, sil_ref,
                shift_note));
        }
        if (in.total_mgm3) {
            // Perú y México ya tienen la fila inhalable: no se duplica.
            out.push_back(detail::not_regulated(topic, "total", in.total_mgm3, "mg/m3",
                mx ? "NOM-010-STPS-2014, Tabla I.1, fila 609 fixes inhalable and respirable "
                     "fractions, not total dust"
                   : "DS 024-2016-EM, Anexo 15, note (1): the 10 mg/m3 inhalable (total) "
                     "limit is the inhalable check",
                "give the value as inhalable_mgm3"));
        }
        return con_nota(out);
    }

    /// Metano [% vol] en un sitio. Colombia y México carbón: límites de
    /// `MethaneCalculator::limit`; antes de disparar, < 0,5 % (Decreto 1886,
    /// Art. 162) o ≤ 0,5 % (NOM-032). Perú carbón: sobre 0,5 % la zona es
    /// grisutosa (Art. 259), sin límite de paralización. Chile carbón: los
    /// límites por sitio del Art. 274 y, antes de tronar, ≤ 1,5 % (Art. 285);
    /// ambos son del Título V, así que con `chile()` el metano no está regulado.
    [[nodiscard]] static std::vector<ComplianceCheck> methane(
        MethaneSite site, std::optional<double> ch4_percent, bool before_blasting,
        const RegulatoryConfig& config) {
        const std::string topic = "methane";
        const auto s = config.standard();
        if (!config.coal() && s == RegulatoryStandard::DS132_Chile) {
            return {detail::not_regulated(topic, "ch4", ch4_percent, "%",
                "DS 132, Título V (Arts. 274 and 285) sets methane limits only for "
                "coal mines",
                "applies to coal mines: use chile-coal")};
        }
        if (!config.coal()) {
            const char* name = s == RegulatoryStandard::DS024_Peru ? "peru-coal"
                             : s == RegulatoryStandard::D1886_Colombia ? "colombia-coal"
                             : "mexico-coal";
            return {detail::not_regulated(topic, "ch4", ch4_percent, "%",
                regulation_name(config) + " sets methane limits only for coal mines",
                std::string("applies to coal mines: use ") + name)};
        }
        if (s == RegulatoryStandard::DS024_Peru) {
            std::string note;
            if (ch4_percent && *ch4_percent > 0.5) {
                note = "gassy zone: the airflow per person doubles (Art. 259 a); measure "
                       "the return methane every hour (b); if there is an explosion "
                       "hazard, remove it at once (c) and evacuate the mine until "
                       "conditions are normal (d)";
            }
            return {detail::not_regulated(topic, "ch4", ch4_percent, "%",
                "DS 024-2016-EM, Art. 259 (more than 0.5% classifies the zone as gassy; "
                "no stop limit)", note)};
        }
        if (before_blasting && s == RegulatoryStandard::DS132_Chile) {
            return {detail::check_max(topic, "ch4", ch4_percent, 1.5, "%", false,
                "DS 132, Art. 285 (blasting only if methane does not exceed 1.5%)")};
        }
        if (before_blasting && (s == RegulatoryStandard::D1886_Colombia ||
                                s == RegulatoryStandard::NOM032_Mexico)) {
            const bool co = s == RegulatoryStandard::D1886_Colombia;
            return {detail::check_max(topic, "ch4", ch4_percent, 0.5, "%", co,
                co ? "Decreto 1886 de 2015, Art. 162 (blasting only with less than 0.5% "
                     "methane)"
                   : "NOM-032-STPS-2008, numeral 7.10 a) (blasting with up to 0.5% "
                     "methane at the faces)")};
        }
        if (s == RegulatoryStandard::DS132_Chile && site == MethaneSite::StopeReturn) {
            // el 0,75 % del retorno de tajo es criterio de la proyección, no del Art. 274
            return {detail::not_regulated(topic, "ch4", ch4_percent, "%",
                "DS 132, Art. 274 fixes 2% at coal-winning faces and 0.75% in the general "
                "return drifts; it fixes no value for a stope return")};
        }
        const auto [lim, ref] = MethaneCalculator::limit(site, config);
        // Colombia («a partir de las cuales») y México («se alcance»): el límite mismo ya
        // obliga a parar, así que se compara con «<». Chile («no supere»): «<=».
        const bool strict = s != RegulatoryStandard::DS132_Chile;
        return {detail::check_max(topic, "ch4", ch4_percent, lim, "%", strict, ref,
            strict ? "reaching the limit already requires stopping work: compared with <"
                   : "")};
    }

    /**
     * @brief Frecuencia de las lecturas de metano en minas de carbón.
     *
     * - Colombia (Decreto 1886 de 2015, Art. 60, por la categoría del Art. 58):
     *   I, al iniciar cada turno y antes de cualquier voladura; II, además, por
     *   lo menos cada 2 h (la «o» del num. 2 se lee como suma: lado seguro);
     *   III, antes de cada turno y en forma permanente y continua.
     * - Chile (DS 132): cada 30 min como máximo (Art. 279) y antes de tronar
     *   (Art. 285).
     * - Perú (DS 024-2016-EM, Art. 259 b): cada hora en zona gaseada
     *   (metano > 0,5 %); fuera de ella la norma no fija intervalo.
     * - México (NOM-032-STPS-2008): al inicio, durante y al final de cada turno
     *   (8.2.13.2, numeración tal como sale en el DOF bajo el 8.1.13) y antes
     *   de disparar (7.10 a y b); sin intervalo fijo.
     *
     * Fuera de un preset de carbón no está regulado. Un dato que la regla
     * necesita y falta da `InsufficientData`.
     */
    [[nodiscard]] static std::vector<ComplianceCheck> methane_monitoring(
        std::optional<double> interval_min, std::optional<bool> continuous,
        std::optional<CoalCategory> category, std::optional<bool> at_shift_start,
        std::optional<bool> before_blasting, std::optional<double> ch4_percent,
        const RegulatoryConfig& config) {
        const std::string topic = "methane_monitoring";
        detail::require_non_negative(interval_min, "methane_monitoring interval_min");
        detail::require_non_negative(ch4_percent, "methane_monitoring ch4_percent");
        const auto s = config.standard();
        if (!config.coal()) {
            const char* name = detail::coal_preset(s);
            const std::string ref =
                s == RegulatoryStandard::DS132_Chile
                    ? "DS 132, Título V (Art. 279) sets the methane readings only for coal mines"
                : s == RegulatoryStandard::DS024_Peru
                    ? "DS 024-2016-EM sets the hourly methane reading (Art. 259 lit. b) only "
                      "for gassy zones of coal mines"
                : s == RegulatoryStandard::D1886_Colombia
                    ? "Decreto 1886 de 2015, Art. 60 sets the methane readings for the coal "
                      "mine categories of Art. 58"
                    : "NOM-023-STPS-2012 excludes coal mines (numeral 2.2 b), which fall "
                      "under NOM-032-STPS-2008";
            return {detail::not_regulated(topic, "interval", interval_min, "min", ref,
                std::string("applies to coal mines: use ") + name)};
        }
        std::vector<ComplianceCheck> out;
        if (s == RegulatoryStandard::D1886_Colombia) {
            if (!category) {
                ComplianceCheck c;
                c.topic = topic;
                c.check = "coal_category";
                c.citation = "Decreto 1886 de 2015, Arts. 58 and 60";
                c.notes = "give coal_category (I, II or III): Art. 60 sets the readings by "
                          "the Art. 58 category";
                return {c};
            }
            const std::string ref =
                *category == CoalCategory::I
                    ? "Decreto 1886 de 2015, Art. 60 num. 1 (Category I: at the start of each "
                      "shift and before any blasting)"
                : *category == CoalCategory::II
                    ? "Decreto 1886 de 2015, Art. 60 num. 2 (Category II: at the start of each "
                      "shift, before any blasting and at least every 2 h during the shift)"
                    : "Decreto 1886 de 2015, Art. 60 num. 3 (Category III: before each shift "
                      "and permanently and continuously at the sites of Art. 46)";
            out.push_back(detail::check_required(topic, "at_shift_start", at_shift_start, ref));
            if (*category == CoalCategory::III) {
                out.push_back(detail::check_required(topic, "continuous", continuous, ref));
                if (interval_min) {
                    out.push_back(detail::not_regulated(topic, "interval", interval_min, "min",
                        "Decreto 1886 de 2015, Art. 60 num. 3 asks for continuous monitoring "
                        "in Category III and fixes no interval"));
                }
                return out;
            }
            out.push_back(detail::check_required(topic, "before_blasting", before_blasting, ref));
            if (*category == CoalCategory::II) {
                out.push_back(detail::check_max(topic, "interval", interval_min, 120.0, "min",
                                                false, ref));
            } else if (interval_min) {
                out.push_back(detail::not_regulated(topic, "interval", interval_min, "min",
                    "Decreto 1886 de 2015, Art. 60 num. 1 fixes no interval for Category I"));
            }
            return out;
        }
        if (s == RegulatoryStandard::DS132_Chile) {
            out.push_back(detail::check_max(topic, "interval", interval_min, 30.0, "min", false,
                "DS 132, Art. 279 (methane measured at least every 30 min in the airflow "
                "and at the working faces)"));
            out.push_back(detail::check_required(topic, "before_blasting", before_blasting,
                "DS 132, Art. 285 (methane checked before loading the holes, before "
                "firing and after the blast)"));
            return out;
        }
        if (s == RegulatoryStandard::DS024_Peru) {
            const std::string ref = "DS 024-2016-EM, Art. 259 lit. b (gassy zone, more than "
                                    "0.5% methane: methane of the return air every hour)";
            if (!ch4_percent) {
                ComplianceCheck c = detail::check_max(topic, "interval", std::nullopt, 60.0,
                    "min", false, ref,
                    "give ch4_percent: the hourly reading applies only in a gassy zone");
                if (interval_min) c.measured = *interval_min;
                return {c};
            }
            if (*ch4_percent > 0.5) {
                return {detail::check_max(topic, "interval", interval_min, 60.0, "min", false,
                                          ref)};
            }
            return {detail::not_regulated(topic, "interval", interval_min, "min",
                "DS 024-2016-EM, Art. 259 lit. b sets hourly readings only in gassy zones "
                "(more than 0.5% methane); outside them it fixes no interval")};
        }
        // México carbón: NOM-032-STPS-2008.
        out.push_back(detail::check_required(topic, "at_shift_start", at_shift_start,
            "NOM-032-STPS-2008, numeral 8.2.13.2 as printed under 8.1.13 (methane measured "
            "at the start, during and at the end of each shift at all faces)",
            "only the start of the shift is checked"));
        out.push_back(detail::check_required(topic, "before_blasting", before_blasting,
            "NOM-032-STPS-2008, numeral 7.10 a) and b) (methane measured at the face "
            "before firing)"));
        if (interval_min) {
            out.push_back(detail::not_regulated(topic, "interval", interval_min, "min",
                "NOM-032-STPS-2008, numeral 8.2.13.2 asks for readings during each shift "
                "and fixes no interval"));
        }
        return out;
    }

    /// Velocidad del aire [m/s → m/min] contra la mínima y la máxima de la
    /// norma; donde la norma no fija una, la fila queda `NotRegulated`.
    [[nodiscard]] static std::vector<ComplianceCheck> air_velocity(
        std::optional<double> velocity_ms, std::optional<CoalAirway> coal_airway,
        ZoneType zone, bool diesel, const RegulatoryConfig& config,
        bool blasting_agents = false) {
        const std::string topic = "air_velocity";
        const auto s = config.standard();
        std::optional<double> v;
        if (velocity_ms && !std::isnan(*velocity_ms)) v = *velocity_ms * 60.0;
        const auto ref = regulation_reference(RegulatoryTopic::AirVelocityLimits, config);
        std::vector<ComplianceCheck> out;
        if (s == RegulatoryStandard::D1886_Colombia && config.coal() && !coal_airway) {
            ComplianceCheck c;
            c.topic = topic;
            c.check = "min";
            c.unit = "m/min";
            c.comparison = ">=";
            if (v) c.measured = *v;
            c.citation = ref;
            c.notes = "give coal_airway: Decreto 1886 de 2015, Art. 56 fixes a minimum for "
                      "each coal airway";
            out.push_back(c);
        } else if (const auto vmin = min_air_velocity_mpm(s, diesel, blasting_agents,
                                                          coal_airway)) {
            out.push_back(detail::check_min(topic, "min", v, *vmin, "m/min", ref));
        } else {
            out.push_back(detail::not_regulated(topic, "min", v, "m/min", ref,
                regulation_name(config) + " fixes no minimum velocity here"));
        }
        if (coal_airway && s != RegulatoryStandard::D1886_Colombia) {
            // solo el Decreto 1886, Art. 56 fija mínimos por vía de carbón
            detail::add_note(out.front(), "coal_airway applies only with colombia or "
                             "colombia-coal (Decreto 1886 de 2015, Art. 56)");
        }
        const bool coal_stope = config.coal() && zone == ZoneType::Stope;
        if (const auto vmax = max_air_velocity_mpm(s, coal_stope)) {
            out.push_back(detail::check_max(topic, "max", v, *vmax, "m/min", false, ref));
        } else {
            out.push_back(detail::not_regulated(topic, "max", v, "m/min", ref,
                regulation_name(config) + " fixes no maximum velocity"));
        }
        return out;
    }

    /// Carga térmica. Colombia: tiempo de permanencia por temperatura efectiva
    /// (Art. 218). Los demás: TGBH contra el límite de la carga y el régimen.
    [[nodiscard]] static std::vector<ComplianceCheck> heat(
        const HeatInput& in, const RegulatoryConfig& config) {
        const std::string topic = "heat";
        const auto s = config.standard();
        const bool co = s == RegulatoryStandard::D1886_Colombia;
        ComplianceCheck missing;
        missing.topic = topic;
        missing.check = co ? "exposure_time" : "wbgt";
        missing.unit = co ? "h" : "C";
        const auto given = [](const std::optional<double>& v) {
            return v && !std::isnan(*v);
        };
        const bool idx_ok = given(in.wet_bulb_c) &&
            (co ? (given(in.dry_bulb_c) && given(in.air_velocity_ms)) : given(in.globe_c));
        if (!idx_ok) {
            missing.notes = co ? "give wet_bulb_c, dry_bulb_c and air_velocity_ms"
                               : "give wet_bulb_c and globe_c";
            return {missing};
        }
        const auto idx = heat_index(s, *in.wet_bulb_c, in.globe_c, in.dry_bulb_c,
                                    in.air_velocity_ms, in.solar);
        if (co) {
            const auto lim = heat_limit(s, Workload::Light, 1.0, idx.index_c);
            std::string note = "effective temperature " +
                std::to_string(std::round(idx.index_c * 10.0) / 10.0).substr(0, 4) + " C";
            for (const auto& n : lim.notes) note += "; " + n;
            if (std::isinf(lim.max_hours)) {
                detail::require_non_negative(in.exposure_hours, "exposure_hours");
                ComplianceCheck c = detail::check_required(topic, "exposure_time", true,
                    lim.citation, note + "; 28 C or less: no stay limit (Art. 218)");
                c.measured = in.exposure_hours ? *in.exposure_hours
                                               : std::numeric_limits<double>::quiet_NaN();
                c.limit = std::numeric_limits<double>::quiet_NaN();
                c.unit = "h";
                c.comparison = "<=";
                return {c};
            }
            ComplianceCheck c = detail::check_max(topic, "exposure_time", in.exposure_hours,
                lim.max_hours, "h", false, lim.citation, note);
            if (!in.exposure_hours) c.notes = note + "; give exposure_hours";
            if (lim.max_hours == 0.0 && in.exposure_hours) {
                c.margin = *in.exposure_hours > 0.0 ? -1.0
                                                    : std::numeric_limits<double>::quiet_NaN();
                c.status = *in.exposure_hours > 0.0 ? ComplianceStatus::NonCompliant
                                                    : ComplianceStatus::Compliant;
            }
            return {c};
        }
        std::optional<Workload> wl = in.workload;
        if (!wl && in.metabolic_kcalh && s == RegulatoryStandard::DS132_Chile) {
            wl = workload_from_metabolic_chile(*in.metabolic_kcalh);
        }
        if (!wl) {
            missing.measured = idx.index_c;
            missing.notes = s == RegulatoryStandard::DS132_Chile
                ? "give workload or metabolic_kcalh" : "give workload";
            return {missing};
        }
        const auto lim = heat_limit(s, *wl, in.work_fraction);
        std::string note;
        for (const auto& n : lim.notes) note += (note.empty() ? "" : "; ") + n;
        if (!lim.allowed) {
            ComplianceCheck c = detail::not_regulated(topic, "wbgt", idx.index_c, "C",
                lim.citation, note);
            c.status = ComplianceStatus::NonCompliant;
            c.comparison = "<=";
            return {c};
        }
        if (!std::isnan(lim.action_level_c) && idx.index_c > lim.action_level_c &&
            idx.index_c <= lim.limit_c) {
            note += std::string(note.empty() ? "" : "; ") + "above the action level (" +
                    std::to_string(lim.action_level_c).substr(0, 4) + " C)";
        }
        return {detail::check_max(topic, "wbgt", idx.index_c, lim.limit_c, "C", false,
                                  lim.citation, note)};
    }

    /**
     * @brief Exposición a un gas contra la tabla de la norma (`gas_limits`).
     *
     * TWA: límite de la tabla x factor de jornada (`shift_factor`, nunca mayor
     * que 1). STEL y techo sin corregir (DS 594, Art. 64; NOM-010, 10.4.1). El
     * Fa del DS 594, Art. 63 rige solo en mg/m³ y fibras/cc: no toca los ppm.
     * Excesos (solo si se da peak, excursions_per_day o min_gap_min): Chile,
     * DS 594, Art. 60 (hasta 5 veces el LPP, o el LPT si lo hay; 4 por jornada;
     * una por hora); Perú, Colombia y México fijan 4 por jornada y 1 h entre
     * exposiciones solo para gases con STEL. O2: mínimo y máximo. CH4 en ppm
     * (Anexo 15, NOM-010) con norma general: como cualquier gas, con una nota
     * de la unidad; CH4 en % o con preajuste de carbón: el tema `methane`.
     */
    [[nodiscard]] static std::vector<ComplianceCheck> gas_exposure(
        const GasExposureMeasurement& in, const RegulatoryConfig& config) {
        auto out = gas_exposure_rows(in, config);
        const bool ch4_ppm = in.gas == GasType::CH4 && !config.coal()
            && lmp_for(config.standard(), GasType::CH4).unit == ConcentrationUnit::PPM;
        if (ch4_ppm) {
            // quien piensa en % (0,6) leería «cumple» contra 5000 ppm: la nota lo evita
            for (auto& c : out) {
                c.notes += (c.notes.empty() ? "" : "; ");
                c.notes += "CH4 in ppm here (1% = 10,000 ppm); explosive limits: use the "
                           "methane topic";
            }
        }
        return out;
    }

private:
    [[nodiscard]] static std::vector<ComplianceCheck> gas_exposure_rows(
        const GasExposureMeasurement& in, const RegulatoryConfig& config) {
        const std::string topic = "gas_exposure";
        detail::require_non_negative(in.twa, "gas_exposure twa");
        detail::require_non_negative(in.stel, "gas_exposure stel");
        detail::require_non_negative(in.peak, "gas_exposure peak");
        detail::require_non_negative(in.lowest, "gas_exposure lowest");
        detail::require_non_negative(in.min_gap_min, "gas_exposure min_gap_min");
        if (in.excursions_per_day && *in.excursions_per_day < 0) {
            throw std::invalid_argument(
                "Domain error [VentPy]: gas_exposure excursions_per_day must be >= 0.");
        }
        const auto s = config.standard();
        // CH4 en % es límite de explosividad (tema methane); en ppm (Anexo 15,
        // NOM-010) es un límite higiénico y se evalúa como cualquier gas.
        if (in.gas == GasType::CH4
            && (config.coal() || lmp_for(s, GasType::CH4).unit != ConcentrationUnit::PPM)) {
            return {detail::not_regulated(topic, "ch4", in.peak ? in.peak : in.twa, "%",
                regulation_name(config) + " methane limits are checked by site and blasting, "
                "not as an exposure",
                "use the methane topic")};
        }
        const GasLimit& g = lmp_for(s, in.gas);
        const std::string unit = g.unit == ConcentrationUnit::PPM ? "ppm" : "%";
        const std::string table = s == RegulatoryStandard::DS024_Peru ? "DS 024-2016-EM, Anexo 15"
            : s == RegulatoryStandard::DS132_Chile ? "DS 594, Arts. 61 and 66"
            : s == RegulatoryStandard::D1886_Colombia ? "Decreto 1886 de 2015, Arts. 38 and 39"
            : "NOM-010-STPS-2014, Tabla I.1";
        const auto none = [&](const char* check, std::optional<double> v, const char* what) {
            return detail::not_regulated(topic, check, v, unit,
                table + ": no " + what + " for this gas");
        };
        std::vector<ComplianceCheck> out;

        if (in.gas == GasType::O2) {
            if (s == RegulatoryStandard::NOM023_Mexico) {
                // NOM-023 no fija el mínimo; la NOM-010, Tabla I.1, nota (D), sí: 18 %.
                out.push_back(detail::check_min(topic, "min", in.lowest, 18.0, unit,
                    "NOM-010-STPS-2014, Tabla I.1, note (D) (minimum oxygen 18% by volume)",
                    "the 19.5% of gas_limits for NOM-023-STPS-2012 is an engineering criterion"));
            } else {
                out.push_back(detail::check_min(topic, "min", in.lowest, *g.floor_min, unit,
                                                g.regulation_ref));
            }
            if (!in.lowest) out.back().notes = "give lowest (the lowest oxygen reading)";
            out.push_back(g.ceiling
                ? detail::check_max(topic, "ceiling", in.peak, *g.ceiling, unit, false,
                                    g.regulation_ref)
                : detail::not_regulated(topic, "ceiling", in.peak, unit,
                      regulation_name(config) + " fixes no maximum oxygen"));
            return out;
        }

        double factor = 1.0;
        if (g.twa_8h) {
            const ShiftFactor sf = shift_factor(s, in.hours_day, in.hours_week);
            factor = sf.factor;
            std::string note;
            if (sf.factor != 1.0) {
                note = "limit x " + std::to_string(sf.factor).substr(0, 4) + " for the shift";
            }
            for (const auto& n : sf.notes) note += (note.empty() ? "" : "; ") + n;
            out.push_back(detail::check_max(topic, "twa", in.twa, *g.twa_8h * factor, unit,
                false, g.regulation_ref + "; " + sf.citation, note));
        } else {
            out.push_back(none("twa", in.twa, "8 h limit (TWA)"));
        }
        out.push_back(g.stel ? detail::check_max(topic, "stel", in.stel, *g.stel, unit, false,
                                                 g.regulation_ref)
                             : none("stel", in.stel, "short-term limit (STEL)"));
        out.push_back(g.ceiling ? detail::check_max(topic, "ceiling", in.peak, *g.ceiling, unit,
                                                    false, g.regulation_ref)
                                : none("ceiling", in.peak, "ceiling or absolute limit"));

        if (!in.peak && !in.excursions_per_day && !in.min_gap_min) return out;
        std::optional<double> times;
        if (in.excursions_per_day) times = static_cast<double>(*in.excursions_per_day);
        if (s == RegulatoryStandard::DS132_Chile) {
            const std::string ref = "DS 594, Art. 60";
            // Art. 60: «en ningún caso superar cinco veces su valor»; con LPT, el LPT.
            out.push_back(g.stel
                ? detail::check_max(topic, "excursion_peak", in.peak, *g.stel, unit, false,
                      ref + " (momentary excesses may not exceed the LPT of the substance)")
                : !g.twa_8h ? none("excursion_peak", in.peak, "LPP or LPT")
                : detail::check_max(topic, "excursion_peak", in.peak, 5.0 * *g.twa_8h * factor,
                      unit, false, ref + " (momentary excesses never above five times the LPP)",
                      factor != 1.0 ? "five times the LPP corrected for the shift (the "
                                      "stricter reading)" : ""));
            out.push_back(detail::check_max(topic, "excursions_per_day", times, 4.0, "per day",
                false, ref + " (excesses not repeated more than four times a day)"));
            out.push_back(detail::check_min(topic, "excursion_gap", in.min_gap_min, 60.0, "min",
                ref + " (excesses not more than once an hour)",
                "read as at least 60 min between excesses"));
            return out;
        }
        const std::string ref = s == RegulatoryStandard::DS024_Peru
            ? "DS 024-2016-EM, Anexo 15, limit types (STEL: up to 4 times per shift with at "
              "least 1 h between exposures)"
            : s == RegulatoryStandard::D1886_Colombia
            ? "Decreto 1886 de 2015, Art. 39 par. 3 (STEL: at least 60 min between successive "
              "exposures and no more than 4 per shift)"
            : "NOM-010-STPS-2014, numeral 4.40 (VLE-CT: at least one hour between exposures "
              "and at most four a day)";
        if (g.stel) {
            out.push_back(detail::not_regulated(topic, "excursion_peak", in.peak, unit,
                ref + "; no peak multiple: the stel check bounds the exposures"));
            out.push_back(detail::check_max(topic, "excursions_per_day", times, 4.0, "per day",
                                            false, ref));
            out.push_back(detail::check_min(topic, "excursion_gap", in.min_gap_min, 60.0, "min",
                                            ref));
        } else {
            const std::string why = s == RegulatoryStandard::D1886_Colombia
                ? "Decreto 1886 de 2015, Art. 39 par. 3 refers gases without STEL to the ACGIH "
                  "excursion limits and fixes no value"
                : table + " sets excursion rules only for gases with a short-term limit";
            out.push_back(detail::not_regulated(topic, "excursion_peak", in.peak, unit, why));
            out.push_back(detail::not_regulated(topic, "excursions_per_day", times, "per day",
                                                why));
            out.push_back(detail::not_regulated(topic, "excursion_gap", in.min_gap_min, "min",
                                                why));
        }
        return out;
    }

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
