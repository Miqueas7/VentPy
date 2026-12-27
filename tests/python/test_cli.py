"""La línea de comandos lee tablas (CSV o Excel), no JSON (0.5.0).

Cada subcomando toma las mismas columnas que `ventpy.tables`; `--out` guarda el
resultado como CSV. Los nombres anteriores siguen una versión más con su aviso.
"""
import csv
import importlib.util
import os
import subprocess
import sys

import pytest

import ventpy
from ventpy import cli, tables


def _csv(tmp_path, name, rows, delimiter=",", encoding="utf-8"):
    path = tmp_path / name
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, "w", newline="", encoding=encoding) as f:
        writer = csv.DictWriter(f, columns, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


def _read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _run(capsys, argv):
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


# Frente de 15 personas a 4200 msnm con voladura: gobierna la dilución (12 939 m³/min).
_FRENTE = {"scenario": "Face N-02", "zone_type": "DevelopmentFace", "num_workers": 15,
           "altitude_masl": 4200, "blasting_params.explosive_kg": 50,
           "blasting_params.gas_volume_per_kg": 0.04, "blasting_params.dilution_time_min": 30,
           "blasting_params.face_area_m2": 12, "blasting_params.face_length_m": 200}
_SCOOP = {"scenario": "Face N-02", "name": "Scoop LHD", "horsepower": 150,
          "availability": 0.85, "utilization": 0.70}


# --- demand -------------------------------------------------------------------------

def test_demand_reads_a_scenarios_table_with_its_fleet(tmp_path, capsys):
    escenarios = _csv(tmp_path, "escenarios.csv", [_FRENTE])
    flota = _csv(tmp_path, "flota.csv", [_SCOOP])
    salida = tmp_path / "resultado.csv"
    code, out, _ = _run(capsys, ["demand", escenarios, "--fleet", flota, "--out", str(salida)])
    assert code == 0
    assert "Face N-02" in out and "12939" in out
    fila = _read(salida)[0]
    assert fila["scenario"] == "Face N-02"
    assert float(fila["q_personnel_m3min"]) == 90.0
    assert float(fila["q_diesel_m3min"]) == 268.0
    assert float(fila["q_total_m3min"]) == 12939.0
    assert fila["governing_factor"] == "blasting (Q_Exp)"


def test_demand_gives_the_same_rows_as_the_tables_module(tmp_path, capsys):
    filas = [_FRENTE, {"scenario": "Ramp 4200", "zone_type": "Ramp", "num_workers": 6,
                       "altitude_masl": 4200, "face_area_m2": 16, "standard": "chile"}]
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", _csv(tmp_path, "e.csv", filas), "--out", str(salida)]) == 0
    esperado = tables.demand_table(filas)
    for leida, fila in zip(_read(salida), esperado):
        assert float(leida["q_total_m3min"]) == fila["q_total_m3min"]
        assert leida["warnings"] == fila["warnings"]


def test_demand_standard_option_applies_to_every_row(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [{k: v for k, v in _FRENTE.items()}])
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", archivo, "--standard", "chile", "--out", str(salida)]) == 0
    assert _read(salida)[0]["standard"] == "DS132_Chile"


def test_a_spanish_excel_csv_reads_the_same(tmp_path, capsys):
    """Excel en español guarda con punto y coma, coma decimal y cp1252."""
    filas = [{**_FRENTE, "scenario": "Frente Ñaña", "blasting_params.gas_volume_per_kg": "0,04"}]
    archivo = _csv(tmp_path, "excel.csv", filas, delimiter=";", encoding="cp1252")
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", archivo, "--out", str(salida)]) == 0
    fila = _read(salida)[0]
    assert fila["scenario"] == "Frente Ñaña"
    assert float(fila["q_blasting_m3min"]) == 11251.0


def test_a_cell_that_is_not_a_number_names_its_line_and_column(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [_FRENTE, {**_FRENTE, "num_workers": "quince"}])
    code, _, err = _run(capsys, ["demand", archivo])
    assert code == 1
    assert "line 3" in err and "num_workers" in err and "quince" in err


def test_an_unknown_column_is_an_input_error(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [{**_FRENTE, "trabajadores": 3}])
    code, _, err = _run(capsys, ["demand", archivo])
    assert code == 1 and "unknown column 'trabajadores'" in err


def test_a_row_longer_than_the_header_is_an_error(tmp_path, capsys):
    archivo = tmp_path / "e.csv"
    archivo.write_text("scenario,num_workers\nA,10,99\n", encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "line 2" in err


def test_a_json_file_explains_that_the_cli_reads_tables(tmp_path, capsys):
    archivo = tmp_path / "entrada.json"
    archivo.write_text('{"num_workers": 10}', encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "CSV" in err and "JSON" in err


def test_a_missing_file_is_an_input_error(tmp_path, capsys):
    code, _, err = _run(capsys, ["demand", str(tmp_path / "no_existe.csv")])
    assert code == 1 and err.startswith("error:")


def test_text_output_shows_the_warnings(tmp_path, capsys):
    fila = {"scenario": "Caliente", "zone_type": "DevelopmentFace", "num_workers": 5,
            "altitude_masl": 3000, "thermal_params.virgin_rock_temp_c": 35,
            "thermal_params.depth_below_surface_m": 800,
            "thermal_params.heat_from_equipment_kw": 200}
    code, out, _ = _run(capsys, ["demand", _csv(tmp_path, "e.csv", [fila])])
    assert code == 0 and "warnings" in out and "available" in out


@pytest.mark.skipif(importlib.util.find_spec("openpyxl") is None
                    or importlib.util.find_spec("pandas") is None,
                    reason="pandas y openpyxl no instalados")
def test_an_excel_workbook_reads_the_same_as_its_csv(tmp_path, capsys):
    import pandas as pd
    libro = tmp_path / "escenarios.xlsx"
    pd.DataFrame([_FRENTE]).to_excel(libro, index=False)
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", str(libro), "--out", str(salida)]) == 0
    assert float(_read(salida)[0]["q_total_m3min"]) == tables.demand_table([_FRENTE])[0][
        "q_total_m3min"]


# --- gas-limits -----------------------------------------------------------------------

def test_gas_limits_of_one_gas(capsys, tmp_path):
    salida = tmp_path / "lmp.csv"
    code, out, _ = _run(capsys, ["gas-limits", "--standard", "chile", "--gas", "CO",
                                 "--out", str(salida)])
    assert code == 0 and "CO" in out
    assert _read(salida)[0]["gas"] == "CO"


def test_gas_limits_whole_table_and_unknown_gas(capsys, tmp_path):
    salida = tmp_path / "lmp.csv"
    assert cli.main(["gas-limits", "--out", str(salida)]) == 0
    assert len(_read(salida)) == len(ventpy.gas_limits(ventpy.RegulatoryConfig.peru().standard))
    assert cli.main(["gas-limits", "--gas", "XYZ"]) == 1


# --- coverage -------------------------------------------------------------------------

_ZONAS = [{"zone_name": "Ramp 4200", "zone_type": "DevelopmentFace", "num_workers": 10,
           "altitude_masl": 4200, "face_area_m2": 12, "q_measured_m3min": 350},
          {"zone_name": "Face N-02", "zone_type": "DevelopmentFace", "num_workers": 10,
           "altitude_masl": 2500, "face_area_m2": 12}]
_ESTACIONES = [{"zone_name": "Face N-02", "station_id": "E-1", "area_m2": 12,
                "velocity_mps": 0.30}]


def test_coverage_reads_zones_and_stations(tmp_path, capsys):
    zonas = _csv(tmp_path, "zonas.csv", _ZONAS)
    estaciones = _csv(tmp_path, "estaciones.csv", _ESTACIONES)
    salida = tmp_path / "r.csv"
    code, out, _ = _run(capsys, ["coverage", zonas, "--stations", estaciones,
                                 "--out", str(salida)])
    esperado = tables.coverage_table(_ZONAS, _ESTACIONES)
    assert code == 2   # una zona no cumple
    assert "ZONE" in out and "GLOBAL COVERAGE" in out
    assert "GLOBAL DEFICIT  :" in out  # the mine as a whole (lit. f); zone deficits go in the warnings
    leidas = _read(salida)
    assert [f["zone_name"] for f in leidas] == [f["zone_name"] for f in esperado]
    assert [f["status"] for f in leidas] == [f["status"] for f in esperado]


def test_coverage_params_come_as_options(tmp_path, capsys):
    zonas = _csv(tmp_path, "zonas.csv", _ZONAS)
    estaciones = _csv(tmp_path, "estaciones.csv", _ESTACIONES)
    salida = tmp_path / "r.csv"
    cli.main(["coverage", zonas, "--stations", estaciones, "--min-velocity-mpm", "10",
              "--out", str(salida)])
    params = ventpy.CoverageParams()
    params.min_velocity_mpm = 10.0
    esperado = tables.coverage_table(_ZONAS, _ESTACIONES, params=params)
    assert [f["status"] for f in _read(salida)] == [f["status"] for f in esperado]


# --- network --------------------------------------------------------------------------

_RAMALES = [{"branch_id": "F", "from_node": "S", "to_node": "A", "r_manual": 0.05,
             "fan_pressure_pa": 800},
            {"branch_id": "P1", "from_node": "A", "to_node": "B", "r_manual": 0.2},
            {"branch_id": "P2", "from_node": "A", "to_node": "B", "r_manual": 0.8},
            {"branch_id": "R", "from_node": "B", "to_node": "S", "r_manual": 0.1}]


def test_network_reads_a_branches_table(tmp_path, capsys):
    salida = tmp_path / "r.csv"
    code, out, _ = _run(capsys, ["network", _csv(tmp_path, "ramales.csv", _RAMALES),
                                 "--out", str(salida)])
    assert code == 0 and "converged=True" in out
    esperado = tables.network_table(_RAMALES)
    assert [round(float(f["q_m3min"]), 6) for f in _read(salida)] == [
        round(f["q_m3min"], 6) for f in esperado]


def test_network_that_does_not_converge_exits_2(tmp_path, capsys):
    code, _, _ = _run(capsys, ["network", _csv(tmp_path, "ramales.csv", _RAMALES),
                               "--max-iterations", "1"])
    assert code == 2


def test_network_atmosphere_comes_as_options(tmp_path, capsys):
    salida = tmp_path / "r.csv"
    cli.main(["network", _csv(tmp_path, "ramales.csv", _RAMALES), "--altitude-masl", "4200",
              "--out", str(salida)])
    esperado = tables.network_table(_RAMALES, atmospheric={"altitude_masl": 4200.0})
    assert [round(float(f["q_m3min"]), 6) for f in _read(salida)] == [
        round(f["q_m3min"], 6) for f in esperado]


# --- fan ------------------------------------------------------------------------------

_CURVA = [{"q_m3min": q, "pressure_pa": p} for q, p in
          ((1200, 900), (1800, 800), (2400, 650), (3000, 450), (3600, 200))]


def test_fan_against_a_system_resistance(tmp_path, capsys):
    salida = tmp_path / "r.csv"
    code, out, _ = _run(capsys, ["fan", _csv(tmp_path, "curva.csv", _CURVA),
                                 "--resistance", "0.25", "--out", str(salida)])
    curva = tables.fan_curve_from_table(_CURVA)
    esperado = ventpy.FanCalculator.operating_point(curva, 0.25, ventpy.AtmosphericParams())
    assert code == (0 if esperado.stall_ok else 2)
    assert "OPERATING POINT" in out
    assert float(_read(salida)[0]["q_m3min"]) == pytest.approx(esperado.q_m3min)


def test_fan_without_an_operating_point_gives_no_stall_verdict(tmp_path, capsys):
    # Sin cruce con la curva no hay punto de operación: no se puede decir "OK".
    code, out, _ = _run(capsys, ["fan", _csv(tmp_path, "curva.csv", _CURVA),
                                 "--resistance", "50"])
    linea = next(l for l in out.splitlines() if l.startswith("STALL MARGIN"))
    assert code == 2
    assert "OK" not in linea and "no operating point" in linea


def test_fan_inside_a_network(tmp_path, capsys):
    ramales = [{k: v for k, v in r.items() if k != "fan_pressure_pa"} for r in _RAMALES]
    code, out, _ = _run(capsys, ["fan", _csv(tmp_path, "curva.csv", _CURVA),
                                 "--branches", _csv(tmp_path, "ramales.csv", ramales),
                                 "--fan-branch", "F"])
    assert code in (0, 2) and "ASSOCIATED NETWORK" in out


def test_fan_needs_a_resistance_or_a_network_but_not_both(tmp_path, capsys):
    curva = _csv(tmp_path, "curva.csv", _CURVA)
    ramales = _csv(tmp_path, "ramales.csv", _RAMALES)
    assert cli.main(["fan", curva]) == 1
    assert cli.main(["fan", curva, "--resistance", "0.25", "--branches", ramales,
                     "--fan-branch", "F"]) == 1
    assert cli.main(["fan", curva, "--branches", ramales]) == 1


def test_fan_picks_one_curve_of_a_family(tmp_path, capsys):
    familia = [{"fan_id": "A", **f} for f in _CURVA] + [
        {"fan_id": "B", "q_m3min": f["q_m3min"], "pressure_pa": f["pressure_pa"] * 1.2}
        for f in _CURVA]
    archivo = _csv(tmp_path, "familia.csv", familia)
    code, out, _ = _run(capsys, ["fan", archivo, "--resistance", "0.25", "--fan-id", "B"])
    assert "FAN: B" in out
    assert cli.main(["fan", archivo, "--resistance", "0.25"]) == 1   # dos curvas: ¿cuál?


# --- fan-design -----------------------------------------------------------------------

def _familia():
    q = [600, 1200, 1800, 2400, 3000]
    p = [2000, 1800, 1400, 800, 200]
    e = [0.55, 0.72, 0.80, 0.70, 0.40]
    return ([{"fan_id": "A-25", "q_m3min": a, "pressure_pa": b * 0.8, "efficiency": c - 0.05}
             for a, b, c in zip(q, p, e)] +
            [{"fan_id": "A-30", "q_m3min": a, "pressure_pa": b, "efficiency": c}
             for a, b, c in zip(q, p, e)])


def _diseno_argv(tmp_path, *extra):
    return ["fan-design", _csv(tmp_path, "familia.csv", _familia()), "--flow", "3600",
            "--pressure", "2800", "--catalog-diameter", "1.0", "--catalog-speed", "1000",
            *extra]


def test_fan_design_prints_size_speed_and_motor(tmp_path, capsys):
    salida = tmp_path / "curvas.csv"
    code, out, _ = _run(capsys, _diseno_argv(tmp_path, "--motors", "160,200,250",
                                             "--out", str(salida)))
    assert code == 0
    assert "A-30" in out and "1.1892" in out and "1189" in out and "250" in out
    filas = _read(salida)
    assert {f["fan_id"] for f in filas} == {"A-25", "A-30"}
    # las curvas escaladas vuelven a leerse como una familia, a su densidad
    familia = tables.fan_family_from_table(
        [{k: (float(v) if v else None) if k != "fan_id" else v for k, v in f.items()
          if k != "air_density_kg_m3"} for f in filas],
        rated_density_kg_m3=float(filas[0]["air_density_kg_m3"]))
    assert ventpy.FanCalculator.pressure_at(familia[1], 3600.0, 1.2) == pytest.approx(2800.0)


def test_fan_design_with_site_air_and_fixed_speed(tmp_path, capsys):
    code, out, _ = _run(capsys, _diseno_argv(tmp_path, "--speed", "1000", "--altitude-masl",
                                             "4200"))
    assert code == 0 and "1000" in out


def test_fan_design_without_a_motor_that_fits_exits_2(tmp_path, capsys):
    code, out, _ = _run(capsys, _diseno_argv(tmp_path, "--motors", "75"))
    assert code == 2 and "No motor" in out


def test_fan_design_fixing_diameter_and_speed_is_an_error(tmp_path, capsys):
    code, _, err = _run(capsys, _diseno_argv(tmp_path, "--diameter", "1", "--speed", "1000"))
    assert code == 1 and "not both" in err


@pytest.mark.skipif(importlib.util.find_spec("matplotlib") is None,
                    reason="matplotlib no instalado")
def test_fan_design_saves_the_fan_curve_chart(tmp_path, capsys):
    grafico = tmp_path / "curva.png"
    code, _, _ = _run(capsys, _diseno_argv(tmp_path, "--plot", str(grafico), "--lang", "es",
                                           "--theme", "editorial"))
    assert code == 0 and grafico.stat().st_size > 10_000


# --- nombres anteriores, ayuda y salida -----------------------------------------------

def test_old_names_still_work_with_a_notice(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [_FRENTE])
    code, out, err = _run(capsys, ["demanda", archivo, "--norma", "chile"])
    assert code == 0 and "Face N-02" in out
    assert "'ventpy demanda' is deprecated" in err and "'--norma' is deprecated" in err


def test_help_and_bad_arguments():
    assert cli.main(["--help"]) == 0
    assert cli.main([]) != 0
    # el 2 está reservado para «resultado no confiable»
    assert cli.main(["demand", "no_importa.csv", "--standard", "bolivia"]) == 1


def test_compliance_help_lists_every_topic():
    from ventpy.tables import _COMPLIANCE_TOPICS
    sub = next(a for a in cli.build_parser()._actions if hasattr(a, "choices") and a.choices
               and "compliance" in a.choices).choices["compliance"]
    ayuda = next(a.help for a in sub._actions if a.dest == "file")
    faltan = [t for t in _COMPLIANCE_TOPICS if t not in ayuda]
    assert not faltan, faltan


def test_coverage_status_labels_in_english():
    assert set(cli._COVERAGE_STATUS_LABEL) == {"OK", "DEFICIT", "VELOCITY", "OVERVENTILATED",
                                               "WARNING"}


def test_redirected_output_on_windows_is_not_cut(tmp_path):
    # con la salida en cp1252 el comando moría sin imprimir nada cuando el aviso llevaba «ΔT»
    archivo = _csv(tmp_path, "e.csv", [{
        "scenario": "T", "zone_type": "DevelopmentFace", "num_workers": 5,
        "altitude_masl": 3000, "thermal_params.virgin_rock_temp_c": 35,
        "thermal_params.depth_below_surface_m": 800,
        "thermal_params.heat_from_equipment_kw": 200}])
    entorno = dict(os.environ, PYTHONIOENCODING="cp1252",
                   PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
    r = subprocess.run([sys.executable, "-m", "ventpy.cli", "demand", archivo],
                       capture_output=True, env=entorno)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "available" in r.stdout.decode("utf-8")


# --- columnas de los structs anidados, sí/no y enteros ----------------------------------

_BASE = {"scenario": "Base", "zone_type": "GeneralMine", "num_workers": 20,
         "altitude_masl": 3000, "face_area_m2": 12, "blasting_params.explosive_kg": 40,
         "blasting_params.dilution_time_min": 30, "blasting_params.face_area_m2": 12,
         "blasting_params.face_length_m": 100}


def _demand_row(tmp_path, row, standard="peru"):
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", _csv(tmp_path, "e.csv", [row]), "--standard", standard,
                     "--out", str(salida)]) == 0
    return _read(salida)[0]


def test_nested_whole_numbers_and_yes_no_columns(tmp_path, capsys):
    niveles = _demand_row(tmp_path, {**_BASE, "blasting_params.blasting_levels": 3})
    assert float(niveles["q_total_m3min"]) == tables.demand_table(
        [{**_BASE, "blasting_params.blasting_levels": 3}])[0]["q_total_m3min"]
    carbon = _demand_row(tmp_path, {**_BASE, "coal_mine": "true"}, "colombia")
    assert float(carbon["q_total_m3min"]) == tables.demand_table(
        [{**_BASE, "coal_mine": True}], standard="colombia")[0]["q_total_m3min"]
    polvo = {"dust_params.dust_generation_rate_mg_s": 50, "dust_params.silica_content_percent": 10,
             "dust_params.face_area_m2": 12}
    con = _demand_row(tmp_path, {**_BASE, **polvo,
                                 "dust_params.silica_cristobalite_or_tridymite": "sí"}, "chile")
    sin = _demand_row(tmp_path, {**_BASE, **polvo}, "chile")
    # DS 594 Art. 66: cristobalita o tridimita, límite a la mitad del cuarzo.
    assert float(con["q_dust_m3min"]) > float(sin["q_dust_m3min"])


def test_utf8_bom_and_standard_in_capitals(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [_BASE], encoding="utf-8-sig")
    assert cli.main(["demand", archivo, "--standard", "PERU"]) == 0


@pytest.mark.parametrize("valor,mensaje", [("15.5", "whole number"), ("true", "not a number")])
def test_a_wrong_value_for_a_whole_number_column(tmp_path, capsys, valor, mensaje):
    code, _, err = _run(capsys, ["demand", _csv(tmp_path, "e.csv",
                                                [{**_BASE, "num_workers": valor}])])
    assert code == 1 and "num_workers" in err and mensaje in err
    assert "nanobind" not in err and "Invoked with" not in err


def test_a_repeated_column_is_an_error(tmp_path, capsys):
    archivo = tmp_path / "e.csv"
    archivo.write_text("scenario,num_workers,num_workers\nA,10,20\n", encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "num_workers" in err and "twice" in err


@pytest.mark.skipif(importlib.util.find_spec("openpyxl") is None
                    or importlib.util.find_spec("pandas") is None,
                    reason="pandas y openpyxl no instalados")
def test_a_repeated_column_in_excel_is_an_error(tmp_path, capsys):
    import pandas as pd
    libro = tmp_path / "e.xlsx"
    pd.DataFrame([["A", 10, 20]], columns=["scenario", "blasting_params.explosive_kg",
                                           "blasting_params.explosive_kg"]).to_excel(
        libro, index=False)
    code, _, err = _run(capsys, ["demand", str(libro)])
    assert code == 1 and "'blasting_params.explosive_kg' is in the header twice" in err


# --- revisión del probador (0.5.0) ------------------------------------------------

def test_semicolon_csv_reads_the_thousands_point(tmp_path, capsys):
    """Excel en español con formato de miles: 4.200 es 4200, no 4,2."""
    archivo = tmp_path / "miles.csv"
    archivo.write_text("scenario;zone_type;num_workers;altitude_masl\n"
                       "S1;Stope;15;4.200\nS2;Stope;15;4200\nS3;Stope;15;4.200,0\n",
                       encoding="utf-8")
    salida = tmp_path / "r.csv"
    assert cli.main(["demand", str(archivo), "--out", str(salida)]) == 0
    assert [float(f["q_personnel_m3min"]) for f in _read(salida)] == [90.0, 90.0, 90.0]


def test_semicolon_csv_rejects_a_decimal_point(tmp_path, capsys):
    archivo = tmp_path / "punto.csv"
    archivo.write_text("scenario;zone_type;num_workers;face_area_m2\nS1;Stope;15;12.5\n",
                       encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "line 2" in err and "comma" in err


def test_blank_lines_keep_the_line_number_of_the_file(tmp_path, capsys):
    archivo = tmp_path / "blanco.csv"
    archivo.write_text("scenario,zone_type,num_workers\nA,Stope,10\n\n\nB,Stope,diez\n",
                       encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "line 5" in err


def test_a_row_shorter_than_the_header_is_an_error(tmp_path, capsys):
    archivo = tmp_path / "corta.csv"
    archivo.write_text("scenario,zone_type,num_workers\nA,Stope\n", encoding="utf-8")
    code, _, err = _run(capsys, ["demand", str(archivo)])
    assert code == 1 and "line 2" in err and "fewer cells" in err


def test_an_old_xls_or_a_broken_xlsx_names_the_file(tmp_path, capsys):
    viejo = tmp_path / "viejo.xls"
    viejo.write_bytes(b"no es excel")
    code, _, err = _run(capsys, ["demand", str(viejo)])
    assert code == 1 and "viejo.xls" in err and ".xlsx" in err
    roto = tmp_path / "roto.xlsx"
    roto.write_bytes(b"no es excel")
    code, _, err = _run(capsys, ["demand", str(roto)])
    assert code == 1 and "roto.xlsx" in err


def test_zone_type_ignores_capitals(tmp_path, capsys):
    archivo = _csv(tmp_path, "e.csv", [{"scenario": "A", "zone_type": "developmentface",
                                        "num_workers": 10}])
    assert cli.main(["demand", archivo]) == 0


@pytest.mark.parametrize("nombre", ["r.txt", "falta/r.csv"])
def test_a_bad_out_path_stops_before_the_report(tmp_path, capsys, nombre):
    archivo = _csv(tmp_path, "e.csv", [_FRENTE])
    code, out, err = _run(capsys, ["demand", archivo, "--out", str(tmp_path / nombre)])
    assert code == 1 and out == "" and "--out" in err


def test_fan_design_bad_plot_name_stops_before_the_report(tmp_path, capsys):
    salida = tmp_path / "curvas.csv"
    code, out, err = _run(capsys, _diseno_argv(tmp_path, "--plot", str(tmp_path / "g.xyz"),
                                               "--out", str(salida)))
    assert code == 1 and out == "" and "--plot" in err and not salida.exists()


def test_fan_design_density_and_altitude_together_is_an_error(tmp_path, capsys):
    code, _, err = _run(capsys, _diseno_argv(tmp_path, "--density", "1.0",
                                             "--altitude-masl", "4200"))
    assert code == 1 and "not both" in err


def test_fan_design_out_is_at_the_air_of_the_site(tmp_path, capsys):
    salida = tmp_path / "curvas.csv"
    assert cli.main(_diseno_argv(tmp_path, "--density", "0.9", "--out", str(salida))) == 0
    filas = [f for f in _read(salida) if f["fan_id"] == "A-30"]
    assert all(float(f["air_density_kg_m3"]) == 0.9 for f in filas)
    q = [float(f["q_m3min"]) for f in filas]
    p = [float(f["pressure_pa"]) for f in filas]
    # el punto de trabajo (3600 m³/min, 2800 Pa al aire del sitio) está sobre la curva guardada
    i = next(k for k in range(len(q) - 1) if q[k] <= 3600 <= q[k + 1])
    p_3600 = p[i] + (p[i + 1] - p[i]) * (3600 - q[i]) / (q[i + 1] - q[i])
    assert p_3600 == pytest.approx(2800.0, rel=1e-3)


_LOM = [
    {"year": 2027, "zone_type": "DevelopmentFace", "num_workers": 20, "altitude_masl": 4200,
     "q_supplied_m3min": 5000},
    {"year": 2028, "zone_type": "DevelopmentFace", "num_workers": 40, "altitude_masl": 4200,
     "q_supplied_m3min": 200},
]


def test_balance_prints_the_years_the_first_deficit_and_the_projection_label(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    archivo = _csv(tmp_path, "lom.csv", _LOM)
    salida, grafico = tmp_path / "b.csv", tmp_path / "b.png"
    code, out, err = _run(capsys, ["balance", archivo, "--out", str(salida),
                                   "--plot", str(grafico)])
    assert code == 0, err   # a projection, not a verdict
    assert "PROJECTION (engineering criterion)" in out
    assert "FIRST DEFICIT YEAR: 2028" in out
    assert "compliant" not in out.lower()
    leidas = _read(salida)
    esperado = tables.balance_table(_LOM)
    assert [int(f["year"]) for f in leidas] == [2027, 2028]
    assert [float(f["q_required_m3min"]) for f in leidas] == pytest.approx(
        [f["q_required_m3min"] for f in esperado])
    assert grafico.stat().st_size > 0


def test_balance_without_deficit_says_none(tmp_path, capsys):
    archivo = _csv(tmp_path, "lom.csv", _LOM[:1])
    code, out, _ = _run(capsys, ["balance", archivo])
    assert code == 0
    assert "FIRST DEFICIT YEAR: none" in out


def test_balance_with_a_date_instead_of_a_year_is_an_input_error(tmp_path, capsys):
    archivo = _csv(tmp_path, "lom.csv", [{**_LOM[0], "year": "01/15/2027"}])
    code, _, err = _run(capsys, ["balance", archivo])
    assert code == 1
    assert "year" in err and "2027" in err


# --- ventpy compliance ----------------------------------------------------------------
_CUMPLIMIENTO = [
    {"id": "B1", "topic": "air_balance", "q_in_m3min": 1000, "q_out_m3min": 880},
    {"id": "D1", "topic": "diesel_exhaust", "co_ppm": 450, "no2_ppm": 90},
]


def test_cli_compliance(tmp_path, capsys):
    salida = tmp_path / "out.csv"
    code, out, _ = _run(capsys, ["compliance", _csv(tmp_path, "c.csv", _CUMPLIMIENTO),
                                 "--as-of", "12/26/2026", "--out", str(salida)])
    assert code == 2 and "non_compliant" in out
    assert [r["status"] for r in _read(str(salida))] == [
        "non_compliant", "compliant", "compliant"]
    code, _, _ = _run(capsys, ["compliance", _csv(tmp_path, "d.csv", _CUMPLIMIENTO[1:])])
    assert code == 0


def test_cli_normas_de_carbon_en_demand(tmp_path, capsys):
    code, _, err = _run(capsys, ["demand", _csv(tmp_path, "s.csv", [_FRENTE]),
                                 "--standard", "peru-coal"])
    assert code in (0, 2) and "invalid choice" not in err


def test_cli_compliance_coma_decimal_y_miles(tmp_path, capsys):
    path = tmp_path / "c.csv"
    path.write_text("id;topic;fan_q_m3min;has_control_panel;co_ppm;velocity_ms\n"
                    "F1;main_fan_panel;4.200;no;;\n"
                    "E1;diesel_exhaust;;;1.200;\n"
                    "V1;air_velocity;;;;0,5\n", encoding="utf-8")
    code, out, err = _run(capsys, ["compliance", str(path)])
    assert code == 2, err
    assert "4200" in out and "1200" in out
    assert " re " not in out and "req" in out



def test_cli_compliance_gases_con_punto_y_coma(tmp_path, capsys):
    path = tmp_path / "g.csv"
    path.write_text("id;topic;gas;twa;hours_day;min_gap_min;total_mgm3\n"
                    "G1;gas_exposure;CO;32,5;10;;\n"
                    "P1;dust;;;;;9,5\n", encoding="utf-8")
    code, out, err = _run(capsys, ["compliance", str(path), "--standard", "chile"])
    assert code == 2, err
    assert "32.5" in out and "9.5" in out


def test_cli_compliance_lecturas_de_metano_con_punto_y_coma(tmp_path, capsys):
    path = tmp_path / "m.csv"
    path.write_text("id;topic;interval_min;at_shift_start;before_blasting;ch4_percent\n"
                    "M1;methane_monitoring;45,5;si;yes;\n"
                    "M2;methane_monitoring;90;;;0,6\n", encoding="utf-8")
    code, out, err = _run(capsys, ["compliance", str(path), "--standard", "chile-coal"])
    assert code == 2, err
    assert "45.5" in out and "methane_monitoring" in out and "non_compliant" in out



def test_cli_coal_airway_es_texto(tmp_path, capsys):
    # nanobind acepta True en el CoalAirway opcional: la columna no debe tiparse bool
    from ventpy import cli
    assert cli._column_types()["coal_airway"] is not bool
    path = tmp_path / "v.csv"
    path.write_text("id,topic,velocity_ms,coal_airway\nV1,air_velocity,0.4,production\n",
                    encoding="utf-8")
    code, out, err = _run(capsys, ["compliance", str(path), "--standard", "colombia-coal"])
    assert code == 2, err                       # 0.4 m/s = 24 m/min < 30 (Art. 56, producción)
    assert "non_compliant" in out and " 30 m/min" in out


def test_cli_punto_y_coma_no_lee_0_xxx_como_miles(tmp_path, capsys):
    # un grupo de miles nunca empieza en 0: 0.025 con ';' es un error claro, no 25
    for celda in ("S1;dust;0.025;", "V1;air_velocity;;0.250"):
        path = tmp_path / "s.csv"
        path.write_text("id;topic;silica_mgm3;velocity_ms\n" + celda + "\n", encoding="utf-8")
        code, out, err = _run(capsys, ["compliance", str(path), "--standard", "peru"])
        assert code == 1 and "decimal mark is the comma" in err
    path.write_text("id;topic;silica_mgm3;velocity_ms\nS1;dust;0,025;\n", encoding="utf-8")
    code, out, err = _run(capsys, ["compliance", str(path), "--standard", "peru"])
    assert code == 0, err
    assert "0.025" in out
