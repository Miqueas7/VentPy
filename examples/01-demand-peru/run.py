"""Example 1 - Ventilation demand of a development face (Peruvian standard).

Reproduces, using ONLY the public API of `ventpy` (without going through
`ventpy.cli`), the case of 15 workers / 4200 m a.s.l. / 150 HP diesel scoop
documented in the README.md of this example (no blasting: see the note in the
README). This script IS its own check: if any `assert` fails, the reference
number (520 m3/min) no longer holds.

CLI equivalent:
    ventpy demand examples/01-demand-peru/input.json --json
"""
import ventpy

config = ventpy.RegulatoryConfig()  # default = DS024_Peru
governor = ventpy.VentilationGovernor(config)

inp = ventpy.VentilationInput()
inp.zone_type = ventpy.ZoneType.DevelopmentFace
inp.num_workers = 15
inp.altitude_masl = 4200.0

fleet = ventpy.DieselFleet()
scoop = ventpy.DieselEquipment()
scoop.name = "Scoop ST7"
scoop.horsepower = 150
scoop.availability = 0.85
scoop.utilization = 0.70
fleet.add_equipment(scoop)
inp.diesel_fleet = fleet

result = governor.calculate_total_demand(inp)

print(f"standard              = {result.standard.name}")
print(f"q_personnel_m3min      = {result.q_personnel_m3min}")
print(f"q_diesel_m3min         = {result.q_diesel_m3min}")
print(f"q_blasting_m3min       = {result.q_blasting_m3min}")
print(f"governing_factor       = {result.governing_factor}")
print(f"q_total_m3min           = {result.q_total_m3min}")
print(f"velocity_at_face_mps   = {result.velocity_at_face_mps}")
print(f"velocity_ok             = {result.velocity_ok}")
print(f"diesel.regulation_ref  = {result.diesel.regulation_ref}")

# --- The total airflow is governed by the diesel equipment (Q_Eq) ---
assert result.q_total_m3min == 520.0
assert result.governing_factor == "diesel (Q_Eq)"

# --- Q_Eq is the figure of the standard (HP factor of Anexo 38). The dilution
# of the exhaust CO and NO2 (Tier3 engine by default) to their TWA of Anexo 15
# is calculated as a check: it is not part of Q_Eq and only warns if it
# exceeds it. See the README of this example for the detail. ---
diesel = result.diesel
assert diesel.target_nox_ppm == 3.0
assert diesel.target_co_ppm == 25.0

# EXACT formula of "1. Q by regulatory HP factor" (DS 024-2016-EM, Anexo 38:
# Q_Eq = 3 x HP x Dm x Fu) as the core calculates it
# (include/ventpy/diesel_flow.hpp, DieselFlowCalculator::calculate_full):
#   q_hp_method = total_effective_hp * hp_factor_corrected * simultaneity_factor
# NOTE: it uses `total_effective_hp` (HP with availability/utilization,
# WITHOUT altitude derating) - NOT `total_derated_hp`. `hp_factor_corrected`
# already carries its own volumetric altitude correction.
# `simultaneity_factor` does not travel in the result (it is an input
# parameter), so it is taken from `inp` itself: 1.0 by default, because the
# standard does not provide for simultaneity.
assert inp.simultaneity_factor == 1.0
q_hp = diesel.total_effective_hp * diesel.hp_factor_corrected * inp.simultaneity_factor
print(f"q_hp (HP factor, Anexo 38) = {q_hp}")

assert abs(q_hp - 451.85) < 0.05
assert result.q_diesel_m3min == 452.0  # ceil(451.85)
assert "HP factor" in diesel.regulation_ref

# Gas check: NO2 is 15 % of the NOx (f-NO2, NAEI 2012) and asks for
# 250.68 m3/min at 3 ppm; CO, 137.26 at 25 ppm. Both are below the standard,
# so there is no warning.
assert abs(diesel.q_for_nox_dilution - 250.68) < 0.05
assert abs(diesel.q_for_co_dilution - 137.26) < 0.05
assert diesel.warnings == []

# --- The minimum air velocity at the face (DS 024-2016-EM, Art. 248:
# 20 m/min) gives Q_Per = 12 m2 x 20 m/min = 240: it does not govern Q_total
# (diesel does), but it is part of the mandatory audit of every
# *FlowResult. ---
assert abs(ventpy.get_min_velocity(ventpy.ZoneType.DevelopmentFace) * 60 - 20.0) < 1e-9
assert result.q_personnel_m3min == 240.0
assert result.velocity_ok is True

print("OK: q_total_m3min == 520.0 (diesel governs by the HP factor, minimum velocity met)")
