/**
 * @file gas_limits.hpp
 * @brief Tablas de Límites Máximos Permisibles (LMP) de gases por norma.
 *
 * Fuentes (validadas contra los textos oficiales):
 * - Perú: DS 024-2016-EM, Anexo 15 (obligatorio vía Art. 246, mod. DS 023-2017-EM).
 * - Chile: DS 594 Art. 66 (vía remisión del DS 132 Arts. 135/144) y DS 132.
 * - Colombia: Decreto 1886 de 2015, Arts. 38, 39 y 53.
 * - México: NOM-010-STPS-2014, Tabla I.1 (vía remisión de la NOM-023-STPS-2012).
 *
 * @copyright 2026 VentPy Project
 */

#pragma once

#include <algorithm>
#include <stdexcept>
#include <string>
#include <vector>

#include "ventpy/types.hpp"

namespace ventpy {

/**
 * @brief Tabla LMP de Perú — DS 024-2016-EM, Anexo 15 (vía Art. 246).
 *
 * El Anexo 15 (tomado del DS 015-2005-SA) no fue modificado por el
 * DS 023-2017-EM. El Anexo 15 NO corrige los ppm por altitud; su nota de
 * conversión (mg/m³ = ppm × PM / 24,45) aplica a la conversión de unidades.
 */
inline const std::vector<GasLimit>& gas_limits_peru() {
    static const std::vector<GasLimit> table = {
        {.gas = GasType::CO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 33 (via Art. 246)"},
        {.gas = GasType::CO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 5000.0, .stel = 30000.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 20 (via Art. 246)"},
        {.gas = GasType::NO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 3.0, .stel = 5.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 21 (via Art. 246)"},
        {.gas = GasType::SO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 2.0, .stel = 5.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 7 'Anhidrido Sulfuroso' (via Art. 246)"},
        {.gas = GasType::H2S, .unit = ConcentrationUnit::PPM,
         .twa_8h = 10.0, .stel = 15.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 5 (via Art. 246)"},
        {.gas = GasType::CH4, .unit = ConcentrationUnit::PPM,
         .ceiling = 5000.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 32, Techo C column "
                           "(= 0.5%; consistent with Art. 259, coal mines: "
                           "'gassy' zone if CH4 > 0.5%)"},
        {.gas = GasType::NO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "DS 024-2016-EM, Anexo 15, row 34 (via Art. 246)"},
        {.gas = GasType::O2,  .unit = ConcentrationUnit::PercentVolume,
         .ceiling = 22.5, .floor_min = 19.5,
         .regulation_ref = "DS 024-2016-EM, Art. 246.b (min 19.5%); Anexo 15, row 36 (max 22.5%)"},
    };
    return table;
}

/**
 * @brief Tabla LMP de Chile — DS 594 Art. 66 (vía remisión del DS 132
 *        Arts. 135/144) y DS 132 directos.
 *
 * Los límites en ppm NO se corrigen por altitud: el factor Fa = P/760 del
 * DS 594 Art. 63 (> 1.000 msnm) aplica SOLO a límites expresados en mg/m³;
 * la unidad canónica de esta tabla es ppm / % vol (decisión de diseño).
 * Jornadas > 8 h requieren además el factor Fj (DS 594, Art. 62) — fuera del
 * alcance de esta tabla.
 */
inline const std::vector<GasLimit>& gas_limits_chile() {
    static const std::vector<GasLimit> table = {
        {.gas = GasType::CO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 44.0,
         .regulation_ref = "DS 594, Art. 66 (LPP 44 ppm / 48 mg/m3). Operational threshold "
                           "for diesel: DS 132, Art. 135 stops equipment at 40 ppm"},
        {.gas = GasType::CO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 4375.0, .stel = 30000.0,
         .regulation_ref = "DS 594, Art. 66 'Anhidrido Carbonico' (LPP/LPT)"},
        {.gas = GasType::NO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 2.6, .stel = 5.0,
         .regulation_ref = "DS 594, Art. 66 (LPP/LPT). Operational threshold for diesel: "
                           "DS 132, Art. 135 stops equipment at NOx 20 ppm"},
        {.gas = GasType::SO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 1.7, .stel = 5.0,
         .regulation_ref = "DS 594, Art. 66 'Anhidrido Sulfuroso' (LPP/LPT)"},
        {.gas = GasType::H2S, .unit = ConcentrationUnit::PPM,
         .twa_8h = 8.8, .stel = 15.0,
         .regulation_ref = "DS 594, Art. 66 'Hidrogeno Sulfurado' (LPP/LPT)"},
        {.gas = GasType::CH4, .unit = ConcentrationUnit::PercentVolume,
         .ceiling = 0.75,
         .regulation_ref = "DS 132, Título V (coal mining), Art. 274: "
                           "0.75% in general return drifts; 2% at coal-winning "
                           "faces. Outside coal mining, DS 132 sets no methane "
                           "%: 0.75% is the conservative value adopted"},
        {.gas = GasType::NO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 22.0,
         .regulation_ref = "DS 594, Art. 66 'Oxido Nitrico' (LPP)"},
        {.gas = GasType::O2,  .unit = ConcentrationUnit::PercentVolume,
         .floor_min = 19.5,
         .regulation_ref = "DS 132, Art. 144 (19.5%, wording 'by weight' "
                           "documented as ambiguous; Art. 628 says 'by "
                           "volume', the reading adopted). DS 594, Art. 58: "
                           "prohibited < 18% without PPE"},
    };
    return table;
}

/**
 * @brief Tabla de VLP de Colombia — Decreto 1886 de 2015, Art. 39 (gases),
 *        Art. 38 (oxígeno) y Art. 53 (metano).
 *
 * La tabla del Art. 39 está en ppm y no fija valores techo. El artículo exige
 * además cumplir «como mínimo» los estándares de la ACGIH y actualizar los
 * VLP cada año (par. 1): esta tabla congela los valores del decreto. El SO2
 * solo tiene STEL; el CO, el NO2 y el NO solo tienen TWA. Los VLP no se
 * corrigen por altitud; para jornadas de más de 8 h el par. 2 aplica la
 * corrección de Brief y Scala — fuera del alcance de esta tabla.
 */
inline const std::vector<GasLimit>& gas_limits_colombia() {
    static const std::vector<GasLimit> table = {
        {.gas = GasType::CO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 (VLP-TWA; no STEL)"},
        {.gas = GasType::CO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 5000.0, .stel = 30000.0,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 (VLP-TWA and STEL)"},
        {.gas = GasType::NO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 0.2,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 (VLP-TWA; no STEL)"},
        {.gas = GasType::SO2, .unit = ConcentrationUnit::PPM,
         .stel = 0.25,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 'Anhidrido Sulfuroso' "
                           "(STEL only; the decree sets no TWA)"},
        {.gas = GasType::H2S, .unit = ConcentrationUnit::PPM,
         .twa_8h = 1.0, .stel = 5.0,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 'Acido Sulfhidrico' "
                           "(VLP-TWA and STEL)"},
        {.gas = GasType::CH4, .unit = ConcentrationUnit::PercentVolume,
         .ceiling = 1.0,
         .regulation_ref = "Decreto 1886 de 2015, Art. 53: 1.0% at production "
                           "or advance faces and in main returns "
                           "(stop work and evacuate; strictest value "
                           "adopted); 1.5% in the return of stopes and of "
                           "preparation and development faces; above 2% only rescue "
                           "personnel"},
        {.gas = GasType::NO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "Decreto 1886 de 2015, Art. 39 'Oxido Nitrico' "
                           "(VLP-TWA; no STEL)"},
        {.gas = GasType::O2,  .unit = ConcentrationUnit::PercentVolume,
         .ceiling = 23.5, .floor_min = 19.5,
         .regulation_ref = "Decreto 1886 de 2015, Art. 38 (min 19.5%, max 23.5% "
                           "by volume)"},
    };
    return table;
}

/**
 * @brief Tabla de VLE de México — NOM-010-STPS-2014, Apéndice I, Tabla I.1.
 *
 * La NOM-023-STPS-2012 no trae tabla de gases: sus numerales 7.4 e) y 7.5 f)
 * remiten a la NOM-010-STPS-1999 «o las que las sustituyan», hoy la
 * NOM-010-STPS-2014. Los valores son VLE-PPT (8 h) y VLE-CT (corto tiempo),
 * para 25 °C y 101,3 kPa; la norma no los corrige por altitud. El SO2 solo
 * tiene VLE-CT. El metano es un límite higiénico: la NOM-023 no fija
 * porcentajes de acción por explosividad (eso es materia de la NOM-032, de
 * minas de carbón, que este preset no cubre).
 *
 * Oxígeno: la NOM-023 no fija el mínimo en labores. El 19,5 % es criterio de
 * ingeniería, y la cita lo declara.
 */
inline const std::vector<GasLimit>& gas_limits_mexico() {
    static const std::vector<GasLimit> table = {
        {.gas = GasType::CO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 552 (VLE-PPT), "
                           "via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::CO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 5000.0, .stel = 30000.0,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 318 (VLE-PPT and "
                           "VLE-CT), via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::NO2, .unit = ConcentrationUnit::PPM,
         .twa_8h = 0.2,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 320 (VLE-PPT), "
                           "via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::SO2, .unit = ConcentrationUnit::PPM,
         .stel = 0.25,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 317 (VLE-CT only; "
                           "the standard sets no VLE-PPT), via NOM-023-STPS-2012, "
                           "numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::H2S, .unit = ConcentrationUnit::PPM,
         .twa_8h = 1.0, .stel = 5.0,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 683 (VLE-PPT and "
                           "VLE-CT), via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::CH4, .unit = ConcentrationUnit::PPM,
         .twa_8h = 1000.0,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 500 (VLE-PPT, hygiene "
                           "limit = 0.1%); NOM-023-STPS-2012 sets no "
                           "action percentages for explosibility"},
        {.gas = GasType::NO,  .unit = ConcentrationUnit::PPM,
         .twa_8h = 25.0,
         .regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 599 (VLE-PPT), "
                           "via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)"},
        {.gas = GasType::O2,  .unit = ConcentrationUnit::PercentVolume,
         .floor_min = 19.5,
         .regulation_ref = "Engineering criterion (19.5%): NOM-023-STPS-2012 "
                           "sets no minimum oxygen in workings (only 18 to 21% "
                           "in refuges, numeral 8.14.4 d); NOM-010-STPS-2014, "
                           "Tabla I.1 note (D), gives 18% for simple asphyxiants"},
    };
    return table;
}

/**
 * @brief Tabla de VLE de México para minas de carbón — NOM-032-STPS-2008.
 *
 * La NOM-032 no trae tabla de gases propia: los VLE son los de la
 * NOM-010-STPS-2014 (la NOM-032 la nombra en su numeral 3, en su versión
 * de 1999), con las mismas filas que `gas_limits_mexico()`. La NOM-032 fija
 * el oxígeno mínimo (8.1.11.3, 19,5 %) y prohíbe exponer al personal con CO
 * sobre 50 ppm (8.1.12.13), tope por encima del VLE-PPT de 25 ppm. Los
 * límites de metano por explosividad están en `MethaneCalculator`.
 */
inline const std::vector<GasLimit>& gas_limits_mexico_coal() {
    static const std::vector<GasLimit> table = [] {
        const std::string via = "via NOM-023-STPS-2012, numerales 7.4 e) and 7.5 f)";
        const std::string ref032 = "referenced by NOM-032-STPS-2008, numeral 3";
        std::vector<GasLimit> t = gas_limits_mexico();
        for (GasLimit& g : t) {
            const auto pos = g.regulation_ref.find(via);
            if (pos != std::string::npos) g.regulation_ref.replace(pos, via.size(), ref032);
            if (g.gas == GasType::CO) {
                g.ceiling = 50.0;
                g.regulation_ref += "; NOM-032-STPS-2008, numeral 8.1.12.13 (no "
                                    "personnel exposed above 50 ppm)";
            } else if (g.gas == GasType::CH4) {
                g.regulation_ref = "NOM-010-STPS-2014, Tabla I.1, row 500 (VLE-PPT, "
                                   "hygiene limit = 0.1%), referenced by "
                                   "NOM-032-STPS-2008, numeral 3; the explosibility "
                                   "limits of NOM-032-STPS-2008 (numerales 8.1.4 and "
                                   "8.1.10.1 c): 1.0% at the faces; numeral 8.1.4 c): "
                                   "1.5% in returns) are a separate check";
            } else if (g.gas == GasType::O2) {
                g.regulation_ref = "NOM-032-STPS-2008, numeral 8.1.11.3 (minimum "
                                   "19.5% oxygen wherever personnel are located)";
            }
        }
        return t;
    }();
    return table;
}

/**
 * @brief Tabla LMP completa de la norma indicada.
 * @throws std::invalid_argument si la norma no tiene tabla implementada.
 */
inline const std::vector<GasLimit>& gas_limits(RegulatoryStandard standard) {
    switch (standard) {
        case RegulatoryStandard::DS024_Peru:
            return gas_limits_peru();
        case RegulatoryStandard::DS132_Chile:
            return gas_limits_chile();
        case RegulatoryStandard::D1886_Colombia:
            return gas_limits_colombia();
        case RegulatoryStandard::NOM023_Mexico:
            return gas_limits_mexico();
        case RegulatoryStandard::NOM032_Mexico:
            return gas_limits_mexico_coal();
    }
    throw std::invalid_argument(
        "[VentPy] gas_limits: no LMP table implemented for this standard");
}

/**
 * @brief LMP de un gas bajo una norma.
 * @throws std::invalid_argument si el gas no está regulado en esa norma
 *         (nunca se retorna un valor por defecto silencioso — safety-critical).
 */
inline const GasLimit& lmp_for(RegulatoryStandard standard, GasType gas) {
    for (const GasLimit& g : gas_limits(standard)) {
        if (g.gas == gas) return g;
    }
    throw std::invalid_argument(
        "[VentPy] lmp_for: gas not regulated under the selected standard");
}

/**
 * @brief Objetivo de dilución de un gas [ppm] bajo una norma.
 *
 * Es el límite de 8 h (TWA / LPP / VLE-PPT) de la tabla de la norma. Si la
 * norma no fija TWA para ese gas, se usa el más estricto entre su STEL y su
 * techo. Los gases de voladura y de escape diésel se diluyen a este valor; el
 * NOx se lleva a NO2, la lectura conservadora.
 *
 * @throws std::invalid_argument si el gas no está regulado, no se expresa en
 *         ppm o no tiene ningún límite aplicable.
 */
inline double dilution_target_ppm(RegulatoryStandard standard, GasType gas) {
    const GasLimit& g = lmp_for(standard, gas);
    if (g.unit != ConcentrationUnit::PPM) {
        throw std::invalid_argument(
            "[VentPy] dilution_target_ppm: the limit is not in ppm");
    }
    if (g.twa_8h) return *g.twa_8h;
    if (g.stel && g.ceiling) return std::min(*g.stel, *g.ceiling);
    if (g.stel) return *g.stel;
    if (g.ceiling) return *g.ceiling;
    throw std::invalid_argument(
        "[VentPy] dilution_target_ppm: the standard sets no limit for the gas");
}

} // namespace ventpy
