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
print("OK")
