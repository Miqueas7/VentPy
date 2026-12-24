"""VentPy command line: a presentation layer over the C++ core.

No calculation logic: this module only parses JSON, builds API structs,
calls the core and formats results.
Exit codes: 0 ok, 1 input error, 2 unreliable result.
"""
import argparse, json, sys
import ventpy
from ._schema import (
    _ALLOWED_COVERAGE_REQUEST,
    _ALLOWED_FAN_REQUEST,
    _build_atmospheric,
    _build_coverage_params,
    _build_fan_curve,
    _build_fan_operating_params,
    _build_network_request,
    _build_ventilation_input,
    _build_zone_survey,
    _check_allowed,
    _coverage_status,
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

def _emit(obj_dict, as_json, text_printer=None):
    """Print `obj_dict` as JSON or as a readable report.

    `--json` is always the generic dump of `obj_dict` (stable contract). In
    text mode the subcommand may register a `text_printer` (custom table)."""
    if as_json:
        print(json.dumps(obj_dict, indent=2, ensure_ascii=False))
        return
    if text_printer is not None:
        text_printer(obj_dict)
        return
    _print_report(obj_dict, indent=0)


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


def _flags_exit(ok_flags):
    """dict of flags (name -> bool) -> exit 0 if all are true, otherwise 2."""
    return 0 if all(ok_flags.values()) else 2


# Traduccion SOLO para la columna ESTADO de la tabla de texto (el campo
# "status" del --json NO cambia: sigue siendo OK/DEFICIT/SOBREVENTILADO/
# ADVERTENCIA, contrato estable de _coverage_status).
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
    print(f"TOTAL DEFICIT   : {report['deficit_total_m3min']:.2f} m3/min")
    print(
        f"global_compliant={report['global_compliant']}  "
        f"all_zones_compliant={report['all_zones_compliant']}  "
        f"compliant={report['compliant']}"
    )
    if report["warnings"]:
        print("WARNINGS:")
        for w in report["warnings"]:
            print(f"  - {w}")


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
    if report["warnings"]:
        print("WARNINGS:")
        for w in report["warnings"]:
            print(f"  - {w}")


def _print_fan_table(report, stall_margin_required):
    """Text report: operating point, catalog peak, actual vs required stall
    margin with a verdict, flags and warnings.

    `stall_margin_required` comes from FanOperatingParams.stall_margin; it is
    not part of the `--json` dict (stable contract), so it is passed apart."""
    print(f"FAN: {report['fan_id']}")
    print(
        f"OPERATING POINT: Q = {report['q_m3min']:.2f} m3/min  "
        f"P = {report['pressure_pa']:.2f} Pa"
    )
    print(
        f"CATALOG PEAK:    Q_peak = {report['q_peak_m3min']:.2f} m3/min  "
        f"P_peak = {report['pressure_peak_pa']:.2f} Pa"
    )
    veredicto = "OK (outside the stall zone)" if report["stall_ok"] \
        else "STALL RISK (insufficient margin)"
    print(
        f"STALL MARGIN: actual = {report['stall_margin_actual'] * 100.0:.1f} %  "
        f"required >= {stall_margin_required * 100.0:.1f} %  -> {veredicto}"
    )
    print(
        f"converged={report['converged']}  "
        f"in_curve_range={report['in_curve_range']}  "
        f"stall_ok={report['stall_ok']}"
    )
    if report["warnings"]:
        print("WARNINGS:")
        for w in report["warnings"]:
            print(f"  - {w}")
    if "network" in report:
        print()
        print("ASSOCIATED NETWORK:")
        _print_network_table(report["network"])


# ============================================================================
# Subcomandos
# ============================================================================
def cmd_demand(args):
    data = _load(args.file)

    vent_input = _build_ventilation_input(data)
    config = _standard(args.standard)
    governor = ventpy.VentilationGovernor(config)
    result = governor.calculate_total_demand(vent_input)

    _emit(_demand_report(result), args.json)
    # T1: la demanda siempre reporta exit 0 (salvo excepcion, capturada en
    # main). Los criterios "no confiable" (velocity_ok, NO CONVERGIO) rigen
    # los subcomandos de T2 (cobertura/red/ventilador) via _flags_exit.
    return 0


def cmd_gas_limits(args):
    config = _standard(args.standard)
    standard = config.standard

    if args.gas:
        gas = _enum(ventpy.GasType, args.gas, "gas")
        limit = ventpy.lmp_for(standard, gas)
        report = {"standard": standard.name, **_gas_limit_report(limit)}
    else:
        limits = ventpy.gas_limits(standard)
        report = {
            "standard": standard.name,
            "gas_limits": [_gas_limit_report(l) for l in limits],
        }

    _emit(report, args.json)
    return 0


def cmd_coverage(args):
    data = _load(args.file)

    _check_allowed(data, _ALLOWED_COVERAGE_REQUEST, "coverage")
    zones = [_build_zone_survey(z) for z in data.get("zones", [])]
    params = (_build_coverage_params(data["params"])
              if "params" in data else ventpy.CoverageParams())
    config = _standard(args.standard)

    result = ventpy.CoverageCalculator.analyze_survey(zones, config, params)

    _emit(_mine_coverage_report(result), args.json,
          text_printer=_print_coverage_table)
    return _flags_exit({"compliant": result.compliant})


def cmd_network(args):
    data = _load(args.file)

    network, atm, solver_params = _build_network_request(data)
    result = ventpy.NetworkSolver.solve(
        network, atm, solver_params, _standard(args.standard))

    _emit(_network_report(result), args.json, text_printer=_print_network_table)
    return _flags_exit({"converged": result.converged})


def cmd_fan(args):
    data = _load(args.file)

    _check_allowed(data, _ALLOWED_FAN_REQUEST, "fan")
    curve = (_build_fan_curve(data["curve"])
             if "curve" in data else ventpy.FanCurve())
    params = (_build_fan_operating_params(data["params"])
              if "params" in data else ventpy.FanOperatingParams())
    mode = data.get("mode", "simple")
    if mode == "red":
        _deprecated("mode 'red'", "'network'")
        mode = "network"

    if mode == "simple":
        if "r_system_ns2m8" not in data:
            raise ValueError("mode 'simple' requires 'r_system_ns2m8'")
        # Regresion (gemela de la de abajo en modo "red"): "network"
        # y "fan_branch_id" son exclusivos del modo "red". Aceptarlos en
        # modo "simple" los descartaria en silencio (exit 0) dejando creer
        # al usuario que la red que escribio se tuvo en cuenta. Se rechaza
        # explicitamente, igual que el atmospheric sobrante en modo "red".
        if "network" in data or "fan_branch_id" in data:
            sobra = "network" if "network" in data else "fan_branch_id"
            raise ValueError(f"'{sobra}' is not allowed in mode 'simple'")
        atm = (_build_atmospheric(data["atmospheric"])
               if "atmospheric" in data else ventpy.AtmosphericParams())
        result = ventpy.FanCalculator.operating_point(
            curve, data["r_system_ns2m8"], atm, params)
    elif mode == "network":
        if "atmospheric" in data:
            # Regresion: en modo "red" la atmosfera vive DENTRO
            # de network{} (misma atm para el solver de red y para la curva
            # del ventilador - operating_point_in_network solo acepta UNA).
            # Aceptar tambien un atmospheric de nivel superior lo
            # descartaria en silencio: el usuario obtendria un punto de
            # operacion calculado con la atmosfera equivocada sin ninguna
            # senal. Se rechaza explicitamente.
            raise ValueError(
                "in mode 'network' the atmosphere goes inside network{}; "
                "remove the top-level atmospheric"
            )
        # Regresion: "r_system_ns2m8" es exclusivo
        # del modo "simple" - en modo "red" la resistencia la define la red
        # (network{}). Aceptarlo en modo "red" lo descartaria en silencio
        # (exit 0), igual riesgo que el atmospheric de nivel superior arriba.
        if "r_system_ns2m8" in data:
            raise ValueError("'r_system_ns2m8' is not allowed in mode 'network'")
        if "network" not in data:
            raise ValueError("mode 'network' requires 'network'")
        if "fan_branch_id" not in data:
            raise ValueError("mode 'network' requires 'fan_branch_id'")
        network, atm, solver_params = _build_network_request(data["network"])
        result = ventpy.FanCalculator.operating_point_in_network(
            network, data["fan_branch_id"], curve, atm, solver_params,
            params, _standard(args.standard))
    else:
        raise ValueError(
            f"unknown mode '{mode}' (valid: simple, network)")

    _emit(
        _fan_operating_report(result), args.json,
        text_printer=lambda r: _print_fan_table(r, params.stall_margin),
    )
    return _flags_exit({
        "converged": result.converged,
        "stall_ok": result.stall_ok,
        "in_curve_range": result.in_curve_range,
    })


# ============================================================================
# Parser / entrypoint
# ============================================================================
_EXIT_CODES_EPILOG = (
    "Exit codes: 0 ok | 1 input error | 2 result NOT reliable "
    "(did not converge / not compliant / outside the catalog)"
)


def _no_duplicates(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"duplicate key '{key}' in the input file")
        data[key] = value
    return data


def _load(path):
    """Read the input JSON (a UTF-8 BOM is accepted; a repeated key is an error)."""
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f, object_pairs_hook=_no_duplicates)


def _add_standard(sub, help_text):
    sub.add_argument(
        "--standard", type=str.lower, choices=sorted(_STANDARDS), default="peru", help=help_text)
    # Nombre anterior: funciona en la 0.5 con aviso (lo emite main) y sale en la 0.6.
    sub.add_argument(
        "--norma", dest="standard", type=str.lower, choices=sorted(_STANDARDS),
        help=argparse.SUPPRESS)
    sub.add_argument("--json", action="store_true", help="Print the result as JSON")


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
    subparsers = parser.add_subparsers(
        dest="command", required=True, metavar="{" + ",".join(_OLD_NAMES) + "}")

    demand = subparsers.add_parser(
        "demand", aliases=[_OLD_NAMES["demand"]],
        help="Total ventilation demand of a zone or face")
    demand.add_argument("file", help="JSON with a VentilationInput")
    _add_standard(demand, "Regulatory standard to apply (default: peru)")
    demand.set_defaults(func=cmd_demand)

    gas_limits = subparsers.add_parser(
        "gas-limits", aliases=[_OLD_NAMES["gas-limits"]],
        help="Exposure limits of the regulated gases")
    _add_standard(gas_limits, "Regulatory standard to apply (default: peru)")
    gas_limits.add_argument(
        "--gas", default=None,
        help="A single gas (e.g. CO); if omitted, the whole table is printed")
    gas_limits.set_defaults(func=cmd_gas_limits)

    coverage = subparsers.add_parser(
        "coverage", aliases=[_OLD_NAMES["coverage"]],
        help="Deficit and coverage analysis of a ventilation survey",
        epilog=_EXIT_CODES_EPILOG)
    coverage.add_argument("file", help="JSON with the survey (zones/params)")
    _add_standard(coverage, "Regulatory standard to apply (default: peru)")
    coverage.set_defaults(func=cmd_coverage)

    network = subparsers.add_parser(
        "network", aliases=[_OLD_NAMES["network"]],
        help="Balance of a ventilation network (Hardy Cross)",
        epilog=_EXIT_CODES_EPILOG)
    network.add_argument(
        "file", help="JSON with the network (branches/solver/atmospheric)")
    _add_standard(
        network, "Standard for the velocity limits of each branch (default: peru)")
    network.set_defaults(func=cmd_network)

    fan = subparsers.add_parser(
        "fan", aliases=[_OLD_NAMES["fan"]],
        help="Operating point of a fan (alone or in a network)",
        epilog=_EXIT_CODES_EPILOG)
    fan.add_argument("file", help="JSON with the curve and the mode (simple/network)")
    _add_standard(
        fan, "Standard for the velocity limits in network mode (default: peru)")
    fan.set_defaults(func=cmd_fan)

    return parser


def _warn_old_names(argv):
    new_by_old = {old: new for new, old in _OLD_NAMES.items()}
    command = next((a for a in argv if not a.startswith("-")), None)
    if command in new_by_old:
        _deprecated(f"'ventpy {command}'", f"'ventpy {new_by_old[command]}'")
    if any(a == "--norma" or a.startswith("--norma=") for a in argv):
        _deprecated("'--norma'", "'--standard'")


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
        return args.func(args)
    except RecursionError:
        print("error: the input JSON is nested too deeply", file=sys.stderr)
        return 1
    except (ValueError, OSError, TypeError) as exc:
        # ValueError: claves o enums invalidos, o excepciones del nucleo C++
        # (nanobind traduce std::invalid_argument a ValueError).
        # OSError: archivo de entrada inexistente o sin permisos.
        # TypeError: formas de JSON que ningun constructor alcanza a traducir
        # (un punto de curva escalar donde se esperaba [q, p]): mejor un
        # "error:" limpio que un traceback.
        message = str(exc)
        if isinstance(exc, TypeError):   # nanobind lists every overload, with addresses
            message = message.splitlines()[0] if message else "wrong type in the input"
        print(f"error: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
