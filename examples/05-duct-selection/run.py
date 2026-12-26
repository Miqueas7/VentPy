"""Example 5 - Duct diameter selection: technical vs economic criterion.

Uses ONLY the public API of `ventpy` (`DuctSizingParams`, `EconomicParams`,
`DuctSizingCalculator.calculate` / `.calculate_full`). No CLI: the `ventpy`
command of this repo (`demand`/`gas-limits`/`coverage`/`network`/`fan`, see
`python/ventpy/cli.py`) does not expose `DuctSizingCalculator` yet. It is out
of scope for v1 of the CLI (see the README.md of this example, section
"There is no CLI command for this case").

Case: 1200 m3/min through 400 m of spiral flexible duct
(`AirwayLining.DuctFlexibleSpiral`), maximum air velocity 25 m/s.

- TECHNICAL criterion (`calculate`): chooses the SMALLEST commercial diameter
  that meets the maximum velocity -> 1.07 m.
- ECONOMIC criterion (`calculate_full`): among the feasible diameters, chooses
  the one with the LOWEST total cost (energy + capital) over the operating
  horizon -> 1.22 m, a LARGER diameter than the technical one but with ~40%
  less total cost (lower pressure drop => lower energy consumption of the
  fan, which outweighs the higher capital cost of the duct).

Literature (NOT regulatory): resistance physics from McPherson (2009) Ch. 5
(Atkinson); the list of commercial diameters and the default maximum velocity
are engineering parameters of the project (NOT regulatory, see
`include/ventpy/duct.hpp`).
"""
import ventpy

params = ventpy.DuctSizingParams()
params.q_m3min = 1200.0
params.length_m = 400.0
params.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
params.max_velocity_mps = 25.0

atm = ventpy.AtmosphericParams()

# --- Technical criterion: smallest commercial diameter that meets v <= vmax ---
technical = ventpy.DuctSizingCalculator.calculate(params, atm)

print(f"[technical] selected_diameter_m = {technical.selected_diameter_m}")
print(f"[technical] feasible             = {technical.feasible}")
print(f"[technical] selection_criterion  = {technical.selection_criterion}")

assert technical.feasible is True
assert technical.selected_diameter_m == 1.07

# --- Economic criterion: minimum total cost (energy + capital) among the
# feasible diameters ---
economics = ventpy.EconomicParams()
economics.energy_cost_per_kwh = 0.12
economics.duct_cost_per_m_per_m_diam = 40.0
economics.operating_hours = 4000.0
economics.fan_efficiency = 0.65

economic = ventpy.DuctSizingCalculator.calculate_full(params, atm, economics)

print(f"[economic]  selected_diameter_m = {economic.selected_diameter_m}")
print(f"[economic]  feasible             = {economic.feasible}")
print(f"[economic]  selection_criterion  = {economic.selection_criterion}")

assert economic.feasible is True
assert economic.selected_diameter_m == 1.22
assert "economic" in economic.selection_criterion

# --- The economic diameter (1.22) is larger than the technical one (1.07),
# but its total cost is lower: ~40% saving over the total cost of the
# technical diameter ---
cost_by_diameter = {round(o.diameter_m, 2): o.total_cost for o in economic.options}
technical_total_cost = cost_by_diameter[1.07]
economic_total_cost = cost_by_diameter[1.22]
savings_ratio = 1.0 - (economic_total_cost / technical_total_cost)

print(f"technical total cost (1.07 m) = {technical_total_cost:.2f} USD")
print(f"economic total cost (1.22 m)  = {economic_total_cost:.2f} USD")
print(f"saving                        = {savings_ratio * 100.0:.1f} %")

assert economic_total_cost < technical_total_cost
assert 0.35 <= savings_ratio <= 0.45  # ~40% documented in the README

print("OK: technical 1.07 m vs economic 1.22 m (~40% less total cost)")
