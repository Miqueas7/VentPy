"""Example 2 - Same face with diesel equipment, with the Chilean preset DS 132.

Uses ONLY the public API of `ventpy`: `RegulatoryConfig.for_standard(...)` with
`RegulatoryStandard.DS132_Chile` instead of the default `RegulatoryConfig()`
(Peru) of Example 1. 10 workers / 4200 m a.s.l. / 150 HP diesel scoop, no
blasting. The same criterion as in Example 1 governs (personnel plus diesel,
Q_Per + Q_Eq), but with the Chilean figures: 2.83 m3/min per HP (DS 132,
Art. 132) instead of 3.0, and 3 m3/min per person. Q_total = 326.

CLI equivalent:
    ventpy demand examples/02-chile-preset/scenarios.csv --fleet examples/02-chile-preset/fleet.csv --standard chile
"""
import ventpy

config = ventpy.RegulatoryConfig.for_standard(ventpy.RegulatoryStandard.DS132_Chile)
governor = ventpy.VentilationGovernor(config)

inp = ventpy.VentilationInput()
inp.num_workers = 10
inp.altitude_masl = 4200.0
inp.face_area_m2 = 12.0

fleet = ventpy.DieselFleet()
scoop = ventpy.DieselEquipment()
scoop.name = "Scoop LHD"
scoop.horsepower = 150
scoop.availability = 0.85
scoop.utilization = 0.70
fleet.add_equipment(scoop)
inp.diesel_fleet = fleet

result = governor.calculate_total_demand(inp)

print(f"standard          = {result.standard.name}")
print(f"q_total_m3min       = {result.q_total_m3min}")
print(f"governing_factor   = {result.governing_factor}")
print(f"diesel_hp_factor   = {config.diesel_hp_factor}")
print(f"min_flow_per_person = {config.min_flow_per_person}")
print(f"flow_above_t1/t2/t3 = "
      f"{config.flow_above_threshold_1}/{config.flow_above_threshold_2}/"
      f"{config.flow_above_threshold_3}")

# --- Personnel plus diesel govern. HP factor of Art. 132, with no altitude
# correction: 89.25 HP x 2.83 = 252.58 -> 253; personnel: 10 x 3 = 30;
# sum = 283; total = ceil(283 x 1.15) = ceil(325.45) = 326 ---
assert result.standard == ventpy.RegulatoryStandard.DS132_Chile
assert result.q_diesel_m3min == 253.0
assert result.q_personnel_m3min == 30.0
assert result.q_governing_m3min == 283.0
assert result.q_total_m3min == 326.0
assert result.governing_factor == "personnel + diesel (Q_Per + Q_Eq)"

# --- Gas check at the Chilean LPP of NO2 (2.6 ppm, DS 594 Art. 66): the
# exhaust NO2 (15 % of the NOx) asks for 289.24 m3/min, more than the 253 of
# the standard. Q_Eq does not change: the difference is reported as a
# warning ---
assert result.diesel.target_nox_ppm == 2.6
assert abs(result.diesel.q_for_nox_dilution - 289.24) < 0.01
assert len(result.diesel.warnings) == 1
assert "NO2" in result.diesel.warnings[0]

# --- DS 132, Art. 138 inc. 3: average velocity between 15 and 150 m/min.
# Q_Vel = 12 m2 x 15 m/min = 180, less than the 283 that govern; the airflow
# gives 283 / 12 = 23.6 m/min, within the range ---
assert result.q_velocity_m3min == 180.0
assert abs(result.velocity_at_face_mps * 60 - 283.0 / 12.0) < 1e-9
assert result.velocity_ok is True

# --- DS 132, Art. 132: diesel factor 2.83 m3/min/HP (against 3.0 in Peru) ---
assert config.diesel_hp_factor == 2.83

# --- DS 132, Art. 138: 3 m3/min per person with NO altitude step (unlike the
# Peruvian Art. 247, which steps up to 4/5/6 m3/min above
# 1500/3000/4000 m a.s.l.). The 3 thresholds are neutralized to the same
# value. ---
assert config.min_flow_per_person == 3.0
assert config.flow_above_threshold_1 == 3.0
assert config.flow_above_threshold_2 == 3.0
assert config.flow_above_threshold_3 == 3.0

print("OK: q_total_m3min == 326.0 with the Chile preset (Art. 132/138, no altitude step)")
