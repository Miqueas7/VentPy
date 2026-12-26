"""Example 7 - Validation of VentPy against independent references.

Each case compares a VentPy result with a reference that does NOT use the
VentPy code:

- Networks with a closed-form solution (series and parallel, Atkinson square
  law).
- A bridge network (not reducible to series/parallel), solved separately with
  scipy.optimize on Kirchhoff's laws.
- A fan with a quadratic curve coupled to a series network.
- The ISA standard atmosphere (ISO 2533:1975) and the diesel factor per HP of
  each standard, calculated by hand.

Prints the table of relative errors and saves it to `validation.csv` if a
folder is given: `python run.py output/`. It ends in `assert`: if it runs
without errors, every case is within its tolerance.

Requires scipy (only for the bridge network).
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import fsolve

import ventpy

TOL_NETWORK = 1e-4  # relative error allowed in networks (solver tolerance)
TOL_FORMULA = 1e-9  # relative error allowed in closed-form formulas
ATM = ventpy.AtmosphericParams()
PARAMS = ventpy.SolverParams()
PARAMS.tolerance_m3min = 1e-4
PARAMS.max_iterations = 5000

cases = []


def record(case, quantity, reference, ventpy_value, tol):
    err = abs(ventpy_value - reference) / abs(reference)
    cases.append({"case": case, "quantity": quantity, "reference": reference,
                  "ventpy": ventpy_value, "relative_error": err, "tolerance": tol})


def branch(bid, a, b, r, p_fan=0.0):
    x = ventpy.NetworkBranch()
    x.branch_id, x.from_node, x.to_node, x.r_manual = bid, a, b, r
    x.fan_pressure_pa = p_fan
    return x


def solve(branches):
    network = ventpy.NetworkDefinition()
    network.branches = branches
    res = ventpy.NetworkSolver.solve(network, ATM, PARAMS)
    assert res.converged
    return {b.branch_id: b.q_m3min / 60.0 for b in res.branches}  # m3/s


# --- 1. Series: a fan of fixed pressure P and three branches in series.
#        Q = sqrt(P / sum R)   (Atkinson, p = R Q^2)
P = 1500.0
R = [0.12, 0.35, 0.08]
q = solve([branch("F", "S", "A", R[0], P), branch("B1", "A", "B", R[1]),
           branch("B2", "B", "S", R[2])])
record("Series", "Q [m3/s]", math.sqrt(P / sum(R)), q["F"], TOL_NETWORK)

# --- 2. Parallel: fan in series with two branches in parallel.
#        R_par = 1 / (1/sqrt(R1) + 1/sqrt(R2))^2 ;  Qi = Q (1/sqrt(Ri)) / sum(1/sqrt(Rj))
RF, R1, R2 = 0.05, 0.2, 0.8
r_par = 1.0 / (1 / math.sqrt(R1) + 1 / math.sqrt(R2)) ** 2
Q = math.sqrt(P / (RF + r_par))
q = solve([branch("F", "S", "A", RF, P), branch("P1", "A", "S", R1),
           branch("P2", "A", "S", R2)])
w1, w2 = 1 / math.sqrt(R1), 1 / math.sqrt(R2)
record("Parallel", "Q total [m3/s]", Q, q["F"], TOL_NETWORK)
record("Parallel", "Q branch 1 [m3/s]", Q * w1 / (w1 + w2), q["P1"], TOL_NETWORK)
record("Parallel", "Q branch 2 [m3/s]", Q * w2 / (w1 + w2), q["P2"], TOL_NETWORK)

# --- 3. Bridge (Wheatstone): S->A (fan), A->B, A->C, B->C (diagonal),
#        B->D, C->D, D->S. No closed form: reference with fsolve on
#        3 node equations (A, B, C) and 4 mesh equations.
Rb = {"F": 0.06, "AB": 0.30, "AC": 0.55, "BC": 0.90, "BD": 0.45, "CD": 0.25, "DS": 0.04}


def kirchhoff(x):
    qF, qAB, qAC, qBC, qBD, qCD, qDS = x
    h = lambda r, z: r * z * abs(z)
    return [qF - qAB - qAC,                     # node A
            qAB - qBC - qBD,                    # node B
            qAC + qBC - qCD,                    # node C
            qBD + qCD - qDS,                    # node D
            # meshes: S-A-B-D-S with the fan; A-B-C-A; B-D-C-B
            P - h(Rb["F"], qF) - h(Rb["AB"], qAB) - h(Rb["BD"], qBD) - h(Rb["DS"], qDS),
            h(Rb["AB"], qAB) + h(Rb["BC"], qBC) - h(Rb["AC"], qAC),
            h(Rb["BD"], qBD) - h(Rb["CD"], qCD) - h(Rb["BC"], qBC)]


# 7 unknowns: nodes A, B, C, S (D is redundant) and the 3 meshes.
def kirchhoff_7(x):
    e = kirchhoff(x)
    return [e[0], e[1], e[2], e[4], e[5], e[6], x[0] - x[6]]  # node S: qDS = qF


ref = fsolve(kirchhoff_7, np.full(7, 30.0), xtol=1e-14)
assert max(abs(v) for v in kirchhoff(ref)) < 1e-9
q = solve([branch("F", "S", "A", Rb["F"], P), branch("AB", "A", "B", Rb["AB"]),
           branch("AC", "A", "C", Rb["AC"]), branch("BC", "B", "C", Rb["BC"]),
           branch("BD", "B", "D", Rb["BD"]), branch("CD", "C", "D", Rb["CD"]),
           branch("DS", "D", "S", Rb["DS"])])
for name, value in zip(["F", "AB", "AC", "BC", "BD", "CD"], ref):
    record("Bridge", f"Q {name} [m3/s]", value, q[name], TOL_NETWORK)

# --- 4. Fan with a quadratic curve p = a - b Q^2 in a series network of total
#        resistance R:  Q = sqrt(a / (R + b)). The curve is given as 200
#        catalog points (VentPy interpolates linearly between them).
a, b = 2400.0, 0.9
Rs = [0.15, 0.30, 0.10]
curve = ventpy.FanCurve()
curve.fan_id = "QUAD"
pts = []
for qs in np.linspace(5.0, math.sqrt(a / b) * 0.98, 200):
    p = ventpy.FanCurvePoint()
    p.q_m3min, p.pressure_pa = qs * 60.0, a - b * qs ** 2
    pts.append(p)
curve.points = pts
network = ventpy.NetworkDefinition()
network.branches = [branch("F", "S", "A", Rs[0]), branch("B1", "A", "B", Rs[1]),
                    branch("B2", "B", "S", Rs[2])]
op = ventpy.FanCalculator.operating_point_in_network(
    network, "F", curve, ATM, PARAMS, ventpy.FanOperatingParams())
assert op.converged
# The catalog curve is referred to 1.2 kg/m3 and is scaled to the site density
# (fan laws, McPherson eq. 10.28): rho = p / (R_air T) with the default
# atmosphere (sea level, 20 C).
rho = 101325.0 / (287.05 * (20.0 + 273.15))
f = rho / 1.2
q_ref = math.sqrt(a * f / (sum(Rs) + b * f))
record("Fan", "Q [m3/s]", q_ref, op.q_m3min / 60.0, 1e-4)
record("Fan", "p [Pa]", (a - b * q_ref ** 2) * f, op.pressure_pa, 1e-4)

# --- 5. ISA standard atmosphere (ISO 2533:1975), troposphere:
#        p = 101.325 (1 - 0.0065 h / 288.15)^(g0 M / (R L)), exponent 5.25588 with
#        g0 = 9.80665. VentPy uses g = 9.81 (exponent 5.2576): the difference comes
#        from the constant, not from the method, and grows with altitude (2e-4 at
#        4500 m).
for h in (0.0, 1500.0, 3000.0, 4500.0):
    p_ref = 101.325 * (1 - 0.0065 * h / 288.15) ** 5.25588
    record("ISA atmosphere", f"p at {h:.0f} m [kPa]", p_ref,
           ventpy.calculate_pressure_kpa(h), 5e-4)

# --- 6. Diesel factor per HP of each standard, at sea level: Q = f x HP x Dm x Fu
#        (Peru: DS 024 Anexo 38; Chile: DS 132 Art. 132; Colombia: Decreto 1886
#        Art. 54; Mexico: NOM-023 8.4.4). Fleet: 150 HP (0.85, 0.70) + 300 HP (0.90, 0.60).
hp_eff = 150 * 0.85 * 0.70 + 300 * 0.90 * 0.60
for std, f in [("DS024_Peru", 3.0), ("DS132_Chile", 2.83),
               ("D1886_Colombia", 6.0), ("NOM023_Mexico", 2.13)]:
    fleet = ventpy.DieselFleet()
    fleet.add_equipment("Scoop", 150.0, 0.85, 0.70)
    fleet.add_equipment("Dumper", 300.0, 0.90, 0.60)
    cfg = ventpy.RegulatoryConfig.for_standard(getattr(ventpy.RegulatoryStandard, std))
    r = ventpy.calculate_diesel_flow(fleet, cfg)
    record("Diesel per HP", f"{std} [m3/min]", math.ceil(f * hp_eff - 1e-9), r.q_diesel,
           TOL_FORMULA)

# --- Table ---
print(f"{'case':16s} {'quantity':26s} {'reference':>14s} {'VentPy':>14s} {'rel. error':>11s}")
for c in cases:
    print(f"{c['case']:16s} {c['quantity']:26s} {c['reference']:14.6f} "
          f"{c['ventpy']:14.6f} {c['relative_error']:11.2e}")
worst = max(cases, key=lambda c: c["relative_error"] / c["tolerance"])
print(f"\n{len(cases)} comparisons; largest relative error: "
      f"{max(c['relative_error'] for c in cases):.2e} ({worst['case']}, {worst['quantity']})")

if len(sys.argv) > 1:
    out_dir = Path(__file__).parent / sys.argv[1]
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "validation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cases[0]))
        w.writeheader()
        w.writerows(cases)

for c in cases:
    assert c["relative_error"] <= c["tolerance"], c
print("OK: every case is within its tolerance")
