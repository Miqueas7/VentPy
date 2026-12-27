"""Batch calculation from tables.

Each function takes a table (a pandas DataFrame, or any iterable of dicts)
whose columns are the fields of the API structs, and returns a table of the
same kind: a DataFrame for a DataFrame, a list of dicts otherwise. Values
keep their type: `csv.DictReader` rows hold text, so convert the numbers
first. pandas is never imported here.

Columns
-------
- Flat names for the fields of the main struct (`num_workers`, `altitude_masl`).
- A dot for nested structs (`atmospheric.dry_bulb_temp_c`,
  `blasting_params.explosive_kg`, `airway.length_m`).
- An empty cell (None or NaN) means "not given": the default is kept. A row
  whose `blasting_params.*` cells are all empty has no blasting.
- An unknown column is an error before anything is calculated.

Rows are numbered from 1. All rows are checked first; a single ValueError
lists the invalid ones (up to 20).
"""
import calendar
import datetime
import math
import re
import statistics

import ventpy
from . import _schema as _s

__all__ = [
    "demand_table", "fleet_from_table", "fan_curve_from_table", "fan_family_from_table",
    "network_from_table", "network_table", "coverage_table", "balance_table",
    "first_deficit_year", "temperature_table", "first_temperature_years",
    "methane_table", "methane_calibration", "first_methane_deficit_years",
    "gauging_trend", "trend_summary", "compliance_table",
]

_MAX_LISTED = 20

# Structs anidados de VentilationInput que se llenan con columnas «struct.campo».
_INPUT_NESTED = {
    "atmospheric": _s._ALLOWED_ATMOSPHERIC,
    "blasting_params": _s._ALLOWED_BLASTING,
    "dust_params": _s._ALLOWED_DUST,
    "thermal_params": _s._ALLOWED_THERMAL,
    "personnel": _s._ALLOWED_PERSONNEL,
    "duct_params": _s._ALLOWED_DUCT,
}
# La flota llega en su propia tabla, no como columna.
_INPUT_FLAT = _s._ALLOWED_INPUT - set(_INPUT_NESTED) - {"diesel_fleet"}
_BRANCH_NESTED = {"airway": _s._ALLOWED_AIRWAY - {"singularities"}}
_BRANCH_FLAT = _s._ALLOWED_BRANCH - {"airway"}
_PARENT = {"scenario": "scenarios", "branch_id": "branches", "zone_name": "zones",
           "year": "years"}
# Columna propia de cada tabla, además de la clave (una mina, una norma: solo los
# escenarios llevan norma por fila).
_OWN_COLUMN = {"zones": "q_measured_m3min", "years": "q_supplied_m3min"}


def _records(table):
    """Table -> (list of dict rows, constructor for the output table)."""
    if hasattr(table, "to_dict") and hasattr(table, "columns"):
        return table.to_dict("records"), type(table)
    try:
        if isinstance(table, (str, bytes, dict)):
            raise TypeError
        return [dict(row) for row in table], list
    except (TypeError, ValueError):
        raise ValueError(
            "a table must be a pandas DataFrame or a list of dicts, one per row "
            f"(got {type(table).__name__})") from None


def _value(value):
    """Cell -> plain Python value, or None for an empty cell (None/NaN)."""
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()          # escalares de NumPy
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, str) and not value.strip():
        return None                   # celda en blanco de csv.DictReader
    return value


def _check_columns(rows, flat, nested, what):
    """Reject unknown columns before any calculation."""
    for column in dict.fromkeys(key for row in rows for key in row):
        head, _, field = str(column).partition(".")
        known = (head in flat) if not field else (field in nested.get(head, ()))
        if not known and field and head in nested:
            raise ValueError(
                f"unknown column '{column}' in the {what} table (valid for '{head}': "
                f"{', '.join(f'{head}.{name}' for name in sorted(nested[head]))})")
        if not known:
            nested_part = (f"; nested as 'struct.field': {', '.join(sorted(nested))}"
                           if nested else "")
            raise ValueError(
                f"unknown column '{column}' in the {what} table (valid: "
                f"{', '.join(sorted(flat))}{nested_part})")


def _nest(row, skip=()):
    """Flat row -> nested dict as the JSON schema expects, without empty cells."""
    data = {}
    for column, raw in row.items():
        value = _value(raw)
        if value is None or column in skip:
            continue
        head, _, field = str(column).partition(".")
        if field:
            data.setdefault(head, {})[field] = value
        else:
            data[head] = value
    return data


def _raise_invalid(errors):
    if not errors:
        return
    shown = "".join(f"\n  row {n}: {msg}" for n, msg in errors[:_MAX_LISTED])
    more = len(errors) - _MAX_LISTED
    noun = "invalid row" if len(errors) == 1 else "invalid rows"
    raise ValueError(
        f"{len(errors)} {noun}:{shown}" + (f"\n  ... and {more} more" if more > 0 else ""))


def _per_row(items, action):
    """Apply `action` to every item, collecting the ValueError of each row."""
    results, errors = [], []
    for number, item in enumerate(items, start=1):
        try:
            results.append(action(item))
        except (ValueError, TypeError) as exc:
            results.append(None)
            errors.append((number, str(exc)))
    _raise_invalid(errors)
    return results


def _group(rows, key, what, known):
    """Rows of a child table grouped by `key`; unknown parents are an error."""
    groups = {}
    for row in rows:
        if _value(row.get(key)) is None:
            raise ValueError(f"the {what} table needs a '{key}' column in every row")
        groups.setdefault(row[key], []).append(
            {k: v for k, v in row.items() if k != key})
    orphans = [str(k) for k in groups if k not in known]
    if orphans:
        raise ValueError(f"{what} for unknown {_PARENT[key]}: {', '.join(orphans)}")
    return groups


def _flat(report):
    """Report dict -> one table row: lists of warnings become one text cell."""
    return {k: " | ".join(v) if k == "warnings" else v
            for k, v in report.items() if not isinstance(v, list) or k == "warnings"}


def _inputs(rows, fleet, key, what):
    """Rows + optional fleet table -> list of (VentilationInput, row)."""
    extra = {key, _OWN_COLUMN.get(what, "standard")}
    _check_columns(rows, _INPUT_FLAT | extra, _INPUT_NESTED, what)
    fleets = {}
    if fleet is not None:
        fleet_rows, _ = _records(fleet)
        if any(_value(row.get(key)) is None for row in rows):
            raise ValueError(
                f"a fleet table needs a '{key}' column in the {what} table")
        names = [row[key] for row in rows]
        twice = next((n for n in names if names.count(n) > 1), None)
        if twice is not None:   # cada fila repetida recibiría la flota entera
            raise ValueError(
                f"{key} '{twice}' is repeated in the {what} table: with a fleet table "
                f"each row needs its own {key}")
        _check_columns(fleet_rows, _s._ALLOWED_DIESEL_EQUIPMENT | {key}, {}, "fleet")
        fleets = _group(fleet_rows, key, "fleet rows", {row[key] for row in rows})

    def build(row):
        data = _nest(row, skip=(key, "standard", *_OWN_COLUMN.values()))
        if _value(row.get(key)) in fleets:
            data["diesel_fleet"] = [_nest(item) for item in fleets[row[key]]]
        return _s._build_ventilation_input(data)

    return _per_row(rows, build)


def _demand(scenarios, fleet, standard):
    """(output rows, table constructor, core results) of `demand_table`."""
    rows, make = _records(scenarios)
    inputs = _inputs(rows, fleet, "scenario", "scenarios")
    configs = _per_row(rows, lambda row: _s._standard(_value(row.get("standard")) or standard))

    def solve(item):
        vent_input, config = item
        return ventpy.VentilationGovernor(config).calculate_total_demand(vent_input)

    results = _per_row(zip(inputs, configs), solve)
    out = [{"scenario": row.get("scenario", number), **_flat(_s._demand_report(result))}
           for number, (row, result) in enumerate(zip(rows, results), start=1)]
    return out, make, results


def demand_table(scenarios, fleet=None, standard="peru"):
    """Total ventilation demand, one row per scenario.

    `scenarios` has the VentilationInput columns, plus two optional ones:
    `scenario` (a label, required when `fleet` is given) and `standard`
    (peru, chile, colombia or mexico; overrides the `standard` argument for
    that row). `fleet` is a second table with a `scenario` column and the
    DieselEquipment columns: each row is one machine of that scenario.

    Returns `scenario` plus the fields of the demand result; the warnings of
    a row are joined with " | ".
    """
    out, make, _ = _demand(scenarios, fleet, standard)
    return make(out)


def fleet_from_table(rows):
    """Table with the DieselEquipment columns -> DieselFleet (one row, one machine)."""
    records, _ = _records(rows)
    _check_columns(records, _s._ALLOWED_DIESEL_EQUIPMENT, {}, "fleet")
    _per_row(records, lambda row: _s._build_diesel_fleet([_nest(row)]))   # errores por fila
    return _s._build_diesel_fleet([_nest(row) for row in records])


_FAN_COLUMNS = set(_s._FAN_POINT_FIELDS)


def _fan_points(records):
    def point(row):
        if _value(row.get("q_m3min")) is None or _value(row.get("pressure_pa")) is None:
            raise ValueError("a fan curve row needs q_m3min and pressure_pa")
        return [_value(row.get(field)) for field in _s._FAN_POINT_FIELDS]
    return _per_row(records, point)


def fan_curve_from_table(rows, fan_id="", rated_density_kg_m3=None, diameter_m=None,
                         speed_rpm=None):
    """Table with `q_m3min` and `pressure_pa` columns -> FanCurve.

    Optional columns: `efficiency` (a fraction, 0.78 for 78 %) and `power_kw`,
    on every row or on none. `diameter_m` and `speed_rpm` are the catalog size
    the curve was measured at; the design by similarity needs them.
    """
    records, _ = _records(rows)
    _check_columns(records, _FAN_COLUMNS, {}, "fan curve")
    data = {"fan_id": fan_id, "points": _fan_points(records)}
    for key, value in (("rated_density_kg_m3", rated_density_kg_m3),
                       ("diameter_m", diameter_m), ("speed_rpm", speed_rpm)):
        if value is not None:
            data[key] = value
    curve = _s._build_fan_curve(data)
    ventpy.FanCalculator.pressure_at(curve, curve.points[0].q_m3min, 1.2)   # valida la curva
    return curve


def fan_family_from_table(rows, diameter_m=None, speed_rpm=None, rated_density_kg_m3=None):
    """Table of a fan family -> list of FanCurve, one per `fan_id` (table order).

    A family is one fan at several blade angles: each `fan_id` (for example
    "AX-001 30°") is one curve, with the columns of `fan_curve_from_table`.
    All the curves share the catalog `diameter_m` and `speed_rpm`, which the
    design by similarity needs.
    """
    records, _ = _records(rows)
    _check_columns(records, _FAN_COLUMNS | {"fan_id"}, {}, "fan family")
    groups = {}
    for number, row in enumerate(records, start=1):
        if _value(row.get("fan_id")) is None:
            raise ValueError(f"the fan family table needs a 'fan_id' in every row (row {number})")
        groups.setdefault(str(row["fan_id"]), []).append(
            {k: v for k, v in row.items() if k != "fan_id"})
    family = []
    for fan_id, group in groups.items():
        try:
            family.append(fan_curve_from_table(group, fan_id, rated_density_kg_m3,
                                               diameter_m, speed_rpm))
        except ValueError as exc:
            if f"fan '{fan_id}'" in str(exc):   # el núcleo ya nombra el ventilador
                raise
            raise ValueError(f"fan '{fan_id}': {exc}") from None
    return family


def network_from_table(branches, singularities=None):
    """Branch table (+ optional singularity table) -> NetworkDefinition.

    `branches` has the NetworkBranch columns and `airway.*` for the airway
    geometry. `singularities` has a `branch_id` column and the
    AirwaySingularity columns: each row is one shock loss of that branch.
    """
    rows, _ = _records(branches)
    _check_columns(rows, _BRANCH_FLAT, _BRANCH_NESTED, "branches")
    shocks = {}
    if singularities is not None:
        shock_rows, _ = _records(singularities)
        _check_columns(shock_rows, _s._ALLOWED_SINGULARITY | {"branch_id"}, {}, "singularities")
        shocks = _group(shock_rows, "branch_id", "singularities",
                        {row.get("branch_id") for row in rows})

    def build(row):
        data = _nest(row)
        if row.get("branch_id") in shocks:
            data.setdefault("airway", {})["singularities"] = [
                _nest(item) for item in shocks[row["branch_id"]]]
        return _s._build_branch(data)

    network = ventpy.NetworkDefinition()
    network.branches = _per_row(rows, build)
    return network


def _struct(value, build, default):
    """None -> default struct; dict -> built struct; a struct is used as is."""
    if value is None:
        return default()
    return build(value) if isinstance(value, dict) else value


def _network(branches, singularities, solver, atmospheric, standard):
    """(output rows, table constructor, NetworkSolveResult) of `network_table`."""
    _, make = _records(branches)
    network = network_from_table(branches, singularities)
    result = ventpy.NetworkSolver.solve(
        network,
        _struct(atmospheric, _s._build_atmospheric, ventpy.AtmosphericParams),
        _struct(solver, _s._build_solver_params, ventpy.SolverParams),
        _s._standard(standard))
    out = [{**_flat(_s._branch_flow_report(branch)), "converged": result.converged}
           for branch in result.branches]
    return out, make, result


def network_table(branches, singularities=None, solver=None, atmospheric=None,
                  standard="peru"):
    """Solve a network given as tables; one row per branch.

    `solver` and `atmospheric` are dicts (field: value) or SolverParams /
    AtmosphericParams objects. Every row carries the `converged` flag of the
    solution: check it before using the flows.
    """
    out, make, _ = _network(branches, singularities, solver, atmospheric, standard)
    return make(out)


def coverage_table(zones, stations=None, standard="peru", params=None, fleet=None):
    """Required vs measured airflow, one row per zone.

    `zones` has a `zone_name` column, the VentilationInput columns and,
    optionally, `q_measured_m3min`. `stations` has a `zone_name` column and
    the AirflowStation columns (`station_id`, `area_m2`, `velocity_mps`):
    the stations of a zone add up. `fleet` is a table with a `zone_name`
    column and the DieselEquipment columns. `params` is a dict or a
    CoverageParams object.
    """
    out, make, _ = _coverage(zones, stations, standard, params, fleet)
    return make(out)


def _coverage(zones, stations, standard, params, fleet):
    """(output rows, table constructor, MineCoverageResult) of `coverage_table`."""
    rows, make = _records(zones)
    if any(_value(row.get("zone_name")) is None for row in rows):
        raise ValueError("the zones table needs a 'zone_name' column in every row")
    inputs = _inputs(rows, fleet, "zone_name", "zones")
    by_zone = {}
    if stations is not None:
        station_rows, _ = _records(stations)
        _check_columns(station_rows, _s._ALLOWED_AIRFLOW_STATION | {"zone_name"}, {}, "stations")
        by_zone = _group(station_rows, "zone_name", "stations",
                         {row["zone_name"] for row in rows})

    def survey(item):
        row, vent_input = item
        measurement = {"zone_name": row["zone_name"]}
        if _value(row.get("q_measured_m3min")) is not None:
            measurement["q_measured_m3min"] = _value(row["q_measured_m3min"])
        if row["zone_name"] in by_zone:
            measurement["stations"] = [_nest(s) for s in by_zone[row["zone_name"]]]
        zone = ventpy.ZoneSurvey()
        zone.zone_name = row["zone_name"]
        zone.input = vent_input
        zone.measurement = _s._build_zone_measurement(measurement)
        return zone

    surveys = _per_row(zip(rows, inputs), survey)
    result = ventpy.CoverageCalculator.analyze_survey(
        surveys, _s._standard(standard),
        _struct(params, _s._build_coverage_params, ventpy.CoverageParams))
    return [_flat(_s._zone_coverage_report(zone)) for zone in result.zones], make, result


def _year(raw):
    """Cell -> whole year (2027). A date is an error: the plan goes year by year."""
    value = _value(raw)
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            value = None            # 01/15/2027, 2027-01-15
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not float(value).is_integer():
        raise ValueError(f"year must be a whole year such as 2027 (got {raw!r}): "
                         "the mine plan goes year by year, not by date")
    return int(value)


def _supplied(raw):
    value = _value(raw)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"q_supplied_m3min must be a number >= 0 (got {raw!r}): the "
                         "airflow the fans supply that year")
    return float(value)


def _balance(years, fleet, standard):
    """(output rows ordered by year, table constructor) of `balance_table`."""
    rows, make = _records(years)
    rows = _per_row(rows, lambda row: {**row, "year": _year(row.get("year")),
                                       "q_supplied_m3min": _supplied(row.get("q_supplied_m3min"))})
    names = [row["year"] for row in rows]
    twice = next((y for y in names if names.count(y) > 1), None)
    if twice is not None:
        raise ValueError(f"year {twice} is repeated in the years table: one row per year")
    if fleet is not None:
        fleet_rows, _ = _records(fleet)
        fleet = _per_row(fleet_rows, lambda row: {**row, "year": _year(row.get("year"))})
    inputs = _inputs(rows, fleet, "year", "years")
    governor = ventpy.VentilationGovernor(_s._standard(standard))
    results = _per_row(inputs, governor.calculate_total_demand)
    out = []
    for row, result in sorted(zip(rows, results), key=lambda pair: pair[0]["year"]):
        required, supplied = result.q_total_m3min, row["q_supplied_m3min"]
        out.append({
            "year": row["year"],
            "q_required_m3min": required,
            "q_supplied_m3min": supplied,
            "coverage_pct": 100.0 * supplied / required,
            "difference_m3min": supplied - required,
            "in_deficit": supplied < required,
            "governing_factor": result.governing_factor,
            "warnings": " | ".join(result.warnings),
        })
    return out, make


def balance_table(years, fleet=None, standard="peru"):
    """Projected airflow balance of the mine plan, one row per year.

    `years` has a `year` column (a whole year such as 2027, once each), a
    `q_supplied_m3min` column (the airflow the fans supply that year, from the
    network model or the design) and the VentilationInput columns of that
    year. `fleet` is a table with a `year` column and the DieselEquipment
    columns: each row is one machine of that year. One standard for the whole
    plan.

    Returns, ordered by year: `year`, `q_required_m3min` (the total demand),
    `q_supplied_m3min`, `coverage_pct`, `difference_m3min` (supplied minus
    required), `in_deficit`, `governing_factor` and `warnings`. It is a
    projection (engineering criterion), not a compliance verdict for years
    to come; `first_deficit_year` gives the first year in deficit.
    """
    out, make = _balance(years, fleet, standard)
    return make(out)


def first_deficit_year(balance):
    """First year in deficit of a `balance_table` result, or None."""
    rows, _ = _records(balance)
    return next((int(row["year"]) for row in sorted(rows, key=lambda r: r["year"])
                 if row["in_deficit"]), None)


# --- Temperatura de roca y aire por año (P2) ---------------------------------------
_TEMPERATURE_KEY = ("year", "zone", "q_supplied_m3min")
_ROCK_DEFAULTS = {"virgin_rock_temp_c": "virgin rock temperature at the surface",
                  "geothermal_gradient_c_per_100m": "geothermal gradient"}


def _airflow(raw):
    value = _value(raw)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError(f"q_supplied_m3min must be a number > 0 (got {raw!r}): the "
                         "airflow that reaches the zone that year")
    return float(value)


def _temperature(years, standard):
    """(output rows ordered by year and zone, table constructor) of `temperature_table`."""
    rows, make = _records(years)
    # las demás columnas de la demanda se aceptan para usar la misma hoja del plan
    _check_columns(rows, _INPUT_FLAT | set(_TEMPERATURE_KEY), _INPUT_NESTED, "years")
    config = _s._standard(standard)
    default = ventpy.ThermalParams()

    def project(row):
        year, zone = _year(row.get("year")), str(_value(row.get("zone")) or "")
        data = _nest(row)
        params = _s._build(ventpy.ThermalParams, data.get("thermal_params", {}),
                           _s._ALLOWED_THERMAL)
        atm = _s._build(ventpy.AtmosphericParams, data.get("atmospheric", {}),
                        _s._ALLOWED_ATMOSPHERIC)
        result = ventpy.project_thermal(params, atm, _airflow(row.get("q_supplied_m3min")),
                                        config)
        missing = [f"{text} {getattr(default, field)}"
                   for field, text in _ROCK_DEFAULTS.items()
                   if field not in data.get("thermal_params", {})]
        warnings = list(result.warnings)
        if missing:
            warnings.insert(0, f"not given, default used: {', '.join(missing)} "
                               "(C, C/100 m); use measured values")
        return {"year": year, "zone": zone, "depth_m": params.depth_below_surface_m,
                "rock_temp_c": result.rock_temp_c, "inlet_temp_c": result.inlet_temp_c,
                "heat_rise_c": result.heat_rise_c, "air_temp_c": result.air_temp_c,
                "band": result.band, "regulation_ref": result.regulation_ref,
                "warnings": " | ".join(warnings)}

    out = _per_row(rows, project)
    keys = [(r["year"], r["zone"]) for r in out]
    twice = next((k for k in keys if keys.count(k) > 1), None)
    if twice is not None:
        raise ValueError(f"year {twice[0]} zone '{twice[1]}' is repeated in the years "
                         "table: one row per year and zone")
    return sorted(out, key=lambda r: (r["year"], r["zone"])), make


def temperature_table(years, standard="peru"):
    """Projected rock and air temperatures of the mine plan, one row per year and zone.

    `years` has a `year` column (a whole year such as 2027), an optional `zone`
    column, a `q_supplied_m3min` column (> 0, the airflow that reaches the zone
    that year) and the `thermal_params.*` and `atmospheric.*` columns of the
    demand table: depth, rock temperature at the surface, geothermal gradient,
    autocompression, heat from equipment and oxidation in kW, intake dry bulb
    and altitude. The other demand columns are accepted and ignored, so the
    sheet of the mine plan serves as it is. Without a rock temperature or a
    gradient the defaults are used, with a warning.

    Returns, ordered by year and zone: `year`, `zone`, `depth_m`,
    `rock_temp_c`, `inlet_temp_c` (after autocompression), `heat_rise_c`,
    `air_temp_c`, `band` ('below 24 C', '24-29 C' or 'above 29 C'),
    `regulation_ref` and `warnings`. The air leaves out the heat from the rock,
    so it is a lower bound. It is a projection (engineering criterion): above
    29 C it refers to a WBGT heat stress assessment, it is not a compliance
    verdict. `first_temperature_years` gives, by zone, the first year of each band.
    """
    out, make = _temperature(years, standard)
    return make(out)


def first_temperature_years(temperatures):
    """By zone, the first year at 24 C or more and the first year above 29 C (or None)."""
    rows, _ = _records(temperatures)
    first = {}
    for row in sorted(rows, key=lambda r: r["year"]):
        zone = first.setdefault(row["zone"], {"from_24_c": None, "above_29_c": None})
        if row["band"] != "below 24 C" and zone["from_24_c"] is None:
            zone["from_24_c"] = int(row["year"])
        if row["band"] == "above 29 C" and zone["above_29_c"] is None:
            zone["above_29_c"] = int(row["year"])
    return first


# --- Metano en minas de carbón (P4) ----------------------------------------------
_METHANE_COLUMNS = {"year", "zone", "site", "production_t_day", "specific_emission_m3_t",
                    "intake_ch4_pct", "peak_factor", "q_supplied_m3min"}
_CALIBRATION_NEEDS = ("production_t_day", "q_return_m3min", "return_ch4_pct")


def _number(row, column, required=True, default=None):
    """Cell -> float; a missing required cell or text is an error naming the column."""
    value = _value(row.get(column))
    if value is None:
        if required:
            raise ValueError(f"'{column}' is required in every row")
        return default
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            value = None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"'{column}' must be a number (got {row.get(column)!r})")
    return float(value)


def _methane(years, standard):
    """(output rows ordered by year and zone, table constructor) of `methane_table`."""
    rows, make = _records(years)
    _check_columns(rows, _METHANE_COLUMNS, {}, "years")
    config = _s._standard(standard)

    def project(row):
        year, zone = _year(row.get("year")), str(_value(row.get("zone")) or "")
        p = ventpy.MethaneParams()
        p.site = _s._enum(ventpy.MethaneSite, _value(row.get("site")) or "Face", "site")
        p.production_t_day = _number(row, "production_t_day")
        p.specific_emission_m3_t = _number(row, "specific_emission_m3_t")
        p.intake_ch4_pct = _number(row, "intake_ch4_pct", False, 0.0)
        p.peak_factor = _number(row, "peak_factor", False, 1.0)
        supplied = _number(row, "q_supplied_m3min", False)
        if supplied is not None:
            p.q_supplied_m3min = _airflow(supplied)
        r = ventpy.project_methane(p, config)
        given = r.has_supplied
        return {"year": year, "zone": zone, "site": p.site.name,
                "emission_m3min": r.emission_m3min, "q_dilution_m3min": r.q_dilution_m3min,
                "limit_pct": r.limit_pct,
                "q_supplied_m3min": supplied if given else None,
                "concentration_pct": r.concentration_pct if given else None,
                "coverage_pct": r.coverage_pct if given else None,
                "in_deficit": r.in_deficit if given else None,
                "category": r.category, "regulation_ref": r.regulation_ref,
                "warnings": " | ".join(r.warnings)}

    out = _per_row(rows, project)
    keys = [(r["year"], r["zone"]) for r in out]
    twice = next((k for k in keys if keys.count(k) > 1), None)
    if twice is not None:
        raise ValueError(f"year {twice[0]} zone '{twice[1]}' is repeated in the years "
                         "table: one row per year and zone")
    return sorted(out, key=lambda r: (r["year"], r["zone"])), make


def methane_table(years, standard="peru"):
    """Projected methane emission and dilution airflow of a coal mine, one row per year and zone.

    `years` has a `year` column (a whole year such as 2027), and optionally
    `zone` (a face or return, as text) and `site` ('Face', 'StopeReturn' or
    'MainReturn', default 'Face'). It needs `production_t_day` (the production
    that gives off methane there) and `specific_emission_m3_t` (measured, see
    `methane_calibration`). Optional: `intake_ch4_pct` (default 0),
    `peak_factor` (peak over mean emission, default 1.0 with a warning) and
    `q_supplied_m3min` (the airflow that reaches the site that year).

    Returns, ordered by year and zone: `year`, `zone`, `site`,
    `emission_m3min`, `q_dilution_m3min` (the airflow that keeps the peak
    under the limit), `limit_pct`, and with a supplied airflow
    `q_supplied_m3min`, `concentration_pct`, `coverage_pct` and `in_deficit`
    (empty without it); `category` (indicative, Colombia only),
    `regulation_ref` and `warnings`. The limits are those of each standard for
    the site. It is a projection (engineering criterion), not a compliance
    verdict; `first_methane_deficit_years` gives, by zone, the first year in deficit.
    """
    out, make = _methane(years, standard)
    return make(out)


def methane_calibration(measurements):
    """Measured specific methane emission of each row, added as `specific_emission_m3_t`.

    Each row needs `production_t_day` (while the return was measured),
    `q_return_m3min` and `return_ch4_pct`; `intake_ch4_pct` is optional
    (default 0). Other columns (zone, date...) are kept as they are.
    Specific emission [m3/t] = return airflow x methane rise / 100 / (t/day / 1440).
    """
    rows, make = _records(measurements)

    def calibrate(row):
        needed = [_number(row, column) for column in _CALIBRATION_NEEDS]
        emission = ventpy.methane_specific_emission(
            *needed, _number(row, "intake_ch4_pct", False, 0.0))
        return {**row, "specific_emission_m3_t": emission}

    return make(_per_row(rows, calibrate))


def first_methane_deficit_years(methane):
    """By zone, the first year whose supplied airflow does not dilute the methane (or None)."""
    rows, _ = _records(methane)
    first = {}
    for row in sorted(rows, key=lambda r: r["year"]):
        first.setdefault(row["zone"], None)
        if _value(row.get("in_deficit")) is True and first[row["zone"]] is None:
            first[row["zone"]] = int(row["year"])
    return first


# --- Energía y costo de la ventilación (P5) ---------------------------------------
_ENERGY_COLUMNS = {"year", "fan", "q_m3min", "pressure_pa", "efficiency", "hours_per_year",
                   "tariff_per_kwh", "q_required_m3min"}
_ENERGY_DEFAULTS = ("efficiency", "hours_per_year")


def _energy(fans, currency):
    """(output rows ordered by year and fan, table constructor) of `energy_table`."""
    if not isinstance(currency, str) or not currency.strip():
        raise ValueError(f"currency must be a text such as 'USD' (got {currency!r})")
    rows, make = _records(fans)
    _check_columns(rows, _ENERGY_COLUMNS, {}, "fans")
    default = ventpy.FanEnergyParams()

    def project(row):
        year, fan = _year(row.get("year")), str(_value(row.get("fan")) or "")
        p = ventpy.FanEnergyParams()
        p.q_m3min = _number(row, "q_m3min")
        p.pressure_pa = _number(row, "pressure_pa")
        missing = []
        for field in _ENERGY_DEFAULTS:
            value = _number(row, field, False)
            if value is None:
                missing.append(f"{field} {getattr(default, field):g}")
            else:
                setattr(p, field, value)
        tariff = _number(row, "tariff_per_kwh", False)
        p.tariff_per_kwh = tariff or 0.0
        p.q_required_m3min = _number(row, "q_required_m3min", False, 0.0)
        r = ventpy.project_fan_energy(p)
        warnings = list(r.warnings)
        if missing:
            warnings.insert(0, f"not given, default used: {', '.join(missing)}; "
                               "use the values of your fan")
        vfd = r.has_vfd
        return {"year": year, "fan": fan, "q_m3min": p.q_m3min, "pressure_pa": p.pressure_pa,
                "efficiency": p.efficiency, "hours_per_year": p.hours_per_year,
                "power_kw": r.power_kw, "energy_mwh": r.energy_mwh,
                "tariff_per_kwh": tariff if r.has_cost else None,
                "cost": r.cost if r.has_cost else None, "currency": currency.strip(),
                "vfd_speed_pct": r.vfd_speed_pct if vfd else None,
                "vfd_power_kw": r.vfd_power_kw if vfd else None,
                "vfd_energy_mwh": r.vfd_energy_mwh if vfd else None,
                "vfd_cost": r.vfd_cost if vfd and r.has_cost else None,
                "warnings": " | ".join(warnings)}

    out = _per_row(rows, project)
    keys = [(r["year"], r["fan"]) for r in out]
    twice = next((k for k in keys if keys.count(k) > 1), None)
    if twice is not None:
        raise ValueError(f"year {twice[0]} fan '{twice[1]}' is repeated in the fans table: "
                         "one row per year and fan")
    return sorted(out, key=lambda r: (r["year"], r["fan"])), make


def energy_table(fans, currency="USD"):
    """Projected power, energy and cost of each fan, one row per year and fan.

    `fans` has a `year` column (a whole year such as 2027), optionally `fan`
    (its name), and the operating point of that year: `q_m3min` and
    `pressure_pa` (from the network model). Optional: `efficiency` (overall,
    fan x motor x drive, default 0.65) and `hours_per_year` (default 8760),
    both with a warning when missing; `tariff_per_kwh` (without it there is no
    cost: no tariff is assumed) and `q_required_m3min` (the airflow the mine
    needs that year, for the VFD scenario). One `currency` for the whole plan.

    Returns, ordered by year and fan: the inputs used, `power_kw`
    = (Q/60) x dp / efficiency / 1000, `energy_mwh`, `tariff_per_kwh`, `cost`,
    `currency`, and with a required airflow at or below the delivered one the
    VFD scenario by the affinity laws: `vfd_speed_pct` (required / delivered),
    `vfd_power_kw` (power x speed^3), `vfd_energy_mwh` and `vfd_cost`; then
    `warnings`. It is a projection (engineering criterion): no standard
    requires it. `energy_totals` adds the fans of each year.
    """
    out, make = _energy(fans, currency)
    return make(out)


def energy_totals(energy):
    """Sum of all fans per year: power, energy, cost and the same with VFDs where they apply.

    `cost` is empty for a year where a fan has no tariff; `vfd_energy_mwh` and
    `vfd_cost` are empty for a year with no VFD scenario (fans without one
    count with their own energy).
    """
    rows, make = _records(energy)
    years = {}
    for row in rows:
        years.setdefault(int(row["year"]), []).append(row)

    def total(items, column):
        values = [_value(r.get(column)) for r in items]
        return None if any(v is None for v in values) else sum(values)

    out = []
    for year in sorted(years):
        items = years[year]
        has_vfd = any(_value(r.get("vfd_energy_mwh")) is not None for r in items)

        def with_vfd(column, plain):
            values = [_value(r.get(column)) if _value(r.get(column)) is not None
                      else _value(r.get(plain)) for r in items]
            return None if not has_vfd or any(v is None for v in values) else sum(values)

        out.append({"year": year, "power_kw": total(items, "power_kw"),
                    "energy_mwh": total(items, "energy_mwh"), "cost": total(items, "cost"),
                    "vfd_energy_mwh": with_vfd("vfd_energy_mwh", "energy_mwh"),
                    "vfd_cost": with_vfd("vfd_cost", "cost"),
                    "currency": str(_value(items[0].get("currency")) or "")})
    return make(out)


# --- Pronóstico de gases a corto plazo (P6) ----------------------------------------
_GAS_COLUMNS = {"time", "sensor", "gas", "value", "unit"}
_US_DATETIME = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?")
_NOT_AN_ALARM = ("SHORT-TERM FORECAST (engineering criterion): not an alarm system; act on "
                 "the readings and the alarms of the monitoring system")
_PPM_PER_PCT = 10000.0


def _datetime(raw):
    """Cell -> datetime. Text only as MM/DD/YYYY HH:MM[:SS] (American); datetimes as they are."""
    value = _value(raw)
    if isinstance(value, datetime.datetime):     # pandas Timestamp too
        return datetime.datetime(value.year, value.month, value.day, value.hour,
                                 value.minute, value.second)
    match = _US_DATETIME.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValueError(f"time must be MM/DD/YYYY HH:MM, e.g. 03/25/2027 14:30 (got {raw!r})")
    month, day, year, hour, minute = map(int, match.groups()[:5])
    second = int(match.group(6) or 0)
    if month > 12 and day <= 12:
        raise ValueError(f"time {value!r} looks like DD/MM/YYYY; write it as MM/DD/YYYY "
                         f"({day:02d}/{month:02d}/{year})")
    try:
        return datetime.datetime(year, month, day, hour, minute, second)
    except ValueError:
        raise ValueError(f"time {value!r} is not a valid date and time (MM/DD/YYYY HH:MM)") \
            from None


def _gas_limit(standard, gas):
    """(limit, kind, unit, reference) of a gas: ceiling, else STEL, else 8 h TWA."""
    if gas == ventpy.GasType.O2:
        raise ValueError("gas O2 is not forecast: its limit is a minimum")
    g = ventpy.lmp_for(standard, gas)
    kind, limit = next((k, v) for k, v in (("ceiling", g.ceiling), ("STEL", g.stel),
                                           ("TWA 8 h", g.twa_8h)) if v is not None)
    unit = "ppm" if g.unit == ventpy.ConcentrationUnit.PPM else "%"
    return limit, kind, unit, g.regulation_ref


def _gas_reading(row, standard):
    """One reading -> (sensor, gas name, time, value in the unit of the limit, limit info)."""
    sensor = str(_value(row.get("sensor")) or "")
    gas = _s._enum(ventpy.GasType, _value(row.get("gas")), "gas")
    limit = _gas_limit(standard, gas)
    value = _number(row, "value")
    if value < 0:
        raise ValueError(f"value must be 0 or more (got {row.get('value')!r})")
    unit = str(_value(row.get("unit")) or limit[2]).strip().lower()
    if unit not in ("ppm", "%"):
        raise ValueError(f"unit must be 'ppm' or '%' (got {row.get('unit')!r})")
    if unit != limit[2]:
        value = value * _PPM_PER_PCT if unit == "%" else value / _PPM_PER_PCT
    return sensor, gas.name, _datetime(row.get("time")), value, limit


def _gas_series(readings, standard):
    """{(sensor, gas): (sorted [(time, value)], limit info)}, checking repeated times."""
    rows, make = _records(readings)
    _check_columns(rows, _GAS_COLUMNS, {}, "readings")
    series = {}
    for sensor, gas, time, value, limit in _per_row(rows, lambda r: _gas_reading(r, standard)):
        series.setdefault((sensor, gas), ([], limit))[0].append((time, value))
    for (sensor, gas), (points, _) in series.items():
        points.sort()
        twice = next((a for a, b in zip(points, points[1:]) if a[0] == b[0]), None)
        if twice is not None:
            raise ValueError(f"time {twice[0]:%m/%d/%Y %H:%M} is repeated for sensor "
                             f"'{sensor}' gas {gas}: one reading per time")
    return series, make


def _segment(points):
    """(readings after the last gap, step in seconds, gap warning or '')."""
    gaps = [(b[0] - a[0]).total_seconds() for a, b in zip(points, points[1:])]
    step = sorted(gaps)[len(gaps) // 2] if gaps else 0.0
    last = max((i for i, g in enumerate(gaps) if g > 1.5 * step), default=None)
    if last is None:
        return points, step, ""
    used = points[last + 1:]
    return used, step, (f"gap of {gaps[last] / 60:g} min before {used[0][0]:%m/%d/%Y %H:%M}: "
                        f"only the {len(used)} readings after it are used")


def gas_forecast(readings, horizon_min=60, confidence=0.95, standard="peru"):
    """Short-term forecast of each gas sensor, one row per forecast step.

    `readings` has `time` (MM/DD/YYYY HH:MM, or a datetime), `gas` ('CO',
    'CH4', 'NO2'...), `value`, and optionally `sensor` (its name) and `unit`
    ('ppm' or '%'; default the unit of the limit). One series per sensor and
    gas, evenly spaced (the step is the median interval; after a gap longer
    than 1.5 steps only the readings after it are used, with a warning), 12
    readings or more.

    Each series is forecast by Holt's exponential smoothing (level and trend,
    alpha and beta fitted on a grid) for the next `horizon_min` minutes, with
    the prediction band at `confidence`. The limit is the one of the standard
    for the gas: its ceiling, else its STEL, else its 8 h TWA (with a warning).

    Returns, ordered by sensor, gas and time: `sensor`, `gas`, `time`, `step`,
    `forecast`, `lower`, `upper` (in the unit of the limit, never below 0),
    `limit`, `limit_kind`, `unit`, `alpha`, `beta`, `readings_used`,
    `regulation_ref` and `warnings`. A projection of the trend (engineering
    criterion), NOT an alarm system; `first_gas_crossings` gives, by sensor and
    gas, the first time the forecast and its upper band reach the limit.
    """
    horizon = _value(horizon_min)
    if isinstance(horizon, bool) or not isinstance(horizon, (int, float)) or horizon <= 0:
        raise ValueError(f"horizon_min must be a number of minutes > 0 (got {horizon_min!r})")
    config = _s._standard(standard)
    series, make = _gas_series(readings, config.standard)
    out = []
    for (sensor, gas), (points, (limit, kind, unit, ref)) in sorted(series.items()):
        used, step, gap = _segment(points)
        steps = math.ceil(horizon * 60.0 / step - 1e-9) if step > 0 else 0
        try:
            r = ventpy.forecast_gas([v for _, v in used], steps, confidence)
        except ValueError as exc:
            raise ValueError(f"sensor '{sensor}' gas {gas}: {exc}") from None
        warnings = [_NOT_AN_ALARM]
        if kind == "TWA 8 h":
            warnings.append(f"the limit of {gas} is its 8-hour average (TWA): a reading above "
                            "it is not by itself a breach")
        if gap:
            warnings.append(gap)
        fmt = "%m/%d/%Y %H:%M" + (":%S" if step % 60 else "")
        last = used[-1][0]
        for h in range(1, steps + 1):
            out.append({"sensor": sensor, "gas": gas,
                        "time": (last + datetime.timedelta(seconds=step * h)).strftime(fmt),
                        "step": h, "forecast": r.forecast[h - 1], "lower": r.lower[h - 1],
                        "upper": r.upper[h - 1], "limit": limit, "limit_kind": kind,
                        "unit": unit, "alpha": r.alpha, "beta": r.beta,
                        "readings_used": r.n_used, "regulation_ref": ref,
                        "warnings": " | ".join(warnings)})
    return make(out)


def first_gas_crossings(forecast):
    """By sensor and gas, the first time the forecast and its upper band reach the limit."""
    rows, _ = _records(forecast)
    first = {}
    for row in sorted(rows, key=lambda r: (r["sensor"], r["gas"], r["step"])):
        cell = first.setdefault(row["sensor"], {}).setdefault(
            row["gas"], {"forecast": None, "upper": None})
        for column in ("forecast", "upper"):
            # tolerancia relativa: una recta exacta llega al límite con error de redondeo
            if cell[column] is None and row[column] >= row["limit"] * (1 - 1e-9):
                cell[column] = row["time"]
    return first


def _gas_history(readings, forecast):
    """{(sensor, gas): [(time, value)]} of the readings each forecast used, in its unit."""
    rows, _ = _records(forecast)
    info = {(r["sensor"], r["gas"]): (r["unit"], int(r["readings_used"])) for r in rows}
    raw, _ = _records(readings)
    history = {}
    for row in raw:
        key = (str(_value(row.get("sensor")) or ""), str(_value(row.get("gas"))).upper())
        if key not in info:
            continue
        value = _number(row, "value")
        unit = str(_value(row.get("unit")) or info[key][0]).strip().lower()
        if unit != info[key][0]:
            value = value * _PPM_PER_PCT if unit == "%" else value / _PPM_PER_PCT
        history.setdefault(key, []).append((_datetime(row.get("time")), value))
    return {k: sorted(v)[-info[k][1]:] for k, v in history.items()}


# --- Tendencia de los aforos periódicos ------------------------------------------
_US_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_GAUGING_COLUMNS = {"date", "q_required_m3min", "q_measured_m3min", "q_fan_m3min"}
_DAYS_PER_YEAR = 365.25


def _date(raw):
    """Cell -> datetime.date. Text only as MM/DD/YYYY (American); date objects as they are."""
    value = _value(raw)
    if isinstance(value, datetime.datetime):     # pandas Timestamp too
        return value.date()
    if isinstance(value, datetime.date):
        return value
    match = _US_DATE.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValueError(f"date must be MM/DD/YYYY, e.g. 03/25/2027 (got {raw!r})")
    month, day, year = map(int, match.groups())
    if month > 12 and day <= 12:
        raise ValueError(f"date {value!r} looks like DD/MM/YYYY; write it as MM/DD/YYYY "
                         f"({day:02d}/{month:02d}/{year})")
    try:
        return datetime.date(year, month, day)
    except ValueError:
        raise ValueError(f"date {value!r} is not a valid date (MM/DD/YYYY)") from None


def _us(day):
    return f"{day.month:02d}/{day.day:02d}/{day.year}"


def _positive(row, column, allow_zero=False):
    value = _value(row.get(column))
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or value < 0 or (value == 0 and not allow_zero):
        rule = ">= 0" if allow_zero else "> 0"
        raise ValueError(f"{column} must be a number {rule} (got {row.get(column)!r})")
    return float(value)


def _gaugings(table):
    """Table -> (rows sorted by date with coverage/leakage, constructor, has leakage)."""
    rows, make = _records(table)
    _check_columns(rows, _GAUGING_COLUMNS, {}, "gaugings")
    fans = [_value(row.get("q_fan_m3min")) is not None for row in rows]
    if any(fans) and not all(fans):
        raise ValueError("give q_fan_m3min in every row or in none (it is the airflow at the "
                         "fans, for the leakage)")

    def read(row):
        required = _positive(row, "q_required_m3min")
        measured = _positive(row, "q_measured_m3min", allow_zero=True)
        item = {"day": _date(row.get("date")), "coverage_pct": 100.0 * measured / required}
        if all(fans):
            fan = _positive(row, "q_fan_m3min")
            item["leakage_pct"] = 100.0 * (fan - measured) / fan
        return item

    items = sorted(_per_row(rows, read), key=lambda item: item["day"])
    days = [item["day"] for item in items]
    twice = next((d for d in days if days.count(d) > 1), None)
    if twice is not None:
        raise ValueError(f"date {_us(twice)} is repeated in the gaugings table")
    if len(items) < 3:
        raise ValueError("a trend needs 3 gaugings or more")
    return items, make, all(fans)


def _fits(items, leakage, confidence):
    start = items[0]["day"]
    xs = [(item["day"] - start).days / _DAYS_PER_YEAR for item in items]
    names = ["coverage"] + (["leakage"] if leakage else [])
    fits = {name: ventpy.TrendCalculator.fit(xs, [item[f"{name}_pct"] for item in items],
                                             confidence) for name in names}
    return start, xs, fits


def gauging_trend(gaugings, until=None, confidence=0.95):
    """Linear trend of the coverage (and the leakage) of periodic gaugings.

    `gaugings` has one row per gauging: `date` (MM/DD/YYYY, or a date object),
    `q_required_m3min`, `q_measured_m3min` and, optionally, `q_fan_m3min` (the
    airflow at the fans). Coverage = measured / required x 100; leakage =
    (fan - measured) / fan x 100.

    Returns the gaugings (`kind` = measured) and projected rows (`kind` =
    projected) every typical step (the median of the intervals) until `until`
    (default: one year after the last gauging), with the fitted line and its
    prediction interval at `confidence`: `coverage_pct`, `coverage_fit_pct`,
    `coverage_low_pct`, `coverage_high_pct` and the same `leakage_*` columns.
    Dates come out as MM/DD/YYYY. A projection (engineering criterion).
    """
    items, make, leakage = _gaugings(gaugings)
    start, xs, fits = _fits(items, leakage, confidence)
    last = items[-1]["day"]
    end = last + datetime.timedelta(days=365) if until is None else _date(until)
    if end <= last:
        raise ValueError(f"until ({_us(end)}) must be after the last gauging ({_us(last)})")
    step = max(1, round(statistics.median(
        (b["day"] - a["day"]).days for a, b in zip(items, items[1:]))))
    projected = []
    day = last + datetime.timedelta(days=step)
    while day <= end:
        projected.append(day)
        day += datetime.timedelta(days=step)

    def row(day, kind, measured):
        out = {"date": _us(day), "kind": kind}
        x = (day - start).days / _DAYS_PER_YEAR
        for name, fit in fits.items():
            p = fit.predict(x)
            out.update({f"{name}_pct": measured.get(f"{name}_pct"), f"{name}_fit_pct": p.fit,
                        f"{name}_low_pct": p.low, f"{name}_high_pct": p.high})
        return out

    return make([row(item["day"], "measured", item) for item in items] +
                [row(day, "projected", {}) for day in projected])


def _crossing_date(fit, start, level):
    x = fit.crossing(level)
    if x is None or abs(x) > 100:        # flat, or not within a century
        return None
    return _us(start + datetime.timedelta(days=round(x * _DAYS_PER_YEAR)))


def trend_summary(gaugings, confidence=0.95, standard="peru"):
    """Slopes and crossing dates of the trend of `gauging_trend` (same `gaugings`).

    Returns a dict: `gaugings`, `first_date`, `last_date`, `confidence`,
    `coverage_slope_pct_per_year`, `coverage_r_squared`, `coverage_100_on` (the
    date the fitted line crosses 100 %, or None) and, with `q_fan_m3min`,
    `leakage_slope_pct_per_year`, `leakage_r_squared`, `leakage_allowance_pct`
    (the leakage the demand allows for: `default_leakage_factor` of the
    standard) and `leakage_allowance_on`. A projection (engineering criterion).
    """
    items, _, leakage = _gaugings(gaugings)
    start, _, fits = _fits(items, leakage, confidence)
    cover = fits["coverage"]
    out = {"gaugings": len(items), "first_date": _us(start), "last_date": _us(items[-1]["day"]),
           "confidence": confidence, "coverage_slope_pct_per_year": cover.slope,
           "coverage_r_squared": cover.r_squared,
           "coverage_100_on": _crossing_date(cover, start, 100.0)}
    if leakage:
        allowance = 100.0 * _s._standard(standard).default_leakage_factor
        out.update({"leakage_slope_pct_per_year": fits["leakage"].slope,
                    "leakage_r_squared": fits["leakage"].r_squared,
                    "leakage_allowance_pct": allowance,
                    "leakage_allowance_on": _crossing_date(fits["leakage"], start, allowance)})
    return out


# --- Cumplimiento normativo ------------------------------------------------------
_TRUE_TEXT = {"true", "yes", "1"}
_FALSE_TEXT = {"false", "no", "0"}
_STATUS_TEXT = {"Compliant": "compliant", "NonCompliant": "non_compliant",
                "NotRegulated": "not_regulated", "InsufficientData": "insufficient_data"}
_COMPLIANCE_COLUMNS = ["id", "topic", "check", "measured", "limit", "unit", "comparison",
                       "status", "margin", "citation", "notes"]


def _flag(row, column, default=None):
    """Cell -> bool (True/False, or text true/false, yes/no, 1/0); empty -> default."""
    value = _value(row.get(column))
    if value is None or isinstance(value, bool):
        return default if value is None else value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in _TRUE_TEXT | _FALSE_TEXT:
        return text in _TRUE_TEXT
    raise ValueError(f"'{column}' must be true or false (got {row.get(column)!r})")


def _choice(row, column, cls, default):
    """Cell -> enum member; 'aux_coal' and 'AuxCoal' are the same."""
    value = _value(row.get(column))
    return default if value is None else _s._enum(cls, str(value).replace("_", ""), column)


def _months_between(last, as_of):
    """Calendar months from `last` to `as_of`: whole months + days left / days of that month."""
    if as_of < last:
        raise ValueError(f"last_survey {_us(last)} is after the as_of date {_us(as_of)}")
    months = (as_of.year - last.year) * 12 + as_of.month - last.month
    if as_of.day < last.day:
        months -= 1
    year, month = divmod(last.month - 1 + months, 12)
    year += last.year
    month += 1
    days_in = calendar.monthrange(year, month)[1]
    anchor = datetime.date(year, month, min(last.day, days_in))
    return months + (as_of - anchor).days / days_in


def _ppm(cls, row, columns):
    m = cls()
    for column in columns:
        setattr(m, column, _number(row, column, False))
    return m


def _survey(row, config, as_of):
    kind = _choice(row, "survey", ventpy.SurveyKind, None)
    if kind is None:
        raise ValueError("'survey' is required: 'general' or 'inlet_outlet'")
    months, days = _number(row, "months_elapsed", False), _number(row, "days_elapsed", False)
    if _value(row.get("last_survey")) is not None:
        last = _date(row["last_survey"])
        months, days = _months_between(last, as_of), float((as_of - last).days)
    return ventpy.ComplianceCalculator.survey_interval(
        kind, months, days, _number(row, "production_tpm", False), config)


def _aux(row, config):
    x = ventpy.AuxVentilationInput()
    x.single_access = _flag(row, "single_access")
    x.advance_m = _number(row, "advance_m", False)
    x.has_auxiliary_fan = _flag(row, "has_auxiliary_fan")
    x.duct_to_face_m = _number(row, "duct_to_face_m", False)
    x.working = _choice(row, "working", ventpy.WorkingKind, ventpy.WorkingKind.Development)
    x.emergency_pipe_to_face_m = _number(row, "emergency_pipe_to_face_m", False)
    return ventpy.ComplianceCalculator.auxiliary_ventilation(x, config)


def _dust(row, config):
    d = ventpy.DustMeasurement()
    for column in ("inhalable_mgm3", "respirable_mgm3", "silica_mgm3", "total_mgm3",
                   "hours_week"):
        setattr(d, column, _number(row, column, False))
    d.hours_day = _number(row, "hours_day", False, 8.0)
    d.altitude_masl = _number(row, "altitude_masl", False, 0.0)
    d.anthracite = _flag(row, "anthracite", False)
    d.silica_type = _choice(row, "silica_type", ventpy.SilicaType, ventpy.SilicaType.Quartz)
    return ventpy.ComplianceCalculator.dust(d, config)


def _heat(row, config):
    h = ventpy.HeatInput()
    for column in ("wet_bulb_c", "globe_c", "dry_bulb_c", "air_velocity_ms",
                   "metabolic_kcalh", "exposure_hours"):
        setattr(h, column, _number(row, column, False))
    h.solar = _flag(row, "solar", False)
    h.workload = _choice(row, "workload", ventpy.Workload, None)
    h.work_fraction = _number(row, "work_fraction", False, 1.0)
    return ventpy.ComplianceCalculator.heat(h, config)


def _gas_exposure(row, config):
    g = ventpy.GasExposureMeasurement()
    gas = _value(row.get("gas"))
    if gas is None:
        raise ValueError("'gas' is required: " + ", ".join(sorted(ventpy.GasType.__members__)))
    g.gas = _s._enum(ventpy.GasType, str(gas).strip(), "gas")
    for column in ("twa", "stel", "peak", "lowest", "hours_week", "min_gap_min"):
        setattr(g, column, _number(row, column, False))
    g.hours_day = _number(row, "hours_day", False, 8.0)
    times = _number(row, "excursions_per_day", False)
    if times is not None and not float(times).is_integer():
        raise ValueError(f"'excursions_per_day' must be a whole number (got {times!r})")
    g.excursions_per_day = None if times is None else int(times)
    return ventpy.ComplianceCalculator.gas_exposure(g, config)


_CC = ventpy.ComplianceCalculator
# Tema -> (columnas propias, cálculo de la fila).
_COMPLIANCE_TOPICS = {
    "air_balance": ({"q_in_m3min", "q_out_m3min"}, lambda r, c, _: _CC.air_balance(
        _number(r, "q_in_m3min", False), _number(r, "q_out_m3min", False), c)),
    "survey_interval": ({"survey", "last_survey", "months_elapsed", "days_elapsed",
                         "production_tpm"}, _survey),
    "main_fan_panel": ({"fan_q_m3min", "has_control_panel"}, lambda r, c, _: _CC.main_fan_panel(
        _number(r, "fan_q_m3min", False), _flag(r, "has_control_panel"), c)),
    "reentry": ({"minutes_since_blast", "gases_below_limits", "initiation", "misfire",
                 "no_smoke"}, lambda r, c, _: _CC.reentry(
        _number(r, "minutes_since_blast", False), _flag(r, "gases_below_limits"),
        _choice(r, "initiation", ventpy.Initiation, ventpy.Initiation.Other),
        _flag(r, "misfire", False), _flag(r, "no_smoke"), c)),
    "diesel_exhaust": ({"co_ppm", "no2_ppm", "nox_ppm", "so2_ppm", "aldehydes_ppm"},
                       lambda r, c, _: _CC.diesel_exhaust(_ppm(
                           ventpy.ExhaustMeasurement, r,
                           ("co_ppm", "no2_ppm", "nox_ppm", "so2_ppm", "aldehydes_ppm")), c)),
    "diesel_ambient": ({"co_ppm", "nox_ppm", "no2_ppm", "formaldehyde_ppm"},
                       lambda r, c, _: _CC.diesel_ambient(_ppm(
                           ventpy.AmbientDieselMeasurement, r,
                           ("co_ppm", "nox_ppm", "no2_ppm", "formaldehyde_ppm")), c)),
    "auxiliary_ventilation": ({"single_access", "advance_m", "has_auxiliary_fan",
                               "duct_to_face_m", "working", "emergency_pipe_to_face_m"},
                              lambda r, c, _: _aux(r, c)),
    "dust": ({"inhalable_mgm3", "respirable_mgm3", "silica_mgm3", "total_mgm3", "hours_day",
              "hours_week", "altitude_masl", "anthracite", "silica_type"},
             lambda r, c, _: _dust(r, c)),
    "methane": ({"site", "ch4_percent", "before_blasting"}, lambda r, c, _: _CC.methane(
        _choice(r, "site", ventpy.MethaneSite, ventpy.MethaneSite.Face),
        _number(r, "ch4_percent", False), _flag(r, "before_blasting", False), c)),
    "methane_monitoring": ({"interval_min", "continuous", "coal_category", "at_shift_start",
                            "before_blasting", "ch4_percent"},
                           lambda r, c, _: _CC.methane_monitoring(
        _number(r, "interval_min", False), _flag(r, "continuous"),
        _choice(r, "coal_category", ventpy.CoalCategory, None), _flag(r, "at_shift_start"),
        _flag(r, "before_blasting"), _number(r, "ch4_percent", False), c)),
    "air_velocity": ({"velocity_ms", "coal_airway", "zone_type", "diesel", "blasting_agents"},
                     lambda r, c, _: _CC.air_velocity(
        _number(r, "velocity_ms", False), _choice(r, "coal_airway", ventpy.CoalAirway, None),
        _choice(r, "zone_type", ventpy.ZoneType, ventpy.ZoneType.DevelopmentFace),
        _flag(r, "diesel", True), c, _flag(r, "blasting_agents", False))),
    "heat": ({"wet_bulb_c", "globe_c", "dry_bulb_c", "air_velocity_ms", "metabolic_kcalh",
              "exposure_hours", "solar", "workload", "work_fraction"},
             lambda r, c, _: _heat(r, c)),
    "gas_exposure": ({"gas", "twa", "stel", "peak", "lowest", "hours_day", "hours_week",
                      "excursions_per_day", "min_gap_min"},
                     lambda r, c, _: _gas_exposure(r, c)),
}

# Tipos de las columnas para quien lee el CSV (la CLI): la coma decimal y el punto de
# miles solo se interpretan en columnas numéricas.
_COMPLIANCE_FLAGS = {"has_control_panel", "gases_below_limits", "misfire", "no_smoke",
                     "single_access", "has_auxiliary_fan", "before_blasting", "diesel",
                     "blasting_agents", "solar", "anthracite", "continuous", "at_shift_start"}
_COMPLIANCE_TEXT = {"id", "topic", "survey", "last_survey", "initiation", "working", "site",
                    "coal_airway", "zone_type", "workload", "silica_type", "gas", "coal_category"}
_COMPLIANCE_NUMERIC = {c for cols, _ in _COMPLIANCE_TOPICS.values() for c in cols} \
    - _COMPLIANCE_FLAGS - _COMPLIANCE_TEXT


def _nan(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x


def compliance_table(rows, standard="peru", as_of=None):
    """Regulatory compliance of measurements, one or more checks per row.

    Each row has `id` (any text), `topic` and the columns of that topic:

    - `air_balance`: `q_in_m3min`, `q_out_m3min`.
    - `survey_interval`: `survey` ('general' or 'inlet_outlet'), and
      `last_survey` (MM/DD/YYYY; the months are counted to `as_of`) or
      `months_elapsed` / `days_elapsed`; `production_tpm` (optional).
    - `main_fan_panel`: `fan_q_m3min`, `has_control_panel`.
    - `reentry`: `minutes_since_blast`, `gases_below_limits`, `initiation`
      ('fuse' or 'other', default other), `misfire` (default false), `no_smoke`.
    - `diesel_exhaust`: `co_ppm`, `no2_ppm`, `nox_ppm`, `so2_ppm`, `aldehydes_ppm`.
    - `diesel_ambient`: `co_ppm`, `nox_ppm`, `no2_ppm`, `formaldehyde_ppm`.
    - `auxiliary_ventilation`: `single_access`, `advance_m`, `has_auxiliary_fan`,
      `duct_to_face_m`, `working` (development, preparation or stope),
      `emergency_pipe_to_face_m`.
    - `dust`: `inhalable_mgm3`, `respirable_mgm3`, `silica_mgm3`, `total_mgm3`
      (Chile), `hours_day` (default 8), `hours_week`, `altitude_masl` (Chile),
      `anthracite` (peru-coal and mexico-coal: 0.4 instead of 0.9 mg/m3; chile-coal:
      not regulated, DS 594 lists only bituminous coal at 1.7 mg/m3), `silica_type`
      (quartz, cristobalite, tridymite or tripoli; default quartz).
    - `methane`: `site` (default face), `ch4_percent`, `before_blasting`.
    - `methane_monitoring` (coal standards): `interval_min` (time between methane
      readings), `continuous` (continuous monitor), `coal_category` (I, II or III,
      Colombia), `at_shift_start` and `before_blasting` (methane measured then),
      `ch4_percent` (Peru: above 0.5% the zone is gassy).
    - `air_velocity`: `velocity_ms`, `coal_airway`, `zone_type`, `diesel`
      (default true), `blasting_agents`.
    - `heat`: `wet_bulb_c`, `globe_c`, `dry_bulb_c`, `air_velocity_ms`,
      `metabolic_kcalh`, `exposure_hours`, `solar`, `workload`, `work_fraction`.
    - `gas_exposure`: `gas` (co, co2, no2, so2, h2s, no, o2 or ch4; any case),
      `twa`, `stel`, `peak`, `lowest` (O2), in ppm or % as in the gas table;
      `hours_day` (default 8), `hours_week`, `excursions_per_day`, `min_gap_min`.

    An empty cell is "not measured": that check gives `insufficient_data`,
    never a pass. A cell of another topic is an error. `as_of` (a date or
    MM/DD/YYYY, default today) is the date the survey months are counted to.

    Returns one row per check: `id`, `topic`, `check`, `measured`, `limit`,
    `unit`, `comparison`, `status` (`compliant`, `non_compliant`,
    `not_regulated` or `insufficient_data`), `margin` (negative when not
    compliant; 0 and `non_compliant` when a strict limit, `<`, is reached),
    `citation` and `notes`. A standard name is read in any case.
    """
    records, make = _records(rows)
    config = _s._standard(standard)
    today = datetime.date.today() if as_of is None else _date(as_of)
    valid = ", ".join(sorted(_COMPLIANCE_TOPICS))
    known = {"id", "topic"}.union(*(cols for cols, _ in _COMPLIANCE_TOPICS.values()))
    unknown = next((c for row in records for c in row if c not in known), None)
    if unknown is not None:
        raise ValueError(f"unknown column '{unknown}' in the compliance table "
                         f"(valid: {', '.join(sorted(known))})")
    errors = []
    for number, row in enumerate(records, start=1):
        topic = _value(row.get("topic"))
        if topic not in _COMPLIANCE_TOPICS:
            errors.append((number, f"unknown topic {topic!r} (valid: {valid})"))
            continue
        own = _COMPLIANCE_TOPICS[topic][0] | {"id", "topic"}
        alien = [c for c in row if c not in own and _value(row[c]) is not None]
        if alien:
            errors.append((number, f"column '{alien[0]}' does not apply to topic "
                                   f"'{topic}' (valid: {', '.join(sorted(own))})"))
    _raise_invalid(errors)

    def check(row):
        topic = row["topic"]
        identifier = _value(row.get("id"))
        out = []
        for c in _COMPLIANCE_TOPICS[topic][1](row, config, today):
            out.append({"id": "" if identifier is None else str(identifier), "topic": c.topic,
                        "check": c.check, "measured": _nan(c.measured),
                        "limit": _nan(c.limit), "unit": c.unit, "comparison": c.comparison,
                        "status": _STATUS_TEXT[c.status.name], "margin": _nan(c.margin),
                        "citation": c.citation, "notes": c.notes})
        return out

    results = _per_row(records, check)
    flat = [r for group in results for r in group]
    if make is list:
        return flat
    return make(flat, columns=_COMPLIANCE_COLUMNS)
