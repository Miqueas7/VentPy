import json

import pytest

import ventpy
from ventpy import cli


_DEVFACE_15W_4200_SCOOP150 = {
    "zone_type": "DevelopmentFace",
    "num_workers": 15,
    "altitude_masl": 4200.0,
    "diesel_fleet": [
        {"name": "Scoop LHD", "horsepower": 150, "availability": 0.85, "utilization": 0.70}
    ],
    "blasting_params": {
        "explosive_kg": 50,
        "gas_volume_per_kg": 0.04,
        "dilution_time_min": 30,
        "face_area_m2": 12,
        "face_length_m": 200,
    },
}

_CHILE_10W_4200_SCOOP150 = {
    "num_workers": 10,
    "altitude_masl": 4200.0,
    "diesel_fleet": [
        {"name": "Scoop LHD", "horsepower": 150, "availability": 0.85, "utilization": 0.70}
    ],
}


def _write_json(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


class TestCmdDemanda:
    def test_demanda_devface_voladura_gobierna_12939(self, tmp_path, capsys):
        archivo = _write_json(tmp_path, "input.json", _DEVFACE_15W_4200_SCOOP150)

        exit_code = cli.main(["demanda", archivo, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        # 50 kg de ANFO en 30 min a 4200 msnm: dilucion de NOx al TWA de NO2
        # del Anexo 15 (3 ppm) = 11251 m3/min, por encima de personal + diesel
        # (15 x 6 = 90, mas 150 HP x 0.85 x 0.70 x 3 = 267.75 -> 268, el
        # factor HP de la norma sin correccion por altitud).
        # Total = ceil(11251 x 1.15) = 12939.
        assert data["q_personnel_m3min"] == 90.0
        assert data["q_diesel_m3min"] == 268.0
        assert data["q_blasting_m3min"] == 11251.0
        assert data["q_total_m3min"] == 12939.0
        assert data["governing_factor"] == "blasting (Q_Exp)"

    def test_demanda_norma_chile(self, tmp_path, capsys):
        archivo = _write_json(tmp_path, "input.json", _CHILE_10W_4200_SCOOP150)

        exit_code = cli.main(["demanda", archivo, "--norma", "chile", "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["standard"] == "DS132_Chile"
        # Factor HP del Art. 132, sin correccion por altitud:
        # 89,25 x 2,83 = 252,58 -> 253; personal 10 x 3 = 30 (Art. 138).
        # El frente suma ambos: 283; total = ceil(283 x 1.15) = 326.
        assert data["q_diesel_m3min"] == 253.0
        assert data["q_personnel_m3min"] == 30.0
        assert data["q_total_m3min"] == 326.0
        assert data["governing_factor"] == "personnel + diesel (Q_Per + Q_Eq)"

    def test_demanda_anexo38_madera_y_temperatura(self, tmp_path, capsys):
        # Total de mina peruano, 10 trabajadores a 0 msnm, area 12 m2:
        # Q_Tr = 10 x 3 = 30 (el total de mina no lleva piso de velocidad);
        # Q_Ma = 100 t x 0.60 (30 % de madera) = 60; Q_Te = 30 x 12 x 2 = 720.
        # Q_T1 = 810; total = ceil(810 x 1.15) = ceil(931.5) = 932.
        archivo = _write_json(tmp_path, "input.json", {
            "zone_type": "GeneralMine", "num_workers": 10, "face_area_m2": 12.0,
            "production_t_per_shift": 100.0, "timber_consumption_pct": 30.0,
            "hot_levels": 2,
        })

        exit_code = cli.main(["demanda", archivo, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["q_timber_m3min"] == 60.0
        assert data["q_temperature_m3min"] == 720.0
        assert data["q_personnel_m3min"] == 30.0
        assert data["q_total_m3min"] == 932.0

    @pytest.mark.parametrize("norma, standard", [
        ("colombia", "D1886_Colombia"),
        ("mexico", "NOM023_Mexico"),
    ])
    def test_demanda_norma_colombia_y_mexico(self, tmp_path, capsys, norma, standard):
        archivo = _write_json(tmp_path, "input.json", _CHILE_10W_4200_SCOOP150)

        exit_code = cli.main(["demanda", archivo, "--norma", norma, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["standard"] == standard
        assert data["q_total_m3min"] > 0

    def test_demanda_clave_desconocida_exit1(self, tmp_path, capsys):
        archivo = _write_json(tmp_path, "input.json", {"trabajadores": 5})

        exit_code = cli.main(["demanda", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "trabajadores" in stderr

    def test_archivo_inexistente_exit1(self, tmp_path, capsys):
        archivo = str(tmp_path / "no_existe.json")

        exit_code = cli.main(["demanda", archivo])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "error:" in stderr
        assert "no_existe.json" in stderr

    def test_modo_texto_advertencias_visibles(self, tmp_path, capsys):
        # 4800 msnm > 4500: dispara la advertencia "ALTITUD EXTREMA" del
        # Governor (governor.hpp::generate_warnings). Caso simple (solo
        # personal) para no acoplar el test a ningun otro factor.
        archivo = _write_json(
            tmp_path, "input.json", {"num_workers": 5, "altitude_masl": 4800.0}
        )

        exit_code = cli.main(["demanda", archivo])

        assert exit_code == 0
        stdout = capsys.readouterr().out
        assert "ALTITUD" in stdout

    def test_valor_tipo_equivocado_exit1(self, tmp_path, capsys):
        # Regresion: un tipo equivocado en un campo escalar debe dar error
        # de entrada limpio, no un traceback (num_workers espera int, no
        # str) - ValueError con la clave senalada, NUNCA un traceback
        # crudo del binding nanobind.
        archivo = _write_json(tmp_path, "input.json", {"num_workers": "quince"})

        exit_code = cli.main(["demanda", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "num_workers" in stderr
        assert "Traceback" not in stderr

    def test_struct_como_lista_exit1(self, tmp_path, capsys):
        # Regresion: un sub-struct (blasting_params) recibido como lista en
        # vez de dict debe dar ValueError nombrando la clave contenedora,
        # no un AttributeError crudo ('list' no tiene .items()).
        archivo = _write_json(tmp_path, "input.json", {"blasting_params": [1, 2]})

        exit_code = cli.main(["demanda", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "blasting_params" in stderr
        assert "Traceback" not in stderr

    def test_punto_de_curva_escalar_exit1(self, tmp_path, capsys):
        # Regresion: un punto de curva escalar (int en vez de [q, p]) no
        # debe tumbar el CLI con un TypeError crudo (len() sobre int) -
        # main() lo captura como red de seguridad -> exit 1.
        payload = {
            "curve": {"fan_id": "LIN", "points": [600]},
            "mode": "simple",
            "r_system_ns2m8": 0.5,
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "Traceback" not in stderr


class TestCmdLmp:
    def test_lmp_chile_co(self, capsys):
        exit_code = cli.main(["lmp", "--norma", "chile", "--gas", "CO", "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["twa_8h"] == 44.0
        assert "40 ppm" in data["regulation_ref"]

    @pytest.mark.parametrize("norma, standard, so2_ref", [
        ("colombia", "D1886_Colombia", "Decreto 1886 de 2015, Art. 39"),
        ("mexico", "NOM023_Mexico", "NOM-010-STPS-2014, Tabla I.1, row 317"),
    ])
    def test_lmp_colombia_y_mexico_so2_sin_twa(self, capsys, norma, standard, so2_ref):
        exit_code = cli.main(["lmp", "--norma", norma, "--gas", "SO2", "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["standard"] == standard
        assert data["twa_8h"] is None      # la norma solo fija corto tiempo
        assert data["stel"] == 0.25
        assert so2_ref in data["regulation_ref"]

    def test_lmp_gas_desconocido_exit1(self, capsys):
        # Las cuatro normas regulan los ocho gases (Chile, NO: DS 594, Art. 66);
        # un nombre de gas que no existe sigue siendo error de entrada.
        exit_code = cli.main(["lmp", "--norma", "chile", "--gas", "XYZ", "--json"])

        assert exit_code == 1
        assert capsys.readouterr().err

    def test_lmp_chile_no(self, capsys):
        exit_code = cli.main(["lmp", "--norma", "chile", "--gas", "NO", "--json"])

        assert exit_code == 0
        assert json.loads(capsys.readouterr().out)["twa_8h"] == 22.0

    def test_lmp_tabla_completa(self, capsys):
        exit_code = cli.main(["lmp", "--norma", "peru", "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert len(data["gas_limits"]) == 8


class TestCmdCobertura:
    def test_cobertura_deficit_zona(self, tmp_path, capsys):
        # Espejo de TestAnalyzeSurvey.test_global_covers_with_zone_in_deficit
        # (tests/python/test_cobertura.py): 2 zonas DevelopmentFace/10 trab.,
        # seccion de 12 m2: requerido 276 cada una (Q_Vel = 12 m2 x 20 m/min
        # = 240, mayor que el personal 60 y 40; x 1.15).
        # 4200msnm->350 medido (OK) y 2500msnm->210 medido (deficit 66).
        # Global cubre (560>=552) pero la zona 2 esta en deficit -> compliant
        # estricto = False -> exit 2.
        payload = {
            "zones": [
                {
                    "zone_name": "Rampa 4200",
                    "input": {
                        "zone_type": "DevelopmentFace",
                        "num_workers": 10,
                        "altitude_masl": 4200.0,
                        "face_area_m2": 12.0,
                    },
                    "measurement": {"q_measured_m3min": 350.0},
                },
                {
                    "zone_name": "Frente N-02",
                    "input": {
                        "zone_type": "DevelopmentFace",
                        "num_workers": 10,
                        "altitude_masl": 2500.0,
                        "face_area_m2": 12.0,
                    },
                    "measurement": {"q_measured_m3min": 210.0},
                },
            ],
        }
        archivo = _write_json(tmp_path, "cobertura.json", payload)

        exit_code = cli.main(["cobertura", archivo, "--json"])

        assert exit_code == 2
        data = json.loads(capsys.readouterr().out)
        assert data["global_compliant"] is True
        assert data["all_zones_compliant"] is False
        assert data["compliant"] is False
        assert data["zones"][1]["deficit_m3min"] == 66.0

    def test_cobertura_clave_desconocida_exit1(self, tmp_path, capsys):
        archivo = _write_json(tmp_path, "cobertura.json", {"zonas": []})

        exit_code = cli.main(["cobertura", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "zonas" in stderr

    def test_cobertura_modo_texto_tabla(self, tmp_path, capsys):
        # Regresion: modo texto debe ser tabla, no el dump generico. La
        # cabecera lleva las columnas esperadas y la zona en deficit debe
        # aparecer marcada como tal.
        payload = {
            "zones": [
                {
                    "zone_name": "Rampa 4200",
                    "input": {
                        "zone_type": "DevelopmentFace",
                        "num_workers": 10,
                        "altitude_masl": 4200.0,
                        "face_area_m2": 12.0,
                    },
                    "measurement": {"q_measured_m3min": 270.0},
                },
                {
                    "zone_name": "Frente N-02",
                    "input": {
                        "zone_type": "DevelopmentFace",
                        "num_workers": 10,
                        "altitude_masl": 2500.0,
                        "face_area_m2": 12.0,
                    },
                    "measurement": {"q_measured_m3min": 150.0},
                },
            ],
        }
        archivo = _write_json(tmp_path, "cobertura.json", payload)

        exit_code = cli.main(["cobertura", archivo])

        assert exit_code == 2
        stdout = capsys.readouterr().out
        assert "ZONE" in stdout
        assert "REQUIRED" in stdout
        assert "MEASURED" in stdout
        assert "COVERAGE" in stdout
        assert "STATUS" in stdout
        assert "DEFICIT" in stdout


_RED_A_BRANCHES = [
    {"branch_id": "F", "from_node": "S", "to_node": "A", "r_manual": 0.05,
     "fan_pressure_pa": 500.0},
    {"branch_id": "P1", "from_node": "A", "to_node": "B", "r_manual": 0.2},
    {"branch_id": "P2", "from_node": "A", "to_node": "B", "r_manual": 0.8},
    {"branch_id": "R", "from_node": "B", "to_node": "S", "r_manual": 0.1},
]

_RED_A_SIN_FAN_BRANCHES = [
    {"branch_id": "F", "from_node": "S", "to_node": "A", "r_manual": 0.05},
    {"branch_id": "P1", "from_node": "A", "to_node": "B", "r_manual": 0.2},
    {"branch_id": "P2", "from_node": "A", "to_node": "B", "r_manual": 0.8},
    {"branch_id": "R", "from_node": "B", "to_node": "S", "r_manual": 0.1},
]


class TestCmdRed:
    def test_red_norma_fija_los_limites_de_velocidad(self, tmp_path, capsys):
        # Galeria de 14 m2 a ~200 m/min: cumple el DS 024 y excede el DS 132
        galeria = {"airway_id": "GAL", "length_m": 100.0, "perimeter_m": 15.0,
                   "area_m2": 14.0, "lining": "Manual", "atkinson_k": 0.012}
        airway = ventpy.AirwayParams()
        for k, v in galeria.items():
            setattr(airway, k, ventpy.AirwayLining.Manual if k == "lining" else v)
        r_gal = ventpy.AtkinsonCalculator.calculate_resistance(
            airway, ventpy.AtmosphericParams()).r_total
        payload = {
            "branches": [
                {"branch_id": "F", "from_node": "S", "to_node": "A",
                 "r_manual": 0.001,
                 "fan_pressure_pa": (r_gal + 0.001) * (2800.0 / 60.0) ** 2},
                {"branch_id": "GAL", "from_node": "A", "to_node": "S",
                 "airway": galeria},
            ],
            "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
        }
        archivo = _write_json(tmp_path, "red.json", payload)

        assert cli.main(["red", archivo, "--json"]) == 0
        peru = json.loads(capsys.readouterr().out)
        assert cli.main(["red", archivo, "--json", "--norma", "chile"]) == 0
        chile = json.loads(capsys.readouterr().out)

        assert peru["warnings"] == []
        assert len(chile["warnings"]) == 1
        assert "DS 132, Art. 138" in chile["warnings"][0]

    def test_red_dos_mallas(self, tmp_path, capsys):
        # Espejo de TestNetworkSolver.test_red_paralela_converge_a_la_solucion_analitica
        # (tests/python/test_red_ventilacion.py): red A, Q de F ~ 2744.974.
        payload = {
            "branches": _RED_A_BRANCHES,
            "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
        }
        archivo = _write_json(tmp_path, "red.json", payload)

        exit_code = cli.main(["red", archivo, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["converged"] is True
        f = data["branches"][0]
        assert f["branch_id"] == "F"
        assert f["q_m3min"] == pytest.approx(2744.974, abs=0.05)

    def test_red_no_converge_exit2(self, tmp_path, capsys):
        payload = {
            "branches": _RED_A_BRANCHES,
            "solver": {"tolerance_m3min": 1e-9, "max_iterations": 1},
        }
        archivo = _write_json(tmp_path, "red.json", payload)

        exit_code = cli.main(["red", archivo, "--json"])

        assert exit_code == 2
        data = json.loads(capsys.readouterr().out)
        assert data["converged"] is False

    def test_red_modo_texto_tabla(self, tmp_path, capsys):
        # Fix round (hallazgo 2): tabla ramal / Q / dP + pie de convergencia.
        payload = {
            "branches": _RED_A_BRANCHES,
            "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
        }
        archivo = _write_json(tmp_path, "red.json", payload)

        exit_code = cli.main(["red", archivo])

        assert exit_code == 0
        stdout = capsys.readouterr().out
        assert "BRANCH" in stdout
        assert "Q [m3/min]" in stdout
        assert "dP [Pa]" in stdout
        assert "F" in stdout


class TestCmdVentilador:
    def test_ventilador_simple(self, tmp_path, capsys):
        # Espejo de TestFanOperatingPoint.test_interseccion_analitica:
        # curva lineal (600,3000)-(3000,600), r=0.5 -> q ~ 2637.29.
        payload = {
            "curve": {
                "fan_id": "LIN",
                "points": [[600.0, 3000.0], [3000.0, 600.0]],
            },
            "mode": "simple",
            "r_system_ns2m8": 0.5,
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["q_m3min"] == pytest.approx(2637.29, abs=0.01)
        assert data["stall_ok"] is True

    def test_ventilador_en_red(self, tmp_path, capsys):
        # Espejo de TestFanOperatingPointInNetwork.test_punto_fijo_converge_al_equilibrio:
        # red A sin fan + curva AX-001 en el ramal F -> q ~ 2797.44.
        payload = {
            "curve": {
                "fan_id": "AX-001",
                "points": [
                    [1200.0, 900.0], [1800.0, 800.0], [2400.0, 650.0],
                    [3000.0, 450.0], [3600.0, 200.0],
                ],
            },
            "mode": "red",
            "fan_branch_id": "F",
            "network": {
                "branches": _RED_A_SIN_FAN_BRANCHES,
                "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
            },
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["q_m3min"] == pytest.approx(2797.44, abs=1.0)
        assert data["network"]["converged"] is True

    def test_ventilador_stall_exit2(self, tmp_path, capsys):
        # Espejo de TestFanOperatingPoint.test_zona_de_stall_detectada:
        # curva con pico, r=5.722049850540529 -> stall_ok False.
        payload = {
            "curve": {
                "fan_id": "PICO",
                "points": [
                    [600.0, 1500.0], [1200.0, 2000.0], [1800.0, 1900.0],
                    [2400.0, 1200.0], [3000.0, 400.0],
                ],
            },
            "mode": "simple",
            "r_system_ns2m8": 5.722049850540529,
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 2
        data = json.loads(capsys.readouterr().out)
        assert data["stall_ok"] is False

    def test_ventilador_red_atmospheric_toplevel_exit1(self, tmp_path, capsys):
        # Fix round (hallazgo 1): en modo "red" la atmosfera vive DENTRO de
        # network{}; un atmospheric de nivel superior se descartaria en
        # silencio (el usuario obtendria un punto de operacion con la
        # atmosfera equivocada sin ninguna senal). Debe rechazarse.
        payload = {
            "curve": {
                "fan_id": "AX-001",
                "points": [
                    [1200.0, 900.0], [1800.0, 800.0], [2400.0, 650.0],
                    [3000.0, 450.0], [3600.0, 200.0],
                ],
            },
            "atmospheric": {"altitude_masl": 4200.0},
            "mode": "red",
            "fan_branch_id": "F",
            "network": {
                "branches": _RED_A_SIN_FAN_BRANCHES,
                "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
            },
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "network" in stderr

    def test_ventilador_modo_red_con_r_system_exit1(self, tmp_path, capsys):
        # Regresion: en modo "red" el sistema resistivo lo define la red
        # (network{}); un r_system_ns2m8 de nivel superior es
        # ambiguo/sobrante y hoy se ignora en silencio (exit 0). Debe
        # rechazarse explicitamente, como ya se hace con "atmospheric".
        payload = {
            "curve": {
                "fan_id": "AX-001",
                "points": [
                    [1200.0, 900.0], [1800.0, 800.0], [2400.0, 650.0],
                    [3000.0, 450.0], [3600.0, 200.0],
                ],
            },
            "mode": "red",
            "fan_branch_id": "F",
            "r_system_ns2m8": 0.5,
            "network": {
                "branches": _RED_A_SIN_FAN_BRANCHES,
                "solver": {"tolerance_m3min": 0.006, "max_iterations": 1000},
            },
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "r_system_ns2m8" in stderr

    def test_ventilador_modo_simple_con_network_exit1(self, tmp_path, capsys):
        # Regresion: espejo del caso anterior - en modo "simple" no hay red,
        # "network"/"fan_branch_id" sobran y hoy se ignoran en silencio
        # (exit 0). Debe rechazarse explicitamente.
        payload = {
            "curve": {
                "fan_id": "LIN",
                "points": [[600.0, 3000.0], [3000.0, 600.0]],
            },
            "mode": "simple",
            "r_system_ns2m8": 0.5,
            "fan_branch_id": "F",
            "network": {"branches": _RED_A_SIN_FAN_BRANCHES},
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo, "--json"])

        assert exit_code == 1
        stderr = capsys.readouterr().err
        assert "network" in stderr or "fan_branch_id" in stderr

    def test_ventilador_modo_texto_bloques(self, tmp_path, capsys):
        # Fix round (hallazgo 2): bloque Q/P de operacion, pico y margen de
        # stall con veredicto, en vez del dump generico.
        payload = {
            "curve": {
                "fan_id": "LIN",
                "points": [[600.0, 3000.0], [3000.0, 600.0]],
            },
            "mode": "simple",
            "r_system_ns2m8": 0.5,
        }
        archivo = _write_json(tmp_path, "ventilador.json", payload)

        exit_code = cli.main(["ventilador", archivo])

        assert exit_code == 0
        stdout = capsys.readouterr().out
        assert "OPERATING POINT" in stdout
        assert "CATALOG PEAK" in stdout
        assert "STALL" in stdout.upper()


class TestMainMisc:
    def test_help_exits_zero(self, capsys):
        exit_code = cli.main(["--help"])

        assert exit_code == 0

    def test_no_command_exits_nonzero(self, capsys):
        exit_code = cli.main([])

        assert exit_code != 0


def test_argumento_invalido_sale_con_1_no_con_2():
    # el 2 está reservado para «resultado no confiable»
    assert cli.main(["demand", "no_importa.json", "--standard", "bolivia"]) == 1


def test_salida_redirigida_en_windows_no_se_corta(tmp_path):
    # con la salida en cp1252 el comando moría sin imprimir nada cuando el aviso llevaba «ΔT»
    import os
    import subprocess
    import sys

    archivo = _write_json(tmp_path, "termico.json", {
        "zone_type": "DevelopmentFace", "num_workers": 5, "altitude_masl": 3000.0,
        "thermal_params": {"virgin_rock_temp_c": 35.0, "depth_below_surface_m": 800.0,
                           "heat_from_equipment_kw": 200.0}})
    entorno = dict(os.environ, PYTHONIOENCODING="cp1252",
                   PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
    r = subprocess.run([sys.executable, "-m", "ventpy.cli", "demand", archivo, "--json"],
                       capture_output=True, env=entorno)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "available DT" in " ".join(json.loads(r.stdout.decode("utf-8"))["warnings"])


def test_json_demasiado_anidado_da_un_error_de_una_linea(tmp_path, capsys):
    archivo = tmp_path / "hondo.json"
    archivo.write_text("[" * 100000, encoding="utf-8")
    assert cli.main(["demand", str(archivo)]) == 1
    assert capsys.readouterr().err.strip().count("\n") == 0
