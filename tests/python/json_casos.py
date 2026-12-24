"""Los casos de ejemplo en su JSON antiguo, calculados con el nucleo.

La CLI 0.5 lee tablas; estas pruebas comparan contra el camino de antes
(JSON -> structs -> calculo -> reporte), el mismo que seguia la CLI 0.4,
para que las tablas y la linea base de citas sigan contrastadas con el.
"""
import json
from pathlib import Path

import ventpy
from ventpy import _schema as s

DATA = Path(__file__).with_name("data") / "examples_json"


def load(rel):
    return json.loads((DATA / rel).read_text(encoding="utf-8"))


def run(command, data, standard="peru"):
    """(codigo de salida, reporte como lo daba `--json`) de la CLI 0.4."""
    config = s._standard(standard)
    if command == "demand":
        result = ventpy.VentilationGovernor(config).calculate_total_demand(
            s._build_ventilation_input(data))
        code, report = 0, s._demand_report(result)
    elif command == "gas-limits":
        code, report = 0, {"standard": config.standard.name,
                           "gas_limits": [s._gas_limit_report(l)
                                          for l in ventpy.gas_limits(config.standard)]}
    elif command == "coverage":
        s._check_allowed(data, s._ALLOWED_COVERAGE_REQUEST, "coverage")
        params = (s._build_coverage_params(data["params"])
                  if "params" in data else ventpy.CoverageParams())
        result = ventpy.CoverageCalculator.analyze_survey(
            [s._build_zone_survey(z) for z in data.get("zones", [])], config, params)
        code, report = (0 if result.compliant else 2), s._mine_coverage_report(result)
    elif command == "network":
        network, atm, solver = s._build_network_request(data)
        result = ventpy.NetworkSolver.solve(network, atm, solver, config)
        code, report = (0 if result.converged else 2), s._network_report(result)
    elif command == "fan":  # solo el modo red, el de los ejemplos
        assert data.get("mode") == "network"
        curve = s._build_fan_curve(data["curve"])
        params = (s._build_fan_operating_params(data["params"])
                  if "params" in data else ventpy.FanOperatingParams())
        network, atm, solver = s._build_network_request(data["network"])
        result = ventpy.FanCalculator.operating_point_in_network(
            network, data["fan_branch_id"], curve, atm, solver, params, config)
        ok = result.converged and result.stall_ok and result.in_curve_range
        code, report = (0 if ok else 2), s._fan_operating_report(result)
    else:
        raise ValueError(command)
    return code, json.loads(json.dumps(report))
