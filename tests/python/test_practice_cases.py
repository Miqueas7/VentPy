"""Demand as the standards state it and as published theses and guides compute it.

Each case is a calculation from a public document, named by its id in the
validation catalogue (PE = Peru, CL = Chile, CO = Colombia, MX = Mexico).
"""
import pytest

import ventpy as v


def _demand(config, zone, workers=0, hp=(), altitude=0.0, area=None,
            leakage=None, blasting=None, altitude_correction=None):
    inp = v.VentilationInput()
    inp.zone_type = zone
    if workers:
        inp.num_workers = workers
    atm = v.AtmosphericParams()
    atm.altitude_masl = altitude
    inp.atmospheric = atm
    if area is not None:
        inp.face_area_m2 = area
    if hp:
        fleet = v.DieselFleet()
        for i, power in enumerate(hp):
            fleet.add_equipment(f"E{i}", power, 1.0, 1.0)
        inp.diesel_fleet = fleet
    if leakage is not None:
        inp.leakage_factor = leakage
    if blasting is not None:
        inp.blasting_params = blasting
    if altitude_correction is not None:
        inp.altitude_correction = altitude_correction
    return v.VentilationGovernor(config).calculate_total_demand(inp)


def _blast(kg, minutes=30.0, empirical=False):
    b = v.BlastingParams()
    b.explosive_kg = kg
    b.dilution_time_min = minutes
    b.face_area_m2 = 12.0
    b.face_length_m = 100.0
    b.empirical_dilution = empirical
    return b


MINE = v.ZoneType.GeneralMine


# --- Altitude: the value of the standard, with no extra correction ----------

def test_pe029_personnel_at_4600_masl_is_6_m3min_per_person():
    r = _demand(v.RegulatoryConfig.peru(), MINE, workers=492, altitude=4600.0)
    assert r.q_personnel_m3min == 2952


def test_diesel_at_altitude_uses_the_hp_factor_of_the_standard():
    r = _demand(v.RegulatoryConfig.peru(), MINE, hp=[100], altitude=4200.0)
    assert r.q_diesel_m3min == 300


def test_altitude_correction_is_an_option():
    plain = _demand(v.RegulatoryConfig.peru(), MINE, workers=25, hp=[100],
                    altitude=4200.0)
    corrected = _demand(v.RegulatoryConfig.peru(), MINE, workers=25, hp=[100],
                        altitude=4200.0, altitude_correction=True)
    assert plain.q_personnel_m3min == 150
    assert corrected.q_personnel_m3min > 150
    assert corrected.q_diesel_m3min > 300


def test_co004_mine_total_has_no_altitude_factor():
    r = _demand(v.RegulatoryConfig.colombia(), MINE, workers=65, hp=[481],
                altitude=1900.0, leakage=0.15)
    assert r.q_personnel_m3min == 390
    assert r.q_diesel_m3min == 2886
    assert r.q_total_m3min == pytest.approx(3767, abs=1)


# --- Minimum velocity: only with a given section, never in the mine total ---

def test_pe032_mine_total_has_no_velocity_floor():
    r = _demand(v.RegulatoryConfig.peru(), MINE, workers=17, altitude=165.0)
    assert r.q_personnel_m3min == 51


def test_mine_total_ignores_the_velocity_floor_even_with_a_section():
    r = _demand(v.RegulatoryConfig.peru(), MINE, workers=17, area=12.0)
    assert r.q_governing_m3min == 51


def test_face_without_a_section_has_no_velocity_floor():
    r = _demand(v.RegulatoryConfig.peru(), v.ZoneType.DevelopmentFace, workers=2)
    assert r.q_governing_m3min == 6


def test_face_with_a_section_is_held_by_the_minimum_velocity():
    r = _demand(v.RegulatoryConfig.peru(), v.ZoneType.DevelopmentFace,
                workers=2, area=12.0)
    assert r.q_personnel_m3min == 6
    assert r.q_governing_m3min == 240  # 20 m/min x 12 m2 (Art. 248)
    assert r.governing_factor == "minimum air velocity (Q_Vel)"


def test_mexico_has_no_velocity_floor_without_diesel():
    r = _demand(v.RegulatoryConfig.mexico(), v.ZoneType.DevelopmentFace,
                workers=20, area=28.0)
    assert r.q_governing_m3min == 30


# --- Faces: personnel is added to diesel ------------------------------------

def test_cl006_ramp_adds_personnel_to_diesel():
    r = _demand(v.RegulatoryConfig.chile(), v.ZoneType.Ramp, workers=10,
                hp=[160, 140], altitude=2400.0, area=20.0, leakage=0.30)
    assert r.q_governing_m3min == r.q_personnel_m3min + r.q_diesel_m3min == 879
    assert r.governing_factor == "personnel + diesel (Q_Per + Q_Eq)"
    assert r.q_total_m3min == pytest.approx(1150.5, rel=0.01)


def test_mx016_face_adds_personnel_to_diesel_and_the_floor_is_not_added():
    r = _demand(v.RegulatoryConfig.mexico(), v.ZoneType.DevelopmentFace,
                workers=20, hp=[2033], area=28.0)
    assert r.q_governing_m3min == pytest.approx(4347.6, rel=0.005)


# --- Blasting ----------------------------------------------------------------

def test_co004_blasting_is_reported_but_not_added_under_colombia():
    base = _demand(v.RegulatoryConfig.colombia(), MINE, workers=65, hp=[481],
                   altitude=1900.0, leakage=0.15)
    r = _demand(v.RegulatoryConfig.colombia(), MINE, workers=65, hp=[481],
                altitude=1900.0, leakage=0.15, blasting=_blast(11.5))
    assert r.q_blasting_m3min > 0
    assert r.q_total_m3min == base.q_total_m3min
    assert any("Q_Exp" in w and "not included" in w for w in r.warnings)


def test_blasting_does_not_govern_a_face_under_mexico():
    r = _demand(v.RegulatoryConfig.mexico(), v.ZoneType.DevelopmentFace,
                workers=5, blasting=_blast(50.0))
    assert r.q_governing_m3min == 8  # 5 x 1.5, rounded up
    assert any("Q_Exp" in w and "not included" in w for w in r.warnings)


def test_co004_empirical_blasting_formula():
    r = _demand(v.RegulatoryConfig.colombia(), MINE,
                blasting=_blast(11.5, empirical=True), leakage=0.0)
    assert r.q_blasting_m3min == 192  # 100 x 11.5 x 0.04 / (0.008 x 30)
    assert r.q_total_m3min == 192


def test_cl009_mine_total_with_the_empirical_blasting_formula():
    r = _demand(v.RegulatoryConfig.chile(), MINE, workers=7,
                hp=[173, 280, 163.6], leakage=0.0,
                blasting=_blast(50.0, empirical=True))
    assert r.q_blasting_m3min == 834  # 16.67 x 50
    assert r.q_total_m3min == pytest.approx(2599.47, rel=0.002)
