"""Example 10 - Fan design by similarity (fan laws), with its chart.

A fan family (one curve per blade angle, measured at 1.6 m and 1180 rpm) comes
from a CSV file. The design finds the diameter and speed that put the point of
highest efficiency on the duty point of a mine at 4200 m a.s.l., picks the
motor and draws the curves. Synthetic data, not a manufacturer's catalog.

Usage:
    python run.py            # writes the charts to ./output/

This script IS its own check: it ends in `assert` against the library.
"""
import csv
import sys
from pathlib import Path

import ventpy
from ventpy import tables

HERE = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # the curve name carries a degree sign


def read(name):
    """CSV -> list of dicts; numbers are converted."""
    def cell(text):
        try:
            return float(text)
        except ValueError:
            return text
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return [{k: cell(v) for k, v in row.items()} for row in csv.DictReader(f)]


family = tables.fan_family_from_table(read("family.csv"), diameter_m=1.6, speed_rpm=1180.0)
rho = ventpy.calculate_density_kg_m3(4200.0, 10.0)   # air of the mine

params = ventpy.FanDesignParams()
params.air_density_kg_m3 = rho
params.motors_kw = [250.0, 315.0, 355.0, 400.0, 450.0]
result = ventpy.FanCalculator.design(family, 8400.0, 2200.0, params)

print(f"design curve  {result.fan_id}")
print(f"diameter      {result.diameter_m:.3f} m")
print(f"speed         {result.speed_rpm:.0f} rpm")
print(f"efficiency    {100 * result.efficiency:.0f} %")
print(f"shaft power   {result.shaft_power_kw:.0f} kW  ->  motor {result.motor_kw:g} kW")

# The duty point lies on the scaled design curve, at the air of the mine.
design_curve = result.curves[result.design_index]
assert abs(ventpy.FanCalculator.pressure_at(design_curve, 8400.0, rho) - 2200.0) < 1e-6
# Free design: the duty point is the point of highest efficiency.
assert result.efficiency == result.efficiency_bep == 0.82
# Shaft power = (Q/60) * P / efficiency; the motor is the smallest that covers it.
assert abs(result.shaft_power_kw - (8400.0 / 60) * 2200.0 / 0.82 / 1000) < 1e-9
assert result.motor_kw == min(m for m in params.motors_kw if m >= result.shaft_power_kw)

# With the speed fixed at the catalog one, the design finds only the diameter.
params.speed_rpm = 1180.0
fixed = ventpy.FanCalculator.design(family, 8400.0, 2200.0, params)
assert fixed.speed_rpm == 1180.0 and fixed.efficiency < result.efficiency
print(f"at 1180 rpm   {fixed.diameter_m:.3f} m, efficiency {100 * fixed.efficiency:.0f} %")

try:
    import matplotlib
except ImportError:
    matplotlib = None
if matplotlib is not None:
    matplotlib.use("Agg")
    from ventpy import visualization as viz
    out_dir = HERE / (sys.argv[1] if len(sys.argv) > 1 else "output")
    out_dir.mkdir(exist_ok=True)
    for lang in ("en", "es"):
        fig, _ = viz.plot_fan_design(result, lang=lang)
        viz.savefig(str(out_dir / f"fan_design_{lang}.png"), fig=fig, width_cm=16)
        assert (out_dir / f"fan_design_{lang}.png").stat().st_size > 10_000
print("OK")
