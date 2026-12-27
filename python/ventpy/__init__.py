"""
VentPy - High-performance mine ventilation calculation library.

Regulations: DS 024-2016-EM / DS 023-2017-EM (Peru), DS 132 (Chile),
Decreto 1886 de 2015 (Colombia) and NOM-023-STPS-2012 (Mexico)

Quick start:
    >>> import ventpy
    >>> config = ventpy.RegulatoryConfig()
    >>> governor = ventpy.VentilationGovernor(config)
    >>> inp = ventpy.VentilationInput()
    >>> inp.num_workers = 15
    >>> inp.altitude_masl = 4200.0
    >>> result = governor.calculate_total_demand(inp)
    >>> print(f"Q_total = {result.q_total_m3min} m3/min")

Advanced usage (robust version):
    >>> import ventpy
    >>> from ventpy import visualization as viz
    >>>
    >>> config = ventpy.RegulatoryConfig()
    >>> governor = ventpy.VentilationGovernor(config)
    >>>
    >>> inp = ventpy.VentilationInput()
    >>> inp.atmospheric = ventpy.AtmosphericParams()
    >>> inp.atmospheric.altitude_masl = 4200.0
    >>> inp.personnel = ventpy.PersonnelParams()
    >>> inp.personnel.num_workers = 15
    >>> inp.personnel.activity = ventpy.ActivityLevel.Moderate
    >>>
    >>> fleet = ventpy.DieselFleet()
    >>> fleet.add_equipment("Scooptram", 180, 0.85, 0.70)
    >>> inp.diesel_fleet = fleet
    >>>
    >>> result = governor.calculate_total_demand(inp)
    >>> print(f"Q_total = {result.q_total_m3min} m3/min")
    >>> print(f"Governing factor: {result.governing_factor}")
    >>>
    >>> # Generate the charts
    >>> viz.quick_dashboard(result)
    >>> viz.show()

Copyright 2026 VentPy Project
"""

from ventpy._ventpy_core import (
    # Enums
    ZoneType,
    RegulatoryStandard,
    RegulatoryTopic,
    CoalAirway,
    ActivityLevel,
    ExplosiveType,
    DuctType,
    InstallationQuality,
    EngineEmissionTier,
    GasType,
    ConcentrationUnit,

    # Input structs
    AtmosphericParams,
    PersonnelParams,
    DieselEquipment,
    BlastingParams,
    DuctParams,
    DustParams,
    ThermalParams,

    # Result structs
    AtmosphericCorrections,
    PersonnelFlowResult,
    DieselFlowResult,
    BlastingFlowResult,
    LeakageFlowResult,
    DustFlowResult,
    ThermalFlowResult,
    ThermalProjection,
    MethaneSite,
    MethaneParams,
    MethaneProjection,
    FanEnergyParams,
    FanEnergyProjection,
    GasForecast,
    VentilationDemandResult,
    GasLimit,

    # Cobertura / deficit structs
    AirflowStation,
    ZoneMeasurement,
    CoverageParams,
    ZoneSurvey,
    StationResult,
    ZoneCoverageResult,
    MineCoverageResult,

    # Red de ventilacion: enums
    AirwayLining,
    SingularityType,

    # Red de ventilacion: structs de entrada
    AirwaySingularity,
    AirwayParams,
    DuctSizingParams,
    EconomicParams,
    NetworkBranch,
    NetworkDefinition,
    SolverParams,
    FanCurvePoint,
    FanCurve,
    FanOperatingParams,
    FanDesignParams,

    # Red de ventilacion: structs de resultado
    FrictionFactorEntry,
    ShockFactorEntry,
    AirwayResistanceResult,
    DuctOptionResult,
    DuctSizingResult,
    BranchFlowResult,
    NetworkSolveResult,
    FanOperatingResult,
    FanDesignResult,

    # Main classes
    DieselFleet,
    RegulatoryConfig,
    VentilationInput,
    VentilationGovernor,
    CoverageCalculator,
    AtkinsonCalculator,
    DuctSizingCalculator,
    NetworkSolver,
    FanCalculator,
    TrendCalculator,
    LinearTrend,
    TrendPrediction,
    student_t_quantile,

    # Individual calculators (simple API)
    calculate_personnel_flow,
    calculate_diesel_flow,
    calculate_blasting_flow,
    calculate_dust_flow,
    calculate_thermal_flow,
    project_thermal,
    project_methane,
    methane_specific_emission,
    project_fan_energy,
    forecast_gas,

    # Atkinson (resistencia de ramal: tablas y funciones sueltas)
    atkinson_friction_factors,
    shock_factors,
    friction_factor_for,
    resolve_shock_factor,

    # Atmospheric calculations
    calculate_pressure_kpa,
    calculate_density_kg_m3,
    calculate_density_ratio,
    calculate_volume_correction_factor,
    calculate_o2_partial_pressure_kpa,
    calculate_diesel_derate_factor,
    calculate_atmospheric_corrections,

    # LMP (limites maximos permisibles) por norma
    gas_limits,
    lmp_for,
    regulation_reference,
    dilution_target_ppm,

    # Utility functions
    safety_ceil,
    safety_ceil_decimals,
    get_o2_consumption,
    get_min_velocity,
    min_air_velocity_mpm,
    max_air_velocity_mpm,
    timber_production_factor,

    # Constants (main module)
    M3MIN_TO_CFM,

    # Constants submodule
    constants,

    # Exposure limits by shift and heat stress
    ShiftFactor,
    Workload,
    HeatIndexResult,
    HeatLimitResult,

    # Regulatory compliance
    ComplianceStatus,
    ComplianceCheck,
    ComplianceCalculator,
    SurveyKind,
    Initiation,
    ExhaustMeasurement,
    AmbientDieselMeasurement,
    WorkingKind,
    AuxVentilationInput,
    DustMeasurement,
    GasExposureMeasurement,
    SilicaType,
    CoalCategory,
    HeatInput,
)
from ventpy._norms import (shift_factor, altitude_factor_chile, heat_index,
                           heat_limit, workload_from_metabolic_chile)

# Submodules loaded on first use (visualization needs matplotlib)
def __getattr__(name):
    if name in ("visualization", "tables"):
        import importlib
        return importlib.import_module("." + name, __name__)
    raise AttributeError(f"module 'ventpy' has no attribute '{name}'")


__version__ = "0.5.1"

__all__ = [
    # Version
    "__version__",

    # Enums
    "ZoneType",
    "RegulatoryStandard",
    "RegulatoryTopic",
    "CoalAirway",
    "ActivityLevel",
    "ExplosiveType",
    "DuctType",
    "InstallationQuality",
    "EngineEmissionTier",
    "GasType",
    "ConcentrationUnit",

    # Input structs
    "AtmosphericParams",
    "PersonnelParams",
    "DieselEquipment",
    "BlastingParams",
    "DuctParams",
    "DustParams",
    "ThermalParams",

    # Result structs
    "AtmosphericCorrections",
    "PersonnelFlowResult",
    "DieselFlowResult",
    "BlastingFlowResult",
    "LeakageFlowResult",
    "DustFlowResult",
    "ThermalFlowResult",
    "ThermalProjection",
    "MethaneSite",
    "MethaneParams",
    "MethaneProjection",
    "FanEnergyParams",
    "FanEnergyProjection",
    "GasForecast",
    "VentilationDemandResult",
    "GasLimit",

    # Cobertura / deficit structs
    "AirflowStation",
    "ZoneMeasurement",
    "CoverageParams",
    "ZoneSurvey",
    "StationResult",
    "ZoneCoverageResult",
    "MineCoverageResult",

    # Red de ventilacion: enums
    "AirwayLining",
    "SingularityType",

    # Red de ventilacion: structs de entrada
    "AirwaySingularity",
    "AirwayParams",
    "DuctSizingParams",
    "EconomicParams",
    "NetworkBranch",
    "NetworkDefinition",
    "SolverParams",
    "FanCurvePoint",
    "FanCurve",
    "FanOperatingParams",
    "FanDesignParams",

    # Red de ventilacion: structs de resultado
    "FrictionFactorEntry",
    "ShockFactorEntry",
    "AirwayResistanceResult",
    "DuctOptionResult",
    "DuctSizingResult",
    "BranchFlowResult",
    "NetworkSolveResult",
    "FanOperatingResult",
    "FanDesignResult",

    # Main classes
    "DieselFleet",
    "RegulatoryConfig",
    "VentilationInput",
    "VentilationGovernor",
    "CoverageCalculator",
    "AtkinsonCalculator",
    "DuctSizingCalculator",
    "NetworkSolver",
    "FanCalculator",
    "TrendCalculator",
    "LinearTrend",
    "TrendPrediction",
    "student_t_quantile",

    # Individual calculators
    "calculate_personnel_flow",
    "calculate_diesel_flow",
    "calculate_blasting_flow",
    "calculate_dust_flow",
    "calculate_thermal_flow",
    "project_thermal",
    "project_methane",
    "methane_specific_emission",
    "project_fan_energy",
    "forecast_gas",

    # Atkinson (resistencia de ramal: tablas y funciones sueltas)
    "atkinson_friction_factors",
    "shock_factors",
    "friction_factor_for",
    "resolve_shock_factor",

    # Atmospheric calculations
    "calculate_pressure_kpa",
    "calculate_density_kg_m3",
    "calculate_density_ratio",
    "calculate_volume_correction_factor",
    "calculate_o2_partial_pressure_kpa",
    "calculate_diesel_derate_factor",
    "calculate_atmospheric_corrections",

    # LMP (limites maximos permisibles) por norma
    "gas_limits",
    "lmp_for",
    "regulation_reference",
    "ShiftFactor",
    "shift_factor",
    "altitude_factor_chile",
    "Workload",
    "HeatIndexResult",
    "HeatLimitResult",
    "heat_index",
    "heat_limit",
    "workload_from_metabolic_chile",
    "ComplianceStatus",
    "ComplianceCheck",
    "ComplianceCalculator",
    "SurveyKind",
    "Initiation",
    "ExhaustMeasurement",
    "AmbientDieselMeasurement",
    "WorkingKind",
    "AuxVentilationInput",
    "DustMeasurement",
    "GasExposureMeasurement",
    "SilicaType",
    "CoalCategory",
    "HeatInput",
    "dilution_target_ppm",

    # Utility functions
    "safety_ceil",
    "safety_ceil_decimals",
    "get_o2_consumption",
    "get_min_velocity",
    "min_air_velocity_mpm",
    "max_air_velocity_mpm",
    "timber_production_factor",

    # Constants
    "M3MIN_TO_CFM",
    "constants",

    # Submodules
    "visualization",
    "tables",
]
