"""Example 8 - Complete case of a synthetic mine at 4200 m a.s.l.

Goes through the VentPy workflow from end to end on an invented mine (no data
comes from a real mine):

1. Demand of the mine total (DS 024-2016-EM, Anexo 38) and of each working.
2. Network of 15 workings with their Atkinson resistance (lining,
   cross-section and length), regulators on levels 1 and 2 and the exhaust
   raise.
3. Main fan coupled to the network, with the curve corrected to the site
   density and its stall margin.
4. Coverage: required airflow against the one the network delivers in each
   working.
5. The same mine under the four standards of VentPy.

    python run.py            # prints and checks
    python run.py output/    # also saves case.json in that folder
"""
import json
import math
import sys
from pathlib import Path

import ventpy

ALT = 4200.0
L = ventpy.AirwayLining
PERU = ventpy.RegulatoryConfig()

ATM = ventpy.AtmosphericParams()
ATM.altitude_masl = ALT
ATM.dry_bulb_temp_c = 8.0

# --- Mine ----------------------------------------------------------------------
# Three levels. On each one, a stope with its scoop and a development face with
# its jumbo. Two low-profile trucks haul the ore up the ramp.
SCOOP, JUMBO, TRUCK = ("Scoop", 150.0, 0.85, 0.70), ("Jumbo", 100.0, 0.80, 0.50), \
    ("Truck", 300.0, 0.90, 0.60)
MINE_FLEET = [SCOOP] * 3 + [JUMBO] * 3 + [TRUCK] * 2
STOPE, DEVELOPMENT = [SCOOP], [JUMBO]


def fleet(equipment):
    f = ventpy.DieselFleet()
    for name, hp, dm, fu in equipment:
        f.add_equipment(name, hp, dm, fu)
    return f


def vent_input(zone_type, workers, equipment, area=16.0):
    e = ventpy.VentilationInput()
    e.zone_type = zone_type
    e.num_workers = workers
    e.altitude_masl = ALT
    e.face_area_m2 = area
    e.diesel_fleet = fleet(equipment)
    return e


def mine():
    e = vent_input(ventpy.ZoneType.GeneralMine, 90, MINE_FLEET)
    e.production_t_per_shift = 1500.0   # Anexo 38 lit. b: no timber consumption
    e.timber_consumption_pct = 0.0
    e.hot_levels = 0                    # Anexo 38 lit. c: no hot workings
    return e


# --- Network -------------------------------------------------------------------
def working(bid, a, b, length, area, perimeter, lining, regulator_x=0.0):
    w = ventpy.AirwayParams()
    w.airway_id, w.length_m, w.area_m2, w.perimeter_m = bid, length, area, perimeter
    w.lining = lining
    if regulator_x > 0:   # regulator: shock loss with factor X (McPherson eq. 5.18)
        s = ventpy.AirwaySingularity()
        s.type, s.shock_factor_x = ventpy.SingularityType.Manual, regulator_x
        w.singularities = [s]
    r = ventpy.NetworkBranch()
    r.branch_id, r.from_node, r.to_node, r.airway = bid, a, b, w
    return r


def build_network():
    ramp = (22.5, 19.0)                        # 5.0 x 4.5 m
    drift = (18.0, 17.0)                       # 4.5 x 4.0 m
    working_4x4 = (16.0, 16.0)                 # 4.0 x 4.0 m
    raise_ = (math.pi * 3.1 ** 2 / 4, math.pi * 3.1)   # 3.1 m raise bore
    branches = [working("RAMP-1", "SURF", "N1", 900, *ramp, L.ArchedRampBolted),
                working("RAMP-2", "N1", "N2", 350, *ramp, L.ArchedRampBolted),
                working("RAMP-3", "N2", "N3", 350, *ramp, L.ArchedRampBolted)]
    for level, x in ((1, 88.0), (2, 18.0), (3, 0.0)):
        branches += [
            working(f"DRIFT-{level}", f"N{level}", f"L{level}", 200, *drift,
                    L.ArchedDriftBolted, regulator_x=x),
            working(f"STOPE-{level}", f"L{level}", f"R{level}", 180, *working_4x4,
                    L.UnlinedTypical),
            working(f"DEV-{level}", f"L{level}", f"R{level}", 260, *working_4x4,
                    L.UnlinedTypical)]
    branches += [working("RAISE-3", "R3", "R2", 120, *raise_, L.UnlinedMinorIrreg),
                 working("RAISE-2", "R2", "R1", 120, *raise_, L.UnlinedMinorIrreg),
                 working("RAISE-1", "R1", "SURF", 420, *raise_, L.UnlinedMinorIrreg)]
    d = ventpy.NetworkDefinition()
    d.branches = branches
    return d


def fan_curve():
    """Catalog axial fan, referred to 1.2 kg/m3, with a peak (stall) at 3600 m3/min."""
    c = ventpy.FanCurve()
    c.fan_id = "AX-2400"
    points = []
    for q, p in [(2400, 1450), (3000, 1560), (3600, 1620), (4200, 1590), (4800, 1500),
                 (5400, 1360), (6000, 1170), (6600, 930), (7200, 640), (7800, 300)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = float(q), float(p)
        points.append(fp)
    c.points = points
    return c


# --- 1. Demand -----------------------------------------------------------------
demand = ventpy.VentilationGovernor(PERU).calculate_total_demand(mine())
req_stope = ventpy.VentilationGovernor(PERU).calculate_total_demand(
    vent_input(ventpy.ZoneType.Stope, 10, STOPE)).q_total_m3min
req_development = ventpy.VentilationGovernor(PERU).calculate_total_demand(
    vent_input(ventpy.ZoneType.DevelopmentFace, 6, DEVELOPMENT)).q_total_m3min

# --- 2 and 3. Network and fan --------------------------------------------------
solver = ventpy.SolverParams()
solver.tolerance_m3min, solver.max_iterations = 0.06, 20000
op = ventpy.FanCalculator.operating_point_in_network(
    build_network(), "RAISE-1", fan_curve(), ATM, solver, ventpy.FanOperatingParams())
q_network = {b.branch_id: abs(b.q_m3min) for b in op.network.branches}

# --- 4. Coverage ---------------------------------------------------------------
def zone(name, zone_input, q):
    m = ventpy.ZoneMeasurement()
    m.q_measured_m3min = q
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = name, zone_input, m
    return z


zones = []   # the mine total is not part of the survey: it is compared separately with Anexo 38
for n in (1, 2, 3):
    zones.append(zone(f"Stope L{n}", vent_input(ventpy.ZoneType.Stope, 10, STOPE),
                      q_network[f"STOPE-{n}"]))
    zones.append(zone(f"Development L{n}",
                      vent_input(ventpy.ZoneType.DevelopmentFace, 6, DEVELOPMENT),
                      q_network[f"DEV-{n}"]))
coverage = ventpy.CoverageCalculator.analyze_survey(zones, PERU)

# --- 5. Four standards ---------------------------------------------------------
standards = {}
for name, std in ventpy.RegulatoryStandard.__members__.items():
    cfg = ventpy.RegulatoryConfig.for_standard(std)
    e = mine()
    if std != ventpy.RegulatoryStandard.DS024_Peru:   # Anexo 38 is Peruvian only
        e.production_t_per_shift = None
        e.timber_consumption_pct = None
        e.hot_levels = None
    r = ventpy.VentilationGovernor(cfg).calculate_total_demand(e)
    standards[name] = {
        "q_personnel": r.q_personnel_m3min, "q_diesel": r.q_diesel_m3min,
        "q_total": r.q_total_m3min,
        "q_no2_check": r.diesel.q_for_nox_dilution,
        "no2_warning": any(w.startswith("Q_Eq: Diluting exhaust NO2") for w in r.warnings)}

# --- Results -------------------------------------------------------------------
print(f"Total demand (Anexo 38): {demand.q_total_m3min:.0f} m3/min "
      f"(personnel {demand.q_personnel_m3min:.0f}, diesel {demand.q_diesel_m3min:.0f}, "
      f"{demand.governing_factor})")
print(f"Required per stope: {req_stope:.0f} | per development face: "
      f"{req_development:.0f} m3/min")
print(f"Fan {op.fan_id}: Q = {op.q_m3min:.0f} m3/min, p = {op.pressure_pa:.0f} Pa, "
      f"rho = {op.air_density_kg_m3:.3f} kg/m3, stall margin "
      f"{100 * op.stall_margin_actual:+.0f} %")
print(f"  {'Mine total':16s} req {demand.q_total_m3min:6.0f}  network {op.q_m3min:6.0f}  "
      f"coverage {100 * op.q_m3min / demand.q_total_m3min:5.0f} %")
for z in coverage.zones:
    print(f"  {z.zone_name:16s} req {z.q_required_m3min:6.0f}  "
          f"network {z.q_measured_m3min:6.0f}  "
          f"coverage {100 * z.coverage_ratio:5.0f} %  compliant={z.compliant}")
for n, d in standards.items():
    print(f"  {n:15s} Q_per {d['q_personnel']:6.0f}  Q_Eq {d['q_diesel']:6.0f}  "
          f"Q_total {d['q_total']:6.0f}  NO2 {d['q_no2_check']:7.0f}  "
          f"warning={d['no2_warning']}")

# --- Checks --------------------------------------------------------------------
assert op.converged and op.network.converged
assert op.stall_ok and op.in_curve_range
assert all(z.compliant for z in coverage.zones)
assert op.q_m3min >= demand.q_total_m3min
assert all(standards[n]["no2_warning"]
           for n in ("DS132_Chile", "D1886_Colombia", "NOM023_Mexico"))
assert not standards["DS024_Peru"]["no2_warning"]

if len(sys.argv) > 1:
    out_dir = Path(__file__).parent / sys.argv[1]
    out_dir.mkdir(parents=True, exist_ok=True)
    case = {
        "demand": {"q_total": demand.q_total_m3min, "q_personnel": demand.q_personnel_m3min,
                   "q_diesel": demand.q_diesel_m3min, "governing": demand.governing_factor,
                   "q_stope": req_stope, "q_development": req_development},
        "fan": {"q": op.q_m3min, "p": op.pressure_pa, "rho": op.air_density_kg_m3,
                "stall_margin": op.stall_margin_actual, "q_peak": op.q_peak_m3min},
        "network": {"branches": len(q_network), "meshes": op.network.mesh_count,
                    "iterations": op.network.iterations, "q": q_network},
        "coverage": [{"zone": "Mine total", "required": demand.q_total_m3min,
                      "delivered": op.q_m3min,
                      "ratio": op.q_m3min / demand.q_total_m3min}]
                    + [{"zone": z.zone_name, "required": z.q_required_m3min,
                        "delivered": z.q_measured_m3min, "ratio": z.coverage_ratio}
                       for z in coverage.zones],
        "standards": standards,
    }
    (out_dir / "case.json").write_text(json.dumps(case, indent=2), encoding="utf-8")
print("OK: the synthetic mine complies in all its workings")
