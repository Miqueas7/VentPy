"""Example 9 - Batch calculation from tables.

Four scenarios and their diesel fleet come from two CSV files. One call
computes the ventilation demand of all of them; no loop is needed.
Synthetic data.
"""
import csv
from pathlib import Path

import ventpy
from ventpy import tables

HERE = Path(__file__).parent


def read(name):
    """CSV -> list of dicts; numbers are converted, empty cells become None."""
    def cell(text):
        if text == "":
            return None
        try:
            return int(text)
        except ValueError:
            try:
                return float(text)
            except ValueError:
                return text
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return [{k: cell(v) for k, v in row.items()} for row in csv.DictReader(f)]


scenarios, fleet = read("scenarios.csv"), read("fleet.csv")
result = tables.demand_table(scenarios, fleet=fleet)

print(f"{'scenario':<12} {'standard':<12} {'governing':<34} {'Q total [m3/min]':>17}")
for row in result:
    print(f"{row['scenario']:<12} {row['standard']:<12} "
          f"{row['governing_factor']:<34} {row['q_total_m3min']:>17.0f}")

# One row of the table equals the same scenario calculated on its own.
inp = ventpy.VentilationInput()
inp.zone_type = ventpy.ZoneType.Stope
inp.num_workers, inp.altitude_masl, inp.face_area_m2 = 14, 3900.0, 20.0
inp.diesel_fleet = tables.fleet_from_table(
    [{k: v for k, v in r.items() if k != "scenario"} for r in fleet if r["scenario"] == "Stope 310"])
single = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
assert result[2]["q_total_m3min"] == single.q_total_m3min

assert [r["standard"] for r in result] == ["DS024_Peru"] * 3 + ["DS132_Chile"]
# Ramp: (6 x 6 + 300 HP x 0.85 x 0.60 x 3) x 1.15 = (36 + 459) x 1.15 -> 570.
# Face N-02: the dilution of the gases of 40 kg of explosive governs.
# Stope: (14 x 5 + ceil(140 x 3 + 28.8 x 3)) x 1.15 = (70 + 507) x 1.15 -> 664.
# Face S-07 (Chile, no diesel): 12 m2 x 15 m/min = 180 > 8 x 3; x 1.15 = 207.
assert [r["q_total_m3min"] for r in result] == [570.0, 10352.0, 664.0, 207.0]
assert result[3]["governing_factor"] == "minimum air velocity (Q_Vel)"

# With pandas the same call takes and returns DataFrames.
try:
    import pandas as pd
except ImportError:
    pd = None
if pd is not None:
    df = tables.demand_table(pd.read_csv(HERE / "scenarios.csv"),
                             fleet=pd.read_csv(HERE / "fleet.csv"))
    assert df["q_total_m3min"].tolist() == [r["q_total_m3min"] for r in result]

# The mine plan year by year: the demand of each year against the airflow the fans
# supply. A projection (engineering criterion), not a compliance verdict.
balance = tables.balance_table(read("lom.csv"), fleet=read("lom_fleet.csv"))
print()
print(f"{'year':<6} {'required':>10} {'supplied':>10} {'coverage %':>11}")
for row in balance:
    print(f"{row['year']:<6} {row['q_required_m3min']:>10.0f} "
          f"{row['q_supplied_m3min']:>10.0f} {row['coverage_pct']:>10.1f}%")
print("first year in deficit:", tables.first_deficit_year(balance))
# 2027: (10 x 5 + 250 HP x 0.80 x 0.70 x 3) x 1.15 = (50 + 420) x 1.15 -> 541.
assert [r["q_required_m3min"] for r in balance] == [541.0, 653.0, 927.0, 1203.0, 1698.0]
assert tables.first_deficit_year(balance) == 2029     # the new fan of 2030 is a year late

# Rock and air temperatures as the levels deepen: when does the air pass 24 C (the
# 30 m/min floor) and 29 C (a WBGT heat stress assessment)? Also a projection.
heat = tables.temperature_table(read("lom_temperature.csv"))
print()
print(f"{'year':<6} {'zone':<12} {'rock C':>7} {'air C':>6}  band")
for row in heat:
    print(f"{row['year']:<6} {row['zone']:<12} {row['rock_temp_c']:>7.1f} "
          f"{row['air_temp_c']:>6.1f}  {row['band']}")
first = tables.first_temperature_years(heat)
print("first years by zone:", first)
# 2029, Level 3300: rock = 10 + 3.0 x 800/100 = 34 C.
assert [r["rock_temp_c"] for r in heat if r["zone"] == "Level 3300"] == [28.0, 31.0, 34.0]
assert first == {"Level 3300": {"from_24_c": 2027, "above_29_c": 2028},
                 "Level 3600": {"from_24_c": None, "above_29_c": None}}

# Methane of a coal mine (Colombia): first the specific emission measured in the return,
# then the airflow that dilutes the peak emission of each year. Also a projection.
gauging = tables.methane_calibration([{"zone": "Return A", "production_t_day": 1440,
                                       "q_return_m3min": 1400, "return_ch4_pct": 0.6,
                                       "intake_ch4_pct": 0.1}])
# 1400 x (0.6 - 0.1) / 100 / (1440 / 1440) = 7.0 m3/t, the value of Return A in the CSV.
assert round(gauging[0]["specific_emission_m3_t"], 6) == 7.0
methane = tables.methane_table(read("lom_methane.csv"), standard="colombia")
print()
print(f"{'year':<6} {'zone':<10} {'CH4 m3/min':>10} {'dilution':>9} {'supplied':>9} {'coverage %':>11}")
for row in methane:
    print(f"{row['year']:<6} {row['zone']:<10} {row['emission_m3min']:>10.2f} "
          f"{row['q_dilution_m3min']:>9.0f} {row['q_supplied_m3min']:>9.0f} "
          f"{row['coverage_pct']:>10.1f}%")
print("first deficit year by zone:", tables.first_methane_deficit_years(methane))
# 2029, Face 1: 2880 / 1440 x 6 = 12 m3/min; x 1.5 x 100 / (1.0 - 0) = 1800 > 1600.
assert [round(r["q_dilution_m3min"]) for r in methane if r["zone"] == "Face 1"] == [1250, 1500, 1800]
assert tables.first_methane_deficit_years(methane) == {"Face 1": 2029, "Return A": None}

# Energy and cost of the fans, year by year, with the VFD scenario where the mine needs
# less air than the fan delivers. No standard requires it: engineering criterion.
energy = tables.energy_table(read("lom_energy.csv"), currency="USD")
print()
print(f"{'year':<6} {'fan':<10} {'kW':>7} {'MWh':>8} {'cost':>9} {'VFD %':>6}")
for row in energy:
    vfd = f"{row['vfd_speed_pct']:>5.1f}%" if row["vfd_speed_pct"] is not None else f"{'-':>6}"
    print(f"{row['year']:<6} {row['fan']:<10} {row['power_kw']:>7.1f} {row['energy_mwh']:>8.1f} "
          f"{row['cost']:>9,.0f} {vfd}")
for total in tables.energy_totals(energy):
    print(f"total {total['year']}: {total['energy_mwh']:,.1f} MWh, {total['cost']:,.0f} USD; "
          f"with VFD {total['vfd_energy_mwh']:,.1f} MWh")
# Main fan, 2028: 100 m3/s x 2000 Pa / 0.8 = 250 kW; x 8760 h = 2190 MWh; with a VFD at
# 5400 / 6000 = 90 % speed, 250 x 0.9^3 = 182.25 kW.
assert [round(r["energy_mwh"], 1) for r in energy if r["fan"] == "Main fan"] == [1971.0, 2190.0, 2628.0]
assert [r["vfd_speed_pct"] for r in energy if r["fan"] == "Main fan"] == [80.0, 90.0, 100.0]

# Short-term forecast of the continuous monitoring: CO and NO2 of one sensor every 5 minutes.
# Holt's exponential smoothing for the next hour, in % of the limit of the standard. It is
# a projection of the trend, NOT an alarm system.
forecast = tables.gas_forecast(read("gas_readings.csv"), horizon_min=60)
print()
print(f"{'gas':<4} {'time':<17} {'forecast':>8} {'band':>15} {'limit':>6}")
for row in forecast:
    if row["step"] in (1, 6, 12):
        print(f"{row['gas']:<4} {row['time']:<17} {row['forecast']:>8.2f} "
              f"{row['lower']:>7.2f}-{row['upper']:<7.2f} {row['limit']:>6g}")
first = tables.first_gas_crossings(forecast)
print("first time at the limit (forecast / upper band):", first)
# CO, Peru: the limit is the 8 h TWA of 25 ppm (DS 024-2016-EM has no ceiling for CO), and
# the CO forecast is above it from the first step; NO2 (STEL 5 ppm) only by its band.
assert first == {"Level 3300": {"CO": {"forecast": "03/02/2027 11:00",
                                       "upper": "03/02/2027 11:00"},
                                "NO2": {"forecast": None, "upper": "03/02/2027 11:20"}}}
print("OK")
