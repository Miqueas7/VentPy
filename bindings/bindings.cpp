/**
 * @file bindings.cpp
 * @brief Nanobind bindings: expone el core C++ de VentPy a Python.
 *
 * Modulo Python: ventpy._ventpy_core
 *
 * Diseno: Se exponen todas las structs como clases Python con
 * propiedades de solo lectura para resultados, y lectura-escritura
 * para datos de entrada.
 *
 * @copyright 2026 VentPy Project
 */

#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>
#include <nanobind/stl/pair.h>
#include <nanobind/stl/shared_ptr.h>
#include <nanobind/stl/string.h>
#include <nanobind/stl/vector.h>

#include "ventpy/atkinson.hpp"
#include "ventpy/coverage.hpp"
#include "ventpy/duct.hpp"
#include "ventpy/governor.hpp"
#include "ventpy/gas_limits.hpp"
#include "ventpy/network.hpp"
#include "ventpy/fan.hpp"
#include "ventpy/trend.hpp"
#include "ventpy/methane.hpp"
#include "ventpy/exposure.hpp"
#include "ventpy/heat_stress.hpp"
#include "ventpy/compliance.hpp"
#include "ventpy/energy.hpp"
#include "ventpy/gas_forecast.hpp"

namespace nb = nanobind;
using namespace ventpy;

NB_MODULE(_ventpy_core, m) {
    m.doc() = "VentPy Core: High-performance mine ventilation calculations.\n"
              "Regulations: DS 024-2016-EM / DS 023-2017-EM (Peru).";

    // ========================================================================
    // Enums
    // ========================================================================
    nb::enum_<ZoneType>(m, "ZoneType",
        "Type of calculation zone, by operating context.")
        .value("DevelopmentFace", ZoneType::DevelopmentFace,
               "Development face (heading, drift, crosscut)")
        .value("Stope", ZoneType::Stope, "Stope (production)")
        .value("Ramp", ZoneType::Ramp, "Access ramp")
        .value("GeneralMine", ZoneType::GeneralMine,
               "Whole mine (global sum)");

    nb::enum_<RegulatoryStandard>(m, "RegulatoryStandard",
        "Regulatory standard applied to the calculation.")
        .value("DS024_Peru", RegulatoryStandard::DS024_Peru,
               "DS 024-2016-EM / DS 023-2017-EM (Peru)")
        .value("DS132_Chile", RegulatoryStandard::DS132_Chile,
               "DS 132 Reglamento de Seguridad Minera (Chile)")
        .value("D1886_Colombia", RegulatoryStandard::D1886_Colombia,
               "Decreto 1886 de 2015, amended by Decreto 944 de 2022 (Colombia)")
        .value("NOM023_Mexico", RegulatoryStandard::NOM023_Mexico,
               "NOM-023-STPS-2012; gases per NOM-010-STPS-2014 (Mexico)")
        .value("NOM032_Mexico", RegulatoryStandard::NOM032_Mexico,
               "NOM-032-STPS-2008, underground coal mines (Mexico)");

    nb::enum_<RegulatoryTopic>(m, "RegulatoryTopic",
        "Ventilation topic whose legal basis depends on the active standard.")
        .value("PersonnelFlow", RegulatoryTopic::PersonnelFlow)
        .value("PersonnelAltitudeScale", RegulatoryTopic::PersonnelAltitudeScale)
        .value("DieselHpFactor", RegulatoryTopic::DieselHpFactor)
        .value("BlastingDilution", RegulatoryTopic::BlastingDilution)
        .value("BlastingDilutionTimeLimit", RegulatoryTopic::BlastingDilutionTimeLimit)
        .value("DustRespirableLimit", RegulatoryTopic::DustRespirableLimit)
        .value("DustLimitBasis", RegulatoryTopic::DustLimitBasis)
        .value("DustSilicaReferral", RegulatoryTopic::DustSilicaReferral)
        .value("ThermalBalance", RegulatoryTopic::ThermalBalance)
        .value("ThermalWithVelocityFloor", RegulatoryTopic::ThermalWithVelocityFloor)
        .value("ThermalInfeasibleWithFloor", RegulatoryTopic::ThermalInfeasibleWithFloor)
        .value("ThermalInfeasibleNoFloor", RegulatoryTopic::ThermalInfeasibleNoFloor)
        .value("ThermalStressReferral", RegulatoryTopic::ThermalStressReferral)
        .value("AirVelocityLimits", RegulatoryTopic::AirVelocityLimits)
        .value("CoverageZone", RegulatoryTopic::CoverageZone)
        .value("CoverageMine", RegulatoryTopic::CoverageMine);

    nb::enum_<GasType>(m, "GasType",
        "Gases regulated underground.")
        .value("CO", GasType::CO, "Carbon monoxide")
        .value("CO2", GasType::CO2, "Carbon dioxide")
        .value("NO2", GasType::NO2, "Nitrogen dioxide")
        .value("SO2", GasType::SO2, "Sulfur dioxide")
        .value("H2S", GasType::H2S, "Hydrogen sulfide")
        .value("CH4", GasType::CH4, "Methane")
        .value("NO", GasType::NO, "Nitric oxide")
        .value("O2", GasType::O2, "Oxygen (minimum/maximum limits)");

    nb::enum_<ConcentrationUnit>(m, "ConcentrationUnit",
        "Unit in which the standard states a concentration limit.")
        .value("PPM", ConcentrationUnit::PPM, "Parts per million (by volume)")
        .value("PercentVolume", ConcentrationUnit::PercentVolume,
               "Percent by volume (oxygen, CH4)");

    nb::enum_<ActivityLevel>(m, "ActivityLevel",
        "Physical activity level of the personnel.\n"
        "Affects oxygen consumption and metabolic rate (ISO 8996).")
        .value("Rest", ActivityLevel::Rest,
               "Rest, stationary supervision: ~0.3 L/min of oxygen")
        .value("Light", ActivityLevel::Light,
               "Light work (operator): ~0.5 L/min of oxygen")
        .value("Moderate", ActivityLevel::Moderate,
               "Moderate work (driller): ~1.0 L/min of oxygen")
        .value("Heavy", ActivityLevel::Heavy,
               "Heavy work (manual shoveling): ~1.5 L/min of oxygen")
        .value("VeryHeavy", ActivityLevel::VeryHeavy,
               "Very heavy work (rescue): ~2.0 L/min of oxygen");

    nb::enum_<ExplosiveType>(m, "ExplosiveType",
        "Explosive type for the blasting gas calculation.")
        .value("ANFO", ExplosiveType::ANFO,
               "Ammonium nitrate + fuel oil (standard)")
        .value("Emulsion", ExplosiveType::Emulsion,
               "Cartridged emulsion")
        .value("Dynamite", ExplosiveType::Dynamite,
               "Dynamite (more CO)")
        .value("WaterGel", ExplosiveType::WaterGel,
               "Water gel")
        .value("ElectronicDet", ExplosiveType::ElectronicDet,
               "Electronic detonators only (minimum gas)")
        .value("Custom", ExplosiveType::Custom,
               "Custom values");

    nb::enum_<DuctType>(m, "DuctType",
        "Type of ventilation duct.")
        .value("FlexibleFabric", DuctType::FlexibleFabric,
               "Flexible fabric duct (higher leakage)")
        .value("FlexiblePVC", DuctType::FlexiblePVC,
               "Reinforced PVC flexible duct")
        .value("RigidFiberglass", DuctType::RigidFiberglass,
               "Rigid fiberglass duct")
        .value("RigidSteel", DuctType::RigidSteel,
               "Rigid steel duct (lower leakage)")
        .value("SpiralSteel", DuctType::SpiralSteel,
               "Spiral metal duct");

    nb::enum_<InstallationQuality>(m, "InstallationQuality",
        "Installation quality of the duct system.")
        .value("Poor", InstallationQuality::Poor,
               "Poor installation: leakage ~25-35%")
        .value("Average", InstallationQuality::Average,
               "Average installation: leakage ~15-25%")
        .value("Good", InstallationQuality::Good,
               "Good installation: leakage ~10-15%")
        .value("Excellent", InstallationQuality::Excellent,
               "Excellent (sealed joints): leakage ~5-10%");

    nb::enum_<EngineEmissionTier>(m, "EngineEmissionTier",
        "Diesel engine emission category (EPA Tier / EU Stage).")
        .value("Tier0_Unregulated", EngineEmissionTier::Tier0_Unregulated,
               "Unregulated (pre-1996)")
        .value("Tier1", EngineEmissionTier::Tier1,
               "Tier 1 (1996-2003)")
        .value("Tier2", EngineEmissionTier::Tier2,
               "Tier 2 (2001-2006)")
        .value("Tier3", EngineEmissionTier::Tier3,
               "Tier 3 (2006-2008)")
        .value("Tier4_Interim", EngineEmissionTier::Tier4_Interim,
               "Tier 4 Interim (2008-2012)")
        .value("Tier4_Final", EngineEmissionTier::Tier4_Final,
               "Tier 4 Final (2012+, DPF required)");

    // ========================================================================
    // Structs de entrada
    // ========================================================================
    nb::class_<AtmosphericParams>(m, "AtmosphericParams",
        "Atmospheric parameters of the mine.\n"
        "Critical for air density corrections and equipment performance.")
        .def(nb::init<>())
        .def_rw("altitude_masl", &AtmosphericParams::altitude_masl,
                "Altitude above sea level [m a.s.l.]")
        .def_rw("barometric_pressure_kpa", &AtmosphericParams::barometric_pressure_kpa,
                "Barometric pressure [kPa], 0 = calculate")
        .def_rw("dry_bulb_temp_c", &AtmosphericParams::dry_bulb_temp_c,
                "Dry-bulb temperature [C]")
        .def_rw("wet_bulb_temp_c", &AtmosphericParams::wet_bulb_temp_c,
                "Wet-bulb temperature [C]")
        .def_rw("relative_humidity", &AtmosphericParams::relative_humidity,
                "Relative humidity [0.0 - 1.0]")
        .def("__repr__", [](const AtmosphericParams& p) {
            return "AtmosphericParams(altitude=" + std::to_string(p.altitude_masl) +
                   " m a.s.l., T_db=" + std::to_string(p.dry_bulb_temp_c) + " C)";
        });

    nb::class_<PersonnelParams>(m, "PersonnelParams",
        "Personnel parameters for the zone.")
        .def(nb::init<>())
        .def_rw("num_workers", &PersonnelParams::num_workers,
                "Number of workers")
        .def_rw("activity", &PersonnelParams::activity,
                "Activity level (ActivityLevel)")
        .def_rw("exposure_hours", &PersonnelParams::exposure_hours,
                "Exposure hours per shift")
        .def("__repr__", [](const PersonnelParams& p) {
            return "PersonnelParams(n=" + std::to_string(p.num_workers) + ")";
        });

    nb::class_<DieselEquipment>(m, "DieselEquipment",
        "Data for a single piece of diesel equipment.\n"
        "DS 024-2016-EM, Art. 252 lit. e and Anexo 38 num. 1 lit. d.")
        .def(nb::init<>())
        .def_rw("name", &DieselEquipment::name,
                "Equipment identifier")
        .def_rw("horsepower", &DieselEquipment::horsepower,
                "Rated engine power [HP]")
        .def_rw("availability", &DieselEquipment::availability,
                "Mechanical availability factor [0.0 - 1.0]")
        .def_rw("utilization", &DieselEquipment::utilization,
                "Utilization factor [0.0 - 1.0]")
        .def_rw("emission_tier", &DieselEquipment::emission_tier,
                "EPA emission category")
        .def_rw("fuel_consumption_lph", &DieselEquipment::fuel_consumption_lph,
                "Fuel consumption [L/h], 0 = estimate")
        .def_rw("has_dpf", &DieselEquipment::has_dpf,
                "Has a particulate filter (DPF)?")
        .def_rw("has_doc", &DieselEquipment::has_doc,
                "Has an oxidation catalyst (DOC)?")
        .def_rw("co_emission_factor", &DieselEquipment::co_emission_factor,
                "CO factor [g/kWh], 0 = use tier")
        .def_rw("nox_emission_factor", &DieselEquipment::nox_emission_factor,
                "NOx factor [g/kWh], 0 = use tier")
        .def_rw("pm_emission_factor", &DieselEquipment::pm_emission_factor,
                "PM factor [g/kWh], 0 = use tier")
        .def_rw("no2_fraction_of_nox", &DieselEquipment::no2_fraction_of_nox,
                "Fraction of NOx emitted as NO2 [0-1]; 0 = 0.15 (NAEI 2012).\n"
                "A platinum-based DOC raises it: enter the measured value.")
        .def("__repr__", [](const DieselEquipment& e) {
            return "DieselEquipment('" + e.name + "', " +
                   std::to_string(e.horsepower) + " HP, avail=" +
                   std::to_string(e.availability) + ", util=" +
                   std::to_string(e.utilization) + ")";
        });

    nb::class_<BlastingParams>(m, "BlastingParams",
        "Parameters for the blasting airflow calculation.\n"
        "Dilution targets at 0 = the 8 h limit (TWA) of the configured\n"
        "standard. The dilution time is an engineering criterion\n"
        "(in Peru re-entry is governed by DS 024-2016-EM, Art. 240).")
        .def(nb::init<>())
        .def_rw("explosive_kg", &BlastingParams::explosive_kg,
                "Explosive charge per blast [kg]")
        .def_rw("explosive_type", &BlastingParams::explosive_type,
                "Explosive type (ExplosiveType)")
        .def_rw("gas_volume_per_kg", &BlastingParams::gas_volume_per_kg,
                "Total gas volume [m3/kg] that is reported; 0 = estimate it.\n"
                "Does not change the airflow: dilution uses CO and NOx per kg")
        .def_rw("dilution_time_min", &BlastingParams::dilution_time_min,
                "Dilution time [min]; 0 = the one of the configuration\n"
                "(max_dilution_time, 30 min in the four presets)")
        .def_rw("face_area_m2", &BlastingParams::face_area_m2,
                "Cross-sectional area of the face [m2]")
        .def_rw("face_length_m", &BlastingParams::face_length_m,
                "Length to the face [m]")
        .def_rw("co_per_kg_liters", &BlastingParams::co_per_kg_liters,
                "CO generated [L/kg], 0 = use type")
        .def_rw("nox_per_kg_liters", &BlastingParams::nox_per_kg_liters,
                "NOx generated [L/kg], 0 = use type")
        .def_rw("empirical_dilution", &BlastingParams::empirical_dilution,
                "Use the empirical formula Q = 100 x A x a / (d x t), d = 0.008 %\n"
                "(16.67 x kg for 30 min), instead of diluting each gas to its limit")
        .def_rw("blasting_levels", &BlastingParams::blasting_levels,
                "Levels being blasted (N in DS 024-2016-EM, Anexo 38);\n"
                "only counts in the whole-mine total")
        .def_rw("target_co_ppm", &BlastingParams::target_co_ppm,
                "CO target [ppm]; 0 = TWA of the standard (Peru 25, Chile 44)")
        .def_rw("target_nox_ppm", &BlastingParams::target_nox_ppm,
                "NOx target as NO2 [ppm]; 0 = TWA of the standard\n"
                "(Peru 3, Chile 2.6, Colombia and Mexico 0.2)")
        .def_rw("min_velocity_mps", &BlastingParams::min_velocity_mps,
                "Minimum sweeping velocity [m/s] (engineering criterion);\n"
                "never lower than the minimum of the standard");

    nb::class_<DuctParams>(m, "DuctParams",
        "Duct system parameters.")
        .def(nb::init<>())
        .def_rw("duct_type", &DuctParams::duct_type,
                "Duct type (DuctType)")
        .def_rw("quality", &DuctParams::quality,
                "Installation quality (InstallationQuality)")
        .def_rw("duct_diameter_m", &DuctParams::duct_diameter_m,
                "Duct diameter [m]")
        .def_rw("duct_length_m", &DuctParams::duct_length_m,
                "Total duct length [m]")
        .def_rw("num_joints", &DuctParams::num_joints,
                "Number of joints/connections")
        .def_rw("leakage_per_joint", &DuctParams::leakage_per_joint,
                "Leakage per joint [fraction]")
        .def_rw("leakage_per_100m", &DuctParams::leakage_per_100m,
                "Leakage per 100m [fraction], 0 = use type");

    nb::class_<DustParams>(m, "DustParams",
        "Parameters for the dust dilution calculation.\n"
        "target_concentration_mg_m3 = 0 uses the limit of the standard: Peru 3\n"
        "mg/m3 (DS 024-2016-EM, Art. 111); Chile 2.4 mg/m3 x Fa (DS 594,\n"
        "Arts. 63 and 66); Mexico 3 mg/m3 (NOM-010-STPS-2014, row 609);\n"
        "Colombia 3 mg/m3 as an engineering criterion.")
        .def(nb::init<>())
        .def_rw("dust_generation_rate_mg_s", &DustParams::dust_generation_rate_mg_s,
                "Dust generation rate [mg/s]")
        .def_rw("silica_content_percent", &DustParams::silica_content_percent,
                "Silica content [%]")
        .def_rw("silica_cristobalite_or_tridymite",
                &DustParams::silica_cristobalite_or_tridymite,
                "Silica as cristobalite or tridymite (not quartz); with Chile the\n"
                "limit drops to 0.04 mg/m3 (DS 594, Art. 66)")
        .def_rw("target_concentration_mg_m3", &DustParams::target_concentration_mg_m3,
                "Respirable dust target [mg/m3]; 0 = limit of the standard")
        .def_rw("face_area_m2", &DustParams::face_area_m2,
                "Cross-sectional area for velocity [m2]")
        .def_rw("water_suppression", &DustParams::water_suppression,
                "Uses water suppression? (default False: declare it to count on it)")
        .def_rw("suppression_efficiency", &DustParams::suppression_efficiency,
                "Suppression efficiency [0-1]");

    nb::class_<ThermalParams>(m, "ThermalParams",
        "Parameters for the heat load calculation.\n"
        "DS 024-2016-EM: engineering criterion (inherited from DS 055-2010-EM, "
        "repealed); regulatory basis: Art. 252.d and Art. 104/Anexo 13.")
        .def(nb::init<>())
        .def_rw("virgin_rock_temp_c", &ThermalParams::virgin_rock_temp_c,
                "Virgin rock temperature [C]")
        .def_rw("geothermal_gradient_c_per_100m", &ThermalParams::geothermal_gradient_c_per_100m,
                "Geothermal gradient [C/100m]")
        .def_rw("depth_below_surface_m", &ThermalParams::depth_below_surface_m,
                "Depth [m]")
        .def_rw("auto_compression_c_per_100m", &ThermalParams::auto_compression_c_per_100m,
                "Autocompression [C/100m]")
        .def_rw("heat_from_equipment_kw", &ThermalParams::heat_from_equipment_kw,
                "Heat from equipment [kW]")
        .def_rw("heat_from_oxidation_kw", &ThermalParams::heat_from_oxidation_kw,
                "Heat from mineral oxidation [kW]")
        .def_rw("target_effective_temp_c", &ThermalParams::target_effective_temp_c,
                "Target effective temperature [C]")
        .def_rw("face_area_m2", &ThermalParams::face_area_m2,
                "Cross-sectional area of the working [m2]");

    // ========================================================================
    // Structs de resultado
    // ========================================================================
    nb::class_<AtmosphericCorrections>(m, "AtmosphericCorrections",
        "Calculated atmospheric corrections.")
        .def_ro("altitude_masl", &AtmosphericCorrections::altitude_masl,
                "Altitude used [m a.s.l.]")
        .def_ro("pressure_kpa", &AtmosphericCorrections::pressure_kpa,
                "Atmospheric pressure [kPa]")
        .def_ro("density_ratio", &AtmosphericCorrections::density_ratio,
                "Density relative to sea level (rho/rho0)")
        .def_ro("oxygen_partial_pressure_kpa", &AtmosphericCorrections::oxygen_partial_pressure_kpa,
                "Oxygen partial pressure [kPa]")
        .def_ro("air_density_kg_m3", &AtmosphericCorrections::air_density_kg_m3,
                "Air density [kg/m3]")
        .def_ro("volume_correction_factor", &AtmosphericCorrections::volume_correction_factor,
                "Volume correction factor")
        .def_ro("notes", &AtmosphericCorrections::notes,
                "Additional notes on the calculation");

    nb::class_<PersonnelFlowResult>(m, "PersonnelFlowResult",
        "Detailed result of the personnel airflow calculation.")
        .def_ro("num_workers", &PersonnelFlowResult::num_workers,
                "Number of people")
        .def_ro("activity_level", &PersonnelFlowResult::activity_level,
                "Activity level")
        .def_ro("altitude_masl", &PersonnelFlowResult::altitude_masl,
                "Altitude [m a.s.l.]")
        .def_ro("density_correction", &PersonnelFlowResult::density_correction,
                "Density correction factor")
        .def_ro("o2_consumption_lpm", &PersonnelFlowResult::o2_consumption_lpm,
                "Oxygen consumption per person [L/min]")
        .def_ro("flow_per_person_base", &PersonnelFlowResult::flow_per_person_base,
                "Base airflow per person [m3/min]")
        .def_ro("flow_per_person_corrected", &PersonnelFlowResult::flow_per_person_corrected,
                "Corrected airflow per person [m3/min]")
        .def_ro("q_personnel", &PersonnelFlowResult::q_personnel,
                "Total airflow for personnel [m3/min]")
        .def_ro("min_velocity_check_mps", &PersonnelFlowResult::min_velocity_check_mps,
                "Resulting velocity [m/s]")
        .def_ro("regulation_ref", &PersonnelFlowResult::regulation_ref,
                "Regulatory reference applied");

    nb::class_<DieselFlowResult>(m, "DieselFlowResult",
        "Detailed result of the diesel equipment airflow calculation.")
        .def_ro("equipment_names", &DieselFlowResult::equipment_names,
                "Names of the equipment considered")
        .def_ro("hp_factor_base", &DieselFlowResult::hp_factor_base,
                "Base factor [m3/min/HP]")
        .def_ro("hp_factor_corrected", &DieselFlowResult::hp_factor_corrected,
                "Altitude-corrected factor [m3/min/HP]")
        .def_ro("altitude_derate_factor", &DieselFlowResult::altitude_derate_factor,
                "Altitude derating factor")
        .def_ro("total_rated_hp", &DieselFlowResult::total_rated_hp,
                "Sum of rated HP")
        .def_ro("total_effective_hp", &DieselFlowResult::total_effective_hp,
                "Sum of HP x availability x utilization")
        .def_ro("total_derated_hp", &DieselFlowResult::total_derated_hp,
                "Effective HP with altitude derating")
        .def_ro("q_for_co_dilution", &DieselFlowResult::q_for_co_dilution,
                "Airflow to dilute CO to its TWA [m3/min]; a check, not included in q_diesel")
        .def_ro("q_for_nox_dilution", &DieselFlowResult::q_for_nox_dilution,
                "Airflow to dilute exhaust NO2 (fraction of NOx) to its TWA [m3/min];\n"
                "a check, not included in q_diesel")
        .def_ro("q_for_pm_dilution", &DieselFlowResult::q_for_pm_dilution,
                "Airflow to dilute particulate matter [m3/min]")
        .def_ro("target_co_ppm", &DieselFlowResult::target_co_ppm,
                "CO target used [ppm] (TWA of the standard)")
        .def_ro("target_nox_ppm", &DieselFlowResult::target_nox_ppm,
                "NO2 target used [ppm] (TWA of the standard)")
        .def_ro("q_diesel", &DieselFlowResult::q_diesel,
                "Airflow required by the standard (HP factor) [m3/min]")
        .def_ro("co_emission_total_g_min", &DieselFlowResult::co_emission_total_g_min,
                "Total CO emission [g/min]")
        .def_ro("nox_emission_total_g_min", &DieselFlowResult::nox_emission_total_g_min,
                "Total NOx emission [g/min]")
        .def_ro("no2_emission_total_g_min", &DieselFlowResult::no2_emission_total_g_min,
                "Share of NOx emitted as NO2 [g/min]")
        .def_ro("regulation_ref", &DieselFlowResult::regulation_ref,
                "Regulatory reference applied")
        .def_ro("warnings", &DieselFlowResult::warnings,
                "Warnings: CO or NO2 dilution exceeds the airflow required by the standard");

    nb::class_<BlastingFlowResult>(m, "BlastingFlowResult",
        "Detailed result of the blasting airflow calculation.")
        .def_ro("explosive_type", &BlastingFlowResult::explosive_type,
                "Explosive type used")
        .def_ro("explosive_kg", &BlastingFlowResult::explosive_kg,
                "Explosive charge [kg]")
        .def_ro("co_generated_liters", &BlastingFlowResult::co_generated_liters,
                "Total CO generated [L]")
        .def_ro("nox_generated_liters", &BlastingFlowResult::nox_generated_liters,
                "Total NOx generated [L]")
        .def_ro("total_gas_volume_m3", &BlastingFlowResult::total_gas_volume_m3,
                "Total gas volume [m3]")
        .def_ro("face_volume_m3", &BlastingFlowResult::face_volume_m3,
                "Volume of the working [m3]")
        .def_ro("dilution_time_min", &BlastingFlowResult::dilution_time_min,
                "Dilution time [min]")
        .def_ro("q_for_co_dilution", &BlastingFlowResult::q_for_co_dilution,
                "Airflow to dilute CO [m3/min]")
        .def_ro("q_for_nox_dilution", &BlastingFlowResult::q_for_nox_dilution,
                "Airflow to dilute NOx [m3/min]")
        .def_ro("q_for_volume_exchange", &BlastingFlowResult::q_for_volume_exchange,
                "Airflow for volume exchange [m3/min]")
        .def_ro("q_for_min_velocity", &BlastingFlowResult::q_for_min_velocity,
                "Airflow for minimum velocity [m3/min]")
        .def_ro("target_co_ppm", &BlastingFlowResult::target_co_ppm,
                "CO target used [ppm]")
        .def_ro("target_nox_ppm", &BlastingFlowResult::target_nox_ppm,
                "NOx target (as NO2) used [ppm]")
        .def_ro("q_blasting", &BlastingFlowResult::q_blasting,
                "Governing airflow [m3/min]")
        .def_ro("governing_criterion", &BlastingFlowResult::governing_criterion,
                "Criterion that governs the result")
        .def_ro("regulation_ref", &BlastingFlowResult::regulation_ref,
                "Regulatory reference applied");

    nb::class_<LeakageFlowResult>(m, "LeakageFlowResult",
        "Detailed result of the leakage calculation.")
        .def_ro("duct_type", &LeakageFlowResult::duct_type,
                "Duct type")
        .def_ro("quality", &LeakageFlowResult::quality,
                "Installation quality of the duct")
        .def_ro("duct_length_m", &LeakageFlowResult::duct_length_m,
                "Duct length [m]")
        .def_ro("duct_diameter_m", &LeakageFlowResult::duct_diameter_m,
                "Duct diameter [m]")
        .def_ro("num_joints", &LeakageFlowResult::num_joints,
                "Number of joints")
        .def_ro("base_leakage_factor", &LeakageFlowResult::base_leakage_factor,
                "Base factor by type and quality")
        .def_ro("length_leakage_factor", &LeakageFlowResult::length_leakage_factor,
                "Additional factor for length")
        .def_ro("joint_leakage_factor", &LeakageFlowResult::joint_leakage_factor,
                "Additional factor for joints")
        .def_ro("total_leakage_factor", &LeakageFlowResult::total_leakage_factor,
                "Total leakage factor")
        .def_ro("base_flow", &LeakageFlowResult::base_flow,
                "Airflow required at the face [m3/min]")
        .def_ro("q_leakage", &LeakageFlowResult::q_leakage,
                "Airflow lost to leakage [m3/min]")
        .def_ro("q_at_fan", &LeakageFlowResult::q_at_fan,
                "Airflow required at the fan [m3/min]")
        .def_ro("notes", &LeakageFlowResult::notes,
                "Additional notes on the calculation");

    nb::class_<DustFlowResult>(m, "DustFlowResult",
        "Result of the dust dilution calculation.")
        .def_ro("dust_generation_mg_s", &DustFlowResult::dust_generation_mg_s,
                "Dust generation [mg/s]")
        .def_ro("target_concentration", &DustFlowResult::target_concentration,
                "Target concentration [mg/m3]")
        .def_ro("suppression_efficiency", &DustFlowResult::suppression_efficiency,
                "Suppression efficiency applied")
        .def_ro("effective_generation", &DustFlowResult::effective_generation,
                "Effective generation after suppression [mg/s]")
        .def_ro("q_dust", &DustFlowResult::q_dust,
                "Required airflow [m3/min]")
        .def_ro("resulting_velocity_mps", &DustFlowResult::resulting_velocity_mps,
                "Resulting velocity [m/s]")
        .def_ro("regulation_ref", &DustFlowResult::regulation_ref,
                "Regulatory reference applied (follows the configured standard)")
        .def_ro("warnings", &DustFlowResult::warnings,
                "Calculation warnings (e.g. cross-reference for the silica limit)");

    nb::class_<ThermalFlowResult>(m, "ThermalFlowResult",
        "Result of the heat load calculation.")
        .def_ro("heat_from_rock_kw", &ThermalFlowResult::heat_from_rock_kw,
                "Heat from the rock [kW] (v1: no rock-air model, always 0)")
        .def_ro("heat_from_equipment_kw", &ThermalFlowResult::heat_from_equipment_kw,
                "Heat from equipment [kW]")
        .def_ro("heat_from_oxidation_kw", &ThermalFlowResult::heat_from_oxidation_kw,
                "Heat from mineral oxidation [kW]")
        .def_ro("heat_from_autocompression_kw", &ThermalFlowResult::heat_from_autocompression_kw,
                "Heat from autocompression [kW] (reduces DT, not a load)")
        .def_ro("heat_from_other_kw", &ThermalFlowResult::heat_from_other_kw,
                "Other heat sources [kW]")
        .def_ro("total_heat_load_kw", &ThermalFlowResult::total_heat_load_kw,
                "Total heat load [kW]")
        .def_ro("inlet_temp_c", &ThermalFlowResult::inlet_temp_c,
                "Air inlet temperature [C]")
        .def_ro("target_temp_c", &ThermalFlowResult::target_temp_c,
                "Target temperature [C]")
        .def_ro("delta_t_available", &ThermalFlowResult::delta_t_available,
                "Available DT [C]")
        .def_ro("q_thermal", &ThermalFlowResult::q_thermal,
                "Required airflow [m3/min]")
        .def_ro("ventilation_feasible", &ThermalFlowResult::ventilation_feasible,
                "False when the available temperature margin is <= 0.5 C: the airflow "
                "does not come from the heat balance and refrigeration is needed")
        .def_ro("resulting_velocity_mps", &ThermalFlowResult::resulting_velocity_mps,
                "Resulting velocity [m/s]")
        .def_ro("regulation_ref", &ThermalFlowResult::regulation_ref,
                "Regulatory reference applied (Art. 252.d and/or engineering criterion)")
        .def_ro("warnings", &ThermalFlowResult::warnings,
                "Calculation warnings (e.g. infeasibility, WBGT cross-reference Art. 104)");

    nb::class_<ThermalProjection>(m, "ThermalProjection",
        "Projected rock and air temperatures of a working for a given airflow.\n"
        "The air leaves out the heat from the rock: it is a lower bound.")
        .def_ro("rock_temp_c", &ThermalProjection::rock_temp_c,
                "Virgin rock temperature at the depth [C]")
        .def_ro("inlet_temp_c", &ThermalProjection::inlet_temp_c,
                "Air on arrival, after autocompression [C]")
        .def_ro("heat_rise_c", &ThermalProjection::heat_rise_c,
                "Temperature rise from equipment and oxidation heat [C]")
        .def_ro("air_temp_c", &ThermalProjection::air_temp_c,
                "Estimated dry-bulb air temperature in the working [C]")
        .def_ro("band", &ThermalProjection::band,
                "'below 24 C', '24-29 C' or 'above 29 C'")
        .def_ro("regulation_ref", &ThermalProjection::regulation_ref,
                "Regulatory reference of the band")
        .def_ro("warnings", &ThermalProjection::warnings, "Calculation warnings");

    nb::enum_<CoalAirway>(m, "CoalAirway",
        "Coal mine airway by its minimum velocity (Decreto 1886 de 2015, Art. 56).")
        .value("Trolley", CoalAirway::Trolley, "Main ventilation, trolley airways: 1.0 m/s")
        .value("Production", CoalAirway::Production, "Main ventilation, production faces: 0.5 m/s")
        .value("AuxCoal", CoalAirway::AuxCoal, "Auxiliary, airways in coal: 0.3 m/s")
        .value("AuxUp", CoalAirway::AuxUp, "Auxiliary, advance upward: 0.5 m/s")
        .value("AuxDown", CoalAirway::AuxDown, "Auxiliary, advance downward: 0.2 m/s")
        .value("AuxRock", CoalAirway::AuxRock, "Auxiliary, airways in rock: 0.2 m/s");

    nb::enum_<MethaneSite>(m, "MethaneSite",
        "Site of a coal mine where methane is limited.")
        .value("Face", MethaneSite::Face, "Production or advance face")
        .value("StopeReturn", MethaneSite::StopeReturn,
               "Air return of a stope or of a preparation and development face")
        .value("MainReturn", MethaneSite::MainReturn, "Main (general) air return");

    nb::class_<MethaneParams>(m, "MethaneParams",
        "One face or return of a coal mine in one year.")
        .def(nb::init<>())
        .def_rw("production_t_day", &MethaneParams::production_t_day,
                "Production that gives off methane at the site [t/day]")
        .def_rw("specific_emission_m3_t", &MethaneParams::specific_emission_m3_t,
                "Measured specific methane emission [m3 CH4 / t]")
        .def_rw("intake_ch4_pct", &MethaneParams::intake_ch4_pct,
                "Methane of the intake air [% vol] (default 0)")
        .def_rw("peak_factor", &MethaneParams::peak_factor,
                "Peak over mean emission (>= 1, default 1.0)")
        .def_rw("site", &MethaneParams::site, "Site (MethaneSite, default Face)")
        .def_rw("q_supplied_m3min", &MethaneParams::q_supplied_m3min,
                "Airflow that reaches the site that year [m3/min]; 0 = not given");

    nb::class_<MethaneProjection>(m, "MethaneProjection",
        "Projected methane emission and dilution airflow of a site.")
        .def_ro("emission_m3min", &MethaneProjection::emission_m3min,
                "Mean methane emission [m3/min]")
        .def_ro("limit_pct", &MethaneProjection::limit_pct,
                "Limit of the standard for the site [% vol]")
        .def_ro("q_dilution_m3min", &MethaneProjection::q_dilution_m3min,
                "Airflow that keeps the peak emission under the limit [m3/min]")
        .def_ro("has_supplied", &MethaneProjection::has_supplied,
                "True when the supplied airflow was given")
        .def_ro("concentration_pct", &MethaneProjection::concentration_pct,
                "Projected concentration with the supplied airflow [% vol]")
        .def_ro("coverage_pct", &MethaneProjection::coverage_pct,
                "Supplied / dilution airflow x 100")
        .def_ro("in_deficit", &MethaneProjection::in_deficit,
                "Supplied airflow below the dilution airflow")
        .def_ro("category", &MethaneProjection::category,
                "Indicative category (Colombia only, Art. 58); empty elsewhere")
        .def_ro("regulation_ref", &MethaneProjection::regulation_ref,
                "Regulatory reference of the limit")
        .def_ro("warnings", &MethaneProjection::warnings, "Calculation warnings");

    nb::class_<FanEnergyParams>(m, "FanEnergyParams",
        "A fan in one year of the mine plan: operating point, hours and tariff.")
        .def(nb::init<>())
        .def_rw("q_m3min", &FanEnergyParams::q_m3min,
                "Fan airflow at the operating point [m3/min]")
        .def_rw("pressure_pa", &FanEnergyParams::pressure_pa,
                "Fan pressure at the operating point [Pa]")
        .def_rw("efficiency", &FanEnergyParams::efficiency,
                "Overall efficiency, fan x motor x drive (0, 1] (default 0.65)")
        .def_rw("hours_per_year", &FanEnergyParams::hours_per_year,
                "Operating hours in the year [h] (default 8760)")
        .def_rw("tariff_per_kwh", &FanEnergyParams::tariff_per_kwh,
                "Energy tariff [currency/kWh] (0 = not given: no cost)")
        .def_rw("q_required_m3min", &FanEnergyParams::q_required_m3min,
                "Airflow the mine needs that year [m3/min] (0 = not given: no VFD scenario)");

    nb::class_<FanEnergyProjection>(m, "FanEnergyProjection",
        "Projected power, energy and cost of a fan in one year, with the VFD scenario.")
        .def_ro("power_kw", &FanEnergyProjection::power_kw, "Electric power [kW]")
        .def_ro("energy_mwh", &FanEnergyProjection::energy_mwh, "Energy of the year [MWh]")
        .def_ro("has_cost", &FanEnergyProjection::has_cost, "True if a tariff was given")
        .def_ro("cost", &FanEnergyProjection::cost, "Cost of the year [currency]")
        .def_ro("has_vfd", &FanEnergyProjection::has_vfd,
                "True if there is a VFD scenario (required airflow at or below delivered)")
        .def_ro("vfd_speed_pct", &FanEnergyProjection::vfd_speed_pct,
                "Speed with a VFD [% of rated] = required / delivered airflow")
        .def_ro("vfd_power_kw", &FanEnergyProjection::vfd_power_kw,
                "Power with a VFD [kW] (affinity laws: power x speed^3)")
        .def_ro("vfd_energy_mwh", &FanEnergyProjection::vfd_energy_mwh,
                "Energy with a VFD [MWh]")
        .def_ro("vfd_cost", &FanEnergyProjection::vfd_cost, "Cost with a VFD [currency]")
        .def_ro("warnings", &FanEnergyProjection::warnings, "Calculation warnings");

    nb::class_<GasForecast>(m, "GasForecast",
        "Short-term forecast of one gas series by Holt's exponential smoothing.\n"
        "A projection of the trend, not an alarm system.")
        .def_ro("alpha", &GasForecast::alpha, "Fitted level smoothing")
        .def_ro("beta", &GasForecast::beta, "Fitted trend smoothing")
        .def_ro("level", &GasForecast::level, "Level at the end of the series")
        .def_ro("trend", &GasForecast::trend, "Trend per step at the end of the series")
        .def_ro("sigma", &GasForecast::sigma, "Standard deviation of the one-step error")
        .def_ro("n_used", &GasForecast::n_used, "Readings used")
        .def_ro("forecast", &GasForecast::forecast, "Forecast at 1..h steps (0 or more)")
        .def_ro("lower", &GasForecast::lower, "Lower prediction band (0 or more)")
        .def_ro("upper", &GasForecast::upper, "Upper prediction band");

    nb::class_<VentilationDemandResult>(m, "VentilationDemandResult",
        "Consolidated airflow demand result.\n"
        "Audit structure with a full breakdown.")
        .def_ro("zone_type", &VentilationDemandResult::zone_type,
                "Type of mine zone")
        .def_ro("standard", &VentilationDemandResult::standard,
                "Regulatory standard applied")
        // Sub-results (optional)
        .def_ro("atmospheric", &VentilationDemandResult::atmospheric,
                "Atmospheric corrections applied (if applicable)")
        .def_ro("personnel", &VentilationDemandResult::personnel,
                "Result of the personnel factor (if applicable)")
        .def_ro("diesel", &VentilationDemandResult::diesel,
                "Result of the diesel equipment factor (if applicable)")
        .def_ro("blasting", &VentilationDemandResult::blasting,
                "Result of the blasting factor (if applicable)")
        .def_ro("dust", &VentilationDemandResult::dust,
                "Result of the dust factor (if applicable)")
        .def_ro("thermal", &VentilationDemandResult::thermal,
                "Result of the heat factor (if applicable)")
        .def_ro("leakage", &VentilationDemandResult::leakage,
                "Result of the leakage factor (if applicable)")
        // Individual flows
        .def_ro("q_personnel_m3min", &VentilationDemandResult::q_personnel_m3min,
                "Airflow for personnel [m3/min]")
        .def_ro("q_diesel_m3min", &VentilationDemandResult::q_diesel_m3min,
                "Airflow for diesel equipment [m3/min]")
        .def_ro("q_blasting_m3min", &VentilationDemandResult::q_blasting_m3min,
                "Airflow for blasting [m3/min]")
        .def_ro("q_dust_m3min", &VentilationDemandResult::q_dust_m3min,
                "Airflow for dust [m3/min]")
        .def_ro("q_thermal_m3min", &VentilationDemandResult::q_thermal_m3min,
                "Airflow for heat load [m3/min]")
        .def_ro("q_velocity_m3min", &VentilationDemandResult::q_velocity_m3min,
                "Minimum air velocity x section [m3/min]; 0 in the mine total\n"
                "and when face_area_m2 is not given")
        .def_ro("q_timber_m3min", &VentilationDemandResult::q_timber_m3min,
                "Q_Ma = T x u [m3/min] (DS 024-2016-EM, Anexo 38 lit. b)")
        .def_ro("q_temperature_m3min", &VentilationDemandResult::q_temperature_m3min,
                "Q_Te = Vm x A x N [m3/min] (DS 024-2016-EM, Anexo 38 lit. c)")
        .def_ro("q_leakage_m3min", &VentilationDemandResult::q_leakage_m3min,
                "Airflow for leakage [m3/min]")
        // Final flows
        .def_ro("q_governing_m3min", &VentilationDemandResult::q_governing_m3min,
                "Governing airflow at the face [m3/min]")
        .def_ro("q_at_fan_m3min", &VentilationDemandResult::q_at_fan_m3min,
                "Airflow required at the fan [m3/min]")
        .def_ro("q_total_m3min", &VentilationDemandResult::q_total_m3min,
                "Total airflow, including leakage [m3/min]")
        .def_ro("q_total_m3s", &VentilationDemandResult::q_total_m3s,
                "Total airflow [m3/s]")
        .def_ro("q_total_cfm", &VentilationDemandResult::q_total_cfm,
                "Total airflow [CFM]")
        // Velocity check
        .def_ro("face_area_m2", &VentilationDemandResult::face_area_m2,
                "Cross-sectional area of the working [m2]")
        .def_ro("velocity_at_face_mps", &VentilationDemandResult::velocity_at_face_mps,
                "Velocity at the face [m/s]")
        .def_ro("velocity_ok", &VentilationDemandResult::velocity_ok,
                "Whether the face velocity is within the minimum and maximum of the standard")
        // Metadata
        .def_ro("safety_factor_applied", &VentilationDemandResult::safety_factor_applied,
                "Safety factor applied")
        .def_ro("governing_factor", &VentilationDemandResult::governing_factor,
                "Name of the factor that governs the result")
        .def_ro("notes", &VentilationDemandResult::notes,
                "Additional notes")
        .def_ro("warnings", &VentilationDemandResult::warnings,
                "Warnings raised during the calculation");

    // ========================================================================
    // DieselFleet
    // ========================================================================
    nb::class_<DieselFleet>(m, "DieselFleet",
        "Diesel equipment fleet for a sector of the mine.")
        .def(nb::init<>())
        .def("add_equipment",
             nb::overload_cast<const DieselEquipment&>(&DieselFleet::add_equipment),
             nb::arg("equipment"),
             "Adds a diesel unit to the fleet.")
        .def("add_equipment",
             nb::overload_cast<const std::string&, double, double, double>(
                 &DieselFleet::add_equipment),
             nb::arg("name"), nb::arg("hp"),
             nb::arg("availability"), nb::arg("utilization"),
             "Adds a unit from direct parameters.")
        .def("add_equipment",
             nb::overload_cast<const std::string&, double, double, double,
                               EngineEmissionTier, bool>(&DieselFleet::add_equipment),
             nb::arg("name"), nb::arg("hp"),
             nb::arg("availability"), nb::arg("utilization"),
             nb::arg("tier"), nb::arg("has_dpf") = false,
             "Adds a unit with its emission tier and particulate filter.")
        .def("size", &DieselFleet::size,
             "Number of units in the fleet.")
        .def("empty", &DieselFleet::empty,
             "Checks whether the fleet is empty.")
        .def("clear", &DieselFleet::clear,
             "Clears the fleet.");

    // ========================================================================
    // GasLimit / tablas LMP
    // ========================================================================
    nb::class_<GasLimit>(m, "GasLimit",
        "Occupational exposure limit of a gas under a standard.\n"
        "Auditable structure: each entry cites its exact regulatory source\n"
        "in regulation_ref. The value fields are optional because each\n"
        "standard defines different combinations (TWA+STEL, ceiling only,\n"
        "minimum for oxygen). A field the standard does not set is None, not zero.\n"
        "Canonical unit: ppm / % vol.")
        .def_ro("gas", &GasLimit::gas,
                "Regulated gas (GasType)")
        .def_ro("unit", &GasLimit::unit,
                "Unit of the limit (ConcentrationUnit: PPM or percent by volume)")
        .def_ro("twa_8h", &GasLimit::twa_8h,
                "8 h time-weighted average (TWA / LPP / VLE-PPT); None if the standard does not set it")
        .def_ro("stel", &GasLimit::stel,
                "Short-term limit (STEL / LPT / VLE-CT); None if the standard does not set it")
        .def_ro("ceiling", &GasLimit::ceiling,
                "Absolute ceiling (C) - or maximum for oxygen; None if the standard does not set it")
        .def_ro("floor_min", &GasLimit::floor_min,
                "Minimum allowed (oxygen only); None for the other gases")
        .def_ro("regulation_ref", &GasLimit::regulation_ref,
                "Exact regulatory citation");

    m.def("regulation_reference",
          nb::overload_cast<RegulatoryTopic, const RegulatoryConfig&>(&regulation_reference),
          nb::arg("topic"), nb::arg("config"),
          "Regulatory citation of a topic under the given configuration.");

    nb::class_<ShiftFactor>(m, "ShiftFactor",
        "Factor that corrects an 8 h TWA limit for the real shift.")
        .def_ro("factor", &ShiftFactor::factor, "Multiplies the TWA limit (<= 1)")
        .def_ro("method", &ShiftFactor::method,
                "chile_fj, brief_scala_daily, brief_scala_weekly or none")
        .def_ro("citation", &ShiftFactor::citation, "Regulatory citation")
        .def_ro("notes", &ShiftFactor::notes, "Engineering criteria applied");

    m.def("shift_factor", &shift_factor, nb::arg("standard"),
          nb::arg("hours_day") = 8.0, nb::arg("hours_week") = nb::none(),
          nb::arg("brief_scala") = false,
          "Factor that corrects an 8 h TWA limit for the real shift.\n"
          "Raises ValueError outside the hours the standard covers.");

    nb::enum_<Workload>(m, "Workload", "Workload (metabolic regime) of a heat stress table.")
        .value("Light", Workload::Light).value("Moderate", Workload::Moderate)
        .value("Heavy", Workload::Heavy).value("VeryHeavy", Workload::VeryHeavy);

    nb::class_<HeatIndexResult>(m, "HeatIndexResult", "Heat stress index of a measurement.")
        .def_ro("index_c", &HeatIndexResult::index_c, "WBGT or effective temperature [C]")
        .def_ro("index_name", &HeatIndexResult::index_name, "wbgt or effective_temperature")
        .def_ro("citation", &HeatIndexResult::citation, "Regulatory citation");

    nb::class_<HeatLimitResult>(m, "HeatLimitResult",
        "Heat stress limit; NaN where the standard does not give it.")
        .def_ro("limit_c", &HeatLimitResult::limit_c, "Limit value [C]")
        .def_ro("action_level_c", &HeatLimitResult::action_level_c, "Action level [C] (Peru)")
        .def_ro("max_hours", &HeatLimitResult::max_hours, "Stay time [h] (Colombia)")
        .def_ro("allowed", &HeatLimitResult::allowed,
                "False if the table does not allow this workload in this regime")
        .def_ro("citation", &HeatLimitResult::citation, "Regulatory citation")
        .def_ro("notes", &HeatLimitResult::notes, "Engineering criteria applied");

    m.def("heat_index", &heat_index, nb::arg("standard"), nb::arg("wet_bulb_c"),
          nb::arg("globe_c") = nb::none(), nb::arg("dry_bulb_c") = nb::none(),
          nb::arg("air_velocity_ms") = nb::none(), nb::arg("solar") = false,
          "Heat stress index: WBGT (Chile, Mexico, Peru) or effective temperature (Colombia).");

    m.def("heat_limit", &heat_limit, nb::arg("standard"), nb::arg("workload"),
          nb::arg("work_fraction") = 1.0, nb::arg("index_c") = nb::none(),
          "Heat stress limit for a workload and a work fraction of the cycle.");

    m.def("workload_from_metabolic_chile", &workload_from_metabolic_chile,
          nb::arg("kcal_h"),
          "Chilean workload by metabolic rate (DS 594, Art. 96): < 375 light, 375 to 450\n"
          "moderate, > 450 kcal/h heavy.");

    // ========================================================================
    // Cumplimiento normativo
    // ========================================================================
    nb::enum_<ComplianceStatus>(m, "ComplianceStatus", "Result of a compliance check.")
        .value("Compliant", ComplianceStatus::Compliant)
        .value("NonCompliant", ComplianceStatus::NonCompliant)
        .value("NotRegulated", ComplianceStatus::NotRegulated,
               "The standard does not fix this value")
        .value("InsufficientData", ComplianceStatus::InsufficientData,
               "A value the check needs is missing");

    nb::enum_<SurveyKind>(m, "SurveyKind", "Airflow survey kind.")
        .value("InletOutlet", SurveyKind::InletOutlet, "Main intakes and returns")
        .value("General", SurveyKind::General, "General survey of the mine");

    nb::enum_<Initiation>(m, "Initiation", "Blast initiation system.")
        .value("Fuse", Initiation::Fuse, "Safety fuse")
        .value("Other", Initiation::Other, "Any other initiation system");

    nb::class_<ComplianceCheck>(m, "ComplianceCheck",
        "One compliance check: measured value against the limit of the standard.")
        .def_ro("topic", &ComplianceCheck::topic)
        .def_ro("check", &ComplianceCheck::check)
        .def_ro("measured", &ComplianceCheck::measured, "NaN if not given")
        .def_ro("limit", &ComplianceCheck::limit, "NaN if the standard fixes none")
        .def_ro("unit", &ComplianceCheck::unit)
        .def_ro("comparison", &ComplianceCheck::comparison, "<=, <, >= or required")
        .def_ro("status", &ComplianceCheck::status)
        .def_ro("margin", &ComplianceCheck::margin,
                "(limit - measured)/limit for maximums, (measured - limit)/limit for "
                "minimums; negative when not compliant, and 0 with non_compliant when a "
                "strict limit (<) is reached")
        .def_ro("citation", &ComplianceCheck::citation)
        .def_ro("notes", &ComplianceCheck::notes);

    nb::class_<ComplianceCalculator>(m, "ComplianceCalculator",
        "Regulatory compliance checks, one or more per topic.")
        .def_static("air_balance", &ComplianceCalculator::air_balance,
             nb::arg("q_in_m3min").none(), nb::arg("q_out_m3min").none(), nb::arg("config"),
             "Air balance |in - out| / in: Peru <= 10% (Art. 252 c), Chile <= 15% (Art. 139).")
        .def_static("survey_interval", &ComplianceCalculator::survey_interval,
             nb::arg("kind"), nb::arg("months_elapsed").none(),
             nb::arg("days_elapsed").none(), nb::arg("production_tpm").none(),
             nb::arg("config"),
             "Interval since the last airflow survey against the standard.")
        .def_static("main_fan_panel", &ComplianceCalculator::main_fan_panel,
             nb::arg("fan_q_m3min").none(), nb::arg("has_control_panel").none(),
             nb::arg("config"),
             "Control panel on main fans of 2831 m3/min or more (DS 024-2016-EM, Art. 251).")
        .def_static("reentry", &ComplianceCalculator::reentry,
             nb::arg("minutes_since_blast").none(), nb::arg("gases_below_limits").none(),
             nb::arg("initiation"), nb::arg("misfire"), nb::arg("no_smoke").none(),
             nb::arg("config"),
             "Re-entry after blasting: waiting time, gases and smoke by standard.")
        .def_static("diesel_exhaust", &ComplianceCalculator::diesel_exhaust,
             nb::arg("measurement"), nb::arg("config"),
             "Diesel exhaust gases against the standard (one check per gas given).")
        .def_static("diesel_ambient", &ComplianceCalculator::diesel_ambient,
             nb::arg("measurement"), nb::arg("config"),
             "Diesel gases in the workplace against the stop limits of the standard.")
        .def_static("auxiliary_ventilation", &ComplianceCalculator::auxiliary_ventilation,
             nb::arg("input"), nb::arg("config"),
             "Auxiliary ventilation: when it is required and the duct distance to the face.")
        .def_static("dust", &ComplianceCalculator::dust,
             nb::arg("measurement"), nb::arg("config"),
             "Inhalable, respirable and silica dust with the limit corrected for the shift.")
        .def_static("methane", &ComplianceCalculator::methane,
             nb::arg("site"), nb::arg("ch4_percent").none(), nb::arg("before_blasting"),
             nb::arg("config"),
             "Methane [% vol] at a site against the coal limits of the standard.")
        .def_static("methane_monitoring", &ComplianceCalculator::methane_monitoring,
             nb::arg("interval_min").none(), nb::arg("continuous").none(),
             nb::arg("category").none(), nb::arg("at_shift_start").none(),
             nb::arg("before_blasting").none(), nb::arg("ch4_percent").none(),
             nb::arg("config"),
             "How often methane is measured in a coal mine: Colombia by category\n"
             "(Decreto 1886 de 2015, Art. 60), Chile every 30 min (DS 132, Art. 279) and\n"
             "before blasting (Art. 285), Peru every hour in a gassy zone (DS 024-2016-EM,\n"
             "Art. 259 b), Mexico at the start of each shift and before firing\n"
             "(NOM-032-STPS-2008, 8.2.13.2 and 7.10). Not regulated outside coal presets.")
        .def_static("air_velocity", &ComplianceCalculator::air_velocity,
             nb::arg("velocity_ms").none(), nb::arg("coal_airway").none(), nb::arg("zone"),
             nb::arg("diesel"), nb::arg("config"), nb::arg("blasting_agents") = false,
             "Air velocity [m/s] against the minimum and maximum of the standard [m/min].")
        .def_static("heat", &ComplianceCalculator::heat,
             nb::arg("input"), nb::arg("config"),
             "Heat stress: WBGT limit, or stay time by effective temperature (Colombia).")
        .def_static("gas_exposure", &ComplianceCalculator::gas_exposure,
             nb::arg("measurement"), nb::arg("config"),
             "Gas exposure against the table of the standard: TWA corrected for the shift, "
             "STEL, ceiling, excursions and the oxygen range.");

    nb::class_<GasExposureMeasurement>(m, "GasExposureMeasurement",
        "Exposure to one gas, in the unit of its table: ppm; % for O2, and for CH4 where "
        "the table of the standard is in % (Chile, Colombia). Under a coal preset CH4 "
        "goes to the methane topic.")
        .def(nb::init<>())
        .def_rw("gas", &GasExposureMeasurement::gas)
        .def_rw("twa", &GasExposureMeasurement::twa, "Time-weighted average of the shift")
        .def_rw("stel", &GasExposureMeasurement::stel, "15 min average")
        .def_rw("peak", &GasExposureMeasurement::peak,
                "Highest reading (ceiling, excursions; maximum oxygen)")
        .def_rw("lowest", &GasExposureMeasurement::lowest, "Lowest reading (O2 only)")
        .def_rw("hours_day", &GasExposureMeasurement::hours_day)
        .def_rw("hours_week", &GasExposureMeasurement::hours_week)
        .def_rw("excursions_per_day", &GasExposureMeasurement::excursions_per_day,
                "Excursions above the TWA in the shift")
        .def_rw("min_gap_min", &GasExposureMeasurement::min_gap_min,
                "Shortest interval between excursions [min]");

    nb::class_<DustMeasurement>(m, "DustMeasurement", "Dust measured [mg/m3] and its shift.")
        .def(nb::init<>())
        .def_rw("inhalable_mgm3", &DustMeasurement::inhalable_mgm3)
        .def_rw("respirable_mgm3", &DustMeasurement::respirable_mgm3)
        .def_rw("silica_mgm3", &DustMeasurement::silica_mgm3)
        .def_rw("total_mgm3", &DustMeasurement::total_mgm3,
                "Chile only: total non-specified dust (DS 594, Art. 66)")
        .def_rw("hours_day", &DustMeasurement::hours_day)
        .def_rw("hours_week", &DustMeasurement::hours_week)
        .def_rw("altitude_masl", &DustMeasurement::altitude_masl,
                "Chile only: Fa above 1000 masl (DS 594, Art. 63)")
        .def_rw("anthracite", &DustMeasurement::anthracite,
                "Anthracite coal. peru-coal and mexico-coal: 0.4 mg/m3 instead of 0.9 "
                "(bituminous); chile-coal: not regulated (DS 594, Art. 66 lists only "
                "bituminous coal, 1.7 mg/m3); colombia-coal refers to the ACGIH. Under "
                "peru, mexico or chile it changes nothing and the respirable row says so")
        .def_rw("silica_type", &DustMeasurement::silica_type,
                "Form of the crystalline silica (SilicaType, default Quartz)");

    nb::enum_<CoalCategory>(m, "CoalCategory",
        "Category of an underground coal mine by its methane (Decreto 1886 de 2015, Art. 58).")
        .value("I", CoalCategory::I, "Non-gassy mines or faces: methane does not reach 0%")
        .value("II", CoalCategory::II, "Weakly gassy mines or faces: methane 0.3% or less")
        .value("III", CoalCategory::III, "Strongly gassy mines or faces: methane above 0.3%");

    nb::enum_<SilicaType>(m, "SilicaType", "Form of the respirable crystalline silica.")
        .value("Quartz", SilicaType::Quartz)
        .value("Cristobalite", SilicaType::Cristobalite)
        .value("Tridymite", SilicaType::Tridymite)
        .value("Tripoli", SilicaType::Tripoli);

    nb::class_<HeatInput>(m, "HeatInput", "Heat stress measurement.")
        .def(nb::init<>())
        .def_rw("wet_bulb_c", &HeatInput::wet_bulb_c)
        .def_rw("globe_c", &HeatInput::globe_c)
        .def_rw("dry_bulb_c", &HeatInput::dry_bulb_c)
        .def_rw("air_velocity_ms", &HeatInput::air_velocity_ms)
        .def_rw("metabolic_kcalh", &HeatInput::metabolic_kcalh,
                "Chile only: sets the workload when workload is not given")
        .def_rw("exposure_hours", &HeatInput::exposure_hours,
                "Colombia only: stay time [h]")
        .def_rw("solar", &HeatInput::solar)
        .def_rw("workload", &HeatInput::workload)
        .def_rw("work_fraction", &HeatInput::work_fraction);

    nb::class_<ExhaustMeasurement>(m, "ExhaustMeasurement", "Gases in the diesel exhaust [ppm].")
        .def(nb::init<>())
        .def_rw("co_ppm", &ExhaustMeasurement::co_ppm)
        .def_rw("no2_ppm", &ExhaustMeasurement::no2_ppm)
        .def_rw("nox_ppm", &ExhaustMeasurement::nox_ppm)
        .def_rw("so2_ppm", &ExhaustMeasurement::so2_ppm)
        .def_rw("aldehydes_ppm", &ExhaustMeasurement::aldehydes_ppm);

    nb::class_<AmbientDieselMeasurement>(m, "AmbientDieselMeasurement",
        "Diesel gases in the workplace [ppm].")
        .def(nb::init<>())
        .def_rw("co_ppm", &AmbientDieselMeasurement::co_ppm)
        .def_rw("nox_ppm", &AmbientDieselMeasurement::nox_ppm)
        .def_rw("no2_ppm", &AmbientDieselMeasurement::no2_ppm)
        .def_rw("formaldehyde_ppm", &AmbientDieselMeasurement::formaldehyde_ppm);

    nb::enum_<WorkingKind>(m, "WorkingKind", "Kind of working for the duct distance.")
        .value("Development", WorkingKind::Development)
        .value("Preparation", WorkingKind::Preparation)
        .value("Stope", WorkingKind::Stope);

    nb::class_<AuxVentilationInput>(m, "AuxVentilationInput", "Auxiliary ventilation of a working.")
        .def(nb::init<>())
        .def_rw("single_access", &AuxVentilationInput::single_access,
                "Single-access working (blind face)")
        .def_rw("advance_m", &AuxVentilationInput::advance_m, "Advance of the working [m]")
        .def_rw("has_auxiliary_fan", &AuxVentilationInput::has_auxiliary_fan)
        .def_rw("duct_to_face_m", &AuxVentilationInput::duct_to_face_m,
                "End of the duct to the face [m]")
        .def_rw("working", &AuxVentilationInput::working)
        .def_rw("emergency_pipe_to_face_m", &AuxVentilationInput::emergency_pipe_to_face_m,
                "Emergency pipe to the face [m] (Mexico)");

    m.def("altitude_factor_chile", &altitude_factor_chile, nb::arg("pressure_mmhg"),
          "Fa of DS 594, Art. 63: local barometric pressure [mm Hg] / 760,\n"
          "rounded to two decimals.");

    m.def("gas_limits", &gas_limits, nb::arg("standard"),
          nb::rv_policy::reference,
          "Full LMP table of the given standard.\n"
          "Raises ValueError if the standard has no table implemented.");

    m.def("lmp_for", &lmp_for, nb::arg("standard"), nb::arg("gas"),
          nb::rv_policy::reference,
          "LMP of a gas under a standard.\n"
          "Raises ValueError if the gas is not regulated by that standard\n"
          "(a silent default value is never returned).");

    // ========================================================================
    // RegulatoryConfig
    // ========================================================================
    nb::class_<RegulatoryConfig>(m, "RegulatoryConfig",
        "Immutable regulatory configuration for ventilation calculations.\n"
        "DS 024-2016-EM / DS 023-2017-EM (Peru), DS 132 (Chile),\n"
        "Decreto 1886 de 2015 (Colombia) or NOM-023-STPS-2012 (Mexico).")
        // A value left out takes the preset of `standard`, not the Peruvian one.
        .def("__init__", [](RegulatoryConfig* self, RegulatoryStandard standard,
                std::optional<double> a0,
                std::optional<double> a1,
                std::optional<double> a2,
                std::optional<double> a3,
                std::optional<double> a4,
                std::optional<double> a5,
                std::optional<double> a6,
                std::optional<double> a7,
                std::optional<double> a8,
                std::optional<double> a9,
                std::optional<double> a10) {
                const RegulatoryConfig p = RegulatoryConfig::for_standard(standard);
                new (self) RegulatoryConfig(standard,
                    a0.value_or(p.min_flow_per_person()),
                    a1.value_or(p.altitude_threshold_1()),
                    a2.value_or(p.flow_above_threshold_1()),
                    a3.value_or(p.altitude_threshold_2()),
                    a4.value_or(p.flow_above_threshold_2()),
                    a5.value_or(p.altitude_threshold_3()),
                    a6.value_or(p.flow_above_threshold_3()),
                    a7.value_or(p.diesel_hp_factor()),
                    a8.value_or(p.max_dilution_time()),
                    a9.value_or(p.default_gas_volume_per_kg()),
                    a10.value_or(p.default_leakage_factor()));
             },
             nb::arg("standard") = RegulatoryStandard::DS024_Peru,
             nb::arg("min_flow_per_person_m3min") = nb::none(),
             nb::arg("altitude_threshold_1_masl") = nb::none(),
             nb::arg("flow_per_person_above_t1") = nb::none(),
             nb::arg("altitude_threshold_2_masl") = nb::none(),
             nb::arg("flow_per_person_above_t2") = nb::none(),
             nb::arg("altitude_threshold_3_masl") = nb::none(),
             nb::arg("flow_per_person_above_t3") = nb::none(),
             nb::arg("diesel_hp_factor_m3min") = nb::none(),
             nb::arg("max_dilution_time_min") = nb::none(),
             nb::arg("default_gas_volume_per_kg_m3") = nb::none(),
             nb::arg("default_leakage_factor") = nb::none())
        .def_static("peru", &RegulatoryConfig::peru,
             "Official Peruvian preset - DS 024-2016-EM / DS 023-2017-EM.\n"
             "Exactly equivalent to the constructor defaults (Art. 247).")
        .def_static("chile", &RegulatoryConfig::chile,
             "Official Chilean preset - DS 132, Reglamento de Seguridad Minera.\n"
             "3.0 m3/min per person (Art. 138, no altitude step) and\n"
             "2.83 m3/min per effective brake HP (Art. 132).")
        .def_static("chile_small_mining", &RegulatoryConfig::chile_small_mining,
             "Chilean preset for mining operations up to 5000 t/month - DS 132, Título XV.\n"
             "Same as chile() except 3.0 m3/min per HP (Art. 627).")
        .def_static("colombia", &RegulatoryConfig::colombia,
             "Official Colombian preset - Decreto 1886 de 2015.\n"
             "3.0 m3/min per worker up to 1500 m a.s.l. and 6.0 from 1500 m a.s.l.\n"
             "upward (Art. 54, nums. 1 and 2); 6.0 m3/min per HP with CO in\n"
             "the exhaust <= 0.12% (Art. 54, par. 2, num. 1). Num. 2 allows\n"
             "4.0 m3/min per HP if CO in the exhaust is <= 0.08%.")
        .def_static("peru_coal", &RegulatoryConfig::peru_coal,
             "Peruvian preset for coal mines - DS 024-2016-EM, Art. 258 a).\n"
             "4.5 m3/min per person up to 1500 m a.s.l., scaled by the Art. 247\n"
             "percentages (6.3 / 7.65 / 9.0); doubled in gassy zones (Art. 259 a).")
        .def_static("colombia_coal", &RegulatoryConfig::colombia_coal,
             "Colombian preset for coal mines - Decreto 1886 de 2015.\n"
             "Art. 54 airflows plus the coal rules: Art. 56 velocities, Art. 53\n"
             "methane and the diesel factor by exhaust CO (Art. 54 par. 2).")
        .def_static("chile_coal", &RegulatoryConfig::chile_coal,
             "Chilean preset for coal mines - DS 132, Título V.\n"
             "Same airflows and velocities as chile(): Título V sets none of its own\n"
             "(Art. 266); adds the coal methane rules (Arts. 274, 279 and 285).")
        .def_static("mexico_coal", &RegulatoryConfig::mexico_coal,
             "Mexican preset for coal mines - NOM-032-STPS-2008.\n"
             "3 m3/min per worker and 6 m3/min per brake HP (numeral 8.1.10.1 a),\n"
             "velocity 0.5 to 8.0 m/s (8.1.10.2).")
        .def_static("mexico", &RegulatoryConfig::mexico,
             "Official Mexican preset - NOM-023-STPS-2012 (underground mines\n"
             "other than coal). 1.50 m3/min per worker, no altitude\n"
             "step (numeral 8.4.4 a) 1) and 2.13 m3/min per diesel\n"
             "horsepower (numeral 8.4.4 a) 2).")
        .def_static("for_standard", &RegulatoryConfig::for_standard,
             nb::arg("standard"),
             "Builds the official preset of the given standard.\n"
             "Raises ValueError if the standard has no preset implemented.")
        .def_prop_ro("standard", &RegulatoryConfig::standard,
             "Active regulatory standard (RegulatoryStandard).")
        .def_prop_ro("min_flow_per_person", &RegulatoryConfig::min_flow_per_person,
             "Minimum airflow per person [m3/min] (DS 024-2016-EM, Art. 247: "
             "3.0 up to 1500 m a.s.l.; DS 132 Chile, Art. 138: 3.0 with no step).")
        .def_prop_ro("altitude_threshold_1", &RegulatoryConfig::altitude_threshold_1,
             "Altitude threshold, step 1 [m a.s.l.] (Art. 247).")
        .def_prop_ro("flow_above_threshold_1", &RegulatoryConfig::flow_above_threshold_1,
             "Airflow per person above threshold 1 [m3/min] (Art. 247).")
        .def_prop_ro("altitude_threshold_2", &RegulatoryConfig::altitude_threshold_2,
             "Altitude threshold, step 2 [m a.s.l.] (Art. 247).")
        .def_prop_ro("flow_above_threshold_2", &RegulatoryConfig::flow_above_threshold_2,
             "Airflow per person above threshold 2 [m3/min] (Art. 247).")
        .def_prop_ro("altitude_threshold_3", &RegulatoryConfig::altitude_threshold_3,
             "Altitude threshold, step 3 [m a.s.l.] (Art. 247).")
        .def_prop_ro("flow_above_threshold_3", &RegulatoryConfig::flow_above_threshold_3,
             "Airflow per person above threshold 3 [m3/min] (Art. 247: 6.0).")
        .def_prop_ro("small_mining", &RegulatoryConfig::small_mining,
                     "Chilean small-scale mining regime (DS 132, Título XV)")
        .def_prop_ro("coal", &RegulatoryConfig::coal,
                     "Coal mine preset (peru_coal, chile_coal, colombia_coal, mexico_coal)")
        .def_prop_ro("diesel_hp_factor", &RegulatoryConfig::diesel_hp_factor,
             "HP x m3/min factor for diesel equipment (DS 024-2016-EM, Art. 252 lit. e: "
             "3.0; DS 132 Chile, Art. 132: 2.83 per effective brake HP).")
        .def_prop_ro("max_dilution_time", &RegulatoryConfig::max_dilution_time,
             "Configured cap on the blasting gas dilution time [min]\n"
             "(engineering criterion: no implemented standard sets it).")
        .def_prop_ro("default_gas_volume_per_kg", &RegulatoryConfig::default_gas_volume_per_kg,
             "Default gas volume per kg of explosive [m3/kg].")
        .def_prop_ro("default_leakage_factor", &RegulatoryConfig::default_leakage_factor,
             "Default leakage factor (fraction, e.g. 0.15 = 15%).")
        .def_prop_ro("standard_name", &RegulatoryConfig::standard_name,
             "Regulatory reference as readable text (standard + country).");

    // ========================================================================
    // VentilationInput
    // ========================================================================
    nb::class_<VentilationInput>(m, "VentilationInput",
        "Input parameters for the full calculation of a face/zone.")
        .def(nb::init<>())
        .def_rw("zone_type", &VentilationInput::zone_type,
                "Zone type (ZoneType)")
        .def_rw("atmospheric", &VentilationInput::atmospheric,
                "Atmospheric parameters (AtmosphericParams)")
        .def_rw("face_area_m2", &VentilationInput::face_area_m2,
                "Cross-sectional area of the working [m2]; 0 = not given\n"
                "(no minimum-velocity airflow)")
        .def_rw("altitude_correction", &VentilationInput::altitude_correction,
                "Correct the airflow per person and per HP of the standard by\n"
                "air density at altitude (default False: no standard asks for it)")
        .def_rw("face_length_m", &VentilationInput::face_length_m,
                "Length of the working [m]")
        .def_rw("personnel", &VentilationInput::personnel,
                "Personnel parameters (PersonnelParams)")
        .def_rw("diesel_fleet", &VentilationInput::diesel_fleet,
                "Diesel equipment fleet (DieselFleet)")
        .def_rw("coal_mine", &VentilationInput::coal_mine,
                "Coal mine under a general standard: only changes the maximum in\n"
                "stopes under Decreto 1886 (Art. 56 par. 2: 4.5 m/s) and the result\n"
                "says which coal standard to use (peru-coal, chile-coal, colombia-coal,\n"
                "mexico-coal)")
        .def_rw("ch4_percent", &VentilationInput::ch4_percent,
                "Methane measured in the working [% vol]: with peru-coal, above 0.5%\n"
                "the zone is gassy and the airflow per person doubles (Art. 259 a);\n"
                "with colombia-coal and mexico-coal, above 1.0%, and with chile-coal\n"
                "above 2% (DS 132, Art. 274), it only warns")
        .def_rw("diesel_exhaust_co_ppm", &VentilationInput::diesel_exhaust_co_ppm,
                "CO in the diesel exhaust [ppm]: with colombia and colombia-coal it\n"
                "sets the factor per HP (Decreto 1886 de 2015, Art. 54 par. 2: 4 if\n"
                "<= 800 ppm, 6 if <= 1200 ppm); ignored with other standards")
        .def_rw("coal_airway", &VentilationInput::coal_airway,
                "Coal airway for the minimum velocity of Decreto 1886 de 2015, Art. 56")
        .def_rw("simultaneity_factor", &VentilationInput::simultaneity_factor,
                "Simultaneity factor [0-1], default 1.0. No standard provides\n"
                "for it: with < 1.0 Q_Eq falls below the standard and a warning is raised")
        .def_rw("production_t_per_shift", &VentilationInput::production_t_per_shift,
                "T in Q_Ma = T x u: production [wet metric t per shift]\n"
                "(DS 024-2016-EM, Anexo 38 lit. b; Peruvian whole-mine total)")
        .def_rw("timber_consumption_pct", &VentilationInput::timber_consumption_pct,
                "Timber consumption [% of production] that sets u in Q_Ma")
        .def_rw("hot_levels", &VentilationInput::hot_levels,
                "N in Q_Te = Vm x A x N: levels with dry-bulb temperature > 23 C\n"
                "(DS 024-2016-EM, Anexo 38 lit. c; A = face_area_m2, Vm = 30)")
        .def_rw("blasting_params", &VentilationInput::blasting_params,
                "Blasting parameters (BlastingParams)")
        .def_rw("dust_params", &VentilationInput::dust_params,
                "Dust dilution parameters (DustParams)")
        .def_rw("thermal_params", &VentilationInput::thermal_params,
                "Heat load parameters (ThermalParams)")
        .def_rw("duct_params", &VentilationInput::duct_params,
                "Duct parameters (DuctParams)")
        .def_rw("leakage_factor", &VentilationInput::leakage_factor,
                "Simple leakage factor (if duct_params is not used)")
        .def_rw("safety_factor", &VentilationInput::safety_factor,
                "Additional safety factor (>= 1.0)")
        .def_rw("notes", &VentilationInput::notes,
                "Engineer's notes")
        // Backwards compatibility
        .def_rw("num_workers", &VentilationInput::num_workers,
                "(Deprecated) Use personnel.num_workers")
        .def_rw("altitude_masl", &VentilationInput::altitude_masl,
                "(Deprecated) Use atmospheric.altitude_masl");

    // ========================================================================
    // VentilationGovernor (API principal)
    // ========================================================================
    nb::class_<VentilationGovernor>(m, "VentilationGovernor",
        "Airflow demand calculation engine.\n\n"
        "Main VentPy API. Usage example:\n\n"
        "    config = ventpy.RegulatoryConfig()\n"
        "    governor = ventpy.VentilationGovernor(config)\n"
        "    input = ventpy.VentilationInput()\n"
        "    input.num_workers = 15\n"
        "    input.altitude_masl = 4200.0\n"
        "    result = governor.calculate_total_demand(input)\n"
        "    print(f'Q_total = {result.q_total_m3min} m3/min')\n")
        .def(nb::init<const RegulatoryConfig&>(),
             nb::arg("config"),
             "Builds the Governor from a regulatory configuration.")
        .def("calculate_total_demand",
             &VentilationGovernor::calculateTotalDemand,
             nb::arg("input"),
             "Calculates the total airflow demand for a zone.\n"
             "Returns a VentilationDemandResult with a full breakdown.")
        .def_prop_ro("config", &VentilationGovernor::config,
             "Current regulatory configuration (read-only).");

    // ========================================================================
    // Cobertura / deficit (analisis medido vs requerido - Art. 252 f/g)
    // ========================================================================
    nb::class_<AirflowStation>(m, "AirflowStation",
        "Measuring station of a ventilation survey.\n"
        "The station airflow is calculated as Q = area x velocity x 60.")
        .def(nb::init<>())
        .def_rw("station_id", &AirflowStation::station_id,
                "Station identifier")
        .def_rw("area_m2", &AirflowStation::area_m2,
                "Cross-sectional area of the working at the station [m2] (> 0)")
        .def_rw("velocity_mps", &AirflowStation::velocity_mps,
                "Average measured velocity [m/s] (>= 0; 0 = no flow)")
        .def("__repr__", [](const AirflowStation& s) {
            return "AirflowStation('" + s.station_id + "', area=" +
                   std::to_string(s.area_m2) + " m2, v=" +
                   std::to_string(s.velocity_mps) + " m/s)";
        });

    nb::class_<ZoneMeasurement>(m, "ZoneMeasurement",
        "Airflow measurement of a zone: exactly ONE source.\n"
        "Either the airflow already measured (q_measured_m3min), or the list of\n"
        "stations (PARALLEL intakes of the zone: their airflows are added;\n"
        "if the same working was measured several times, average before entering).")
        .def(nb::init<>())
        .def_rw("zone_name", &ZoneMeasurement::zone_name,
                "Zone name")
        .def_rw("q_measured_m3min", &ZoneMeasurement::q_measured_m3min,
                "Airflow already measured [m3/min] (direct source)")
        .def_rw("stations", &ZoneMeasurement::stations,
                "Measuring stations (alternative source)");

    nb::class_<CoverageParams>(m, "CoverageParams",
        "Thresholds of the coverage analysis.\n"
        "warning_margin and overventilation_factor are engineering criteria\n"
        "(not regulatory). Velocity limits at 0 = those of the configured\n"
        "standard; a positive value can only tighten them\n"
        "(see CoverageCalculator.velocity_limits).")
        .def(nb::init<>())
        .def_rw("warning_margin", &CoverageParams::warning_margin,
                "Warn if coverage < 1+margin (engineering)")
        .def_rw("overventilation_factor", &CoverageParams::overventilation_factor,
                "Warn if coverage > factor (engineering)")
        .def_rw("min_velocity_mpm", &CoverageParams::min_velocity_mpm,
                "Minimum velocity [m/min]; 0 = that of the standard")
        .def_rw("max_velocity_mpm", &CoverageParams::max_velocity_mpm,
                "Maximum velocity [m/min]; 0 = that of the standard")
        .def_rw("anfo_or_blasting_agents", &CoverageParams::anfo_or_blasting_agents,
                "Peru, DS 024-2016-EM, Art. 248: with ANFO the minimum is 25 m/min");

    nb::class_<ZoneSurvey>(m, "ZoneSurvey",
        "Survey zone: demand (Governor input) + measurement.\n"
        "input.zone_type must NOT be GeneralMine: the whole-mine total is calculated\n"
        "by the analysis itself (avoids double counting).\n"
        "The zone_name of the ZoneSurvey is the one used in the report; the one in\n"
        "measurement.zone_name is ignored in the analyze_survey path.")
        .def(nb::init<>())
        .def_rw("zone_name", &ZoneSurvey::zone_name,
                "Zone name (the one used in the report)")
        .def_rw("input", &ZoneSurvey::input,
                "Demand input (VentilationInput)")
        .def_rw("measurement", &ZoneSurvey::measurement,
                "Field measurement (ZoneMeasurement)");

    nb::class_<StationResult>(m, "StationResult",
        "Result of a measuring station (auditable).")
        .def_ro("station_id", &StationResult::station_id,
                "Station identifier")
        .def_ro("area_m2", &StationResult::area_m2,
                "Measured cross-sectional area [m2]")
        .def_ro("velocity_mps", &StationResult::velocity_mps,
                "Measured velocity [m/s]")
        .def_ro("velocity_mpm", &StationResult::velocity_mpm,
                "Measured velocity [m/min] (= velocity_mps x 60)")
        .def_ro("q_station_m3min", &StationResult::q_station_m3min,
                "Station airflow [m3/min] (= area x velocity_mps x 60, raw)")
        .def_ro("velocity_ok", &StationResult::velocity_ok,
                "Whether it is within the effective limits of the standard")
        .def_ro("warning", &StationResult::warning,
                "Station warning (empty if velocity_ok)");

    nb::class_<ZoneCoverageResult>(m, "ZoneCoverageResult",
        "Coverage of a zone: required vs measured (auditable).")
        .def_ro("zone_name", &ZoneCoverageResult::zone_name,
                "Zone name")
        .def_ro("q_required_m3min", &ZoneCoverageResult::q_required_m3min,
                "Required airflow [m3/min] (from the Governor, leakage and safety factor included)")
        .def_ro("q_measured_m3min", &ZoneCoverageResult::q_measured_m3min,
                "Measured airflow [m3/min] (direct or sum of stations, raw)")
        .def_ro("coverage_ratio", &ZoneCoverageResult::coverage_ratio,
                "Measured/required ratio, raw (diagnostic)")
        .def_ro("deficit_m3min", &ZoneCoverageResult::deficit_m3min,
                "safety_ceil(required - measured) if there is a deficit; 0 otherwise")
        .def_ro("compliant", &ZoneCoverageResult::compliant,
                "Whether the measured airflow >= required and every station is within the velocity limits")
        .def_ro("velocity_ok", &ZoneCoverageResult::velocity_ok,
                "Whether every station is within the velocity limits (true for a direct measurement)")
        .def_ro("near_deficit_warning", &ZoneCoverageResult::near_deficit_warning,
                "Whether it complies but coverage is below the margin")
        .def_ro("overventilated", &ZoneCoverageResult::overventilated,
                "Whether coverage exceeds the overventilation factor")
        .def_ro("stations", &ZoneCoverageResult::stations,
                "Breakdown by station (empty if the measurement was direct)")
        .def_ro("demand", &ZoneCoverageResult::demand,
                "Full Governor breakdown (only via analyze_survey)")
        .def_ro("regulation_ref", &ZoneCoverageResult::regulation_ref,
                "Regulatory reference applied");

    nb::class_<MineCoverageResult>(m, "MineCoverageResult",
        "Coverage balance of the whole mine (auditable).")
        .def_ro("zones", &MineCoverageResult::zones,
                "Coverage breakdown by zone")
        .def_ro("q_required_total_m3min", &MineCoverageResult::q_required_total_m3min,
                "Total required airflow [m3/min]")
        .def_ro("q_measured_total_m3min", &MineCoverageResult::q_measured_total_m3min,
                "Total measured airflow [m3/min]")
        .def_ro("coverage_ratio", &MineCoverageResult::coverage_ratio,
                "Overall measured/required ratio, raw")
        .def_ro("deficit_total_m3min", &MineCoverageResult::deficit_total_m3min,
                "safety_ceil(sum required - sum measured) if positive")
        .def_ro("velocity_min_mpm", &MineCoverageResult::velocity_min_mpm,
                "Minimum velocity the stations were judged against [m/min]")
        .def_ro("velocity_max_mpm", &MineCoverageResult::velocity_max_mpm,
                "Maximum velocity the stations were judged against [m/min]; inf if none")
        .def_ro("global_compliant", &MineCoverageResult::global_compliant,
                "Whether the measured sum >= the required sum (Art. 252.f)")
        .def_ro("all_zones_compliant", &MineCoverageResult::all_zones_compliant,
                "Whether no zone is in deficit (Art. 252.g)")
        .def_ro("compliant", &MineCoverageResult::compliant,
                "Whether both criteria are met (strict)")
        .def_ro("warnings", &MineCoverageResult::warnings,
                "Warnings raised during the balance")
        .def_ro("regulation_ref", &MineCoverageResult::regulation_ref,
                "Regulatory reference applied");

    nb::class_<CoverageCalculator>(m, "CoverageCalculator",
        "Deficit/coverage calculator: measured vs required airflow.\n"
        "DS 024-2016-EM (amended by DS 023-2017-EM), Art. 252.")
        .def_static("compare_zone", &CoverageCalculator::compare_zone,
             nb::arg("q_required_m3min"), nb::arg("measurement"),
             nb::arg("params") = CoverageParams{},
             nb::arg("config") = RegulatoryConfig::peru(),
             nb::arg("diesel") = true, nb::arg("coal_stope") = false,
             nb::arg("coal_airway") = nb::none(),
             "Pure level: compares an already calculated requirement against the measurement.\n"
             "config sets the standard of the citation issued (by default, the Peruvian\n"
             "preset). diesel: diesel machinery operates in the zone (the minimum of\n"
             "NOM-023-STPS-2012 applies); coal_stope: a coal stope (270 m/min maximum of\n"
             "Decreto 1886 de 2015). Raises ValueError if the measurement does not have exactly\n"
             "one source, or on any out-of-domain data.")
        .def_static("analyze_survey", &CoverageCalculator::analyze_survey,
             nb::arg("zones"), nb::arg("config"),
             nb::arg("params") = CoverageParams{},
             "Orchestrator: runs the Governor per zone and aggregates the balance.\n"
             "Strict compliance (safety-first): compliant requires overall\n"
             "coverage (Art. 252.f) AND every zone covered (Art. 252.g).\n"
             "Raises ValueError if the survey is empty, there are duplicate zone\n"
             "names or any zone is GeneralMine.")
        .def_static("velocity_limits", &CoverageCalculator::velocity_limits,
             nb::arg("params") = CoverageParams{},
             nb::arg("config") = RegulatoryConfig::peru(),
             nb::arg("diesel") = true, nb::arg("coal_stope") = false,
             nb::arg("coal_airway") = nb::none(),
             "Effective velocity limits [m/min]: (minimum, maximum).\n"
             "They start from the standard in config; params only tightens them. With no\n"
             "maximum in the standard or in params, the maximum is inf.");

    // ========================================================================
    // Tendencia (aforos periódicos): recta con intervalo de predicción
    // ========================================================================
    nb::class_<TrendPrediction>(m, "TrendPrediction",
        "Fitted line at x with the prediction interval of a new observation.")
        .def_ro("x", &TrendPrediction::x, "Where the line is evaluated")
        .def_ro("fit", &TrendPrediction::fit, "Value of the fitted line")
        .def_ro("low", &TrendPrediction::low, "Lower limit of the prediction interval")
        .def_ro("high", &TrendPrediction::high, "Upper limit of the prediction interval");

    nb::class_<LinearTrend>(m, "LinearTrend",
        "Least-squares line y = intercept + slope * x (auditable).")
        .def_ro("n", &LinearTrend::n, "Number of points")
        .def_ro("slope", &LinearTrend::slope, "Slope [y per unit of x]")
        .def_ro("intercept", &LinearTrend::intercept, "Value of the line at x = 0")
        .def_ro("r_squared", &LinearTrend::r_squared, "Coefficient of determination")
        .def_ro("residual_std", &LinearTrend::residual_std, "s = sqrt(SSE / (n - 2))")
        .def_ro("confidence", &LinearTrend::confidence, "Level of the prediction interval")
        .def_ro("t_critical", &LinearTrend::t_critical, "Student t(1 - alpha/2, n - 2)")
        .def_ro("x_mean", &LinearTrend::x_mean, "Mean of x")
        .def_ro("sxx", &LinearTrend::sxx, "Sum of squares of x about its mean")
        .def("predict", &LinearTrend::predict, nb::arg("x"),
             "Fitted line and prediction interval of a new observation at x:\n"
             "fit +/- t * s * sqrt(1 + 1/n + (x - x_mean)^2 / sxx).")
        .def("crossing", &LinearTrend::crossing, nb::arg("level"),
             "x where the line equals level; None if the line is flat.");

    nb::class_<TrendCalculator>(m, "TrendCalculator",
        "Least-squares trend of a magnitude measured over time (engineering criterion:\n"
        "no standard requires this projection).")
        .def_static("fit", &TrendCalculator::fit, nb::arg("x"), nb::arg("y"),
             nb::arg("confidence") = 0.95,
             "Fits y = a + b x. confidence is the level of the prediction interval, in\n"
             "[0.5, 1). Raises ValueError with fewer than 3 points, different lengths,\n"
             "non-finite values or every x the same.");

    m.def("student_t_quantile", &student_t_quantile, nb::arg("p"), nb::arg("dof"),
          "Quantile of the Student t distribution: t with P(T <= t) = p, for 0.5 <= p < 1.");

    // ========================================================================
    // Red de ventilacion: enums de Atkinson
    // ========================================================================
    nb::enum_<AirwayLining>(m, "AirwayLining",
        "Airway/lining type for the Atkinson friction factor.\n"
        "McPherson (2009), Ch. 5, Table 5.1 (p. 5-6).")
        .value("SmoothLined", AirwayLining::SmoothLined,
               "Smooth concrete (rectangular) - k=0.004")
        .value("Shotcrete", AirwayLining::Shotcrete,
               "Shotcrete (rectangular) - k=0.0055")
        .value("UnlinedMinorIrreg", AirwayLining::UnlinedMinorIrreg,
               "Unlined, minor irregularities - k=0.009")
        .value("UnlinedTypical", AirwayLining::UnlinedTypical,
               "Unlined, typical conditions - k=0.012")
        .value("UnlinedRough", AirwayLining::UnlinedRough,
               "Unlined, rough/irregular - k=0.016")
        .value("ArchedDriftBolted", AirwayLining::ArchedDriftBolted,
               "Arched drift, rock bolts and mesh (metal mines) - k=0.010")
        .value("ArchedRampBolted", AirwayLining::ArchedRampBolted,
               "Arched ramp, rock bolts and mesh (metal mines) - k=0.014")
        .value("TimberedCribbed", AirwayLining::TimberedCribbed,
               "Timbered/cribbed (coal mines) - k=0.14 (conservative end of the range)")
        .value("DuctFabricCollapsible", AirwayLining::DuctFabricCollapsible,
               "Collapsible fabric duct (forcing) - k=0.0037, new duct")
        .value("DuctFlexibleSpiral", AirwayLining::DuctFlexibleSpiral,
               "Flexible duct with stretched spiral - k=0.011, new duct")
        .value("DuctFiberglass", AirwayLining::DuctFiberglass,
               "Fiberglass duct - k=0.0024, new duct")
        .value("DuctSteelSpiral", AirwayLining::DuctSteelSpiral,
               "Spiral galvanized steel duct - k=0.0021, new duct")
        .value("Manual", AirwayLining::Manual,
               "k provided by the user (atkinson_k required > 0)");

    nb::enum_<SingularityType>(m, "SingularityType",
        "Type of shock-loss singularity in a branch.\n"
        "McPherson (2009), Appendix A5 (p. 5-26 to 5-38).")
        .value("Bend90", SingularityType::Bend90,
               "90 degree bend - manual-only v1 (McPherson only publishes charts)")
        .value("Bend45", SingularityType::Bend45,
               "45 degree bend - manual-only v1 (angle correction by chart)")
        .value("Entrance", SingularityType::Entrance,
               "Entry - X=0.5 exact (App. A5.2(b), A1 -> infinity)")
        .value("Exit", SingularityType::Exit,
               "Exit - X=1.0 exact (App. A5.2(a), A2 -> infinity)")
        .value("Expansion", SingularityType::Expansion,
               "Abrupt expansion - X by formula (App. A5.2(a))")
        .value("Contraction", SingularityType::Contraction,
               "Abrupt contraction - X by formula (App. A5.2(b))")
        .value("Junction", SingularityType::Junction,
               "Junction: manual-only (the formula requires network velocities)")
        .value("Manual", SingularityType::Manual,
               "X provided by the user (shock_factor_x required > 0)");

    // ========================================================================
    // Red de ventilacion: structs de entrada
    // ========================================================================
    nb::class_<AirwaySingularity>(m, "AirwaySingularity",
        "Shock-loss singularity of a branch (McPherson Appendix A5).")
        .def(nb::init<>())
        .def_rw("type", &AirwaySingularity::type,
                "Singularity type (SingularityType)")
        .def_rw("shock_factor_x", &AirwaySingularity::shock_factor_x,
                "Manual X (> 0 for Manual/Bend90/Bend45/Junction)")
        .def_rw("area_ratio", &AirwaySingularity::area_ratio,
                "Expansion: A1/A2; Contraction: A2/A1 (0 < r < 1)")
        .def_rw("description", &AirwaySingularity::description,
                "Free-text description of the singularity");

    nb::class_<AirwayParams>(m, "AirwayParams",
        "Geometric and lining parameters of a branch.\n"
        "Source of R (friction + shock) via AtkinsonCalculator.")
        .def(nb::init<>())
        .def_rw("airway_id", &AirwayParams::airway_id,
                "Branch identifier")
        .def_rw("length_m", &AirwayParams::length_m,
                "Branch length [m]")
        .def_rw("perimeter_m", &AirwayParams::perimeter_m,
                "Perimeter of the cross-section [m]")
        .def_rw("area_m2", &AirwayParams::area_m2,
                "Cross-sectional area of the branch [m2]")
        .def_rw("lining", &AirwayParams::lining,
                "Airway/lining type (AirwayLining)")
        .def_rw("atkinson_k", &AirwayParams::atkinson_k,
                "Manual k [kg/m3 at rho=1.2]; > 0 required if lining=Manual")
        .def_rw("singularities", &AirwayParams::singularities,
                "Shock-loss singularities of the branch");

    nb::class_<DuctSizingParams>(m, "DuctSizingParams",
        "Parameters for technical/economic duct sizing.")
        .def(nb::init<>())
        .def_rw("q_m3min", &DuctSizingParams::q_m3min,
                "Required airflow [m3/min]")
        .def_rw("length_m", &DuctSizingParams::length_m,
                "Duct length [m]")
        .def_rw("duct_lining", &DuctSizingParams::duct_lining,
                "Duct type (AirwayLining)")
        .def_rw("atkinson_k", &DuctSizingParams::atkinson_k,
                "Manual k [kg/m3], > 0 if duct_lining=Manual")
        .def_rw("singularities", &DuctSizingParams::singularities,
                "Shock-loss singularities")
        .def_rw("max_velocity_mps", &DuctSizingParams::max_velocity_mps,
                "Maximum velocity [m/s]; 0 = default 20")
        .def_rw("available_pressure_pa", &DuctSizingParams::available_pressure_pa,
                "Available pressure [Pa]; 0 = unrestricted")
        .def_rw("diameters_m", &DuctSizingParams::diameters_m,
                "Commercial diameters to evaluate [m]; empty = commercial default");

    nb::class_<EconomicParams>(m, "EconomicParams",
        "Economic parameters for duct optimization.")
        .def(nb::init<>())
        .def_rw("energy_cost_per_kwh", &EconomicParams::energy_cost_per_kwh,
                "Energy cost [USD/kWh]")
        .def_rw("duct_cost_per_m_per_m_diam", &EconomicParams::duct_cost_per_m_per_m_diam,
                "Linear duct cost [USD/(m*m_diam)]")
        .def_rw("operating_hours", &EconomicParams::operating_hours,
                "Annual operating hours [h/year]")
        .def_rw("fan_efficiency", &EconomicParams::fan_efficiency,
                "Fan efficiency (0, 1]");

    nb::class_<NetworkBranch>(m, "NetworkBranch",
        "Network branch. Resistance: exactly ONE source (XOR):\n"
        "airway (R calculated via AtkinsonCalculator) or r_manual.")
        .def(nb::init<>())
        .def_rw("branch_id", &NetworkBranch::branch_id,
                "Branch identifier")
        .def_rw("from_node", &NetworkBranch::from_node,
                "Start node")
        .def_rw("to_node", &NetworkBranch::to_node,
                "End node")
        .def_rw("airway", &NetworkBranch::airway,
                "Branch parameters for R via AtkinsonCalculator (optional)")
        .def_rw("r_manual", &NetworkBranch::r_manual,
                "Manual R [Ns2/m8]; > 0 if there is no airway")
        .def_rw("fan_pressure_pa", &NetworkBranch::fan_pressure_pa,
                "Fan pressure in the from->to direction [Pa] (>= 0)")
        .def_rw("q_initial_m3min", &NetworkBranch::q_initial_m3min,
                "Initial airflow [m3/min]; 0 = automatic estimate (chords only)");

    nb::class_<NetworkDefinition>(m, "NetworkDefinition",
        "Full network. The network is modeled CLOSED: the 'surface' node\n"
        "closes the intake/return circuit.")
        .def(nb::init<>())
        .def_rw("branches", &NetworkDefinition::branches,
                "Network branches");

    nb::class_<SolverParams>(m, "SolverParams",
        "Convergence parameters of the Hardy Cross solver (engineering values).")
        .def(nb::init<>())
        .def_rw("tolerance_m3min", &SolverParams::tolerance_m3min,
                "Mesh max|deltaQ| to converge [m3/min] (default 0.006)")
        .def_rw("max_iterations", &SolverParams::max_iterations,
                "Maximum iterations (default 1000)");

    nb::class_<FanCurvePoint>(m, "FanCurvePoint",
        "Point of the fan catalog curve.")
        .def(nb::init<>())
        .def_rw("q_m3min", &FanCurvePoint::q_m3min,
                "Airflow of the catalog point [m3/min]")
        .def_rw("pressure_pa", &FanCurvePoint::pressure_pa,
                "Fan total pressure [Pa] (>= 0)")
        .def_rw("efficiency", &FanCurvePoint::efficiency,
                "Fan total efficiency as a fraction (0, 1]; 0 = not given")
        .def_rw("power_kw", &FanCurvePoint::power_kw,
                "Shaft power [kW]; 0 = not given");

    nb::class_<FanCurve>(m, "FanCurve",
        "Manufacturer catalog curve. Points STRICTLY increasing\n"
        "in Q (at least 2). Referred to rated_density_kg_m3 (fan laws, eq. 10.28).")
        .def(nb::init<>())
        .def_rw("fan_id", &FanCurve::fan_id,
                "Fan identifier")
        .def_rw("points", &FanCurve::points,
                "Catalog points (FanCurvePoint)")
        .def_rw("rated_density_kg_m3", &FanCurve::rated_density_kg_m3,
                "Reference density of the curve [kg/m3] (default 1.2)")
        .def_rw("diameter_m", &FanCurve::diameter_m,
                "Catalog diameter [m]; 0 = not given")
        .def_rw("speed_rpm", &FanCurve::speed_rpm,
                "Catalog speed [rpm]; 0 = not given");

    nb::class_<FanOperatingParams>(m, "FanOperatingParams",
        "Parameters of the fan operating point.")
        .def(nb::init<>())
        .def_rw("stall_margin", &FanOperatingParams::stall_margin,
                "Q_op >= Q_peak*(1+margin) - engineering")
        .def_rw("under_relaxation", &FanOperatingParams::under_relaxation,
                "Damping of the fixed point (network mode) (0, 1]")
        .def_rw("max_iterations", &FanOperatingParams::max_iterations,
                "Fixed-point iterations (network mode)");

    nb::class_<FanDesignParams>(m, "FanDesignParams",
        "Parameters of the fan design by similarity.")
        .def(nb::init<>())
        .def_rw("design_fan_id", &FanDesignParams::design_fan_id,
                "Design curve; empty = the one with the highest efficiency")
        .def_rw("diameter_m", &FanDesignParams::diameter_m,
                "> 0: fixed diameter [m] (the design finds the speed)")
        .def_rw("speed_rpm", &FanDesignParams::speed_rpm,
                "> 0: fixed speed [rpm] (the design finds the diameter)")
        .def_rw("air_density_kg_m3", &FanDesignParams::air_density_kg_m3,
                "Air density of the duty pressure [kg/m3]; 0 = the catalog one")
        .def_rw("motors_kw", &FanDesignParams::motors_kw,
                "Available motor powers [kW]; empty = no motor selection");

    // ========================================================================
    // Red de ventilacion: structs de resultado (auditables)
    // ========================================================================
    nb::class_<FrictionFactorEntry>(m, "FrictionFactorEntry",
        "Entry of the Atkinson friction table (auditable, with citation).")
        .def_ro("lining", &FrictionFactorEntry::lining,
                "Airway/lining type (AirwayLining)")
        .def_ro("k", &FrictionFactorEntry::k,
                "[kg/m3] at rho = 1.2")
        .def_ro("biblio_ref", &FrictionFactorEntry::biblio_ref,
                "Exact bibliographic citation of the entry");

    nb::class_<ShockFactorEntry>(m, "ShockFactorEntry",
        "Informative entry of the shock loss factor table.")
        .def_ro("type", &ShockFactorEntry::type,
                "Singularity type (SingularityType)")
        .def_ro("x", &ShockFactorEntry::x,
                "Shock loss factor; None if it comes from a formula or is manual (see note)")
        .def_ro("biblio_ref", &ShockFactorEntry::biblio_ref,
                "Exact bibliographic citation of the entry")
        .def_ro("note", &ShockFactorEntry::note,
                "Note: applicable formula or manual-only");

    nb::class_<AirwayResistanceResult>(m, "AirwayResistanceResult",
        "Auditable result of branch resistance (Atkinson + shock).\n"
        "NO safety_ceil: raw R and deltaP (rounding them would distort the balance).")
        .def_ro("airway_id", &AirwayResistanceResult::airway_id,
                "Branch identifier")
        .def_ro("k_used", &AirwayResistanceResult::k_used,
                "k at standard density 1.2 kg/m3")
        .def_ro("k_corrected", &AirwayResistanceResult::k_corrected,
                "k x rho/1.2")
        .def_ro("air_density_kg_m3", &AirwayResistanceResult::air_density_kg_m3,
                "Site air density used [kg/m3]")
        .def_ro("r_friction", &AirwayResistanceResult::r_friction,
                "[Ns2/m8]")
        .def_ro("r_shock", &AirwayResistanceResult::r_shock,
                "Shock resistance (singularities) [Ns2/m8]")
        .def_ro("r_total", &AirwayResistanceResult::r_total,
                "Total resistance = r_friction + r_shock [Ns2/m8]")
        .def_ro("q_m3min", &AirwayResistanceResult::q_m3min,
                "Branch airflow [m3/min]")
        .def_ro("velocity_mps", &AirwayResistanceResult::velocity_mps,
                "Resulting velocity [m/s]")
        .def_ro("pressure_drop_pa", &AirwayResistanceResult::pressure_drop_pa,
                "Pressure drop [Pa]")
        .def_ro("pressure_drop_mmh2o", &AirwayResistanceResult::pressure_drop_mmh2o,
                "Pressure drop [mm w.g.] (1 mm of water = 9.80665 Pa)")
        .def_ro("biblio_ref", &AirwayResistanceResult::biblio_ref,
                "Bibliographic citation of the source of k (Table 5.1 or manual)")
        .def_ro("warnings", &AirwayResistanceResult::warnings,
                "E.g. velocity out of range, DS 024-2016-EM Art. 248");

    nb::class_<DuctOptionResult>(m, "DuctOptionResult",
        "Result of one commercial duct diameter option.")
        .def_ro("diameter_m", &DuctOptionResult::diameter_m,
                "Diameter evaluated [m]")
        .def_ro("area_m2", &DuctOptionResult::area_m2,
                "Cross-sectional area [m2]")
        .def_ro("velocity_mps", &DuctOptionResult::velocity_mps,
                "Air velocity [m/s]")
        .def_ro("r_total", &DuctOptionResult::r_total,
                "Total resistance [Ns2/m8]")
        .def_ro("pressure_drop_pa", &DuctOptionResult::pressure_drop_pa,
                "Pressure drop [Pa]")
        .def_ro("velocity_ok", &DuctOptionResult::velocity_ok,
                "Meets v <= vmax")
        .def_ro("pressure_ok", &DuctOptionResult::pressure_ok,
                "Meets deltaP <= available (if applicable)")
        .def_ro("energy_cost", &DuctOptionResult::energy_cost,
                "Annual energy cost [USD]")
        .def_ro("capital_cost", &DuctOptionResult::capital_cost,
                "Capital cost [USD]")
        .def_ro("total_cost", &DuctOptionResult::total_cost,
                "Total cost [USD]")
        .def_ro("rejection_reason", &DuctOptionResult::rejection_reason,
                "Reason for rejection; empty if feasible");

    nb::class_<DuctSizingResult>(m, "DuctSizingResult",
        "Consolidated result of the duct sizing.")
        .def_ro("selected_diameter_m", &DuctSizingResult::selected_diameter_m,
                "Selected diameter [m]")
        .def_ro("options", &DuctSizingResult::options,
                "All options evaluated")
        .def_ro("feasible", &DuctSizingResult::feasible,
                "Is there a feasible option?")
        .def_ro("selection_criterion", &DuctSizingResult::selection_criterion,
                "Selection criterion applied")
        .def_ro("biblio_ref", &DuctSizingResult::biblio_ref,
                "Bibliographic reference (Atkinson physics + engineering defaults)")
        .def_ro("warnings", &DuctSizingResult::warnings,
                "E.g. no feasible option");

    nb::class_<BranchFlowResult>(m, "BranchFlowResult",
        "Balance result of a network branch (auditable, raw).")
        .def_ro("branch_id", &BranchFlowResult::branch_id,
                "Branch identifier")
        .def_ro("from_node", &BranchFlowResult::from_node,
                "Start node")
        .def_ro("to_node", &BranchFlowResult::to_node,
                "End node")
        .def_ro("r_ns2m8", &BranchFlowResult::r_ns2m8,
                "Branch resistance [Ns2/m8]")
        .def_ro("q_m3min", &BranchFlowResult::q_m3min,
                "Sign: + = from->to")
        .def_ro("pressure_drop_pa", &BranchFlowResult::pressure_drop_pa,
                "R*Q*|Q| (signed, raw)")
        .def_ro("fan_pressure_pa", &BranchFlowResult::fan_pressure_pa,
                "Fan pressure declared in the branch [Pa]")
        .def_ro("velocity_mps", &BranchFlowResult::velocity_mps,
                "Only if the branch has an airway with an area")
        .def_ro("warnings", &BranchFlowResult::warnings,
                "DS 024-2016-EM Art. 248 if the area is known");

    nb::class_<NetworkSolveResult>(m, "NetworkSolveResult",
        "Result of the Hardy Cross balance of the full network.\n"
        "McPherson (2009), Ch. 7, sec. 7.3.2.")
        .def_ro("branches", &NetworkSolveResult::branches,
                "Balance per branch (BranchFlowResult)")
        .def_ro("converged", &NetworkSolveResult::converged,
                "Hardy Cross convergence")
        .def_ro("iterations", &NetworkSolveResult::iterations,
                "Iterations run")
        .def_ro("max_residual_m3min", &NetworkSolveResult::max_residual_m3min,
                "Maximum mesh |deltaQ| in the last iteration [m3/min]")
        .def_ro("mesh_count", &NetworkSolveResult::mesh_count,
                "Number of meshes (B - N + 1)")
        .def_ro("node_count", &NetworkSolveResult::node_count,
                "Number of nodes")
        .def_ro("warnings", &NetworkSolveResult::warnings,
                "Warnings (non-convergence, Art. 248 per branch, etc.)")
        .def_ro("biblio_ref", &NetworkSolveResult::biblio_ref,
                "McPherson Ch. 7, sec. 7.3.2");

    nb::class_<FanOperatingResult>(m, "FanOperatingResult",
        "Result of the fan operating point (standalone or in a network).\n"
        "McPherson (2009), Ch. 10 'Fans'.")
        .def_ro("fan_id", &FanOperatingResult::fan_id,
                "Fan identifier")
        .def_ro("q_m3min", &FanOperatingResult::q_m3min,
                "Operating airflow")
        .def_ro("pressure_pa", &FanOperatingResult::pressure_pa,
                "Operating pressure (at site density)")
        .def_ro("air_density_kg_m3", &FanOperatingResult::air_density_kg_m3,
                "Site rho used (eq. 10.28)")
        .def_ro("density_factor", &FanOperatingResult::density_factor,
                "rho_site / rated_density applied to the curve")
        .def_ro("in_curve_range", &FanOperatingResult::in_curve_range,
                "The solution fell within the catalog")
        .def_ro("q_peak_m3min", &FanOperatingResult::q_peak_m3min,
                "Catalog peak (at site density)")
        .def_ro("pressure_peak_pa", &FanOperatingResult::pressure_peak_pa,
                "Peak pressure (at site density)")
        .def_ro("stall_ok", &FanOperatingResult::stall_ok,
                "Q_op >= Q_peak*(1+margin)")
        .def_ro("stall_margin_actual", &FanOperatingResult::stall_margin_actual,
                "(Q_op - Q_peak)/Q_peak (raw, signed)")
        .def_ro("stall_margin_required", &FanOperatingResult::stall_margin_required,
                "Margin asked for in FanOperatingParams")
        .def_ro("converged", &FanOperatingResult::converged,
                "Fixed point converged (network); true in standalone mode if there is a solution")
        .def_ro("iterations", &FanOperatingResult::iterations,
                "Fixed-point iterations (network mode only)")
        .def_ro("network", &FanOperatingResult::network,
                "Network breakdown at the operating point (network mode only, optional)")
        .def_ro("warnings", &FanOperatingResult::warnings,
                "Warnings (stall, outside the catalog, non-convergence, etc.)")
        .def_ro("biblio_ref", &FanOperatingResult::biblio_ref,
                "McPherson Ch. 10 'Fans', eq. 10.28");

    nb::class_<FanDesignResult>(m, "FanDesignResult",
        "Fan design by similarity: size, speed, power and the scaled family.")
        .def_ro("fan_id", &FanDesignResult::fan_id, "Design curve")
        .def_ro("design_index", &FanDesignResult::design_index,
                "Position of the design curve in the family")
        .def_ro("diameter_m", &FanDesignResult::diameter_m, "Fan diameter [m]")
        .def_ro("speed_rpm", &FanDesignResult::speed_rpm, "Fan speed [rpm]")
        .def_ro("q_m3min", &FanDesignResult::q_m3min, "Duty airflow [m3/min]")
        .def_ro("pressure_pa", &FanDesignResult::pressure_pa,
                "Duty pressure [Pa] at air_density_kg_m3")
        .def_ro("air_density_kg_m3", &FanDesignResult::air_density_kg_m3,
                "Air density of the duty point [kg/m3]")
        .def_ro("efficiency", &FanDesignResult::efficiency,
                "Efficiency at the duty point (fraction)")
        .def_ro("efficiency_bep", &FanDesignResult::efficiency_bep,
                "Highest efficiency of the design curve (fraction)")
        .def_ro("shaft_power_kw", &FanDesignResult::shaft_power_kw,
                "Shaft power (Q/60)*P/efficiency [kW]")
        .def_ro("motor_kw", &FanDesignResult::motor_kw,
                "Smallest listed motor that covers the shaft power [kW]; 0 = none")
        .def_ro("curves", &FanDesignResult::curves,
                "Scaled family (referential), at the catalog density of each curve")
        .def_ro("warnings", &FanDesignResult::warnings, "Warnings")
        .def_ro("biblio_ref", &FanDesignResult::biblio_ref,
                "McPherson Ch. 10 'Fans', sec. 10.4 (similarity) and eq. 10.28");

    // ========================================================================
    // AtkinsonCalculator: tablas y calculador de resistencia de ramal
    // ========================================================================
    m.def("atkinson_friction_factors", &atkinson_friction_factors,
          nb::rv_policy::reference,
          "Atkinson k table - McPherson (2009), Ch. 5, Table 5.1, p. 5-6.\n"
          "12 entries, all with a bibliographic citation.");

    m.def("shock_factors", &shock_factors,
          nb::rv_policy::reference,
          "Informative table of shock loss factors - McPherson (2009),\n"
          "Appendix A5 (p. 5-26 to 5-38). Does NOT include Manual.");

    m.def("friction_factor_for", &friction_factor_for,
          nb::arg("lining"),
          "Table k for an airway type.\n"
          "Raises ValueError if lining=Manual (the user must provide k).");

    m.def("resolve_shock_factor", &resolve_shock_factor,
          // "singularity" es mas descriptivo que el "s" interno de
          // atkinson.hpp - decision de API Python.
          nb::arg("singularity"),
          "Resolves the shock loss factor X of a singularity.\n"
          "Raises ValueError if the required data is missing (area_ratio or\n"
          "shock_factor_x depending on the type).");

    nb::class_<AtkinsonCalculator>(m, "AtkinsonCalculator",
        "Branch resistance calculator (Atkinson + shock).\n"
        "Units: Q in m3/min (API); internally the square law in m3/s.\n"
        "NO safety_ceil: raw R and deltaP (spec).")
        .def_static("calculate_resistance", &AtkinsonCalculator::calculate_resistance,
             nb::arg("params"), nb::arg("atm"),
             "Calculates R_friction + R_shock of a branch (no airflow).")
        .def_static("calculate", &AtkinsonCalculator::calculate,
             nb::arg("params"), nb::arg("atm"), nb::arg("q_m3min"),
             nb::arg("config") = RegulatoryConfig::peru(),
             "Calculates R, deltaP (Pa and mm w.g.) and velocity of a branch for a\n"
             "given airflow. Warns if the velocity falls outside the range of the\n"
             "standard in config (Peru by default: 20 to 250 m/min,\n"
             "DS 024-2016-EM, Art. 248).");

    // ========================================================================
    // DuctSizingCalculator: dimensionamiento tecnico/economico de ducto
    // ========================================================================
    nb::class_<DuctSizingCalculator>(m, "DuctSizingCalculator",
        "Auxiliary ventilation duct sizing.\n"
        "Default commercial diameters (engineering values, NOT regulatory):\n"
        "{0.30, 0.40, 0.50, 0.60, 0.76, 0.91, 1.07, 1.22} m.")
        .def_static("calculate", &DuctSizingCalculator::calculate,
             nb::arg("params"), nb::arg("atm"),
             "Technical: smallest commercial diameter with v <= vmax and\n"
             "deltaP <= available pressure.")
        .def_static("calculate_full", &DuctSizingCalculator::calculate_full,
             nb::arg("params"), nb::arg("atm"),
             // "economics" es mas descriptivo que el "eco" interno de
             // ducto.hpp - decision de API Python.
             nb::arg("economics"),
             "Economic: among the feasible diameters, minimum total\n"
             "cost (energy + capital).");

    // ========================================================================
    // NetworkSolver: balance de red por Hardy Cross
    // ========================================================================
    nb::class_<NetworkSolver>(m, "NetworkSolver",
        "Ventilation network solver - Hardy Cross balance.\n"
        "McPherson (2009), Ch. 7, sec. 7.3.2 (pp. 7-13 to 7-19).\n"
        "The network is modeled CLOSED (the 'surface' node closes the circuit).")
        .def_static("solve", &NetworkSolver::solve,
             nb::arg("network"), nb::arg("atm"),
             nb::arg("params") = SolverParams{},
             nb::arg("config") = RegulatoryConfig::peru(),
             "Solves the network by Hardy Cross. The per-branch velocity\n"
             "warnings follow the standard in config (Peru by default).\n"
             "Raises ValueError if the network is empty, is not connected, has no\n"
             "meshes (tree with no circulation) or has out-of-domain data.");

    // ========================================================================
    // FanCalculator: curva de ventilador, punto de operacion y stall
    // ========================================================================
    nb::class_<FanCalculator>(m, "FanCalculator",
        "Fan curve, operating point and stall margin.\n"
        "McPherson (2009), Ch. 10 'Fans' - eq. 10.28 (fan laws, density).\n"
        "NO safety_ceil: raw equilibrium points.")
        .def_static("pressure_at", &FanCalculator::pressure_at,
             nb::arg("curve"), nb::arg("q_m3min"), nb::arg("air_density_kg_m3"),
             "Curve pressure at site density (linear interpolation).\n"
             "Raises ValueError outside the catalog range (never extrapolates).")
        .def_static("operating_point", &FanCalculator::operating_point,
             nb::arg("curve"), nb::arg("r_system_ns2m8"), nb::arg("atm"),
             nb::arg("params") = FanOperatingParams{},
             "Operating point against a system resistance\n"
             "P(Q) = R*(Q/60)^2 (bisection over the catalog range).")
        .def_static("operating_point_in_network",
             &FanCalculator::operating_point_in_network,
             nb::arg("network"), nb::arg("fan_branch_id"), nb::arg("curve"),
             nb::arg("atm"), nb::arg("solver_params") = SolverParams{},
             nb::arg("params") = FanOperatingParams{},
             nb::arg("config") = RegulatoryConfig::peru(),
             "Operating point of the fan INSIDE a network: fixed point\n"
             "with under-relaxation over NetworkSolver::solve. The\n"
             "fan_pressure_pa declared in the branch is ignored (the curve\n"
             "governs it); a warning is raised if it was > 0.")
        .def_static("scale_curve", &FanCalculator::scale_curve,
             nb::arg("curve"), nb::arg("diameter_m"), nb::arg("speed_rpm"),
             "The curve at another diameter and speed (fan laws): Q x a*b^3,\n"
             "P x a^2*b^2, kW x a^3*b^5, same efficiency (a = n/n0, b = d/d0).")
        .def_static("design", &FanCalculator::design,
             nb::arg("family"), nb::arg("q_m3min"), nb::arg("pressure_pa"),
             nb::arg("params") = FanDesignParams{},
             "Diameter and speed that take the family to the duty point\n"
             "(similarity). Free: the best-efficiency point of the design curve\n"
             "lands on (Q, P). With a fixed diameter or speed, the other one is\n"
             "found. The scaled curves are referential, not the manufacturer's.");

    // ========================================================================
    // AtmosphereCalculator (acceso directo)
    // ========================================================================
    m.def("calculate_pressure_kpa",
          &AtmosphereCalculator::calculate_pressure_kpa,
          nb::arg("altitude_masl"),
          "Calculates atmospheric pressure at a given altitude [kPa].\n"
          "ISA model (International Standard Atmosphere).");

    m.def("calculate_density_kg_m3",
          &AtmosphereCalculator::calculate_density_kg_m3,
          nb::arg("altitude_masl"), nb::arg("temperature_c") = 15.0,
          "Calculates air density at a given altitude [kg/m3].");

    m.def("calculate_density_ratio",
          &AtmosphereCalculator::calculate_density_ratio,
          nb::arg("altitude_masl"), nb::arg("temperature_c") = 15.0,
          "Calculates the density ratio relative to sea level [0-1].");

    m.def("calculate_volume_correction_factor",
          &AtmosphereCalculator::calculate_volume_correction_factor,
          nb::arg("altitude_masl"), nb::arg("temperature_c") = 15.0,
          "Calculates the volume correction factor.\n"
          "The higher the altitude, the more air volume is needed.");

    m.def("calculate_o2_partial_pressure_kpa",
          &AtmosphereCalculator::calculate_o2_partial_pressure_kpa,
          nb::arg("altitude_masl"),
          "Calculates the oxygen partial pressure [kPa].\n"
          "DS 024-2016-EM, Art. 246 lit. b: minimum 19.5% oxygen.");

    m.def("calculate_diesel_derate_factor",
          &AtmosphereCalculator::calculate_diesel_derate_factor,
          nb::arg("altitude_masl"), nb::arg("is_turbocharged") = true,
          "Calculates the derating factor for diesel engines.\n"
          "Turbocharged engines: ~1.5% loss for every 300m above 1000m.");

    m.def("calculate_atmospheric_corrections",
          &AtmosphereCalculator::calculate_all,
          nb::arg("params"),
          "Calculates all atmospheric corrections.\n"
          "Returns AtmosphericCorrections for auditing.");

    // ========================================================================
    // Calculadores individuales (acceso directo avanzado)
    // ========================================================================
    m.def("calculate_personnel_flow",
          &PersonnelFlowCalculator::calculate,
          nb::arg("num_workers"), nb::arg("altitude_masl"),
          nb::arg("config"),
          "Calculates Q_Per (airflow for personnel) - simple version.\n"
          "The citation follows the configured standard.");

    m.def("calculate_diesel_flow",
          &DieselFlowCalculator::calculate,
          nb::arg("fleet"), nb::arg("config"),
          "Calculates Q_Eq (airflow for diesel equipment) - simple version.\n"
          "Only applies the regulatory per-HP factor of the configured standard:\n"
          "q_for_co_dilution and q_for_nox_dilution stay at 0 because they are not\n"
          "evaluated. The per-pollutant dilution by engine Tier is\n"
          "calculated by VentilationGovernor.");

    m.def("calculate_blasting_flow",
          &BlastingFlowCalculator::calculate,
          nb::arg("params"), nb::arg("config"),
          "Calculates Q_Exp (airflow for blasting) - simple version.\n"
          "Per-pollutant model (CO and NOx dilution by explosive\n"
          "type), with no altitude correction and without the cross-section\n"
          "criteria if face_area_m2 and face_length_m are not given. To correct\n"
          "for altitude use VentilationGovernor. The citation follows the\n"
          "configured standard.");

    m.def("calculate_dust_flow",
          [](const DustParams& p, const RegulatoryConfig& c,
             const AtmosphericParams& atm) {
              return DustFlowCalculator::calculate(p, c, atm);
          },
          nb::arg("params"), nb::arg("config"),
          nb::arg("atm") = AtmosphericParams{},
          "Calculates Q_polvo (airflow for respirable dust dilution).\n"
          "With target_concentration_mg_m3 = 0 it uses the limit of the standard\n"
          "(Chile: 2.4 mg/m3 x Fa above 1000 m a.s.l., per atm). With silica\n"
          "declared, the target drops to silica limit / silica fraction\n"
          "if lower (Peru, Chile and Mexico); Colombia does not set that limit.");

    m.def("calculate_thermal_flow",
          [](const ThermalParams& p, const AtmosphericParams& atm,
             const RegulatoryConfig& c) {
              return ThermalFlowCalculator::calculate(p, atm, c);
          },
          nb::arg("params"), nb::arg("atm"), nb::arg("config"),
          "Calculates Q_termico (airflow for heat load).\n"
          "DS 024-2016-EM, Art. 252.d (minimum velocity 30 m/min with\n"
          "dry-bulb temperature 24-29 C) combined with a sensible heat balance\n"
          "(engineering criterion - inherited from the repealed DS 055-2010-EM).");

    m.def("project_methane",
          [](const MethaneParams& p, const RegulatoryConfig& c) {
              return MethaneCalculator::project(p, c);
          },
          nb::arg("params"), nb::arg("config"),
          "Projected methane emission and dilution airflow of a coal mine site.\n"
          "E = t/day / 1440 x m3/t; Q = E x peak_factor x 100 / (limit - intake),\n"
          "the mass balance of NIOSH IC 9486. A projection, not a compliance verdict.");

    m.def("forecast_gas", &GasForecaster::forecast, nb::arg("values"),
          nb::arg("horizon_steps"), nb::arg("confidence") = 0.95,
          "Short-term forecast of evenly spaced gas readings by Holt's exponential\n"
          "smoothing (level and trend, alpha and beta fitted on a grid), with the\n"
          "prediction band of Hyndman and Athanasopoulos. Needs 12 readings or more.\n"
          "A projection of the trend (engineering criterion), NOT an alarm system.");

    m.def("project_fan_energy", &FanEnergyCalculator::project, nb::arg("params"),
          "Projected power, energy and cost of a fan in one year of the plan.\n"
          "P = (Q/60) x dp / efficiency / 1000; energy = P x hours; cost = energy x tariff.\n"
          "With the required airflow, the VFD scenario by the affinity laws (power x N^3).\n"
          "A projection (engineering criterion): no standard requires it.");

    m.def("methane_specific_emission", &MethaneCalculator::specific_emission,
          nb::arg("production_t_day"), nb::arg("q_return_m3min"),
          nb::arg("return_ch4_pct"), nb::arg("intake_ch4_pct") = 0.0,
          "Measured specific methane emission [m3/t] = return airflow x methane rise / 100\n"
          "/ (t/day / 1440).");

    m.def("project_thermal",
          [](const ThermalParams& p, const AtmosphericParams& atm,
             double q_supplied_m3min, const RegulatoryConfig& c) {
              return ThermalFlowCalculator::project(p, atm, q_supplied_m3min, c);
          },
          nb::arg("params"), nb::arg("atm"), nb::arg("q_supplied_m3min"), nb::arg("config"),
          "Projected rock and air temperatures for the airflow that reaches the working.\n"
          "Rock = surface rock + gradient x depth; air = intake + autocompression +\n"
          "heat / (rho x Q x cp). Bands of 24 and 29 C: above 29 C refers to a WBGT\n"
          "heat stress assessment; it is a projection, not a compliance verdict.");

    // ========================================================================
    // Constantes normativas DS 024-2016-EM
    // ========================================================================
    auto constants_mod = m.def_submodule("constants",
        "Regulatory and conversion constants.\n"
        "DS 024-2016-EM (Peru).");

    // Conversiones
    constants_mod.attr("M3MIN_TO_CFM") = constants::M3MIN_TO_CFM;
    constants_mod.attr("M3MIN_TO_M3S") = constants::M3MIN_TO_M3S;
    constants_mod.attr("CFM_TO_M3MIN") = constants::CFM_TO_M3MIN;
    constants_mod.attr("HP_TO_KW") = constants::HP_TO_KW;
    constants_mod.attr("KW_TO_HP") = constants::KW_TO_HP;

    // Atmosfera
    constants_mod.attr("SEA_LEVEL_PRESSURE_KPA") = constants::SEA_LEVEL_PRESSURE_KPA;
    constants_mod.attr("SEA_LEVEL_DENSITY_KG_M3") = constants::SEA_LEVEL_DENSITY_KG_M3;
    constants_mod.attr("O2_FRACTION_AIR") = constants::O2_FRACTION_AIR;

    // TLV (Limites de exposicion ocupacional)
    constants_mod.attr("TLV_CO_PPM") = constants::TLV_CO_PPM;
    constants_mod.attr("TLV_NO2_PPM") = constants::TLV_NO2_PPM;
    constants_mod.attr("TLV_NO_PPM") = constants::TLV_NO_PPM;
    constants_mod.attr("TLV_SO2_PPM") = constants::TLV_SO2_PPM;
    constants_mod.attr("TLV_H2S_PPM") = constants::TLV_H2S_PPM;
    constants_mod.attr("TLV_DUST_RESPIRABLE_MG_M3") = constants::TLV_DUST_RESPIRABLE_MG_M3;
    constants_mod.attr("MIN_O2_PERCENT") = constants::MIN_O2_PERCENT;
    constants_mod.attr("MAX_EFFECTIVE_TEMP_C") = constants::MAX_EFFECTIVE_TEMP_C;

    // Velocidades minimas
    constants_mod.attr("MIN_VELOCITY_DEVELOPMENT_MPS") = constants::MIN_VELOCITY_DEVELOPMENT_MPS;
    constants_mod.attr("MIN_VELOCITY_RAMP_MPS") = constants::MIN_VELOCITY_RAMP_MPS;
    constants_mod.attr("MIN_VELOCITY_STOPE_MPS") = constants::MIN_VELOCITY_STOPE_MPS;

    // Consumo O2 por actividad
    constants_mod.attr("O2_REST_LPM") = constants::O2_REST_LPM;
    constants_mod.attr("O2_LIGHT_LPM") = constants::O2_LIGHT_LPM;
    constants_mod.attr("O2_MODERATE_LPM") = constants::O2_MODERATE_LPM;
    constants_mod.attr("O2_HEAVY_LPM") = constants::O2_HEAVY_LPM;
    constants_mod.attr("O2_VERY_HEAVY_LPM") = constants::O2_VERY_HEAVY_LPM;

    // Gases por tipo explosivo
    constants_mod.attr("ANFO_CO_L_PER_KG") = constants::ANFO_CO_L_PER_KG;
    constants_mod.attr("ANFO_NOX_L_PER_KG") = constants::ANFO_NOX_L_PER_KG;
    constants_mod.attr("EMULSION_CO_L_PER_KG") = constants::EMULSION_CO_L_PER_KG;
    constants_mod.attr("EMULSION_NOX_L_PER_KG") = constants::EMULSION_NOX_L_PER_KG;
    constants_mod.attr("DYNAMITE_CO_L_PER_KG") = constants::DYNAMITE_CO_L_PER_KG;
    constants_mod.attr("DYNAMITE_NOX_L_PER_KG") = constants::DYNAMITE_NOX_L_PER_KG;

    // Emisiones diesel por tier
    constants_mod.attr("DIESEL_TIER0_CO_G_KWH") = constants::DIESEL_TIER0_CO_G_KWH;
    constants_mod.attr("DIESEL_TIER0_NOX_G_KWH") = constants::DIESEL_TIER0_NOX_G_KWH;
    constants_mod.attr("DIESEL_TIER3_CO_G_KWH") = constants::DIESEL_TIER3_CO_G_KWH;
    constants_mod.attr("DIESEL_TIER3_NOX_G_KWH") = constants::DIESEL_TIER3_NOX_G_KWH;
    constants_mod.attr("DIESEL_TIER4F_CO_G_KWH") = constants::DIESEL_TIER4F_CO_G_KWH;
    constants_mod.attr("DIESEL_TIER4F_NOX_G_KWH") = constants::DIESEL_TIER4F_NOX_G_KWH;

    // Para compatibilidad con codigo anterior
    m.attr("M3MIN_TO_CFM") = constants::M3MIN_TO_CFM;

    // ========================================================================
    // Utility functions
    // ========================================================================
    m.def("safety_ceil", &safety_ceil, nb::arg("value"),
          "Rounding up (ceiling) for mine safety.\n"
          "In mine ventilation values are NEVER rounded down.");

    m.def("safety_ceil_decimals", &safety_ceil_decimals,
          nb::arg("value"), nb::arg("decimals"),
          "Rounding up to a given number of decimals.");

    m.def("get_o2_consumption", &get_o2_consumption,
          nb::arg("level"),
          "Returns the oxygen consumption for an activity level [L/min].");

    m.def("get_min_velocity", &get_min_velocity,
          nb::arg("zone_type"),
          nb::arg("standard") = RegulatoryStandard::DS024_Peru,
          nb::arg("diesel") = false,
          nb::arg("blasting_agents") = false,
          nb::arg("coal_airway") = nb::none(),
          "Minimum velocity for sizing a working [m/s]: the greater of\n"
          "the engineering value by working type and the minimum of the standard\n"
          "(Peru 20 m/min, 25 with ANFO; Chile 15; Mexico 15.24 with diesel).");

    m.def("min_air_velocity_mpm", &min_air_velocity_mpm,
          nb::arg("standard"), nb::arg("diesel") = false,
          nb::arg("blasting_agents") = false,
          nb::arg("coal_airway") = nb::none(),
          "Minimum air velocity set by the standard [m/min], or None if\n"
          "it does not set one under those conditions.");

    m.def("max_air_velocity_mpm", &max_air_velocity_mpm,
          nb::arg("standard"), nb::arg("coal_stope") = false,
          "Maximum air velocity in workings with personnel [m/min], or\n"
          "None if the standard does not set it. coal_stope: coal stope (Colombia,\n"
          "Art. 56 par. 2: 270 m/min).");

    m.def("timber_production_factor", &timber_production_factor,
          nb::arg("timber_pct"),
          "Factor u in Q_Ma = T x u from the timber consumption [%]\n"
          "(DS 024-2016-EM, Anexo 38 lit. b).");

    m.def("dilution_target_ppm", &dilution_target_ppm,
          nb::arg("standard"), nb::arg("gas"),
          "Dilution target of a gas [ppm]: its 8 h limit (TWA) in\n"
          "the standard; with no TWA, the stricter of STEL and ceiling.");
}
