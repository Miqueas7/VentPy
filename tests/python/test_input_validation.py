"""Inputs that used to slip through and give a wrong demand without an error."""
import math

import pytest

import ventpy as v


def _demand(inp, config=None):
    config = config or v.RegulatoryConfig.peru()
    return v.VentilationGovernor(config).calculate_total_demand(inp)


def _input_with_duct(**duct_fields):
    inp = v.VentilationInput()
    inp.num_workers = 10
    duct = v.DuctParams()
    duct.duct_length_m = 100.0
    duct.num_joints = 10
    for name, value in duct_fields.items():
        setattr(duct, name, value)
    inp.duct_params = duct
    return inp


@pytest.mark.parametrize("fields", [
    {"num_joints": -1},
    {"leakage_per_joint": -0.5},
    {"leakage_per_joint": math.nan},
    {"leakage_per_100m": -5.0},
    {"leakage_per_100m": math.nan},
])
def test_duct_leakage_inputs_must_not_be_negative_or_nan(fields):
    with pytest.raises(ValueError):
        _demand(_input_with_duct(**fields))


@pytest.mark.parametrize("value", [0.5, 0.0, -1.0, math.nan, math.inf])
def test_safety_factor_must_be_finite_and_at_least_one(value):
    inp = v.VentilationInput()
    inp.num_workers = 10
    inp.safety_factor = value
    with pytest.raises(ValueError, match="safety_factor"):
        _demand(inp)


@pytest.mark.parametrize("value", [0.0, -0.5, 1.5, math.nan])
def test_simultaneity_factor_must_be_in_zero_one(value):
    inp = v.VentilationInput()
    inp.num_workers = 10
    inp.simultaneity_factor = value
    with pytest.raises(ValueError, match="simultaneity_factor"):
        _demand(inp)


def test_negative_num_workers_is_rejected():
    inp = v.VentilationInput()
    inp.num_workers = -5
    with pytest.raises(ValueError, match="num_workers"):
        _demand(inp)


def test_coverage_is_compliant_at_the_exact_requirement():
    station = v.AirflowStation()
    station.area_m2 = 10.0
    station.station_id = "E"
    station.velocity_mps = 20 / 60
    measurement = v.ZoneMeasurement()
    measurement.stations = [station]
    result = v.CoverageCalculator.compare_zone(200.0, measurement)
    assert result.compliant
    assert result.deficit_m3min == 0.0


def test_coal_mine_under_mexico_does_not_cite_the_colombian_decree():
    inp = v.VentilationInput()
    inp.num_workers = 10
    inp.coal_mine = True
    result = _demand(inp, v.RegulatoryConfig.mexico())
    coal = [w for w in result.warnings if w.startswith("Coal mine")]
    assert coal and "Decreto 1886" not in coal[0]
    # NOM-023 leaves coal to NOM-032, which asks for 3 m3/min per worker and 6 per HP.
    assert "NOM-032-STPS-2008" in coal[0] and "8.1.10.1" in coal[0]
    colombia = _demand(inp, v.RegulatoryConfig.colombia())
    assert any("Decreto 1886" in w for w in colombia.warnings)


@pytest.mark.parametrize("value", [math.nan, -5.0, 1e6, 5.0])
def test_measured_barometric_pressure_must_be_plausible(value):
    inp = v.VentilationInput()
    inp.num_workers = 10
    atm = v.AtmosphericParams()
    atm.altitude_masl = 4200.0
    atm.barometric_pressure_kpa = value
    inp.atmospheric = atm
    with pytest.raises(ValueError, match="barometric_pressure_kpa"):
        _demand(inp)


def test_zero_barometric_pressure_still_means_not_measured():
    inp = v.VentilationInput()
    inp.num_workers = 10
    atm = v.AtmosphericParams()
    atm.altitude_masl = 4200.0
    inp.atmospheric = atm
    assert _demand(inp).q_total_m3min > 0


def test_config_built_from_a_standard_alone_takes_that_standard_values():
    direct = v.RegulatoryConfig(v.RegulatoryStandard.D1886_Colombia)
    preset = v.RegulatoryConfig.colombia()
    assert direct.diesel_hp_factor == preset.diesel_hp_factor
    assert direct.flow_above_threshold_1 == preset.flow_above_threshold_1
    custom = v.RegulatoryConfig(v.RegulatoryStandard.D1886_Colombia,
                                diesel_hp_factor_m3min=4.0)
    assert custom.diesel_hp_factor == 4.0
    assert custom.flow_above_threshold_1 == preset.flow_above_threshold_1
    assert v.RegulatoryConfig().diesel_hp_factor == 3.0
