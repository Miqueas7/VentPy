"""VentPy command line: a presentation layer over the C++ core.

No calculation logic: this module reads tables (CSV or Excel), builds API
structs with `ventpy.tables`, calls the core and formats results.
Exit codes: 0 ok, 1 input error, 2 unreliable result.
"""
import argparse, csv, enum, functools, io, os, re, sys, unicodedata
import ventpy
from . import tables
from ._schema import (
    _demand_report,
    _enum,
    _fan_operating_report,
    _gas_limit_report,
    _mine_coverage_report,
    _network_report,
    _standard,
    _STANDARDS,
)


def _deprecated(old, new):
    """Notice on stderr for a name that still works in 0.5 and goes away in 0.6."""
    print(f"warning: {old} is deprecated and will be removed in 0.6; use {new}",
          file=sys.stderr)


# ============================================================================
# Lectura y escritura de tablas
# ============================================================================
_TEXT = str
_TRUE = {"true", "1", "yes", "si", "verdadero"}
_FALSE = {"false", "0", "no", "falso"}


def _plain(text):
    """Lower case without accents: a Spanish sheet may write the accented yes."""
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()


def _struct_fields(obj):
    return {name: getattr(obj, name) for name in dir(obj)
            if not name.startswith("_") and not callable(getattr(obj, name))}


def _kind(value):
    """Python type a cell becomes, from the default of the struct field."""
    if isinstance(value, bool):
        return bool
    if isinstance(value, enum.Enum) or isinstance(value, str):
        return _TEXT
    if isinstance(value, int):
        return int
    if isinstance(value, float):
        return float
    return None   # struct anidado o lista


def _field_kind(obj, name, value):
    """Type of a field; an optional one (None by default) is probed by assignment."""
    if value is not None:
        return _kind(value)
    for kind, sample in ((float, 1.5), (int, 7), (bool, True), (_TEXT, "x")):
        try:
            setattr(type(obj)(), name, sample)
            return kind
        except (TypeError, ValueError):
            continue
    return None   # struct opcional


def _nested_default(name):
    """Optional struct field -> a default instance of its class (blasting_params -> BlastingParams)."""
    base = name[:-len("_params")] if name.endswith("_params") else name
    cls = getattr(ventpy, "".join(part.title() for part in base.split("_")) + "Params", None)
    return cls() if cls is not None else None


@functools.lru_cache(maxsize=None)
def _column_types():
    """Column -> type, from the structs the tables are built with."""
    # year as text: the tables layer turns 2027 into an int and says why a date is wrong
    types = {"scenario": _TEXT, "standard": _TEXT, "zone_name": _TEXT, "fan_id": _TEXT,
             "year": _TEXT, "date": _TEXT, "q_measured_m3min": float,
             "q_supplied_m3min": float, "q_required_m3min": float, "q_fan_m3min": float}
    # tabla de cumplimiento: sus columnas no son campos de un struct
    types.update({c: float for c in tables._COMPLIANCE_NUMERIC})
    types.update({c: bool for c in tables._COMPLIANCE_FLAGS})
    roots = (ventpy.VentilationInput(), ventpy.DieselEquipment(), ventpy.AirflowStation(),
             ventpy.NetworkBranch(), ventpy.AirwaySingularity(), ventpy.FanCurvePoint())
    for root in roots:
        for name, value in _struct_fields(root).items():
            kind = _field_kind(root, name, value)
            if kind is not None:
                types[name] = kind
                continue
            inner = value if value is not None else _nested_default(name)
            if inner is None or isinstance(inner, list):
                continue
            for field, inner_value in _struct_fields(inner).items():
                inner_kind = _field_kind(inner, field, inner_value)
                if inner_kind is not None:
                    types[f"{name}.{field}"] = inner_kind
    # nanobind acepta True en un enum opcional (coal_airway): las columnas de texto mandan
    types.update({c: _TEXT for c in tables._COMPLIANCE_TEXT})
    return types


_EXCEL_DATE = r"^(\d{4})-(\d{2})-(\d{2}) 00:00:00$"
_THOUSANDS = re.compile(r"[+-]?[1-9]\d{0,2}(\.\d{3})+(,\d*)?")   # un grupo de miles no empieza en 0


def _cell(kind, text, decimal_comma):
    if kind is bool:
        if _plain(text) in _TRUE:
            return True
        if _plain(text) in _FALSE:
            return False
        raise ValueError(f"'{text}' is not true or false")
    if kind in (int, float):
        number_text = text
        if decimal_comma:   # Excel en español: 1.234,5 y 4.200 (punto de miles)
            if "." in text and not _THOUSANDS.fullmatch(text):
                raise ValueError(f"'{text}': with ';' as separator the decimal mark is "
                                 "the comma (12,5) and the point only groups thousands")
            number_text = text.replace(".", "").replace(",", ".")
        try:
            number = float(number_text)
        except ValueError:
            raise ValueError(f"'{text}' is not a number") from None
        if kind is int:
            if not number.is_integer():
                raise ValueError(f"'{text}' is not a whole number")
            return int(number)
        return number
    return text


def _raw_rows(path):
    """File -> (list of dict rows of text, decimal comma?)."""
    lower = path.lower()
    if lower.endswith(".json"):
        raise ValueError(
            f"{path}: VentPy 0.5 reads tables (CSV or Excel), not JSON. "
            "Each column is a field of the input; see the documentation of the subcommand.")
    if lower.endswith(".xls"):
        raise ValueError(f"{path}: the old .xls format is not read; save the sheet as .xlsx "
                         "or CSV")
    if lower.endswith((".xlsx", ".xlsm")):
        try:
            import pandas
            frame = pandas.read_excel(path, dtype=str, keep_default_na=False)
        except ImportError:
            raise ValueError(
                f"{path}: reading Excel needs pandas and openpyxl "
                "(pip install pandas openpyxl); or save the sheet as CSV") from None
        except OSError:
            raise
        except Exception as exc:   # archivo dañado o que no es Excel
            raise ValueError(f"{path}: it cannot be read as an Excel workbook ({exc})") from None
        twice = sorted({str(c).rsplit(".", 1)[0] for c in frame.columns
                        if str(c).rsplit(".", 1)[-1].isdigit()} & set(map(str, frame.columns)))
        if twice:   # pandas renombra la repetida a «nombre.1»
            raise ValueError(f"{path}: the column '{twice[0]}' is in the header twice")
        # a real date cell arrives as '2027-03-25 00:00:00': unambiguous, so it becomes
        # MM/DD/YYYY; an ISO date typed as text stays text and is rejected later
        frame = frame.replace(_EXCEL_DATE, r"\2/\3/\1", regex=True)
        return list(enumerate(frame.to_dict("records"), start=2)), False
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")   # «CSV (delimitado por comas)» de Excel en Windows
    if text.lstrip()[:1] in ("{", "["):
        raise ValueError(
            f"{path}: VentPy 0.5 reads tables (CSV or Excel), not JSON. "
            "Each column is a field of the input; see the documentation of the subcommand.")
    header = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    names = [name.strip() for name in reader.fieldnames or []]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:   # DictReader se quedaría con la última en silencio
        raise ValueError(f"{path}: the column '{twice[0]}' is in the header twice")
    rows = []
    for row in reader:
        line = reader.line_num   # línea del archivo: DictReader salta las vacías
        if None in row:
            raise ValueError(f"{path}, line {line}: the row has more cells than the header")
        if None in row.values():
            raise ValueError(f"{path}, line {line}: the row has fewer cells than the header")
        rows.append((line, row))
    return rows, delimiter == ";"


def _read_table(path):
    """CSV or Excel table -> list of dict rows with typed values (empty cell = None)."""
    raw, decimal_comma = _raw_rows(path)
    types = _column_types()
    rows = []
    for line, row in raw:
        cells = {str(k).strip(): ("" if v is None else str(v).strip()) for k, v in row.items()}
        if not any(cells.values()):
            continue   # fila vacía
        typed = {}
        for column, text in cells.items():
            try:
                typed[column] = None if text == "" else _cell(
                    types.get(column, _TEXT), text, decimal_comma)
            except ValueError as exc:
                raise ValueError(f"{path}, line {line}, column '{column}': {exc}") from None
        rows.append(typed)
    if not rows:
        raise ValueError(f"{path}: the table has no rows (it needs a header and one row or more)")
    return rows


def _optional_table(path):
    return _read_table(path) if path else None


def _write_table(path, rows):
    """Rows -> CSV (UTF-8 with BOM, so Excel shows the accents) or Excel by the extension."""
    if not path:
        return
    if path.lower().endswith(".xlsx"):
        try:
            import pandas
            pandas.DataFrame(rows).to_excel(path, index=False)
        except ImportError:
            raise ValueError(
                f"{path}: writing Excel needs pandas and openpyxl; or use a .csv name") from None
        return
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, columns)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================================
# Opciones que llenan los structs de parámetros (una por campo)
# ============================================================================
def _parse_bool(text):
    if _plain(text) in _TRUE:
        return True
    if _plain(text) in _FALSE:
        return False
    raise argparse.ArgumentTypeError(f"'{text}' is not true or false")


def _add_struct_options(sub, struct, prefix=""):
    group = sub.add_argument_group(f"{struct.__name__} (one option per field)")
    for name, default in sorted(_struct_fields(struct()).items()):
        kind = _kind(default)
        if kind in (None, _TEXT):
            continue
        group.add_argument(
            "--" + (prefix + name).replace("_", "-"), dest=prefix + name, default=None,
            type=_parse_bool if kind is bool else kind, metavar="VALUE",
            help=f"{name} (default {default})")


def _struct_from_options(args, struct, prefix=""):
    obj = struct()
    for name in _struct_fields(obj):
        value = getattr(args, prefix + name, None)
        if value is not None:
            setattr(obj, name, value)
    return obj


# ============================================================================
# Salida de texto
# ============================================================================
def _print_report(value, indent):
    pad = "  " * indent
    if isinstance(value, dict):
        for key, sub in value.items():
            if isinstance(sub, (dict, list)) and sub:
                print(f"{pad}{key}:")
                _print_report(sub, indent + 1)
            else:
                print(f"{pad}{key}: {sub}")
    elif isinstance(value, list):
        if not any(isinstance(item, (dict, list)) for item in value):
            for item in value:
                print(f"{pad}- {item}")
            return
        for i, item in enumerate(value):
            print(f"{pad}- [{i}]")
            _print_report(item, indent + 1)
    else:
        print(f"{pad}{value}")


def _print_warnings(warnings):
    if warnings:
        print("WARNINGS:")
        for w in warnings:
            print(f"  - {w}")


# Etiqueta de la columna STATUS de la tabla de texto (el campo «status» de la salida
# --out no cambia: OK/DEFICIT/VELOCITY/OVERVENTILATED/WARNING).
_COVERAGE_STATUS_LABEL = {
    "OK": "OK",
    "DEFICIT": "DEFICIT",
    "VELOCITY": "VELOCITY",
    "OVERVENTILATED": "OVER-VENT",
    "WARNING": "TIGHT",
}


def _print_coverage_table(report):
    """Text report: zone | required | measured | coverage % | status,
    then totals and warnings."""
    header = (f"{'ZONE':<24} {'REQUIRED':>12} {'MEASURED':>12} "
              f"{'COVERAGE %':>12}  {'STATUS':<12}")
    print(header)
    print("-" * len(header))
    for zone in report["zones"]:
        estado = _COVERAGE_STATUS_LABEL.get(zone["status"], zone["status"])
        print(
            f"{zone['zone_name']:<24} {zone['q_required_m3min']:>12.2f} "
            f"{zone['q_measured_m3min']:>12.2f} "
            f"{zone['coverage_percent']:>11.1f}%  {estado:<12}"
        )
    print()
    print(f"TOTAL REQUIRED  : {report['q_required_total_m3min']:.2f} m3/min")
    print(f"TOTAL MEASURED  : {report['q_measured_total_m3min']:.2f} m3/min")
    print(f"GLOBAL COVERAGE : {report['coverage_ratio'] * 100.0:.1f} %")
    print(f"GLOBAL DEFICIT  : {report['deficit_total_m3min']:.2f} m3/min")
    print(
        f"global_compliant={report['global_compliant']}  "
        f"all_zones_compliant={report['all_zones_compliant']}  "
        f"compliant={report['compliant']}"
    )
    _print_warnings(report["warnings"])


def _print_network_table(report):
    """Text report: branch | Q | dP, then convergence, iterations and residual."""
    header = (f"{'BRANCH':<10} {'FROM->TO':<18} "
              f"{'Q [m3/min]':>14} {'dP [Pa]':>14}")
    print(header)
    print("-" * len(header))
    for branch in report["branches"]:
        desde_hasta = f"{branch['from_node']}->{branch['to_node']}"
        print(
            f"{branch['branch_id']:<10} {desde_hasta:<18} "
            f"{branch['q_m3min']:>14.3f} {branch['pressure_drop_pa']:>14.3f}"
        )
    print()
    print(
        f"converged={report['converged']}  "
        f"iterations={report['iterations']}  "
        f"max_residual={report['max_residual_m3min']:.6f} m3/min"
    )
    print(f"meshes={report['mesh_count']}  nodes={report['node_count']}")
    _print_warnings(report["warnings"])


def _print_fan_table(report):
    """Text report: operating point, catalog peak, actual vs required stall
    margin with a verdict, flags and warnings."""
    print(f"FAN: {report['fan_id']}")
    print(
        f"OPERATING POINT: Q = {report['q_m3min']:.2f} m3/min  "
        f"P = {report['pressure_pa']:.2f} Pa"
    )
    print(
        f"CATALOG PEAK:    Q_peak = {report['q_peak_m3min']:.2f} m3/min  "
        f"P_peak = {report['pressure_peak_pa']:.2f} Pa"
    )
    if not report["converged"]:   # sin cruce con la curva no hay margen que juzgar
        print(f"STALL MARGIN: no verdict (no operating point)  "
              f"required >= {report['stall_margin_required'] * 100.0:.1f} %")
    else:
        veredicto = "OK (outside the stall zone)" if report["stall_ok"] \
            else "STALL RISK (insufficient margin)"
        print(
            f"STALL MARGIN: actual = {report['stall_margin_actual'] * 100.0:.1f} %  "
            f"required >= {report['stall_margin_required'] * 100.0:.1f} %  -> {veredicto}"
        )
    print(
        f"converged={report['converged']}  "
        f"in_curve_range={report['in_curve_range']}  "
        f"stall_ok={report['stall_ok']}"
    )
    _print_warnings(report["warnings"])
    if "network" in report:
        print()
        print("ASSOCIATED NETWORK:")
        _print_network_table(report["network"])


def _print_fan_design(result, family_size):
    print(f"FAN: {result.fan_id} (design curve {result.design_index + 1} of {family_size})")
    print(f"DUTY POINT:  Q = {result.q_m3min:.2f} m3/min  P = {result.pressure_pa:.2f} Pa "
          f"at {result.air_density_kg_m3:.3f} kg/m3")
    print(f"DIAMETER:    {result.diameter_m:.4f} m")
    print(f"SPEED:       {result.speed_rpm:.0f} rpm")
    print(f"EFFICIENCY:  {result.efficiency * 100.0:.1f} % "
          f"(highest of the curve {result.efficiency_bep * 100.0:.1f} %)")
    print(f"SHAFT POWER: {result.shaft_power_kw:.1f} kW")
    if result.motor_kw > 0:
        print(f"MOTOR:       {result.motor_kw:g} kW")
    _print_warnings(list(result.warnings))


# ============================================================================
# Subcomandos
# ============================================================================
def cmd_demand(args):
    out, _, results = tables._demand(
        _read_table(args.file), _optional_table(args.fleet), args.standard)
    for row, result in zip(out, results):
        print(f"SCENARIO: {row['scenario']}")
        _print_report(_demand_report(result), indent=1)
        print()
    _write_table(args.out, out)
    # La demanda siempre sale con 0: los criterios de «no confiable» rigen la
    # cobertura, la red y el ventilador.
    return 0


def cmd_gas_limits(args):
    standard = _standard(args.standard).standard
    if args.gas:
        limits = [ventpy.lmp_for(standard, _enum(ventpy.GasType, args.gas, "gas"))]
    else:
        limits = ventpy.gas_limits(standard)
    rows = [{"standard": standard.name, **_gas_limit_report(l)} for l in limits]
    for row in rows:
        _print_report(row, indent=0)
        print()
    _write_table(args.out, rows)
    return 0


def cmd_coverage(args):
    out, _, result = tables._coverage(
        _read_table(args.file), _optional_table(args.stations), args.standard,
        _struct_from_options(args, ventpy.CoverageParams), _optional_table(args.fleet))
    _print_coverage_table(_mine_coverage_report(result))
    _write_table(args.out, out)
    return 0 if result.compliant else 2


def cmd_balance(args):
    rows = tables.balance_table(_read_table(args.file), _optional_table(args.fleet),
                                args.standard)
    print(f"PROJECTION (engineering criterion), {args.standard} thresholds: "
          "not a compliance verdict for the years to come")
    header = (f"{'YEAR':<6} {'REQUIRED':>12} {'SUPPLIED':>12} {'COVERAGE %':>11} "
              f"{'DIFFERENCE':>12}  GOVERNS")
    print(header)
    print("-" * len(header))
    for row in rows:
        print(f"{row['year']:<6} {row['q_required_m3min']:>12.2f} "
              f"{row['q_supplied_m3min']:>12.2f} {row['coverage_pct']:>10.1f}% "
              f"{row['difference_m3min']:>12.2f}  {row['governing_factor']}")
    print()
    first = tables.first_deficit_year(rows)
    print(f"FIRST DEFICIT YEAR: {first if first is not None else 'none'}")
    _print_warnings([f"{row['year']}: {row['warnings']}" for row in rows if row["warnings"]])
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
            from .visualization._i18n import t
            fig, _ = viz.plot_balance_by_year(
                [r["year"] for r in rows], [r["q_required_m3min"] for r in rows],
                [r["q_supplied_m3min"] for r in rows],
                style=getattr(viz.VentPyStyle, args.theme)(), lang=args.lang,
                cite=t("balance.projection_cite", args.lang, standard=args.standard))
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection: a deficit year is a finding, not an unreliable result


def cmd_temperature(args):
    rows = tables.temperature_table(_read_table(args.file), args.standard)
    print(f"PROJECTION (engineering criterion), {args.standard} thresholds: "
          "not a compliance verdict for the years to come")
    print("Air = intake + autocompression + equipment and oxidation heat; it leaves out "
          "the heat from the rock, so it is a lower bound")
    header = (f"{'YEAR':<6} {'ZONE':<16} {'DEPTH m':>8} {'ROCK C':>7} {'INLET C':>8} "
              f"{'HEAT +C':>8} {'AIR C':>6}  BAND")
    print(header)
    print("-" * len(header))
    for row in rows:
        print(f"{row['year']:<6} {row['zone'][:16]:<16} {row['depth_m']:>8.0f} "
              f"{row['rock_temp_c']:>7.1f} {row['inlet_temp_c']:>8.1f} "
              f"{row['heat_rise_c']:>8.1f} {row['air_temp_c']:>6.1f}  {row['band']}")
    print()
    first = tables.first_temperature_years(rows)
    for key, label in (("from_24_c", "FIRST YEAR AT 24 C OR MORE (30 m/min floor)"),
                       ("above_29_c", "FIRST YEAR ABOVE 29 C (WBGT heat stress assessment)")):
        found = [f"{zone or '(no zone)'}: {years[key]}" for zone, years in first.items()
                 if years[key] is not None]
        print(f"{label}: {'; '.join(found) if found else 'none'}")
    _print_warnings([f"{row['year']}{' ' + row['zone'] if row['zone'] else ''}: "
                     f"{row['warnings']}" for row in rows if row["warnings"]])
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        fig, _ = viz.plot_temperature_by_year(
            rows, style=getattr(viz.VentPyStyle, args.theme)(), lang=args.lang)
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection: a hot year is a finding, not an unreliable result


def cmd_methane(args):
    rows = tables.methane_table(_read_table(args.file), args.standard)
    print(f"PROJECTION (engineering criterion), {args.standard} limits: "
          "not a compliance verdict for the years to come")
    supplied = any(row["q_supplied_m3min"] is not None for row in rows)
    header = (f"{'YEAR':<6} {'ZONE':<14} {'SITE':<12} {'CH4 m3/min':>10} {'LIMIT %':>8} "
              f"{'DILUTION':>10}" + (f" {'SUPPLIED':>10} {'CH4 %':>6} {'COVERAGE %':>11}"
                                     if supplied else ""))
    print(header)
    print("-" * len(header))
    for row in rows:
        line = (f"{row['year']:<6} {row['zone'][:14]:<14} {row['site']:<12} "
                f"{row['emission_m3min']:>10.2f} {row['limit_pct']:>8.2f} "
                f"{row['q_dilution_m3min']:>10.0f}")
        if row["q_supplied_m3min"] is not None:
            line += (f" {row['q_supplied_m3min']:>10.0f} {row['concentration_pct']:>6.2f} "
                     f"{row['coverage_pct']:>10.1f}%")
        print(line)
    print()
    if supplied:
        first = tables.first_methane_deficit_years(rows)
        found = [f"{zone or '(no zone)'}: {year}" for zone, year in first.items()
                 if year is not None]
        print(f"FIRST DEFICIT YEAR: {'; '.join(found) if found else 'none'}")
    categories = sorted({row["category"].split(" (")[0] for row in rows if row["category"]})
    if categories:
        print(f"INDICATIVE CATEGORY (Decreto 1886 de 2015, Art. 58; the mining authority "
              f"classifies): {', '.join(categories)}")
    _print_warnings(list(dict.fromkeys(
        f"{row['year']}{' ' + row['zone'] if row['zone'] else ''}: {row['warnings']}"
        for row in rows if row["warnings"])))
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        fig, _ = viz.plot_methane_by_year(
            rows, style=getattr(viz.VentPyStyle, args.theme)(), lang=args.lang)
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection: a year in deficit is a finding, not an unreliable result


def cmd_compliance(args):
    rows = tables.compliance_table(_read_table(args.file), args.standard, args.as_of)
    print(f"REGULATORY COMPLIANCE ({args.standard})")
    header = (f"{'ID':<8} {'TOPIC':<22} {'CHECK':<24} {'MEASURED':>10} {'LIMIT':>10} "
              f"{'UNIT':<7} STATUS")
    print(header)
    print("-" * len(header))
    number = lambda x: "-" if x is None else f"{x:.4g}"
    for row in rows:
        print(f"{row['id'][:8]:<8} {row['topic']:<22} {row['check']:<24} "
              f"{number(row['measured']):>10} {row['comparison'][:3]:>3}"
              f"{number(row['limit']):>7} {row['unit']:<7} {row['status']}")
    print()
    counts = {s: sum(r["status"] == s for r in rows)
              for s in ("compliant", "non_compliant", "not_regulated", "insufficient_data")}
    print("SUMMARY: " + ", ".join(f"{n} {s}" for s, n in counts.items()))
    _write_table(args.out, rows)
    return 2 if counts["non_compliant"] else 0


def cmd_energy(args):
    rows = tables.energy_table(_read_table(args.file), args.currency)
    print("PROJECTION (engineering criterion): ventilation energy and cost of the plan; "
          "no standard requires it")
    vfd = any(row["vfd_power_kw"] is not None for row in rows)
    header = (f"{'YEAR':<6} {'FAN':<14} {'Q m3/min':>9} {'Pa':>6} {'EFF':>5} {'kW':>8} "
              f"{'MWh':>9} {'COST':>12}" + (f" {'VFD %':>6} {'VFD kW':>8}" if vfd else ""))
    print(header)
    print("-" * len(header))
    money = lambda v: f"{v:>12,.0f}" if v is not None else f"{'-':>12}"
    for row in rows:
        line = (f"{row['year']:<6} {row['fan'][:14]:<14} {row['q_m3min']:>9.0f} "
                f"{row['pressure_pa']:>6.0f} {row['efficiency']:>5.2f} {row['power_kw']:>8.1f} "
                f"{row['energy_mwh']:>9.1f} {money(row['cost'])}")
        if vfd:
            line += (f" {row['vfd_speed_pct']:>5.1f}% {row['vfd_power_kw']:>8.1f}"
                     if row["vfd_power_kw"] is not None else f" {'-':>6} {'-':>8}")
        print(line)
    print()
    print(f"TOTAL BY YEAR ({rows[0]['currency'] if rows else args.currency}):")
    for t in tables.energy_totals(rows):
        line = f"  {t['year']}: {t['power_kw']:,.1f} kW, {t['energy_mwh']:,.1f} MWh"
        if t["cost"] is not None:
            line += f", cost {t['cost']:,.0f}"
        if t["vfd_energy_mwh"] is not None:
            line += f"; with VFD {t['vfd_energy_mwh']:,.1f} MWh"
            if t["vfd_cost"] is not None:
                line += f", cost {t['vfd_cost']:,.0f}"
        print(line)
    _print_warnings(list(dict.fromkeys(
        f"{row['year']}{' ' + row['fan'] if row['fan'] else ''}: {row['warnings']}"
        for row in rows if row["warnings"])))
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        fig, _ = viz.plot_energy_by_year(
            rows, style=getattr(viz.VentPyStyle, args.theme)(), lang=args.lang)
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection: the cost of a year is a finding, not an unreliable result


def cmd_gas_forecast(args):
    rows = tables.gas_forecast(_read_table(args.file), args.horizon, args.confidence,
                               args.standard)
    print("SHORT-TERM FORECAST (engineering criterion): not an alarm system; act on the "
          "readings and the alarms of the monitoring system")
    header = (f"{'SENSOR':<14} {'GAS':<5} {'TIME':<16} {'FORECAST':>9} {'LOWER':>9} "
              f"{'UPPER':>9} {'LIMIT':>9} {'UNIT':<4}")
    print(header)
    print("-" * len(header))
    for row in rows:
        print(f"{row['sensor'][:14]:<14} {row['gas']:<5} {row['time']:<16} "
              f"{row['forecast']:>9.2f} {row['lower']:>9.2f} {row['upper']:>9.2f} "
              f"{row['limit']:>9g} {row['unit']:<4}")
    print()
    print("FIRST CROSSING OF THE LIMIT (forecast / upper band):")
    for sensor, gases in tables.first_gas_crossings(rows).items():
        for gas, first in gases.items():
            name = f"{sensor} {gas}" if sensor else gas
            print(f"  {name}: {first['forecast'] or 'none'} / {first['upper'] or 'none'}")
    _print_warnings(list(dict.fromkeys(
        f"{row['sensor'] + ' ' if row['sensor'] else ''}{row['gas']}: {w}"
        for row in rows for w in row["warnings"].split(" | ")[1:])))
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        fig, _ = viz.plot_gas_forecast(
            _read_table(args.file), rows, style=getattr(viz.VentPyStyle, args.theme)(),
            lang=args.lang)
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection of the trend: a crossing is a finding, not an alarm


def _crossing_text(slope, date, level):
    if date is None:
        return "the fitted line does not cross it within a century"
    return f"the fitted line crosses {level} on {date} ({'falling' if slope < 0 else 'rising'})"


def cmd_trend(args):
    gaugings = _read_table(args.file)
    rows = tables.gauging_trend(gaugings, args.until, args.confidence)
    s = tables.trend_summary(gaugings, args.confidence, args.standard)
    print(f"PROJECTION (engineering criterion): linear trend of {s['gaugings']} gaugings from "
          f"{s['first_date']} to {s['last_date']}, {args.confidence * 100:g} % prediction band")
    print(f"COVERAGE : {s['coverage_slope_pct_per_year']:+.2f} points per year "
          f"(R2 {s['coverage_r_squared']:.2f}); "
          + _crossing_text(s["coverage_slope_pct_per_year"], s["coverage_100_on"], "100 %"))
    leakage = "leakage_allowance_pct" in s
    if leakage:
        print(f"LEAKAGE  : {s['leakage_slope_pct_per_year']:+.2f} points per year "
              f"(R2 {s['leakage_r_squared']:.2f}); "
              + _crossing_text(s["leakage_slope_pct_per_year"], s["leakage_allowance_on"],
                               f"the {s['leakage_allowance_pct']:g} % allowance"))
    print()
    header = f"{'DATE':<11} {'KIND':<10} {'COVERAGE %':>10} {'FIT':>7} {'BAND':>15}"
    if leakage:
        header += f"  {'LEAKAGE %':>9} {'FIT':>6} {'BAND':>13}"
    print(header)
    print("-" * len(header))
    for row in rows:
        medido = "" if row["coverage_pct"] is None else f"{row['coverage_pct']:.1f}"
        line = (f"{row['date']:<11} {row['kind']:<10} {medido:>10} "
                f"{row['coverage_fit_pct']:>7.1f} "
                f"{row['coverage_low_pct']:>7.1f}-{row['coverage_high_pct']:<7.1f}")
        if leakage:
            fuga = "" if row["leakage_pct"] is None else f"{row['leakage_pct']:.1f}"
            line += (f"  {fuga:>9} {row['leakage_fit_pct']:>6.1f} "
                     f"{row['leakage_low_pct']:>6.1f}-{row['leakage_high_pct']:<6.1f}")
        print(line.rstrip())
    _write_table(args.out, rows)
    if args.plot:
        try:
            from . import visualization as viz
            from .visualization._i18n import t
            fig, _ = viz.plot_gauging_trend(
                rows, s.get("leakage_allowance_pct"),
                style=getattr(viz.VentPyStyle, args.theme)(), lang=args.lang,
                confidence=args.confidence, cite=t("trend.projection_cite", args.lang, standard=args.standard))
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        viz.savefig(args.plot, fig=fig)
    return 0   # a projection: a crossing is a finding, not an unreliable result


def cmd_network(args):
    out, _, result = tables._network(
        _read_table(args.file), _optional_table(args.singularities),
        _struct_from_options(args, ventpy.SolverParams),
        _struct_from_options(args, ventpy.AtmosphericParams), args.standard)
    _print_network_table(_network_report(result))
    _write_table(args.out, out)
    return 0 if result.converged else 2


def _one_curve(rows, fan_id, rated_density):
    """The curve of the table; a table with a fan_id column may hold a family."""
    if not any("fan_id" in row for row in rows):
        return tables.fan_curve_from_table(rows, fan_id or "", rated_density)
    family = tables.fan_family_from_table(rows, rated_density_kg_m3=rated_density)
    ids = [c.fan_id for c in family]
    if fan_id:
        if fan_id not in ids:
            raise ValueError(f"--fan-id '{fan_id}' is not in the table (it has: {', '.join(ids)})")
        return family[ids.index(fan_id)]
    if len(family) > 1:
        raise ValueError(
            f"the table has {len(family)} curves ({', '.join(ids)}): choose one with --fan-id")
    return family[0]


def cmd_fan(args):
    curve = _one_curve(_read_table(args.file), args.fan_id, args.rated_density_kg_m3)
    params = _struct_from_options(args, ventpy.FanOperatingParams)
    atm = _struct_from_options(args, ventpy.AtmosphericParams)
    if args.resistance is not None and args.branches:
        raise ValueError("give --resistance (fan alone) or --branches (fan in a network), "
                         "not both")
    if args.resistance is not None:
        result = ventpy.FanCalculator.operating_point(curve, args.resistance, atm, params)
    elif args.branches:
        if not args.fan_branch:
            raise ValueError("--branches needs --fan-branch: the branch_id of the fan")
        network = tables.network_from_table(
            _read_table(args.branches), _optional_table(args.singularities))
        result = ventpy.FanCalculator.operating_point_in_network(
            network, args.fan_branch, curve, atm,
            _struct_from_options(args, ventpy.SolverParams, "network_"), params,
            _standard(args.standard))
    else:
        raise ValueError("give --resistance R (fan alone) or --branches FILE --fan-branch ID "
                         "(fan in a network)")
    report = _fan_operating_report(result)
    _print_fan_table(report)
    _write_table(args.out, [{k: v for k, v in tables._flat(report).items()
                             if k != "network"}])
    return 0 if result.converged and result.stall_ok and result.in_curve_range else 2


def _motors(text):
    try:
        return [float(item) for item in text.replace(";", ",").split(",") if item.strip()]
    except ValueError:
        raise ValueError(f"--motors '{text}' must be powers in kW separated by commas") from None


def cmd_fan_design(args):
    family = tables.fan_family_from_table(
        _read_table(args.file), args.catalog_diameter, args.catalog_speed,
        args.rated_density_kg_m3)
    params = ventpy.FanDesignParams()
    params.design_fan_id = args.design_curve or ""
    params.diameter_m = args.diameter or 0.0
    params.speed_rpm = args.speed or 0.0
    if args.motors:
        params.motors_kw = _motors(args.motors)
    site_air = args.altitude_masl is not None or args.dry_bulb_temp_c is not None
    if args.density is not None and site_air:
        raise ValueError("give --density or --altitude-masl/--dry-bulb-temp-c, not both")
    if args.density is not None:
        params.air_density_kg_m3 = args.density
    elif site_air:
        default = ventpy.AtmosphericParams()
        params.air_density_kg_m3 = ventpy.calculate_density_kg_m3(
            args.altitude_masl if args.altitude_masl is not None else default.altitude_masl,
            args.dry_bulb_temp_c if args.dry_bulb_temp_c is not None
            else default.dry_bulb_temp_c)
    result = ventpy.FanCalculator.design(family, args.flow, args.pressure, params)
    _print_fan_design(result, len(family))
    # al aire del sitio, como el gráfico y el punto de trabajo (P y potencia ∝ ρ)
    rho = result.air_density_kg_m3
    _write_table(args.out, [
        {"fan_id": c.fan_id, "q_m3min": p.q_m3min,
         "pressure_pa": p.pressure_pa * rho / c.rated_density_kg_m3,
         "efficiency": p.efficiency or None,
         "power_kw": p.power_kw * rho / c.rated_density_kg_m3 or None,
         "air_density_kg_m3": rho}
        for c in result.curves for p in c.points])
    if args.plot:
        try:
            from . import visualization as viz
            fig, _ = viz.plot_fan_design(result, style=getattr(viz.VentPyStyle, args.theme)(),
                                         lang=args.lang)
        except ImportError:
            raise ValueError("--plot needs matplotlib (pip install ventpy[viz])") from None
        viz.savefig(args.plot, fig=fig)
    sin_motor = bool(params.motors_kw) and result.motor_kw == 0
    en_stall = any(w.startswith("STALL ZONE") for w in result.warnings)
    return 2 if sin_motor or en_stall else 0


# ============================================================================
# Parser / entrypoint
# ============================================================================
_EXIT_CODES_EPILOG = (
    "Tables are CSV (comma or semicolon, as Excel saves them) or Excel (.xlsx, with "
    "pandas and openpyxl); each column is a field of the input. "
    "Exit codes: 0 ok | 1 input error | 2 result NOT reliable "
    "(did not converge / not compliant / outside the catalog / no motor fits)"
)


def _add_standard(sub, help_text):
    sub.add_argument(
        "--standard", type=str.lower, choices=sorted(_STANDARDS), default="peru", help=help_text)
    # Nombre anterior: funciona en la 0.5 con aviso (lo emite main) y sale en la 0.6.
    sub.add_argument(
        "--norma", dest="standard", type=str.lower, choices=sorted(_STANDARDS),
        help=argparse.SUPPRESS)
    sub.add_argument("--out", default=None, metavar="FILE",
                     help="Save the result table (.csv, or .xlsx with pandas and openpyxl)")


# Subcomando nuevo -> nombre anterior (alias con aviso hasta la 0.6).
_OLD_NAMES = {
    "demand": "demanda",
    "gas-limits": "lmp",
    "coverage": "cobertura",
    "network": "red",
    "fan": "ventilador",
}


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ventpy",
        description="VentPy - underground mine ventilation calculations "
                    "(DS 024-2016-EM Peru / DS 132 Chile / Decreto 1886 "
                    "Colombia / NOM-023-STPS-2012 Mexico).",
        epilog=_EXIT_CODES_EPILOG,
    )
    parser.add_argument(
        "--version", action="version", version=f"ventpy {ventpy.__version__}")
    commands = list(_OLD_NAMES) + [
        "fan-design", "balance", "temperature", "methane", "energy", "trend", "gas-forecast",
        "compliance"]
    subparsers = parser.add_subparsers(
        dest="command", required=True, metavar="{" + ",".join(commands) + "}")

    def command(name, help_text):
        aliases = [_OLD_NAMES[name]] if name in _OLD_NAMES else []
        return subparsers.add_parser(name, aliases=aliases, help=help_text,
                                     epilog=_EXIT_CODES_EPILOG)

    demand = command("demand", "Total ventilation demand, one row per scenario")
    demand.add_argument("file", help="Scenarios table: the VentilationInput columns, plus "
                                     "'scenario' and 'standard' (optional)")
    demand.add_argument("--fleet", metavar="FILE",
                        help="Fleet table: 'scenario' and the DieselEquipment columns")
    _add_standard(demand, "Regulatory standard of the rows without one (default: peru)")
    demand.set_defaults(func=cmd_demand)

    gas_limits = command("gas-limits", "Exposure limits of the regulated gases")
    _add_standard(gas_limits, "Regulatory standard to apply (default: peru)")
    gas_limits.add_argument(
        "--gas", default=None,
        help="A single gas (e.g. CO); if omitted, the whole table is printed")
    gas_limits.set_defaults(func=cmd_gas_limits)

    coverage = command("coverage", "Required against measured airflow of a survey")
    coverage.add_argument("file", help="Zones table: 'zone_name', the VentilationInput "
                                       "columns and 'q_measured_m3min' (optional)")
    coverage.add_argument("--stations", metavar="FILE",
                          help="Stations table: 'zone_name' and the AirflowStation columns")
    coverage.add_argument("--fleet", metavar="FILE",
                          help="Fleet table: 'zone_name' and the DieselEquipment columns")
    _add_standard(coverage, "Regulatory standard to apply (default: peru)")
    _add_struct_options(coverage, ventpy.CoverageParams)
    coverage.set_defaults(func=cmd_coverage)

    network = command("network", "Balance of a ventilation network (Hardy Cross)")
    network.add_argument("file", help="Branches table: the NetworkBranch columns and "
                                      "'airway.*' for the airway geometry")
    network.add_argument("--singularities", metavar="FILE",
                         help="Shock losses table: 'branch_id' and the AirwaySingularity "
                              "columns")
    _add_standard(network, "Standard for the velocity limits of each branch (default: peru)")
    _add_struct_options(network, ventpy.SolverParams)
    _add_struct_options(network, ventpy.AtmosphericParams)
    network.set_defaults(func=cmd_network)

    fan = command("fan", "Operating point of a fan (alone or in a network)")
    fan.add_argument("file", help="Curve table: q_m3min, pressure_pa and, optionally, "
                                  "efficiency and power_kw; with 'fan_id', a family")
    fan.add_argument("--fan-id", default=None, help="Curve of a family table to use")
    fan.add_argument("--rated-density-kg-m3", type=float, default=None, metavar="VALUE",
                     help="Air density the catalog curve refers to (default 1.2)")
    fan.add_argument("--resistance", type=float, default=None, metavar="R",
                     help="System resistance [N s2/m8]: the fan alone")
    fan.add_argument("--branches", metavar="FILE", help="Branches table: the fan in a network")
    fan.add_argument("--singularities", metavar="FILE",
                     help="Shock losses table of the network")
    fan.add_argument("--fan-branch", default=None, metavar="ID",
                     help="branch_id of the fan in the network")
    _add_standard(fan, "Standard for the velocity limits in a network (default: peru)")
    _add_struct_options(fan, ventpy.FanOperatingParams)
    _add_struct_options(fan, ventpy.AtmosphericParams)
    _add_struct_options(fan, ventpy.SolverParams, "network_")
    fan.set_defaults(func=cmd_fan)

    design = command("fan-design", "Size and speed of a fan by similarity (fan laws), "
                                   "with its curves and chart")
    design.add_argument("file", help="Family table: fan_id (one curve per blade angle), "
                                     "q_m3min, pressure_pa, efficiency and, optionally, "
                                     "power_kw")
    design.add_argument("--flow", type=float, required=True, metavar="Q",
                        help="Duty airflow [m3/min]")
    design.add_argument("--pressure", type=float, required=True, metavar="P",
                        help="Duty pressure [Pa] at the air of the site")
    design.add_argument("--catalog-diameter", type=float, required=True, metavar="D",
                        help="Diameter of the catalog curves [m]")
    design.add_argument("--catalog-speed", type=float, required=True, metavar="N",
                        help="Speed of the catalog curves [rpm]")
    design.add_argument("--rated-density-kg-m3", type=float, default=None, metavar="VALUE",
                        help="Air density the catalog curves refer to (default 1.2)")
    design.add_argument("--diameter", type=float, default=None, metavar="D",
                        help="Fixed diameter [m]: the design finds the speed")
    design.add_argument("--speed", type=float, default=None, metavar="N",
                        help="Fixed speed [rpm]: the design finds the diameter")
    design.add_argument("--design-curve", default=None, metavar="ID",
                        help="fan_id of the design curve (default: the most efficient one)")
    design.add_argument("--motors", default=None, metavar="KW,KW",
                        help="Available motor powers [kW], e.g. 160,200,250")
    design.add_argument("--density", type=float, default=None, metavar="VALUE",
                        help="Air density of the site [kg/m3]")
    design.add_argument("--altitude-masl", type=float, default=None, metavar="VALUE",
                        help="Altitude of the site, for its air density")
    design.add_argument("--dry-bulb-temp-c", type=float, default=None, metavar="VALUE",
                        help="Dry-bulb temperature of the site, for its air density")
    design.add_argument("--out", default=None, metavar="FILE",
                        help="Save the scaled curves (.csv, or .xlsx with pandas and openpyxl)")
    design.add_argument("--plot", default=None, metavar="FILE",
                        help="Save the chart of the fan curves (.png, .svg or .pdf)")
    design.add_argument("--theme", choices=("report", "editorial"), default="report",
                        help="Chart theme (default: report)")
    design.add_argument("--lang", choices=("en", "es"), default="en",
                        help="Language of the chart (default: en)")
    design.set_defaults(func=cmd_fan_design)

    balance = command("balance", "Projected airflow balance of the mine plan, year by year")
    balance.add_argument("file", help="Years table: 'year' (e.g. 2027), 'q_supplied_m3min' "
                                      "and the VentilationInput columns of that year")
    balance.add_argument("--fleet", metavar="FILE",
                         help="Fleet table: 'year' and the DieselEquipment columns")
    _add_standard(balance, "Regulatory standard of the whole plan (default: peru)")
    balance.add_argument("--plot", default=None, metavar="FILE",
                         help="Save the chart of the balance by year (.png, .svg or .pdf)")
    balance.add_argument("--theme", choices=("report", "editorial"), default="report",
                         help="Chart theme (default: report)")
    balance.add_argument("--lang", choices=("en", "es"), default="en",
                         help="Language of the chart (default: en)")
    balance.set_defaults(func=cmd_balance)

    temperature = command("temperature",
                          "Projected rock and air temperatures of the mine plan, year by year")
    temperature.add_argument(
        "file", help="Years table: 'year', 'zone' (optional), 'q_supplied_m3min' and the "
                     "thermal_params.* and atmospheric.* columns of that year")
    _add_standard(temperature, "Regulatory standard of the whole plan (default: peru)")
    temperature.add_argument("--plot", default=None, metavar="FILE",
                             help="Save the chart of the temperatures by year "
                                  "(.png, .svg or .pdf)")
    temperature.add_argument("--theme", choices=("report", "editorial"), default="report",
                             help="Chart theme (default: report)")
    temperature.add_argument("--lang", choices=("en", "es"), default="en",
                             help="Language of the chart (default: en)")
    temperature.set_defaults(func=cmd_temperature)

    methane = command("methane", "Projected methane dilution airflow of a coal mine, year by year")
    methane.add_argument(
        "file", help="Years table: 'year', 'zone' and 'site' (optional), 'production_t_day', "
                     "'specific_emission_m3_t', and optionally 'intake_ch4_pct', 'peak_factor' "
                     "and 'q_supplied_m3min'")
    _add_standard(methane, "Regulatory standard whose methane limits apply (default: peru)")
    methane.add_argument("--plot", default=None, metavar="FILE",
                         help="Save the chart of the dilution airflow by year "
                              "(.png, .svg or .pdf)")
    methane.add_argument("--theme", choices=("report", "editorial"), default="report",
                         help="Chart theme (default: report)")
    methane.add_argument("--lang", choices=("en", "es"), default="en",
                         help="Language of the chart (default: en)")
    methane.set_defaults(func=cmd_methane)

    energy = command("energy", "Projected ventilation energy and cost of the fans, year by year")
    energy.add_argument(
        "file", help="Fans table: 'year', 'fan' (optional), 'q_m3min', 'pressure_pa', and "
                     "optionally 'efficiency', 'hours_per_year', 'tariff_per_kwh' and "
                     "'q_required_m3min' (for the VFD scenario)")
    energy.add_argument("--currency", default="USD",
                        help="Currency of the tariff and the cost (default: USD)")
    energy.add_argument("--out", default=None, metavar="FILE",
                        help="Save the result table (.csv, or .xlsx with pandas and openpyxl)")
    energy.add_argument("--plot", default=None, metavar="FILE",
                        help="Save the chart of the energy by year (.png, .svg or .pdf)")
    energy.add_argument("--theme", choices=("report", "editorial"), default="report",
                        help="Chart theme (default: report)")
    energy.add_argument("--lang", choices=("en", "es"), default="en",
                        help="Language of the chart (default: en)")
    energy.set_defaults(func=cmd_energy)

    gas_forecast = command("gas-forecast", "Short-term forecast of gas readings of the "
                                           "continuous monitoring (not an alarm system)")
    gas_forecast.add_argument(
        "file", help="Readings table: 'time' (MM/DD/YYYY HH:MM), 'gas', 'value', and "
                     "optionally 'sensor' and 'unit' ('ppm' or '%%')")
    gas_forecast.add_argument("--horizon", type=float, default=60.0, metavar="MINUTES",
                              help="Minutes to forecast after the last reading (default: 60)")
    gas_forecast.add_argument("--confidence", type=float, default=0.95,
                              help="Confidence of the prediction band (default: 0.95)")
    _add_standard(gas_forecast, "Regulatory standard whose gas limits apply (default: peru)")
    gas_forecast.add_argument("--plot", default=None, metavar="FILE",
                              help="Save the chart of the forecast (.png, .svg or .pdf)")
    gas_forecast.add_argument("--theme", choices=("report", "editorial"), default="report",
                              help="Chart theme (default: report)")
    gas_forecast.add_argument("--lang", choices=("en", "es"), default="en",
                              help="Language of the chart (default: en)")
    gas_forecast.set_defaults(func=cmd_gas_forecast)

    trend = command("trend", "Projected trend of the coverage and leakage of periodic gaugings")
    trend.add_argument("file", help="Gaugings table: 'date' (MM/DD/YYYY), 'q_required_m3min', "
                                    "'q_measured_m3min' and, optionally, 'q_fan_m3min'")
    trend.add_argument("--until", default=None, metavar="MM/DD/YYYY",
                       help="Last date of the projection (default: a year after the last "
                            "gauging)")
    trend.add_argument("--confidence", type=float, default=0.95, metavar="VALUE",
                       help="Level of the prediction band (default: 0.95)")
    _add_standard(trend, "Standard whose leakage allowance is the reference (default: peru)")
    trend.add_argument("--plot", default=None, metavar="FILE",
                       help="Save the chart of the trend (.png, .svg or .pdf)")
    trend.add_argument("--theme", choices=("report", "editorial"), default="report",
                       help="Chart theme (default: report)")
    trend.add_argument("--lang", choices=("en", "es"), default="en",
                       help="Language of the chart (default: en)")
    trend.set_defaults(func=cmd_trend)

    compliance = command("compliance", "Regulatory compliance of measurements, topic by topic")
    compliance.add_argument(
        "file", help="Measurements table: 'id', 'topic' (air_balance, survey_interval, "
                     "main_fan_panel, reentry, diesel_exhaust, diesel_ambient, "
                     "auxiliary_ventilation, dust, methane, methane_monitoring, air_velocity "
                     "or heat) and the "
                     "columns of each topic")
    _add_standard(compliance, "Regulatory standard to check against (default: peru)")
    compliance.add_argument("--as-of", default=None, metavar="MM/DD/YYYY",
                            help="Date the survey months are counted to (default: today)")
    compliance.set_defaults(func=cmd_compliance)

    return parser


def _warn_old_names(argv):
    new_by_old = {old: new for new, old in _OLD_NAMES.items()}
    command = next((a for a in argv if not a.startswith("-")), None)
    if command in new_by_old:
        _deprecated(f"'ventpy {command}'", f"'ventpy {new_by_old[command]}'")
    if any(a == "--norma" or a.startswith("--norma=") for a in argv):
        _deprecated("'--norma'", "'--standard'")


def _check_output(path, option, extensions):
    """Checks an output name before the calculation, so a bad name prints no report."""
    if not path:
        return
    if not path.lower().endswith(extensions):
        raise ValueError(f"{option} {path}: use a {' or '.join(extensions)} name")
    folder = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(folder):
        raise ValueError(f"{option} {path}: the folder {folder} does not exist")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    # Warnings carry symbols (ΔT) that a redirected Windows console (cp1252) cannot encode.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return 1 if code == 2 else code   # 2 is reserved for an unreliable result
        return 1
    _warn_old_names(argv)

    try:
        _check_output(getattr(args, "out", None), "--out", (".csv", ".xlsx"))
        _check_output(getattr(args, "plot", None), "--plot", (".png", ".svg", ".pdf"))
        return args.func(args)
    except (ValueError, OSError, TypeError, csv.Error) as exc:
        # ValueError: columnas o valores inválidos, o excepciones del núcleo C++
        # (nanobind traduce std::invalid_argument a ValueError).
        # OSError: archivo inexistente o sin permisos.
        # TypeError: un valor que ningún struct acepta (nanobind lista las firmas).
        message = str(exc)
        if isinstance(exc, TypeError):
            message = message.splitlines()[0] if message else "wrong type in the input"
        print(f"error: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
