"""Example 13 - Four published networks solved with VentPy.

1. Two-level mine of McPherson, "Subsurface Ventilation Engineering" (2009),
   Fig. 7.8 and Tables 7.2 to 7.5 (pp. 7-29 to 7-35): 35 branches, a fan curve, three
   regulators and a booster. Published solution: the VNETPC program.
2. Metal mine of Mining 2026, 6(2), 43, Table 2: 13 branches, 10 Hardy Cross
   iterations. https://doi.org/10.3390/mining6020043 (CC BY 4.0)
3. Coal mine of Mathematics 2026, 14(9), 1446, Fig. 4 and Table 4: 46 branches.
   https://doi.org/10.3390/math14091446 (CC BY 4.0)
4. Two fans and three branches of Int. J. Min. & Geo-Eng. 55-2 (2021), pp. 133-143,
   Table 1: 24 Hardy Cross iterations, same result as Ventsim.
   https://ijmge.ut.ac.ir/article_84221.html (CC BY 4.0)

The CSV files hold the resistances and the published airflows; node 0 is the surface.
It ends in `assert`. Requires scipy (network 1 searches for four unknowns).
"""
import csv
from pathlib import Path

from scipy.optimize import fsolve

import ventpy

HERE = Path(__file__).resolve().parent
PARAMS = ventpy.SolverParams()
PARAMS.tolerance_m3min = 1e-3
PARAMS.max_iterations = 100_000


def read(name):
    """Resistances (None where the network must find them) and published airflows."""
    with open(HERE / name, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    branches = {r["branch"]: (r["from"], r["to"], float(r["resistance_ns2m8"])
                              if r["resistance_ns2m8"] else None) for r in rows}
    return branches, {r["branch"]: float(r["q_published_m3s"]) for r in rows}


def build(branches, pressures):
    network = ventpy.NetworkDefinition()
    items = []
    for bid, (a, z, r) in branches.items():
        b = ventpy.NetworkBranch()
        b.branch_id, b.from_node, b.to_node, b.r_manual = bid, a, z, r
        b.fan_pressure_pa = pressures.get(bid, 0.0)
        items.append(b)
    network.branches = items
    return network


def flows(result):
    return {b.branch_id: b.q_m3min / 60.0 for b in result.branches}


def split(branches, fan, total):
    """Airflows for a fixed total. The split does not depend on the pressure (p = R Q2),
    so any pressure serves and the result is scaled to the total."""
    res = ventpy.NetworkSolver.solve(build(branches, {fan: 1000.0}),
                                     ventpy.AtmosphericParams(), PARAMS)
    assert res.converged
    q = flows(res)
    return {bid: x * total / q[fan] for bid, x in q.items()}


def compare(title, q, published, tol):
    print(f"\n{title}\n{'branch':>10s} {'published':>10s} {'VentPy':>10s} {'diff.':>8s}  [m3/s]")
    for bid, x in published.items():
        print(f"{bid:>10s} {x:10.2f} {q[bid]:10.3f} {q[bid] - x:8.3f}")
    worst = max(published, key=lambda bid: abs(q[bid] - published[bid]))
    print(f"largest difference: {abs(q[worst] - published[worst]):.3f} m3/s in branch {worst}")
    assert all(abs(q[bid] - x) <= tol for bid, x in published.items())


# --- 1. Two-level mine. Four branches have a fixed airflow: three need a regulator and
#        one a booster fan. VentPy has no fixed-flow branches, so the script searches for
#        the three resistances and the pressure that give those airflows.
branches, published_1 = read("two_level_mine_35.csv")
FIXED = {"106-107": 20.0, "101-102": 20.0, "211-208": 15.0, "209-210": 140.0}

points = []
# The book also gives 5880 Pa at zero airflow; a VentPy curve needs airflows above zero.
for q, p in ((100, 5520), (200, 4820), (250, 4330), (300, 3730), (350, 2890), (455, 0)):
    x = ventpy.FanCurvePoint()
    x.q_m3min, x.pressure_pa = q * 60.0, p
    points.append(x)
curve = ventpy.FanCurve()
curve.fan_id, curve.points = "Main fan", points

air = ventpy.AtmosphericParams()  # 20 C and 1.2 kg/m3, the density of the book
air.dry_bulb_temp_c = 20.0
air.barometric_pressure_kpa = 1.2 * 287.05 * 293.15 / 1000.0


def two_levels(x):
    regulated = dict(branches)
    for bid, r in zip(FIXED, (*x[:3], 1e-6)):  # the booster branch has no resistance
        regulated[bid] = (*branches[bid][:2], r)
    network = build(regulated, {"209-210": x[3], "3-4": 3000.0})
    op = ventpy.FanCalculator.operating_point_in_network(network, "3-4", curve, air, PARAMS)
    assert op.converged
    return op, flows(op.network)


def fixed_flow_error(x):
    q = two_levels(x)[1]
    return [q[bid] - target for bid, target in FIXED.items()]


x = fsolve(fixed_flow_error, [5.0, 2.0, 15.0, 1500.0], epsfcn=1e-6)
fan, q = two_levels(x)
compare("1. Two-level mine, 35 branches (VNETPC)", q, published_1, 0.005)
print(f"\n{'quantity':34s} {'published':>10s} {'VentPy':>10s}")
for name, published, value, tol in (
        ("Fan airflow [m3/s]", 293.43, fan.q_m3min / 60, 0.005),
        ("Fan pressure [Pa]", 3809, fan.pressure_pa, 0.5),
        ("Regulator 106-107 [Ns2/m8]", 5.03444, x[0], 2e-4),
        ("Regulator 101-102 [Ns2/m8]", 1.66824, x[1], 2e-4),
        ("Regulator 211-208 [Ns2/m8]", 19.48297, x[2], 2e-4),
        ("Booster 209-210 [Pa]", 1895, x[3], 0.5)):
    print(f"{name:34s} {published:10g} {value:10.6g}")
    assert abs(value - published) <= tol, name

# --- 2. Metal mine. The article stops at a loop error of 0.30 %, so its airflows are
#        close to the exact ones, not equal: 0.035 m3/s is below 0.1 % of the 50 m3/s.
branches, published_2 = read("metal_mine_13.csv")
compare("2. Metal mine, 13 branches (Hardy Cross, 10 iterations)",
        split(branches, "A-F", 50.0), published_2, 0.035)

# --- 3. Coal mine. With the printed resistances the published airflows do not balance the
#        pressure of the loop 6-9-8-7: 33 Pa are missing. It is most likely a misprint of
#        branch 6: with 0.0204 instead of 0.0104 the 46 airflows match.
branches, published_3 = read("coal_mine_46.csv")


def loop_pressure(q):
    return sum(sign * branches[bid][2] * q[bid] ** 2
               for bid, sign in (("6", 1), ("9", 1), ("8", -1), ("7", -1)))


printed = split(branches, "26", 130.0)
print(f"\n3. Coal mine, pressure around the loop 6-9-8-7 (must be 0): "
      f"published {abs(loop_pressure(published_3)):.1f} Pa, VentPy {abs(loop_pressure(printed)):.1f} Pa")
print("   largest difference with the printed resistances: "
      f"{max(abs(printed[b] - v) for b, v in published_3.items()):.2f} m3/s")
assert abs(loop_pressure(printed)) < 0.01 and loop_pressure(published_3) < -30

branches["6"] = (*branches["6"][:2], 0.0204)
compare("3. Coal mine, 46 branches, branch 6 with 0.0204 (Hardy Cross)",
        split(branches, "26", 130.0), published_3, 0.06)

# --- 4. Two fans that push air to the same node. The article uses kgf (80 and 100 kgf/m2;
#        1, 0.75 and 0.5 kgf s2/m8); 9.80665 takes pressures and resistances to SI.
G = 9.80665
branches = {"c-b": ("0", "b", 1.0 * G), "d-b": ("0", "b", 0.75 * G), "b-a": ("b", "0", 0.5 * G)}
published_4 = {"c-b": 4.154070, "d-b": 7.048045, "b-a": 11.202115}
res = ventpy.NetworkSolver.solve(build(branches, {"c-b": 80 * G, "d-b": 100 * G}),
                                 ventpy.AtmosphericParams(), PARAMS)
assert res.converged
compare("4. Two fans, 3 branches (Hardy Cross, 24 iterations)", flows(res), published_4, 5e-5)

total = sum(map(len, (published_1, published_2, published_3, published_4)))
print(f"\nOK: the {total} airflows of the 4 networks match the published ones")
