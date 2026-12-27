"""Example 6 - All the VentPy charts, ready for a report in Word.

Generates one figure per chart of the `ventpy.visualization` module with
synthetic cases (the same ones as examples 1 to 5, 10 and 11) and saves them 16 cm wide,
the usable width of an A4 page. Requires the `viz` extra (matplotlib, numpy).

Usage:
    python run.py            # writes to ./output/
    python run.py img        # regenerates the figures of the README (./img/)

This script IS its own check: it verifies that each file exists and some of
the plotted values against the library.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import ventpy  # noqa: E402
from ventpy import visualization as viz  # noqa: E402

out_dir = Path(__file__).resolve().parent / (sys.argv[1] if len(sys.argv) > 1 else "output")
out_dir.mkdir(exist_ok=True)
peru = ventpy.RegulatoryConfig.peru()
chile = ventpy.RegulatoryConfig.chile()
saved = []


def save(name, fig):
    path = out_dir / f"{name}.png"
    viz.savefig(str(path), fig=fig, width_cm=16, dpi=220)
    plt.close(fig)
    saved.append(path)


# --- Demand (example 1: 15 workers, 4200 m a.s.l., 150 HP scoop) ---------------
def face(values):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = int(round(values["Workers"]))
    inp.altitude_masl = values["Altitude [m a.s.l.]"]
    inp.face_area_m2 = 12.0
    fleet = ventpy.DieselFleet()
    fleet.add_equipment("Scoop LHD", values["Power [HP]"], 0.85, 0.70)
    inp.diesel_fleet = fleet
    return inp


base = {"Workers": 15.0, "Altitude [m a.s.l.]": 4200.0, "Power [HP]": 150.0}
demand = ventpy.VentilationGovernor(peru).calculate_total_demand(face(base))
assert demand.q_total_m3min == 412.0  # ceil((90 + 268) x 1.15)

save("01_comparison", viz.plot_flow_comparison(demand)[0])
save("02_breakdown", viz.plot_flow_breakdown(demand)[0])
save("03_altitude", viz.plot_altitude_corrections()[0])
save("04_personnel_altitude", viz.plot_personnel_flow_vs_altitude()[0])
save("05_diesel_power", viz.plot_diesel_flow(altitude_masl=4200.0)[0])
save("06_sensitivity", viz.plot_demand_sensitivity(face, base, peru)[0])

# --- Criteria one by one -------------------------------------------------------
blasting = ventpy.BlastingParams()
blasting.explosive_kg = 100.0
blasting.dilution_time_min = 30.0
save("07_blasting", viz.plot_blasting_flow_vs_time(blasting, peru)[0])

dust = ventpy.DustParams()
dust.dust_generation_rate_mg_s = 50.0
dust.silica_content_percent = 5.0
save("08_dust", viz.plot_dust_flow(dust, peru)[0])

thermal = ventpy.ThermalParams()
thermal.virgin_rock_temp_c = 35.0
thermal.depth_below_surface_m = 400.0
thermal.heat_from_equipment_kw = 200.0
atm_3000 = ventpy.AtmosphericParams()
atm_3000.altitude_masl = 3000.0
save("09_thermal", viz.plot_thermal_flow_vs_temperature(thermal, atm_3000, peru)[0])

with_leakage = face(base)
save("10_leakage", viz.plot_leakage(with_leakage, peru)[0])
save("11_gases", viz.plot_gas_limits()[0])

# --- Coverage (example 3) and balance per year ---------------------------------
def zone(name, q=None, velocities=()):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = 10
    inp.altitude_masl = 4200.0
    inp.face_area_m2 = 12.0
    measurement = ventpy.ZoneMeasurement()
    if q is not None:
        measurement.q_measured_m3min = q
    else:
        stations = []
        for i, vel in enumerate(velocities):
            st = ventpy.AirflowStation()
            st.station_id, st.area_m2, st.velocity_mps = f"S{i + 1}", 12.0, vel / 60
            stations.append(st)
        measurement.stations = stations
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = name, inp, measurement
    return z


coverage = ventpy.CoverageCalculator.analyze_survey(
    [zone("Ramp 4200", 350.0), zone("Face N-02", 210.0),
     zone("Stope 3", velocities=[25.0, 14.0, 22.0])], peru)
assert coverage.zones[1].deficit_m3min == 66.0
save("12_coverage", viz.plot_coverage(coverage)[0])
save("13_stations", viz.plot_station_velocities(coverage, peru)[0])
save("14_annual_balance", viz.plot_balance_by_year(
    range(2027, 2034), [800, 900, 1100, 1200, 1250, 1300, 1280],
    [820, 930, 1120, 1180, 1300, 1330, 1300], target_range=(100, 105))[0])

# --- Fan in a network (example 4) and duct (example 5) -------------------------
def branch(branch_id, from_node, to_node, r):
    b = ventpy.NetworkBranch()
    b.branch_id, b.from_node, b.to_node, b.r_manual = branch_id, from_node, to_node, r
    return b


network = ventpy.NetworkDefinition()
network.branches = [branch("F", "S", "A", 0.05), branch("P1", "A", "B", 0.2),
                    branch("P2", "A", "B", 0.8), branch("R", "B", "S", 0.1)]
curve = ventpy.FanCurve()
curve.fan_id = "AX-001"
points = []
for q, p in [(1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0), (3000.0, 450.0),
             (3600.0, 200.0)]:
    fp = ventpy.FanCurvePoint()
    fp.q_m3min, fp.pressure_pa = q, p
    points.append(fp)
curve.points = points
solver = ventpy.SolverParams()
solver.tolerance_m3min, solver.max_iterations = 0.006, 1000
fan = ventpy.FanCalculator.operating_point_in_network(
    network, "F", curve, ventpy.AtmosphericParams(), solver, ventpy.FanOperatingParams())
assert abs(fan.q_m3min - 2797.4) < 1.0

save("15_fan", viz.plot_fan_operating_point(curve, fan)[0])
save("16_fan_altitude", viz.plot_fan_altitude(curve)[0])
save("17_system_curves", viz.plot_system_curves(
    {"Branch P1": 0.2, "Branch P2": 0.8, "Return R": 0.1}, 3600.0, fan_curve=curve)[0])
save("18_network", viz.plot_network(fan.network, color_by="q")[0])
save("19_losses", viz.plot_pressure_losses(fan.network)[0])
save("20_profile", viz.plot_pressure_profile(fan.network, ["S", "A", "B", "S"])[0])

duct = ventpy.DuctSizingParams()
duct.q_m3min, duct.length_m = 1200.0, 400.0
duct.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
duct.max_velocity_mps = 25.0
economics = ventpy.EconomicParams()
economics.energy_cost_per_kwh, economics.duct_cost_per_m_per_m_diam = 0.12, 40.0
economics.operating_hours, economics.fan_efficiency = 4000.0, 0.65
selection = ventpy.DuctSizingCalculator.calculate_full(duct, ventpy.AtmosphericParams(),
                                                       economics)
assert abs(selection.selected_diameter_m - 1.22) < 1e-9
save("21_duct", viz.plot_duct_options(selection, max_velocity_mps=duct.max_velocity_mps,
                                       currency="USD")[0])

# Fan design by similarity: the family of example 10, at the air of a mine at 4200 m.
family = []
for fan_id, rows in (("AX-001 25°", [(2600, 2800, 0.60), (4400, 2600, 0.74), (6200, 2150, 0.80),
                                     (8000, 1450, 0.76), (9800, 600, 0.58)]),
                     ("AX-001 30°", [(3000, 3200, 0.62), (5000, 3000, 0.76), (7000, 2500, 0.82),
                                     (9000, 1700, 0.78), (11000, 700, 0.60)])):
    blade = ventpy.FanCurve()
    blade.fan_id, blade.diameter_m, blade.speed_rpm = fan_id, 1.6, 1180.0
    points = []
    for q, p, e in rows:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa, fp.efficiency = q, p, e
        points.append(fp)
    blade.points = points
    family.append(blade)
design_params = ventpy.FanDesignParams()
design_params.air_density_kg_m3 = ventpy.calculate_density_kg_m3(4200.0, 10.0)
design_params.motors_kw = [250.0, 315.0, 355.0, 400.0, 450.0]
design = ventpy.FanCalculator.design(family, 8400.0, 2200.0, design_params)
assert design.motor_kw == 400.0
save("22_fan_design", viz.plot_fan_design(design)[0])

# Trend of the ten monthly gaugings of example 3 (dates MM/DD/YYYY).
import csv  # noqa: E402
from ventpy import tables  # noqa: E402

with open(Path(__file__).resolve().parent.parent / "03-coverage-survey" / "gaugings.csv",
          newline="", encoding="utf-8") as f:
    gaugings = [{k: (v if k == "date" else float(v)) for k, v in row.items()}
                for row in csv.DictReader(f)]
summary = tables.trend_summary(gaugings)
assert summary["coverage_100_on"] == "12/02/2026"
save("23_gauging_trend", viz.plot_gauging_trend(
    tables.gauging_trend(gaugings), summary["leakage_allowance_pct"])[0])

# Rock and air temperatures of the levels of example 9, year by year (whole years).
with open(Path(__file__).resolve().parent.parent / "09-tables" / "lom_temperature.csv",
          newline="", encoding="utf-8") as f:
    levels = [{k: (v if k == "zone" else float(v)) for k, v in row.items()}
              for row in csv.DictReader(f)]
heat = tables.temperature_table(levels)
assert tables.first_temperature_years(heat)["Level 3300"]["above_29_c"] == 2028
save("24_temperature_by_year", viz.plot_temperature_by_year(heat)[0])

# Methane of the coal mine of example 9 (Colombia), year by year.
with open(Path(__file__).resolve().parent.parent / "09-tables" / "lom_methane.csv",
          newline="", encoding="utf-8") as f:
    faces = [{k: (v if k in ("zone", "site") else float(v)) for k, v in row.items()}
             for row in csv.DictReader(f)]
methane = tables.methane_table(faces, standard="colombia")
assert tables.first_methane_deficit_years(methane)["Face 1"] == 2029
save("25_methane_by_year", viz.plot_methane_by_year(methane)[0])

# Energy and cost of the fans of example 9, year by year, with the VFD scenario.
with open(Path(__file__).resolve().parent.parent / "09-tables" / "lom_energy.csv",
          newline="", encoding="utf-8") as f:
    fans = [{k: (v if k == "fan" else float(v) if v else None) for k, v in row.items()}
            for row in csv.DictReader(f)]
energy = tables.energy_table(fans)
assert round(tables.energy_totals(energy)[1]["energy_mwh"], 1) == 2565.4
save("26_energy_by_year", viz.plot_energy_by_year(energy)[0])

# Short-term forecast of the CO and NO2 readings of example 9 (not an alarm system).
with open(Path(__file__).resolve().parent.parent / "09-tables" / "gas_readings.csv",
          newline="", encoding="utf-8") as f:
    gas = list(csv.DictReader(f))
forecast = tables.gas_forecast(gas)
assert tables.first_gas_crossings(forecast)["Level 3300"]["CO"]["forecast"] == "03/02/2027 11:00"
save("27_gas_forecast", viz.plot_gas_forecast(gas, forecast)[0])

# Regulatory compliance of the measurements of example 11, against Peru.
with open(Path(__file__).resolve().parent.parent / "11-compliance" / "compliance.csv",
          newline="", encoding="utf-8") as f:
    measurements = [{k: v or None for k, v in row.items()} for row in csv.DictReader(f)]
compliance = tables.compliance_table(measurements, standard="peru", as_of="12/26/2026")
assert sum(r["status"] == "non_compliant" for r in compliance) == 4
save("28_compliance", viz.plot_compliance(compliance)[0])

assert len(saved) == 28
assert all(p.is_file() and p.stat().st_size > 10_000 for p in saved)
print(f"OK: {len(saved)} figures in {out_dir}")
