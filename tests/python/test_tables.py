"""Calculo por tablas: un DataFrame o una lista de filas en vez de un bucle."""
import math
import subprocess
import sys
from pathlib import Path

import pytest

import ventpy
from ventpy import tables

import json_casos

pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")


SCENARIOS = [
    {"scenario": "A", "zone_type": "DevelopmentFace", "num_workers": 15,
     "altitude_masl": 4200.0},
    {"scenario": "B", "zone_type": "Stope", "num_workers": 8, "altitude_masl": 2500.0,
     "face_area_m2": 12.0, "blasting_params.explosive_kg": 40.0,
     "blasting_params.dilution_time_min": 30.0, "blasting_params.face_area_m2": 12.0,
     "blasting_params.face_length_m": 100.0},
    {"scenario": "C", "zone_type": "Ramp", "num_workers": 4, "altitude_masl": 0.0,
     "atmospheric.dry_bulb_temp_c": 22.0, "standard": "chile"},
]
FLEET = [
    {"scenario": "A", "name": "Scoop", "horsepower": 150, "availability": 0.85,
     "utilization": 0.70},
    {"scenario": "A", "name": "Dumper", "horsepower": 250, "availability": 0.80,
     "utilization": 0.60},
    {"scenario": "C", "name": "Jumbo", "horsepower": 80, "availability": 0.9,
     "utilization": 0.5},
]


def test_demand_table_matches_the_core_row_by_row():
    out = tables.demand_table(SCENARIOS, fleet=FLEET)

    fleet = lambda s: [{k: v for k, v in r.items() if k != "scenario"}
                       for r in FLEET if r["scenario"] == s]
    nested = [
        ({"zone_type": "DevelopmentFace", "num_workers": 15, "altitude_masl": 4200.0,
          "diesel_fleet": fleet("A")}, "peru"),
        ({"zone_type": "Stope", "num_workers": 8, "altitude_masl": 2500.0,
          "face_area_m2": 12.0,
          "blasting_params": {"explosive_kg": 40.0, "dilution_time_min": 30.0,
                              "face_area_m2": 12.0, "face_length_m": 100.0}}, "peru"),
        ({"zone_type": "Ramp", "num_workers": 4, "altitude_masl": 0.0,
          "atmospheric": {"dry_bulb_temp_c": 22.0}, "diesel_fleet": fleet("C")}, "chile"),
    ]
    assert [r["scenario"] for r in out] == ["A", "B", "C"]
    for row, (data, standard) in zip(out, nested):
        code, expected = json_casos.run("demand", data, standard)
        assert code == 0
        expected["warnings"] = " | ".join(expected["warnings"])
        assert {k: v for k, v in row.items() if k != "scenario"} == expected


def test_dataframe_in_dataframe_out_same_values():
    as_list = tables.demand_table(SCENARIOS, fleet=FLEET)
    as_df = tables.demand_table(pd.DataFrame(SCENARIOS), fleet=pd.DataFrame(FLEET))

    assert isinstance(as_list, list)
    assert isinstance(as_df, pd.DataFrame)
    assert as_df.to_dict("records") == as_list


def test_none_and_nan_mean_not_given():
    base = tables.demand_table([{"num_workers": 10, "altitude_masl": 3000.0}])
    blanks = tables.demand_table([{
        "num_workers": 10, "altitude_masl": 3000.0, "face_area_m2": None,
        "simultaneity_factor": float("nan"), "atmospheric.dry_bulb_temp_c": np.nan}])

    assert blanks == base


def test_row_with_all_blasting_cells_empty_has_no_blasting():
    rows = [
        {"num_workers": 10, "altitude_masl": 3000.0, "blasting_params.explosive_kg": 40.0,
         "blasting_params.dilution_time_min": 30.0, "blasting_params.face_area_m2": 12.0,
         "blasting_params.face_length_m": 100.0},
        {"num_workers": 10, "altitude_masl": 3000.0, "blasting_params.explosive_kg": None,
         "blasting_params.dilution_time_min": None, "blasting_params.face_area_m2": None,
         "blasting_params.face_length_m": None},
    ]
    out = tables.demand_table(pd.DataFrame(rows)).to_dict("records")

    assert out[0]["q_blasting_m3min"] > 0
    assert out[1]["q_blasting_m3min"] == 0


def test_unknown_column_fails_before_calculating():
    with pytest.raises(ValueError, match=r"unknown column 'trabajadores'"):
        tables.demand_table([{"num_workers": 10, "trabajadores": 5}])
    with pytest.raises(ValueError, match=r"unknown column 'blasting_params.kilos'"):
        tables.demand_table([{"num_workers": 10, "blasting_params.kilos": 5}])


def test_fleet_needs_scenario_column_and_known_scenarios():
    with pytest.raises(ValueError, match="'scenario' column"):
        tables.demand_table([{"num_workers": 10}], fleet=FLEET)
    with pytest.raises(ValueError, match=r"fleet rows for unknown scenarios: Z"):
        tables.demand_table(SCENARIOS, fleet=FLEET + [
            {"scenario": "Z", "name": "X", "horsepower": 100}])


def test_invalid_standard_names_the_row():
    rows = [{"num_workers": 10}, {"num_workers": 10, "standard": "bolivia"}]
    with pytest.raises(ValueError, match=r"row 2: unknown standard 'bolivia'"):
        tables.demand_table(rows)


def test_many_bad_rows_give_one_error_listing_twenty():
    rows = [{"num_workers": 10, "zone_type": "Nope"} for _ in range(25)]
    with pytest.raises(ValueError) as exc:
        tables.demand_table(rows)

    message = str(exc.value)
    assert message.startswith("25 invalid rows")
    assert message.count("\n  row ") == 20
    assert message.rstrip().endswith("... and 5 more")


def test_numpy_scalars_are_accepted():
    plain = tables.demand_table([{"num_workers": 12, "altitude_masl": 3800.0}])
    numpy_row = tables.demand_table([{"num_workers": np.int64(12),
                                      "altitude_masl": np.float64(3800.0)}])
    assert numpy_row == plain


def test_text_where_a_number_goes_names_row_and_column():
    rows = [{"num_workers": 10}, {"num_workers": 10, "altitude_masl": "alta"}]
    with pytest.raises(ValueError, match=r"row 2: .*'altitude_masl'"):
        tables.demand_table(rows)


def test_core_validation_error_names_the_row():
    rows = [{"num_workers": 10}, {"num_workers": 10, "altitude_masl": -5.0}]
    with pytest.raises(ValueError, match=r"row 2: "):
        tables.demand_table(rows)


def test_fleet_from_table_equals_manual_fleet():
    rows = [{k: v for k, v in r.items() if k != "scenario"} for r in FLEET[:2]]
    fleet = tables.fleet_from_table(pd.DataFrame(rows))

    assert isinstance(fleet, ventpy.DieselFleet)
    assert fleet.size() == 2

    def total(f):
        vi = ventpy.VentilationInput()
        vi.num_workers = 5
        vi.diesel_fleet = f
        return ventpy.VentilationGovernor(
            ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi).q_diesel_m3min

    manual = ventpy.DieselFleet()
    for row in rows:
        item = ventpy.DieselEquipment()
        for key, value in row.items():
            setattr(item, key, value)
        manual.add_equipment(item)
    assert total(fleet) == total(manual) > 0
    with pytest.raises(ValueError, match=r"row 2: .*'horsepower'"):
        tables.fleet_from_table([rows[0], {"name": "X", "horsepower": "mucho"}])


def _fan_example():
    return json_casos.load("04-network-fan/input.json")


def test_fan_curve_from_table_equals_example_curve():
    data = _fan_example()["curve"]
    rows = [{"q_m3min": q, "pressure_pa": p} for q, p in data["points"]]

    curve = tables.fan_curve_from_table(pd.DataFrame(rows), fan_id=data["fan_id"])

    assert curve.fan_id == "AX-001"
    assert [(p.q_m3min, p.pressure_pa) for p in curve.points] == [tuple(p) for p in data["points"]]


def test_network_table_matches_the_core():
    net = _fan_example()["network"]
    # Sin ventilador la red no tiene presion: se le da una al ramal F.
    net["branches"][0]["fan_pressure_pa"] = 800.0
    code, expected = json_casos.run("network", net)
    assert code == 0

    out = tables.network_table(pd.DataFrame(net["branches"]), solver=net["solver"])

    assert isinstance(out, pd.DataFrame)
    rows = out.to_dict("records")
    assert [r["branch_id"] for r in rows] == ["F", "P1", "P2", "R"]
    for row, branch in zip(rows, expected["branches"]):
        assert row["q_m3min"] == branch["q_m3min"]
        assert row["pressure_drop_pa"] == branch["pressure_drop_pa"]
        assert row["converged"] is True


def test_network_from_table_with_airway_columns_and_singularities():
    branches = [
        {"branch_id": "A", "from_node": "1", "to_node": "2", "airway.length_m": 300.0,
         "airway.perimeter_m": 14.0, "airway.area_m2": 12.0, "airway.atkinson_k": 0.012,
         "r_manual": None},
        {"branch_id": "B", "from_node": "2", "to_node": "1", "r_manual": 0.4,
         "airway.length_m": None, "airway.perimeter_m": None, "airway.area_m2": None,
         "airway.atkinson_k": None},
    ]
    singularities = [{"branch_id": "A", "type": "Bend90", "shock_factor_x": 1.2}]
    kind = next(iter(ventpy.SingularityType.__members__))
    singularities[0]["type"] = kind

    net = tables.network_from_table(branches, singularities)

    assert isinstance(net, ventpy.NetworkDefinition)
    assert net.branches[0].airway.length_m == 300.0
    assert len(net.branches[0].airway.singularities) == 1
    assert net.branches[1].r_manual == 0.4
    with pytest.raises(ValueError, match=r"singularities for unknown branches: Z"):
        tables.network_from_table(branches, [{"branch_id": "Z", "type": kind}])


def test_coverage_table_matches_the_core():
    data = json_casos.load("03-coverage-survey/input.json")
    code, report = json_casos.run("coverage", data)
    assert code == 2
    expected = report["zones"]
    zones = [{"zone_name": z["zone_name"], **z["input"],
              "q_measured_m3min": z["measurement"]["q_measured_m3min"]}
             for z in data["zones"]]

    out = tables.coverage_table(zones)

    assert [r["zone_name"] for r in out] == [z["zone_name"] for z in expected]
    for row, zone in zip(out, expected):
        for key in ("status", "q_required_m3min", "q_measured_m3min", "deficit_m3min",
                    "compliant", "regulation_ref"):
            assert row[key] == zone[key]
    assert out[1]["deficit_m3min"] == 66.0


def test_coverage_table_with_stations():
    zones = [{"zone_name": "Z1", "num_workers": 10, "altitude_masl": 2500.0}]
    stations = [{"zone_name": "Z1", "station_id": "E1", "area_m2": 10.0, "velocity_mps": 0.5},
                {"zone_name": "Z1", "station_id": "E2", "area_m2": 8.0, "velocity_mps": 0.5}]

    out = tables.coverage_table(zones, stations=stations)

    assert out[0]["q_measured_m3min"] == pytest.approx((10.0 + 8.0) * 0.5 * 60.0)
    assert not math.isnan(out[0]["coverage_ratio"])


def test_importing_tables_does_not_import_pandas():
    code = "import sys, ventpy.tables; sys.exit(1 if 'pandas' in sys.modules else 0)"
    env_path = str(Path(tables.__file__).resolve().parents[1])
    result = subprocess.run([sys.executable, "-c", code], env={
        **__import__("os").environ, "PYTHONPATH": env_path})
    assert result.returncode == 0


def test_fleet_takes_the_emission_fields_the_docs_point_to():
    fleet = [{"scenario": "a", "name": "LHD", "horsepower": 150, "availability": 0.85,
              "utilization": 0.7, "has_dpf": True, "has_doc": True, "no2_fraction_of_nox": 0.3}]
    out = tables.demand_table([{"scenario": "a", "zone_type": "DevelopmentFace",
                                "num_workers": 5}], fleet=fleet)
    assert out[0]["q_diesel_m3min"] > 0


def test_a_repeated_scenario_with_a_fleet_is_an_error():
    filas = [{"scenario": "A", "zone_type": "Stope", "num_workers": 10},
             {"scenario": "A", "zone_type": "Stope", "num_workers": 12}]
    flota = [{"scenario": "A", "name": "Scoop", "horsepower": 150,
              "availability": 0.85, "utilization": 0.7}]
    with pytest.raises(ValueError, match="scenario 'A' is repeated"):
        tables.demand_table(filas, fleet=flota)


def test_a_fan_family_error_names_the_fan_once():
    filas = [{"fan_id": "A", "q_m3min": 600, "pressure_pa": 2000, "efficiency": 0.7},
             {"fan_id": "A", "q_m3min": 1200, "pressure_pa": 1800}]
    with pytest.raises(ValueError) as exc:
        tables.fan_family_from_table(filas)
    assert str(exc.value).count("fan 'A'") == 1


def test_an_explicit_zero_efficiency_says_it_counts_as_not_given():
    filas = [{"fan_id": "A", "q_m3min": 600, "pressure_pa": 2000, "efficiency": 0.0},
             {"fan_id": "A", "q_m3min": 1200, "pressure_pa": 1800, "efficiency": 0.7}]
    with pytest.raises(ValueError, match="a 0 counts as not given"):
        tables.fan_family_from_table(filas)


# --- P1: balance por año del plan de minado ---------------------------------
LOM = [
    {"year": 2028, "zone_type": "DevelopmentFace", "num_workers": 40, "altitude_masl": 4200.0,
     "q_supplied_m3min": 200.0},
    {"year": 2027, "zone_type": "DevelopmentFace", "num_workers": 20, "altitude_masl": 4200.0,
     "q_supplied_m3min": 5000.0},
    {"year": 2029, "zone_type": "DevelopmentFace", "num_workers": 60, "altitude_masl": 4200.0,
     "q_supplied_m3min": 300.0},
]
LOM_FLEET = [{"year": 2029, "name": "Scoop", "horsepower": 150, "availability": 0.85,
              "utilization": 0.70}]


def test_balance_table_is_the_demand_of_each_year_against_the_supplied_airflow():
    out = tables.balance_table(LOM, fleet=LOM_FLEET)
    assert [r["year"] for r in out] == [2027, 2028, 2029]   # ordered by year
    demand = tables.demand_table(
        [{"scenario": r["year"], **{k: v for k, v in r.items()
                                     if k not in ("year", "q_supplied_m3min")}}
         for r in sorted(LOM, key=lambda r: r["year"])],
        fleet=[{"scenario": 2029, **{k: v for k, v in LOM_FLEET[0].items() if k != "year"}}])
    for row, d, src in zip(out, demand, sorted(LOM, key=lambda r: r["year"])):
        assert row["q_required_m3min"] == pytest.approx(d["q_total_m3min"])
        assert row["q_supplied_m3min"] == src["q_supplied_m3min"]
        assert row["coverage_pct"] == pytest.approx(
            100 * src["q_supplied_m3min"] / d["q_total_m3min"])
        assert row["difference_m3min"] == pytest.approx(
            src["q_supplied_m3min"] - d["q_total_m3min"])
        assert row["in_deficit"] == (src["q_supplied_m3min"] < d["q_total_m3min"])
        assert row["governing_factor"] == d["governing_factor"]
    assert [r["in_deficit"] for r in out] == [False, True, True]


def test_balance_table_dataframe_in_dataframe_out():
    df = tables.balance_table(pd.DataFrame(LOM))
    assert isinstance(df, pd.DataFrame)
    assert list(df["year"]) == [2027, 2028, 2029]


@pytest.mark.parametrize("year", ["01/15/2027", "2027-01-15", 2027.5, None])
def test_balance_year_must_be_a_whole_year_not_a_date(year):
    with pytest.raises(ValueError, match=r"row 1: .*year"):
        tables.balance_table([{**LOM[0], "year": year}])


def test_balance_year_given_as_text_or_float_is_accepted():
    out = tables.balance_table([{**LOM[0], "year": "2028"}, {**LOM[1], "year": 2027.0}])
    assert [r["year"] for r in out] == [2027, 2028]


def test_balance_repeated_year_is_an_error():
    with pytest.raises(ValueError, match="year 2028 is repeated"):
        tables.balance_table([LOM[0], LOM[0]])


@pytest.mark.parametrize("q", [None, -5.0, "a lot"])
def test_balance_needs_a_supplied_airflow_per_year(q):
    with pytest.raises(ValueError, match=r"row 1: .*q_supplied_m3min"):
        tables.balance_table([{**LOM[0], "q_supplied_m3min": q}])


def test_balance_takes_one_standard_for_the_whole_plan():
    with pytest.raises(ValueError, match="unknown column 'standard'"):
        tables.balance_table([{**LOM[0], "standard": "chile"}])
    chile = tables.balance_table(LOM, standard="chile")
    peru = tables.balance_table(LOM)
    assert chile[0]["q_required_m3min"] != peru[0]["q_required_m3min"]


def test_first_deficit_year():
    assert tables.first_deficit_year(tables.balance_table(LOM)) == 2028
    assert tables.first_deficit_year(tables.balance_table(LOM[1:2])) is None
    assert tables.first_deficit_year(tables.balance_table(pd.DataFrame(LOM))) == 2028
