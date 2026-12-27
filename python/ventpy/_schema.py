"""Schema of the table inputs: allowed keys, builders and reports.

Shared by the command line (`ventpy.cli`) and by `ventpy.tables`. No
calculation logic: it only builds API structs and flattens results.
"""
import ventpy


# ============================================================================
# Whitelists (= campos def_rw expuestos en bindings/bindings.cpp)
# ============================================================================
# Nombre de norma -> preset oficial (los de carbón y pequeña minería incluidos)
_STANDARDS = {
    "peru": ventpy.RegulatoryConfig.peru,
    "chile": ventpy.RegulatoryConfig.chile,
    "colombia": ventpy.RegulatoryConfig.colombia,
    "mexico": ventpy.RegulatoryConfig.mexico,
    "chile-small-mining": ventpy.RegulatoryConfig.chile_small_mining,
    "peru-coal": ventpy.RegulatoryConfig.peru_coal,
    "colombia-coal": ventpy.RegulatoryConfig.colombia_coal,
    "mexico-coal": ventpy.RegulatoryConfig.mexico_coal,
    "chile-coal": ventpy.RegulatoryConfig.chile_coal,
}

_ALLOWED_ATMOSPHERIC = frozenset({
    "altitude_masl", "barometric_pressure_kpa", "dry_bulb_temp_c",
    "wet_bulb_temp_c", "relative_humidity",
})

_ALLOWED_DIESEL_EQUIPMENT = frozenset({
    "name", "horsepower", "availability", "utilization", "emission_tier",
    "has_dpf", "has_doc", "no2_fraction_of_nox",
})

_ALLOWED_BLASTING = frozenset({
    "explosive_kg", "explosive_type", "gas_volume_per_kg", "dilution_time_min",
    "face_area_m2", "face_length_m", "co_per_kg_liters", "nox_per_kg_liters",
    "target_co_ppm", "target_nox_ppm", "min_velocity_mps",
    "blasting_levels", "empirical_dilution",
})

_ALLOWED_DUST = frozenset({
    "dust_generation_rate_mg_s", "silica_content_percent",
    "target_concentration_mg_m3", "face_area_m2", "water_suppression",
    "suppression_efficiency", "silica_cristobalite_or_tridymite",
})

_ALLOWED_THERMAL = frozenset({
    "virgin_rock_temp_c", "geothermal_gradient_c_per_100m",
    "depth_below_surface_m", "auto_compression_c_per_100m",
    "heat_from_equipment_kw", "heat_from_oxidation_kw",
    "target_effective_temp_c", "face_area_m2",
})

_ALLOWED_INPUT = frozenset({
    "zone_type", "num_workers", "altitude_masl", "face_area_m2",
    "face_length_m", "simultaneity_factor", "leakage_factor",
    "safety_factor", "atmospheric", "diesel_fleet", "blasting_params",
    "dust_params", "thermal_params", "production_t_per_shift",
    "timber_consumption_pct", "hot_levels", "coal_mine", "personnel",
    "duct_params", "altitude_correction", "ch4_percent",
    "diesel_exhaust_co_ppm", "coal_airway",
})

_ALLOWED_PERSONNEL = frozenset({"num_workers", "activity", "exposure_hours"})

_ALLOWED_DUCT = frozenset({
    "duct_diameter_m", "duct_length_m", "duct_type", "quality",
    "leakage_per_100m", "leakage_per_joint", "num_joints",
})

# --- T2: cobertura ----------------------------------------------------------
_ALLOWED_AIRFLOW_STATION = frozenset({"station_id", "area_m2", "velocity_mps"})

_ALLOWED_ZONE_MEASUREMENT = frozenset({
    "zone_name", "q_measured_m3min", "stations",
})

_ALLOWED_ZONE_SURVEY = frozenset({"zone_name", "input", "measurement"})

_ALLOWED_COVERAGE_PARAMS = frozenset({
    "warning_margin", "overventilation_factor", "min_velocity_mpm",
    "max_velocity_mpm", "anfo_or_blasting_agents",
})

_ALLOWED_COVERAGE_REQUEST = frozenset({"zones", "params"})

# --- T2: red -----------------------------------------------------------------
_ALLOWED_SINGULARITY = frozenset({
    "type", "shock_factor_x", "area_ratio", "description",
})

_ALLOWED_AIRWAY = frozenset({
    "airway_id", "length_m", "perimeter_m", "area_m2", "lining",
    "atkinson_k", "singularities",
})

_ALLOWED_BRANCH = frozenset({
    "branch_id", "from_node", "to_node", "airway", "r_manual",
    "fan_pressure_pa", "q_initial_m3min",
})

_ALLOWED_SOLVER_PARAMS = frozenset({"tolerance_m3min", "max_iterations"})

_ALLOWED_NETWORK_REQUEST = frozenset({"branches", "solver", "atmospheric"})

# --- T2: ventilador ------------------------------------------------------
_ALLOWED_FAN_CURVE = frozenset({
    "fan_id", "rated_density_kg_m3", "points", "diameter_m", "speed_rpm",
})

_ALLOWED_FAN_OPERATING_PARAMS = frozenset({
    "stall_margin", "under_relaxation", "max_iterations",
})

_ALLOWED_FAN_REQUEST = frozenset({
    "curve", "atmospheric", "params", "mode", "r_system_ns2m8",
    "network", "fan_branch_id",
})


# ============================================================================
# Helpers de presentación (regla 6: sin decisiones de física aquí)
# ============================================================================
def _standard(nombre):
    """Standard name (key of _STANDARDS, any case) -> RegulatoryConfig (official preset)."""
    try:
        # «Peru» o « peru » escritos a mano valen igual que en la CLI
        preset = _STANDARDS[nombre.strip().lower() if isinstance(nombre, str) else nombre]
    except KeyError:
        raise ValueError(
            f"unknown standard '{nombre}' (valid: {', '.join(sorted(_STANDARDS))})"
        )
    return preset()


def _enum(cls, nombre, campo):
    """string -> member of enum `cls`; ValueError listing the valid options."""
    # Excel y la escritura a mano cambian mayúsculas: «developmentface» vale
    por_minuscula = {k.lower(): v for k, v in cls.__members__.items()}
    try:
        return por_minuscula[str(nombre).lower()]
    except KeyError:
        opciones = ", ".join(sorted(cls.__members__))
        raise ValueError(
            f"invalid value '{nombre}' for '{campo}' (valid: {opciones})"
        )


def _build(struct_cls, data, allowed, builders=None):
    """Instantiate struct_cls() and apply each key of `data`.

    A key outside `allowed` raises ValueError. A builder registered for the key
    (nested struct or enum) runs before the assignment. A wrong shape
    (a list where an object is expected, a wrong scalar type) also raises
    ValueError instead of a raw nanobind error."""
    builders = builders or {}
    if not isinstance(data, dict):
        raise ValueError(
            f"expected an object (dict) for {struct_cls.__name__}, "
            f"got {type(data).__name__}"
        )
    obj = struct_cls()
    for key, value in data.items():
        if key not in allowed:
            raise ValueError(
                f"unknown key '{key}' in {struct_cls.__name__} "
                f"(valid: {', '.join(sorted(allowed))})"
            )
        if key in builders:
            try:
                value = builders[key](value)
            except ValueError as e:
                # Propaga el error del sub-struct/enum anidado con la clave
                # contenedora al frente (ej. "blasting_params": ... en vez
                # de solo "BlastingParams": ...) para que el usuario ubique
                # de inmediato que parte de la entrada esta mal formada.
                raise ValueError(f"'{key}': {e}") from e
        try:
            setattr(obj, key, value)
            # A bool true/false would pass as 1/0 in a numeric field.
            if isinstance(value, bool) and not isinstance(getattr(obj, key), bool):
                raise TypeError
        except TypeError as e:
            raise ValueError(
                f"invalid value {value!r} for '{key}' in {struct_cls.__name__}"
            ) from e
    return obj


def _check_allowed(data, allowed, label):
    """Like `_build`, for request dicts that group several structs."""
    for key in data:
        if key not in allowed:
            raise ValueError(
                f"unknown key '{key}' in {label} "
                f"(valid: {', '.join(sorted(allowed))})"
            )


# ============================================================================
# Construccion de VentilationInput desde un dict (una fila de tabla)
# ============================================================================
def _build_diesel_fleet(items):
    fleet = ventpy.DieselFleet()
    for item in items:
        equip = _build(
            ventpy.DieselEquipment, item, _ALLOWED_DIESEL_EQUIPMENT,
            builders={
                "emission_tier": lambda v: _enum(
                    ventpy.EngineEmissionTier, v, "emission_tier"),
            },
        )
        fleet.add_equipment(equip)
    return fleet


def _build_ventilation_input(data):
    builders = {
        "zone_type": lambda v: _enum(ventpy.ZoneType, v, "zone_type"),
        "coal_airway": lambda v: _enum(ventpy.CoalAirway, v, "coal_airway"),
        "atmospheric": lambda v: _build(
            ventpy.AtmosphericParams, v, _ALLOWED_ATMOSPHERIC),
        "diesel_fleet": _build_diesel_fleet,
        "blasting_params": lambda v: _build(
            ventpy.BlastingParams, v, _ALLOWED_BLASTING,
            builders={
                "explosive_type": lambda x: _enum(
                    ventpy.ExplosiveType, x, "explosive_type"),
            },
        ),
        "dust_params": lambda v: _build(ventpy.DustParams, v, _ALLOWED_DUST),
        "thermal_params": lambda v: _build(
            ventpy.ThermalParams, v, _ALLOWED_THERMAL),
        "personnel": lambda v: _build(
            ventpy.PersonnelParams, v, _ALLOWED_PERSONNEL,
            builders={"activity": lambda x: _enum(
                ventpy.ActivityLevel, x, "activity")},
        ),
        "duct_params": lambda v: _build(
            ventpy.DuctParams, v, _ALLOWED_DUCT,
            builders={
                "duct_type": lambda x: _enum(ventpy.DuctType, x, "duct_type"),
                "quality": lambda x: _enum(
                    ventpy.InstallationQuality, x, "quality"),
            },
        ),
    }
    # Un atajo y su bloque a la vez: el núcleo se quedaría con uno sin avisar.
    for shortcut, block, field in (("num_workers", "personnel", "num_workers"),
                                   ("altitude_masl", "atmospheric", "altitude_masl"),
                                   ("leakage_factor", "duct_params", None)):
        inner = data.get(block) if isinstance(data, dict) else None
        if inner is not None and shortcut in data and isinstance(inner, dict) and (field is None or field in inner):
            other = block if field is None else f"{block}.{field}"
            raise ValueError(f"give '{shortcut}' or '{other}', not both")
    return _build(ventpy.VentilationInput, data, _ALLOWED_INPUT, builders=builders)


def _demand_report(result):
    return {
        "standard": result.standard.name,
        "zone_type": result.zone_type.name,
        "q_personnel_m3min": result.q_personnel_m3min,
        "q_diesel_m3min": result.q_diesel_m3min,
        "q_blasting_m3min": result.q_blasting_m3min,
        "q_dust_m3min": result.q_dust_m3min,
        "q_thermal_m3min": result.q_thermal_m3min,
        "q_velocity_m3min": result.q_velocity_m3min,
        "q_timber_m3min": result.q_timber_m3min,
        "q_temperature_m3min": result.q_temperature_m3min,
        "q_leakage_m3min": result.q_leakage_m3min,
        "governing_factor": result.governing_factor,
        "q_governing_m3min": result.q_governing_m3min,
        "q_at_fan_m3min": result.q_at_fan_m3min,
        "q_total_m3min": result.q_total_m3min,
        "q_total_m3s": result.q_total_m3s,
        "q_total_cfm": result.q_total_cfm,
        "face_area_m2": result.face_area_m2,
        "velocity_at_face_mps": result.velocity_at_face_mps,
        "velocity_ok": result.velocity_ok,
        "safety_factor_applied": result.safety_factor_applied,
        "warnings": list(result.warnings),
        "notes": result.notes,
    }


def _gas_limit_report(limit):
    return {
        "gas": limit.gas.name,
        "unit": limit.unit.name,
        "twa_8h": limit.twa_8h,
        "stel": limit.stel,
        "ceiling": limit.ceiling,
        "floor_min": limit.floor_min,
        "regulation_ref": limit.regulation_ref,
    }


# ============================================================================
# T2: Construccion de cobertura desde un dict (filas de tabla)
# ============================================================================
def _build_zone_measurement(data):
    return _build(
        ventpy.ZoneMeasurement, data, _ALLOWED_ZONE_MEASUREMENT,
        builders={
            "stations": lambda v: [
                _build(ventpy.AirflowStation, s, _ALLOWED_AIRFLOW_STATION)
                for s in v
            ],
        },
    )


def _build_zone_survey(data):
    return _build(
        ventpy.ZoneSurvey, data, _ALLOWED_ZONE_SURVEY,
        builders={
            "input": _build_ventilation_input,
            "measurement": _build_zone_measurement,
        },
    )


def _build_coverage_params(data):
    return _build(ventpy.CoverageParams, data, _ALLOWED_COVERAGE_PARAMS)


def _station_result_report(station):
    return {
        "station_id": station.station_id,
        "area_m2": station.area_m2,
        "velocity_mps": station.velocity_mps,
        "velocity_mpm": station.velocity_mpm,
        "q_station_m3min": station.q_station_m3min,
        "velocity_ok": station.velocity_ok,
        "warning": station.warning,
    }


def _coverage_status(zone):
    """Presentation label (OK/DEFICIT/...) derived from the flags the core
    already computed: a pure mapping, no physics."""
    if zone.deficit_m3min > 0.0:
        return "DEFICIT"
    if not zone.compliant:
        return "VELOCITY"
    if zone.overventilated:
        return "OVERVENTILATED"
    if zone.near_deficit_warning:
        return "WARNING"
    return "OK"


def _zone_coverage_report(zone):
    return {
        "zone_name": zone.zone_name,
        "status": _coverage_status(zone),
        "q_required_m3min": zone.q_required_m3min,
        "q_measured_m3min": zone.q_measured_m3min,
        "coverage_ratio": zone.coverage_ratio,
        "coverage_percent": zone.coverage_ratio * 100.0,
        "deficit_m3min": zone.deficit_m3min,
        "compliant": zone.compliant,
        "velocity_ok": zone.velocity_ok,
        "near_deficit_warning": zone.near_deficit_warning,
        "overventilated": zone.overventilated,
        "stations": [_station_result_report(s) for s in zone.stations],
        "regulation_ref": zone.regulation_ref,
    }


def _mine_coverage_report(result):
    return {
        "global_compliant": result.global_compliant,
        "all_zones_compliant": result.all_zones_compliant,
        "compliant": result.compliant,
        "q_required_total_m3min": result.q_required_total_m3min,
        "q_measured_total_m3min": result.q_measured_total_m3min,
        "coverage_ratio": result.coverage_ratio,
        "deficit_total_m3min": result.deficit_total_m3min,
        "warnings": list(result.warnings),
        "regulation_ref": result.regulation_ref,
        "zones": [_zone_coverage_report(z) for z in result.zones],
    }


# ============================================================================
# T2: Construccion de red (NetworkSolver) desde un dict (filas de tabla)
# ============================================================================
def _build_singularity(data):
    return _build(
        ventpy.AirwaySingularity, data, _ALLOWED_SINGULARITY,
        builders={
            "type": lambda v: _enum(ventpy.SingularityType, v, "type"),
        },
    )


def _build_airway(data):
    return _build(
        ventpy.AirwayParams, data, _ALLOWED_AIRWAY,
        builders={
            "lining": lambda v: _enum(ventpy.AirwayLining, v, "lining"),
            "singularities": lambda v: [_build_singularity(s) for s in v],
        },
    )


def _build_branch(data):
    return _build(
        ventpy.NetworkBranch, data, _ALLOWED_BRANCH,
        builders={"airway": _build_airway},
    )


def _build_network(branches_data):
    network = ventpy.NetworkDefinition()
    network.branches = [_build_branch(b) for b in branches_data]
    return network


def _build_solver_params(data):
    return _build(ventpy.SolverParams, data, _ALLOWED_SOLVER_PARAMS)


def _build_atmospheric(data):
    return _build(ventpy.AtmosphericParams, data, _ALLOWED_ATMOSPHERIC)


def _build_network_request(data):
    """{branches, solver, atmospheric} -> (NetworkDefinition, atm, SolverParams).

    Shared by the `network` subcommand and by `fan` in network mode."""
    _check_allowed(data, _ALLOWED_NETWORK_REQUEST, "network")
    network = _build_network(data.get("branches", []))
    atm = (_build_atmospheric(data["atmospheric"])
           if "atmospheric" in data else ventpy.AtmosphericParams())
    solver_params = (_build_solver_params(data["solver"])
                      if "solver" in data else ventpy.SolverParams())
    return network, atm, solver_params


def _branch_flow_report(branch):
    return {
        "branch_id": branch.branch_id,
        "from_node": branch.from_node,
        "to_node": branch.to_node,
        "r_ns2m8": branch.r_ns2m8,
        "q_m3min": branch.q_m3min,
        "pressure_drop_pa": branch.pressure_drop_pa,
        "fan_pressure_pa": branch.fan_pressure_pa,
        "velocity_mps": branch.velocity_mps,
        "warnings": list(branch.warnings),
    }


def _network_report(result):
    return {
        "converged": result.converged,
        "iterations": result.iterations,
        "max_residual_m3min": result.max_residual_m3min,
        "mesh_count": result.mesh_count,
        "node_count": result.node_count,
        "warnings": list(result.warnings),
        "biblio_ref": result.biblio_ref,
        "branches": [_branch_flow_report(b) for b in result.branches],
    }


# ============================================================================
# T2: Construccion de ventilador (FanCalculator) desde un dict (filas de tabla)
# ============================================================================
_FAN_POINT_FIELDS = ("q_m3min", "pressure_pa", "efficiency", "power_kw")


def _build_fan_curve_points(points):
    pts = []
    for i, pair in enumerate(points):
        if not 2 <= len(pair) <= 4:
            raise ValueError(
                f"invalid curve point at index {i} (expected "
                "[q_m3min, pressure_pa] plus optional efficiency and power_kw)"
            )
        point = ventpy.FanCurvePoint()
        for field, value in zip(_FAN_POINT_FIELDS, pair):
            if value is not None:
                setattr(point, field, value)
        pts.append(point)
    return pts


def _build_fan_curve(data):
    return _build(
        ventpy.FanCurve, data, _ALLOWED_FAN_CURVE,
        builders={"points": _build_fan_curve_points},
    )


def _build_fan_operating_params(data):
    return _build(
        ventpy.FanOperatingParams, data, _ALLOWED_FAN_OPERATING_PARAMS)


def _fan_operating_report(result):
    report = {
        "fan_id": result.fan_id,
        "q_m3min": result.q_m3min,
        "pressure_pa": result.pressure_pa,
        "air_density_kg_m3": result.air_density_kg_m3,
        "density_factor": result.density_factor,
        "in_curve_range": result.in_curve_range,
        "q_peak_m3min": result.q_peak_m3min,
        "pressure_peak_pa": result.pressure_peak_pa,
        "stall_ok": result.stall_ok,
        "stall_margin_actual": result.stall_margin_actual,
        "stall_margin_required": result.stall_margin_required,
        "converged": result.converged,
        "iterations": result.iterations,
        "warnings": list(result.warnings),
        "biblio_ref": result.biblio_ref,
    }
    if result.network is not None:
        report["network"] = _network_report(result.network)
    return report
