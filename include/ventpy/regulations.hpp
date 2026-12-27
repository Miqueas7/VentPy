/**
 * @file regulations.hpp
 * @brief Parámetros normativos para ventilación de minas subterráneas.
 *
 * Encapsula los valores regulatorios del DS 024-2016-EM y DS 023-2017-EM.
 * Los parámetros son configurables (para estándares corporativos más
 * exigentes) pero inmutables durante el ciclo de cálculo.
 *
 * Diseño: Patrón "Configuration Object" — se construye, se valida,
 * y luego se pasa como const& a los calculadores.
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <algorithm>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>

#include "ventpy/types.hpp"
#include "ventpy/validation.hpp"

namespace ventpy {

/**
 * @brief Configuración normativa inmutable para un cálculo de ventilación.
 *
 * Una vez construida y validada, esta clase NO expone setters.
 * Para cambiar parámetros, se debe construir una nueva instancia.
 * Esto garantiza inmutabilidad durante el cálculo (safety-critical).
 */
class RegulatoryConfig {
public:
    /**
     * @brief Constructor con valores por defecto según DS 024-2016-EM.
     *
     * Los caudales por persona, el factor diésel y el factor de fugas son los
     * mínimos normativos peruanos. El tiempo de dilución (30 min) y el volumen
     * de gases por kg (0,04 m³/kg) no están en la norma: son criterio de
     * ingeniería (el reingreso tras la voladura lo rige el Art. 240). El
     * ingeniero puede sobreescribirlos con estándares corporativos más
     * exigentes al momento de la construcción.
     *
     * Escala de caudal por persona — DS 024-2016-EM, Art. 247 (texto original,
     * no modificado por el DS 023-2017-EM):
     * "hasta 1,500 msnm: 3 m³/min; de 1,500 a 3,000: 4 (+40%);
     *  de 3,000 a 4,000: 5 (+70%); sobre los 4,000: 6 (+100%)".
     * Semántica de borde: el texto pone 1,500 y 3,000 en dos bandas a la vez;
     * en el umbral exacto rige la banda ALTA (caudal mayor), que es la lectura
     * del lado seguro. Lo mismo vale para el escalón colombiano de 1.500 msnm.
     */
    /// Sin argumentos: el preset peruano.
    RegulatoryConfig() : RegulatoryConfig(RegulatoryStandard::DS024_Peru, 3.0) {}

    /// Solo la norma: su preset completo (no los valores peruanos con otra etiqueta).
    explicit RegulatoryConfig(RegulatoryStandard standard)
        : RegulatoryConfig(for_standard(standard)) {}

    RegulatoryConfig(
        RegulatoryStandard standard,
        double min_flow_per_person_m3min,                // Art. 247: hasta 1,500 msnm
        double altitude_threshold_1_masl      = 1500.0,
        double flow_per_person_above_t1       = 4.0,     // Art. 247: 1,500–3,000
        double altitude_threshold_2_masl      = 3000.0,
        double flow_per_person_above_t2       = 5.0,     // Art. 247: 3,000–4,000
        double altitude_threshold_3_masl      = 4000.0,
        double flow_per_person_above_t3       = 6.0,     // Art. 247: sobre 4,000
        double diesel_hp_factor_m3min         = 3.0,
        double max_dilution_time_min          = 30.0,
        double default_gas_volume_per_kg_m3   = 0.04,
        double default_leakage_factor         = 0.15
    )
        : standard_(standard)
        , min_flow_per_person_(min_flow_per_person_m3min)
        , altitude_threshold_1_(altitude_threshold_1_masl)
        , flow_above_t1_(flow_per_person_above_t1)
        , altitude_threshold_2_(altitude_threshold_2_masl)
        , flow_above_t2_(flow_per_person_above_t2)
        , altitude_threshold_3_(altitude_threshold_3_masl)
        , flow_above_t3_(flow_per_person_above_t3)
        , diesel_hp_factor_(diesel_hp_factor_m3min)
        , max_dilution_time_(max_dilution_time_min)
        , default_gas_volume_(default_gas_volume_per_kg_m3)
        , default_leakage_factor_(default_leakage_factor)
    {
        validate();
    }

    // ---- Presets normativos (factory) ----

    /// Preset oficial peruano — DS 024-2016-EM / DS 023-2017-EM.
    /// Equivale exactamente a los defaults del constructor.
    [[nodiscard]] static RegulatoryConfig peru() {
        return RegulatoryConfig{};
    }

    /**
     * @brief Preset oficial chileno — DS 132, Reglamento de Seguridad Minera.
     *
     * Valores validados contra el texto vigente (LeyChile idNorma=221064,
     * versión 09-abr-2024):
     * - 3,0 m³/min por persona: Art. 138. El DS 132 NO escala este caudal por
     *   altitud (a diferencia del DS 024 peruano), por lo que los escalones se
     *   neutralizan (mismo caudal en todos los tramos).
     * - 2,83 m³/min por HP efectivo al freno: Art. 132 (mínimo cuando el
     *   fabricante no especifica caudal; el caudal por personas siempre se suma).
     * - Tiempo de dilución 30 min: NO regulado por DS 132 (el reingreso
     *   post-tronadura lo gobiernan Arts. 156, 571 y 585) — default ingenieril.
     * - Volumen de gases 0,04 m³/kg: NO regulado por DS 132 — default ingenieril.
     * - Factor de fugas 0,15: NO regulado por DS 132 como factor de ducto (el
     *   15% del Art. 139 es tolerancia del balance general de mina) — default
     *   ingenieril, coincidente en número con dicha tolerancia.
     *
     * Umbrales operacionales diésel del Art. 135 (paralización de equipos):
     * CO 40 ppm, NOx 20 ppm, aldehído fórmico 1,6 ppm — ver limites_gases.hpp.
     */
    [[nodiscard]] static RegulatoryConfig chile() {
        return RegulatoryConfig{
            RegulatoryStandard::DS132_Chile,
            /* min_flow_per_person_m3min */    3.0,    // Art. 138
            /* altitude_threshold_1_masl */    1500.0, // sin efecto (ver Doxygen)
            /* flow_per_person_above_t1 */     3.0,    // Art. 138 (sin escalón)
            /* altitude_threshold_2_masl */    3000.0, // sin efecto
            /* flow_per_person_above_t2 */     3.0,    // Art. 138 (sin escalón)
            /* altitude_threshold_3_masl */    4000.0, // sin efecto
            /* flow_per_person_above_t3 */     3.0,    // Art. 138 (sin escalón)
            /* diesel_hp_factor_m3min */       2.83,   // Art. 132
            /* max_dilution_time_min */        30.0,   // no regulado por DS 132
            /* default_gas_volume_per_kg_m3 */ 0.04,   // no regulado por DS 132
            /* default_leakage_factor */       0.15    // no regulado por DS 132
        };
    }

    /**
     * @brief Preset oficial colombiano — Decreto 1886 de 2015, Reglamento de
     *        Seguridad en las Labores Mineras Subterráneas.
     *
     * Valores validados contra el texto consolidado con el Decreto 944 de
     * 2022, que no modificó los artículos con valores de ventilación:
     * - 3 m³/min por trabajador hasta 1.500 msnm y 6 m³/min de 1.500 msnm en
     *   adelante: Art. 54, nums. 1 y 2. La norma tiene un solo escalón, así
     *   que los tres tramos altos llevan el mismo caudal. Las dos bandas
     *   incluyen el 1.500 en su texto; aquí rige la semántica común de borde:
     *   a 1.500 msnm exactos aplica la banda alta (6 m³/min).
     * - 6 m³/min por HP: Art. 54, par. 2, num. 1 (CO en el exosto ≤ 0,12 %).
     *   El num. 2 admite 4 m³/min por HP si el CO en el exosto es ≤ 0,08 %;
     *   quien lo acredite construye su propia configuración con ese factor.
     *   Con CO > 0,12 % el decreto no da valor.
     * - Tiempo de dilución 30 min: NO regulado (el Art. 157 fija el reingreso,
     *   no antes de 15 min y con gases dentro de los VLP) — default ingenieril.
     * - Volumen de gases 0,04 m³/kg y factor de fugas 0,15: NO regulados —
     *   defaults ingenieriles.
     */
    [[nodiscard]] static RegulatoryConfig colombia() {
        return RegulatoryConfig{
            RegulatoryStandard::D1886_Colombia,
            /* min_flow_per_person_m3min */    3.0,    // Art. 54, num. 1
            /* altitude_threshold_1_masl */    1500.0, // Art. 54, num. 2
            /* flow_per_person_above_t1 */     6.0,    // Art. 54, num. 2
            /* altitude_threshold_2_masl */    3000.0, // sin efecto (un solo escalón)
            /* flow_per_person_above_t2 */     6.0,
            /* altitude_threshold_3_masl */    4000.0, // sin efecto
            /* flow_per_person_above_t3 */     6.0,
            /* diesel_hp_factor_m3min */       6.0,    // Art. 54, par. 2, num. 1
            /* max_dilution_time_min */        30.0,   // no regulado por el decreto
            /* default_gas_volume_per_kg_m3 */ 0.04,   // no regulado por el decreto
            /* default_leakage_factor */       0.15    // no regulado por el decreto
        };
    }

    /**
     * @brief Preset oficial mexicano — NOM-023-STPS-2012 (minas subterráneas
     *        que no son de carbón).
     *
     * Valores validados contra el texto del DOF (11-oct-2012), vigente sin
     * modificaciones:
     * - 1,50 m³/min por trabajador: numeral 8.4.4 a) 1). La norma NO escala
     *   por altitud, por lo que los escalones se neutralizan.
     * - 2,13 m³/min por caballo de fuerza diésel: numeral 8.4.4 a) 2). La
     *   norma no precisa si la potencia es nominal o al freno.
     * - Tiempo de dilución 30 min: NO regulado (el numeral 8.6.9 g) fija el
     *   reconocimiento del área después de 30 min y sin humo) — default
     *   ingenieril, coincidente en número con ese plazo.
     * - Volumen de gases 0,04 m³/kg y factor de fugas 0,15: NO regulados —
     *   defaults ingenieriles.
     *
     * La NOM-023 exceptúa las minas de carbón (numeral 2.2 b), que se rigen
     * por la NOM-032-STPS-2008: este preset no las cubre.
     */
    [[nodiscard]] static RegulatoryConfig mexico() {
        return RegulatoryConfig{
            RegulatoryStandard::NOM023_Mexico,
            /* min_flow_per_person_m3min */    1.5,    // 8.4.4 a) 1)
            /* altitude_threshold_1_masl */    1500.0, // sin efecto (ver Doxygen)
            /* flow_per_person_above_t1 */     1.5,
            /* altitude_threshold_2_masl */    3000.0, // sin efecto
            /* flow_per_person_above_t2 */     1.5,
            /* altitude_threshold_3_masl */    4000.0, // sin efecto
            /* flow_per_person_above_t3 */     1.5,
            /* diesel_hp_factor_m3min */       2.13,   // 8.4.4 a) 2)
            /* max_dilution_time_min */        30.0,   // no regulado por la norma
            /* default_gas_volume_per_kg_m3 */ 0.04,   // no regulado por la norma
            /* default_leakage_factor */       0.15    // no regulado por la norma
        };
    }

    /**
     * @brief Preset chileno para faenas de hasta 5.000 t/mes — DS 132,
     *        Título XV (ámbito del Art. 594).
     *
     * Igual al preset `chile()` salvo el caudal por HP: el Art. 627 exige
     * no menos de 3 m³/min por persona y por cada HP de equipo de combustión
     * interna. Las citas de caudal por persona y por HP nombran el Art. 627.
     */
    [[nodiscard]] static RegulatoryConfig chile_small_mining() {
        RegulatoryConfig c = chile();
        c.diesel_hp_factor_ = 3.0;   // Art. 627
        c.small_mining_ = true;
        return c;
    }

    /**
     * @brief Preset peruano para minas de carbón — DS 024-2016-EM, Art. 258.
     *
     * Art. 258 a): 4,5 m³/min por persona hasta 1.500 msnm, «aumentada de
     * acuerdo con la escala del Art. 247». La escala se aplica en porcentaje
     * (+40 %, +70 % y +100 %): 6,3 / 7,65 / 9,0 m³/min. Una zona con metano
     * sobre 0,5 % es gaseada y su caudal por persona se dobla (Art. 259 a);
     * ese doble lo aplica la demanda con `ch4_percent`.
     */
    [[nodiscard]] static RegulatoryConfig peru_coal() {
        RegulatoryConfig c = peru();
        c.min_flow_per_person_ = 4.5;   // Art. 258 a)
        c.flow_above_t1_ = 6.3;         // 4,5 × 1,40 (Art. 247, +40 %)
        c.flow_above_t2_ = 7.65;        // 4,5 × 1,70 (Art. 247, +70 %)
        c.flow_above_t3_ = 9.0;         // 4,5 × 2,00 (Art. 247, +100 %)
        c.coal_ = true;
        return c;
    }

    /**
     * @brief Preset colombiano para minas de carbón — Decreto 1886 de 2015.
     *
     * Los caudales por persona y por HP del Art. 54 rigen para todo mineral;
     * el carbón añade las velocidades del Art. 56, el metano del Art. 53 y el
     * factor diésel según el CO del exosto (Art. 54 par. 2), que aplica la
     * demanda.
     */
    [[nodiscard]] static RegulatoryConfig colombia_coal() {
        RegulatoryConfig c = colombia();
        c.coal_ = true;
        return c;
    }

    /**
     * @brief Preset chileno para minas de carbón — DS 132, Título V
     *        («Explotación minería del carbón», Arts. 266 a 311).
     *
     * El Título V no fija caudal por persona, caudal por HP ni velocidades
     * propios: el Art. 266 aplica a las minas de carbón el resto del
     * reglamento, así que los valores son los de `chile()` (Arts. 132 y 138).
     * Lo que agrega el carbón son el metano por sitio (Art. 274), su lectura
     * cada 30 min (Art. 279) y antes de tronar (Art. 285); el polvo de carbón
     * sale del DS 594, Art. 66.
     */
    [[nodiscard]] static RegulatoryConfig chile_coal() {
        RegulatoryConfig c = chile();
        c.coal_ = true;
        return c;
    }

    /**
     * @brief Preset mexicano para minas de carbón — NOM-032-STPS-2008.
     *
     * Numeral 8.1.10.1 a): 3 m³/min por trabajador del turno más numeroso y
     * 6 m³/min por HP al freno de equipo diésel; la norma no escala por
     * altitud. Dilución, volumen de gases y fugas: la norma no los fija
     * (criterio de ingeniería). Nunca hereda valores de la NOM-023, que
     * exceptúa las minas de carbón (numeral 2.2 b).
     */
    [[nodiscard]] static RegulatoryConfig mexico_coal() {
        RegulatoryConfig c{
            RegulatoryStandard::NOM032_Mexico,
            /* min_flow_per_person_m3min */    3.0,    // 8.1.10.1 a)
            /* altitude_threshold_1_masl */    1500.0, // sin efecto
            /* flow_per_person_above_t1 */     3.0,
            /* altitude_threshold_2_masl */    3000.0, // sin efecto
            /* flow_per_person_above_t2 */     3.0,
            /* altitude_threshold_3_masl */    4000.0, // sin efecto
            /* flow_per_person_above_t3 */     3.0,
            /* diesel_hp_factor_m3min */       6.0,    // 8.1.10.1 a), HP al freno
            /* max_dilution_time_min */        30.0,   // no regulado por la norma
            /* default_gas_volume_per_kg_m3 */ 0.04,   // no regulado por la norma
            /* default_leakage_factor */       0.15    // no regulado por la norma
        };
        c.coal_ = true;
        return c;
    }

    /// Construye el preset oficial de la norma indicada.
    /// @throws std::invalid_argument si la norma no tiene preset implementado.
    [[nodiscard]] static RegulatoryConfig for_standard(RegulatoryStandard standard) {
        switch (standard) {
            case RegulatoryStandard::DS024_Peru:     return peru();
            case RegulatoryStandard::DS132_Chile:    return chile();
            case RegulatoryStandard::D1886_Colombia: return colombia();
            case RegulatoryStandard::NOM023_Mexico:  return mexico();
            case RegulatoryStandard::NOM032_Mexico:  return mexico_coal();
        }
        throw std::invalid_argument(
            "[VentPy] for_standard: unsupported regulatory standard");
    }

    // ---- Getters (const, inmutables) ----

    [[nodiscard]] RegulatoryStandard standard() const noexcept { return standard_; }

    /// Caudal mínimo por persona en la banda baja [m³/min]
    /// (Perú: DS 024-2016-EM, Art. 247, 3 m³/min hasta 1,500 msnm).
    [[nodiscard]] double min_flow_per_person() const noexcept { return min_flow_per_person_; }

    /// Umbral altitud nivel 1 [msnm]
    [[nodiscard]] double altitude_threshold_1() const noexcept { return altitude_threshold_1_; }

    /// Caudal por persona cuando altitud ≥ umbral 1 [m³/min]
    [[nodiscard]] double flow_above_threshold_1() const noexcept { return flow_above_t1_; }

    /// Umbral altitud nivel 2 [msnm]
    [[nodiscard]] double altitude_threshold_2() const noexcept { return altitude_threshold_2_; }

    /// Caudal por persona cuando altitud ≥ umbral 2 [m³/min]
    [[nodiscard]] double flow_above_threshold_2() const noexcept { return flow_above_t2_; }

    /// Umbral altitud nivel 3 [msnm]
    [[nodiscard]] double altitude_threshold_3() const noexcept { return altitude_threshold_3_; }

    /// Caudal por persona cuando altitud ≥ umbral 3 [m³/min] (Art. 247: 6)
    [[nodiscard]] double flow_above_threshold_3() const noexcept { return flow_above_t3_; }

    /// Factor m³/min por HP para equipos diésel (Perú: DS 024-2016-EM,
    /// Art. 252 lit. e y Anexo 38 num. 1 lit. d: Q_Eq = 3 × HP × Dm × Fu).
    [[nodiscard]] double diesel_hp_factor() const noexcept { return diesel_hp_factor_; }

    /// Régimen chileno de pequeña minería (DS 132, Título XV); solo lo activa
    /// `chile_small_mining()`.
    [[nodiscard]] bool small_mining() const noexcept { return small_mining_; }

    /// Preset de mina de carbón (`peru_coal`, `chile_coal`, `colombia_coal`, `mexico_coal`).
    [[nodiscard]] bool coal() const noexcept { return coal_; }

    /// Copia con otro factor por HP (el Decreto 1886, Art. 54 par. 2, lo fija
    /// según el CO del escape).
    [[nodiscard]] RegulatoryConfig with_diesel_hp_factor(double factor) const {
        RegulatoryConfig c = *this;
        c.diesel_hp_factor_ = factor;
        c.validate();
        return c;
    }

    /// Tope configurado del tiempo de dilución tras la voladura [min]. Ninguna
    /// de las normas implementadas fija este tiempo: es criterio de ingeniería.
    [[nodiscard]] double max_dilution_time() const noexcept { return max_dilution_time_; }

    /// Volumen de gases por defecto por kg de explosivo [m³/kg] (criterio de
    /// ingeniería: ninguna norma implementada lo fija).
    [[nodiscard]] double default_gas_volume_per_kg() const noexcept { return default_gas_volume_; }

    /// Factor de fugas por defecto (fracción, ej. 0.15 = 15%). En Perú es el
    /// Q_Fu = 15 % de Q_T1 del Anexo 38 (total de mina); en ductos de frente
    /// y en las demás normas es criterio de ingeniería.
    [[nodiscard]] double default_leakage_factor() const noexcept { return default_leakage_factor_; }

    /// Retorna la referencia normativa como string legible.
    [[nodiscard]] std::string standard_name() const {
        switch (standard_) {
            case RegulatoryStandard::DS024_Peru:
                return "DS 024-2016-EM / DS 023-2017-EM (Peru)";
            case RegulatoryStandard::DS132_Chile:
                return "DS 132 Reglamento de Seguridad Minera (Chile)";
            case RegulatoryStandard::D1886_Colombia:
                return "Decreto 1886 de 2015 (Colombia)";
            case RegulatoryStandard::NOM023_Mexico:
                return "NOM-023-STPS-2012 (Mexico)";
            case RegulatoryStandard::NOM032_Mexico:
                return "NOM-032-STPS-2008 (Mexico, coal mines)";
            default:
                return "Unknown Standard";
        }
    }

private:
    RegulatoryStandard standard_;
    double min_flow_per_person_;
    double altitude_threshold_1_;
    double flow_above_t1_;
    double altitude_threshold_2_;
    double flow_above_t2_;
    double altitude_threshold_3_;
    double flow_above_t3_;
    double diesel_hp_factor_;
    double max_dilution_time_;
    double default_gas_volume_;
    double default_leakage_factor_;
    bool small_mining_ = false;
    bool coal_ = false;

    /**
     * @brief Validación de dominio en construcción.
     * @throws std::invalid_argument si algún parámetro es inválido
     */
    void validate() const {
        namespace v = ventpy::validation;
        v::require_positive(min_flow_per_person_,   "min_flow_per_person [m3/min]");
        v::require_non_negative(altitude_threshold_1_, "altitude_threshold_1 [m a.s.l.]");
        v::require_non_negative(altitude_threshold_2_, "altitude_threshold_2 [m a.s.l.]");
        v::require_non_negative(altitude_threshold_3_, "altitude_threshold_3 [m a.s.l.]");
        v::require_positive(flow_above_t1_,         "flow_above_threshold_1 [m3/min]");
        v::require_positive(flow_above_t2_,         "flow_above_threshold_2 [m3/min]");
        v::require_positive(flow_above_t3_,         "flow_above_threshold_3 [m3/min]");
        if (!(altitude_threshold_1_ < altitude_threshold_2_ &&
              altitude_threshold_2_ < altitude_threshold_3_)) {
            throw std::invalid_argument(
                "Domain error [VentPy]: altitude thresholds must be strictly "
                "increasing (altitude_threshold_1 < 2 < 3).");
        }
        v::require_positive(diesel_hp_factor_,      "diesel_hp_factor [m3/min/HP]");
        v::require_positive(max_dilution_time_,     "max_dilution_time [min]");
        v::require_positive(default_gas_volume_,    "default_gas_volume_per_kg [m3/kg]");
        v::require_in_range(default_leakage_factor_, 0.0, 1.0,
                            "default_leakage_factor");
    }
};

/**
 * @brief Concepto de ventilación cuyo respaldo legal depende de la norma activa.
 *
 * Cada calculador cita su fuente a través de `regulation_reference`, de modo que
 * la referencia sigue a `RegulatoryConfig::standard()` y no a un literal fijo.
 * Es el único lugar del núcleo donde vive el texto de una cita normativa.
 */
enum class RegulatoryTopic {
    PersonnelFlow,              ///< Caudal mínimo por persona
    PersonnelAltitudeScale,     ///< Escalón de caudal por altitud (vacío si la norma no escala)
    DieselHpFactor,             ///< Caudal por HP de equipo diésel
    BlastingDilution,           ///< Dilución de gases de voladura
    BlastingDilutionTimeLimit,  ///< Etiqueta del tope de tiempo de dilución
    DustRespirableLimit,        ///< Límite de polvo respirable
    DustLimitBasis,             ///< Base del umbral de 3 mg/m³ en advertencias
    DustSilicaReferral,         ///< Remisión del límite específico de sílice
    ThermalBalance,             ///< Balance térmico sensible, sin piso de velocidad
    ThermalWithVelocityFloor,   ///< Balance combinado con el piso de velocidad térmico
    ThermalInfeasibleWithFloor, ///< Balance infactible, con piso de velocidad exigible
    ThermalInfeasibleNoFloor,   ///< Balance infactible, sin piso de velocidad aplicable
    ThermalStressReferral,      ///< Remisión a evaluación de estrés térmico (WBGT)
    AirVelocityLimits,          ///< Límites de velocidad del aire en labores
    CoverageZone,               ///< Cobertura de la demanda de aire por labor
    CoverageMine                ///< Balance de cobertura de la mina completa
};

/**
 * @brief Citas de la NOM-032-STPS-2008 (minas subterráneas de carbón, México).
 *
 * Texto del DOF del 23-dic-2008, vigente. Donde la norma calla, la cita lo
 * declara; nunca remite a la NOM-023-STPS-2012, que exceptúa el carbón. La
 * NOM-010 y la NOM-015 rigen por las referencias de la NOM-032 (numeral 3 y
 * numeral 5.32).
 */
[[nodiscard]] inline std::string nom032_reference(RegulatoryTopic topic) {
    switch (topic) {
        case RegulatoryTopic::PersonnelFlow:
            return "NOM-032-STPS-2008, numeral 8.1.10.1 a) (3 m3/min per worker "
                   "of the most numerous shift)";
        case RegulatoryTopic::PersonnelAltitudeScale:
            return "";
        case RegulatoryTopic::DieselHpFactor:
            return "NOM-032-STPS-2008, numeral 8.1.10.1 a) (6 m3/min per brake HP "
                   "of diesel equipment)";
        case RegulatoryTopic::BlastingDilution:
            return "NOM-032-STPS-2008, numeral 7.10 s) (inspection after 30 min "
                   "from the blast); the standard sets neither a dilution time nor "
                   "a gas volume per kg of explosive - engineering criterion";
        case RegulatoryTopic::BlastingDilutionTimeLimit:
            return "configured maximum, engineering criterion: NOM-032-STPS-2008 "
                   "sets no dilution time";
        case RegulatoryTopic::DustRespirableLimit:
            return "NOM-032-STPS-2008 sets no dust limit of its own; "
                   "NOM-010-STPS-2014 (referenced in its numeral 3), Tabla I.1, "
                   "row 609: unspecified particles, 3 mg/m3 respirable fraction; "
                   "for coal dust rows 143 and 144 give 0.4 (anthracite) and 0.9 "
                   "(bituminous or lignite) mg/m3 respirable - the target "
                   "concentration is the user's engineering criterion";
        case RegulatoryTopic::DustLimitBasis:
            return "VLE-PPT for unspecified particles, respirable fraction "
                   "(NOM-010-STPS-2014, Tabla I.1, row 609; NOM-032-STPS-2008 sets "
                   "no dust limit of its own)";
        case RegulatoryTopic::DustSilicaReferral:
            return "NOM-010-STPS-2014, Tabla I.1, row 668 (respirable crystalline "
                   "silica: 0.025 mg/m3; NOM-032-STPS-2008 sets no limit of its own)";
        case RegulatoryTopic::ThermalBalance:
            return "NOM-032-STPS-2008: sensible heat balance (engineering "
                   "criterion; load = equipment + oxidation, autocompression "
                   "reduces the available DT); numeral 8.1.10.6 keeps the mine "
                   "between 10 and 37 C and numeral 5.32 refers to "
                   "NOM-015-STPS-2001 (WBGT index)";
        case RegulatoryTopic::ThermalWithVelocityFloor:
            return "NOM-032-STPS-2008: velocity floor of 30 m/min with dry-bulb "
                   "temperature 24-29 C applied as an engineering criterion "
                   "(numeral 8.1.10.6 keeps the mine between 10 and 37 C and sets "
                   "no thermal velocity floor), combined with a sensible heat "
                   "balance";
        case RegulatoryTopic::ThermalInfeasibleWithFloor:
            return "NOM-032-STPS-2008: velocity floor of 30 m/min with dry-bulb "
                   "temperature 24-29 C applied as an engineering criterion "
                   "(numeral 8.1.10.6 sets no thermal velocity floor) - sensible "
                   "heat balance INFEASIBLE due to autocompression; additional "
                   "mechanical refrigeration is required to reach the thermal "
                   "target";
        case RegulatoryTopic::ThermalInfeasibleNoFloor:
            return "NOM-032-STPS-2008: engineering criterion - design target not "
                   "reachable by ventilation (autocompression uses up the "
                   "available DT)";
        case RegulatoryTopic::ThermalStressReferral:
            return "NOM-032-STPS-2008, numeral 5.32 -> NOM-015-STPS-2001, "
                   "wet-bulb globe temperature (WBGT) index (evaluate with "
                   "heat_index and heat_limit)";
        case RegulatoryTopic::AirVelocityLimits:
            return "NOM-032-STPS-2008, numeral 8.1.10.2 (minimum 0.5 m/s = 30 "
                   "m/min and maximum 8.0 m/s = 480 m/min, except in vertical "
                   "shafts and places without personnel traffic)";
        case RegulatoryTopic::CoverageZone:
            return "NOM-032-STPS-2008: coverage of the airflow demand per working "
                   "- engineering criterion; the standard sets the minimum airflow"
                   " (numeral 8.1.10.1) and the measurements on the ventilation "
                   "plan (numeral 8.1.11.8), and no coverage evaluation regime";
        case RegulatoryTopic::CoverageMine:
            return "NOM-032-STPS-2008: mine coverage balance - engineering "
                   "criterion; the standard sets the minimum airflow (numeral "
                   "8.1.10.1) and the measurements on the ventilation plan "
                   "(numeral 8.1.11.8), and no comprehensive coverage evaluation";
    }
    throw std::invalid_argument(
        "[VentPy] nom032_reference: unsupported topic");
}

/**
 * @brief Referencia normativa de un concepto bajo la norma indicada.
 *
 * Perú (DS 024-2016-EM / DS 023-2017-EM) y Chile (DS 132, Reglamento de
 * Seguridad Minera, texto vigente LeyChile idNorma=221064, versión
 * 09-abr-2024; gases, polvo y calor por remisión al DS 594) regulan conjuntos
 * distintos de conceptos. Donde la norma NO fija un valor —tiempo de dilución
 * tras la voladura, volumen de gases por kg de explosivo, factor de fugas de
 * ducto, piso térmico de velocidad— la cita declara ese vacío y atribuye el
 * valor a criterio de ingeniería. Nunca se traslada el artículo de una norma
 * a un cálculo de otra ni se cita un artículo sin verificar.
 *
 * La misma regla rige para Colombia (Decreto 1886 de 2015, consolidado con el
 * Decreto 944 de 2022) y México (NOM-023-STPS-2012, que remite a la
 * NOM-010-STPS-2014 y a la NOM-015-STPS-2001): cada cita nombra el artículo o
 * numeral leído en el texto vigente, o declara que la norma no fija el valor.
 *
 * @throws std::invalid_argument si la norma o el concepto no están soportados.
 */
[[nodiscard]] inline std::string regulation_reference(
    RegulatoryTopic topic,
    RegulatoryStandard standard
) {
    // Una cita por norma, siempre en este orden: Perú, Chile, Colombia, México.
    const auto cita = [standard](const char* peru, const char* chile,
                                 const char* colombia,
                                 const char* mexico) -> std::string {
        switch (standard) {
            case RegulatoryStandard::DS024_Peru:     return peru;
            case RegulatoryStandard::DS132_Chile:    return chile;
            case RegulatoryStandard::D1886_Colombia: return colombia;
            case RegulatoryStandard::NOM023_Mexico:  return mexico;
            case RegulatoryStandard::NOM032_Mexico:  break;   // nom032_reference
        }
        throw std::invalid_argument(
            "[VentPy] regulation_reference: standard with no references defined");
    };
    if (standard == RegulatoryStandard::NOM032_Mexico) return nom032_reference(topic);

    switch (topic) {
        case RegulatoryTopic::PersonnelFlow:
            return cita(
                "DS 024-2016-EM, Art. 247 (3 m3/min per person up to 1500 m "
                  "a.s.l.; for the mine total, Anexo 38 lit. a: Q_Tr = F x N)",
                "DS 132, Art. 138",
                "Decreto 1886 de 2015, Art. 54 nums. 1 and 2 (3 m3/min per "
                  "worker up to 1500 m a.s.l.; 6 m3/min from 1500 m a.s.l. "
                  "upward)",
                "NOM-023-STPS-2012, numeral 8.4.4 a) 1)");

        // Solo Peru tiene una clausula de escala aparte (Art. 247). Chile y
        // Mexico no escalan por altitud; el unico escalon colombiano ya va
        // en la cita del caudal por persona (Art. 54 nums. 1 y 2).
        case RegulatoryTopic::PersonnelAltitudeScale:
            return cita("DS 024-2016-EM, Art. 247 altitude scale", "", "", "");

        case RegulatoryTopic::DieselHpFactor:
            return cita(
                "DS 024-2016-EM, Art. 252 lit. e; Anexo 38 num. 1 lit. d (Q_Eq "
                  "= 3 x HP x Dm x Fu)",
                "DS 132, Art. 132 (general regime; for operations of up to 5000"
                  " t/month, Título XV, Art. 627 requires 3 m3/min per HP: use "
                  "chile_small_mining())",
                "Decreto 1886 de 2015, Art. 54 par. 2 num. 1 (CO in the exhaust"
                  " <= 0.12%; num. 2 allows 4 m3/min per HP if CO <= 0.08%)",
                "NOM-023-STPS-2012, numeral 8.4.4 a) 2)");

        case RegulatoryTopic::BlastingDilution:
            return cita(
                "DS 024-2016-EM, Art. 240 (re-entry only with gases and dust "
                  "below the limits of Art. 110 / Anexo 15); DS 024 sets the "
                  "blasting airflow only for the mine total (Anexo 38) - "
                  "per-contaminant dilution at the face is an engineering "
                  "criterion",
                "DS 132, Arts. 156, 571 and 585 (re-entry after blasting; the "
                  "30 min of Art. 585 apply only with safety fuse); DS 132 sets "
                  "neither a dilution time nor a gas volume per kg of explosive -"
                  " engineering criterion",
                "Decreto 1886 de 2015, Art. 157 (re-entry no earlier than 15 "
                  "min and with gases within the VLP); the decree sets neither a "
                  "dilution time nor a gas volume per kg of explosive - "
                  "engineering criterion",
                "NOM-023-STPS-2012, numeral 8.6.9 g) (inspection no earlier "
                  "than 30 min after the blast and with no smoke); the standard "
                  "sets neither a dilution time nor a gas volume per kg of "
                  "explosive - engineering criterion");

        case RegulatoryTopic::BlastingDilutionTimeLimit:
            return cita(
                "configured maximum, engineering criterion: DS 024-2016-EM sets"
                  " no dilution time (re-entry is governed by Art. 240)",
                "configured maximum, engineering criterion: DS 132 sets no "
                  "dilution time",
                "configured maximum, engineering criterion: Decreto 1886 de "
                  "2015 sets no dilution time",
                "configured maximum, engineering criterion: NOM-023-STPS-2012 "
                  "sets no dilution time");

        case RegulatoryTopic::DustRespirableLimit:
            return cita(
                "DS 024-2016-EM, Art. 111 (respirable dust LEO 3 mg/m3, 8 h "
                  "shift; work stops if exceeded)",
                "DS 594, Art. 66 (via DS 132, Arts. 135 and 144): unspecified "
                  "dusts, respirable fraction, LPP 2.4 mg/m3; above 1000 m a.s.l."
                  " it is multiplied by Fa = P/760 (DS 594, Art. 63)",
                "Decreto 1886 de 2015, Art. 74: refers to the ACGIH VLP and "
                  "sets no respirable dust limit of its own; the target "
                  "concentration is the user's engineering criterion",
                "NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f): refers to "
                  "NOM-010-STPS-2014 (Tabla I.1, row 609: unspecified particles, "
                  "3 mg/m3 respirable fraction); the target concentration is the "
                  "user's engineering criterion");

        case RegulatoryTopic::DustLimitBasis:
            return cita(
                "LEO of Art. 111 (DS 024-2016-EM)",
                "LPP for unspecified dusts, respirable fraction (DS 594, Art. "
                  "66: 2.4 mg/m3), corrected by Fa = P/760 above 1000 m a.s.l. "
                  "(DS 594, Art. 63)",
                "engineering reference (Decreto 1886 de 2015, Art. 74, refers "
                  "to the ACGIH VLP and sets no limit of its own)",
                "VLE-PPT for unspecified particles, respirable fraction "
                  "(NOM-010-STPS-2014, Tabla I.1, row 609)");

        case RegulatoryTopic::DustSilicaReferral:
            return cita(
                "DS 024-2016-EM, Anexo 15 (respirable crystalline silica: "
                  "quartz, cristobalite and tridymite 0.05 mg/m3)",
                "DS 594, Art. 66 (crystalline silica, respirable fraction: "
                  "quartz 0.08 mg/m3; cristobalite and tridymite 0.04 mg/m3; Fa "
                  "correction of Art. 63)",
                "the ACGIH VLP (Decreto 1886 de 2015, Art. 74)",
                "NOM-010-STPS-2014, Tabla I.1, row 668 (respirable crystalline "
                  "silica: 0.025 mg/m3)");

        case RegulatoryTopic::ThermalBalance:
            return cita(
                "DS 024-2016-EM: sensible heat balance (engineering criterion; "
                  "load = equipment + oxidation, autocompression reduces the "
                  "available DT)",
                "DS 132: sensible heat balance (engineering criterion; load = "
                  "equipment + oxidation, autocompression reduces the available "
                  "DT); Art. 143 refers temperatures to DS 594 (Arts. 96 to 98, "
                  "WBGT index), which sets no thermal ventilation criterion",
                "Decreto 1886 de 2015: sensible heat balance (engineering "
                  "criterion; load = equipment + oxidation, autocompression "
                  "reduces the available DT); the decree regulates heat through "
                  "effective temperature and permitted exposure times (Arts. 217 "
                  "and 218), not through airflow",
                "NOM-023-STPS-2012: sensible heat balance (engineering "
                  "criterion; load = equipment + oxidation, autocompression "
                  "reduces the available DT); the standard refers to "
                  "NOM-015-STPS-2001 (WBGT index) and sets no thermal ventilation"
                  " criterion");

        case RegulatoryTopic::ThermalWithVelocityFloor:
            return cita(
                "DS 024-2016-EM, Art. 252.d (minimum velocity 30 m/min with "
                  "dry-bulb temperature 24-29 C) combined with a sensible heat "
                  "balance (engineering criterion)",
                "DS 132: velocity floor of 30 m/min with dry-bulb temperature "
                  "24-29 C applied as an engineering criterion (Art. 143 refers "
                  "to DS 594, Arts. 96 to 98, WBGT index, with no velocity "
                  "floor), combined with a sensible heat balance",
                "Decreto 1886 de 2015: velocity floor of 30 m/min with dry-bulb"
                  " temperature 24-29 C applied as an engineering criterion (the "
                  "decree regulates heat through effective temperature, Arts. 217"
                  " and 218, and sets no thermal velocity floor), combined with a"
                  " sensible heat balance",
                "NOM-023-STPS-2012: velocity floor of 30 m/min with dry-bulb "
                  "temperature 24-29 C applied as an engineering criterion (the "
                  "standard refers to NOM-015-STPS-2001, WBGT index, and sets no "
                  "thermal velocity floor), combined with a sensible heat balance");

        case RegulatoryTopic::ThermalInfeasibleWithFloor:
            return cita(
                "DS 024-2016-EM, Art. 252.d (minimum velocity 30 m/min with "
                  "dry-bulb temperature 24-29 C) - sensible heat balance "
                  "INFEASIBLE due to autocompression; additional mechanical "
                  "refrigeration is required to reach the thermal target",
                "DS 132: velocity floor of 30 m/min with dry-bulb temperature "
                  "24-29 C applied as an engineering criterion (Art. 143 refers "
                  "to DS 594, Arts. 96 to 98, WBGT index, with no velocity floor)"
                  " - sensible heat balance INFEASIBLE due to autocompression; "
                  "additional mechanical refrigeration is required to reach the "
                  "thermal target",
                "Decreto 1886 de 2015: velocity floor of 30 m/min with dry-bulb"
                  " temperature 24-29 C applied as an engineering criterion (the "
                  "decree regulates heat through effective temperature, Arts. 217"
                  " and 218, and sets no thermal velocity floor) - sensible heat "
                  "balance INFEASIBLE due to autocompression; additional "
                  "mechanical refrigeration is required to reach the thermal "
                  "target",
                "NOM-023-STPS-2012: velocity floor of 30 m/min with dry-bulb "
                  "temperature 24-29 C applied as an engineering criterion (the "
                  "standard refers to NOM-015-STPS-2001, WBGT index, and sets no "
                  "thermal velocity floor) - sensible heat balance INFEASIBLE due"
                  " to autocompression; additional mechanical refrigeration is "
                  "required to reach the thermal target");

        case RegulatoryTopic::ThermalInfeasibleNoFloor:
            return cita(
                "DS 024-2016-EM: engineering criterion - design target not "
                  "reachable by ventilation (autocompression uses up the "
                  "available DT)",
                "DS 132: engineering criterion - design target not reachable by"
                  " ventilation (autocompression uses up the available DT)",
                "Decreto 1886 de 2015: engineering criterion - design target "
                  "not reachable by ventilation (autocompression uses up the "
                  "available DT)",
                "NOM-023-STPS-2012: engineering criterion - design target not "
                  "reachable by ventilation (autocompression uses up the "
                  "available DT)");

        case RegulatoryTopic::ThermalStressReferral:
            return cita(
                "DS 024-2016-EM, Art. 104 + Anexo 13 and Guía N.º 2 (WBGT limit "
                  "value and action level; evaluate with heat_index and "
                  "heat_limit)",
                "DS 132, Art. 143 -> DS 594, Arts. 96 to 98 (WBGT index; evaluate "
                  "with heat_index and heat_limit)",
                "Decreto 1886 de 2015, Arts. 217 and 218: effective temperature"
                  " and permitted exposure times (evaluate with heat_index and "
                  "heat_limit)",
                "NOM-015-STPS-2001, wet-bulb globe temperature (WBGT) index "
                  "(evaluate with heat_index and heat_limit)");

        case RegulatoryTopic::AirVelocityLimits:
            return cita(
                "DS 024-2016-EM, Art. 248",
                "DS 132, Art. 138 inc. 3 (average velocity between 15 and 150 "
                  "m/min)",
                "Decreto 1886 de 2015, Art. 56 par. 1 (maximum 6 m/s = 360 "
                  "m/min in airways with personnel traffic; par. 2: 4.5 m/s = 270"
                  " m/min in coal stopes); the decree sets minimums only for coal"
                  " mines",
                "NOM-023-STPS-2012, numeral 8.4.4 b) (minimum 15.24 m/min where"
                  " diesel machinery operates); the standard sets no maximum");

        case RegulatoryTopic::CoverageZone:
            return cita(
                "DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252 lit. g"
                  " - coverage of the airflow demand per working",
                "DS 132: coverage of the airflow demand per working - "
                  "engineering criterion; DS 132 sets no coverage evaluation "
                  "regime identified in this library",
                "Decreto 1886 de 2015: coverage of the airflow demand per "
                  "working - engineering criterion; the decree requires weekly "
                  "airflow measurement (Art. 57) and sets no coverage evaluation "
                  "regime",
                "NOM-023-STPS-2012: coverage of the airflow demand per working "
                  "- engineering criterion; the standard requires a ventilation "
                  "plan with the required air volumes (numerales 8.4.1 and 8.4.2) "
                  "and sets no coverage evaluation regime");

        case RegulatoryTopic::CoverageMine:
            return cita(
                "DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252: "
                  "comprehensive half-yearly evaluation; lit. f (mine coverage) "
                  "and lit. g (coverage per working)",
                "DS 132, Art. 139 (quarterly airflow measurement of main "
                  "intakes and returns and half-yearly general survey of the "
                  "mine, with losses not above 15%)",
                "Decreto 1886 de 2015: mine coverage balance - engineering "
                  "criterion; the decree requires weekly airflow measurement "
                  "(Art. 57) and sets no comprehensive coverage evaluation",
                "NOM-023-STPS-2012: mine coverage balance - engineering "
                  "criterion; the standard requires a ventilation plan with the "
                  "required air volumes (numerales 8.4.1 and 8.4.2) and sets no "
                  "comprehensive coverage evaluation");
    }

    throw std::invalid_argument(
        "[VentPy] regulation_reference: unsupported topic");
}

/// Sobrecarga por configuración: la cita sigue a `config.standard()`.
[[nodiscard]] inline std::string regulation_reference(
    RegulatoryTopic topic,
    const RegulatoryConfig& config
) {
    if (config.small_mining() &&
        (topic == RegulatoryTopic::PersonnelFlow ||
         topic == RegulatoryTopic::DieselHpFactor)) {
        return "DS 132, Art. 627 (Título XV, operations of up to 5000 t/month: "
               "3 m3/min per person and per HP)";
    }
    // Pequeña minería: el Título XV fija la velocidad en el mismo Art. 627
    // (los valores son los del Art. 138 inc. 3).
    if (config.small_mining() && topic == RegulatoryTopic::AirVelocityLimits) {
        return "DS 132, Art. 627 (Título XV, operations of up to 5000 t/month: "
               "average velocity between 15 and 150 m/min)";
    }
    if (config.coal() && config.standard() == RegulatoryStandard::DS024_Peru) {
        if (topic == RegulatoryTopic::PersonnelFlow)
            return "DS 024-2016-EM, Art. 258 a) (coal mines: 4.5 m3/min per "
                   "person up to 1500 m a.s.l.; doubled in gassy zones, Art. 259 a)";
        if (topic == RegulatoryTopic::PersonnelAltitudeScale)
            return "DS 024-2016-EM, Art. 258 a) with the Art. 247 scale applied "
                   "as percentages (+40%, +70%, +100%)";
    }
    // DS 132, Título V: sin valores propios; el Art. 266 remite al resto del reglamento.
    if (config.coal() && config.standard() == RegulatoryStandard::DS132_Chile) {
        const char* coal = "; applies to coal mines through Art. 266: Título V sets no "
                           "value of its own";
        if (topic == RegulatoryTopic::PersonnelFlow ||
            topic == RegulatoryTopic::DieselHpFactor ||
            topic == RegulatoryTopic::AirVelocityLimits)
            return regulation_reference(topic, config.standard()) + coal;
    }
    return regulation_reference(topic, config.standard());
}

/**
 * @brief Límite de sílice cristalina respirable [mg/m³], o vacío si la norma
 *        no fija un número propio.
 *
 * Perú: 0,05 mg/m³ para cuarzo, cristobalita y tridimita (DS 024-2016-EM,
 * Anexo 15). Chile: cuarzo 0,08 y cristobalita o tridimita 0,04 mg/m³
 * (DS 594, Art. 66), que el llamador corrige por Fa. México: 0,025 mg/m³
 * (NOM-010-STPS-2014, Tabla I.1, fila 668). Colombia: el Decreto 1886 de 2015
 * (Art. 74) remite a la ACGIH sin fijar el valor.
 */
[[nodiscard]] inline std::optional<double> silica_limit_mg_m3(
    RegulatoryStandard standard,
    bool cristobalite_or_tridymite = false
) noexcept {
    switch (standard) {
        case RegulatoryStandard::DS024_Peru:     return 0.05;
        // DS 594 Art. 66: cristobalita y tridimita 0,04, la mitad que el cuarzo.
        case RegulatoryStandard::DS132_Chile:
            return cristobalite_or_tridymite ? 0.04 : 0.08;
        case RegulatoryStandard::D1886_Colombia: return std::nullopt;
        case RegulatoryStandard::NOM023_Mexico:  return 0.025;
        case RegulatoryStandard::NOM032_Mexico:  return 0.025;   // NOM-010, fila 668
    }
    return std::nullopt;
}

/**
 * @brief Velocidad máxima del aire en labores con personal [m/min], o vacío
 *        si la norma no la fija (la cita está en `AirVelocityLimits`).
 *
 * Perú: 250 m/min (DS 024-2016-EM, Art. 248). Chile: 150 m/min como promedio
 * (DS 132, Art. 138 inc. 3). Colombia: 6 m/s = 360 m/min en vías con tránsito
 * de personal (Decreto 1886 de 2015, Art. 56 par. 1) y 4,5 m/s = 270 m/min en
 * tajos de explotación de carbón (par. 2, con `coal_stope`). México: la
 * NOM-023-STPS-2012 no fija máxima.
 */
[[nodiscard]] inline std::optional<double> max_air_velocity_mpm(
    RegulatoryStandard standard,
    bool coal_stope = false
) noexcept {
    switch (standard) {
        case RegulatoryStandard::DS024_Peru:     return 250.0;
        case RegulatoryStandard::DS132_Chile:    return 150.0;
        case RegulatoryStandard::D1886_Colombia: return coal_stope ? 270.0 : 360.0;
        case RegulatoryStandard::NOM023_Mexico:  return std::nullopt;
        case RegulatoryStandard::NOM032_Mexico:  return 480.0;   // 8.1.10.2: 8,0 m/s
    }
    return std::nullopt;
}

/**
 * @brief Velocidad mínima del aire que fija la norma [m/min], o vacío si la
 *        norma no la fija en esas condiciones (la cita está en
 *        `AirVelocityLimits`).
 *
 * - Perú: 20 m/min en las labores de explotación, desarrollo y preparación;
 *   25 m/min cuando se emplea ANFO u otros agentes de voladura
 *   (DS 024-2016-EM, Art. 248).
 * - Chile: 15 m/min como promedio (DS 132, Art. 138 inc. 3).
 * - Colombia: vacío. El Decreto 1886 de 2015 (Art. 56) fija mínimas solo para
 *   minas de carbón.
 * - México: 15,24 m/min donde opere maquinaria diésel (NOM-023-STPS-2012,
 *   numeral 8.4.4 b); vacío sin diésel.
 *
 * - Colombia con `coal_airway`: la del Art. 56 para esa vía (1,0; 0,5; 0,3;
 *   0,5; 0,2 y 0,2 m/s).
 * - México carbón: 30 m/min (NOM-032-STPS-2008, numeral 8.1.10.2).
 *
 * @param diesel           Opera maquinaria diésel en la labor.
 * @param blasting_agents  Se emplea ANFO u otros agentes de voladura.
 * @param coal_airway      Vía de carbón (solo la usa el Decreto 1886).
 */
[[nodiscard]] inline std::optional<double> min_air_velocity_mpm(
    RegulatoryStandard standard,
    bool diesel = false,
    bool blasting_agents = false,
    std::optional<CoalAirway> coal_airway = std::nullopt
) noexcept {
    if (standard == RegulatoryStandard::D1886_Colombia && coal_airway) {
        switch (*coal_airway) {   // Art. 56, m/s × 60
            case CoalAirway::Trolley:    return 60.0;
            case CoalAirway::Production: return 30.0;
            case CoalAirway::AuxCoal:    return 18.0;
            case CoalAirway::AuxUp:      return 30.0;
            case CoalAirway::AuxDown:    return 12.0;
            case CoalAirway::AuxRock:    return 12.0;
        }
    }
    switch (standard) {
        case RegulatoryStandard::DS024_Peru:
            return blasting_agents ? 25.0 : 20.0;
        case RegulatoryStandard::DS132_Chile:    return 15.0;
        case RegulatoryStandard::D1886_Colombia: return std::nullopt;
        case RegulatoryStandard::NOM023_Mexico:
            return diesel ? std::optional<double>{15.24} : std::nullopt;
        case RegulatoryStandard::NOM032_Mexico:  return 30.0;    // 8.1.10.2: 0,5 m/s
    }
    return std::nullopt;
}

/**
 * @brief Aviso de velocidad de un ramal frente a la norma de `config`, o
 *        vacío si la velocidad está dentro del rango.
 *
 * Un ramal no declara qué se hace en la labor: se cuenta con que puede operar
 * maquinaria diésel y sin agentes de voladura, igual que la cobertura. Donde
 * la norma no fija mínima rige 15 m/min (criterio de ingeniería,
 * `constants::MIN_VELOCITY_DEVELOPMENT_MPS`); donde no fija máxima no hay
 * tope.
 *
 * @return Texto «fuera del rango [mín, máx] (cita)», para anteponerle el
 *         ramal y la velocidad.
 */
[[nodiscard]] inline std::optional<std::string> airway_velocity_out_of_range(
    double v_mpm,
    const RegulatoryConfig& config
) {
    const double v_min = min_air_velocity_mpm(config.standard(), true)
        .value_or(constants::MIN_VELOCITY_DEVELOPMENT_MPS * 60.0);
    const auto v_max = max_air_velocity_mpm(config.standard());
    // caudal / área puede caer unos ulps fuera del límite exacto
    if (v_mpm >= v_min - 1e-9 && (!v_max || v_mpm <= *v_max + 1e-9)) return std::nullopt;

    std::ostringstream oss;
    oss << "outside the range [" << v_min << ", ";
    if (v_max) {
        oss << *v_max;
    } else {
        oss << "no maximum";
    }
    oss << "] (" << regulation_reference(RegulatoryTopic::AirVelocityLimits, config);
    if (!min_air_velocity_mpm(config.standard(), true) && v_mpm < v_min) {
        oss << "; minimum of 15 m/min as an engineering criterion";
    }
    oss << ")";
    return oss.str();
}

/**
 * @brief Indica si el explosivo cuenta como «ANFO u otros agentes de
 *        voladura» del DS 024-2016-EM, Art. 248.
 *
 * La dinamita es explosivo y no agente de voladura. Los tipos sin clasificar
 * (`Custom`, `ElectronicDet`) se tratan como agentes, la lectura más exigente.
 */
[[nodiscard]] inline bool is_blasting_agent(ExplosiveType type) noexcept {
    return type != ExplosiveType::Dynamite;
}

/**
 * @brief Velocidad mínima para dimensionar una labor [m/s].
 *
 * El mayor entre el valor de ingeniería por tipo de labor
 * (`constants::MIN_VELOCITY_*`) y la mínima de la norma
 * (`min_air_velocity_mpm`): nunca queda por debajo de la norma. Donde la
 * norma no fija mínima (Colombia fuera del carbón; México sin diésel) rige
 * solo el valor de ingeniería.
 *
 * Sin norma explícita rige el preset peruano, igual que el constructor por
 * defecto de `RegulatoryConfig`.
 */
[[nodiscard]] inline double get_min_velocity(
    ZoneType zone,
    RegulatoryStandard standard = RegulatoryStandard::DS024_Peru,
    bool diesel = false,
    bool blasting_agents = false,
    std::optional<CoalAirway> coal_airway = std::nullopt
) noexcept {
    double engineering = constants::MIN_VELOCITY_DEVELOPMENT_MPS;
    switch (zone) {
        case ZoneType::DevelopmentFace:
        case ZoneType::GeneralMine:
            engineering = constants::MIN_VELOCITY_DEVELOPMENT_MPS; break;
        case ZoneType::Ramp:  engineering = constants::MIN_VELOCITY_RAMP_MPS; break;
        case ZoneType::Stope: engineering = constants::MIN_VELOCITY_STOPE_MPS; break;
    }
    const auto normative = min_air_velocity_mpm(standard, diesel, blasting_agents,
                                                coal_airway);
    return normative ? std::max(engineering, *normative / 60.0) : engineering;
}

/**
 * @brief Factor de producción u del DS 024-2016-EM, Anexo 38 lit. b
 *        (Q_Ma = T × u) según el consumo de madera [m³/min por t/guardia].
 *
 * Tabla del Anexo 38 y del Art. 252 lit. d, 2.º párrafo: < 20 % → 0;
 * 20 a 40 % → 0,60; 41 a 70 % → 1,00; > 70 % → 1,25. El num. 2 del Anexo 38
 * escribe «> 71» en la última fila, pero el num. 1 y el Art. 252 dicen «> 70»
 * («mayor al 70 %»): se usa > 70. Entre 40 y 41 % la tabla no dice nada; ese
 * tramo toma 1,00, el valor mayor.
 *
 * @throws std::invalid_argument si el porcentaje está fuera de [0, 100].
 */
[[nodiscard]] inline double timber_production_factor(double timber_pct) {
    validation::require_in_range(timber_pct, 0.0, 100.0,
        "timber_consumption_pct [%] - Timber consumption");
    if (timber_pct < 20.0) return 0.0;
    if (timber_pct <= 40.0) return 0.60;
    if (timber_pct <= 70.0) return 1.00;
    return 1.25;
}

} // namespace ventpy
